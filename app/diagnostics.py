"""
Módulo de auto-diagnóstico do AutoDev-CLI.
Verifica cada componente e identifica o que está quebrando.
"""
import time


class DiagnosticResult:
    def __init__(self, component: str, status: str, detail: str = ""):
        self.component = component
        self.status = status  # "ok", "warn", "fail"
        self.detail = detail

    def __str__(self):
        icons = {"ok": "✅", "warn": "⚠️", "fail": "❌"}
        icon = icons.get(self.status, "❓")
        line = f"  {icon} {self.component}"
        if self.detail:
            line += f" — {self.detail}"
        return line


def run_diagnostics(ai_provider) -> list[DiagnosticResult]:
    """Executa bateria de testes de diagnóstico no provider ativo."""
    results = []

    # 1. Browser engine
    results.append(_check_browser(ai_provider))

    # 2. Página carregou
    results.append(_check_page_loaded(ai_provider))

    # 3. Seletores de input
    results.append(_check_input_selector(ai_provider))

    # 4. Seletores de submit
    results.append(_check_submit_selector(ai_provider))

    # 5. Seletores de resposta
    results.append(_check_response_selector(ai_provider))

    # 6. Login/sessão ativa
    results.append(_check_session(ai_provider))

    # 7. Lógica do agent (importações)
    results.append(_check_agent_logic())

    # 8. Tools funcionando
    results.append(_check_tools())

    return results


def _check_browser(provider) -> DiagnosticResult:
    try:
        provider.engine.page.evaluate("1+1")
        return DiagnosticResult("Browser Engine", "ok", f"{provider.engine.browser_type} respondendo")
    except Exception as e:
        return DiagnosticResult("Browser Engine", "fail", f"Não responde: {e}")


def _check_page_loaded(provider) -> DiagnosticResult:
    try:
        url = provider.engine.page.url
        expected = provider._config["url"]
        if expected.split("//")[1].split("/")[0] in url:
            return DiagnosticResult("Página", "ok", f"URL: {url[:60]}")
        return DiagnosticResult("Página", "warn", f"URL inesperada: {url[:60]}")
    except Exception as e:
        return DiagnosticResult("Página", "fail", str(e))


def _check_input_selector(provider) -> DiagnosticResult:
    page = provider.engine.page
    for selector in provider._config["input"]:
        try:
            if page.locator(selector).count() > 0:
                return DiagnosticResult("Input (textarea)", "ok", f"Encontrado: {selector}")
        except Exception:
            continue
    return DiagnosticResult(
        "Input (textarea)", "fail",
        f"Nenhum seletor funcionou. Seletores testados: {provider._config['input']}"
    )


def _check_submit_selector(provider) -> DiagnosticResult:
    page = provider.engine.page
    for selector in provider._config["submit"]:
        try:
            if page.locator(selector).count() > 0:
                return DiagnosticResult("Botão Submit", "ok", f"Encontrado: {selector}")
        except Exception:
            continue
    return DiagnosticResult(
        "Botão Submit", "warn",
        f"Não encontrado (fallback: Enter). Testados: {provider._config['submit']}"
    )


def _check_response_selector(provider) -> DiagnosticResult:
    page = provider.engine.page
    for selector in provider._config["response"]:
        try:
            if page.locator(selector).count() > 0:
                return DiagnosticResult("Seletor de Resposta", "ok", f"Encontrado: {selector}")
        except Exception:
            continue
    # Pode ser normal se não há resposta ainda
    return DiagnosticResult(
        "Seletor de Resposta", "warn",
        "Nenhum encontrado (normal se não há mensagens ainda)"
    )


def _check_session(provider) -> DiagnosticResult:
    """Verifica se há indicadores de login ativo."""
    page = provider.engine.page
    # Indicadores genéricos de que NÃO está logado
    login_indicators = [
        'button:has-text("Sign in")',
        'button:has-text("Log in")',
        'a:has-text("Sign in")',
        'button:has-text("Entrar")',
    ]
    for selector in login_indicators:
        try:
            if page.locator(selector).count() > 0:
                return DiagnosticResult(
                    "Sessão/Login", "fail",
                    "Botão de login visível — sessão expirada ou não logado"
                )
        except Exception:
            continue
    return DiagnosticResult("Sessão/Login", "ok", "Sem indicadores de logout")


def _check_agent_logic() -> DiagnosticResult:
    """Verifica se os imports do agent funcionam."""
    try:
        from app.agent import AutoDevAgent, SYSTEM_PROMPT
        from app.tools.base import ToolRegistry
        assert "TOOLS DISPONÍVEIS" in SYSTEM_PROMPT
        return DiagnosticResult("Agent Logic", "ok", "Imports e prompt OK")
    except Exception as e:
        return DiagnosticResult("Agent Logic", "fail", str(e))


def _check_tools() -> DiagnosticResult:
    """Verifica se todas as tools instanciam corretamente."""
    try:
        from app.tools.file_read import FileReadTool
        from app.tools.file_write import FileWriteTool
        from app.tools.shell import ShellTool
        from app.tools.search import SearchTool
        from app.tools.git import GitTool
        from app.tools.backup import BackupManager

        # Testa instanciação
        FileReadTool("/tmp")
        FileWriteTool("/tmp")
        ShellTool("/tmp")
        SearchTool("/tmp")
        GitTool("/tmp")
        BackupManager("/tmp")
        return DiagnosticResult("Tools", "ok", "Todas as 6 tools instanciaram")
    except Exception as e:
        return DiagnosticResult("Tools", "fail", str(e))
