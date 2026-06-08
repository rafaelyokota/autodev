import sys
import time
from playwright.sync_api import Page
from app.browser.extractor import ResponseExtractor, GEMINI_RESPONSE_SELECTORS, GEMINI_STOP_SELECTORS


class DOMStreamer:
    """Observa o DOM da IA crescer e imprime em tempo real."""

    def __init__(self, page: Page):
        self.page = page
        self._extractor = ResponseExtractor(page)

    def stream_response(self, callback=None) -> str:
        """
        Observa a resposta sendo gerada e chama callback(novo_texto) a cada chunk.
        Retorna o texto completo ao final.
        Se callback=None, imprime direto no stdout.
        """
        if callback is None:
            callback = lambda chunk: (sys.stdout.write(chunk), sys.stdout.flush())

        last_text = ""
        stable_count = 0

        while True:
            current_text = self._get_current_text()
            if len(current_text) > len(last_text):
                new_part = current_text[len(last_text):]
                callback(new_part)
                last_text = current_text
                stable_count = 0
            else:
                stable_count += 1

            # Se texto estável por 3s e geração parou, termina
            if stable_count > 10 and not self._is_generating():
                break

            # Timeout de segurança: 20s sem mudança
            if stable_count > 60:
                break

            time.sleep(0.3)

        # Pega versão final limpa
        final = self._extractor.extract_last_response()
        return final if final else last_text

    def _get_current_text(self) -> str:
        """Pega o texto atual da última resposta (pode estar incompleto)."""
        for selector in GEMINI_RESPONSE_SELECTORS:
            try:
                locator = self.page.locator(selector).last
                if locator.is_visible(timeout=500):
                    return locator.inner_text(timeout=2000) or ""
            except Exception:
                continue
        return ""

    def _is_generating(self) -> bool:
        """Verifica se a IA ainda está gerando (botão stop visível)."""
        for selector in GEMINI_STOP_SELECTORS:
            try:
                if self.page.locator(selector).is_visible(timeout=500):
                    return True
            except Exception:
                continue
        return False
