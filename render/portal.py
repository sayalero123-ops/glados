"""Fotogramas de los portales del PC (arte/portal_<color>_<n>.webp). Es la misma fórmula que
el shader de la app del móvil (PortalVista.kt), con el tiempo en círculo para que el bucle no salte."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ARTE = Path.home() / ".local/share/glados/arte"
N, ESC = 48, 2
RX, RY = 128, 36          # radios en pantalla
W, H = 420, 124           # tamaño del widget que los pinta


def azar(x, y):
    x, y = (x * 123.34) % 1, (y * 456.21) % 1
    d = x * (x + 45.32) + y * (y + 45.32)
    return ((x + d) * (y + d)) % 1


def ruido(x, y):
    i, j = np.floor(x), np.floor(y)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    a = azar(i, j) * (1 - f) + azar(i + 1, j) * f
    b = azar(i, j + 1) * (1 - f) + azar(i + 1, j + 1) * f
    return a * (1 - g) + b * g


def nube(x, y):
    return ruido(x, y) * .55 + ruido(x * 2.1 + 7.3, y * 2.1 + 7.3) * .3 + ruido(x * 4.3 + 3.1, y * 4.3 + 3.1) * .15


def suave(a, b, x):
    k = np.clip((x - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


def gira(x, y, a):
    return x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)


def cuadro(n, color):
    f = 2 * np.pi * n / N
    cx, sx = np.cos(f), np.sin(f)
    yy, xx = np.mgrid[0:H * ESC, 0:W * ESC].astype(float)
    x, y = (xx / ESC - W / 2) / RX, (yy / ESC - H / 2) / RY
    r = np.hypot(x, y)
    dx, dy = gira(x / np.maximum(r, 1e-4), y / np.maximum(r, 1e-4), f)
    lento = nube(dx * 1.7 + .8 * cx + 3, dy * 1.7 + .8 * sx + 4)
    rapido = nube(dx * 4 + 1.3 * sx + 9, dy * 4 + 1.3 * cx + 5)
    b = r - (.93 + .13 * (lento - .5) + .05 * (rapido - .5))
    dentro = suave(.015, -.03, b)
    qx, qy = gira(x * (1.2 + .5 * r), y * (1.2 + .5 * r), f + (1 - r) * 2.2)
    fondo = nube(qx * 2.4 + 20, qy * 2.4 + 20)
    hueco = (.05 + .34 * fondo ** 2 + .30 * suave(-.45, 0, b))[..., None] * color
    ancho = .026 + .05 * lento ** 2
    anillo = np.exp(-(b / ancho) ** 2)
    fuera = np.exp(-np.maximum(b, 0) * 9) * (b >= 0)
    brillo = .42 * np.exp(-np.maximum(b, 0) * 5.5) * (b >= 0)
    luz = np.clip(anillo + rapido ** 2 * 1.2 * fuera + brillo * .6, 0, 1)
    k = (.75 * anillo ** 2)[..., None]
    borde = color * (1 - k) + np.array([1, .97, .88]) * k
    alfa = np.maximum(dentro * .97, luz * suave(1.6, 1.15, r))
    c = hueco * dentro[..., None] * (1 - luz[..., None]) + borde * luz[..., None]
    return Image.fromarray((np.dstack([np.clip(c, 0, 1), alfa]) * 255).round().astype("uint8"), "RGBA")


for nombre, color in (("azul", (.153, .655, 1)), ("naranja", (1, .604, .122))):
    for n in range(N):
        cuadro(n, np.array(color)).save(ARTE / f"portal_{nombre}_{n}.webp", quality=88)
