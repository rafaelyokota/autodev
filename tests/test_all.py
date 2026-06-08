"""
Suite de testes unitários do AutoDev-CLI.
Roda sem navegador — testa lógica pura.

Executar: python -m pytest tests/ -v
Ou:       python tests/test_all.py
"""
import os
import sys
import shutil
import tempfile

# Garante que o app está no path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS = 0
FAIL = 0


def test(name):
    """Decorator simples para registrar testes."""
    def decorator(func):
        func._test_name = name
        return func
    return decorator


def run_test(func):
    global PASS, FAIL
    try:
        func()
        print(f"  ✅ {func._test_name}")
        PASS += 1
    except Exception as e:
        print(f"  ❌ {func._test_name}: {e}")
        FAIL += 1


# ═══════════════════════════════════════════
# TESTES: Agent - Parsing de [ACTION:] blocks
# ═══════════════════════════════════════════

@test("Agent: parse ação simples")
def test_parse_simple_action():
    from app.agent import AutoDevAgent

    class FakeProvider:
        def send_message(self, *a, **k): pass
        def get_last_response(self): return ""
        def close(self): pass

    agent = AutoDevAgent(ai_provider=FakeProvider(), project_path="/tmp", auto_approve=True)

    text = """[ACTION: file_read]
path: src/main.py
[/ACTION]"""
    actions = agent._parse_actions(text)
    assert len(actions) == 1, f"Esperava 1 ação, veio {len(actions)}"
    assert actions[0][0] == "file_read"
    assert actions[0][1]["path"] == "src/main.py"


@test("Agent: parse múltiplas ações")
def test_parse_multiple_actions():
    from app.agent import AutoDevAgent

    class FakeProvider:
        def send_message(self, *a, **k): pass
        def get_last_response(self): return ""
        def close(self): pass

    agent = AutoDevAgent(ai_provider=FakeProvider(), project_path="/tmp", auto_approve=True)

    text = """Vou ler e editar.

[ACTION: file_read]
path: a.py
[/ACTION]

[ACTION: file_write]
path: a.py
command: str_replace
old_str: hello
new_str: world
[/ACTION]"""
    actions = agent._parse_actions(text)
    assert len(actions) == 2
    assert actions[0][0] == "file_read"
    assert actions[1][0] == "file_write"
    assert actions[1][1]["old_str"] == "hello"
    assert actions[1][1]["new_str"] == "world"


@test("Agent: parse conteúdo multi-linha")
def test_parse_multiline_content():
    from app.agent import AutoDevAgent

    class FakeProvider:
        def send_message(self, *a, **k): pass
        def get_last_response(self): return ""
        def close(self): pass

    agent = AutoDevAgent(ai_provider=FakeProvider(), project_path="/tmp", auto_approve=True)

    text = """[ACTION: file_write]
path: novo.py
command: create
content: |||CONTENT_START|||
import os

def main():
    pass
|||CONTENT_END|||
[/ACTION]"""
    actions = agent._parse_actions(text)
    assert len(actions) == 1
    assert "import os" in actions[0][1]["content"]
    assert "def main():" in actions[0][1]["content"]


@test("Agent: sem ações retorna lista vazia")
def test_parse_no_actions():
    from app.agent import AutoDevAgent

    class FakeProvider:
        def send_message(self, *a, **k): pass
        def get_last_response(self): return ""
        def close(self): pass

    agent = AutoDevAgent(ai_provider=FakeProvider(), project_path="/tmp", auto_approve=True)
    actions = agent._parse_actions("Olá! Tudo bem? Posso ajudar com algo.")
    assert actions == []


@test("Agent: strip_actions remove blocos")
def test_strip_actions():
    from app.agent import AutoDevAgent

    class FakeProvider:
        def send_message(self, *a, **k): pass
        def get_last_response(self): return ""
        def close(self): pass

    agent = AutoDevAgent(ai_provider=FakeProvider(), project_path="/tmp", auto_approve=True)
    text = "Explicação aqui\n\n[ACTION: shell]\ncommand: ls\n[/ACTION]\n\nMais texto"
    clean = agent._strip_actions(text)
    assert "[ACTION:" not in clean
    assert "Explicação aqui" in clean
    assert "Mais texto" in clean


# ═══════════════════════════════════════════
# TESTES: Tools
# ═══════════════════════════════════════════

