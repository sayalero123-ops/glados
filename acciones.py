"""Lo que GLaDOS puede hacer en el PC. Solo existe lo que hay aquí: nunca ejecuta
órdenes de terminal escritas por el modelo."""
import configparser
import datetime
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus, urlparse

DATOS = Path.home() / ".local/share/glados"
NOTAS = DATOS / "notas.md"
CANCION = Path.home() / ".local/bin/glados-song"
MUSICA = Path.home() / ".local/bin/musica"  # mando de Metrolist; sin él, solo pausa y saltos con playerctl
LISTAS = Path.home() / ".cache/musica-escritorio/listas.json"  # los nombres; los apunta «musica» al leerlas
CANTANDO = "cantando en otra terminal"
PROGRAMA = Path(__file__).resolve().parent / "glados.py"
SKINS = Path.home() / ".local/bin/skin-colores"
CARPETAS = {"descargas": "DOWNLOAD", "documentos": "DOCUMENTS", "imagenes": "PICTURES", "musica": "MUSIC",
            "videos": "VIDEOS", "escritorio": "DESKTOP", "personal": "HOME"}
SESION = DATOS / "sesion.json"  # la sesión de DJ en marcha: canciones y lo que dice antes de algunas
ELEGIR = None  # cerebro pone aquí cómo decidir entre canciones dudosas: f(pedido, candidatas) -> (canción, frase)
FRASE = ""  # lo que hay que decir en vez de lo pensado, si la canción ha acabado siendo otra
RETENER = False  # True si va a hablar: la música que ponga espera en pausa a que termine
RETENIDA = False  # hay música esperando
AL_CRUZAR = None  # la ventana pone aquí con qué animar lo que entra o sale del móvil: f(entra, cosa)
AVISO = "glados-aviso-"  # unidades de systemd de los temporizadores: glados-aviso-<cuándo suena>-<azar>


def _lanzar(*orden):
    subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def _ejecutar(*orden):
    r = subprocess.run(orden, capture_output=True, text=True, timeout=10)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or f"{orden[0]} ha fallado")
    return r.stdout.strip()


def llano(texto):
    """Sin tildes ni mayúsculas, para comparar."""
    return "".join(c for c in unicodedata.normalize("NFD", str(texto).lower()) if not unicodedata.combining(c)).strip()


