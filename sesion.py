"""La sesión de DJ: sigue a Metrolist y avisa cuando toca presentar una canción."""
import json
import threading
import time

from PySide6.QtCore import QObject, QProcess, Signal

from acciones import SESION, llano


class Sesion(QObject):
    toca = Signal(str)  # la frase que hay que decir ya

    def __init__(self, padre, preparar):
        super().__init__(padre)
        self.preparar, self.lista, self.fecha, self.dentro = preparar, [], 0, False
        self.oye = QProcess(self)
        self.oye.readyReadStandardOutput.connect(self.leer)

    def mirar(self):
        """Cada segundo: si hay una sesión nueva en el archivo, la sigue."""
        try:
            fecha = SESION.stat().st_mtime
        except OSError:
            if self.lista:
                self.acabar()
            return
        if fecha == self.fecha:
            return
        self.fecha = fecha
        if time.time() - fecha > 6 * 3600:
            self.acabar()
            return
        try:
            self.lista = json.loads(SESION.read_text())
        except (OSError, ValueError):
            self.fecha = 0  # a medio escribir: otra vez en un segundo
            return
        self.dentro = False
        self.adelantar(0)
        self.parar()
        self.oye.start("playerctl", ["-p", "metrolist", "--follow", "metadata", "--format", "{{title}}"])

    def leer(self):
        for linea in bytes(self.oye.readAllStandardOutput()).decode(errors="replace").splitlines():
            if linea.strip():
                self.suena(llano(linea))

    def suena(self, titulo):
        i = next((i for i, c in enumerate(self.lista) if llano(c["title"]) == titulo), None)
        if i is None:
            if self.dentro:  # han puesto otra cosa, o se ha acabado
                self.acabar()
            return
        self.dentro = True
        frase, self.lista[i]["frase"] = self.lista[i]["frase"], ""
        if frase:
            self.toca.emit(frase)
        self.adelantar(i)

    def adelantar(self, i):
        """Genera ya la voz de la siguiente presentación."""
        if frase := next((c["frase"] for c in self.lista[i + 1:] if c["frase"]), ""):
            threading.Thread(target=self.preparar, args=(frase,), daemon=True).start()

    def parar(self):
        self.oye.kill()
        self.oye.waitForFinished(1000)

    def acabar(self):
        self.lista, self.dentro = [], False
        SESION.unlink(missing_ok=True)
        self.parar()
