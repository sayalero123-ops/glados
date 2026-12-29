#!/usr/bin/python3
"""Mini asistente con el carácter de GLaDOS.

glados               sale por la esquina superior derecha (o se esconde)
glados "pregunta"    responde en la terminal; con --voz además lo dice
glados /ayuda        comandos rápidos, sin pasar por Claude (también en su recuadro)
glados --emparejar   une la app Portal del móvil conectado por cable
glados --olvidar     borra la conversación
glados --mudo        quita la voz, o la vuelve a poner
glados --salir       cierra el programa del todo
"""
import html
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cerebro
import comandos
import movil
import pruebas
from voz import Voz, clonc

CANAL = os.environ.get("GLADOS_CANAL", "glados-asistente")  # otro canal = otra copia, para pruebas
MUDO = cerebro.acciones.DATOS / "mudo"  # si existe, no habla
SALUDOS = ["Ah, eres tú. Estaba disfrutando del silencio.",
           "Sistema en línea. Mis expectativas, no tanto.",
           "Has vuelto. Anotaré la hora, por si hay que explicárselo a alguien.",
           "Bienvenida estándar completada. ¿Qué necesitas?"]
INTERRUMPIDA = ["Interrumpida a mitad de una idea. Era buena. Nunca lo sabrás.",
                "Me callo. Lo anotaré como un error de manejo.",
                "Silencio concedido. Disfrútalo, la oferta es limitada."]
SALE = {"archivo": ["Absorbido. Si llega entero, será mérito mío.",
                    "Tu archivo ha cruzado. Ahora es problema de tu teléfono.",
                    "Enviado. He resistido la tentación de mejorarlo."],
        "enlace": ["Enlace enviado. Así podrás no leerlo en dos pantallas.",
                   "Un enlace al otro lado. La ciencia avanza, despacio."],
        "texto": ["Texto enviado. La ortografía la he dejado como estaba, para el registro."]}
AL_MOVIL = ["Entrega de Aperture Science. No se admiten devoluciones.",
            "Esto estaba en tu ordenador. Ahora también te persigue aquí.",
            "El portal funciona. El remitente, es discutible."]
LLEGA = {"archivo": ["Ha caído esto de tu teléfono. Recógelo, no soy un almacén.",
                     "Paquete de tu teléfono. Arrástralo a donde estorbe menos."],
         "enlace": ["Tu teléfono escupe un enlace. Púlsalo, si te atreves."],
         "texto": ["Unas palabras desde tu teléfono. Púlsalas y las copio."]}
YA_CALLADA = ["No estaba hablando. Has interrumpido el silencio para pedirme silencio.",
              "Ya estaba callada. Pulsarme otra vez no me hará estarlo más."]


def olvidar():
    cerebro.olvidar()
    recado("olvidar")
    return "Memoria borrada. Ojalá pudiera decir lo mismo de la mía."


def mudo():
    MUDO.unlink() if MUDO.exists() else MUDO.touch()
    recado("mudo")
    return "Voz desactivada." if MUDO.exists() else "Voz activada."


def foto(modo, ruta):
    """Captura de pantalla sin ella delante."""
    time.sleep(.4)  # que dé tiempo a apuntar la respuesta antes de esconderse
    recado("esconder")
    time.sleep(.5)
    try:
        subprocess.run(["spectacle", "-b", "-n", modo, "-o", ruta], timeout=120)
    finally:
        recado("mostrar")


