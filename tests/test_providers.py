#!/usr/bin/env python3
"""
Teste automatizado de integração — testa cada provider de IA.
Verifica: conexão, input, submit, resposta.

Uso:
  docker compose run --rm autodev python /app/tests/test_providers.py
  docker compose run --rm autodev python /app/tests/test_providers.py --model gemini
"""
import sys
import os
import time
import argparse

sys.path.insert(0, "/app")
os.environ.setdefault("PYTHONPATH", "/app")

from app.providers.web_provider import WebProvider, PROVIDER_CONFIGS

PASS = 0
FAIL = 0
SKIP = 0


def test_provider(model: str, headless: bool = True):
    """Testa um provider completo: conectar, enviar msg, receber resposta."""
    global PASS, FAIL, SKIP
    config = PROVIDER_CONFIGS[model]
    name = config["name"]
    print(f"\n{'═'*50}")
    print(f"  🧪 Testando: {name} ({model})")
    print(f"  🌐 URL: {config['url']}")
    print(f"{'═'*50}")

    # 1. Conexão
    print(f"  [1/5] Conectando...", end=" ", flush=True)
    try:
        t0 = time.time()
        provider = WebProvider(model=model, browser_type="chromium", headless=headless)
        elapsed = time.time() - t0
        print(f"✅ ({elapsed:.1f}s)")
    except Exception as e:
        print(f"❌ {e}")
        FAIL += 1
        return
    PASS += 1

    # 2. Verificar página carregou
    print(f"  [2/5] Página carregou...", end=" ", flush=True)
    try:
        url = provider.engine.page.url
        domain = config["url"].split("//")[1].split("/")[0]
        if domain in url:
            print(f"✅ ({url[:50]})")
            PASS += 1
        else:
            print(f"⚠️  URL diferente: {url[:50]}")
            FAIL += 1
    except Exception as e:
        print(f"❌ {e}")
        FAIL += 1

    # 3. Input encontrado
    print(f"  [3/5] Campo de input...", end=" ", flush=True)
    found_input = False
    for selector in config["input"]:
        try:
            if provider.engine.page.locator(selector).count() > 0:
                print(f"✅ ({selector})")
                found_input = True
                PASS += 1
                break
        except Exception:
            continue
    if not found_input:
        print(f"❌ Nenhum seletor funcionou")
        print(f"     Testados: {config['input']}")
        FAIL += 1

    # 4. Verificar se está logado
    print(f"  [4/5] Sessão ativa...", end=" ", flush=True)
    login_buttons = ['button:has-text("Sign in")', 'button:has-text("Log in")', 'button:has-text("Entrar")']
    logged_in = True
    for sel in login_buttons:
        try:
            if provider.engine.page.locator(sel).count() > 0:
                logged_in = False
                break
        except Exception:
            continue
    if logged_in:
        print(f"✅")
        PASS += 1
    else:
        print(f"❌ Não logado — precisa autenticar no browser")
        FAIL += 1

    # 5. Enviar mensagem de teste (só se logado e input encontrado)
    print(f"  [5/5] Enviar mensagem...", end=" ", flush=True)
    if not found_input or not logged_in:
        print(f"⏭️  Pulado (sem input ou sem login)")
        SKIP += 1
    else:
        try:
            t0 = time.time()
            provider.send_message("Responda apenas: OK")
            response = provider.get_last_response()
            elapsed = time.time() - t0
            if response and len(response.strip()) > 0:
                preview = response.strip()[:80].replace("\n", " ")
                print(f"✅ ({elapsed:.1f}s) → \"{preview}\"")
                PASS += 1
            else:
                print(f"❌ Resposta vazia ({elapsed:.1f}s)")
                FAIL += 1
        except Exception as e:
            print(f"❌ {e}")
            FAIL += 1

    # Cleanup
    try:
        provider.close()
    except Exception:
        pass
    time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description="Testa providers de IA")
    parser.add_argument("--model", choices=list(PROVIDER_CONFIGS.keys()), help="Testar só um modelo")
    parser.add_argument("--visual", action="store_true", help="Modo visual (browser visível)")
    args = parser.parse_args()

    headless = not args.visual
    models = [args.model] if args.model else list(PROVIDER_CONFIGS.keys())

    print("\n🧪 AutoDev-CLI — Teste de Providers")
    print(f"   Modelos: {', '.join(models)}")
    print(f"   Modo: {'visual' if args.visual else 'headless'}")

    for model in models:
        test_provider(model, headless=headless)

    print(f"\n{'═'*50}")
    print(f"  📊 Resultado Final")
    print(f"     ✅ Passou: {PASS}")
    print(f"     ❌ Falhou: {FAIL}")
    print(f"     ⏭️  Pulou:  {SKIP}")
    print(f"{'═'*50}\n")

    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
