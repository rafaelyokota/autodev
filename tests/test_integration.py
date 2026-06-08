#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════
  AutoDev-CLI — Teste de Integração Completo
═══════════════════════════════════════════════════

Testa as principais funcionalidades do CLI e da IA.
Requer browser (rodar dentro do Docker ou com Playwright instalado).

Uso:
  docker compose run --rm autodev python /app/tests/test_integration.py
  docker compose run --rm autodev python /app/tests/test_integration.py --model gemini
  docker compose run --rm autodev python /app/tests/test_integration.py --skip-ia
"""
import sys
import os
import time
import shutil
import tempfile
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Seta paths para temp ANTES de importar módulos do app
if not os.path.exists("/chrome-profile"):
    _tmp = tempfile.gettempdir()
    os.environ["AUTODEV_DB"] = os.path.join(_tmp, "autodev_test.duckdb")
    os.environ["AUTODEV_LOG_DIR"] = os.path.join(_tmp, "autodev_test_logs")
    os.environ["CHROME_USER_DATA_DIR"] = os.path.join(_tmp, "autodev_test_chrome")

PASS = 0
FAIL = 0
SKIP = 0


def result(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ✅ {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  ❌ {name}" + (f" — {detail}" if detail else ""))


def skip(name, reason=""):
    global SKIP
    SKIP += 1
    print(f"  ⏭️  {name}" + (f" — {reason}" if reason else ""))


# ═══════════════════════════════════════════
# TESTES OFFLINE (sem browser)
# ═══════════════════════════════════════════

def test_offline():
    print("\n══ TESTES OFFLINE (lógica interna) ══\n")

    # --- Agent parsing ---
    print("── Agent Parsing ──")
    from app.agent import AutoDevAgent

    class FakeAI:
        model = "test"
        def send_message(self, *a, **k): pass
        def get_last_response(self): return "Olá!"
        def close(self): pass

    tmpdir = tempfile.mkdtemp()
    os.environ["AUTODEV_DB"] = os.path.join(tmpdir, "test.duckdb")
    os.environ["AUTODEV_LOG_DIR"] = os.path.join(tmpdir, "logs")
    from app.context.database import reset_db
    reset_db()

    agent = AutoDevAgent(ai_provider=FakeAI(), project_path=tmpdir, auto_approve=True)

    # Parse simples
    actions = agent._parse_actions("[ACTION: file_read]\npath: test.py\n[/ACTION]")
    result("Parse ação simples", len(actions) == 1 and actions[0][0] == "file_read")

    # Parse múltiplas
    text = "[ACTION: shell]\ncommand: ls\n[/ACTION]\n[ACTION: git]\ncommand: status\n[/ACTION]"
    actions = agent._parse_actions(text)
    result("Parse múltiplas ações", len(actions) == 2)

    # Sem ações
    actions = agent._parse_actions("Olá, tudo bem?")
    result("Texto sem ações", actions == [])

    # Strip actions
    clean = agent._strip_actions("Texto\n[ACTION: x]\ny: z\n[/ACTION]\nMais")
    result("Strip actions", "[ACTION:" not in clean and "Texto" in clean)

    # --- Tools ---
    print("\n── Tools ──")
    from app.tools.file_read import FileReadTool
    from app.tools.file_write import FileWriteTool
    from app.tools.shell import ShellTool
    from app.tools.search import SearchTool

    # File write + read
    fw = FileWriteTool(tmpdir)
    r = fw.execute(path="hello.py", command="create", content="print('ok')\n")
    result("FileWrite create", "OK" in r)

    fr = FileReadTool(tmpdir)
    r = fr.execute(path="hello.py")
    result("FileRead", "print('ok')" in r)

    # str_replace
    r = fw.execute(path="hello.py", command="str_replace", old_str="print('ok')", new_str="print('hello')")
    result("FileWrite str_replace", "OK" in r)
    r = fr.execute(path="hello.py")
    result("str_replace aplicado", "hello" in r)

    # Shell
    sh = ShellTool(tmpdir)
    r = sh.execute(command="echo test123")
    result("Shell echo", "test123" in r)

    r = sh.execute(command="ls hello.py")
    result("Shell ls", "hello.py" in r)

    r = sh.execute(command="false")
    result("Shell falha detectada", "exit code" in r)

    # Search
    se = SearchTool(tmpdir)
    r = se.execute(pattern="hello")
    result("Search encontra", "hello" in r)

    r = se.execute(pattern="naoexiste999")
    result("Search não encontra", "Nenhum" in r)

    # --- Backup ---
    print("\n── Backup ──")
    from app.tools.backup import BackupManager
    bm = BackupManager(tmpdir)

    snap = bm.snapshot("test")
    result("Snapshot criado", bool(snap))

    # Modifica arquivo
    with open(os.path.join(tmpdir, "hello.py"), "w") as f:
        f.write("MODIFICADO")

    ok = bm.restore(snap)
    with open(os.path.join(tmpdir, "hello.py")) as f:
        content = f.read()
    result("Restore funciona", ok and "hello" in content)

    snaps = bm.list_snapshots()
    result("List snapshots", len(snaps) >= 1)

    # --- Database ---
    print("\n── DuckDB ──")
    os.environ["AUTODEV_DB"] = os.path.join(tmpdir, "test2.duckdb")
    reset_db()
    from app.context.database import Database
    db = Database()

    db.set_config("test_key", "test_value")
    result("Config set", db.get_config("test_key") == "test_value")

    db.create_conversation("c1", "Test Conv")
    convs = db.list_conversations()
    result("Conversation create", len(convs) == 1 and convs[0][1] == "Test Conv")

    db.add_message("c1", "user", "oi")
    db.add_message("c1", "assistant", "olá!")
    msgs = db.get_conversation_messages("c1")
    result("Messages add/get", len(msgs) == 2)

    summary = db.get_context_summary("c1")
    result("Context summary", "oi" in summary and "olá" in summary)

    db.create_agent("test_agent", "Test", "desc", "gemini", "prompt", ["shell"], False)
    agents = db.list_agents()
    result("Agent create/list", len(agents) == 1 and agents[0]["name"] == "Test")

    db.close()

    # --- Provider configs ---
    print("\n── Provider Configs ──")
    try:
        from app.providers.web_provider import PROVIDER_CONFIGS
        required = {"name", "url", "input", "submit", "stop", "response"}
        all_ok = True
        for model, cfg in PROVIDER_CONFIGS.items():
            missing = required - set(cfg.keys())
            if missing:
                all_ok = False
                result(f"Config {model}", False, f"Faltando: {missing}")
        if all_ok:
            result(f"Todos os {len(PROVIDER_CONFIGS)} providers configurados", True)
    except ImportError:
        skip("Provider Configs", "playwright não instalado")

    # --- Logger ---
    print("\n── Logger ──")
    os.environ["AUTODEV_LOG_DIR"] = os.path.join(tmpdir, "logs")
    if "app.logger" in sys.modules:
        del sys.modules["app.logger"]
    from app.logger import setup_logging, log_user_input, log_ai_response, log_error, log_event
    setup_logging()
    log_event("teste")
    log_user_input("hello", "gemini")
    log_ai_response("world", "gemini", 1.5)
    log_error("test error")
    log_file = os.path.join(tmpdir, "logs", "autodev.log")
    result("Logs criados", os.path.exists(log_file))

    # Cleanup
    shutil.rmtree(tmpdir)


# ═══════════════════════════════════════════
# TESTES COM IA (requer browser)
# ═══════════════════════════════════════════

def test_with_ia(model="gemini"):
    print(f"\n══ TESTES COM IA ({model}) ══\n")

    from app.providers.web_provider import WebProvider, PROVIDER_CONFIGS

    if model not in PROVIDER_CONFIGS:
        skip("Provider", f"Modelo '{model}' não existe")
        return

    # Conectar
    print("── Conexão ──")
    try:
        t0 = time.time()
        provider = WebProvider(model=model, browser_type="chromium", headless=True)
        result("Conectar ao browser", True, f"{time.time()-t0:.1f}s")
    except Exception as e:
        result("Conectar ao browser", False, str(e))
        return

    # Página carregou
    url = provider.engine.page.url
    domain = PROVIDER_CONFIGS[model]["url"].split("//")[1].split("/")[0]
    result("Página carregou", domain in url, url[:50])

    # Input encontrado
    print("\n── Seletores ──")
    found_input = False
    for sel in provider._config["input"]:
        try:
            if provider.engine.page.locator(sel).count() > 0:
                found_input = True
                result("Input encontrado", True, sel)
                break
        except Exception:
            continue
    if not found_input:
        result("Input encontrado", False, "Nenhum seletor funcionou")

    # Enviar mensagem
    print("\n── Interação ──")
    if found_input:
        try:
            t0 = time.time()
            provider.send_message("Responda apenas com a palavra: TESTE")
            response = provider.get_last_response()
            elapsed = time.time() - t0
            has_response = bool(response and len(response.strip()) > 0)
            result("Enviar e receber", has_response, f"{elapsed:.1f}s | '{response[:50]}'")

            if has_response:
                # Test tool loop com agente
                print("\n── Tool Loop ──")
                tmpdir = tempfile.mkdtemp()
                from app.agent import AutoDevAgent
                agent = AutoDevAgent(ai_provider=provider, project_path=tmpdir, auto_approve=True)

                t0 = time.time()
                agent.execute_task("Crie um arquivo hello.txt com o conteúdo 'mundo'")
                elapsed = time.time() - t0

                # Verifica se o arquivo foi criado
                hello_path = os.path.join(tmpdir, "hello.txt")
                file_created = os.path.isfile(hello_path)
                if file_created:
                    with open(hello_path) as f:
                        content = f.read()
                    result("Tool loop (criar arquivo)", "mundo" in content.lower(), f"{elapsed:.1f}s")
                else:
                    # Pode ter criado com nome diferente
                    files = os.listdir(tmpdir)
                    result("Tool loop (criar arquivo)", False, f"Arquivos: {files[:5]}")

                shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception as e:
            result("Enviar e receber", False, str(e))
    else:
        skip("Interação", "Sem input disponível")

    provider.close()


# ═══════════════════════════════════════════
# RUNNER
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Teste de integração AutoDev-CLI")
    parser.add_argument("--model", default="gemini", help="Modelo para testar IA")
    parser.add_argument("--skip-ia", action="store_true", help="Pular testes com IA (só offline)")
    args = parser.parse_args()

    print("\n╔══════════════════════════════════════════════╗")
    print("║  🧪 AutoDev-CLI — Teste de Integração       ║")
    print("╚══════════════════════════════════════════════╝")

    test_offline()

    if not args.skip_ia:
        test_with_ia(args.model)
    else:
        print("\n══ TESTES COM IA — PULADOS (--skip-ia) ══")

    print(f"\n{'═'*50}")
    print(f"  📊 Resultado Final")
    print(f"     ✅ Passou: {PASS}")
    print(f"     ❌ Falhou: {FAIL}")
    print(f"     ⏭️  Pulou:  {SKIP}")
    print(f"{'═'*50}\n")

    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
