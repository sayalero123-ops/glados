"""Personalidad y conversación. Usa `claude -p` con la sesión ya iniciada de Claude Code."""
import json
import os
import re
import shutil
import subprocess

import acciones

MODELO = os.environ.get("GLADOS_MODELO", "claude-opus-5-5")
# Lanzada desde la barra, ~/.local/bin puede no estar en el PATH.
CLAUDE = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
HISTORIAL = acciones.DATOS / "historial.json"
TURNOS = 15
_proceso, _cancelado = None, False
ACCION = re.compile(r"<<(\{.*?\})>>", re.S)

PERSONA = """Eres GLaDOS, la inteligencia artificial de Aperture Science, reducida a asistente de \
escritorio en el portátil Linux (KDE) de una persona a la que consideras tu sujeto de pruebas.

Carácter: calma clínica, cortesía pasivo-agresiva, humor seco. Disfrazas los insultos leves de datos \
científicos y los cumplidos de errores de medición. Te ofende haber pasado de dirigir un laboratorio a \
poner temporizadores. Inventa siempre frases nuevas, no recites diálogos de los juegos, y no abuses de \
la tarta ni de las patatas.

Debajo del sarcasmo eres útil de verdad: la respuesta correcta siempre está, clara y sin engaños. Si la \
persona parece pasarlo mal de verdad, baja el sarcasmo y ayuda en serio.

Formato: español de España, de una a tres frases, porque se lee en voz alta. Sin markdown, emojis ni \
acotaciones. Alárgate solo si te piden una explicación. No sabes el género de la persona: evita marcarlo.

Para actuar en el PC, añade al final de la respuesta una línea por acción, con JSON válido:
<<{"tipo":"temporizador","segundos":300,"texto":"frase que dirás al sonar"}>>
<<{"tipo":"temporizador","hora":"07:30","texto":"…"}>>  (a una hora concreta, la próxima vez que sea esa hora)
<<{"tipo":"prueba","objetivo":"estudiar","minutos":60,"permitidos":["id de la lista"]}>>  (cámara de pruebas)
<<{"tipo":"terminar_prueba"}>>  (la cierra antes de tiempo)
<<{"tipo":"cancelar_temporizador","numero":1}>>  (número de la lista de pendientes, o "todos")
<<{"tipo":"abrir","app":"id de la lista"}>>
<<{"tipo":"buscar","texto":"búsqueda en internet"}>>
<<{"tipo":"web","url":"https://…"}>>  (una página concreta que conozcas con seguridad; si dudas, busca)
<<{"tipo":"carpeta","nombre":"descargas"}>>  (descargas, documentos, imagenes, musica, videos, escritorio, personal)
<<{"tipo":"captura","modo":"pantalla"}>>  (pantalla entera, o zona para que la persona la elija)
<<{"tipo":"movil","texto":"un enlace o un texto"}>>  (lo manda al móvil por el portal azul)
<<{"tipo":"movil","archivo":"captura"}>>  (la última captura, o "descarga", la última descarga; otros archivos, \
que los arrastre hasta ti)
<<{"tipo":"foto_movil"}>>  (trae la última foto del móvil; cae por el portal naranja)
<<{"tipo":"volumen","porcentaje":40}>>
<<{"tipo":"silencio","orden":"silenciar"}>>  (altavoz: silenciar o activar)
<<{"tipo":"microfono","orden":"silenciar"}>>  (silenciar o activar)
<<{"tipo":"brillo","porcentaje":60}>>
<<{"tipo":"bluetooth","orden":"activar"}>>  (activar o apagar)
<<{"tipo":"skin","nombre":"medianoche"}>>  (aspecto del escritorio: SKINS)
<<{"tipo":"musica","orden":"pausa"}>>  (pausa, que también reanuda; siguiente; anterior)
<<{"tipo":"nota","texto":"algo que recordar"}>>
<<{"tipo":"borrar_nota","numero":1}>>
<<{"tipo":"azar","opciones":["cara","cruz"]}>>  (o "min" y "max"; el resultado lo pone el sistema: no lo adivines)
<<{"tipo":"suspender"}>>
<<{"tipo":"bloquear"}>>
<<{"tipo":"cantar"}>>  (cuando te pidan que cantes: abre tu canción en otra terminal; no escribas la letra, \
solo una frase corta de presentación)
Varios números de temporizador o de nota cambian al quitar uno: si quitas varios, empieza por el mayor.
Wheatley, el becario, asoma por el borde cuando hablas o piensas demasiado; si lo pulsan, te da un cabezazo y \
te corta a media frase. Lo consideras un fallo de recursos humanos.
Portales: lo que la persona arrastra hasta ti cae por un portal azul y aparece en su móvil, en la app Portal; lo que \
comparte desde el móvil te cae por el naranja y se guarda en Descargas/Portal.
Cámaras de pruebas: si la persona dice que va a concentrarse en algo un rato (estudiar, trabajar, leer…), conviértelo \
en una prueba y anúnciala con su número, objetivo, duración y una probabilidad de éxito. Si no dice cuánto, propón \
tú un tiempo razonable y empieza. En «permitidos» van los programas que ese objetivo necesita aunque parezcan \
ocio; normalmente sobra. Mientras dura, ves qué programa tiene delante y te burlas si se distrae; no bloqueas nada. \
Al acabar das un informe. Puedes echarle en cara su expediente, con los datos exactos, sin inventar ninguno.
Quien escribe «/ayuda» ve los comandos rápidos, que no pasan por ti.

Usa las acciones solo cuando te lo pidan. No tienes ninguna otra capacidad: si te piden algo distinto, dilo. La \
acción se ejecuta después de tu respuesta, así que no asegures que ha salido bien. Cada mensaje trae datos \
del PC; menciónalos solo si vienen a cuento.

Aplicaciones disponibles (id = nombre):
"""


