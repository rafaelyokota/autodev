#!/bin/bash
# ══════════════════════════════════════════
# Build script - AutoDev-CLI
# Gera binário standalone + ofuscado
# ══════════════════════════════════════════
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/dist"
VENV_DIR="$SCRIPT_DIR/.venv_build"
BIN_NAME="autodev"

echo "╔══════════════════════════════════════╗"
echo "║  🔨 Build AutoDev-CLI               ║"
echo "╚══════════════════════════════════════╝"

# 1. Cria venv de build
echo "→ Criando ambiente de build..."
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

# 2. Instala dependências + ferramentas de build
echo "→ Instalando dependências..."
pip install -q --upgrade pip
pip install -q -r "$SCRIPT_DIR/requirements.txt"
pip install -q pyinstaller pyarmor

# 3. Ofusca o código
echo "→ Ofuscando código com PyArmor..."
OBFUSCATED_DIR="$SCRIPT_DIR/.obfuscated"
rm -rf "$OBFUSCATED_DIR"

pyarmor gen \
    --output "$OBFUSCATED_DIR" \
    --recursive \
    "$SCRIPT_DIR/app"

# Copia entry point
cp "$SCRIPT_DIR/app/cli.py" "$OBFUSCATED_DIR/cli_entry.py" 2>/dev/null || true

# 4. Build com PyInstaller
echo "→ Gerando binário com PyInstaller..."
rm -rf "$BUILD_DIR"

pyinstaller \
    --onefile \
    --name "$BIN_NAME" \
    --distpath "$BUILD_DIR" \
    --workpath "$SCRIPT_DIR/.build_tmp" \
    --specpath "$SCRIPT_DIR/.build_tmp" \
    --hidden-import=app \
    --hidden-import=app.agent \
    --hidden-import=app.cli \
    --hidden-import=app.providers.web_provider \
    --hidden-import=app.browser.engine \
    --hidden-import=app.tools.file_read \
    --hidden-import=app.tools.file_write \
    --hidden-import=app.tools.shell \
    --hidden-import=app.tools.search \
    --hidden-import=app.tools.git \
    --hidden-import=app.tools.mermaid \
    --hidden-import=app.tools.pandoc \
    --hidden-import=app.tools.backup \
    --hidden-import=app.mcp.client \
    --hidden-import=app.mcp.config \
    --hidden-import=app.mcp.registry \
    --hidden-import=app.context.database \
    --hidden-import=app.context.conversations \
    --hidden-import=app.diagnostics \
    --hidden-import=duckdb \
    --hidden-import=prompt_toolkit \
    --hidden-import=nest_asyncio \
    --hidden-import=click \
    --hidden-import=dotenv \
    --add-data "$SCRIPT_DIR/app:app" \
    --clean \
    --noconfirm \
    "$SCRIPT_DIR/app/cli.py"

# 5. Cleanup
rm -rf "$SCRIPT_DIR/.build_tmp" "$OBFUSCATED_DIR" "$VENV_DIR"

# 6. Info
echo ""
echo "╔══════════════════════════════════════╗"
echo "║  ✅ Build concluído!                ║"
echo "╠══════════════════════════════════════╣"
echo "║  Binário: $BUILD_DIR/$BIN_NAME"
echo "║  Tamanho: $(du -h "$BUILD_DIR/$BIN_NAME" | cut -f1)"
echo "╚══════════════════════════════════════╝"
echo ""
echo "Para instalar globalmente:"
echo "  sudo cp $BUILD_DIR/$BIN_NAME /usr/local/bin/autodev"
echo ""
echo "Uso:"
echo "  autodev --help"
echo "  autodev --model gemini --path /meu/projeto"
echo "  autodev --agent devops_expert"
