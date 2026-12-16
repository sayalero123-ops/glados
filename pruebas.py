"""Las cámaras de pruebas: un rato de concentración con objetivo, vigilancia, nota y expediente.

prueba.json la escriben quien la empieza y quien la termina; el progreso solo lo lleva la
ventana de GLaDOS (Vigilancia), así no se pisan. De las ventanas solo se guarda el nombre del
programa; el título ni se pide, salvo que se active /titulos, y aun así no se guarda.
"""
import configparser
import json
import random
import re
import time

import acciones

ACTIVA = acciones.DATOS / "prueba.json"
EXPEDIENTE = acciones.DATOS / "expediente.json"
TITULOS = acciones.DATOS / "mirar-titulos"  # si existe, en el navegador también mira el título
GRACIA = 20  # segundos de distracción que deja pasar antes de decir nada
REPETIR = (0, 180, 360, 600)  # y cuánto espera entre una pulla y la siguiente
SITIOS = {"youtube": "YouTube", "twitch": "Twitch", "netflix": "Netflix", "tiktok": "TikTok", "instagram": "Instagram",
          "reddit": "Reddit", "prime video": "Prime Video", "disney+": "Disney+", "facebook": "Facebook"}
PULLAS = {
    "juego": ["{p}. Interesante. Tu objetivo era «{o}», y no veo ninguna relación. La he buscado.",
              "Has abierto {p}. Lo anoto en la casilla de fuerza de voluntad, que sigue vacía.",
              "Cámara {n}: el sujeto abandona «{o}» por {p}. El grupo de control, una planta, sigue en su sitio."],
    "video": ["{p}. La pantalla se mueve y tú no. Recuerda que el objetivo era «{o}».",
              "Veo que «{o}» ahora incluye mirar {p}. La ciencia avanza por caminos que no reconoce nadie.",
              "Sigues con {p}. He reducido la dificultad de la prueba. Por compasión estadística."],
    "chat": ["{p}. Seguro que era urgente. Casi nunca lo es, pero seguro que esta vez sí.",
             "Cámara {n}: el sujeto conversa en {p}. «{o}» espera, con más paciencia que yo.",
             "Les puedes decir a tus contactos de {p} que estás en mitad de un experimento. Técnicamente es verdad."],
    "otra vez": ["Otra vez {p}. Ya no es una distracción, es una línea de investigación.",
                 "{p}, de nuevo. Van {m} en total. Yo solo mido. Juzgar me sale solo.",
                 "Sigo aquí. Tú sigues en {p}. Solo una de las dos cosas estaba prevista."],
}
ANUNCIOS = ["Cámara {n}. Objetivo: {o}. Duración: {m}. Probabilidad de éxito: conmovedora.",
            "Cámara {n} preparada. Vas a dedicar {m} a «{o}». He apostado en contra, para mantener la objetividad.",
            "Empieza la cámara {n}: {o}, {m}. Puedes mirar a cualquier sitio. Yo también."]


def _leer(ruta, si_no):
    try:
        return json.loads(ruta.read_text())
    except (OSError, ValueError):
        return si_no


def _guardar(ruta, datos):
    acciones.DATOS.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False))
    tmp.replace(ruta)


def activa():
    return _leer(ACTIVA, None)


def expediente():
    return _leer(EXPEDIENTE, [])


def rato(s):
    """Segundos en palabras."""
    m = round(s / 60)
    if m < 1:
        return f"{round(s)} segundos"
    if m < 60:
        return f"{m} minuto{'s' * (m > 1)}"
    h, m = divmod(m, 60)
    return f"{h} hora{'s' * (h > 1)}" + (f" y {m} min" if m else "")


def empezar(objetivo, minutos, permitidos=()):
    if activa():
        raise ValueError("ya hay una prueba en marcha; termínala con /fin")
    minutos = int(minutos)
    if not 1 <= minutos <= 480:
        raise ValueError("una prueba dura entre 1 minuto y 8 horas")
    n = max((e["numero"] for e in expediente()), default=0) + 1
    p = {"numero": n, "objetivo": " ".join(str(objetivo or "concentrarse").split())[:80], "minutos": minutos,
         "inicio": time.time(), "fin": time.time() + minutos * 60, "permitidos": [str(x) for x in permitidos][:20]}
    _guardar(ACTIVA, p)
    return p


def terminar():
    """La cierra antes de tiempo. El informe lo da la ventana, que es quien lleva la cuenta."""
    p = activa()
    if not p:
        raise ValueError("no hay ninguna prueba en marcha")
    if p["fin"] > time.time():
        _guardar(ACTIVA, p | {"fin": time.time(), "antes": True})
    return p


def anuncio(p):
    t = random.choice(ANUNCIOS).format(n=f"{p['numero']:02}", o=p["objetivo"], m=rato(p["minutos"] * 60))
    if previas := expediente():
        u = previas[-1]
        t += f" La última vez sacaste un {nota(u)}."
    return t


def nota(e):
    return f"{e['nota']:.1f}".replace(".", ",").removesuffix(",0")


def ficha(e):
    """Una prueba del expediente, en una línea."""
    t = f"Cámara {e['numero']:02} ({e['fecha']}): {e['objetivo']}, {rato(e['activo'])} de {e['minutos']} min"
    if e["por"]:
        t += ", distracciones " + ", ".join(f"{k} {rato(s)}" for k, s in sorted(e["por"].items(), key=lambda x: -x[1])[:3])
    return t + f". Nota: {nota(e)}" + (" (la dejó a medias)" if e["antes"] else "")


