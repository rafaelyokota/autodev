"""Plugin system: carrega tools customizados de .autodev/tools/."""
import os
import importlib.util
from app.tools.base import BaseTool, ToolRegistry

PLUGINS_DIR = ".autodev/tools"


class PluginTool(BaseTool):
    """Wrapper para tool carregado de plugin."""
    def __init__(self, name: str, description: str, execute_fn):
        self.name = name
        self.description = description
        self._execute_fn = execute_fn

    def execute(self, **kwargs) -> str:
        try:
            return str(self._execute_fn(**kwargs))
        except Exception as e:
            return f"ERRO: {e}"


def load_plugins(project_path: str, registry: ToolRegistry) -> int:
    """Carrega plugins de .autodev/tools/ e registra no registry. Retorna contagem."""
    plugins_path = os.path.join(project_path, PLUGINS_DIR)
    if not os.path.isdir(plugins_path):
        return 0

    count = 0
    for fname in sorted(os.listdir(plugins_path)):
        if not fname.endswith(".py") or fname.startswith("_"):
            continue
        filepath = os.path.join(plugins_path, fname)
        try:
            spec = importlib.util.spec_from_file_location(fname[:-3], filepath)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Plugin deve expor: TOOL_NAME, TOOL_DESCRIPTION, execute(**kwargs)
            tool_name = getattr(module, "TOOL_NAME", fname[:-3])
            tool_desc = getattr(module, "TOOL_DESCRIPTION", f"Plugin: {fname}")
            execute_fn = getattr(module, "execute", None)

            if execute_fn:
                registry.register(PluginTool(tool_name, tool_desc, execute_fn))
                count += 1
        except Exception:
            continue

    return count
