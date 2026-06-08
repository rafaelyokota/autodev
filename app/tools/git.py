import subprocess
from app.tools.base import BaseTool


class GitTool(BaseTool):
    name = "git"
    description = "Executa operações git seguras. Params: command (status|diff|log|add|commit|branch), message (para commit)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    ALLOWED = {"status", "diff", "log", "add", "commit", "branch", "show"}

    def execute(self, command: str = "", message: str = "", **_) -> str:
        if not command:
            return "ERRO: subcomando git vazio"
        if command not in self.ALLOWED:
            return f"ERRO: '{command}' não permitido. Permitidos: {', '.join(self.ALLOWED)}"

        try:
            if command == "commit":
                msg = message or "autodev: auto-commit"
                subprocess.run(["git", "add", "."], cwd=self.project_path, check=True)
                result = subprocess.run(
                    ["git", "commit", "-m", msg],
                    cwd=self.project_path, capture_output=True, text=True,
                )
                return result.stdout + result.stderr
            elif command == "log":
                result = subprocess.run(
                    ["git", "log", "--oneline", "-20"],
                    cwd=self.project_path, capture_output=True, text=True,
                )
                return result.stdout or "(sem commits)"
            else:
                result = subprocess.run(
                    ["git", command],
                    cwd=self.project_path, capture_output=True, text=True,
                )
                return result.stdout + result.stderr or "(sem output)"
        except Exception as e:
            return f"ERRO: {e}"