def resumen():
    """Para los datos que acompañan a cada pregunta."""
    l = []
    if p := activa():
        l.append(f"Prueba en marcha: cámara {p['numero']:02}, «{p['objetivo']}», "
                 f"quedan {rato(max(0, p['fin'] - time.time()))} de {p['minutos']} min")
    e = expediente()
    l.append(f"Número de la próxima cámara nueva: {max([x['numero'] for x in e] + [p['numero'] if p else 0]) + 1:02}")
    if e:
        l.append("Expediente de pruebas (las últimas):\n" + "\n".join(ficha(x) for x in e[-6:]))
    return l


# --- Qué cuenta como distracción ---
_programas = {}


def _programa(clase):
    """(id, nombre, categorías) del programa al que pertenece una ventana."""
    if not _programas:
        for k, (nombre, ruta) in acciones.apps().items():
            c = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                c.read(ruta, encoding="utf-8")
                e = c["Desktop Entry"]
            except (configparser.Error, KeyError, OSError, UnicodeDecodeError):
                continue
            ficha_ = (k, nombre, set(e.get("Categories", "").split(";")))
            for alias in (e.get("StartupWMClass", ""), k.split(".")[-1], k):
                if alias:
                    _programas[alias.lower()] = ficha_
    return _programas.get(clase.lower())


def distraccion(escritorio, clase, titulo="", permitidos=()):
    """(nombre, tipo) si esa ventana distrae; None si no."""
    prog = _programa(escritorio) or _programa(clase)
    if prog and prog[0] in permitidos:
        return None
    if re.match(r"steam_app_\d+|gamescope|.*\.x86_64$", clase.lower()):
        return None if "steam" in permitidos else ("un juego", "juego")
    if not prog:
        return None
    _, nombre, cat = prog
    if "Game" in cat:
        return nombre, "juego"
    if "AudioVideo" in cat and "Player" in cat:
        return nombre, "video"
    if "InstantMessaging" in cat and "VideoConference" not in cat:
        return nombre, "chat"
    if "WebBrowser" in cat and titulo:
        for clave, sitio in SITIOS.items():
            if clave in titulo.lower():
                return sitio, "video"
    return None


class Vigilancia:
    """Lleva la cuenta de una prueba. La ventana llama a tic() cada segundo."""

    def __init__(self, prueba):
        self.prueba = prueba
        self.ruta = acciones.DATOS / "prueba-progreso.json"
        d = _leer(self.ruta, {})
        mia = d.get("inicio") == prueba["inicio"]  # si se reinició el programa, sigue donde iba
        self.activo, self.por = (d["activo"], d["por"]) if mia else (0.0, {})
        self.ahora = None  # la distracción que tiene delante
        self.desde = self.ultima = 0.0
        self.pullas, self.guardado = 0, 0.0
        self.antes = time.monotonic()

    def ventana(self, escritorio, clase, titulo):
        d = distraccion(escritorio, clase, titulo, self.prueba["permitidos"])
        if d != self.ahora:
            self.ahora, self.desde = d, time.monotonic()

    def tic(self):
        """Suma el tiempo y devuelve una pulla si toca."""
        t = time.monotonic()
        dt, self.antes = min(5, t - self.antes), t  # con el PC suspendido no cuenta
        self.activo += dt
        if t > self.guardado + 15:
            self.guardado = t
            self.guardar()
        if not self.ahora:
            return None
        nombre, tipo = self.ahora
        self.por[nombre] = self.por.get(nombre, 0) + dt
        espera = REPETIR[min(self.pullas, len(REPETIR) - 1)]
        if t - self.desde < GRACIA or self.pullas and t - self.ultima < espera:
            return None
        self.pullas, self.ultima = self.pullas + 1, t
        return random.choice(PULLAS["otra vez" if self.pullas > 2 else tipo]).format(
            p=nombre, o=self.prueba["objetivo"], n=f"{self.prueba['numero']:02}", m=rato(sum(self.por.values())))

    def guardar(self):
        _guardar(self.ruta, {"inicio": self.prueba["inicio"], "activo": self.activo, "por": self.por})

    def cerrar(self, prueba):
        """Pone la nota, la apunta en el expediente y la devuelve."""
        total = prueba["minutos"] * 60
        # Unos segundos de holgura: llegar al final es llegar al final.
        activo = total if self.activo > total - 5 else self.activo
        por = {k: round(s) for k, s in self.por.items() if s >= GRACIA}
        e = {"numero": prueba["numero"], "objetivo": prueba["objetivo"], "fecha": time.strftime("%Y-%m-%d", time.localtime(prueba["inicio"])),
             "minutos": prueba["minutos"], "activo": round(activo), "por": por, "antes": prueba.get("antes", False),
             "nota": round(10 * max(0, activo - sum(por.values())) / total, 1)}
        _guardar(EXPEDIENTE, expediente() + [e])
        ACTIVA.unlink(missing_ok=True)
        self.ruta.unlink(missing_ok=True)
        return e


def informe_de_reserva(e):
    """Si Claude no contesta."""
    t = f"Cámara {e['numero']:02} completada." if not e["antes"] else f"Cámara {e['numero']:02} interrumpida por el sujeto."
    if e["por"]:
        peor = max(e["por"], key=e["por"].get)
        t += f" {peor} se llevó {rato(e['por'][peor])}. Enhorabuena a {peor}."
    else:
        t += " Ninguna distracción. He revisado los sensores dos veces, por si eran ellos."
    return t + f" Nota: {nota(e)}."
