import os
import time
from playwright.sync_api import sync_playwright, Page, BrowserContext


BROWSER_TYPES = ("chromium", "firefox", "webkit")


class BrowserEngine:
    """Gerencia lifecycle do Playwright com retry, seleção de browser e modo visual."""

    # Perfis Chrome conhecidos por OS
    CHROME_PROFILES = {
        "linux": os.path.expanduser("~/.config/google-chrome"),
        "linux_chromium": os.path.expanduser("~/.config/chromium"),
        "snap": os.path.expanduser("~/snap/chromium/common/chromium"),
    }

    def __init__(self, browser_type: str = "chromium", headless: bool = True, chrome_profile: str = ""):
        self._browser_type = browser_type if browser_type in BROWSER_TYPES else "chromium"
        self._headless = headless
        self._pw_ctx = sync_playwright()
        self.pw = self._pw_ctx.__enter__()
        self.browser: BrowserContext = None
        self.page: Page = None
        # Se chrome_profile é "local", detecta o perfil do sistema
        if chrome_profile == "local":
            self._user_data_dir = self._detect_local_profile()
        elif chrome_profile:
            self._user_data_dir = chrome_profile
        else:
            self._user_data_dir = os.getenv("CHROME_USER_DATA_DIR", "/chrome-profile")
        self._launch()

    def _detect_local_profile(self) -> str:
        """Detecta o perfil Chrome/Chromium local do sistema."""
        for name, path in self.CHROME_PROFILES.items():
            if os.path.isdir(path):
                return path
        # Fallback
        return os.getenv("CHROME_USER_DATA_DIR", "/chrome-profile")

    @property
    def browser_type(self) -> str:
        return self._browser_type

    @property
    def headless(self) -> bool:
        return self._headless

    def _get_browser_launcher(self):
        if self._browser_type == "firefox":
            return self.pw.firefox
        elif self._browser_type == "webkit":
            return self.pw.webkit
        return self.pw.chromium

    def _launch(self):
        launcher = self._get_browser_launcher()
        # Se modo visual sem display (container), usa Xvfb virtual
        if not self._headless and not os.environ.get("DISPLAY"):
            self._start_xvfb()
        self.browser = launcher.launch_persistent_context(
            user_data_dir=self._user_data_dir,
            headless=self._headless,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        self.page = self.browser.new_page()

    def _start_xvfb(self):
        """Inicia Xvfb se não houver display disponível."""
        import subprocess
        # Checa se já está rodando
        if os.environ.get("DISPLAY"):
            return
        try:
            subprocess.Popen(
                ["Xvfb", ":99", "-screen", "0", "1280x720x24", "-nolisten", "tcp"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            os.environ["DISPLAY"] = ":99"
            import time
            time.sleep(1)
        except FileNotFoundError:
            raise RuntimeError(
                "Modo visual requer Xvfb (não instalado). "
                "Faça rebuild: docker compose build. "
                "Ou use /visual apenas com DISPLAY disponível."
            )

    def relaunch(self, browser_type: str = None, headless: bool = None):
        """Fecha e reabre com novos parâmetros."""
        if browser_type is not None:
            self._browser_type = browser_type
        if headless is not None:
            self._headless = headless
        # Fecha browser e libera lock do perfil
        try:
            self.page.close()
        except Exception:
            pass
        try:
            self.browser.close()
        except Exception:
            pass
        try:
            self._pw_ctx.__exit__(None, None, None)
        except Exception:
            pass
        # Remove lock file se existir
        import glob
        for lock in glob.glob(os.path.join(self._user_data_dir, "SingletonLock")):
            try:
                os.remove(lock)
            except Exception:
                pass
        import time
        time.sleep(1)
        # Reinicia
        self._pw_ctx = sync_playwright()
        self.pw = self._pw_ctx.__enter__()
        self._launch()

    def navigate(self, url: str, timeout: int = 60000):
        for attempt in range(3):
            try:
                self.page.goto(url, wait_until="networkidle", timeout=timeout)
                return
            except Exception:
                if attempt == 2:
                    raise
                self._recover()
                time.sleep(2)

    def _recover(self):
        try:
            self.page.reload(timeout=15000)
        except Exception:
            try:
                self.browser.close()
            except Exception:
                pass
            self._launch()

    def ensure_ready(self):
        try:
            self.page.evaluate("1+1")
        except Exception:
            self._recover()

    def close(self):
        try:
            self.browser.close()
        except Exception:
            pass
        try:
            self._pw_ctx.__exit__(None, None, None)
        except Exception:
            pass
