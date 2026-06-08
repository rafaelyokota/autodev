"""Cliente MCP via stdio (JSON-RPC sobre stdin/stdout do processo filho)."""
import json
import os
import subprocess
import threading


class MCPClient:
    """Conecta a um servidor MCP via stdio e expõe suas tools."""

    def __init__(self, name: str, command: str, args: list, env: dict = None):
        self.name = name
        self._command = command
        self._args = args
        self._env = {**os.environ, **(env or {})}
        self._process = None
        self._request_id = 0
        self._lock = threading.Lock()
        self.tools = []

    def connect(self) -> bool:
        """Inicia o processo MCP e faz handshake."""
        try:
            self._process = subprocess.Popen(
                [self._command] + self._args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=self._env,
            )
            # Initialize
            resp = self._request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "autodev-cli", "version": "2.0"},
            })
            if not resp:
                return False
            # Notify initialized
            self._notify("notifications/initialized", {})
            # List tools
            tools_resp = self._request("tools/list", {})
            if tools_resp and "tools" in tools_resp:
                self.tools = tools_resp["tools"]
            return True
        except Exception:
            return False

    def call_tool(self, tool_name: str, arguments: dict) -> str:
        """Executa uma tool no servidor MCP."""
        resp = self._request("tools/call", {
            "name": tool_name,
            "arguments": arguments,
        })
        if not resp:
            return "ERRO: Sem resposta do servidor MCP"
        # Extrai conteúdo da resposta
        content = resp.get("content", [])
        texts = []
        for item in content:
            if item.get("type") == "text":
                texts.append(item.get("text", ""))
        return "\n".join(texts) if texts else json.dumps(resp)

    def close(self):
        if self._process:
            try:
                self._process.stdin.close()
                self._process.terminate()
                self._process.wait(timeout=5)
            except Exception:
                try:
                    self._process.kill()
                except Exception:
                    pass

    def _request(self, method: str, params: dict) -> dict | None:
        """Envia JSON-RPC request e aguarda response."""
        with self._lock:
            self._request_id += 1
            msg = {
                "jsonrpc": "2.0",
                "id": self._request_id,
                "method": method,
                "params": params,
            }
            try:
                self._send(msg)
                return self._recv(self._request_id)
            except Exception:
                return None

    def _notify(self, method: str, params: dict):
        """Envia notificação (sem esperar resposta)."""
        msg = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        }
        try:
            self._send(msg)
        except Exception:
            pass

    def _send(self, msg: dict):
        data = json.dumps(msg)
        content = f"Content-Length: {len(data)}\r\n\r\n{data}"
        self._process.stdin.write(content.encode())
        self._process.stdin.flush()

    def _recv(self, expected_id: int) -> dict | None:
        """Lê resposta JSON-RPC com Content-Length header."""
        try:
            # Lê headers
            headers = {}
            while True:
                line = self._process.stdout.readline().decode().strip()
                if not line:
                    break
                if ":" in line:
                    key, val = line.split(":", 1)
                    headers[key.strip()] = val.strip()

            content_length = int(headers.get("Content-Length", 0))
            if content_length == 0:
                return None

            body = self._process.stdout.read(content_length).decode()
            resp = json.loads(body)

            if resp.get("id") == expected_id:
                return resp.get("result")
            return None
        except Exception:
            return None
