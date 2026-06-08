"""Tool local para converter documentos com Pandoc (markdown → PDF/DOCX/PPT)."""
import os
import subprocess
from app.tools.base import BaseTool


class PandocTool(BaseTool):
    name = "pandoc"
    description = "Converte documentos. Params: input (arquivo .md), output (arquivo .pdf/.docx/.pptx), extra_args (opcional)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, input: str = "", output: str = "", extra_args: str = "", **_) -> str:
        if not input:
            return "ERRO: arquivo de input vazio"
        if not output:
            return "ERRO: arquivo de output vazio"

        input_path = os.path.join(self.project_path, input) if not os.path.isabs(input) else input
        output_path = os.path.join(self.project_path, output) if not os.path.isabs(output) else output

        if not os.path.isfile(input_path):
            return f"ERRO: Arquivo não encontrado: {input}"

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        cmd = ["pandoc", input_path, "-o", output_path]
        if extra_args:
            cmd += extra_args.split()

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode == 0:
                return f"OK: Convertido para {output}"
            return f"ERRO: {result.stderr}"
        except FileNotFoundError:
            return "ERRO: pandoc não instalado. Instale com: apt install pandoc"
        except Exception as e:
            return f"ERRO: {e}"
