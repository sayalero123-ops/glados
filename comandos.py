"""Comandos que empiezan por «/»: van directos a acciones.py, al momento y sin preguntar a Claude."""
import re
import time
from pathlib import Path

import acciones
import pruebas

AYUDA = """/prueba 45 estudiar · /prueba · /fin
/expediente · /titulos
/tiempo 10m texto · /alarma 7:30 texto
/pendientes · /cancelar 1 (o todos)
/nota texto · /notas · /borranota 1
/abrir programa · /busca texto
/web dirección · /carpeta descargas
/captura (o zona) · /canta
/movil texto, enlace o ruta · /foto
/volumen 40 · /silencio · /micro
/brillo 60 · /skin nombre
/bluetooth activar (o apagar)
/musica pausa (siguiente, anterior)
/pon artista y canción · /guarda
/lista nombre · /mezcla nombre · /listas
/veta · /perdona título · /mas · /gustos
/duerme 20 (para la música)
/dado (o 20) · /elige pizza, pasta
/estado · /bloquear · /suspender
/calla · /mudo · /olvidar"""
UNIDADES = {"s": 1, "m": 60, "h": 3600}


def segundos(t):
    """«90s», «10m», «1h30m»; un número solo son minutos."""
    if t.isdigit():
        return int(t) * 60
    if not re.fullmatch(r"(\d+[hms])+", t):
        raise ValueError("pon el tiempo así: 90s, 10m o 1h30m")
    return sum(int(n) * UNIDADES[u] for n, u in re.findall(r"(\d+)([hms])", t))


def buscar_app(texto):
    """El id de la aplicación que más se parece a lo escrito."""
    t, mejores = acciones.llano(texto), []
    for k, (nombre, _) in acciones.apps().items():
        n = acciones.llano(nombre)
        if t and (t in n or t in k.lower()):
            mejores.append((t not in (n, k.lower()), not n.startswith(t), len(n), k))
    if not mejores:
        raise ValueError(f"no encuentro ningún programa «{texto}»")
    return min(mejores)[-1]


