"""El otro lado del portal: la app Portal del móvil (~/AndroidStudioProjects/Portal).

El móvil escucha en el 8766 y siempre llama el PC, por Tailscale o por el cable (adb forward).
La clave se deja en el móvil una vez, por cable: glados --emparejar
"""
import http.client
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path
from urllib.parse import quote, unquote

DATOS = Path.home() / ".local/share/glados"
CONFIG = DATOS / "movil.json"
PUERTO, LOCAL = 8766, 18766
ADB = shutil.which("adb") or str(Path.home() / "Android/Sdk/platform-tools/adb")
SERVICIO = "es.saya.portal/.Escucha"
NO_LLEGO = "no llego al móvil. Enciende Tailscale en él o conecta el cable"


class SinMovil(RuntimeError):
    pass


def config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {}


def emparejado():
    return bool(config().get("clave"))


def _adb(*orden, espera=8):
    r = subprocess.run([ADB, *orden], capture_output=True, text=True, timeout=espera, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip() or "adb ha fallado")
    return r.stdout


def _cable(arrancar):
    """Serie del móvil emparejado si está por USB. arrancar: si vale la pena despertar a adb."""
    if not arrancar:
        with socket.socket() as s:
            s.settimeout(.3)
            if s.connect_ex(("127.0.0.1", 5037)):
                return None
    quiero = config().get("serie")
    try:
        series = re.findall(r"^(\S+)\s+device .*usb:", _adb("devices", "-l"), re.M)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None
    return quiero if quiero in series else None


def emparejar():
    """Deja una clave nueva en el móvil, por cable, y apunta su dirección de Tailscale."""
    try:
        series = re.findall(r"^(\S+)\s+device .*usb:", _adb("devices", "-l", espera=15), re.M)
    except FileNotFoundError:
        raise RuntimeError("no encuentro adb") from None
    if len(series) != 1:
        raise RuntimeError("conecta por USB solo el móvil que quieras emparejar, con la depuración activada")
    clave = secrets.token_hex(24)
    if "es.saya.portal" not in _adb("-s", series[0], "shell", "pm", "list", "packages", "es.saya.portal"):
        raise RuntimeError("ese móvil no tiene instalada la app Portal")
    r = _adb("-s", series[0], "shell", "am", "start-foreground-service", "-n", SERVICIO, "--es", "clave", clave)
    if "rror" in r:
        raise RuntimeError(r.strip())
    ip = re.search(r"inet (100\.\d+\.\d+\.\d+)", _adb("-s", series[0], "shell", "ip", "-4", "addr"))
    ip = ip[1] if ip else config().get("ip") or _ip_tailscale()
    CONFIG.touch(mode=0o600)
    CONFIG.write_text(json.dumps({"clave": clave, "serie": series[0], "ip": ip}))
    return ip


def _ip_tailscale():
    """La del único Android de la red, si es que solo hay uno."""
    try:
        r = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=5)
        ips = [p["TailscaleIPs"][0] for p in (json.loads(r.stdout).get("Peer") or {}).values() if p["OS"] == "android"]
        return ips[0] if len(ips) == 1 else ""
    except (OSError, ValueError, LookupError, subprocess.TimeoutExpired):
        return ""


def _conectar(espera, arrancar):
    """Conexión con el móvil por donde se pueda: primero el cable, que es más rápido."""
    cfg = config()
    if not cfg.get("clave"):
        raise SinMovil("el móvil no está emparejado: conecta el cable y ejecuta glados --emparejar")
    caminos = []
    serie = _cable(arrancar)
    if serie:
        try:
            _adb("-s", serie, "forward", f"tcp:{LOCAL}", f"tcp:{PUERTO}")
            caminos.append(("127.0.0.1", LOCAL))
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
    if cfg.get("ip"):
        caminos.append((cfg["ip"], PUERTO))
    for donde in caminos:
        c = http.client.HTTPConnection(*donde, timeout=3)
        try:
            # adb acepta la conexión aunque la app no escuche: hay que oír una respuesta.
            c.request("GET", "/hola", headers={"X-Clave": cfg["clave"]})
            r = c.getresponse()
            cuerpo = r.read().decode(errors="replace")
            c.close()
        except (OSError, http.client.HTTPException):
            c.close()
            continue
        if r.status == 401:
            raise SinMovil("el móvil no reconoce la clave: conecta el cable y ejecuta glados --emparejar")
        c = http.client.HTTPConnection(*donde, timeout=espera)
        c.modelo = cuerpo
        return c, {"X-Clave": cfg["clave"]}
    raise SinMovil(NO_LLEGO)


