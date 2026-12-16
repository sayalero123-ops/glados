"""Genera clonc.wav: el cabezazo de Wheatley, un «tonk» hueco y corto (sintetizado)."""
import wave
from pathlib import Path

import numpy as np

F = 44100
t = np.arange(int(F * .42)) / F
azar = np.random.default_rng(4)


def tonk(t0, fuerza, tono):
    u = np.clip(t - t0, 0, None)
    baja = tono * (u + .35 * (1 - np.exp(-u * 45)) / 45)  # empieza agudo y cae enseguida: suena a hueco
    s = np.sin(2 * np.pi * 205 * baja) * np.exp(-u * 17)
    s += .42 * np.sin(2 * np.pi * 492 * baja) * np.exp(-u * 34)
    s += .16 * np.sin(2 * np.pi * 1130 * baja) * np.exp(-u * 75)
    toque = np.convolve(azar.normal(size=t.size), np.ones(9) / 9, "same") * np.exp(-u * 330)
    return fuerza * (s * np.minimum(1, u / .0012) + .7 * toque) * (t >= t0)


s = tonk(0, 1, 1) + tonk(.15, .20, 1.22)  # y un rebote
s *= np.minimum(1, (t[-1] - t) / .06)
s *= 10 ** (-6 / 20) / np.abs(s).max()
with wave.open(str(Path(__file__).parent.parent / "clonc.wav"), "wb") as w:
    w.setparams((1, 2, F, 0, "NONE", ""))
    w.writeframes((s * 32767).astype("<i2").tobytes())
