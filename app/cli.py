import sys
import os
import nest_asyncio
nest_asyncio.apply()

# Suprime tracebacks de KeyboardInterrupt no shutdown
def _silent_exit(exc_type, exc_val, exc_tb):
    if exc_type == KeyboardInterrupt:
        os._exit(0)
    sys.__excepthook__(exc_type, exc_val, exc_tb)

sys.excepthook = _silent_exit

import asyncio
import logging
logging.getLogger("asyncio").setLevel(logging.CRITICAL)

from app.logger import setup_logging, log_user_input, log_ai_response, log_error, log_event
setup_logging()
log_event("CLI iniciado")

import click
from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style
from prompt_toolkit.formatted_text import HTML
from app.utils import SimpleSpinner
from app.agent import AutoDevAgent
from app.providers.web_provider import WebProvider, PROVIDER_CONFIGS

load_dotenv()

HISTORY_FILE = os.environ.get("AUTODEV_HISTORY", "/chrome-profile/.autodev_history")


def load_config() -> dict:
    """Carrega configuração salva via DuckDB."""
    from app.context.database import get_db
    defaults = {"model": "gemini", "browser": "chromium", "headless": True, "auto_approve": False, "streaming": True, "chrome_profile": ""}
    try:
        db = get_db()
        saved = db.get_all_config()
        defaults.update(saved)
    except Exception:
        pass
    return defaults


def save_config(model: str, browser: str, headless: bool, auto_approve: bool, streaming: bool = True, chrome_profile: str = ""):
    """Salva configuração via DuckDB."""
    from app.context.database import get_db
    try:
        db = get_db()
        db.save_all_config({
            "model": model, "browser": browser, "headless": headless,
            "auto_approve": auto_approve, "streaming": streaming, "chrome_profile": chrome_profile,
        })
    except Exception:
        pass

PROMPT_STYLE = Style.from_dict({
    "prompt": "bold ansigreen",
})

COMMANDS = {
    "/menu": "Exibir menu de comandos",
    "/modelo": "Trocar modelo de IA",
    "/browser": "Trocar navegador (chromium/firefox/webkit)",
    "/visual": "Toggle modo visual (janela visível)",
    "/diagnostico": "Auto-checagem (browser, seletores, login)",
    "/checar": "Verificar todos os modelos",
    "/assistente": "Menu de assistentes especializados",
    "/undo": "Restaurar último backup",
    "/snapshots": "Listar backups disponíveis",
    "/status": "Info da sessão atual",
    "/clear": "Limpar tela",
    "/approve": "Toggle auto-approve",
    "/streaming": "Toggle streaming (resposta em tempo real)",
    "/perfil": "Trocar perfil Chrome (local/container/custom)",
    "/novo": "Iniciar novo chat",
    "/conversa": "Gerenciar conversas (listar/criar/trocar/renomear)",
    "/agente": "Gerenciar agentes personalizados (criar/trocar/listar)",
    "/login": "Logar em um provider (abre browser visual)",
    "/mcp": "Gerenciar servidores MCP (listar/adicionar/remover)",
    "/help": "Ajuda rápida",
    "/fila": "Ver/gerenciar fila de comandos",
    "/exec": "Enfileirar comandos (separe com ;;)",
    "/exit": "Encerrar sessão",
}

COMMAND_COMPLETER = WordCompleter(list(COMMANDS.keys()), meta_dict=COMMANDS, sentence=True)
MODEL_NAMES = list(PROVIDER_CONFIGS.keys())
BROWSER_NAMES = ["chromium", "firefox", "webkit"]


def stream_to_terminal(chunk: str):
    from app.context.syntax_highlight import highlight_response
    sys.stdout.write(highlight_response(chunk))
    sys.stdout.flush()


# Referência global para TUI (set no main)
_tui = None


def print_banner(model, browser, visual, auto_approve):
    click.clear()
    click.secho("╔══════════════════════════════════════════════╗", fg="cyan")
    click.secho("║     🤖 AutoDev-CLI v2.0 (Tool Loop Agent)   ║", fg="cyan", bold=True)
    click.secho("╠══════════════════════════════════════════════╣", fg="cyan")
    click.secho(f"║  🧠 Modelo: {PROVIDER_CONFIGS[model]['name']:<32}║", fg="white")
    click.secho(f"║  🌐 Browser: {browser:<31}║", fg="white")
    click.secho(f"║  👁️  Modo: {'visual' if visual else 'headless':<33}║", fg="white")
    click.secho(f"║  🔐 Auto-approve: {'sim' if auto_approve else 'não':<26}║", fg="white")
    click.secho("╠══════════════════════════════════════════════╣", fg="cyan")
    click.secho("║  Tab → autocomplete | /menu → comandos      ║", fg="yellow")
    click.secho("╚══════════════════════════════════════════════╝\n", fg="cyan")


def show_menu():
    click.secho("\n┌─── ⚙️  Comandos Disponíveis ───┐", fg="magenta")
    for cmd, desc in COMMANDS.items():
        click.secho(f"  {cmd:<14} {desc}", fg="white")
    click.secho("└────────────────────────────────┘\n", fg="magenta")


