"""Voz con Piper, todo en local. Usa el modelo de GLaDOS en español (glados.onnx), que ya
trae el timbre; si no está, la voz genérica (voz.onnx) con efecto robótico de ffmpeg.

Con --servidor corre dentro del entorno de Piper: lee textos en JSON por stdin y
devuelve la ruta de cada wav, para no recargar el modelo en cada frase.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

DATOS = Path.home() / ".local/share/glados"
GLADOS = DATOS / "glados.onnx"
EFECTO = "loudnorm=I=-17:TP=-2,aresample=44100" if GLADOS.exists() else ("aresample=44100,asetrate=44100*1.07,aresample=44100,atempo=0.95,"
          "highpass=f=170,chorus=0.75:0.8:18|26:0.35|0.3:0.3|0.4:0.6|0.8,"
          "aecho=0.85:0.6:11|17:0.35|0.22,treble=g=3:f=4500,loudnorm=I=-17:TP=-2,aresample=44100")


def servidor():
    from piper_tts import PiperVoice, SynthesisConfig
    if GLADOS.exists():
        voz, cfg = PiperVoice.load(str(GLADOS)), SynthesisConfig(length_scale=1.05)
    else:
        voz = PiperVoice.load(str(DATOS / "voz.onnx"))
        # Poca variación = entonación plana, que es lo que da el tono de máquina.
        cfg = SynthesisConfig(speaker_id=1, length_scale=1.08, noise_scale=0.25, noise_w_scale=0.2)
    for linea in sys.stdin:
        fd, ruta = tempfile.mkstemp(prefix="glados-", suffix=".wav")
        os.close(fd)
        with wave.open(ruta, "wb") as w:
            voz.synthesize_wav(json.loads(linea), w, syn_config=cfg)
        print(ruta, flush=True)


def clonc():
    """El golpe de Wheatley. Va aparte de la voz: callarla a ella no lo corta."""
    subprocess.Popen(["pw-play", "--latency", "20ms", Path(__file__).resolve().parent / "clonc.wav"],
                     stderr=subprocess.DEVNULL)


class Voz:
    def __init__(self):
        global acciones
        import acciones  # aquí: el servidor corre en el entorno de Piper y no lo necesita
        self._pedidas = set()
        self._listas = {}  # frases preparadas de antemano: texto -> wav
        self._hablan, self._parada, self._turnos = 0, False, threading.Lock()
        self._srv = self._son = None
        self._turno = 0
        self._cerrojo = threading.Lock()

    def generar(self, texto):
        """Ruta de un wav con el efecto ya puesto (lo borra quien lo pide)."""
        with self._cerrojo:
            if self._srv is None or self._srv.poll() is not None:
                self._srv = subprocess.Popen(
                    [DATOS / "venv/bin/python", __file__, "--servidor"], text=True,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self._srv.stdin.write(json.dumps(texto) + "\n")
            self._srv.stdin.flush()
            crudo = self._srv.stdout.readline().strip()
        if not crudo:
            raise RuntimeError("la voz no ha arrancado")
        final = crudo[:-4] + "-fx.wav"
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", crudo, "-af", EFECTO, final],
                           check=True, stdin=subprocess.DEVNULL)
        finally:
            os.unlink(crudo)
        return final

    def _musica(self, orden):
        r = subprocess.run(["playerctl", "-p", "metrolist", orden], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()

    def preparar(self, texto):
        """La deja generada, para que luego no haya silencio antes de hablar."""
        if texto not in self._pedidas:
            self._pedidas.add(texto)
            self._listas[texto] = self.generar(texto)

    def parar_musica(self, esperar=False):
        with self._turnos:
            self._hablan += 1
            try:
                fin = time.monotonic() + 4  # al cambiar de canción tarda un poco en constar que suena
                while esperar and self._musica("status") != "Playing" and time.monotonic() < fin:
                    time.sleep(.1)
                if self._hablan == 1 and self._musica("status") == "Playing":
                    self._musica("pause")
                    self._parada = True
            except (OSError, subprocess.TimeoutExpired):
                pass

    def seguir_musica(self, ha_hablado=True):
        """Al callarse la última voz, sigue la música que paró ella o la que esperaba para empezar."""
        with self._turnos:
            self._hablan -= ha_hablado
            if self._hablan or not (self._parada or acciones.RETENIDA):
                return
            self._parada = acciones.RETENIDA = False
            try:
                self._musica("play")
            except (OSError, subprocess.TimeoutExpired):
                pass

    def decir(self, texto, al_empezar=lambda duracion: None, esperar=False):
        """Habla y espera a terminar, sin música de fondo. Una llamada nueva o callar() la corta."""
        self.parar_musica(esperar)
        try:
            self._decir(texto, al_empezar)
        finally:
            self.seguir_musica()

    def _decir(self, texto, al_empezar):
        self.callar()
        turno = self._turno
        wav = self._listas.pop(texto, None) or self.generar(texto)
        try:
            if turno == self._turno:
                self._son = subprocess.Popen(["pw-play", wav], stderr=subprocess.DEVNULL)
                with wave.open(wav) as w:
                    al_empezar(w.getnframes() / w.getframerate())
                self._son.wait()
        finally:
            os.unlink(wav)

    def callar(self):
        self._turno += 1
        if self._son and self._son.poll() is None:
            self._son.terminate()

    def cerrar(self):
        self.callar()
        while self._listas:
            os.unlink(self._listas.popitem()[1])
        if self._srv and self._srv.poll() is None:
            self._srv.terminate()


if __name__ == "__main__" and "--servidor" in sys.argv:
    servidor()
