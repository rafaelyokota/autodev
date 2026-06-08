"""Gerenciador de conversas usando DuckDB."""
import time
from app.context.database import get_db


class ConversationManager:
    """Gerencia conversas persistentes via DuckDB."""

    def __init__(self):
        self.db = get_db()
        self._current_id: str = ""
        # Auto-resume: retoma a conversa mais recente
        convs = self.db.list_conversations()
        if convs:
            self._current_id = convs[0][0]  # Mais recente (ordenado por created_at DESC)

    def current_id(self) -> str:
        return self._current_id

    def current_title(self) -> str:
        if not self._current_id:
            return ""
        convs = self.db.list_conversations()
        for cid, title, _ in convs:
            if cid == self._current_id:
                return title
        return ""

    def new(self, title: str = "") -> str:
        """Cria nova conversa e retorna ID."""
        conv_id = str(int(time.time()))
        title = title or f"Conversa #{len(self.db.list_conversations())+1}"
        self.db.create_conversation(conv_id, title)
        self._current_id = conv_id
        return conv_id

    def switch(self, conv_id: str) -> bool:
        convs = self.db.list_conversations()
        if any(c[0] == conv_id for c in convs):
            self._current_id = conv_id
            return True
        return False

    def add_message(self, role: str, content: str, model: str = ""):
        if self._current_id:
            self.db.add_message(self._current_id, role, content, model)

    def get_context_summary(self, max_chars: int = 8000) -> str:
        if not self._current_id:
            return ""
        return self.db.get_context_summary(self._current_id, max_chars)

    def list_all(self) -> list[tuple[str, str, int]]:
        return self.db.list_conversations()

    def rename(self, conv_id: str, new_title: str):
        self.db.rename_conversation(conv_id, new_title)

    def delete(self, conv_id: str):
        self.db.delete_conversation(conv_id)
        if self._current_id == conv_id:
            self._current_id = ""