def _pedir(metodo, ruta, cuerpo=None, cabeceras=None, espera=30, arrancar=True):
    c, cab = _conectar(espera, arrancar)
    try:
        c.request(metodo, ruta, body=cuerpo, headers=cab | (cabeceras or {}))
        r = c.getresponse()
        if r.status >= 400:
            raise RuntimeError(r.read().decode(errors="replace")[:200])
        return c, r
    except BaseException as e:
        c.close()
        if isinstance(e, (OSError, http.client.HTTPException)):
            raise SinMovil("se ha cortado la conexión con el móvil") from None
        raise


def hola():
    c, _ = _conectar(3, True)
    return c.modelo, "cable" if c.host == "127.0.0.1" else "Tailscale"


def _entra(cuerpo, largo, clase, nombre, tipo="", frase=""):
    c, r = _pedir("POST", "/entra", cuerpo, {
        "Content-Length": str(largo), "X-Clase": clase, "X-Nombre": quote(nombre), "X-Tipo": quote(tipo), "X-Frase": quote(frase)})
    r.read()
    c.close()


def mandar_texto(texto, frase=""):
    texto = texto.strip()
    if not texto:
        raise ValueError("no hay nada que mandar")
    clase = "enlace" if re.fullmatch(r"https?://\S+", texto) else "texto"
    b = texto.encode()
    _entra(b, len(b), clase, texto.splitlines()[0][:60], frase=frase)


def mandar_archivo(ruta, frase=""):
    """Un archivo, o una carpeta comprimida en zip."""
    ruta = Path(ruta)
    if ruta.is_dir():
        with tempfile.TemporaryDirectory(prefix="glados-", dir="/var/tmp") as d:
            zip_ = Path(d) / (ruta.name + ".zip")
            with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
                for f in sorted(ruta.rglob("*")):
                    if f.is_file():
                        z.write(f, f.relative_to(ruta.parent))
            return mandar_archivo(zip_, frase)
    with ruta.open("rb") as f:
        _entra(f, os.fstat(f.fileno()).st_size, "archivo", ruta.name,
               mimetypes.guess_type(ruta.name)[0] or "application/octet-stream", frase)


def _descargas():
    try:
        d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except OSError:
        d = ""
    d = Path(d or Path.home() / "Descargas") / "Portal"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _guardar(r):
    """Escribe lo que trae una respuesta en Descargas/Portal, sin pisar nada."""
    nombre = re.sub(r"[\x00-\x1f/]", "_", unquote(r.headers.get("X-Nombre", "").replace("+", " "))).lstrip(".")[-180:] or "cosa"
    d = _descargas()
    tmp = tempfile.NamedTemporaryFile(dir=d, prefix=".llega-", delete=False)
    try:
        with tmp:
            shutil.copyfileobj(r, tmp, 1 << 16)
            if r.length:
                raise SinMovil("se ha cortado la conexión con el móvil")
        base, n = Path(nombre), 1
        while True:
            final = d / (nombre if n == 1 else f"{base.stem} ({n}){base.suffix}")
            try:
                os.link(tmp.name, final)  # falla si ya existe: no pisa
                break
            except FileExistsError:
                n += 1
        final.chmod(0o644)
        return final
    finally:
        os.unlink(tmp.name)


def ultima_foto():
    c, r = _pedir("GET", "/foto")
    try:
        return _guardar(r)
    finally:
        c.close()


def recoger():
    """Espera hasta dos minutos a que salga algo del móvil: {clase, nombre, ruta o texto}, o None."""
    c, r = _pedir("GET", "/sale", espera=125, arrancar=False)
    try:
        if r.status == 204:
            return None
        clase = r.headers.get("X-Clase")
        x = {"clase": clase, "nombre": unquote(r.headers.get("X-Nombre", "").replace("+", " "))}
        if clase == "archivo":
            x["ruta"] = str(_guardar(r))
        else:
            x["texto"] = r.read(1 << 20).decode(errors="replace")
        ident = r.headers.get("X-Id", "")
    finally:
        c.close()
    c, r = _pedir("POST", "/recibido", b"", {"X-Id": quote(ident)}, arrancar=False)
    r.read()
    c.close()
    return x


class Vigia(threading.Thread):
    """Mientras GLaDOS esté en marcha, atiende lo que el móvil quiera mandar."""

    def __init__(self, al_llegar):
        super().__init__(daemon=True)
        self.al_llegar, self.para = al_llegar, threading.Event()

    def run(self):
        while not self.para.is_set():
            espera = .2
            try:
                x = recoger()
                if x and not self.para.is_set():
                    self.al_llegar(x)
            except Exception:  # móvil apagado, sin red o sin emparejar: ya volverá
                espera = 20
            self.para.wait(espera)
