"""TUI com painéis: output em cima, input embaixo, fila de comandos."""
import os
import sys
import threading
from collections import deque
from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from prompt_toolkit.completion import WordCompleter, Completer, Completion, merge_completers


class AtFileCompleter(Completer):
    """Completer para @arquivo — sugere arquivos do projeto."""

    def __init__(self, project_path: str = "/workspace"):
        self.project_path = project_path

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        # Encontra o último @ na linha
        at_pos = text.rfind("@")
        if at_pos == -1:
            return

        partial = text[at_pos + 1:]
        # Lista arquivos que fazem match
        for root, dirs, files in os.walk(self.project_path):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules", ".venv")]
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), self.project_path)
                if partial.lower() in rel.lower():
                    yield Completion(rel, start_position=-len(partial), display_meta="arquivo")


class OutputPanel:
    """Buffer de output com scroll — tudo que aparece no painel superior."""

    def __init__(self, max_lines: int = 500):
        self._lines: deque = deque(maxlen=max_lines)
        self._lock = threading.Lock()

    def write(self, text: str):
        with self._lock:
            for line in text.split("\n"):
                self._lines.append(line)
            # Imprime no stdout real (patch_stdout cuida de não quebrar o input)
            sys.stdout.write(text)
            sys.stdout.flush()

    def get_lines(self, n: int = 50) -> list[str]:
        with self._lock:
            return list(self._lines)[-n:]


class CommandQueue:
    """Fila de comandos para execução sequencial."""

    def __init__(self):
        self._queue: deque = deque()
        self._lock = threading.Lock()

    def add(self, command: str):
        with self._lock:
            self._queue.append(command)

    def add_many(self, commands: list[str]):
        with self._lock:
            self._queue.extend(commands)

    def next(self) -> str | None:
        with self._lock:
            return self._queue.popleft() if self._queue else None

    def peek(self) -> list[str]:
        with self._lock:
            return list(self._queue)

    def clear(self):
        with self._lock:
            self._queue.clear()

    @property
    def size(self) -> int:
        return len(self._queue)


class TUI:
    """Interface com output em cima, status bar embaixo, input fixo."""

    def __init__(self, history_file: str, completer: WordCompleter, project_path: str = "/workspace"):
        self.output = OutputPanel()
        self.queue = CommandQueue()
        self._status_info = {"agent": "default", "model": "auto", "context_pct": 0}
        self._project_path = project_path
        at_completer = AtFileCompleter(project_path)
        merged = merge_completers([completer, at_completer])
        self.session = PromptSession(
            history=FileHistory(history_file),
            completer=merged,
            complete_while_typing=True,
        )

    def update_status(self, agent: str = None, model: str = None, context_pct: int = None):
        if agent is not None:
            self._status_info["agent"] = agent
        if model is not None:
            self._status_info["model"] = model
        if context_pct is not None:
            self._status_info["context_pct"] = min(100, max(0, context_pct))

    def print(self, text: str = "", end: str = "\n"):
        """Imprime no painel de output (não interfere com input)."""
        self.output.write(text + end)

    def print_header(self, text: str):
        self.print(f"\033[36m{text}\033[0m")

    def print_success(self, text: str):
        self.print(f"\033[32m{text}\033[0m")

    def print_error(self, text: str):
        self.print(f"\033[31m{text}\033[0m")

    def print_warning(self, text: str):
        self.print(f"\033[33m{text}\033[0m")

    def print_tool(self, name: str, detail: str = ""):
        self.print(f"  \033[32m✅\033[0m {name}" + (f" — {detail}" if detail else ""))

    def print_separator(self):
        self.print("─" * 50)

    def stream_chunk(self, chunk: str):
        """Para streaming — imprime sem newline."""
        self.output.write(chunk)

    def prompt(self) -> str:
        """Lê input. Toolbar acima do cursor, output acima da toolbar."""
        queued = self.queue.next()
        if queued:
            print(f"\033[33m  ⏩ Da fila: {queued}\033[0m")
            return queued

        # Monta toolbar como parte do prompt (aparece acima do cursor)
        agent = self._status_info.get("agent", "default")
        model = self._status_info.get("model", "auto")
        pct = self._status_info.get("context_pct", 0)
        filled = int(pct / 10)
        bar = "●" * filled + "○" * (10 - filled)
        queue_str = f" │ 📋 {self.queue.size}" if self.queue.size > 0 else ""

        toolbar_line = f"{agent} · {model} · {bar} {pct}%{queue_str}"

        from prompt_toolkit.patch_stdout import patch_stdout
        with patch_stdout():
            return self.session.prompt(HTML(
                f'<style bg="ansigreen" fg="ansiblack">{toolbar_line}</style>\n'
                f'<ansigreen><b>▶ </b></ansigreen>'
            ))

    def enqueue(self, commands_str: str):
        """Adiciona comandos à fila (separados por ;; ou newline)."""
        commands = []
        for part in commands_str.replace(";;", "\n").split("\n"):
            cmd = part.strip()
            if cmd:
                commands.append(cmd)
        self.queue.add_many(commands)
        self.print(f"  📋 {len(commands)} comando(s) na fila")

    def show_queue(self):
        """Mostra comandos pendentes na fila."""
        items = self.queue.peek()
        if not items:
            self.print("  Fila vazia.")
        else:
            self.print(f"\n  📋 Fila ({len(items)} pendentes):")
            for i, cmd in enumerate(items, 1):
                self.print(f"    [{i}] {cmd}")
            self.print("")