def handle_model_switch(ai_provider, session):
    click.secho("\n  Modelos disponíveis (digite nome ou número, ou busque):", fg="cyan")
    for i, model in enumerate(MODEL_NAMES, 1):
        name = PROVIDER_CONFIGS[model]["name"]
        cur = " ← atual" if model == ai_provider.model else ""
        click.secho(f"  [{i:2}] {model:<14} {name}{cur}", fg="white")

    completer = WordCompleter(MODEL_NAMES + [str(i) for i in range(1, len(MODEL_NAMES)+1)])
    choice = tui.session.prompt(HTML("<ansicyan>  Modelo ou busca: </ansicyan>"), completer=completer).strip().lower()

    # Busca por nome parcial
    new_model = None
    if choice.isdigit() and 1 <= int(choice) <= len(MODEL_NAMES):
        new_model = MODEL_NAMES[int(choice) - 1]
    elif choice in MODEL_NAMES:
        new_model = choice
    else:
        # Busca fuzzy
        matches = [m for m in MODEL_NAMES if choice in m or choice in PROVIDER_CONFIGS[m]["name"].lower()]
        if len(matches) == 1:
            new_model = matches[0]
        elif len(matches) > 1:
            click.secho(f"  Resultados para '{choice}':", fg="cyan")
            for m in matches:
                click.secho(f"    • {m} ({PROVIDER_CONFIGS[m]['name']})", fg="white")
            return
        else:
            click.secho(f"  ❌ Nenhum modelo encontrado para '{choice}'", fg="red")
            return

    if not new_model:
        click.secho("  ❌ Opção inválida", fg="red")
        return
    if new_model == ai_provider.model:
        click.secho("  Já está nesse modelo.", fg="yellow")
        return

    spinner = SimpleSpinner(f"Conectando ao {PROVIDER_CONFIGS[new_model]['name']}")
    spinner.start()
    try:
        ai_provider.switch_model(new_model)
        spinner.stop()
        click.secho(f"  ✅ {PROVIDER_CONFIGS[new_model]['name']}", fg="green")
    except Exception as e:
        spinner.stop()
        click.secho(f"  ❌ {e}", fg="red")


def handle_browser_switch(ai_provider, session):
    completer = WordCompleter(BROWSER_NAMES)
    click.secho(f"\n  Atual: {ai_provider.engine.browser_type}", fg="cyan")
    choice = tui.session.prompt(
        HTML("<ansicyan>  Browser (chromium/firefox/webkit): </ansicyan>"),
        completer=completer,
    ).strip()

    if choice not in BROWSER_NAMES:
        click.secho("  ❌ Opção inválida", fg="red")
        return

    spinner = SimpleSpinner(f"Trocando para {choice}")
    spinner.start()
    try:
        ai_provider.switch_browser(browser_type=choice)
        spinner.stop()
        click.secho(f"  ✅ Browser: {choice}", fg="green")
    except Exception as e:
        spinner.stop()
        click.secho(f"  ❌ {e}", fg="red")


def handle_visual_toggle(ai_provider):
    new_mode = not ai_provider.engine.headless
    label = "headless" if new_mode else "visual"
    spinner = SimpleSpinner(f"Reiniciando em modo {label}")
    spinner.start()
    try:
        ai_provider.switch_browser(headless=new_mode)
        spinner.stop()
        click.secho(f"  ✅ Modo: {label}", fg="green")
    except Exception as e:
        spinner.stop()
        click.secho(f"  ❌ {e}", fg="red")


def show_status(ai_provider, path, auto_approve, agent):
    snaps = agent.backup.list_snapshots()
    click.secho("\n  ┌─── Status ───┐", fg="cyan")
    click.secho(f"  │ 📂 Projeto: {path}", fg="white")
    click.secho(f"  │ 🧠 Modelo: {ai_provider.model_name} ({ai_provider.model})", fg="white")
    click.secho(f"  │ 🌐 Browser: {ai_provider.engine.browser_type}", fg="white")
    click.secho(f"  │ 👁️  Modo: {'headless' if ai_provider.engine.headless else 'visual'}", fg="white")
    click.secho(f"  │ 🔐 Auto-approve: {'sim' if auto_approve else 'não'}", fg="white")
    click.secho(f"  │ 📸 Backups: {len(snaps)}", fg="white")
    click.secho("  └──────────────┘\n", fg="cyan")


def quick_check(ai_provider):
    """Verificação rápida após conectar: input existe e não é tela de login."""
    page = ai_provider.engine.page
    config = ai_provider._config

    login_sels = ['button:has-text("Sign in")', 'button:has-text("Log in")', 'a:has-text("Sign in")', 'button:has-text("Entrar")']
    for sel in login_sels:
        try:
            if page.locator(sel).first.is_visible(timeout=1000):
                click.secho(f"  ⚠️  {config['name']} pede login! Use /login para autenticar.", fg="yellow")
                return
        except Exception:
            continue

    for sel in config["input"]:
        try:
            if page.locator(sel).count() > 0:
                return  # Tudo ok, input encontrado
        except Exception:
            continue
    click.secho(f"  ⚠️  Input não encontrado. Seletores podem estar desatualizados. Use /diagnostico", fg="yellow")


