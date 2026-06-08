import subprocess
from app.tools.base import BaseTool


class ShellTool(BaseTool):
    name = "shell"
    description = "Executa comando bash. Params: command (obrigatório), timeout (segundos, default 60)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, command: str = "", timeout: int = 60, **_) -> str:
        if not command:
            return "ERRO: comando vazio"
        try:
            timeout = int(timeout)
            result = subprocess.run(
                ["/bin/bash", "-c", command],
                capture_output=True, text=True,
                cwd=self.project_path, timeout=timeout,
            )
            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += ("\n" if output else "") + f"STDERR: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit code: {result.returncode}]"
            return output[:10000] if output else "(sem output)"
        except subprocess.TimeoutExpired:
            return f"ERRO: Timeout ({timeout}s) excedido"
        except Exception as e:
            return f"ERRO: {e}"
