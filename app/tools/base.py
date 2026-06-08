from abc import ABC, abstractmethod


class BaseTool(ABC):
    """Interface base para todas as tools do agente."""

    name: str = ""
    description: str = ""

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """Executa a tool e retorna resultado como string."""
        pass

    def get_spec(self) -> str:
        """Retorna descrição da tool para incluir no system prompt."""
        return f"- {self.name}: {self.description}"


class ToolRegistry:
    """Registro central de tools disponíveis."""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool):
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def all_specs(self) -> str:
        """Gera texto com todas as tools para o system prompt."""
        return "\n".join(t.get_spec() for t in self._tools.values())

    @property
    def names(self) -> list[str]:
        return list(self._tools.keys())
