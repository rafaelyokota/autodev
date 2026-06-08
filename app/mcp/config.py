"""Gerencia configuração de servidores MCP."""
import os
import json

MCP_CONFIG_FILE = os.environ.get("MCP_CONFIG", "/chrome-profile/.autodev_mcp.json")


def load_mcp_config() -> dict:
    """Carrega configuração de servidores MCP.
    Formato:
    {
        "servers": {
            "github": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-github"],
                "env": {"GITHUB_TOKEN": "..."}
            },
            "postgres": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-postgres"],
                "env": {"DATABASE_URL": "postgresql://..."}
            }
        }
    }
    """
    if os.path.exists(MCP_CONFIG_FILE):
        try:
            with open(MCP_CONFIG_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"servers": {}}


def save_mcp_config(config: dict):
    try:
        with open(MCP_CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=2)
    except Exception:
        pass


def add_server(name: str, command: str, args: list, env: dict = None):
    config = load_mcp_config()
    config["servers"][name] = {
        "command": command,
        "args": args,
        "env": env or {},
    }
    save_mcp_config(config)


def remove_server(name: str):
    config = load_mcp_config()
    config["servers"].pop(name, None)
    save_mcp_config(config)


def list_servers() -> dict:
    return load_mcp_config().get("servers", {})


# Presets de servidores MCP populares (para configuração rápida)
MCP_PRESETS = {
    "filesystem": {
        "description": "Acesso avançado a sistema de arquivos",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"],
    },
    "github": {
        "description": "GitHub (issues, PRs, repos)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_TOKEN": ""},
    },
    "postgres": {
        "description": "PostgreSQL (queries SQL)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-postgres"],
        "env": {"DATABASE_URL": ""},
    },
    "sqlite": {
        "description": "SQLite (banco local)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sqlite"],
    },
    "puppeteer": {
        "description": "Automação web (scraping, screenshots)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-puppeteer"],
    },
    "memory": {
        "description": "Memória persistente (knowledge graph)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-memory"],
    },
    "fetch": {
        "description": "Fetch URLs (ler páginas web)",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-fetch"],
    },
    "sequentialthinking": {
        "description": "Raciocínio passo-a-passo",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sequentialthinking"],
    },
}


def add_from_preset(name: str, env_overrides: dict = None):
    """Adiciona servidor a partir de preset."""
    if name not in MCP_PRESETS:
        return False
    preset = MCP_PRESETS[name]
    env = {**preset.get("env", {}), **(env_overrides or {})}
    add_server(name, preset["command"], preset["args"], env)
    return True
