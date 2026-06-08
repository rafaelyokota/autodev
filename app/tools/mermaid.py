"""Tool local para gerar diagramas com Mermaid.js (sem browser)."""
import os
import subprocess
from app.tools.base import BaseTool


class MermaidTool(BaseTool):
    name = "mermaid"
    description = "Gera diagrama/fluxograma a partir de código Mermaid. Params: code (código mermaid), output (caminho do arquivo .svg/.png), format (svg|png, default svg)"

    def __init__(self, project_path: str):
        self.project_path = project_path

    def execute(self, code: str = "", output: str = "diagram.svg", format: str = "svg", **_) -> str:
        if not code:
            return "ERRO: código mermaid vazio"

        output_path = os.path.join(self.project_path, output) if not os.path.isabs(output) else output
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        # Escreve código mermaid em arquivo temp
        tmp_input = os.path.join(self.project_path, ".tmp_mermaid.mmd")
        with open(tmp_input, "w") as f:
            f.write(code)

        try:
            # Tenta mmdc (mermaid-cli)
            result = subprocess.run(
                ["mmdc", "-i", tmp_input, "-o", output_path, "-f", format],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode == 0:
                return f"OK: Diagrama gerado em {output}"
            # Fallback: salva como .mmd (texto) para abrir em mermaid.live
            output_path = output_path.rsplit(".", 1)[0] + ".mmd"
            with open(output_path, "w") as f:
                f.write(code)
            return f"OK: mmdc não disponível. Código salvo em {output_path} (abra em mermaid.live)"
        except FileNotFoundError:
            # mmdc não instalado — salva como .mmd
            output_path = output_path.rsplit(".", 1)[0] + ".mmd"
            with open(output_path, "w") as f:
                f.write(code)
            return f"OK: mmdc não instalado. Código salvo em {output_path} (abra em mermaid.live)"
        except Exception as e:
            return f"ERRO: {e}"
        finally:
            try:
                os.remove(tmp_input)
            except Exception:
                pass
