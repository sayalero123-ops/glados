"""Wheatley, el becario: asoma por el borde cuando GLaDOS habla o piensa demasiado. Al pulsarlo
le da un cabezazo, ella se calla a media frase y él huye. El resto del tiempo no está."""
import math
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QAbstractButton

from dibujo import halo, miniatura

LADO, CUERPO = 150, 94
SALTO, HUIDA = .30, .85  # segundos


class Wheatley(QAbstractButton):
    golpe = Signal()

    def __init__(self, padre, borde, y, cabeza):
        """borde: x del filo de la pantalla; cabeza: dónde le da a ella."""
        super().__init__(padre)
        self.setFixedSize(LADO, LADO)
        self.setAccessibleName("Wheatley: hacer callar a GLaDOS")
        self.setToolTip("¿La callo?")
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.fuera, self.dentro = QPointF(borde + CUERPO, y + 14), QPointF(borde - CUERPO * .24, y)
        self.cabeza = cabeza
        self.estado, self.desde, self.origen = "fuera", 0.0, self.fuera
        self.centro, self.giro = QPointF(self.fuera), 0.0
        self.clicked.connect(self.atacar)
        self.hide()

    def pasar(self, estado):
        self.estado, self.desde, self.origen = estado, time.monotonic(), QPointF(self.centro)

    def asomar(self, si):
        """Que se asome o que se esconda; si está a medio cabezazo, sigue a lo suyo."""
        if si and self.estado in ("fuera", "vuelve"):
            self.pasar("asoma")
            self.show()
            self.raise_()
        elif not si and self.estado == "asoma":
            self.pasar("vuelve")

    def atacar(self):
        if self.estado in ("asoma", "vuelve", "fuera"):
            self.pasar("ataca")
            self.show()
            self.raise_()

    def esconder(self):
        self.estado, self.centro = "fuera", QPointF(self.fuera)
        self.hide()

    def paso(self):
        if self.estado == "fuera":
            return
        t = time.monotonic() - self.desde
        o = self.origen
        if self.estado == "asoma":
            k = min(1, t / .55)
            k = 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2  # se pasa un poco y rectifica
            ganas = max(0, math.sin(t * 1.15 - .9)) ** 6 * 12  # de vez en cuando se asoma un poco más
            self.centro = o + (self.dentro - o) * k + QPointF(-ganas, math.sin(t * 2.1) * 3)
            self.giro = -16 + math.sin(t * 1.15) * 9
        elif self.estado == "vuelve":
            k = min(1, t / .35)
            self.centro = o + (self.fuera - o) * k * k
            if k == 1:
                self.esconder()
        elif self.estado == "ataca":
            k = min(1, t / SALTO)
            coge = -14 * math.sin(min(1, k / .35) * math.pi)  # toma impulso hacia atrás
            self.centro = o + (self.cabeza - o) * max(0, (k - .25) / .75) ** 2 - QPointF(coge, 0)
            self.giro = -16 - 22 * k
            if k == 1:
                self.pasar("huye")
                self.golpe.emit()
        elif self.estado == "huye":  # rebota y cae rodando hacia el borde
            k = min(1, t / HUIDA)
            self.centro = o + QPointF((self.fuera.x() + 20 - o.x()) * k, -70 * math.sin(k * math.pi * .55) + 250 * k ** 2.2)
            self.giro = -38 + 560 * k
            if k == 1:
                self.esconder()
                return
        self.move(round(self.centro.x() - LADO / 2), round(self.centro.y() - LADO / 2))
        self.update()

    def cuerpo(self):
        """Zona que se puede pulsar."""
        d = (LADO - CUERPO) // 2
        return QRect(self.pos(), self.size()).adjusted(d, d, -d, -d) if self.estado == "asoma" else QRect()

    def paintEvent(self, e):
        p, t = QPainter(self), time.monotonic() - self.desde
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(self.centro - QPointF(self.pos()))
        if self.estado == "asoma" and self.underMouse():
            halo(p, QPointF(), LADO / 2, 210, (70, 170, 255))
        if self.estado == "ataca":
            nombre = "w_0_2"
        elif self.estado == "huye":
            nombre = "wc_2_1" if t < .3 else "w_4_0"  # el golpe le duele más a él
        else:  # la mira a ella, te mira a ti, entorna el ojo: «¿la callo?»
            c = t % 3.6
            nombre = "w_0_2" if c < 1.5 else "wc_1_1" if c < 1.6 else "w_1_1" if c < 2.7 else "wd" if c < 3.4 else "wc_1_1"
        p.rotate(self.giro)
        pm = miniatura(nombre, round(CUERPO * self.devicePixelRatioF()))
        p.drawPixmap(QRectF(-CUERPO / 2, -CUERPO / 2, CUERPO, CUERPO), pm, QRectF(pm.rect()))
