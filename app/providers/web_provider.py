import time
from app.providers.base import BaseAIProvider
from app.browser.engine import BrowserEngine
from app.browser.extractor import ResponseExtractor, GEMINI_STOP_SELECTORS
from app.browser.streamer import DOMStreamer


# Configuração de cada modelo — URL, seletores de input, submit, stop, resposta
PROVIDER_CONFIGS = {
    "gemini": {
        "name": "Google Gemini",
        "url": "https://gemini.google.com/app",
        "input": ['div[role="textbox"]', '[contenteditable="true"]', 'rich-textarea [contenteditable]'],
        "submit": ['button[aria-label*="enviar"]', 'button[aria-label*="Send"]', 'send-button button'],
        "stop": ['button[aria-label*="parar"]', 'button[aria-label*="Stop"]', 'button[aria-label*="Parar"]'],
        "response": [
            'model-response .markdown', 'model-response message-content',
            'div[data-author="model"] .markdown', 'message-content',
        ],
    },
    "chatgpt": {
        "name": "ChatGPT",
        "url": "https://chatgpt.com",
        "input": ['#prompt-textarea', 'div[contenteditable="true"]', 'textarea'],
        "submit": ['button[data-testid="send-button"]', 'button[aria-label="Send"]'],
        "stop": ['button[aria-label="Stop"]', 'button[data-testid="stop-button"]'],
        "response": [
            '[data-message-author-role="assistant"] .markdown',
            '[data-message-author-role="assistant"]',
            '.agent-turn .markdown',
        ],
    },
    "claude": {
        "name": "Claude AI",
        "url": "https://claude.ai/new",
        "input": ['div[contenteditable="true"]', '.ProseMirror', 'fieldset [contenteditable]'],
        "submit": ['button[aria-label="Send Message"]', 'button[aria-label*="Send"]'],
        "stop": ['button[aria-label="Stop"]', 'button:has-text("Stop")'],
        "response": [
            '[data-is-streaming] .markdown', '.font-claude-message .markdown',
            '.font-claude-message', '[data-testid="chat-message-content"]',
        ],
    },
    "deepseek": {
        "name": "DeepSeek",
        "url": "https://chat.deepseek.com",
        "input": ['#chat-input', 'textarea', 'div[contenteditable="true"]', '[class*="chat-input"]'],
        "submit": ['button[class*="send"]', 'button[aria-label*="Send"]', 'div[class*="send-btn"]'],
        "stop": ['button[class*="stop"]', 'button[aria-label*="Stop"]', 'div[class*="stop"]'],
        "response": ['.markdown-body:last-of-type', 'div[class*="message-content"]:last-of-type', 'div[class*="answer"]:last-of-type'],
    },
    "copilot": {
        "name": "Microsoft Copilot",
        "url": "https://copilot.microsoft.com",
        "input": ['textarea', '#searchbox', '[contenteditable="true"]'],
        "submit": ['button[aria-label*="Submit"]', 'button[aria-label*="Send"]', 'button.submit'],
        "stop": ['button[aria-label*="Stop"]'],
        "response": ['.ac-textBlock', '.response-content', '[data-content]'],
    },
    "perplexity": {
        "name": "Perplexity AI",
        "url": "https://www.perplexity.ai",
        "input": ['textarea', 'div[contenteditable="true"]', '[placeholder*="Ask"]'],
        "submit": ['button[aria-label*="Submit"]', 'button[aria-label*="Send"]', 'button svg'],
        "stop": ['button[aria-label*="Stop"]'],
        "response": ['.prose:last-of-type', '[class*="answer"]:last-of-type', '.markdown-content:last-of-type'],
    },
    "phind": {
        "name": "Phind (Dev)",
        "url": "https://www.phind.com",
        "input": ['textarea', '[name="q"]', 'div[contenteditable="true"]'],
        "submit": ['button[type="submit"]', 'button[aria-label*="Search"]', 'button svg'],
        "stop": ['button:has-text("Stop")'],
        "response": ['.answer-text:last-of-type', '.markdown-content:last-of-type', '[class*="result"]:last-of-type'],
    },
    "mistral": {
        "name": "Mistral Le Chat",
        "url": "https://chat.mistral.ai/chat",
        "input": ['textarea', 'div[contenteditable="true"]', '[role="textbox"]'],
        "submit": ['button[aria-label*="Send"]', 'button[type="submit"]', 'button svg'],
        "stop": ['button[aria-label*="Stop"]', 'button:has-text("Stop")'],
        "response": ['.prose:last-of-type', '[class*="message-content"]:last-of-type', '.markdown:last-of-type'],
    },
    "huggingchat": {
        "name": "HuggingChat",
        "url": "https://huggingface.co/chat",
        "input": ['textarea', 'div[contenteditable="true"]'],
        "submit": ['button[type="submit"]', 'button[aria-label*="Send"]'],
        "stop": ['button:has-text("Stop")'],
        "response": ['.prose:last-of-type', '.message-content:last-of-type', '[class*="assistant"]:last-of-type .markdown'],
    },
    "you": {
        "name": "You.com",
        "url": "https://you.com/chat",
        "input": ['textarea', '#chat-input', 'div[contenteditable="true"]'],
        "submit": ['button[aria-label*="Send"]', 'button[type="submit"]'],
        "stop": ['button[aria-label*="Stop"]'],
        "response": ['[class*="answer"]:last-of-type', '.markdown-content:last-of-type', '[data-testid*="message"]:last-of-type'],
    },
    "groq": {
        "name": "Groq (Ultra Rápido)",
        "url": "https://groq.com",
        "input": ['textarea', 'div[contenteditable="true"]', '[role="textbox"]'],
        "submit": ['button[aria-label*="Send"]', 'button[type="submit"]'],
        "stop": ['button[aria-label*="Stop"]'],
        "response": ['.prose:last-of-type', '.markdown:last-of-type', '[class*="message"]:last-of-type'],
        "category": "chat",
    },
    "bing_image": {
        "name": "Bing Image Creator (DALL-E 3)",
        "url": "https://www.bing.com/images/create",
        "input": ['textarea', '#sb_form_q', 'input[name="q"]', '#create_img_input'],
        "submit": ['button[type="submit"]', '#create_btn_c', 'a#gi_btn'],
        "stop": [],
        "response": ['.img_cont img', '.mimg img', 'img[class*="mimg"]'],
        "category": "imagem",
    },
    "gamma": {
        "name": "Gamma (Slides/PPT)",
        "url": "https://gamma.app/create",
        "input": ['textarea', 'div[contenteditable="true"]', '[placeholder*="Describe"]', '[placeholder*="topic"]'],
        "submit": ['button:has-text("Generate")', 'button:has-text("Create")', 'button[type="submit"]'],
        "stop": ['[class*="loading"]', '[class*="spinner"]'],
        "response": ['[class*="preview"]', '[class*="result"]', '.generated-content'],
        "category": "slides",
    },
    "playground_ai": {
        "name": "Playground AI (Imagens)",
        "url": "https://playground.com/create",
        "input": ['textarea', 'div[contenteditable="true"]', '[placeholder*="Describe"]'],
        "submit": ['button:has-text("Generate")', 'button[type="submit"]'],
        "stop": ['[class*="loading"]', '[class*="progress"]'],
        "response": ['img[class*="generated"]', '[class*="result"] img', '.image-output img'],
        "category": "imagem",
    },
}