def check_all_models(ai_provider):
    """Verifica rapidamente todos os modelos e reporta status."""
    page = ai_provider.engine.page
    results = {}  # model -> "ok" | "login" | "fail"

    original_url = page.url

    click.secho("\n  🔍 Verificando modelos disponíveis...", fg="cyan")
    for model_id, config in PROVIDER_CONFIGS.items():
        try:
            page.goto(config["url"], wait_until="domcontentloaded", timeout=15000)
            import time
            time.sleep(2)

            # Checa login
            login_sels = ['button:has-text("Sign in")', 'button:has-text("Log in")', 'a:has-text("Sign in")', 'button:has-text("Entrar")']
            needs_login = False
            for sel in login_sels:
                try:
                    if page.locator(sel).first.is_visible(timeout=1500):
                        needs_login = True
                        break
                except Exception:
                    continue

            # Checa input
            has_input = False
            for sel in config["input"]:
                try:
                    if page.locator(sel).count() > 0:
                        has_input = True
                        break
                except Exception:
                    continue

            if has_input:
                status = "login" if needs_login else "ok"
            elif needs_login:
                status = "login"
            else:
                status = "fail"
            results[model_id] = status
        except Exception:
            results[model_id] = "fail"

    # Mostra resultados
    click.secho("\n  ┌─── Modelos ───────────────────────────┐", fg="cyan")
    for model_id, status in results.items():
        name = PROVIDER_CONFIGS[model_id]["name"]
        if status == "ok":
            click.secho(f"  │ ✅ {name:<20} Pronto", fg="green")
        elif status == "login":
            click.secho(f"  │ ⚠️  {name:<20} Precisa login (/login)", fg="yellow")
        else:
            click.secho(f"  │ ❌ {name:<20} Seletores falharam (/diagnostico)", fg="red")
    click.secho("  └────────────────────────────────────────┘\n", fg="cyan")

    # Volta pra URL do modelo ativo
    try:
        page.goto(PROVIDER_CONFIGS[ai_provider.model]["url"], wait_until="domcontentloaded", timeout=15000)
        import time
        time.sleep(2)
    except Exception:
        pass

    return results


