import os
from app.tools.base import BaseTool


class FileReadTool(BaseTool):
    name = "file_read"
    description = "Lê conteúdo de um arquivo. Params: path (obrigatório), offset (linha inicial, opcional), limit (num linhas, opcional)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, path: str = "", offset: int = 0, limit: int = 0, **_) -> str:
        full_path = os.path.join(self.project_path, path) if not os.path.isabs(path) else path
        if not os.path.isfile(full_path):
            return f"ERRO: Arquivo não encontrado: {path}"
        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            offset = int(offset)
            limit = int(limit)
            if offset:
                lines = lines[offset:]
            if limit:
                lines = lines[:limit]
            return "".join(lines)
        except Exception as e:
            return f"ERRO: {e}"