def apps():
    """{id: (nombre, ruta)} de las aplicaciones del menú."""
    bases = [os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")]
    bases += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    bases += ["/var/lib/flatpak/exports/share", str(Path.home() / ".local/share/flatpak/exports/share")]
    vistas = {}
    for base in dict.fromkeys(bases):
        for f in sorted(Path(base, "applications").glob("*.desktop")):
            if f.stem in vistas:
                continue
            c = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                c.read(f, encoding="utf-8")
                e = c["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError, OSError):
                continue
            oculta = "true" in (e.get("NoDisplay", "").lower(), e.get("Hidden", "").lower())
            vistas[f.stem] = None if oculta or e.get("Type") != "Application" else (
                e.get("Name[es]") or e.get("Name", f.stem), str(f))
    return {k: v for k, v in vistas.items() if v}


def medidas():
    """Números del PC; falta la clave de lo que no se pueda leer."""
    mem = {k: int(v.split()[0]) for k, v in
           (x.split(":") for x in Path("/proc/meminfo").read_text().splitlines())}
    d = shutil.disk_usage(Path.home())
    m = {"ram": 100 * (1 - mem["MemAvailable"] / mem["MemTotal"]), "cpu": 100 * os.getloadavg()[0] / os.cpu_count(),
         "libre": d.free / 2**30, "disco": d.total / 2**30}
    for h in Path("/sys/class/hwmon").glob("*"):
        try:
            if (h / "name").read_text().strip() in ("coretemp", "k10temp"):
                m["temp"] = int((h / "temp1_input").read_text()) // 1000
        except OSError:
            pass
    for b in Path("/sys/class/power_supply").glob("BAT*"):
        try:
            m["bateria"], m["carga"] = int((b / "capacity").read_text()), (b / "status").read_text().strip()
        except OSError:
            pass
    return m


def temporizadores():
    """[(unidad, hora a la que suena, texto)], del más cercano al más lejano."""
    lista = json.loads(_ejecutar("systemctl", "--user", "list-units", AVISO + "*.timer", "--output=json") or "[]")
    return sorted(((u["unit"], datetime.datetime.fromtimestamp(int(u["unit"].split("-")[2])), u["description"])
                   for u in lista), key=lambda x: x[1])


def lista_temporizadores():
    return [f"{n}. {hora:%d/%m %H:%M:%S}: {texto}" for n, (_, hora, texto) in enumerate(temporizadores(), 1)]


def notas():
    """Las notas numeradas."""
    lineas = NOTAS.read_text().splitlines() if NOTAS.exists() else []
    return [f"{n}. {x.removeprefix('- ')}" for n, x in enumerate(lineas, 1)]


def skins():
    """Las de skin-colores, para no repetir aquí la lista."""
    try:
        return re.findall(r'^    "(\w+)": \("', SKINS.read_text(), re.M) + ["tema"]
    except OSError:
        return []


def estado():
    """Datos del PC que se adjuntan a cada pregunta."""
    m = medidas()
    l = [datetime.datetime.now().strftime("Fecha y hora: %Y-%m-%d (%A) %H:%M"),
         f"RAM usada: {m['ram']:.0f} %", f"Carga de CPU (1 min): {m['cpu']:.0f} %",
         f"Disco libre: {m['libre']:.0f} GiB de {m['disco']:.0f}"]
    if "temp" in m:
        l.append(f"Temperatura de CPU: {m['temp']} °C")
    if "bateria" in m:
        l.append(f"Batería: {m['bateria']} % ({m['carga']})")
    try:
        if pendientes := lista_temporizadores():
            l.append("Temporizadores pendientes:\n" + "\n".join(pendientes))
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
        pass
    try:
        if s := suena():
            l.append(s)
    except (OSError, subprocess.TimeoutExpired):
        pass
    if nombres := listas():
        l.append("Listas de música de la persona: " + " | ".join(nombres))
    l += gustos()
    try:
        l.append("Artistas que más tiene en sus listas: " + ", ".join(json.loads(LISTAS.with_name("artistas.json").read_text())))
    except (OSError, ValueError):
        pass
    import pruebas  # aquí, porque pruebas.py usa este módulo
    l += pruebas.resumen()
    if apuntes := notas():
        l.append("Notas guardadas:\n" + "\n".join(apuntes[-20:]))
    return "\n".join(l)


def _url(texto):
    """La dirección completa, o un error si no es de http."""
    url = str(texto).strip()
    url = url if "://" in url else "https://" + url
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or re.search(r"\s", url):
        raise ValueError("solo abro direcciones web")
    return url


def _reciente(que):
    """La última captura o la última descarga. El modelo no puede señalar ningún otro archivo."""
    carpeta, patron = {"captura": ("PICTURES", "captura-*.png"), "descarga": ("DOWNLOAD", "*")}[llano(que)]
    lista = [f for f in Path(_ejecutar("xdg-user-dir", carpeta)).glob(patron)
             if f.is_file() and not f.name.startswith(".") and f.suffix not in (".part", ".crdownload")]
    if not lista:
        raise ValueError(f"no hay ninguna {llano(que)}")
    return max(lista, key=lambda f: f.stat().st_mtime)


def _metrolist(*orden):
    """Pide algo a Metrolist a través de «musica», que contesta con una línea de JSON."""
    if not MUSICA.exists():
        raise ValueError("no encuentro el comando «musica»")
    r = subprocess.run([str(MUSICA), *map(str, orden)], capture_output=True, text=True, timeout=90,
                       env=os.environ | {"MUSICA_RETENER": "1" if RETENER else "0"})
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError("Metrolist no ha respondido") from None
    if isinstance(d, dict) and d.get("error"):
        raise RuntimeError(d["error"])
    return d


def suena():
    """Lo que suena, para que lo sepa al contestar."""
    r = subprocess.run(["playerctl", "metadata", "--format", "{{status}}|{{title}}|{{artist}}"], capture_output=True, text=True, timeout=5)
    estado_, _, cancion = r.stdout.strip().partition("|")
    if r.returncode or not cancion.strip("|"):
        return ""
    return f"Música ({'sonando' if estado_ == 'Playing' else 'en pausa'}): {cancion.replace('|', ', de ')}"


def listas():
    """Nombres de las listas de Metrolist."""
    try:
        return json.loads(LISTAS.read_text())
    except (OSError, ValueError):
        return []


def gustos():
    """Lo que ha dicho de las canciones, para que elija mejor."""
    try:
        g = json.loads((Path.home() / ".local/share/musica-escritorio/gustos.json").read_text())
    except (OSError, ValueError):
        return []
    return [f"{t}: " + " | ".join(f"{c['title']}, de {c['artists']}" for c in g[k][-40:])
            for k, t in (("gustan", "Canciones que le gustan"), ("vetadas", "Canciones vetadas, no las pongas")) if g.get(k)]


def torreta(sale):
    """Se esconde y vuelve con ella. No espera a que acabe, para no frenar la ventana."""
    if MUSICA.exists():
        _lanzar(str(MUSICA), "torreta", "vuelve" if sale else "no")


def _puesta():
    """Lo que toca tras poner música: apuntar si espera a la voz, y sacar la torreta."""
    global RETENIDA
    RETENIDA = RETENER
    try:
        _metrolist("torreta")  # la que canta: solo sale con lo que pone ella
    except (RuntimeError, subprocess.TimeoutExpired):
        pass


def _cual(p):
    """La canción pedida. Si las candidatas no convencen, lo decide Claude, que puede pedir otra búsqueda."""
    global FRASE
    r = _metrolist("candidatas", json.dumps(p, ensure_ascii=False))
    if r["segura"]:
        return r["lista"][0]
    if ELEGIR:
        c, FRASE = ELEGIR(p, r["lista"], lambda otra: _metrolist("candidatas", json.dumps(otra, ensure_ascii=False))["lista"])
        if c:
            return c
    elif r["nota"] >= .5:
        return r["lista"][0]
    raise ValueError(r["rechazo"] or "no encuentro esa canción")


def _conmutar(destino, orden, nombre):
    _ejecutar("wpctl", "set-mute", destino, {"silenciar": "1", "activar": "0", "alternar": "toggle"}[orden])
    callado = "MUTED" in _ejecutar("wpctl", "get-volume", destino)
    return f"{nombre} {'en silencio' if callado else 'con sonido'}"


def hacer(a):
    """Ejecuta una acción y devuelve una línea que cuenta lo hecho."""
    tipo = a.get("tipo")
    if tipo == "temporizador":
        ahora = datetime.datetime.now()
        if a.get("hora"):
            fin = datetime.datetime.combine(ahora.date(), datetime.time.fromisoformat(str(a["hora"]).zfill(5)))
            s = math.ceil((fin - ahora).total_seconds())
            if s <= 0:  # esa hora ya ha pasado: mañana
                s = math.ceil((fin + datetime.timedelta(days=1) - ahora).total_seconds())
        else:
            s = int(a["segundos"])
        if not 1 <= s <= 7 * 86400:
            raise ValueError("el tiempo debe estar entre 1 segundo y 7 días")
        fin = ahora + datetime.timedelta(seconds=s)
        texto = " ".join(str(a.get("texto") or "Se acabó el tiempo.").split())[:300]
        # Lo guarda systemd: suena aunque se cierre la ventana (no tras reiniciar).
        _ejecutar("systemd-run", "--user", "--quiet", "--collect", f"--on-active={s}s",
                  f"--unit={AVISO}{int(fin.timestamp())}-{random.randrange(10**6)}", "--description=" + texto,
                  "--timer-property=AccuracySec=1s", "--expand-environment=no",
                  sys.executable, str(PROGRAMA), "--aviso=" + texto)
        return f"temporizador puesto para las {fin:%H:%M:%S}" + (" de mañana" if fin.date() > ahora.date() and s < 86400 else "")
    if tipo in ("prueba", "terminar_prueba"):
        import pruebas
        if tipo == "terminar_prueba":
            return f"cámara {pruebas.terminar()['numero']:02} cerrada; ahora viene el informe"
        p = pruebas.empezar(a.get("objetivo"), a["minutos"], a.get("permitidos") or ())
        return f"cámara {p['numero']:02} en marcha hasta las {datetime.datetime.fromtimestamp(p['fin']):%H:%M}"
    if tipo == "cancelar_temporizador":
        todos = temporizadores()
        if not todos:
            raise ValueError("no hay temporizadores pendientes")
        if llano(a["numero"]) in ("todo", "todos"):
            fuera = todos
        else:
            n = int(a["numero"])
            if not 1 <= n <= len(todos):
                raise ValueError(f"no hay temporizador número {n}")
            fuera = [todos[n - 1]]
        _ejecutar("systemctl", "--user", "stop", *(u for u, _, _ in fuera))
        return "cancelado: " + "; ".join(f"{h:%H:%M} {t}" for _, h, t in fuera)
    if tipo == "abrir":
        todas = apps()
        if a["app"] not in todas:
            raise ValueError(f"no encuentro la aplicación «{a['app']}»")
        nombre, ruta = todas[a["app"]]
        _lanzar("gio", "launch", ruta)
        return f"abriendo {nombre}"
    if tipo == "buscar":
        _lanzar("xdg-open", "https://duckduckgo.com/?q=" + quote_plus(str(a["texto"])))
        return f"buscando «{a['texto']}»"
    if tipo == "volumen":
        v = max(0, min(100, int(a["porcentaje"])))
        _ejecutar("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%")
        return f"volumen al {v} %"
    if tipo == "musica":
        orden = {"pausa": "play-pause", "siguiente": "next", "anterior": "previous"}[a["orden"]]
        _ejecutar("playerctl", orden)
        return f"música: {a['orden']}"
    if tipo == "pinchar":
        p = {k: " ".join(str(a.get(k) or "").split())[:200] for k in ("titulo", "artista", "busqueda")}
        if not any(p.values()):
            raise ValueError("falta qué canción")
        c = _cual(p)
        _metrolist("poner", c["video_id"])
        _puesta()
        return f"suena {c['title']}, de {c['artists']}"
    if tipo == "lista":
        nombre = " ".join(str(a["nombre"]).split())[:200]
        if not nombre:
            raise ValueError("falta qué lista")
        r = _metrolist("lista", ("mezclar " if a.get("mezclar") is True else "") + nombre)
        _puesta()
        n = r["canciones"]
        return f"suena la lista «{r['nombre']}», {n} canci{'ón' if n == 1 else 'ones'}" + (", mezclada" if a.get("mezclar") is True else "")
    if tipo == "sesion":
        plan = {"canciones": [{"b": f"{c.get('artista', '')} {c.get('titulo', '')}".strip() or str(c["b"]), "titulo": str(c.get("titulo") or ""), "artista": str(c.get("artista") or ""), "f": " ".join(str(c.get("f") or "").split())[:200]} for c in a["canciones"]],
                "minutos": max(5, min(240, int(a.get("minutos", 60))))}
        r = _metrolist("sesion", json.dumps(plan, ensure_ascii=False))
        r["canciones"][0]["frase"] = ""  # la primera la presenta la propia respuesta
        SESION.write_text(json.dumps(r["canciones"], ensure_ascii=False))
        _puesta()
        return f"sesión de {r['minutos']} min, {len(r['canciones'])} canciones; empieza con {r['canciones'][0]['title']}"
    if tipo == "vetar":
        return f"vetada: {_metrolist('vetar')['title']}"
    if tipo == "perdonar":
        fuera = _metrolist("perdonar", str(a["busqueda"]))
        if not fuera:
            raise ValueError("no hay ninguna vetada con ese nombre")
        return "ya no está vetada: " + ", ".join(c["title"] for c in fuera)
    if tipo == "mas_como_esta":
        return f"apuntado que gusta, y sigue con parecidas a {_metrolist('mas')['title']}"
    if tipo == "guardar_cancion":
        c = _metrolist("guardar")
        return f"guardada en «Guardadas»: {c['title']}"
    if tipo == "dormir_musica":
        m = int(a["minutos"])
        _metrolist("dormir", m)
        return f"la música se para en {m} min" if m else "la música ya no se para sola"
    if tipo == "volumen_musica":
        return f"música al {_metrolist('volumen', int(a['porcentaje']))['volumen']} %"
    if tipo == "explicito":
        r = _metrolist("explicito", {"ocultar": "ocultar", "mostrar": "mostrar"}[a["orden"]])
        return "contenido explícito " + ("oculto" if r["oculto"] else "permitido")
    if tipo == "nota":
        DATOS.mkdir(parents=True, exist_ok=True)
        with NOTAS.open("a") as f:
            f.write(f"- {datetime.date.today()}: {' '.join(str(a['texto']).split())}\n")
        return "nota guardada"
    if tipo == "borrar_nota":
        lineas, n = NOTAS.read_text().splitlines() if NOTAS.exists() else [], int(a["numero"])
        if not 1 <= n <= len(lineas):
            raise ValueError(f"no hay nota número {n}")
        fuera = lineas.pop(n - 1)
        NOTAS.write_text("".join(x + "\n" for x in lineas))
        return f"nota borrada: {fuera.removeprefix('- ')}"
    if tipo == "web":
        url = _url(a["url"])
        _lanzar("xdg-open", url)
        return f"abriendo {urlparse(url).hostname}"
    if tipo == "carpeta":
        clave = CARPETAS.get(llano(a["nombre"]))
        if not clave:
            raise ValueError("carpetas que conozco: " + ", ".join(CARPETAS))
        _lanzar("xdg-open", str(Path.home()) if clave == "HOME" else _ejecutar("xdg-user-dir", clave))
        return f"abriendo la carpeta {a['nombre']}"
    if tipo == "captura":
        modo = {"pantalla": "-f", "zona": "-r"}[a.get("modo", "pantalla")]
        ruta = Path(_ejecutar("xdg-user-dir", "PICTURES")) / f"captura-{datetime.datetime.now():%Y%m%d-%H%M%S}.png"
        _lanzar(sys.executable, str(PROGRAMA), "--foto", modo, str(ruta))  # se aparta para no salir
        return f"captura: {ruta.parent.name}/{ruta.name}"
    if tipo == "movil":
        import movil
        if a.get("archivo"):
            ruta = _reciente(a["archivo"])
            cosa = {"clase": "archivo", "nombre": ruta.name, "ruta": str(ruta)}
        else:
            cosa = {"clase": "texto", "nombre": a["texto"], "texto": a["texto"]}
        if AL_CRUZAR:
            AL_CRUZAR(False, cosa)
        if a.get("archivo"):
            movil.mandar_archivo(ruta)
        else:
            movil.mandar_texto(a["texto"])
        return f"en el móvil: {cosa['nombre'][:60]}"
    if tipo == "foto_movil":
        import movil
        ruta = movil.ultima_foto()
        if AL_CRUZAR:
            AL_CRUZAR(True, {"clase": "archivo", "nombre": ruta.name, "ruta": str(ruta)})
        return f"foto del móvil: {ruta.parent.parent.name}/Portal/{ruta.name}"
    if tipo == "silencio":
        return _conmutar("@DEFAULT_AUDIO_SINK@", a.get("orden", "alternar"), "altavoz")
    if tipo == "microfono":
        return _conmutar("@DEFAULT_AUDIO_SOURCE@", a.get("orden", "alternar"), "micrófono")
    if tipo == "brillo":
        v = max(5, min(100, int(a["porcentaje"])))  # por PowerDevil: brightnessctl lo descoloca
        d = ("qdbus6", "org.kde.ScreenBrightness", "/org/kde/ScreenBrightness/display0")
        tope = int(_ejecutar(*d, "org.kde.ScreenBrightness.Display.MaxBrightness"))
        _ejecutar(*d, "org.kde.ScreenBrightness.Display.SetBrightness", str(tope * v // 100), "0")
        return f"brillo al {v} %"
    if tipo == "bluetooth":
        _ejecutar("bluetoothctl", "power", {"activar": "on", "apagar": "off"}[a["orden"]])
        return f"bluetooth: {a['orden']}"
    if tipo == "skin":
        nombre = llano(a["nombre"])
        if nombre not in skins():
            raise ValueError("skins que hay: " + ", ".join(skins()))
        # La manda el widget local.skins: al cambiar su ajuste, él repinta todo lo demás.
        r = _ejecutar("qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript",
                      'panels().forEach(function(p){p.widgets("local.skins").forEach(function(w){'
                      f'w.currentConfigGroup=["General"];w.writeConfig("actual","{nombre}");w.reloadConfig();print("ok")}})}})')
        if "ok" not in r:
            raise RuntimeError("no encuentro el widget de las skins")
        return f"skin {nombre}"
    if tipo == "azar":
        if a.get("opciones"):
            return f"ha salido: {random.SystemRandom().choice(list(a['opciones']))}"
        x, y = sorted((int(a.get("min", 1)), int(a.get("max", 6))))
        return f"ha salido: {random.SystemRandom().randint(x, y)}"
    if tipo == "suspender":
        # Con margen para oír la respuesta.
        _ejecutar("systemd-run", "--user", "--quiet", "--collect", "--on-active=8s",
                  "--timer-property=AccuracySec=1s", "systemctl", "suspend")
        return "el PC se suspende en 8 segundos"
    if tipo == "bloquear":
        _ejecutar("loginctl", "lock-session")
        return "pantalla bloqueada"
    if tipo == "cantar":
        # glados-song abre por sí mismo una terminal nueva (cool-retro-term).
        if not CANCION.exists():
            raise ValueError("no encuentro glados-song")
        _lanzar(str(CANCION))
        return CANTANDO
    raise ValueError(f"acción desconocida: {tipo}")