@click.command()
@click.option("--path", default="/workspace", help="Caminho do projeto")
@click.option("--model", default=None, type=click.Choice(MODEL_NAMES), help="Modelo de IA")
@click.option("--yes", is_flag=True, help="Auto-aprova comandos")
@click.option("--browser", default=None, type=click.Choice(BROWSER_NAMES))
@click.option("--visual", is_flag=True, default=None, help="Navegador visível")
@click.option("--profile", default=None, help="Perfil Chrome: 'local' (usa seu Chrome) ou caminho")
@click.option("--agent", "agent_name", default=None, help="Iniciar com agente salvo (nome ou id)")
@click.option("--plan", "plan_mode", is_flag=True, help="Modo plan: mostra sem executar")
@click.option("--check", is_flag=True, help="Verificar todos os modelos ao iniciar")
def main(path, model, yes, browser, visual, profile, agent_name, plan_mode, check):
    # TUI init
    from app.tui import TUI
    tui = TUI(history_file=HISTORY_FILE, completer=COMMAND_COMPLETER, project_path="/workspace")

    # Carrega config salva, flags CLI sobrescrevem
    saved = load_config()
    model = model or saved["model"]
    browser = browser or saved["browser"]
    if visual is None:
        headless = saved["headless"]
    else:
        headless = not visual
    auto_approve = yes or saved["auto_approve"] or os.getenv("AUTO_APPROVE", "false").lower() == "true"
    streaming = saved.get("streaming", True)
    chrome_profile = profile or saved.get("chrome_profile", "")

    save_config(model, browser, headless, auto_approve, streaming, chrome_profile)

    print_banner(model, browser, not headless, auto_approve)

    spinner = SimpleSpinner(f"Conectando ao {PROVIDER_CONFIGS[model]['name']}")
    spinner.start()
    try:
        ai_provider = WebProvider(model=model, browser_type=browser, headless=headless, chrome_profile=chrome_profile)
    except Exception as e:
        spinner.stop()
        click.secho(f"❌ Falha: {e}", fg="red")
        sys.exit(1)
    spinner.stop()
    click.secho(f"✅ Conectado ao {ai_provider.model_name}", fg="green")

    # Verificação rápida ou completa
    if check:
        model_status = check_all_models(ai_provider)
        # Fallback se modelo atual não funciona
        if model_status.get(model) == "fail":
            # Tenta encontrar um que funcione
            for fallback_model, status in model_status.items():
                if status == "ok":
                    click.secho(f"  ↪️  Fallback para {PROVIDER_CONFIGS[fallback_model]['name']}", fg="yellow")
                    ai_provider.switch_model(fallback_model)
                    save_config(fallback_model, browser, headless, auto_approve, streaming, chrome_profile)
                    break
    else:
        quick_check(ai_provider)

    # Carrega agente salvo se especificado
    custom_prompt = ""
    if agent_name:
        from app.context.database import get_db
        db = get_db()
        # Busca por id ou nome
        agents_list = db.list_agents()
        found = None
        for a in agents_list:
            if a["id"] == agent_name or a["name"].lower() == agent_name.lower():
                found = db.get_agent(a["id"])
                break
        if found:
            custom_prompt = found.get("system_prompt", "")
            auto_approve = found.get("auto_approve", auto_approve)
            # Troca modelo se diferente
            if found["model"] != ai_provider.model and found["model"] in MODEL_NAMES:
                try:
                    ai_provider.switch_model(found["model"])
                except Exception:
                    pass
            click.secho(f"  🤖 Agente: {found['name']}", fg="magenta")
        else:
            click.secho(f"  ⚠️  Agente '{agent_name}' não encontrado. Usando padrão.", fg="yellow")

    agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve, custom_prompt=custom_prompt)

    # Mostra conversa retomada
    conv_title = agent.conversations.current_title()
    if conv_title:
        msgs = agent.conversations.db.get_conversation_messages(agent.conversations.current_id())
        if msgs:
            click.secho(f"  💬 Retomando: {conv_title} ({len(msgs)} msgs)", fg="cyan")

    tui.update_status(agent="default", model=ai_provider.model, context_pct=0)

    while True:
        try:
            task = tui.prompt()
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as e:
            import traceback
            traceback.print_exc()
            break

        stripped = task.strip().lower()
        if not stripped:
            continue

        if stripped.startswith("/"):
            if stripped in ("/exit", "/sair", "/quit"):
                break
            elif stripped in ("/menu", "/help"):
                show_menu()
            elif stripped == "/modelo":
                handle_model_switch(ai_provider, tui.session)
                quick_check(ai_provider)
                agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve)
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
            elif stripped == "/browser":
                handle_browser_switch(ai_provider, tui.session)
                agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve)
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
            elif stripped == "/visual":
                handle_visual_toggle(ai_provider)
                agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve)
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
            elif stripped == "/diagnostico":
                from app.diagnostics import run_diagnostics
                click.secho("\n  🔍 Executando diagnóstico...\n", fg="cyan")
                results = run_diagnostics(ai_provider)
                fails = sum(1 for r in results if r.status == "fail")
                warns = sum(1 for r in results if r.status == "warn")
                for r in results:
                    color = {"ok": "green", "warn": "yellow", "fail": "red"}[r.status]
                    click.secho(str(r), fg=color)
                click.secho(f"\n  Resumo: {len(results)-fails-warns} ok | {warns} avisos | {fails} falhas\n", fg="cyan")
            elif stripped == "/checar":
                check_all_models(ai_provider)
            elif stripped.startswith("/assistente"):
                CATEGORIES = {
                    "chat": {"icon": "💬", "label": "Chat / Código", "tools": [], "providers": []},
                    "imagem": {"icon": "🖼️", "label": "Geração de Imagens", "tools": [], "providers": []},
                    "slides": {"icon": "📑", "label": "Slides / PPT", "tools": [], "providers": []},
                    "diagrama": {"icon": "📊", "label": "Diagramas / Fluxogramas", "tools": ["mermaid"]},
                    "docs": {"icon": "📄", "label": "Documentos / PDF", "tools": ["pandoc"]},
                }
                # Classifica providers por categoria
                for mid, cfg in PROVIDER_CONFIGS.items():
                    cat = cfg.get("category", "chat")
                    if cat in CATEGORIES:
                        CATEGORIES[cat].setdefault("providers", []).append(mid)

                click.secho("\n  ┌─── 🧩 Assistentes Especializados ───┐", fg="magenta")
                cat_keys = list(CATEGORIES.keys())
                for i, (cat, info) in enumerate(CATEGORIES.items(), 1):
                    providers = info.get("providers", [])
                    tools = info.get("tools", [])
                    items = [PROVIDER_CONFIGS[p]["name"] for p in providers] + [f"[local] {t}" for t in tools]
                    click.secho(f"  [{i}] {info['icon']}  {info['label']}", fg="white")
                    for item in items:
                        click.secho(f"       • {item}", fg="cyan")
                click.secho("  └──────────────────────────────────────┘", fg="magenta")

                completer = WordCompleter([str(i) for i in range(1, len(cat_keys)+1)] + cat_keys)
                choice = tui.session.prompt(HTML("<ansicyan>  Categoria ou número: </ansicyan>"), completer=completer).strip().lower()

                selected_cat = None
                if choice.isdigit() and 1 <= int(choice) <= len(cat_keys):
                    selected_cat = cat_keys[int(choice) - 1]
                elif choice in cat_keys:
                    selected_cat = choice

                if selected_cat:
                    info = CATEGORIES[selected_cat]
                    providers = info.get("providers", [])
                    if providers:
                        click.secho(f"\n  {info['icon']}  {info['label']} — Providers:", fg="cyan")
                        for i, p in enumerate(providers, 1):
                            click.secho(f"    [{i}] {PROVIDER_CONFIGS[p]['name']} ({p})", fg="white")
                        sub = tui.session.prompt(HTML("<ansicyan>  Trocar para: </ansicyan>")).strip()
                        target = None
                        if sub.isdigit() and 1 <= int(sub) <= len(providers):
                            target = providers[int(sub) - 1]
                        elif sub in providers:
                            target = sub
                        if target:
                            spinner = SimpleSpinner(f"Conectando ao {PROVIDER_CONFIGS[target]['name']}")
                            spinner.start()
                            try:
                                ai_provider.switch_model(target)
                                spinner.stop()
                                click.secho(f"  ✅ {PROVIDER_CONFIGS[target]['name']}", fg="green")
                                agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve)
                            except Exception as e:
                                spinner.stop()
                                click.secho(f"  ❌ {e}", fg="red")
                    elif info.get("tools"):
                        click.secho(f"\n  {info['icon']}  {info['label']} — Tools locais já ativas:", fg="cyan")
                        for t in info["tools"]:
                            click.secho(f"    ✅ {t} (use via [ACTION: {t}])", fg="green")
                else:
                    click.secho("  ❌ Opção inválida", fg="red")
            elif stripped == "/undo":
                snaps = agent.backup.list_snapshots()
                if not snaps:
                    click.secho("  Nenhum backup.", fg="yellow")
                else:
                    click.secho(f"  ↩️  Restaurando: {snaps[0]}", fg="cyan")
                    if agent.backup.restore(snaps[0]):
                        click.secho("  ✅ Restaurado", fg="green")
                    else:
                        click.secho("  ❌ Falha", fg="red")
            elif stripped == "/snapshots":
                snaps = agent.backup.list_snapshots()
                if not snaps:
                    click.secho("  Nenhum backup.", fg="yellow")
                else:
                    click.secho(f"\n  📸 Backups ({len(snaps)}):", fg="cyan")
                    for i, s in enumerate(snaps[:10]):
                        mark = " ← recente" if i == 0 else ""
                        click.secho(f"    {i+1}. {s}{mark}", fg="white")
                    click.secho("")
            elif stripped == "/status":
                show_status(ai_provider, path, auto_approve, agent)
            elif stripped == "/clear":
                print_banner(ai_provider.model, ai_provider.engine.browser_type,
                             not ai_provider.engine.headless, auto_approve)
            elif stripped == "/approve":
                auto_approve = not auto_approve
                agent.auto_approve = auto_approve
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
                click.secho(f"  🔐 Auto-approve: {'sim' if auto_approve else 'não'}", fg="green")
            elif stripped == "/streaming":
                streaming = not streaming
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
                click.secho(f"  📡 Streaming: {'ativado' if streaming else 'desativado'}", fg="green")
            elif stripped == "/fila":
                tui.show_queue()
            elif stripped == "/fila limpar":
                tui.queue.clear()
                click.secho("  ✅ Fila limpa", fg="green")
            elif stripped.startswith("/exec "):
                commands_str = task[6:]  # Remove "/exec "
                tui.enqueue(commands_str)
            elif stripped.startswith("/perfil"):
                click.secho(f"\n  Perfil atual: {chrome_profile or 'container (/chrome-profile)'}", fg="cyan")
                click.secho("  Opções:", fg="white")
                click.secho("    [1] container — perfil isolado no Docker", fg="white")
                click.secho("    [2] local     — usa seu Chrome do host (todos os logins)", fg="white")
                click.secho("    [3] custom    — caminho personalizado", fg="white")
                choice = tui.session.prompt(HTML("<ansicyan>  Escolha: </ansicyan>")).strip()
                if choice == "1":
                    chrome_profile = ""
                    click.secho("  ✅ Perfil: container", fg="green")
                elif choice == "2":
                    chrome_profile = "local"
                    click.secho("  ✅ Perfil: Chrome local do host", fg="green")
                elif choice == "3":
                    chrome_profile = tui.session.prompt(HTML("<ansicyan>  Caminho: </ansicyan>")).strip()
                    click.secho(f"  ✅ Perfil: {chrome_profile}", fg="green")
                else:
                    click.secho("  ❌ Inválido", fg="red")
                    continue
                save_config(ai_provider.model, ai_provider.engine.browser_type, ai_provider.engine.headless, auto_approve, streaming, chrome_profile)
                click.secho("  ⚠️  Reinicie o CLI para aplicar o novo perfil.", fg="yellow")
            elif stripped == "/novo":
                spinner = SimpleSpinner("Abrindo novo chat")
                spinner.start()
                try:
                    ai_provider.engine.navigate(PROVIDER_CONFIGS[ai_provider.model]["url"])
                    spinner.stop()
                    conv = agent.conversations.new()
                    click.secho(f"  ✅ Novo chat — Conversa: {conv.title}", fg="green")
                except Exception as e:
                    spinner.stop()
                    click.secho(f"  ❌ {e}", fg="red")
            elif stripped.startswith("/conversa"):
                parts = task.strip().split(maxsplit=2)
                subcmd = parts[1].lower() if len(parts) > 1 else "list"

                if subcmd == "list":
                    convs = agent.conversations.list_all()
                    cur_id = agent.conversations.current_id()
                    if not convs:
                        click.secho("  Nenhuma conversa.", fg="yellow")
                    else:
                        click.secho(f"\n  💬 Conversas ({len(convs)}):", fg="cyan")
                        for i, (cid, title, count) in enumerate(convs[:15], 1):
                            marker = " ← ativa" if cid == cur_id else ""
                            click.secho(f"    [{i:2}] {title} ({count} msgs){marker}", fg="white")
                        click.secho("")

                elif subcmd == "nova":
                    title = parts[2] if len(parts) > 2 else ""
                    agent.conversations.new(title)
                    click.secho(f"  ✅ Criada: {agent.conversations.current_title()}", fg="green")

                elif subcmd == "trocar":
                    convs = agent.conversations.list_all()
                    if not convs:
                        click.secho("  Nenhuma conversa.", fg="yellow")
                    else:
                        for i, (cid, title, count) in enumerate(convs[:15], 1):
                            click.secho(f"    [{i}] {title} ({count} msgs)", fg="white")
                        choice = tui.session.prompt(HTML("<ansicyan>  Número: </ansicyan>")).strip()
                        if choice.isdigit() and 1 <= int(choice) <= len(convs):
                            target_id = convs[int(choice)-1][0]
                            if agent.conversations.switch(target_id):
                                click.secho(f"  ✅ Trocou para: {agent.conversations.current_title()}", fg="green")
                                click.secho("  📋 Contexto será enviado na próxima mensagem.", fg="cyan")

                elif subcmd == "renomear":
                    cur_id = agent.conversations.current_id()
                    if cur_id:
                        new_title = parts[2] if len(parts) > 2 else tui.session.prompt(HTML("<ansicyan>  Novo título: </ansicyan>")).strip()
                        agent.conversations.rename(cur_id, new_title)
                        click.secho(f"  ✅ Renomeada: {new_title}", fg="green")

                elif subcmd == "apagar":
                    convs = agent.conversations.list_all()
                    for i, (cid, title, count) in enumerate(convs[:15], 1):
                        click.secho(f"    [{i}] {title}", fg="white")
                    choice = tui.session.prompt(HTML("<ansicyan>  Apagar qual? </ansicyan>")).strip()
                    if choice.isdigit() and 1 <= int(choice) <= len(convs):
                        agent.conversations.delete(convs[int(choice)-1][0])
                        click.secho("  ✅ Apagada", fg="green")

                else:
                    click.secho("  Uso:", fg="yellow")
                    click.secho("    /conversa list         — listar todas", fg="white")
                    click.secho("    /conversa nova [título] — criar nova", fg="white")
                    click.secho("    /conversa trocar       — trocar para outra", fg="white")
                    click.secho("    /conversa renomear [nome] — renomear ativa", fg="white")
                    click.secho("    /conversa apagar       — apagar uma conversa", fg="white")
            elif stripped.startswith("/agente"):
                from app.context.database import get_db
                db = get_db()
                parts = task.strip().split(maxsplit=2)
                subcmd = parts[1].lower() if len(parts) > 1 else "list"

                if subcmd == "list":
                    agents_list = db.list_agents()
                    if not agents_list:
                        click.secho("  Nenhum agente salvo. Use /agente criar", fg="yellow")
                    else:
                        click.secho(f"\n  🤖 Agentes ({len(agents_list)}):", fg="cyan")
                        for i, a in enumerate(agents_list, 1):
                            click.secho(f"    [{i}] {a['name']} — {a['description']} (IA: {a['model']})", fg="white")
                        click.secho("")

                elif subcmd == "criar":
                    click.secho("\n  🤖 Criar novo agente:", fg="cyan")
                    name = tui.session.prompt(HTML("<ansicyan>  Nome: </ansicyan>")).strip()
                    if not name:
                        click.secho("  ❌ Nome obrigatório", fg="red")
                    else:
                        desc = tui.session.prompt(HTML("<ansicyan>  Descrição: </ansicyan>")).strip()
                        click.secho(f"  IA padrão (atual: {ai_provider.model}):", fg="white")
                        model_choice = tui.session.prompt(HTML("<ansicyan>  Modelo [{model}]: </ansicyan>".format(model=ai_provider.model)),
                                                      completer=WordCompleter(MODEL_NAMES)).strip()
                        agent_model = model_choice if model_choice in MODEL_NAMES else ai_provider.model
                        click.secho("  System prompt (instruções específicas do agente):", fg="white")
                        click.secho("  (Enter vazio = usar prompt padrão)", fg="white")
                        prompt_text = tui.session.prompt(HTML("<ansicyan>  Prompt: </ansicyan>")).strip()
                        approve = tui.session.prompt(HTML("<ansicyan>  Auto-approve? (s/n) [n]: </ansicyan>")).strip().lower() == "s"

                        agent_id = name.lower().replace(" ", "_")
                        db.create_agent(agent_id, name, desc, agent_model, prompt_text, [], approve)
                        click.secho(f"  ✅ Agente '{name}' criado (id: {agent_id})", fg="green")

                elif subcmd == "usar":
                    agents_list = db.list_agents()
                    if not agents_list:
                        click.secho("  Nenhum agente salvo.", fg="yellow")
                    else:
                        for i, a in enumerate(agents_list, 1):
                            click.secho(f"    [{i}] {a['name']} (IA: {a['model']})", fg="white")
                        choice = tui.session.prompt(HTML("<ansicyan>  Número: </ansicyan>")).strip()
                        if choice.isdigit() and 1 <= int(choice) <= len(agents_list):
                            selected = db.get_agent(agents_list[int(choice)-1]["id"])
                            if selected:
                                # Troca modelo se diferente
                                if selected["model"] != ai_provider.model and selected["model"] in MODEL_NAMES:
                                    spinner = SimpleSpinner(f"Trocando para {PROVIDER_CONFIGS[selected['model']]['name']}")
                                    spinner.start()
                                    try:
                                        ai_provider.switch_model(selected["model"])
                                        spinner.stop()
                                    except Exception as e:
                                        spinner.stop()
                                        click.secho(f"  ⚠️  Modelo falhou: {e}. Mantendo atual.", fg="yellow")
                                # Recria agent com prompt customizado
                                agent = AutoDevAgent(
                                    ai_provider=ai_provider, project_path=path,
                                    auto_approve=selected.get("auto_approve", auto_approve),
                                    custom_prompt=selected.get("system_prompt", ""),
                                )
                                click.secho(f"  ✅ Agente ativo: {selected['name']} (IA: {ai_provider.model})", fg="green")

                elif subcmd == "apagar":
                    agents_list = db.list_agents()
                    for i, a in enumerate(agents_list, 1):
                        click.secho(f"    [{i}] {a['name']}", fg="white")
                    choice = tui.session.prompt(HTML("<ansicyan>  Apagar qual? </ansicyan>")).strip()
                    if choice.isdigit() and 1 <= int(choice) <= len(agents_list):
                        db.delete_agent(agents_list[int(choice)-1]["id"])
                        click.secho("  ✅ Apagado", fg="green")

                elif subcmd == "padrao":
                    # Volta para agente padrão
                    agent = AutoDevAgent(ai_provider=ai_provider, project_path=path, auto_approve=auto_approve)
                    click.secho("  ✅ Voltou para agente padrão", fg="green")

                else:
                    click.secho("  Uso:", fg="yellow")
                    click.secho("    /agente list     — listar agentes salvos", fg="white")
                    click.secho("    /agente criar    — criar novo agente", fg="white")
                    click.secho("    /agente usar     — ativar um agente", fg="white")
                    click.secho("    /agente apagar   — remover agente", fg="white")
                    click.secho("    /agente padrao   — voltar ao agente padrão", fg="white")
                    click.secho("\n  Exemplo:", fg="cyan")
                    click.secho("    /agente criar → 'DevOps Expert' com Gemini + prompt específico", fg="white")
            elif stripped == "/login":
                click.secho("\n  Escolha o provider para logar:", fg="cyan")
                for i, m in enumerate(MODEL_NAMES, 1):
                    click.secho(f"  [{i}] {m:<12} {PROVIDER_CONFIGS[m]['name']}", fg="white")
                completer = WordCompleter(MODEL_NAMES + [str(i) for i in range(1, len(MODEL_NAMES)+1)])
                choice = tui.session.prompt(HTML("<ansicyan>  Provider: </ansicyan>"), completer=completer).strip()
                login_model = None
                if choice.isdigit() and 1 <= int(choice) <= len(MODEL_NAMES):
                    login_model = MODEL_NAMES[int(choice) - 1]
                elif choice in MODEL_NAMES:
                    login_model = choice
                if not login_model:
                    click.secho("  ❌ Inválido", fg="red")
                else:
                    click.secho(f"  Abrindo {PROVIDER_CONFIGS[login_model]['name']} em modo visual...", fg="yellow")
                    click.secho("  Faça login no browser. Cookies serão salvos automaticamente.", fg="yellow")
                    from app.browser.engine import BrowserEngine
                    try:
                        login_engine = BrowserEngine(browser_type="chromium", headless=False)
                        login_engine.navigate(PROVIDER_CONFIGS[login_model]["url"])
                        input(click.style("  Pressione Enter quando terminar o login... ", fg="green"))
                        login_engine.close()
                        click.secho(f"  ✅ Login salvo para {PROVIDER_CONFIGS[login_model]['name']}", fg="green")
                    except Exception as e:
                        click.secho(f"  ❌ {e}", fg="red")
            elif stripped.startswith("/mcp"):
                from app.mcp.config import list_servers, add_server, remove_server, MCP_PRESETS, add_from_preset
                parts = stripped.split()
                subcmd = parts[1] if len(parts) > 1 else "list"

                if subcmd == "list":
                    servers = list_servers()
                    if not servers:
                        click.secho("  Nenhum servidor MCP configurado.", fg="yellow")
                        click.secho("  Use /mcp presets para ver opções prontas", fg="white")
                    else:
                        click.secho(f"\n  🔌 Servidores MCP ({len(servers)}):", fg="cyan")
                        for name, cfg in servers.items():
                            cmd = f"{cfg['command']} {' '.join(cfg.get('args', []))}"
                            click.secho(f"    • {name}: {cmd}", fg="white")
                        status = agent.mcp.get_status()
                        if status:
                            click.secho(f"\n  🛠️  Tools ativas:", fg="cyan")
                            for srv, tools in status.items():
                                for t in tools:
                                    click.secho(f"    • mcp_{srv}_{t}", fg="green")
                        click.secho("")

                elif subcmd == "presets":
                    click.secho("\n  📦 MCP Presets disponíveis:", fg="cyan")
                    for i, (name, info) in enumerate(MCP_PRESETS.items(), 1):
                        env_note = " (requer env)" if info.get("env") else ""
                        click.secho(f"    [{i:2}] {name:<20} {info['description']}{env_note}", fg="white")
                    click.secho("\n  Instale com: /mcp install <nome>", fg="yellow")
                    click.secho("")

                elif subcmd == "install" and len(parts) >= 3:
                    preset_name = parts[2]
                    if preset_name.isdigit():
                        idx = int(preset_name) - 1
                        keys = list(MCP_PRESETS.keys())
                        if 0 <= idx < len(keys):
                            preset_name = keys[idx]
                    if preset_name in MCP_PRESETS:
                        # Pede env vars se necessário
                        env_vars = MCP_PRESETS[preset_name].get("env", {})
                        env_overrides = {}
                        for key, default in env_vars.items():
                            if not default:
                                val = tui.session.prompt(HTML(f"<ansicyan>  {key}: </ansicyan>")).strip()
                                if val:
                                    env_overrides[key] = val
                        add_from_preset(preset_name, env_overrides)
                        click.secho(f"  ✅ '{preset_name}' instalado. Use /mcp reload para ativar.", fg="green")
                    else:
                        click.secho(f"  ❌ Preset '{preset_name}' não encontrado. Use /mcp presets", fg="red")

                elif subcmd == "add" and len(parts) >= 4:
                    name = parts[2]
                    command = parts[3]
                    args = parts[4:] if len(parts) > 4 else []
                    add_server(name, command, args)
                    click.secho(f"  ✅ Servidor '{name}' adicionado. Use /mcp reload.", fg="green")

                elif subcmd == "remove" and len(parts) >= 3:
                    name = parts[2]
                    remove_server(name)
                    click.secho(f"  ✅ Servidor '{name}' removido.", fg="green")

                elif subcmd == "reload":
                    agent.mcp.close_all()
                    errors = agent.mcp.connect_all()
                    count = agent.mcp.register_tools(agent.registry)
                    click.secho(f"  🔌 Recarregado: {count} tools", fg="green")
                    for err in errors:
                        click.secho(f"  ⚠️  {err}", fg="yellow")

                else:
                    click.secho("  Uso:", fg="yellow")
                    click.secho("    /mcp list              — servidores e tools ativos", fg="white")
                    click.secho("    /mcp presets           — ver presets disponíveis", fg="white")
                    click.secho("    /mcp install <nome>    — instalar preset", fg="white")
                    click.secho("    /mcp add nome cmd args — adicionar manual", fg="white")
                    click.secho("    /mcp remove nome       — remover servidor", fg="white")
                    click.secho("    /mcp reload            — reconectar e carregar tools", fg="white")
            else:
                click.secho(f"  ❓ Desconhecido. /menu para ver opções.", fg="yellow")
            continue

        if stripped in ("sair", "exit", "quit"):
            break

        # Resolve @arquivo — injeta conteúdo do arquivo no prompt
        import re as _re
        at_matches = _re.findall(r'@([\w./\-]+)', task)
        if at_matches:
            context_parts = []
            for ref in at_matches:
                filepath = os.path.join(path, ref)
                if os.path.isfile(filepath):
                    try:
                        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                            content = f.read()[:3000]
                        context_parts.append(f"[Conteúdo de {ref}]:\n{content}")
                        task = task.replace(f"@{ref}", ref)
                    except Exception:
                        pass
            if context_parts:
                task = task + "\n\nCONTEXTO ANEXADO:\n" + "\n---\n".join(context_parts)

        click.secho("─── Resposta ───", fg="blue")
        try:
            callback = stream_to_terminal if streaming else None
            agent.execute_task(task, stream_callback=callback, plan_mode=plan_mode)
        except Exception as e:
            log_error(f"Erro na tarefa: {task}", exc=e)
            click.secho(f"\n❌ Erro: {e}", fg="red")
        # Atualiza status bar
        msgs = agent.conversations.db.get_conversation_messages(agent.conversations.current_id()) if agent.conversations.current_id() else []
        context_chars = sum(len(m.get("content", "")) for m in msgs)
        tui.update_status(model=ai_provider.model, context_pct=min(100, int(context_chars / 80)))
        click.secho("────────────────", fg="blue")

    click.secho("👋 Encerrando...", fg="cyan")
    import warnings
    warnings.filterwarnings("ignore")
    try:
        ai_provider.close()
    except Exception:
        pass
    os._exit(0)


if __name__ == "__main__":
    main()
