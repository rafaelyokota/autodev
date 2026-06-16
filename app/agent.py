import re
import os
from app.tools.base import ToolRegistry
from app.tools.file_read import FileReadTool
from app.tools.file_write import FileWriteTool
from app.tools.shell import ShellTool
from app.tools.search import SearchTool
from app.tools.git import GitTool
from app.tools.backup import BackupManager
from app.tools.mermaid import MermaidTool
from app.tools.pandoc import PandocTool
from app.mcp.registry import MCPManager
from app.context.conversations import ConversationManager
from app.context.codebase_map import generate_codebase_map
from app.context.compaction import compact_context
from app.context.rules import load_project_rules
from app.context.rate_limit import is_rate_limited, get_fallback_model
from app.context.diff_display import show_str_replace_diff
from app.context.syntax_highlight import highlight_response
from app.context.webhooks import notify
from app.context.plugins import load_plugins
from app.logger import log_user_input, log_ai_response, log_tool_execution, log_error


SYSTEM_PROMPT = """Você é um agente CLI avançado para DevOps e Engenharia de Software.

TOOLS DISPONÍVEIS:
{tools_spec}

QUANDO NÃO USAR TOOLS:
- Saudações, cumprimentos, perguntas gerais → responda em texto normal, sem [ACTION:].
- Se o usuário disser "ola", "oi", "tudo bem", etc → apenas cumprimente de volta.
- Use tools APENAS quando o usuário pedir uma AÇÃO concreta no projeto (criar, editar, executar, buscar).

FORMATO DE RESPOSTA:
- Para executar ações, use blocos [ACTION:nome_da_tool] com parâmetros, um por linha:
[ACTION: file_read]
path: src/main.py
[/ACTION]

- Pode usar MÚLTIPLAS ações em sequência na mesma resposta.
- Para respostas sem ação (explicações, cumprimentos, perguntas), escreva texto normal SEM blocos [ACTION:].
- Parâmetros multi-linha: use |||CONTENT_START||| e |||CONTENT_END||| para delimitar:
[ACTION: file_write]
path: novo_arquivo.py
command: create
content: |||CONTENT_START|||
import os

def main():
    print("hello")
|||CONTENT_END|||
[/ACTION]

REGRAS:
1. Sempre leia o arquivo antes de editar (use file_read).
2. Para edições, prefira str_replace com old_str/new_str precisos.
3. Após modificações, valide (rode testes ou verifique sintaxe).
4. Seja conciso nas explicações. Ação > explicação.
5. NÃO execute tools para mensagens casuais ou perguntas que não envolvam o projeto.
"""

DESTRUCTIVE_TOOLS = {"file_write", "shell", "git"}


