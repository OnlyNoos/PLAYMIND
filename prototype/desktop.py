"""
PLAYMIND — App de escritorio para Windows.

Ventana propia (WebView2) con la interfaz de siempre, icono en la barra de tareas y en la bandeja del sistema.
- Cerrar la ventana (X) la deja en segundo plano, en la bandeja. «Salir» desde la bandeja la cierra del todo.
- Abrir PLAYMIND otra vez con la app ya abierta trae la ventana al frente (una sola instancia).
- Tus datos viven en %LOCALAPPDATA%\\PLAYMIND (biblioteca, estado, caché y registro).

En desarrollo:  python desktop.py      Empaquetado: build\\build.ps1
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

# Dependencias de la biblioteca estándar que usan el motor y el spike. En el .exe, el código de PLAYMIND va
# como archivos .py (para que sus rutas relativas sigan funcionando) y PyInstaller no los analiza: estas
# importaciones le dicen qué módulos incluir.
import argparse, contextlib, contextvars, csv, dataclasses, datetime, glob, hashlib, html, http.server, io, locale, math, random  # noqa: E401,F401
import re, shutil, sqlite3, statistics, subprocess, tempfile, typing, urllib.parse, urllib.error, zlib  # noqa: E401,F401
try:
    import winreg  # noqa: F401
except ImportError:
    pass

APP_ID = "Noos.PLAYMIND"
APP_NAME = "PLAYMIND"
FROZEN = getattr(sys, "frozen", False)
BUNDLE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
CODE = BUNDLE if FROZEN else Path(__file__).resolve().parent.parent      # contiene prototype/ y spike/
APP_ICON = (BUNDLE / "assets" if FROZEN else CODE / "build") / "playmind-cartas.ico"
TRAY_ICON = CODE / "prototype" / "ui" / "art" / "icono-mesa-64.png"
DATA = Path(os.environ.get("PLAYMIND_DATA") or Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_NAME)

sys.path[:0] = [str(CODE / "prototype"), str(CODE / "spike")]
from i18n import detect_language, system_language, tr, using
from library_io import load_state


def desktop_language():
    preferred = load_state(DATA / "state.json").get("language", "auto")
    return preferred if preferred in ("en", "es") else detect_language(system_language())


def native_text(message):
    with using(desktop_language()):
        return tr(message)


def _log_setup():
    DATA.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None or sys.stderr is None or FROZEN:            # app sin consola: todo al registro
        f = open(DATA / "playmind.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = f
    print(f"\n=== {APP_NAME} {time.strftime('%Y-%m-%d %H:%M:%S')} ===")


# --------------------------------------------------------------------------- una sola instancia
def _single_instance() -> bool:
    """True si somos la primera instancia. Si no, pide a la que ya corre que muestre su ventana."""
    if os.name != "nt":
        return True
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\PLAYMIND_single_instance")
    if ctypes.windll.kernel32.GetLastError() != 183:                 # ERROR_ALREADY_EXISTS
        return True
    try:
        port = int((DATA / "port.txt").read_text().strip())
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/window/show", data=b"{}", method="POST",
                                     headers={"X-Playmind": "1", "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
    except Exception as e:                                            # noqa: BLE001
        print(f"[instancia] no he podido avisar a la ventana abierta: {e}")
    return False


def _app_user_model_id():
    """Sin esto, Windows agrupa la ventana bajo pythonw/WebView2 y muestra su icono en la barra de tareas."""
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass


# --------------------------------------------------------------------------- app
class App:
    def __init__(self):
        import webview
        from sync import Sync
        from ui import start_server

        self.webview = webview
        self.quitting = False
        self.hint_shown = (DATA / "tray_hint_shown").exists()
        self.sync = Sync(DATA)
        self.httpd, self.url, self.svc = start_server(DATA / "library.json", sync=self.sync,
                                                      hooks={"show": self.show, "language": self.update_tray_language},
                                                      system_locale=system_language() or "en")
        (DATA / "port.txt").write_text(str(self.httpd.server_address[1]))
        threading.Thread(target=self.httpd.serve_forever, name="playmind-http", daemon=True).start()
        print(f"[http] {self.url}")
        if not self.svc.available or self.svc.partial:
            self.sync.start()                                          # primera vez: leer la biblioteca ya
        start_hidden = "--tray" in sys.argv                            # «Abrir al iniciar Windows»: directo a la bandeja
        self.in_tray = start_hidden
        self.window = webview.create_window(
            APP_NAME, self.url, width=1320, height=860, min_size=(700, 500), background_color="#150e24",
            text_select=True, hidden=start_hidden)
        self.window.events.closing += self.on_closing
        self.tray = None

    # ---------------------------------------------------------------- ventana
    def show(self):
        try:
            self.window.show()
            self.window.restore()
            self.window.on_top = True                  # traer al frente sin quedarse siempre encima
            self.window.on_top = False
            if self.in_tray:
                self.in_tray = False
                self.window.evaluate_js("typeof resumePlaymind === 'function' && resumePlaymind()")
        except Exception as e:                         # noqa: BLE001
            print(f"[ventana] {e}")

    def on_closing(self):
        if self.quitting:
            return True
        self.in_tray = True
        self.window.hide()                             # cerrar = seguir en segundo plano, en la bandeja
        if not self.hint_shown and self.tray is not None:
            self.hint_shown = True
            try:
                (DATA / "tray_hint_shown").write_text("1")
                self.tray.notify(native_text('Sigo aquí, en la bandeja. Haz doble clic en el icono de PLAYMIND para volver, o clic derecho → Salir para cerrarme.'), APP_NAME)
            except Exception as e:                     # noqa: BLE001
                print(f"[bandeja] {e}")
        return False

    def quit(self, *_):
        self.quitting = True
        try:
            if self.tray:
                self.tray.stop()
        finally:
            try:
                self.window.destroy()
            finally:
                threading.Thread(target=self.httpd.shutdown, daemon=True).start()

    # ---------------------------------------------------------------- bandeja
    def update_tray_language(self):
        if self.tray is not None:
            self.tray.title = native_text("PLAYMIND — ¿a qué jugamos?")
            self.tray.update_menu()

    def start_tray(self):
        import pystray
        from PIL import Image

        def open_view(view):
            def run(*_):
                self.show()
                try:
                    self.window.evaluate_js(f"typeof show==='function' && show({json.dumps(view)})")
                except Exception as e:                 # noqa: BLE001
                    print(f"[bandeja] {e}")
            return run

        def resync(*_):
            already_running = self.sync.status()["state"] == "running"
            self.sync.start()
            self.tray.notify(native_text('Ya estaba actualizándose.' if already_running
                                         else 'Actualizando tu biblioteca. Te aviso cuando termine.'), APP_NAME)
            if already_running:
                return
            threading.Thread(target=self._notify_when_synced, daemon=True).start()

        menu = pystray.Menu(
            pystray.MenuItem(lambda _: native_text('Abrir PLAYMIND'), lambda *_: self.show(), default=True),
            pystray.MenuItem(lambda _: native_text('¿A qué juego? Decidir'), open_view("decide")),
            pystray.MenuItem(lambda _: native_text('Girar la ruleta'), open_view("roulette")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda _: native_text('Actualizar biblioteca'), resync),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda _: native_text('Salir'), self.quit),
        )
        img = Image.open(TRAY_ICON)
        self.tray = pystray.Icon("playmind", img, native_text('PLAYMIND — ¿a qué jugamos?'), menu)
        self.tray.run_detached()

    def _notify_when_synced(self):
        while self.sync.status()["state"] == "running":
            time.sleep(2)
        with using(desktop_language()):
            st = self.sync.status()
        try:
            self.tray.notify(native_text('Biblioteca actualizada.') if st["state"] == "done" else st["message"], APP_NAME)
        except Exception:                              # noqa: BLE001
            pass

    def run(self):
        def started():
            self.start_tray()
        self.webview.start(started, icon=str(APP_ICON), private_mode=False,
                           storage_path=str(DATA / "webview"))
        # webview.start vuelve cuando se destruye la ventana
        self.quitting = True
        if self.tray:
            try:
                self.tray.stop()
            except Exception:                          # noqa: BLE001
                pass
        self.httpd.shutdown()


def main():
    _log_setup()
    _app_user_model_id()
    if not _single_instance():
        return
    try:
        App().run()
    except Exception:                                  # noqa: BLE001
        import traceback
        traceback.print_exc()
        if os.name == "nt":
            message = native_text("PLAYMIND no ha podido arrancar.") + "\n\n" + native_text("Mira el registro en:")
            ctypes.windll.user32.MessageBoxW(None, f"{message}\n{DATA / 'playmind.log'}", APP_NAME, 0x10)


if __name__ == "__main__":
    main()