@test("FileRead: lê arquivo existente")
def test_file_read():
    from app.tools.file_read import FileReadTool
    tmp = tempfile.mktemp(suffix=".txt")
    with open(tmp, "w") as f:
        f.write("linha1\nlinha2\nlinha3\n")
    tool = FileReadTool("/tmp")
    result = tool.execute(path=tmp)
    assert "linha1" in result
    assert "linha3" in result
    os.remove(tmp)


@test("FileRead: arquivo inexistente retorna erro")
def test_file_read_not_found():
    from app.tools.file_read import FileReadTool
    tool = FileReadTool("/tmp")
    result = tool.execute(path="/tmp/nao_existe_xyz.txt")
    assert "ERRO" in result


@test("FileRead: offset e limit")
def test_file_read_offset_limit():
    from app.tools.file_read import FileReadTool
    tmp = tempfile.mktemp(suffix=".txt")
    with open(tmp, "w") as f:
        f.write("a\nb\nc\nd\ne\n")
    tool = FileReadTool("/tmp")
    result = tool.execute(path=tmp, offset=2, limit=2)
    assert "c" in result
    assert "d" in result
    assert "a" not in result
    os.remove(tmp)


@test("FileWrite: create")
def test_file_write_create():
    from app.tools.file_write import FileWriteTool
    tmpdir = tempfile.mkdtemp()
    tool = FileWriteTool(tmpdir)
    result = tool.execute(path="novo.txt", command="create", content="hello world")
    assert "OK" in result
    assert os.path.isfile(os.path.join(tmpdir, "novo.txt"))
    shutil.rmtree(tmpdir)


@test("FileWrite: str_replace")
def test_file_write_str_replace():
    from app.tools.file_write import FileWriteTool
    tmpdir = tempfile.mkdtemp()
    filepath = os.path.join(tmpdir, "test.py")
    with open(filepath, "w") as f:
        f.write("def hello():\n    pass\n")
    tool = FileWriteTool(tmpdir)
    result = tool.execute(path="test.py", command="str_replace", old_str="def hello():", new_str="def hello(name):")
    assert "OK" in result
    with open(filepath) as f:
        assert "def hello(name):" in f.read()
    shutil.rmtree(tmpdir)


@test("FileWrite: str_replace com old_str não encontrado")
def test_file_write_str_replace_not_found():
    from app.tools.file_write import FileWriteTool
    tmpdir = tempfile.mkdtemp()
    filepath = os.path.join(tmpdir, "test.py")
    with open(filepath, "w") as f:
        f.write("abc\n")
    tool = FileWriteTool(tmpdir)
    result = tool.execute(path="test.py", command="str_replace", old_str="xyz", new_str="123")
    assert "ERRO" in result
    shutil.rmtree(tmpdir)


@test("Shell: comando simples")
def test_shell_echo():
    from app.tools.shell import ShellTool
    tool = ShellTool("/tmp")
    result = tool.execute(command="echo 'autodev_test_ok'")
    assert "autodev_test_ok" in result


@test("Shell: comando que falha")
def test_shell_fail():
    from app.tools.shell import ShellTool
    tool = ShellTool("/tmp")
    result = tool.execute(command="false")
    assert "exit code" in result


@test("Search: encontra padrão")
def test_search():
    from app.tools.search import SearchTool
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "test.py"), "w") as f:
        f.write("def minha_funcao():\n    pass\n")
    tool = SearchTool(tmpdir)
    result = tool.execute(pattern="minha_funcao")
    assert "minha_funcao" in result
    shutil.rmtree(tmpdir)


@test("Search: padrão não encontrado")
def test_search_not_found():
    from app.tools.search import SearchTool
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "test.py"), "w") as f:
        f.write("hello\n")
    tool = SearchTool(tmpdir)
    result = tool.execute(pattern="xyz_nao_existe")
    assert "Nenhum resultado" in result
    shutil.rmtree(tmpdir)


@test("Git: comando não permitido retorna erro")
def test_git_disallowed():
    from app.tools.git import GitTool
    tool = GitTool("/tmp")
    result = tool.execute(command="push")
    assert "ERRO" in result


# ═══════════════════════════════════════════
# TESTES: Backup
# ═══════════════════════════════════════════

