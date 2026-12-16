"""Recorta arte/pistola.png y la deja en las imágenes de GLaDOS y en la app del móvil.
Uso: pistola_empaquetar.py arte/pistola.png <carpeta assets de la app>"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

i = Image.open(sys.argv[1]).convert("RGBA")
i = i.crop(i.getbbox())
a = np.array(i).astype(float) / 255
c = a[..., :3]
gris = c.max(-1, keepdims=True)
a[..., :3] = np.clip(c ** .72 + .10 * (1 - gris) ** 3, 0, 1)  # las garras, negras, se perdían sobre fondo oscuro
i = Image.fromarray((a * 255).round().astype("uint8"), "RGBA")
lado = max(i.size) + 8
hoja = Image.new("RGBA", (lado, lado))
hoja.paste(i, ((lado - i.width) // 2, (lado - i.height) // 2))
app = Path(sys.argv[2])
app.mkdir(parents=True, exist_ok=True)
hoja.resize((640, 640), Image.LANCZOS).save(app / "pistola.webp", quality=90)
hoja.resize((192, 192), Image.LANCZOS).save(Path.home() / ".local/share/glados/arte/pistola.webp", quality=92)