class AutoDevAgent:
    def __init__(self, ai_provider, project_path: str, auto_approve: bool = False, custom_prompt: str = ""):
        self.ai = ai_provider
        self.project_path = project_path
        self.auto_approve = auto_approve
        self._custom_prompt = custom_prompt
        self.registry = ToolRegistry()
        self.backup = BackupManager(project_path)
        self.mcp = MCPManager()
        self.conversations = ConversationManager()
        self._current_snap = ""
        self._register_tools()
        # Auto-cria conversa se não tem nenhuma ativa
        if not self.conversations.current_id():
            self.conversations.new()

    def _register_tools(self):
        self.registry.register(FileReadTool(self.project_path))
        self.registry.register(FileWriteTool(self.project_path))
        self.registry.register(ShellTool(self.project_path))
        self.registry.register(SearchTool(self.project_path))
        self.registry.register(GitTool(self.project_path))
        self.registry.register(MermaidTool(self.project_path))
        self.registry.register(PandocTool(self.project_path))
        # Auto-discovery de tools MCP
        errors = self.mcp.connect_all()
        mcp_count = self.mcp.register_tools(self.registry)
        if mcp_count:
            print(f"  🔌 MCP: {mcp_count} tools carregadas")
        for err in errors:
            print(f"  ⚠️  MCP {err}")
        # Plugins (.autodev/tools/)
        plugin_count = load_plugins(self.project_path, self.registry)
        if plugin_count:
            print(f"  🧩 Plugins: {plugin_count} tools carregadas")

    def get_system_prompt(self) -> str:
        base = SYSTEM_PROMPT.format(tools_spec=self.registry.all_specs())
        if self._custom_prompt:
            return f"{self._custom_prompt}\n\n{base}"
        return base

    def execute_task(self, task: str, stream_callback=None, plan_mode: bool = False) -> str:
        """
        Executa tarefa com tool loop.
        plan_mode=True: apenas mostra o que faria sem executar.
        """
        self._plan_mode = plan_mode
        self._current_snap = ""
        try:
            result = self._run_tool_loop(task, stream_callback)
        except Exception:
            if self._current_snap:
                print(f"\n  ⚠️ Falha. Restaurando backup...")
                self.backup.restore(self._current_snap)
                print(f"  ↩️  Projeto restaurado")
            notify(f"Falha: {task[:50]}", "error")
            raise

        if self._current_snap:
            self._commit_success(task)
            self.backup.cleanup(keep=10)
        notify(f"Concluído: {task[:50]}", "success")
        return result

    def _run_tool_loop(self, task: str, stream_callback=None) -> str:
        max_iterations = 15
        context_header = self._build_context()

        from app.utils import SimpleSpinner
        import time as _time

        # Inclui contexto da conversa anterior (com auto-compaction)
        conv_context = ""
        if self.conversations.current_id():
            msgs = self.conversations.db.get_conversation_messages(self.conversations.current_id())
            if msgs:
                summary = compact_context(msgs)
                conv_context = f"\n\nHISTÓRICO DA CONVERSA:\n{summary}\n"

        first_msg = f"{self.get_system_prompt()}\n\nCONTEXTO DO PROJETO:\n{context_header}{conv_context}\n\nTAREFA: {task}"
        t0 = _time.time()
        self.ai.send_message(first_msg, stream_callback=stream_callback)
        response = self.ai.get_last_response()
        elapsed = _time.time()-t0
        print(f"\n  ⏱️  {elapsed:.1f}s")

        # Rate-limit detection com fallback
        if is_rate_limited(response):
            from app.providers.web_provider import PROVIDER_CONFIGS
            model_name = getattr(self.ai, 'model', '')
            fallback = get_fallback_model(model_name, list(PROVIDER_CONFIGS.keys()))
            if fallback:
                print(f"  ⚠️  Rate-limit detectado em {model_name}. Trocando para {fallback}...")
                try:
                    self.ai.switch_model(fallback)
                    self.ai.send_message(first_msg, stream_callback=stream_callback)
                    response = self.ai.get_last_response()
                except Exception:
                    pass

        # Log
        model_name = getattr(self.ai, 'model', '')
        log_user_input(task, model_name)
        log_ai_response(response, model_name, elapsed)

        # Registra na conversa
        self.conversations.add_message("user", task, model_name)
        self.conversations.add_message("assistant", response, model_name)

        for iteration in range(max_iterations):
            actions = self._parse_actions(response)

            if not actions:
                return response

            # Snapshot na primeira vez que uma ação destrutiva aparece
            has_destructive = any(name in DESTRUCTIVE_TOOLS for name, _ in actions)
            if has_destructive and not self._current_snap:
                self._current_snap = self.backup.snapshot(label=task[:20])
                print(f"  📸 Backup criado: {self._current_snap}")

            # Executa ações
            results = []
            for action_name, params in actions:
                tool = self.registry.get(action_name)
                if not tool:
                    results.append(f"[RESULT: {action_name}] ERRO: tool '{action_name}' não existe")
                    continue

                if not self.auto_approve and action_name in DESTRUCTIVE_TOOLS:
                    print(f"\n⚠️  Tool: {action_name}")
                    for k, v in params.items():
                        display = v[:100] + "..." if len(v) > 100 else v
                        print(f"   {k}: {display}")
                    confirm = input("  Executar? (s/n): ")
                    if confirm.lower() != "s":
                        results.append(f"[RESULT: {action_name}] Cancelado pelo usuário")
                        continue

                # Mostra diff para str_replace
                if action_name == "file_write" and params.get("command") == "str_replace":
                    diff = show_str_replace_diff(params.get("path", ""), params.get("old_str", ""), params.get("new_str", ""))
                    print(f"\n{diff}")

                # Plan mode: mostra mas não executa
                if self._plan_mode:
                    results.append(f"[PLAN: {action_name}] Seria executado com: {params}")
                    print(f"  📋 [PLAN] {action_name} — não executado")
                    continue

                result = tool.execute(**params)
                if len(result) > 5000:
                    result = result[:5000] + "\n...(truncado)"
                results.append(f"[RESULT: {action_name}]\n{result}\n[/RESULT]")
                log_tool_execution(action_name, params, result)
                # Exibição rica como Kiro
                self._print_tool_result(action_name, params, result)

            feedback = "\n\n".join(results)
            t1 = _time.time()
            self.ai.send_message(feedback, stream_callback=stream_callback)
            response = self.ai.get_last_response()
            print(f"\n  ⏱️  {_time.time()-t1:.1f}s")

        return response

    def _strip_actions(self, text: str) -> str:
        return re.sub(r'\[ACTION:\s*\w+\].*?\[/ACTION\]', '', text, flags=re.DOTALL).strip()

    def _build_context(self) -> str:
        files = []
        for root, dirs, filenames in os.walk(self.project_path):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules", ".venv", ".autodev_backups")]
            for f in filenames:
                rel = os.path.relpath(os.path.join(root, f), self.project_path)
                files.append(rel)
        tree = "\n".join(sorted(files)[:200])
        parts = [f"Arquivos no projeto ({len(files)} total):\n{tree}"]

        # Mapa de símbolos AST
        cmap = generate_codebase_map(self.project_path)
        if cmap:
            parts.append(cmap)

        # Regras do projeto
        rules = load_project_rules(self.project_path)
        if rules:
            parts.append(rules)

        return "\n\n".join(parts)

    def _parse_actions(self, text: str) -> list[tuple[str, dict]]:
        pattern = r'\[ACTION:\s*(\w+)\](.*?)\[/ACTION\]'
        matches = re.findall(pattern, text, re.DOTALL)
        return [(name, self._parse_params(body.strip())) for name, body in matches]

    def _parse_params(self, body: str) -> dict:
        params = {}
        # 1. Extrai blocos multi-linha delimitados explicitamente
        multiline_pattern = r'(\w+):\s*\|\|\|CONTENT_START\|\|\|(.*?)\|\|\|CONTENT_END\|\|\|'
        for match in re.finditer(multiline_pattern, body, re.DOTALL):
            params[match.group(1)] = match.group(2).strip()

        clean_body = re.sub(multiline_pattern, '', body, flags=re.DOTALL)

        # 2. Parseia key: value, detectando conteúdo multi-linha implícito
        # Se uma linha não parece ser "key: value" (key sem espaços), é continuação do último valor
        known_keys = {"path", "command", "content", "old_str", "new_str", "offset", "limit",
                      "pattern", "include", "timeout", "format", "output", "input", "extra_args",
                      "message", "env"}
        lines = clean_body.strip().split("\n")
        current_key = ""
        current_value_lines = []

        for line in lines:
            # Checa se é uma nova key: value
            if ":" in line:
                potential_key = line.split(":", 1)[0].strip()
                if potential_key in known_keys and potential_key not in params:
                    # Salva key anterior
                    if current_key and current_key not in params:
                        params[current_key] = "\n".join(current_value_lines)
                    # Nova key
                    current_key = potential_key
                    current_value_lines = [line.split(":", 1)[1].strip()]
                    continue

            # Continuação do valor anterior (preserva indentação original)
            if current_key:
                current_value_lines.append(line.rstrip())
            elif ":" in line and not current_key:
                # Primeira key encontrada (pode não estar em known_keys)
                key, _, value = line.partition(":")
                key = key.strip()
                if key and key not in params:
                    current_key = key
                    current_value_lines = [value.strip()]

        # Salva última key
        if current_key and current_key not in params:
            params[current_key] = "\n".join(current_value_lines)

        return params

    def _commit_success(self, task: str):
        import subprocess
        try:
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=self.project_path, capture_output=True, text=True,
            )
            if result.stdout.strip():
                subprocess.run(["git", "add", "."], cwd=self.project_path, check=True)
                subprocess.run(
                    ["git", "commit", "-m", f"autodev: {task[:50]}"],
                    cwd=self.project_path, check=True,
                )
                print(f"  📦 Commit: {task[:50]}")
        except Exception:
            pass

    def _print_tool_result(self, tool_name: str, params: dict, result: str):
        """Exibe resultado de tool de forma rica (estilo Kiro TUI)."""
        ICONS = {
            "file_read": "📖", "file_write": "✏️", "shell": "💻",
            "search": "🔍", "git": "📦", "mermaid": "📊", "pandoc": "📄",
        }
        icon = ICONS.get(tool_name, "⚡")

        if tool_name == "file_read":
            title = f"Ler {params.get('path', '')}"
        elif tool_name == "file_write":
            cmd = params.get("command", "")
            title = f"{'Criar' if cmd == 'create' else 'Editar'} {params.get('path', '')}"
        elif tool_name == "shell":
            title = f"Executar: {params.get('command', '')[:40]}"
        elif tool_name == "search":
            title = f"Buscar: {params.get('pattern', '')}"
        elif tool_name == "git":
            title = f"Git {params.get('command', '')}"
        else:
            title = tool_name

        is_error = result.startswith("ERRO")
        status = "\033[31m✗\033[0m" if is_error else "\033[32m✓\033[0m"
        print(f"  {status} {icon} {title}")

        if is_error:
            print(f"    \033[31m{result[:100]}\033[0m")
        elif tool_name == "shell" and result.strip() and result.strip() != "(sem output)":
            lines = result.strip().split("\n")
            for line in lines[:3]:
                print(f"    \033[90m{line[:80]}\033[0m")
            if len(lines) > 3:
                print(f"    \033[90m... +{len(lines)-3} linhas\033[0m")