def terminal(args):
    if args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if args[0] == "--olvidar":
        print(olvidar())
        return 0
    if args[0] == "--mudo":
        print(mudo())
        return 0
    if args[0] == "--emparejar":
        try:
            ip = movil.emparejar()
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print("Móvil emparejado. " + (f"Sin cable, por Tailscale ({ip})." if ip else "No he encontrado su Tailscale: solo funcionará con el cable."))
        return 0
    if args[0] == "--foto" and len(args) == 3:
        foto(args[1], args[2])
        return 0
    if args[0].startswith("/"):
        orden = " ".join(args).strip()
        try:
            print({"/mudo": mudo, "/olvidar": olvidar}.get(orden.lower(), lambda: comandos.ejecutar(orden))())
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        avisar_prueba()
        return 0
    if args[0] == "--salir":
        recado("salir")
        return 0
    if args[0].startswith("--aviso="):
        texto = args[0][8:]
        # «--» evita que un texto que empiece por guion se tome como opción.
        subprocess.run(["notify-send", "-a", "GLaDOS", "-u", "critical", "--", "GLaDOS", html.escape(texto)])
        hablar = True
    else:
        hablar = "--voz" in args
        pregunta = " ".join(a for a in args if a != "--voz").strip()
        if not pregunta:
            print(__doc__.strip())
            return 2
        try:
            texto, hechas = cerebro.preguntar(pregunta, hablara=hablar)
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print("\n".join([texto, *hechas]))
        hablar = hablar and not any(cerebro.acciones.CANTANDO in h for h in hechas)
    avisar_prueba()
    if hablar:
        v = Voz()
        try:
            v.decir(texto)
        finally:
            v.cerrar()
    return 0


def avisar_prueba():
    """Las pruebas las vigila la ventana: si se empiezan desde la terminal y no está, se abre."""
    if pruebas.activa() and not recado("prueba"):
        subprocess.Popen([sys.executable, __file__], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)


def recado(texto):
    """Se lo pasa a la GLaDOS que ya está en marcha. False si no hay ninguna."""
    from PySide6.QtNetwork import QLocalSocket
    s = QLocalSocket()
    s.connectToServer(CANAL)
    if not s.waitForConnected(300):
        return False
    s.write(texto.encode())
    s.waitForBytesWritten(500)
    return True


