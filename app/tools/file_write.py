import os
from app.tools.base import BaseTool


class FileWriteTool(BaseTool):
    name = "file_write"
    description = "Cria ou edita arquivo. Params: path, command (create|str_replace|insert), content (para create/insert), old_str e new_str (para str_replace)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, path: str = "", command: str = "create", content: str = "",
                old_str: str = "", new_str: str = "", **_) -> str:
        full_path = os.path.join(self.project_path, path) if not os.path.isabs(path) else path
        try:
            if command == "create":
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(content)
                return f"OK: Arquivo criado ({len(content)} chars)"

            elif command == "str_replace":
                if not os.path.isfile(full_path):
                    return f"ERRO: Arquivo não encontrado: {path}"
                with open(full_path, "r", encoding="utf-8") as f:
                    text = f.read()
                if old_str not in text:
                    return "ERRO: old_str não encontrado no arquivo"
                text = text.replace(old_str, new_str, 1)
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(text)
                return "OK: Substituição aplicada"

            elif command == "insert":
                if not os.path.isfile(full_path):
                    return f"ERRO: Arquivo não encontrado: {path}"
                with open(full_path, "r", encoding="utf-8") as f:
                    text = f.read()
                text += "\n" + content
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(text)
                return "OK: Conteúdo inserido ao final"

            return f"ERRO: comando '{command}' não reconhecido (use create|str_replace|insert)"
        except Exception as e:
            return f"ERRO: {e}"
