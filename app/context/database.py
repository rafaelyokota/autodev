"""Armazenamento persistente do CLI usando DuckDB."""
import os
import json
import time
import duckdb

DB_PATH = None  # Definido em runtime


def _get_db_path():
    path = os.environ.get("AUTODEV_DB", "")
    if path:
        return path
    # Usa /app/.data dentro do container, ou ~/.autodev/ no host
    for candidate in ["/app/.data", os.path.expanduser("~/.autodev")]:
        try:
            os.makedirs(candidate, exist_ok=True)
            return os.path.join(candidate, "autodev.duckdb")
        except OSError:
            continue
    return "/tmp/autodev.duckdb"


class Database:
    """Gerencia todo o armazenamento do CLI via DuckDB."""

    def __init__(self):
        path = _get_db_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Remove lock files que podem travar em volumes Docker
        for suffix in [".wal", ".tmp", ".lock"]:
            try:
                os.remove(path + suffix)
            except OSError:
                pass
        try:
            # Tenta abrir normalmente
            self.conn = duckdb.connect(path)
        except Exception:
            # Fallback: abre em /tmp (dentro do container, sem problema de lock)
            import tempfile
            fallback_path = os.path.join(tempfile.gettempdir(), "autodev.duckdb")
            self.conn = duckdb.connect(fallback_path)
        self._init_tables()

    def _init_tables(self):
        self.conn.execute("CREATE SEQUENCE IF NOT EXISTS msg_seq START 1")
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id VARCHAR PRIMARY KEY,
                title VARCHAR,
                created_at DOUBLE
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER DEFAULT(nextval('msg_seq')),
                conversation_id VARCHAR,
                role VARCHAR,
                content VARCHAR,
                model VARCHAR,
                timestamp DOUBLE
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key VARCHAR PRIMARY KEY,
                value VARCHAR
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                id VARCHAR PRIMARY KEY,
                label VARCHAR,
                created_at DOUBLE,
                data VARCHAR
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS agents (
                id VARCHAR PRIMARY KEY,
                name VARCHAR,
                description VARCHAR,
                model VARCHAR,
                system_prompt VARCHAR,
                tools VARCHAR,
                auto_approve BOOLEAN DEFAULT FALSE,
                created_at DOUBLE
            )
        """)

    # ═══ Config ═══

    def get_config(self, key: str, default: str = "") -> str:
        result = self.conn.execute("SELECT value FROM config WHERE key = ?", [key]).fetchone()
        return result[0] if result else default

    def set_config(self, key: str, value: str):
        self.conn.execute("INSERT OR REPLACE INTO config VALUES (?, ?)", [key, value])

    def get_all_config(self) -> dict:
        rows = self.conn.execute("SELECT key, value FROM config").fetchall()
        config = {}
        for key, value in rows:
            try:
                config[key] = json.loads(value)
            except (json.JSONDecodeError, TypeError):
                config[key] = value
        return config

    def save_all_config(self, config: dict):
        for key, value in config.items():
            self.set_config(key, json.dumps(value) if not isinstance(value, str) else value)

    # ═══ Conversations ═══

    def create_conversation(self, conv_id: str, title: str) -> str:
        self.conn.execute(
            "INSERT INTO conversations VALUES (?, ?, ?)",
            [conv_id, title, time.time()]
        )
        return conv_id

    def list_conversations(self) -> list[tuple[str, str, int]]:
        rows = self.conn.execute("""
            SELECT c.id, c.title, COUNT(m.id) as msg_count
            FROM conversations c
            LEFT JOIN messages m ON m.conversation_id = c.id
            GROUP BY c.id, c.title, c.created_at
            ORDER BY c.created_at DESC
        """).fetchall()
        return [(r[0], r[1], r[2]) for r in rows]

    def get_conversation_messages(self, conv_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT role, content, model, timestamp FROM messages WHERE conversation_id = ? ORDER BY timestamp",
            [conv_id]
        ).fetchall()
        return [{"role": r[0], "content": r[1], "model": r[2], "timestamp": r[3]} for r in rows]

    def add_message(self, conv_id: str, role: str, content: str, model: str = ""):
        self.conn.execute(
            "INSERT INTO messages (conversation_id, role, content, model, timestamp) VALUES (?, ?, ?, ?, ?)",
            [conv_id, role, content, model, time.time()]
        )

    def rename_conversation(self, conv_id: str, new_title: str):
        self.conn.execute("UPDATE conversations SET title = ? WHERE id = ?", [new_title, conv_id])

    def delete_conversation(self, conv_id: str):
        self.conn.execute("DELETE FROM messages WHERE conversation_id = ?", [conv_id])
        self.conn.execute("DELETE FROM conversations WHERE id = ?", [conv_id])

    def get_context_summary(self, conv_id: str, max_chars: int = 8000) -> str:
        """Retorna resumo das últimas mensagens para contexto."""
        msgs = self.get_conversation_messages(conv_id)
        lines = []
        total = 0
        for msg in reversed(msgs):
            entry = f"[{msg['role']}]: {msg['content']}"
            if total + len(entry) > max_chars:
                break
            lines.insert(0, entry)
            total += len(entry)
        return "\n".join(lines)

    def close(self):
        self.conn.close()

    # ═══ Agents ═══

    def create_agent(self, agent_id: str, name: str, description: str, model: str,
                     system_prompt: str, tools: list, auto_approve: bool = False):
        self.conn.execute(
            "INSERT OR REPLACE INTO agents VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [agent_id, name, description, model, system_prompt, json.dumps(tools), auto_approve, time.time()]
        )

    def list_agents(self) -> list[dict]:
        rows = self.conn.execute("SELECT id, name, description, model, auto_approve FROM agents ORDER BY created_at DESC").fetchall()
        return [{"id": r[0], "name": r[1], "description": r[2], "model": r[3], "auto_approve": r[4]} for r in rows]

    def get_agent(self, agent_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM agents WHERE id = ?", [agent_id]).fetchone()
        if not row:
            return None
        return {
            "id": row[0], "name": row[1], "description": row[2], "model": row[3],
            "system_prompt": row[4], "tools": json.loads(row[5] or "[]"),
            "auto_approve": row[6], "created_at": row[7],
        }

    def delete_agent(self, agent_id: str):
        self.conn.execute("DELETE FROM agents WHERE id = ?", [agent_id])


# Singleton
_db_instance = None

def get_db() -> Database:
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance

def reset_db():
    """Reseta singleton (para testes)."""
    global _db_instance
    if _db_instance:
        try:
            _db_instance.close()
        except Exception:
            pass
    _db_instance = None