@test("Backup: snapshot e restore")
def test_backup_snapshot_restore():
    from app.tools.backup import BackupManager
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "file.txt"), "w") as f:
        f.write("versao1")

    bm = BackupManager(tmpdir)
    snap_id = bm.snapshot("teste")
    assert snap_id

    # Modifica arquivo
    with open(os.path.join(tmpdir, "file.txt"), "w") as f:
        f.write("versao2")

    # Restaura
    assert bm.restore(snap_id)
    with open(os.path.join(tmpdir, "file.txt")) as f:
        assert f.read() == "versao1"

    shutil.rmtree(tmpdir)


@test("Backup: list_snapshots")
def test_backup_list():
    from app.tools.backup import BackupManager
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "x.txt"), "w") as f:
        f.write("x")

    bm = BackupManager(tmpdir)
    bm.snapshot("s1")
    bm.snapshot("s2")
    snaps = bm.list_snapshots()
    assert len(snaps) >= 2
    shutil.rmtree(tmpdir)


@test("Backup: cleanup mantém N")
def test_backup_cleanup():
    from app.tools.backup import BackupManager
    import time
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "x.txt"), "w") as f:
        f.write("x")

    bm = BackupManager(tmpdir)
    for i in range(5):
        bm.snapshot(f"s{i}")
        time.sleep(0.01)
    bm.cleanup(keep=2)
    assert len(bm.list_snapshots()) == 2
    shutil.rmtree(tmpdir)


# ═══════════════════════════════════════════
# TESTES: Provider configs
# ═══════════════════════════════════════════

@test("Provider configs: todos os modelos têm keys obrigatórias")
def test_provider_configs_structure():
    import importlib.util
    # Importa apenas o dicionário PROVIDER_CONFIGS sem carregar playwright
    spec = importlib.util.spec_from_file_location("web_provider",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "providers", "web_provider.py"))
    import types
    # Mock do playwright para evitar erro de import
    fake_playwright = types.ModuleType("playwright")
    fake_sync = types.ModuleType("playwright.sync_api")
    fake_sync.sync_playwright = None
    fake_sync.Page = None
    fake_sync.BrowserContext = None
    sys.modules.setdefault("playwright", fake_playwright)
    sys.modules.setdefault("playwright.sync_api", fake_sync)

    from app.providers.web_provider import PROVIDER_CONFIGS
    required_keys = {"name", "url", "input", "submit", "stop", "response"}
    for model, config in PROVIDER_CONFIGS.items():
        missing = required_keys - set(config.keys())
        assert not missing, f"Modelo '{model}' faltando: {missing}"
        assert config["url"].startswith("http"), f"URL inválida em '{model}'"
        assert len(config["input"]) > 0, f"Sem seletores de input em '{model}'"
        assert len(config["response"]) > 0, f"Sem seletores de response em '{model}'"


@test("Provider configs: nenhum seletor vazio")
def test_provider_selectors_not_empty():
    from app.providers.web_provider import PROVIDER_CONFIGS
    for model, config in PROVIDER_CONFIGS.items():
        for key in ("input", "submit", "stop", "response"):
            for selector in config[key]:
                assert len(selector.strip()) > 0, f"Seletor vazio em {model}.{key}"


# ═══════════════════════════════════════════
# RUNNER
# ═══════════════════════════════════════════

if __name__ == "__main__":
    print("\n🧪 AutoDev-CLI — Suite de Testes\n")
    print("── Agent Parsing ──")
    run_test(test_parse_simple_action)
    run_test(test_parse_multiple_actions)
    run_test(test_parse_multiline_content)
    run_test(test_parse_no_actions)
    run_test(test_strip_actions)

    print("\n── Tools ──")
    run_test(test_file_read)
    run_test(test_file_read_not_found)
    run_test(test_file_read_offset_limit)
    run_test(test_file_write_create)
    run_test(test_file_write_str_replace)
    run_test(test_file_write_str_replace_not_found)
    run_test(test_shell_echo)
    run_test(test_shell_fail)
    run_test(test_search)
    run_test(test_search_not_found)
    run_test(test_git_disallowed)

    print("\n── Backup ──")
    run_test(test_backup_snapshot_restore)
    run_test(test_backup_list)
    run_test(test_backup_cleanup)

    print("\n── Provider Configs ──")
    run_test(test_provider_configs_structure)
    run_test(test_provider_selectors_not_empty)

    print(f"\n{'═'*40}")
    print(f"  Resultado: {PASS} ✅  |  {FAIL} ❌")
    print(f"{'═'*40}\n")
    sys.exit(1 if FAIL else 0)
