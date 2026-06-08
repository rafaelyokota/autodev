import sys
import threading
import time


class SimpleSpinner:
    def __init__(self, message="Processando"):
        self.message = message
        self.frames = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        """Inicia a animação do spinner em background."""
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._animate, daemon=True)
        self._thread.start()

    def _animate(self):
        idx = 0
        while not self._stop_event.is_set():
            sys.stdout.write(f'\r\033[36m{self.frames[idx]}\033[0m {self.message}...')
            sys.stdout.flush()
            idx = (idx + 1) % len(self.frames)
            time.sleep(0.1)

    def stop(self):
        """Para a animação e limpa a linha."""
        self._stop_event.set()
        if self._thread:
            self._thread.join()
        sys.stdout.write('\r' + ' ' * (len(self.message) + 15) + '\r')
        sys.stdout.flush()

    # Mantém compatibilidade com chamadas antigas
    def step(self):
        self.start()

    def clear(self):
        self.stop()
