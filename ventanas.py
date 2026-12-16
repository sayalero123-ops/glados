"""Avisa de qué programa está delante. KWin no lo cuenta fuera, así que se le carga un guion
pequeño que nos llama por D-Bus en cada cambio; se quita en cuanto acaba la prueba."""
import sys

from PySide6.QtCore import ClassInfo, QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection

import acciones

NOMBRE, RUTA = "glados-pruebas", "/pruebas"
GUION = """const TITULOS = %s;
let previa = null;
function manda() {
    const w = workspace.activeWindow;
    callDBus("%s", "%s", "local.glados.Ventanas", "delante", w ? String(w.desktopFileName) : "",
             w ? String(w.resourceClass) : "", TITULOS && w ? String(w.caption) : "");
}
function cambia(w) {
    if (TITULOS) {
        if (previa) { try { previa.captionChanged.disconnect(manda); } catch (e) {} }
        previa = w;
        if (w) w.captionChanged.connect(manda);
    }
    manda();
}
workspace.windowActivated.connect(cambia);
cambia(workspace.activeWindow);
"""


@ClassInfo({"D-Bus Interface": "local.glados.Ventanas"})
class Ventanas(QObject):
    cambio = Signal(str, str, str)  # id del .desktop, clase y título (vacío si no se pide)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.bus = QDBusConnection.sessionBus()
        self.bus.registerObject(RUTA, self, QDBusConnection.RegisterOption.ExportAllSlots)

    @Slot(str, str, str)
    def delante(self, escritorio, clase, titulo):
        self.cambio.emit(escritorio, clase, titulo)

    def _kwin(self, *orden):
        return acciones._ejecutar("qdbus6", "org.kde.KWin", "/Scripting", *orden)

    def empezar(self, titulos):
        guion = acciones.DATOS / "ventanas.js"
        guion.write_text(GUION % ("true" if titulos else "false", self.bus.baseService(), RUTA))
        try:
            self._kwin("unloadScript", NOMBRE)
            self._kwin("loadScript", str(guion), NOMBRE)
            self._kwin("start")
        except Exception as e:  # sin esto la prueba sigue, pero a ciegas
            print(f"No puedo ver las ventanas: {e}", file=sys.stderr)

    def parar(self):
        try:
            self._kwin("unloadScript", NOMBRE)
        except Exception as e:
            print(f"No puedo descargar el guion de KWin: {e}", file=sys.stderr)
