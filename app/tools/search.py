import subprocess
from app.tools.base import BaseTool


class SearchTool(BaseTool):
    name = "search"
    description = "Busca texto no projeto com grep. Params: pattern (regex), path (opcional, subdir), include (glob de extensão, ex: '*.py')"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, pattern: str = "", path: str = "", include: str = "", **_) -> str:
        if not pattern:
            return "ERRO: pattern vazio"
        search_dir = self.project_path
        if path:
            import os
            search_dir = os.path.join(self.project_path, path)

        cmd = ["grep", "-rn", "--color=never"]
        if include:
            cmd += [f"--include={include}"]
        cmd += ["--exclude-dir=.git", "--exclude-dir=__pycache__", "--exclude-dir=node_modules"]
        cmd += [pattern, search_dir]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            output = result.stdout.strip()
            if not output:
                return "Nenhum resultado encontrado."
            # Limita a 50 linhas
            lines = output.split("\n")
            if len(lines) > 50:
                return "\n".join(lines[:50]) + f"\n... (+{len(lines)-50} resultados)"
            return output
        except Exception as e:
            return f"ERRO: {e}"
