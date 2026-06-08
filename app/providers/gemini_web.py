import time
from app.providers.base import BaseAIProvider
from app.browser.engine import BrowserEngine
from app.browser.extractor import ResponseExtractor
from app.browser.streamer import DOMStreamer

GEMINI_URL = "https://gemini.google.com/app"

INPUT_SELECTORS = [
    'div[role="textbox"]',
    '[contenteditable="true"]',
    'rich-textarea [contenteditable]',
]

SUBMIT_SELECTORS = [
    'button[aria-label*="enviar"]',
    'button[aria-label*="Send"]',
    'button[aria-label*="Enviar"]',
    'send-button button',
    'button.send-button',
]


class GeminiWebProvider(BaseAIProvider):
    """Provider que acessa o Gemini via navegador autenticado. Multi-turno no mesmo chat."""

    def __init__(self, browser_type: str = "chromium", headless: bool = True):
        self.engine = BrowserEngine(browser_type=browser_type, headless=headless)
        self.engine.navigate(GEMINI_URL)
        time.sleep(3)
        self._extractor = ResponseExtractor(self.engine.page)
        self._streamer = DOMStreamer(self.engine.page)
        self._last_response = ""

    def switch_browser(self, browser_type: str = None, headless: bool = None):
        """Troca o navegador ou modo visual em runtime."""
        self.engine.relaunch(browser_type=browser_type, headless=headless)
        self.engine.navigate(GEMINI_URL)
        time.sleep(3)
        self._extractor = ResponseExtractor(self.engine.page)
        self._streamer = DOMStreamer(self.engine.page)

    def send_message(self, message: str, stream_callback=None):
        """Envia mensagem e aguarda resposta (multi-turno no mesmo chat)."""
        self.engine.ensure_ready()
        page = self.engine.page

        # Foca e preenche o input
        for selector in INPUT_SELECTORS:
            try:
                page.wait_for_selector(selector, timeout=10000)
                page.focus(selector)
                # Limpa conteúdo anterior e digita
                page.fill(selector, "")
                time.sleep(0.2)
                page.fill(selector, message)
                break
            except Exception:
                continue
        else:
            raise RuntimeError("Não foi possível encontrar o campo de input do Gemini")

        time.sleep(0.5)

        # Clica em enviar
        sent = False
        for selector in SUBMIT_SELECTORS:
            try:
                page.click(selector, timeout=3000)
                sent = True
                break
            except Exception:
                continue
        if not sent:
            page.keyboard.press("Enter")

        time.sleep(2)

        # Streaming ou espera
        if stream_callback:
            self._last_response = self._streamer.stream_response(callback=stream_callback)
        else:
            self._extractor.wait_generation_done()
            self._last_response = self._extractor.extract_last_response()

    def get_last_response(self) -> str:
        """Retorna a última resposta extraída."""
        return self._last_response

    # Interface legada (compatibilidade)
    def ask(self, prompt: str) -> str:
        self.send_message(prompt)
        return self._last_response

    def close(self):
        self.engine.close()
