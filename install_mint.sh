#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LAUNCHER="$HOME/.local/bin/autodev"
ACTION_DIR="$HOME/.local/share/nemo/actions"
IMAGE="autodev-cli-autodev"

echo "🔧 Instalando AutoDev-CLI (Linux Mint)..."

# 1. Build Docker
cd "$SCRIPT_DIR" && docker compose build

# 2. Cria launcher
mkdir -p "$HOME/.local/bin"
cat > "$LAUNCHER" << 'EOF'
#!/bin/bash
if [ -d "$1" ]; then
    PROJECT_DIR="$(cd "$1" && pwd)"
    shift
else
    PROJECT_DIR="$(pwd)"
fi

IMAGE="autodev-cli-autodev"
CHROME="$HOME/.config/google-chrome"
[ ! -d "$CHROME" ] && CHROME="$HOME/.config/chromium"

xhost +local:docker 2>/dev/null

docker run --rm -it \
  -e DISPLAY="$DISPLAY" \
  -e PYTHONPATH=/app \
  -v "$PROJECT_DIR:/workspace" \
  -v "$CHROME:/chrome-profile" \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v /var/run/docker.sock:/var/run/docker.sock \
  "$IMAGE" python /app/app/cli.py --path /workspace "$@"
EOF
chmod +x "$LAUNCHER"
echo "  ✅ Comando 'autodev' criado em ~/.local/bin/"

# 3. Nemo action — botão direito em pastas
mkdir -p "$ACTION_DIR"
cat > "$ACTION_DIR/autodev-cli.nemo_action" << NEMO
[Nemo Action]
Name=Abrir AutoDev-CLI aqui
Comment=Inicia agente IA neste diretório
Exec=<${LAUNCHER}> %F
Icon-Name=utilities-terminal
Selection=Any
Extensions=dir
Conditions=dirs
Terminal=true
NEMO

# Corrige o Exec (remove < >)
sed -i "s|<${LAUNCHER}>|${LAUNCHER}|g" "$ACTION_DIR/autodev-cli.nemo_action"

echo "  ✅ Botão direito configurado no Nemo"

# 4. Garante ~/.local/bin no PATH
if ! echo "$PATH" | grep -q "$HOME/.local/bin"; then
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
    echo "  ✅ ~/.local/bin adicionado ao PATH (reabra o terminal)"
fi

echo ""
echo "╔═══════════════════════════════════════════╗"
echo "║  ✅ Instalação concluída!                ║"
echo "╠═══════════════════════════════════════════╣"
echo "║  Terminal:                                ║"
echo "║    autodev                (pasta atual)   ║"
echo "║    autodev ~/meu-projeto  (pasta X)       ║"
echo "║                                           ║"
echo "║  Botão direito no Nemo:                   ║"
echo "║    Clique direito em pasta →              ║"
echo "║    'Abrir AutoDev-CLI aqui'               ║"
echo "╚═══════════════════════════════════════════╝"
echo ""
echo "→ Reinicie o Nemo: nemo --quit && nemo &"
