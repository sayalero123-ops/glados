"""GLaDOS (y las miniaturas de Wheatley), animada con imágenes renderizadas a partir de los modelos de Portal 2.

Las imágenes están en ~/.local/share/glados/arte y se rehacen con render/hacer.sh. Salen de
la copia del juego de esta máquina: son para uso personal, no para publicarlas.
"""
import json
import math
import random
import time
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QBitmap, QColor, QImage, QPainter, QPixmap, QRadialGradient, QRegion, QTransform
from PySide6.QtWidgets import QWidget

ARTE = Path.home() / ".local/share/glados/arte"
INFO = json.loads((ARTE / "info.json").read_text())
ANCHO, ALTO = INFO["ancho"], INFO["alto"]


@lru_cache(maxsize=32)
def imagen(nombre, escala):
    pm = QPixmap(str(ARTE / f"{nombre}.webp"))
    pm.setDevicePixelRatio(escala)
    return pm


@lru_cache(maxsize=12)
def parpado(i, j, x, y, escala):
    """La postura (i, j) con el ojo cerrado: el recorte se funde con bordes suaves.

    Se hace sobre la imagen entera y sin girar; pegar el recorte en pantalla dejaba ver el
    fondo del escritorio por sus bordes.
    """
    recorte = QPixmap(str(ARTE / f"c_{i}_{j}.webp"))
    medio = recorte.width() / 2
    g = QRadialGradient(QPointF(medio, medio), medio)
    g.setColorAt(.68, QColor(0, 0, 0, 255))
    g.setColorAt(.98, QColor(0, 0, 0, 0))
    p = QPainter(recorte)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.fillRect(recorte.rect(), g)
    p.end()
    pm = QPixmap(str(ARTE / f"g_{i}_{j}.webp"))
    p = QPainter(pm)
    p.translate(x, y)
    p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    p.fillRect(recorte.rect(), g)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.drawPixmap(0, 0, recorte)
    p.end()
    pm.setDevicePixelRatio(escala)
    return pm


@lru_cache(maxsize=40)
def miniatura(nombre, lado):
    return QPixmap(str(ARTE / f"{nombre}.webp")).scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def halo(p, centro, r, alfa, color=(255, 170, 30)):
    g = QRadialGradient(centro, r)
    for k, a in ((0, alfa), (.25, alfa * .5), (.6, alfa * .13), (1, 0)):
        g.setColorAt(k, QColor(*color, max(0, min(255, int(a)))))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(centro, r, r)


class Cabeza(QWidget):
    """Sigue al ratón, curiosea cuando no lo ve, parpadea y cambia de luz al pensar y al hablar."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(ALTO)
        self.modo, self.mira, self.meta = "reposo", QPointF(), QPointF()
        self.golpeada = -9.0  # cuándo le dieron el último cabezazo
        self.luz, self.visto, self.parpadeo = .8, 0.0, time.monotonic() + 3
        self.motas = [(random.random(), random.random(), random.uniform(.02, .05), random.uniform(.6, 1.3))
                      for _ in range(14)]
        self.reloj = QTimer(self, interval=33, timeout=self.paso)

    def showEvent(self, e):
        self.reloj.start()

    def hideEvent(self, e):
        self.reloj.stop()

    def paso(self):
        t = time.monotonic()
        if t > self.parpadeo + .13:
            self.parpadeo = t + random.choice((.25, 3, 4, 5, 6))  # a veces parpadea dos veces
        if t > self.visto + 4:  # sin ratón a la vista: mira hacia otro sitio de vez en cuando
            self.visto = t - 4 + random.uniform(2, 5)
            self.meta = random.choice((QPointF(), QPointF(random.uniform(-.9, .9), random.uniform(-.6, .8))))
        self.mira += (self.meta - self.mira) * .13
        luz = {"habla": .7 + .9 * abs(math.sin(t * 9) * math.sin(t * 5.3)),
               "piensa": .7 + .5 * math.sin(t * 7)}.get(self.modo, .65 + .1 * math.sin(t * 1.6))
        self.luz += (luz - self.luz) * .45
        self.update()

    def silueta(self):
        """Zona que ocupa, a grandes rasgos, sumando varias posturas."""
        ny, np_, r = INFO["yaw"], INFO["pitch"], QRegion()
        for i in (0, ny // 2, ny - 1):
            for j in (0, np_ - 1):
                mini = QImage(str(ARTE / f"g_{i}_{j}.webp")).scaled(ANCHO // 6, ALTO // 6)
                r |= QRegion(QBitmap.fromImage(mini.createAlphaMask()))
        return QTransform.fromScale(6, 6).map(r)

    def golpear(self):
        """Cabezazo por la derecha: se tambalea, cierra el ojo y luego busca al culpable."""
        self.golpeada = time.monotonic()
        self.visto, self.meta = self.golpeada + 1, QPointF(.9, .8)

    def mirar(self, p):
        """p: ratón en coordenadas del widget. Guarda la dirección, entre -1 y 1."""
        self.visto = time.monotonic()
        x = (p.x() - self.width() * .42) / (self.width() * .5)
        y = (p.y() - ALTO * .65) / 220
        self.meta = QPointF(max(-1, min(1, x)), max(-1, min(1, y)))

    def paintEvent(self, e):
        p, t = QPainter(self), time.monotonic()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        habla, golpe = self.modo == "habla", t - self.golpeada
        # Cuelga del techo: todo el balanceo es un giro pequeño alrededor de un punto de arriba.
        p.translate(self.width() / 2, -60)
        p.rotate(math.sin(t * .8) * .9 + (math.sin(t * 4.6) * .5 if habla else 0)
                 + 10 * math.exp(-3.2 * golpe) * math.sin(golpe * 13))
        p.translate(-ANCHO / 2, 60 + math.sin(t * 1.2) * 1.5 - 3)
        ny, np_ = INFO["yaw"], INFO["pitch"]
        i = round((self.mira.x() + 1) / 2 * (ny - 1))
        cabeceo = self.mira.y() + (math.sin(t * 3.1) * .22 if habla else 0)
        j = round((1 - max(-1, min(1, cabeceo))) / 2 * (np_ - 1))
        ex, ey, frente, cx, cy = INFO["ojos"][i * np_ + j]
        ojo, esc = QPointF(ex, ey), INFO["escala"]
        cerrado = t > self.parpadeo or golpe < .22 or .34 < golpe < .42
        p.drawPixmap(QPointF(), parpado(i, j, cx, cy, esc) if cerrado else imagen(f"g_{i}_{j}", esc))
        if not cerrado:
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            fuerza = self.luz * (.35 + .65 * frente)
            halo(p, ojo, 120, 70 * fuerza)
            halo(p, ojo, 26, 150 * fuerza, (255, 200, 70))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setPen(Qt.NoPen)
        for x, y, v, r in self.motas:  # polvo que brilla al pasar por delante del ojo
            m = QPointF(x * ANCHO + math.sin(t * .4 + y * 9) * 12, ((y + t * v) % 1) * ALTO)
            d = math.hypot(m.x() - ex, m.y() - ey)
            p.setBrush(QColor(255, 190, 80, int(min(150, 170 * max(0, 1 - d / 150) * self.luz))))
            p.drawEllipse(m, r, r)
