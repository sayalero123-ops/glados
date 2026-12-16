"""Los portales de GLaDOS en el PC: el azul, en el suelo, se traga lo que se suelta y lo manda al
móvil; por el naranja, en el techo, cae lo que llega, y ahí queda para arrastrarlo o abrirlo."""
import math
import time
from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QDrag, QFont, QGuiApplication, QImageReader, QPainter,
                           QPainterPath, QPixmap, QTextOption)
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from dibujo import ARTE, halo, imagen, miniatura

CUADROS = len(list(ARTE.glob("portal_azul_*.webp")))
RX, RY, LADO = 128, 36, 104
GRAVEDAD = 2600


def estampa(x, escala):
    """Imagen cuadrada de una cosa: la foto, o una hoja que dice lo que es."""
    n = round(LADO * escala)
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(escala, escala)
    hoja = QRectF(2, 2, LADO - 4, LADO - 4)
    forma = QPainterPath()
    forma.addRoundedRect(hoja, 8, 8)
    p.fillPath(forma, QColor("#f1f2ee"))
    foto = None
    if x.get("ruta"):
        lector = QImageReader(x["ruta"])
        lector.setAutoTransform(True)
        t = lector.size()
        if t.isValid() and t.width() and t.height():
            k = n / min(t.width(), t.height())
            lector.setScaledSize(QSize(max(1, round(t.width() * k)), max(1, round(t.height() * k))))
            foto = lector.read()
    if foto is not None and not foto.isNull():
        dentro = QPainterPath()
        dentro.addRoundedRect(hoja.adjusted(3, 3, -3, -3), 6, 6)
        p.setClipPath(dentro)
        lado = min(foto.width(), foto.height())
        p.drawImage(hoja, foto, QRectF((foto.width() - lado) / 2, (foto.height() - lado) / 2, lado, lado))
    else:
        f = QFont(QApplication.font())
        f.setPixelSize(19 if x["clase"] == "archivo" else 13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#b65f00"))
        ruta = Path(x.get("ruta") or x["nombre"])
        rotulo = {"enlace": "Enlace", "texto": "Texto"}.get(
            x["clase"], "CARPETA" if ruta.is_dir() else ruta.suffix[1:6].upper() or "ARCHIVO")
        if len(rotulo) > 5 and x["clase"] == "archivo":
            f.setPixelSize(14)
            p.setFont(f)
        p.drawText(QRectF(12, 10, LADO - 20, 26), Qt.AlignLeft | Qt.AlignVCenter, rotulo)
        f.setPixelSize(11)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#23292d"))
        modo = QTextOption()
        modo.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        abajo = QRectF(12, 40, LADO - 22, LADO - 50)
        p.setClipRect(abajo)
        p.drawText(abajo, x.get("texto", x["nombre"]).split("://")[-1][:90], modo)
    p.end()
    pm.setDevicePixelRatio(escala)
    return pm


class Pieza(QWidget):
    """Lo que ha caído: se arrastra a donde se quiera, o se pulsa para abrirlo (o copiarlo)."""
    usada = Signal(object)

    def __init__(self, padre, x):
        super().__init__(padre)
        self.x, self.desde, self.nacida = x, None, time.monotonic()
        self.setFixedSize(LADO, LADO)
        self.setCursor(Qt.OpenHandCursor)
        self.setMouseTracking(True)
        que = {"texto": "Púlsalo para copiarlo", "enlace": "Púlsalo para abrirlo"}.get(x["clase"], "Arrástralo a donde quieras, o púlsalo para abrirlo")
        self.setToolTip(f"{x['nombre']}\n{que}. Clic derecho: quitarlo de aquí.")
        self.setAccessibleName(x["nombre"])
        self.pm = estampa(x, self.devicePixelRatioF())

    def paintEvent(self, e):
        QPainter(self).drawPixmap(0, 0, self.pm)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.desde = e.position().toPoint()
        elif e.button() == Qt.RightButton:
            self.usada.emit(self)

    def mouseMoveEvent(self, e):
        if self.desde is None or (e.position().toPoint() - self.desde).manhattanLength() < QApplication.startDragDistance():
            return
        m = QMimeData()
        if self.x["clase"] == "archivo":
            m.setUrls([QUrl.fromLocalFile(self.x["ruta"])])
        else:
            m.setText(self.x["texto"])
            if self.x["clase"] == "enlace":
                m.setUrls([QUrl(self.x["texto"])])
        d = QDrag(self)
        d.setMimeData(m)
        d.setPixmap(self.pm)
        d.setHotSpot(self.desde)
        self.desde = None
        # Solo copiar: lo de Descargas/Portal se queda donde está.
        if d.exec(Qt.CopyAction) != Qt.IgnoreAction:
            self.usada.emit(self)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.desde is None:
            return
        self.desde = None
        if self.x["clase"] == "texto":
            QGuiApplication.clipboard().setText(self.x["texto"])
        else:
            QDesktopServices.openUrl(QUrl(self.x["texto"]) if self.x["clase"] == "enlace" else QUrl.fromLocalFile(self.x["ruta"]))
        self.usada.emit(self)


class Pistola(QAbstractButton):
    """Abre y cierra el portal azul. Apunta hacia donde va a salir."""
    LADO, DIBUJO, GIRO = 54, 68, -112

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.LADO, self.LADO)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName("Abrir el portal al móvil")
        self.setToolTip("Abrir el portal al móvil")
        self.disparo = -9.0

    def disparar(self):
        self.disparo = time.monotonic()

    def paso(self):
        if time.monotonic() - self.disparo < .6:
            self.update()

    def paintEvent(self, e):
        p, t = QPainter(self), time.monotonic() - self.disparo
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(self.width() / 2, self.height() / 2)
        if self.underMouse() or self.hasFocus():
            halo(p, QPointF(), self.LADO / 2, 170, (39, 167, 255))
        p.rotate(self.GIRO + (16 * math.exp(-9 * t) if t >= 0 else 0))
        p.translate(0, 7 * math.exp(-11 * t))  # retroceso
        pm = miniatura("pistola", round(self.DIBUJO * self.devicePixelRatioF()))
        p.drawPixmap(QRectF(-self.DIBUJO / 2, -self.DIBUJO / 2, self.DIBUJO, self.DIBUJO), pm, QRectF(pm.rect()))

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()


