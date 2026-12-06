"""
PLAYMIND — Sincronización de la biblioteca desde la app (ejecuta el spike en segundo plano).

La primera vez lee Steam, GOG Galaxy, Epic, Riot… y consulta la tienda de Steam (etiquetas, reseñas y
«Más como este»). Tarda unos minutos y todo queda en caché: las siguientes veces son segundos.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import threading
import time
from pathlib import Path
from i18n import tr


class _Tee(io.TextIOBase):
    """Recoge la salida del spike línea a línea para enseñar el progreso en la interfaz."""

    def __init__(self, on_line):
        self.on_line, self.buf = on_line, ""

    def write(self, s):
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip():
                self.on_line(line.strip())
        return len(s)


_STEP = [  # (patrón de la salida del spike, texto para el usuario, % aproximado)
    (re.compile(r"^\[local\]"), "Leyendo Steam en tu PC…", 5),
    (re.compile(r"^\[plataformas\]"), "Juntando Epic, GOG, Ubisoft y Riot…", 12),
    (re.compile(r"^\[red\] (\d+)/(\d+)"), "Consultando la tienda de Steam ({0}/{1})…", None),
    (re.compile(r"^\[parecidos\] (\d+)/(\d+)"), "Buscando qué juega la gente con tus gustos ({0}/{1})…", None),
    (re.compile(r"^Listo"), "¡Listo!", 100),
]


class Sync:
    def __init__(self, out_dir: Path, args: list | None = None):
        self.out = Path(out_dir)
        self.args = args or ["--sample", "48", "--similar", "seeds", "--expand"]
        self._lock = threading.Lock()
        self._state = {"state": "idle", "message": "", "progress": 0, "started": None, "finished": None,
                       "error": None}
        self._thread = None

    def status(self) -> dict:
        with self._lock:
            return self._status()

    def _status(self) -> dict:
        result = dict(self._state)
        result["message"] = tr(result["message"], *result.pop("message_args", ()))
        return result

    def _set(self, **kw):
        with self._lock:
            if "message" in kw:
                self._state.pop("message_args", None)
            self._state.update(kw)

    def _on_line(self, line: str):
        for rx, text, pct in _STEP:
            m = rx.search(line)
            if not m:
                continue
            args = ()
            if pct is None:
                a, b = int(m.group(1)), max(1, int(m.group(2)))
                base, span = (15, 65) if "tienda" in text else (80, 18)
                pct = base + span * a // b
                args = (a, b)
            self._set(message=text, message_args=args, progress=pct)
            return

    def start(self) -> dict:
        with self._lock:
            if self._state["state"] == "running":
                return self._status()
            self._state.pop("message_args", None)
            self._state.update(state="running", message="Preparando…", progress=1, started=time.time(),
                               finished=None, error=None, preview=False)
        self._thread = threading.Thread(target=self._run, name="playmind-sync", daemon=True)
        self._thread.start()
        return self.status()

    def _run(self):
        try:
            import spike                                         # carga perezosa: solo cuando hace falta
            tee = _Tee(self._on_line)
            library = self.out / "library.json"
            with contextlib.redirect_stdout(tee):
                if not library.exists():
                    try:
                        spike.main(["--out", str(self.out), "--preview", "--sample", "30"])
                    except (OSError, ValueError):
                        pass                         # el escaneo completo aún puede recuperar los datos
                    else:
                        self._set(preview=True, message="Primera mano disponible mientras completo la biblioteca.")
                spike.main(["--out", str(self.out), *self.args])
            ok = library.exists() and not json.loads(library.read_text(encoding="utf-8")).get("partial")
            self._set(state="done" if ok else "error", progress=100 if ok else 0, finished=time.time(),
                      message="¡Listo!" if ok else "No he podido leer tu biblioteca.",
                      error=None if ok else "sin_biblioteca", preview=False)
        except Exception as e:                                   # noqa: BLE001 — se informa a la interfaz
            self._set(state="error", finished=time.time(), message="Algo ha fallado al leer tu biblioteca.",
                      error=f"{type(e).__name__}: {e}")
            print(f"[sync] {type(e).__name__}: {e}", file=sys.stderr)