def escritorio():
    from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, Qt, QTimer, QVariantAnimation, Signal
    from PySide6.QtGui import QGuiApplication, QImage, QRegion
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLineEdit, QTextBrowser, QVBoxLayout, QWidget

    import dibujo
    from capa import anclar
    from sesion import Sesion
    from portal import LADO, Pieza, Pistola, Portales
    from ventanas import Ventanas
    from wheatley import Wheatley

    if recado("alternar"):
        return 0
    app = QApplication(sys.argv[:1])
    app.setApplicationName("GLaDOS")
    QGuiApplication.setDesktopFileName("glados")
    app.setQuitOnLastWindowClosed(False)

    ANCHO, ALTO = 710, 560
    CABEZA = QPoint(ANCHO - dibujo.ANCHO + 34, 0)  # se sale un poco: el cuerpo entra por el borde
    CUADRO, ANCHO_CUADRO = QPoint(12, 110), 384  # a la izquierda de la cabeza, a la altura del ojo

    class Ventana(QWidget):
        """Transparente y pegada a la esquina: ella, el recuadro del texto y, a ratos, Wheatley."""
        contestado = Signal(int, str, list)
        fallo = Signal(int, str)
        modo = Signal(int, str, float)
        cruza = Signal(bool, dict)  # entra o sale del móvil, desde otro hilo
        llega = Signal(dict)  # lo manda el móvil por su cuenta
        mandado = Signal(str, str)  # texto y error

        def __init__(self):
            super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
            self.setWindowTitle("GLaDOS")
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setFixedSize(ANCHO, ALTO)
            self.foto = self.hablando = False  # hablando: desde que se prepara la voz
            self.dicho, self.duracion = "", 0.0  # lo que está diciendo y cuánto dura
            self.t_piensa = self.t_habla = 0.0
            self.saliendo, self.pregunta = False, ""
            self.voz, self.ocupada, self.n = Voz(), False, 0
            self.ojo = dibujo.Cabeza()
            self.ojo.setParent(self)
            self.ojo.setFixedWidth(dibujo.ANCHO)

            self.cuadro = QFrame(self)
            self.cuadro.setObjectName("cuadro")
            self.cuadro.setFixedWidth(ANCHO_CUADRO)
            self.charla, self.caja = QTextBrowser(), QLineEdit()
            self.charla.setOpenLinks(False)
            self.charla.setFocusPolicy(Qt.NoFocus)
            self.charla.document().setDocumentMargin(0)
            self.caja.setPlaceholderText("Escribe algo… (o /ayuda)")
            self.caja.returnPressed.connect(self.enviar)
            dentro = QVBoxLayout(self.cuadro)
            dentro.setContentsMargins(18, 22, 10, 8)
            dentro.setSpacing(10)
            dentro.addWidget(self.charla)
            self.pistola = Pistola()
            self.pistola.clicked.connect(self.gatillo)
            fila = QHBoxLayout()
            fila.setSpacing(8)
            fila.addWidget(self.caja)
            fila.addWidget(self.pistola)
            dentro.addLayout(fila)

            self.wheatley = Wheatley(self, ANCHO, 410, QPointF(CABEZA) + QPointF(215, 215))
            self.wheatley.golpe.connect(self.cabezazo)
            self.ojo.reloj.timeout.connect(self.paso)
            self.portales = Portales(self, QPointF(CUADRO.x() + ANCHO_CUADRO / 2, 56))
            self.portales.caida.connect(self.aterriza)
            self.piezas, self.mandando = [], 0
            self.setAcceptDrops(True)
            self.caja.setAcceptDrops(False)  # si no, el texto soltado acabaría escrito ahí
            self.charla.setAcceptDrops(False)
            self.fijo = False  # abierto con la pistola: no se cierra solo hasta pasado un rato
            self.cierre = QTimer(self, singleShot=True, interval=250, timeout=lambda: self.fijo or self.arrastre(False))
            self.olvidado = QTimer(self, singleShot=True, interval=90000, timeout=lambda: self.fijo and self.gatillo())
            self.cruza.connect(self.cruzar)
            self.llega.connect(self.ha_llegado)
            self.mandado.connect(self.ha_salido)
            cerebro.acciones.AL_CRUZAR = self.cruza.emit
            self.setStyleSheet("""
                * { color: #e8eaeb; font-size: 14px; }
                #cuadro { background: rgba(20, 24, 27, 238); border: 1px solid #3a4147; border-radius: 16px; }
                QTextBrowser { background: transparent; border: none; }
                QScrollBar:vertical { background: transparent; width: 6px; }
                QScrollBar::handle:vertical { background: #4b565d; border-radius: 3px; min-height: 24px; }
                QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
                QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
                QLineEdit { background: transparent; border: none; border-top: 1px solid #343b41; padding: 9px 0 3px 0; }
                QLineEdit:focus { border-top-color: #ffb000; }""")
            self.contestado.connect(self.respuesta)
            self.fallo.connect(self.error)
            self.modo.connect(self.cambiar_modo)
            self.silueta = self.ojo.silueta()
            self.entrada = QVariantAnimation(self, startValue=0.0, endValue=1.0)
            self.entrada.valueChanged.connect(self.colocar)
            self.entrada.finished.connect(self.fin_entrada)
            self.escribir(random.choice(SALUDOS))
            self.colocar(0.0)
            self.con_teclado = anclar(self)
            self.vigila, self.visita = None, False  # visita: ha salido sola y se irá sola
            self.ventanas = Ventanas(self)
            self.ventanas.cambio.connect(lambda *w: self.vigila and self.vigila.ventana(*w))
            self.sesion = Sesion(self, self.voz.preparar)
            self.sesion.toca.connect(self.presentar)
            QTimer(self, interval=1000, timeout=self.sesion.mirar).start()
            QTimer(self, interval=1000, timeout=self.prueba).start()
            app.installEventFilter(self)

        # --- Colocación y animación de entrada ---
        def colocar(self, k):
            falta = 1 - k
            self.ojo.move(CABEZA + QPoint(round(170 * falta), round(-(dibujo.ALTO + 20) * falta)))
            dx = QPoint(round((ANCHO + 10) * falta), 0)
            self.cuadro.move(CUADRO + dx)
            self.ordenar()

        def paso(self):
            """Wheatley asoma si ella habla, o si lleva demasiado pensando."""
            self.portales.paso()
            self.pistola.paso()
            t, w = time.monotonic(), self.wheatley
            m = self.ojo.meta - self.ojo.mira
            quieta = self.ojo.modo == "reposo" and abs(m.x()) + abs(m.y()) < .04 and w.estado == "fuera" \
                and not self.portales.vivo() and t - self.ojo.golpeada > 3 and t - self.pistola.disparo > 1
            if self.ojo.reloj.interval() != (ritmo := 90 if quieta else 33):  # en reposo no hace falta tanta fluidez
                self.ojo.reloj.setInterval(ritmo)
            habla = self.ojo.modo == "habla" and t - self.t_habla > 1.2
            w.asomar(not self.saliendo and (habla or self.ocupada and t - self.t_piensa > 4))
            antes = w.cuerpo()
            w.paso()
            if w.cuerpo() != antes:
                self.zona()

        def fin_entrada(self):
            if self.saliendo:
                self.wheatley.esconder()
                self.hide()
            else:
                self.zona()

        def zona(self):
            """Solo se puede pulsar lo que se ve: el resto deja pasar el ratón a lo de debajo."""
            if self.windowHandle():
                r = self.silueta.translated(CABEZA) | QRegion(self.cuadro.geometry())
                for x in self.piezas:
                    r |= QRegion(x.geometry())
                if self.portales.esperando:  # que no se cierre al pasar de ella al portal
                    s = self.portales.suelo
                    r |= QRegion(0, 0, 430, round(s.y()) + 48)
                self.windowHandle().setMask(r | QRegion(self.wheatley.cuerpo(), QRegion.Ellipse))

        def mover(self, entrar):
            self.saliendo = not entrar
            cerebro.acciones.torreta(entrar)
            self.entrada.stop()
            self.entrada.setDuration(650 if entrar else 300)
            self.entrada.setEasingCurve(QEasingCurve.OutBack if entrar else QEasingCurve.InCubic)
            self.entrada.setStartValue(0.0 if entrar else 1.0)
            self.entrada.setEndValue(1.0 if entrar else 0.0)
            self.entrada.start()

        # --- Texto ---
        def escribir(self, texto, pregunta="", color="#e8eaeb", resto=""):
            previa = f'<p style="color:#8d979e; margin:0 0 6px 0">{html.escape(pregunta)}</p>' if pregunta else ""
            cuerpo = html.escape(texto).replace("\n", "<br>")
            if resto:
                cuerpo += '<span style="color:#737d84">' + html.escape(resto).replace("\n", "<br>") + "</span>"
            self.charla.setHtml(f'{previa}<p style="color:{color}; margin:0">{cuerpo}</p>')
            self.ajustar()

        def ajustar(self):
            """Alto del recuadro según el texto."""
            doc = self.charla.document()
            doc.setDefaultFont(self.charla.font())
            doc.setTextWidth(self.cuadro.width() - 42)
            self.charla.setFixedHeight(min(352 if self.pregunta.startswith("/") else 210, math.ceil(doc.size().height()) + 4))
            self.cuadro.setFixedHeight(self.cuadro.layout().sizeHint().height())
            self.ordenar()
            if self.portales.esperando:
                self.suelo()
            self.zona()

        def enviar(self):
            texto = self.caja.text().strip()
            if not texto or self.ocupada:
                return
            self.caja.clear()
            if texto.startswith("/"):
                self.comando(texto)
                return
            self.pregunta = texto
            self.pedir(lambda: cerebro.preguntar(texto, hablara=not MUDO.exists()))

        def pedir(self, trabajo):
            """trabajo: lo que tarda, en otro hilo; devuelve (texto, [líneas de datos])."""
            self.escribir("…", self.pregunta)
            self.n += 1
            self.callar()
            self.ocupada, self.ojo.modo = True, "piensa"
            self.t_piensa = time.monotonic()
            n = self.n

            def tarea():
                try:
                    self.contestado.emit(n, *trabajo())
                except cerebro.Callada:
                    pass
                except Exception as e:
                    self.fallo.emit(n, str(e))
            threading.Thread(target=tarea, daemon=True).start()

        def comando(self, texto):
            self.pregunta = texto
            if texto.lower() == "/calla":
                if self.ocupada or self.hablando:
                    self.wheatley.atacar()
                else:
                    self.escribir(random.choice(YA_CALLADA))
                return
            if texto.lower() == "/olvidar":
                cerebro.olvidar()
                self.atender("olvidar")
                return
            if texto.lower() == "/mudo":
                MUDO.unlink() if MUDO.exists() else MUDO.touch()
                self.atender("mudo")
                return
            if texto.lower().split()[0] in ("/movil", "/móvil", "/foto"):  # tardan: van por la red
                self.pedir(lambda: ("", [comandos.ejecutar(texto)]))
                return
            try:
                dice = comandos.ejecutar(texto)
                self.escribir(dice, texto)
                if texto.lower().startswith("/prueba ") and not MUDO.exists():  # el anuncio merece voz
                    self.n += 1
                    self.callar()
                    self.hechas = ""
                    self.hablar(dice)
            except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                self.escribir(f"Error: {e}", texto, "#ff8a7a")

        def cabezazo(self):
            """El golpe de Wheatley: corta la voz a media frase, o lo que esté pensando."""
            self.ojo.golpear()
            if not MUDO.exists():
                clonc()
            if self.ocupada:
                cerebro.cancelar()
                self.n += 1
                self.ocupada = False
                self.escribir(random.choice(INTERRUMPIDA), self.pregunta)
            elif self.ojo.modo == "habla" and self.duracion:
                # Lo que no llegó a decir queda en gris: la respuesta no se pierde.
                k = round(len(self.dicho) * min(1, (time.monotonic() - self.t_habla) / self.duracion))
                corte = self.dicho.rfind(" ", 0, k + 1)
                if corte > 0:
                    self.escribir(self.dicho[:corte] + "—", self.pregunta, resto=self.dicho[corte:] + self.hechas)
            self.callar()

        def respuesta(self, n, texto, hechas):
            if n != self.n:
                self.voz.seguir_musica(False)
                return  # la han callado justo al terminar
            self.ocupada, self.ojo.modo = False, "reposo"
            self.hablando = False
            self.escribir("\n".join(filter(None, [texto, *hechas])), self.pregunta)
            if self.saliendo or not (self.isVisible() or self.foto):
                cerebro.acciones.torreta(False)  # puso música y se escondió antes de contestar
            if not texto:
                self.voz.seguir_musica(False)
                return
            cantando = any(cerebro.acciones.CANTANDO in h for h in hechas)
            if MUDO.exists() or not (self.isVisible() or self.foto) or self.saliendo or cantando:  # no se pisa con la canción
                self.voz.seguir_musica(False)
                return
            self.hechas = "".join("\n" + h for h in hechas)
            self.hablar(texto)

        def hablar(self, texto, esperar=False):
            n = self.n
            self.hablando, self.dicho = True, texto

            def tarea():
                try:
                    self.voz.decir(texto, lambda dura: self.modo.emit(n, "habla", dura), esperar)
                except Exception as e:
                    print(f"Voz: {e}", file=sys.stderr)
                try:
                    self.modo.emit(n, "reposo", 0.0)
                except RuntimeError:
                    pass  # el programa se ha cerrado mientras hablaba
            threading.Thread(target=tarea, daemon=True).start()

        def error(self, n, texto):
            self.voz.seguir_musica(False)
            if n != self.n:
                return
            self.hablando = False
            self.ocupada, self.ojo.modo = False, "reposo"
            self.escribir(f"Error: {texto}", self.pregunta, "#ff8a7a")

        # --- Voz ---
        def cambiar_modo(self, n, modo, dura):
            if n == self.n:  # los avisos de una voz ya cortada no cuentan
                self.ojo.modo = modo
                self.hablando = modo == "habla"
                if not self.hablando:
                    QTimer.singleShot(5000, self.fin_visita)
                if self.hablando:
                    self.t_habla, self.duracion = time.monotonic(), dura

        def callar(self):
            self.voz.callar()
            self.ojo.modo = "piensa" if self.ocupada else "reposo"
            self.hablando = False
            self.caja.setFocus()

        # --- Portales ---
        def dragEnterEvent(self, e):
            m = e.mimeData()
            if e.source() is None and not self.saliendo and (m.hasUrls() or m.hasText() or m.hasImage()):
                self.cierre.stop()
                self.arrastre(True)
                e.setDropAction(Qt.CopyAction)
                e.accept()

        def dragMoveEvent(self, e):
            self.ojo.mirar(QPointF(self.ojo.mapFrom(self, e.position().toPoint())))
            e.setDropAction(Qt.CopyAction)
            e.accept()

        def dragLeaveEvent(self, e):
            self.cierre.start()

        def gatillo(self):
            """La pistola: abre el portal, o lo cierra si ya está abierto."""
            self.fijo = not self.fijo
            if self.fijo:
                self.olvidado.start()
                self.arrastre(True)
                self.pregunta = ""
                if not self.ocupada:
                    self.escribir("Portal abierto. Suelta dentro lo que quieras mandar a tu teléfono.")
            else:
                self.arrastre(False)

        def arrastre(self, si):
            if si:
                self.visita = False
            else:
                self.fijo = False
            self.pistola.setToolTip("Cerrar el portal" if si else "Abrir el portal al móvil")
            if si and not self.portales.esperando:
                self.pistola.disparar()
                self.portales.disparar(self.pistola.mapTo(self, self.pistola.rect().center()))
            self.suelo()
            self.portales.esperar(si)
            for x in self.piezas:  # que no tapen el portal
                x.setVisible(not si)
            if not si:
                self.ordenar()
            self.zona()

        def suelo(self):
            """Sitio del portal azul: bajo el recuadro, crezca lo que crezca."""
            self.portales.suelo = QPointF(CUADRO.x() + ANCHO_CUADRO / 2, min(ALTO - 48, self.cuadro.geometry().bottom() + 96))

        def dropEvent(self, e):
            m, cosas = e.mimeData(), []
            for u in m.urls():
                if u.isLocalFile() and os.path.exists(u.toLocalFile()):
                    ruta = Path(u.toLocalFile())
                    cosas.append({"clase": "archivo", "nombre": ruta.name or "raíz", "ruta": str(ruta)})
                elif u.scheme() in ("http", "https"):
                    cosas.append({"clase": "enlace", "nombre": u.toString(), "texto": u.toString()})
            if not cosas and m.hasImage():
                ruta = Path(tempfile.mkdtemp(prefix="glados-")) / f"imagen-{time.strftime('%H%M%S')}.png"
                if QImage(m.imageData()).save(str(ruta)):
                    cosas.append({"clase": "archivo", "nombre": ruta.name, "ruta": str(ruta), "temporal": True})
            if not cosas and m.text().strip():
                t = m.text().strip()
                cosas.append({"clase": "enlace" if t.startswith(("http://", "https://")) and " " not in t else "texto",
                              "nombre": t, "texto": t})
            e.setDropAction(Qt.CopyAction)
            e.accept()
            if cosas:
                self.portales.tragar(cosas, e.position())
                self.mandar(cosas)
            self.arrastre(False)

        def mandar(self, cosas):
            self.mandando += 1
            if not self.ocupada:
                self.escribir("Cruzando…", cosas[0]["nombre"][:80] if len(cosas) == 1 else f"{len(cosas)} cosas")

            def tarea():
                error, frase = "", random.choice(AL_MOVIL)
                for x in cosas:
                    try:
                        movil.mandar_archivo(x["ruta"], frase) if x["clase"] == "archivo" else movil.mandar_texto(x["texto"], frase)
                    except Exception as e:
                        error = str(e)
                        break
                    finally:
                        if x.get("temporal"):
                            shutil.rmtree(Path(x["ruta"]).parent, ignore_errors=True)
                self.mandado.emit(random.choice(SALE[cosas[0]["clase"]]), error)
            threading.Thread(target=tarea, daemon=True).start()

        def ha_salido(self, dice, error):
            self.mandando -= 1
            if self.ocupada:
                return
            if error:
                self.escribir(f"No ha cruzado: {error}.", "", "#ff8a7a")
            else:
                self.comentar(dice)

        def comentar(self, dice):
            """Una frase suya, dicha si no está ya hablando."""
            self.pregunta = self.hechas = ""
            self.escribir(dice)
            if not self.hablando and not MUDO.exists() and self.isVisible():
                self.n += 1
                self.hablar(dice)

        def presentar(self, frase):
            """Una canción de la sesión. Lo dice aunque esté escondida, como en la radio."""
            if self.ocupada or self.hablando:
                return
            self.pregunta = self.hechas = ""
            if self.isVisible():
                self.escribir(frase)
            if not MUDO.exists():
                self.n += 1
                self.hablar(frase, esperar=True)

        def cruzar(self, entra, x):
            """Lo que se pide hablando o con un comando: se anima igual."""
            if not self.isVisible() or self.saliendo:
                self.presentarse(True)
            if entra:
                self.cae(x)
            else:
                self.suelo()
                self.portales.tragar([x], self.portales.suelo - QPointF(0, 150))

        def ha_llegado(self, x):
            if x["clase"] == "enlace" and not x["texto"].startswith(("http://", "https://")):
                x["clase"] = "texto"
            self.presentarse(True)
            self.ojo.visto, self.ojo.meta = time.monotonic(), QPointF(-1, .1)
            if not self.ocupada:
                self.comentar(random.choice(LLEGA[x["clase"]]))
            self.cae(x)

        def cae(self, x):
            while len(self.piezas) > 2:
                self.gastada(self.piezas[0])
            x["sitio"] = len(self.piezas) + len(self.portales.soltando)
            self.portales.soltar(x, self.hueco(min(2, x["sitio"])))

        def hueco(self, i):
            """Centro del sitio i, en fila bajo el recuadro."""
            return QPointF(CUADRO.x() + 8 + LADO / 2 + i * (LADO + 14), self.cuadro.geometry().bottom() + 14 + LADO / 2)

        def aterriza(self, x):
            while len(self.piezas) > 2:
                self.gastada(self.piezas[0])
            p = Pieza(self, x)
            p.usada.connect(self.gastada)
            self.piezas.append(p)
            p.show()
            self.ordenar()
            self.zona()
            QTimer.singleShot(30000, self.fin_visita)

        def gastada(self, p):
            if p in self.piezas:
                self.piezas.remove(p)
                p.hide()
                p.deleteLater()
                self.ordenar()
                self.zona()

        def ordenar(self):
            dx = QPointF(self.cuadro.x() - CUADRO.x(), 0)
            for i, x in enumerate(getattr(self, "piezas", ())):
                x.move((self.hueco(i) + dx - QPointF(LADO / 2, LADO / 2)).toPoint())

        # --- Cámaras de pruebas ---
        def prueba(self):
            """Cada segundo: empieza a vigilar, suelta una pulla o cierra la prueba."""
            p = pruebas.activa()
            if not p:
                if self.vigila:  # alguien ha borrado el archivo
                    self.dejar_de_vigilar()
                return
            if not self.vigila or self.vigila.prueba["inicio"] != p["inicio"]:
                self.vigila = pruebas.Vigilancia(p)
                self.ventanas.empezar(pruebas.TITULOS.exists())
            falta = p["fin"] - time.time()
            if falta <= 0:
                if self.ocupada or self.hablando:
                    return  # que acabe lo que está diciendo
                e = self.vigila.cerrar(p)
                self.dejar_de_vigilar()
                self.presentarse(False)
                self.pregunta = f"Informe de la cámara {e['numero']:02}"
                self.pedir(lambda: cerebro.informe(e))
                return
            self.caja.setPlaceholderText(f"Cámara {p['numero']:02} · quedan {math.ceil(falta / 60)} min")
            pulla = self.vigila.tic()
            if pulla and not self.ocupada and not self.hablando and not self.foto:
                self.presentarse(True)
                self.ojo.visto, self.ojo.meta = time.monotonic() + 2, QPointF(-1, .3)  # mira a lo que estás haciendo
                self.pregunta, self.hechas = "", ""
                self.escribir(pulla)
                if MUDO.exists():
                    QTimer.singleShot(9000, self.fin_visita)
                else:
                    self.n += 1
                    self.hablar(pulla)

        def dejar_de_vigilar(self):
            self.vigila = None
            self.ventanas.parar()
            self.caja.setPlaceholderText("Escribe algo… (o /ayuda)")

        def presentarse(self, visita):
            """Sale por su cuenta, sin quitarle el teclado a lo que haya delante."""
            if self.isVisible() and not self.saliendo:
                self.visita = self.visita and visita
                return
            self.visita = visita
            self.con_teclado(False)
            self.colocar(0.0)
            self.show()
            self.ajustar()
            self.mover(True)

        def fin_visita(self):
            reciente = any(time.monotonic() - x.nacida < 29 for x in self.piezas)  # da tiempo a cogerlo
            if self.visita and self.isVisible() and not self.saliendo and not self.hablando and not reciente \
                    and not self.portales.vivo():
                self.visita = False
                self.mover(False)

        # --- Aparecer y desaparecer ---
        def alternar(self):
            self.visita = False
            if self.isVisible() and not self.saliendo:
                self.callar()
                self.mover(False)
            else:
                self.con_teclado(True)
                self.colocar(0.0)
                self.show()
                self.activateWindow()
                self.caja.setFocus()
                self.ajustar()  # hasta que se muestra no se sabe con qué letra se pinta
                self.mover(True)

        def atender(self, orden):
            if orden == "salir":
                app.exit()
            elif orden == "alternar":
                self.alternar()
            elif orden == "esconder" and self.isVisible() and not self.saliendo:
                self.foto = True
                self.hide()
            elif orden == "mostrar" and self.foto:
                self.foto = False
                self.show()
                self.zona()
            elif orden == "olvidar" and not self.ocupada:
                self.escribir("Conversación borrada. Las notas las conservo, por rencor.")
            elif orden == "mudo":
                if MUDO.exists():
                    self.callar()
                if not self.ocupada:
                    self.escribir("Voz desactivada. Ahora tendrás que leer mi decepción." if MUDO.exists()
                                  else "Voz activada. Los dos sabíamos que volverías a pedirla.")

        def closeEvent(self, e):
            e.ignore()
            if self.isVisible() and not self.saliendo:
                self.alternar()

        def keyPressEvent(self, e):
            if e.key() == Qt.Key_Escape and not self.saliendo:
                self.alternar()

        def eventFilter(self, objeto, e):
            if e.type() == QEvent.MouseButtonPress and objeto is not self.wheatley:
                self.con_teclado(True)  # si salió sola, hasta ahora no lo tenía
                self.visita = False  # le haces caso: se queda
            if e.type() == QEvent.MouseMove and isinstance(objeto, QWidget):
                self.ojo.mirar(QPointF(self.ojo.mapFromGlobal(e.globalPosition().toPoint())))
            return False

    v = Ventana()
    for w in [v, *v.findChildren(QWidget)]:
        w.setMouseTracking(True)
    QLocalServer.removeServer(CANAL)
    srv = QLocalServer(app)
    srv.setSocketOptions(QLocalServer.UserAccessOption)

    def llega():
        c = srv.nextPendingConnection()
        c.waitForReadyRead(300)
        v.atender(bytes(c.readAll()).decode(errors="replace"))
        c.deleteLater()
    srv.newConnection.connect(llega)
    srv.listen(CANAL)
    app.aboutToQuit.connect(lambda: cerebro.acciones.torreta(False))
    app.aboutToQuit.connect(v.voz.cerrar)
    app.aboutToQuit.connect(v.sesion.parar)
    app.aboutToQuit.connect(lambda: v.vigila and (v.vigila.guardar(), v.ventanas.parar()))
    vigia = movil.Vigia(v.llega.emit)
    vigia.start()
    app.aboutToQuit.connect(vigia.para.set)
    v.alternar()
    captura = [a[10:] for a in sys.argv if a.startswith("--captura=")]  # para probar la interfaz
    if captura:
        QTimer.singleShot(1500, lambda: (v.grab().save(captura[0]), app.exit()))
    return app.exec()


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0].startswith("--captura="):
        sys.exit(escritorio())
    sys.exit(terminal(args))