class WebProvider(BaseAIProvider):
    """Provider genérico que acessa qualquer IA via navegador usando seletores configuráveis."""

    def __init__(self, model: str = "gemini", browser_type: str = "chromium", headless: bool = True, chrome_profile: str = ""):
        self._model = model
        self._config = PROVIDER_CONFIGS.get(model, PROVIDER_CONFIGS["gemini"])
        self.engine = BrowserEngine(browser_type=browser_type, headless=headless, chrome_profile=chrome_profile)
        self._navigate_to_model()
        self._last_response = ""

    @property
    def model(self) -> str:
        return self._model

    @property
    def model_name(self) -> str:
        return self._config["name"]

    def _navigate_to_model(self):
        self.engine.navigate(self._config["url"])
        time.sleep(3)

    def switch_model(self, model: str):
        """Troca de modelo mantendo o mesmo browser."""
        if model not in PROVIDER_CONFIGS:
            raise ValueError(f"Modelo '{model}' não suportado. Disponíveis: {list(PROVIDER_CONFIGS.keys())}")
        self._model = model
        self._config = PROVIDER_CONFIGS[model]
        self._navigate_to_model()

    def switch_browser(self, browser_type: str = None, headless: bool = None):
        self.engine.relaunch(browser_type=browser_type, headless=headless)
        self._navigate_to_model()

    def send_message(self, message: str, stream_callback=None):
        self.engine.ensure_ready()
        page = self.engine.page

        # Detecta tela de login
        self._check_login(page)

        # Input
        for selector in self._config["input"]:
            try:
                page.wait_for_selector(selector, timeout=10000)
                page.focus(selector)
                page.fill(selector, "")
                time.sleep(0.2)
                page.fill(selector, message)
                break
            except Exception:
                continue
        else:
            # Checa login novamente — pode ser a razão do input não existir
            self._check_login(page)
            raise RuntimeError(f"Input não encontrado em {self._config['name']}")

        time.sleep(0.5)

        # Submit
        sent = False
        for selector in self._config["submit"]:
            try:
                page.click(selector, timeout=3000)
                sent = True
                break
            except Exception:
                continue
        if not sent:
            page.keyboard.press("Enter")

        time.sleep(0.5)

        # Espera resposta
        if stream_callback:
            self._last_response = self._stream_response(stream_callback)
        else:
            self._wait_done()
            self._last_response = self._extract_response()

    def get_last_response(self) -> str:
        return self._last_response

    def close(self):
        self.engine.close()

    def _wait_done(self):
        """Espera geração terminar — otimizado para mínima latência."""
        page = self.engine.page
        # Tenta detectar botão stop (indica que está gerando)
        for selector in self._config["stop"]:
            try:
                page.wait_for_selector(selector, state="visible", timeout=2000)
                # Está gerando — espera parar
                page.wait_for_selector(selector, state="detached", timeout=180000)
                return
            except Exception:
                continue
        # Sem botão stop — polling rápido até resposta aparecer e estabilizar
        last = ""
        for _ in range(20):
            current = self._extract_response()
            if current and len(current) > 5 and current == last:
                return  # Resposta estável
            last = current
            time.sleep(0.3)

    def _extract_response(self) -> str:
        """Extrai última resposta."""
        page = self.engine.page
        for selector in self._config["response"]:
            try:
                locator = page.locator(selector).last
                if locator.is_visible(timeout=2000):
                    text = locator.inner_text(timeout=5000)
                    if text and len(text.strip()) > 5:
                        return text.strip()
            except Exception:
                continue
        return ""

    def _stream_response(self, callback) -> str:
        """Streaming via polling do DOM."""
        import sys
        page = self.engine.page
        last_text = ""
        stable_count = 0

        while True:
            current = self._extract_response()
            if len(current) > len(last_text):
                callback(current[len(last_text):])
                last_text = current
                stable_count = 0
            else:
                stable_count += 1
            if stable_count > 10 and not self._is_generating():
                break
            if stable_count > 60:
                break
            time.sleep(0.3)

        final = self._extract_response()
        return final if final else last_text

    def _is_generating(self) -> bool:
        page = self.engine.page
        for selector in self._config["stop"]:
            try:
                if page.locator(selector).is_visible(timeout=500):
                    return True
            except Exception:
                continue
        return False

    def _check_login(self, page):
        """Detecta tela de login e avisa (não bloqueia — alguns providers funcionam sem login)."""
        login_selectors = [
            'button:has-text("Sign in")', 'button:has-text("Log in")',
            'button:has-text("Entrar")', 'a:has-text("Sign in")',
            'a:has-text("Log in")', 'input[type="email"]',
            'input[name="identifier"]', '[data-testid="login"]',
        ]
        for sel in login_selectors:
            try:
                if page.locator(sel).first.is_visible(timeout=1000):
                    print(f"  ⚠️  {self._config['name']} sugere login (pode funcionar sem). Use /login se necessário.")
                    return
            except RuntimeError:
                raise
            except Exception:
                continue