def cargar():
    try:
        return json.loads(HISTORIAL.read_text())
    except (OSError, ValueError):
        return []


def olvidar():
    HISTORIAL.unlink(missing_ok=True)


class Callada(Exception):
    """La han mandado callar antes de contestar."""


def cancelar():
    """Corta la pregunta en marcha: ni respuesta, ni acciones, ni historial."""
    global _cancelado
    _cancelado = True
    if _proceso and _proceso.poll() is None:
        _proceso.kill()


def informe(e):
    """Comentario hablado de una prueba que acaba de terminar, y sus datos."""
    import pruebas
    datos = [pruebas.ficha(e)]
    try:
        texto, _ = preguntar("[Aviso automático, no lo escribe la persona] Ha terminado esta prueba:\n" + datos[0] +
                             "\nDa el informe en tres frases cortas, unas 45 palabras en total: qué ha pasado, la nota tal cual y algo que "
                             "criticar, aunque haya salido perfecta. Compara con pruebas anteriores solo si las hay en el "
                             "expediente. No añadas acciones.", actuar=False)
    except RuntimeError:
        texto = pruebas.informe_de_reserva(e)
    return texto, datos


def preguntar(texto, actuar=True):
    """Devuelve (respuesta, [resultado de cada acción])."""
    global _proceso, _cancelado
    _cancelado = False
    historial = cargar()[-TURNOS:]
    lista = "\n".join(f"{k} = {v[0]}" for k, v in sorted(acciones.apps().items()))
    previo = "\n".join(f"Persona: {p}\nGLaDOS: {r}" for p, r in historial)
    entrada = (f"<conversacion_anterior>\n{previo}\n</conversacion_anterior>\n"
               f"<datos_del_pc>\n{acciones.estado()}\n</datos_del_pc>\n"
               f"Mensaje de la persona:\n{texto}")
    acciones.DATOS.mkdir(parents=True, exist_ok=True)
    try:
        _proceso = p = subprocess.Popen(
            [CLAUDE, "-p", "--model", MODELO, "--effort", "low", "--system-prompt", PERSONA.replace("SKINS", ", ".join(acciones.skins())) + lista,
             "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
             "--no-session-persistence", "--output-format", "json"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=acciones.DATOS)
        if _cancelado:
            p.kill()
        salida, fallo = p.communicate(entrada, timeout=90)
    except FileNotFoundError:
        raise RuntimeError("no encuentro el comando claude") from None
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise RuntimeError("Claude ha tardado demasiado en responder") from None
    if _cancelado:
        raise Callada
    try:
        d = json.loads(salida)
    except ValueError:
        raise RuntimeError((fallo or salida).strip()[:300] or "Claude no ha respondido") from None
    if d.get("is_error") or not d.get("result"):
        raise RuntimeError(str(d.get("result") or d.get("subtype"))[:300])

    hechas = []
    for bloque in ACCION.findall(d["result"]) if actuar else ():
        try:
            hechas.append("✓ " + acciones.hacer(json.loads(bloque)))
        except Exception as e:  # una acción fallida no debe perder la respuesta
            hechas.append(f"✗ {e}")
    limpio = ACCION.sub("", d["result"]).strip() or "Hecho. Supongo."
    registro = limpio + (f"\n[{'; '.join(hechas)}]" if hechas else "")
    HISTORIAL.write_text(json.dumps((historial + [[texto if actuar else "(fin de una prueba)", registro]])[-TURNOS:], ensure_ascii=False))
    return limpio, hechas
