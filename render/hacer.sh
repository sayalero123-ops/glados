#!/bin/bash
# Hace las imágenes (GLaDOS, Wheatley, la pistola, los portales y los iconos) a partir del
# Portal 2 instalado en Steam. Baja Blender como módulo de Python (unos 400 MB) a una carpeta
# temporal y lo borra al acabar.
set -e
AQUI=$(dirname "$(readlink -f "$0")"); RAIZ=$(dirname "$AQUI")
T=$(mktemp -d -p "${TMPDIR:-/var/tmp}"); trap 'rm -rf "$T"' EXIT
export PYTHONPATH="$AQUI" PYTHONDONTWRITEBYTECODE=1; cd "$T"
python3 "$AQUI/extraer.py" --donde
uv venv -q --python 3.13 bl; uv pip install -q --python bl/bin/python bpy==5.3.1 pillow
PY=bl/bin/python
mkdir tex arte; $PY "$AQUI/extraer.py"
$PY - <<'P'
import glob, os, vtf
for f in glob.glob('mod/materials/models/npcs/*/*.vtf') + glob.glob('mod/materials/models/weapons/v_models/v_portalgun/*.vtf'):
    im, n = vtf.abrir(f), os.path.basename(f)[:-4]
    # En la pistola el canal alfa es una máscara de brillo, salvo en el cristal.
    (im.convert('RGB') if n.startswith('v_portalgun') and 'glass' not in n else im).save(f'tex/{n}.png')
P
echo "Pistola, portales e iconos…"
$PY "$AQUI/pistola.py" > render.log 2>&1 || { tail -20 render.log; exit 1; }
mkdir -p "$HOME/.local/share/glados/arte"
$PY "$AQUI/pistola_empaquetar.py" arte/pistola.png "$RAIZ/android/app/src/main/assets"
rm arte/pistola.png
$PY -W ignore "$AQUI/portal.py"
$PY "$AQUI/tarta.py" "$RAIZ/widget/contents/ui/tarta.png"
echo "GLaDOS y Wheatley: 350 imágenes, va para rato (mucho menos con una tarjeta NVIDIA)…"
$PY "$AQUI/hacer.py" 2>&1 | tee render.log | grep --line-buffered '^yaw' || true
grep -q '^FIN' render.log || { tail -20 render.log; exit 1; }
$PY "$AQUI/empaquetar.py"
