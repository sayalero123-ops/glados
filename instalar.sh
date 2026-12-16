#!/bin/bash
# Instala GLaDOS para tu usuario, sin sudo. Se puede repetir: lo que ya está hecho se lo salta.
#   ./instalar.sh            todo
#   ./instalar.sh --render   vuelve a hacer las imágenes
set -e
AQUI=$(dirname "$(readlink -f "$0")"); D=$HOME/.local/share/glados; cd "$AQUI"
falta=()
for p in python3 uv ffmpeg curl pw-play kpackagetool6; do command -v "$p" >/dev/null || falta+=("$p"); done
python3 -c 'import PySide6' 2>/dev/null || falta+=("PySide6 (python)")
[ ${#falta[@]} -eq 0 ] || { echo "Falta: ${falta[*]}. Instálalo con tu gestor de paquetes; los nombres están en el README."; exit 1; }
command -v claude >/dev/null || [ -x ~/.local/bin/claude ] || { echo "Falta Claude Code. Instálalo e inicia sesión con tu cuenta: https://code.claude.com"; exit 1; }
(cd render && PYTHONDONTWRITEBYTECODE=1 python3 extraer.py --donde >/dev/null)

mkdir -p "$D" ~/.local/bin ~/.local/share/applications
if [ ! -x "$D/venv/bin/python" ]; then
    echo "Entorno de la voz (Piper)…"; uv venv -q --python 3.12 "$D/venv"
fi
"$D/venv/bin/python" -c 'import piper_tts' 2>/dev/null || uv pip install -q --python "$D/venv/bin/python" piper-tts
H=https://huggingface.co/csukuangfj/vits-piper-es_ES-glados-medium/resolve/main/es_ES-glados-medium.onnx
for e in "" .json; do
    [ -s "$D/glados.onnx$e" ] || { echo "Voz: glados.onnx$e…"; curl -fL --progress-bar -o "$D/baja$e" "$H$e"; mv "$D/baja$e" "$D/glados.onnx$e"; }
done
if [ "$1" = --render ] || [ ! -f "$D/arte/info.json" ] || [ ! -f "$D/arte/pistola.webp" ] || [ ! -f icono.png ] || [ ! -f widget/contents/ui/tarta.png ]; then
    bash render/hacer.sh
fi

ln -sfn "$AQUI/glados.py" ~/.local/bin/glados; chmod +x glados.py
cat > ~/.local/share/applications/glados.desktop <<F
[Desktop Entry]
Type=Application
Name=GLaDOS
Comment=Asistente sarcástica
Exec="$HOME/.local/bin/glados"
Icon=$AQUI/icono.png
Categories=Utility;
Keywords=asistente;ia;
F
kpackagetool6 -t Plasma/Applet -u widget >/dev/null 2>&1 || kpackagetool6 -t Plasma/Applet -i widget >/dev/null || echo "No he podido instalar el widget de la barra; el resto funciona."
echo
echo "Listo. Búscala en el menú como GLaDOS, o añade su widget a un panel."
echo "Para el portal al móvil, mira el README."