class Portales(QWidget):
    """Capa de animación por encima de todo. No recoge el ratón: solo pinta."""
    VUELO = .16  # segundos que tarda el disparo
    caida = Signal(object)  # algo del móvil ha llegado abajo

    def __init__(self, padre, techo):
        super().__init__(padre)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(padre.size())
        self.techo, self.suelo = techo, QPointF(techo.x(), 400)
        self.abre = {"azul": 0.0, "naranja": 0.0}
        self.bala = None  # (de dónde, cuándo) el disparo de la pistola
        self.esperando = False  # hay algo arrastrándose por encima
        self.tragando, self.soltando = [], []
        self.antes = time.monotonic()
        self.hide()

    def vivo(self):
        return self.bala or self.esperando or self.tragando or self.soltando or any(k > .01 for k in self.abre.values())

    def arrancar(self):
        if self.isHidden():
            self.antes = time.monotonic()
        self.show()
        self.raise_()

    def disparar(self, desde):
        self.bala = QPointF(desde), time.monotonic()
        self.arrancar()

    def esperar(self, si):
        self.esperando = si
        if si:
            self.arrancar()

    def tragar(self, cosas, p):
        """cosas soltadas en p: caen al portal azul."""
        t = time.monotonic()
        for i, x in enumerate(cosas[:5]):
            self.tragando.append({"pm": estampa(x, self.devicePixelRatioF()), "p": QPointF(p) + QPointF(i * 9, -i * 9),
                                  "v": -260.0, "giro": 0.0, "sale": t + .12 + i * .13})
        self.arrancar()

    def soltar(self, x, meta):
        """x cae por el portal naranja hasta meta (centro)."""
        n = len(self.soltando)
        self.soltando.append({"x": x, "pm": estampa(x, self.devicePixelRatioF()), "p": self.techo - QPointF(0, LADO * .7),
                              "v": 0.0, "giro": -9.0 if n % 2 else 8.0, "meta": meta, "sale": time.monotonic() + .45 + n * .3})
        self.arrancar()

    def paso(self):
        if self.isHidden():
            return
        t = time.monotonic()
        dt, self.antes = min(.05, t - self.antes), t
        if self.bala and t - self.bala[1] > self.VUELO:
            self.bala = None
        for color, abierto in (("azul", (self.esperando or self.tragando) and not self.bala), ("naranja", self.soltando)):
            k = self.abre[color]
            self.abre[color] = min(1, k + dt * 4.5) if abierto else max(0, k - dt * 4)
        for c in self.tragando[:]:
            if t < c["sale"]:
                continue
            c["v"] += GRAVEDAD * dt
            c["p"] += QPointF((self.suelo.x() - c["p"].x()) * min(1, dt * 11), c["v"] * dt)
            c["giro"] += dt * 60
            if c["p"].y() > self.suelo.y() + LADO:
                self.tragando.remove(c)
        for c in self.soltando[:]:
            if t < c["sale"]:
                continue
            c["v"] += GRAVEDAD * dt
            c["p"] += QPointF((c["meta"].x() - c["p"].x()) * min(1, dt * 7) if c["p"].y() > self.techo.y() + LADO / 2 else 0, c["v"] * dt)
            c["giro"] *= math.exp(-dt * 4)
            if c["p"].y() >= c["meta"].y():
                c["p"].setY(c["meta"].y())
                if c["v"] > 260:
                    c["v"] *= -.34
                    c["giro"] = -c["giro"] * .8
                else:
                    self.soltando.remove(c)
                    self.caida.emit(c["x"])
        if self.vivo():
            self.update()
        else:
            self.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        n = int(time.monotonic() * 16) % CUADROS
        if self.bala:
            k = min(1, (time.monotonic() - self.bala[1]) / self.VUELO)
            for i in range(7):  # estela
                q = max(0, k - i * .06)
                halo(p, self.bala[0] + (self.suelo - self.bala[0]) * q, 15 - i * 1.6, 255 - i * 32, (70, 180, 255))
        for color, sitio, cosas in (("azul", self.suelo, self.tragando), ("naranja", self.techo, self.soltando)):
            k = self.abre[color]
            if k > .01:
                k = 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2  # se pasa un poco y rectifica
                pm = imagen(f"portal_{color}_{n}", 2)
                w, h = pm.width() / 2 * k, pm.height() / 2 * k
                p.drawPixmap(QRectF(sitio.x() - w / 2, sitio.y() - h / 2, w, h), pm, QRectF(pm.rect()))
            if not cosas:
                continue
            # Se ve lo que está de este lado, y por el hueco lo que está justo cruzando.
            hueco, lado = QPainterPath(), QPainterPath()
            hueco.addEllipse(sitio, RX * .93 * k, RY * .93 * k)
            lado.addRect(QRectF(0, 0, self.width(), sitio.y()) if color == "azul" else
                         QRectF(0, sitio.y(), self.width(), self.height() - sitio.y()))
            p.save()
            p.setClipPath(hueco.united(lado))
            for c in cosas:
                if color == "naranja" and time.monotonic() < c["sale"]:
                    continue
                p.save()
                p.translate(c["p"])
                p.rotate(c["giro"])
                p.drawPixmap(QPointF(-LADO / 2, -LADO / 2), c["pm"])
                p.restore()
            p.restore()
