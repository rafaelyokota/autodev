import time
from playwright.sync_api import Page


# Seletores ordenados por prioridade — se o Google mudar a UI, basta atualizar aqui
GEMINI_RESPONSE_SELECTORS = [
    'model-response .markdown',
    'model-response message-content',
    'div[data-author="model"] .markdown',
    'div[data-author="model"] message-content',
    '.response-container .markdown',
    'message-content',
]

GEMINI_STOP_SELECTORS = [
    'button[aria-label*="parar"]',
    'button[aria-label*="Stop"]',
    'button[aria-label*="Parar"]',
    'mat-icon:has-text("stop")',
]

GARBAGE_MARKERS = [
    "Try again without Canvas",
    "Try again",
    "Sources",
]


class ResponseExtractor:
    """Extrai a última resposta da IA do DOM com fallback chain."""

    def __init__(self, page: Page):
        self.page = page

    def wait_generation_done(self, timeout: int = 180):
        """Espera a IA terminar de gerar (botão stop desaparece)."""
        # Tenta detectar o botão de stop aparecendo
        for selector in GEMINI_STOP_SELECTORS:
            try:
                self.page.wait_for_selector(selector, state="visible", timeout=3000)
                # Encontrou — agora espera sumir
                self.page.wait_for_selector(selector, state="detached", timeout=timeout * 1000)
                return
            except Exception:
                continue
        # Nenhum botão stop — resposta pode já ter terminado (rápida)
        # Polling rápido: checa se resposta existe e estabiliza
        import time
        last_text = ""
        for _ in range(10):
            current = self.extract_last_response()
            if current and current == last_text:
                return  # Estável — pronta
            last_text = current
            time.sleep(0.5)

    def extract_last_response(self) -> str:
        """Extrai texto da última resposta do modelo usando fallback chain."""
        for selector in GEMINI_RESPONSE_SELECTORS:
            try:
                locator = self.page.locator(selector).last
                if locator.is_visible(timeout=2000):
                    text = locator.inner_text(timeout=5000)
                    if text and len(text.strip()) > 5:
                        return self._clean(text)
            except Exception:
                continue
        return ""

    def _clean(self, text: str) -> str:
        """Remove artefatos da UI do Gemini."""
        for marker in GARBAGE_MARKERS:
            if marker in text:
                text = text.split(marker)[0]
        return text.strip()
