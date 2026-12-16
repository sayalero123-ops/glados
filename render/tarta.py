"""Icono del widget: la tarta de los carteles, como silueta. Uso: tarta.py <salida.png>"""
import sys
import numpy as np
from PIL import Image, ImageFilter
import vtf
a = vtf.abrir('mod/materials/signage/signage_overlay_cake.vtf').getchannel('A')
a = a.crop((10, 8, 118, 120)).resize((864, 896), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3))
t = Image.fromarray((np.clip((62 - np.array(a).astype(float)) / 16 + .5, 0, 1) * 255).astype('uint8'))
t = t.crop(t.point(lambda v: 255 * (v > 60)).getbbox()); m = int(max(t.size) * 1.02)
o = Image.new('L', (m, m)); o.paste(t, ((m - t.width) // 2, (m - t.height) // 2))
o = o.resize((256, 256), Image.LANCZOS); s = Image.new('RGBA', o.size, (255, 255, 255, 0)); s.putalpha(o); s.save(sys.argv[1])
