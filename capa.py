"""Ancla una ventana de Qt a la esquina superior derecha con layer-shell.

Wayland no deja que una ventana elija su sitio; las de tipo «capa» (paneles, cajones) sí. No
hay módulo de Python para LayerShellQt, así que se llama a la biblioteca de KDE con ctypes.
"""
import ctypes
import sys

ARRIBA, DERECHA = 1, 8
CAPA_SUPERIOR, TECLADO_SI_HACE_FALTA = 2, 2


def anclar(ventana):
    """Hay que llamarla antes de mostrar el QWidget. Devuelve una función que dice si la ventana
    puede recibir el teclado (no hace nada si no hay layer-shell)."""
    import shiboken6
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.platformName() != "wayland":
        return lambda si: None
    try:
        lib = ctypes.CDLL("libLayerShellQtInterface.so.6")
        f = {n: getattr(lib, "_ZN12LayerShellQt6Window" + s) for n, s in (
            ("get", "3getEP7QWindow"), ("anclas", "10setAnchorsE6QFlagsINS0_6AnchorEE"),
            ("capa", "8setLayerENS0_5LayerE"), ("zona", "16setExclusiveZoneEi"),
            ("teclado", "24setKeyboardInteractivityENS0_21KeyboardInteractivityE"))}
    except (OSError, AttributeError) as e:
        print(f"Sin layer-shell, saldrá como ventana normal: {e}", file=sys.stderr)
        return lambda si: None
    ventana.winId()  # obliga a crear el QWindow
    f["get"].restype, f["get"].argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    capa = f["get"](shiboken6.getCppPointer(ventana.windowHandle())[0])
    for nombre, valor in (("anclas", ARRIBA | DERECHA), ("capa", CAPA_SUPERIOR),
                          ("zona", 0), ("teclado", TECLADO_SI_HACE_FALTA)):  # zona 0: respeta la barra
        f[nombre].restype, f[nombre].argtypes = None, [ctypes.c_void_p, ctypes.c_int]
        f[nombre](capa, valor)
    return lambda si: f["teclado"](capa, TECLADO_SI_HACE_FALTA if si else 0)
