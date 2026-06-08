#!/bin/bash
# ══════════════════════════════════════════
# Install script - AutoDev-CLI
# Instala como comando `autodev` no sistema
# ══════════════════════════════════════════
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN_NAME="autodev"
INSTALL_DIR="/usr/local/bin"

echo "🔧 Instalando AutoDev-CLI..."

# 1. Instala dependências
echo "→ Instalando dependências Python..."
pip install -q -r "$SCRIPT_DIR/requirements.txt"

# 2. Instala Playwright browsers
echo "→ Instalando browsers do Playwright..."
playwright install chromium 2>/dev/null || python3 -m playwright install chromium

# 3. Cria wrapper executável
WRAPPER="$INSTALL_DIR/$BIN_NAME"
sudo tee "$WRAPPER" > /dev/null << EOF
#!/bin/bash
export PYTHONPATH="$SCRIPT_DIR"
exec python3 "$SCRIPT_DIR/app/cli.py" "\$@"
EOF
sudo chmod +x "$WRAPPER"

echo ""
echo "✅ Instalado! Use:"
echo "   autodev --help"
echo "   autodev --model gemini"
echo "   autodev --agent devops_expert --path /meu/projeto"
echo ""
echo "Desinstalar:"
echo "   sudo rm $INSTALL_DIR/$BIN_NAME"
