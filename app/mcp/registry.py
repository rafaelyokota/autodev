"""Registra tools MCP como tools do agent."""
from app.tools.base import BaseTool, ToolRegistry
from app.mcp.client import MCPClient
from app.mcp.config import list_servers


class MCPTool(BaseTool):
    """Wrapper que expõe uma tool MCP como BaseTool."""

    def __init__(self, client: MCPClient, tool_spec: dict):
        self._client = client
        self._spec = tool_spec
        self.name = f"mcp_{client.name}_{tool_spec['name']}"
        params = tool_spec.get("inputSchema", {}).get("properties", {})
        param_names = ", ".join(params.keys()) if params else "ver docs"
        self.description = f"[MCP:{client.name}] {tool_spec.get('description', tool_spec['name'])}. Params: {param_names}"

    def execute(self, **kwargs) -> str:
        return self._client.call_tool(self._spec["name"], kwargs)

    def get_spec(self) -> str:
        return f"- {self.name}: {self.description}"


class MCPManager:
    """Gerencia conexões MCP e registra tools no agent."""

    def __init__(self):
        self._clients: dict[str, MCPClient] = {}

    def connect_all(self) -> list[str]:
        """Conecta a todos os servidores configurados. Retorna lista de erros."""
        errors = []
        servers = list_servers()
        for name, config in servers.items():
            client = MCPClient(
                name=name,
                command=config["command"],
                args=config.get("args", []),
                env=config.get("env"),
            )
            if client.connect():
                self._clients[name] = client
            else:
                errors.append(f"{name}: falha ao conectar")
        return errors

    def register_tools(self, registry: ToolRegistry):
        """Registra todas as tools MCP no ToolRegistry do agent."""
        count = 0
        for client in self._clients.values():
            for tool_spec in client.tools:
                mcp_tool = MCPTool(client, tool_spec)
                registry.register(mcp_tool)
                count += 1
        return count

    def get_status(self) -> dict[str, list[str]]:
        """Retorna status: {server_name: [tool_names]}."""
        status = {}
        for name, client in self._clients.items():
            status[name] = [t["name"] for t in client.tools]
        return status

    def close_all(self):
        for client in self._clients.values():
            client.close()
        self._clients.clear()
