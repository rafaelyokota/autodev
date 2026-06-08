from abc import ABC, abstractmethod


class BaseAIProvider(ABC):
    @abstractmethod
    def send_message(self, message: str, stream_callback=None):
        """Envia mensagem à IA. Se stream_callback fornecido, chama com cada chunk."""
        pass

    @abstractmethod
    def get_last_response(self) -> str:
        """Retorna a última resposta completa."""
        pass

    @abstractmethod
    def close(self):
        """Fecha recursos (navegador etc)."""
        pass

    # Legado
    def ask(self, prompt: str) -> str:
        self.send_message(prompt)
        return self.get_last_response()