def ejecutar(linea):
    """Devuelve el texto que hay que enseñar. Los fallos salen como ValueError."""
    orden, _, resto = linea[1:].strip().partition(" ")
    orden, resto = acciones.llano(orden), resto.strip()
    primero, _, cola = resto.partition(" ")

    def pide(que):
        if not resto:
            raise ValueError(f"falta {que}. Mira /ayuda")
        return resto
    if orden in ("ayuda", "help", "?", ""):
        return AYUDA
    if orden == "estado":
        return acciones.estado()
    if orden == "notas":
        return "\n".join(acciones.notas()) or "No hay notas."
    if orden == "listas":
        return "\n".join(p["name"] for p in acciones._metrolist("listas")) or "No hay listas."
    if orden == "gustos":
        return "\n".join(acciones.gustos()) or "Aún no sé nada de tus gustos. Usa /mas o /veta con una canción sonando."
    if orden == "pendientes":
        return "\n".join(acciones.lista_temporizadores()) or "No hay temporizadores pendientes."
    if orden == "prueba":
        p = pruebas.activa()
        if not resto:
            if not p:
                raise ValueError("no hay ninguna en marcha. Prueba con: /prueba 45 estudiar")
            return (f"Cámara {p['numero']:02}: {p['objetivo']}.\n"
                    f"Quedan {pruebas.rato(max(0, p['fin'] - time.time()))} de {p['minutos']} min.")
        return pruebas.anuncio(pruebas.empezar(cola, segundos(primero.lower()) // 60))
    if orden == "expediente":
        if acciones.llano(resto) == "borrar":
            pruebas.EXPEDIENTE.unlink(missing_ok=True)
            return "Expediente destruido. Oficialmente, nunca has fracasado."
        return "\n".join(pruebas.ficha(e) for e in pruebas.expediente()[-12:][::-1]) or "Expediente vacío. Disfruta de la inocencia."
    if orden == "movil":
        import movil
        if not resto:
            modelo, via = movil.hola()
            return f"Portal abierto con el {modelo}, por {'el cable' if via == 'cable' else via}."
        ruta = Path(resto).expanduser()
        if resto.startswith(("/", "~")) and ruta.exists():
            if acciones.AL_CRUZAR:
                acciones.AL_CRUZAR(False, {"clase": "archivo", "nombre": ruta.name, "ruta": str(ruta)})
            movil.mandar_archivo(ruta)
            return f"✓ en el móvil: {ruta.name}"
    if orden == "titulos":
        if pruebas.TITULOS.exists():
            pruebas.TITULOS.unlink()
            return "Durante las pruebas solo miraré el nombre del programa."
        pruebas.TITULOS.touch()
        return ("Desde la próxima prueba, en el navegador miraré también el título, para distinguir YouTube y similares. "
                "No lo guardo ni lo envío; solo el nombre del sitio. Repite /titulos para quitarlo.")
    hacer = {
        "fin": lambda: {"tipo": "terminar_prueba"},
        "tiempo": lambda: {"tipo": "temporizador", "segundos": pide("el tiempo") and segundos(primero.lower()), "texto": cola},
        "alarma": lambda: {"tipo": "temporizador", "hora": pide("la hora") and primero, "texto": cola},
        "cancelar": lambda: {"tipo": "cancelar_temporizador", "numero": pide("el número")},
        "nota": lambda: {"tipo": "nota", "texto": pide("el texto")},
        "borranota": lambda: {"tipo": "borrar_nota", "numero": pide("el número")},
        "abrir": lambda: {"tipo": "abrir", "app": buscar_app(pide("el programa"))},
        "web": lambda: {"tipo": "web", "url": pide("la dirección")},
        "busca": lambda: {"tipo": "buscar", "texto": pide("qué buscar")},
        "carpeta": lambda: {"tipo": "carpeta", "nombre": resto or "personal"},
        "captura": lambda: {"tipo": "captura", "modo": resto or "pantalla"},
        "movil": lambda: {"tipo": "movil", "texto": resto},
        "foto": lambda: {"tipo": "foto_movil"},
        "volumen": lambda: {"tipo": "volumen", "porcentaje": pide("el porcentaje").rstrip("% ")},
        "brillo": lambda: {"tipo": "brillo", "porcentaje": pide("el porcentaje").rstrip("% ")},
        "silencio": lambda: {"tipo": "silencio"},
        "micro": lambda: {"tipo": "microfono"},
        "bluetooth": lambda: {"tipo": "bluetooth", "orden": pide("activar o apagar")},
        "musica": lambda: {"tipo": "musica", "orden": resto or "pausa"},
        "pon": lambda: {"tipo": "pinchar", "busqueda": pide("qué canción")},
        "lista": lambda: {"tipo": "lista", "nombre": pide("el nombre de la lista")},
        "mezcla": lambda: {"tipo": "lista", "nombre": pide("el nombre de la lista"), "mezclar": True},
        "veta": lambda: {"tipo": "vetar"},
        "perdona": lambda: {"tipo": "perdonar", "busqueda": pide("qué canción")},
        "mas": lambda: {"tipo": "mas_como_esta"},
        "guarda": lambda: {"tipo": "guardar_cancion"},
        "duerme": lambda: {"tipo": "dormir_musica", "minutos": segundos(pide("el tiempo").lower()) // 60},
        "canta": lambda: {"tipo": "cantar"},
        "skin": lambda: {"tipo": "skin", "nombre": resto},
        "bloquear": lambda: {"tipo": "bloquear"},
        "suspender": lambda: {"tipo": "suspender"},
        "dado": lambda: {"tipo": "azar", "max": resto or 6},
        "elige": lambda: {"tipo": "azar", "opciones": [x.strip() for x in pide("entre qué elegir").split(",") if x.strip()]},
    }.get(orden)
    if not hacer:
        raise ValueError(f"no existe /{orden}. Mira /ayuda")
    try:
        return "✓ " + acciones.hacer(hacer())
    except ValueError as e:
        if "invalid literal" in str(e) or "isoformat" in str(e):  # int() y la hora hablan en inglés
            raise ValueError(f"no entiendo «{resto}». Mira /ayuda") from None
        raise
    except KeyError as e:
        raise ValueError(f"no entiendo «{e.args[0]}». Mira /ayuda") from None
