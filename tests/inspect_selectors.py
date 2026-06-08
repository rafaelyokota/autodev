#!/usr/bin/env python3
"""
Inspeciona o DOM de um provider para encontrar seletores corretos.
Abre o site em modo visual e testa candidatos de input/submit/response.

Uso:
  docker compose run --rm autodev python /app/tests/inspect_selectors.py --model deepseek --visual
"""
import sys
import os
import time
import argparse

sys.path.insert(0, "/app")

from app.browser.engine import BrowserEngine
from app.providers.web_provider import PROVIDER_CONFIGS


def inspect(model: str, headless: bool):
    config = PROVIDER_CONFIGS[model]
    print(f"\n🔍 Inspecionando: {config['name']} ({config['url']})\n")

    engine = BrowserEngine(browser_type="chromium", headless=headless)
    engine.navigate(config["url"])
    time.sleep(5)

    page = engine.page
    print(f"  URL atual: {page.url}\n")

    # Testa seletores de input
    print("  ── Input Selectors ──")
    for sel in config["input"]:
        try:
            count = page.locator(sel).count()
            status = "✅" if count > 0 else "❌"
            print(f"  {status} '{sel}' → {count} elementos")
        except Exception as e:
            print(f"  ❌ '{sel}' → erro: {e}")

    # Busca genérica de inputs
    print("\n  ── Candidatos encontrados no DOM ──")
    generic_inputs = [
        'textarea', 'div[contenteditable="true"]', '[role="textbox"]',
        '[class*="input"]', '[class*="editor"]', '[class*="chat-input"]',
        '[data-testid*="input"]', '.ProseMirror',
    ]
    for sel in generic_inputs:
        try:
            count = page.locator(sel).count()
            if count > 0:
                # Tenta pegar mais info
                first = page.locator(sel).first
                tag = first.evaluate("el => el.tagName")
                classes = first.evaluate("el => el.className")[:60]
                print(f"  🔎 '{sel}' → {count}x | tag={tag} class=\"{classes}\"")
        except Exception:
            pass

    # Testa seletores de submit
    print("\n  ── Submit Selectors ──")
    for sel in config["submit"]:
        try:
            count = page.locator(sel).count()
            status = "✅" if count > 0 else "❌"
            print(f"  {status} '{sel}' → {count} elementos")
        except Exception as e:
            print(f"  ❌ '{sel}' → erro: {e}")

    # Busca genérica de botões
    print("\n  ── Botões encontrados ──")
    generic_buttons = [
        'button[class*="send"]', 'button[class*="submit"]',
        'button[aria-label*="Send"]', 'button[aria-label*="send"]',
        'button[data-testid*="send"]', 'button svg',
    ]
    for sel in generic_buttons:
        try:
            count = page.locator(sel).count()
            if count > 0:
                first = page.locator(sel).first
                label = first.evaluate("el => el.ariaLabel || el.textContent || ''")[:40]
                print(f"  🔎 '{sel}' → {count}x | label=\"{label}\"")
        except Exception:
            pass

    # Testa seletores de resposta
    print("\n  ── Response Selectors ──")
    for sel in config["response"]:
        try:
            count = page.locator(sel).count()
            status = "✅" if count > 0 else "❌"
            print(f"  {status} '{sel}' → {count} elementos")
        except Exception as e:
            print(f"  ❌ '{sel}' → erro: {e}")

    print("\n  ── Sessão ──")
    login_buttons = ['button:has-text("Sign in")', 'button:has-text("Log in")', 'a:has-text("Sign in")', 'button:has-text("Entrar")']
    for sel in login_buttons:
        try:
            count = page.locator(sel).count()
            if count > 0:
                print(f"  ⚠️  '{sel}' encontrado — NÃO ESTÁ LOGADO")
        except Exception:
            pass

    if not headless:
        input("\n  Pressione Enter para fechar o browser...")

    engine.close()
    print("\n  ✅ Inspeção concluída.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=list(PROVIDER_CONFIGS.keys()))
    parser.add_argument("--visual", action="store_true")
    args = parser.parse_args()
    inspect(args.model, headless=not args.visual)
