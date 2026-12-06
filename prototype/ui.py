"""
PLAYMIND — Interfaz local. Abre la app en tu navegador usando tu biblioteca real.

    python ui.py                 abre http://127.0.0.1:47821
    python ui.py --no-browser    sin abrir el navegador
    python ui.py --library RUTA  otra biblioteca (por defecto ..\\spike\\out\\library.json)

Solo escucha en 127.0.0.1 (nada sale de tu equipo salvo las portadas, que se cargan de Steam y GOG).
Para cerrarla: Ctrl+C en la consola. No deja procesos en segundo plano.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from service import DEFAULT_LIB, Playmind, StaleHand  # noqa: E402
from i18n import LANGUAGES, detect_language, english, language, tr, using  # noqa: E402
from library_io import load_state, save_state  # noqa: E402

UI_DIR = HERE / "ui"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp",
         ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}
LOCK = threading.Lock()          # el estado es un archivo: una operación a la vez


def numeric(value, field, cast=int):
    try:
        return cast(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(tr("Número inválido: {0}", tr(field))) from error


def make_handler(svc: Playmind, sync=None, hooks: dict | None = None, system_locale=None):
    """sync: objeto con status() y start() (app de escritorio). hooks: acciones de la ventana (p. ej. «show»)."""
    hooks = hooks or {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "PLAYMIND/0.1"

        def log_message(self, *a):          # consola limpia
            pass

        def language_settings(self):
            pref = load_state(svc.state_path).get("language", "auto")
            pref = pref if pref in LANGUAGES else "auto"
            auto = detect_language(system_locale or self.headers.get("Accept-Language") or "es")
            return {"preference": pref, "language": auto if pref == "auto" else pref}

        def set_language(self, preference):
            if preference not in LANGUAGES:
                return self._json({"error": tr("Idioma no disponible")}, 400)
            with LOCK:
                state = load_state(svc.state_path)
                state["language"] = preference
                save_state(svc.state_path, state)
            if "language" in hooks:
                hooks["language"]()
            return self._json(self.language_settings())

        # ------------------------------------------------------------ util
        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost")      # evita DNS rebinding

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 100_000:
                raise ValueError(tr('Petición demasiado grande'))
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError(tr('Se esperaba un objeto JSON'))
            return body

        def _static(self, rel: str):
            if rel == "locale.js":
                settings = json.dumps(self.language_settings())
                messages = json.dumps(english(), ensure_ascii=True) if language() == "en" else "{}"
                data = f"window.PLAYMIND_LOCALE = {settings}; window.PLAYMIND_COPY = {messages};".encode()
                self.send_response(200)
                self.send_header("Content-Type", TYPES[".js"])
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            path = (UI_DIR / (rel or "index.html")).resolve()
            if UI_DIR.resolve() not in path.parents or not path.is_file():
                return self._json({"error": tr('No encontrado')}, 404)
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES.get(path.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' data: https://cdn.cloudflare.steamstatic.com "
                             "https://shared.cloudflare.steamstatic.com https://shared.fastly.steamstatic.com "
                             "https://shared.steamstatic.com https://store.fastly.steamstatic.com https://cdn.akamai.steamstatic.com "
                             "https://images.gog.com https://images.gog-statics.com https://*.gog-statics.com https://www.riotgames.com; "
                             "style-src 'self' 'unsafe-inline'; font-src 'self'; script-src 'self'")
            self.end_headers()
            self.wfile.write(data)

        def _guard(self, fn):
            if not self._host_ok():
                return self._json({"error": tr('Origen no permitido')}, 403)
            if not svc.available:
                return self._json({"error": tr('Todavía no conozco tu biblioteca.'), "code": "no_library",
                                   "can_sync": sync is not None}, 409)
            try:
                with LOCK:
                    return self._json(fn())
            except KeyError as e:
                return self._json({"error": str(e).strip("'")}, 404)
            except StaleHand as e:
                return self._json({"error": str(e), "code": "stale_hand"}, 409)
            except json.JSONDecodeError:
                return self._json({"error": tr("Se esperaba un objeto JSON")}, 400)
            except (TypeError, ValueError) as e:
                return self._json({"error": tr("Petición inválida.") if isinstance(e, TypeError) else str(e)}, 400)

        # ---------------------------------------------------------- rutas
        def do_GET(self):
            with using(self.language_settings()["language"]):
                self._get()

        def _get(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path.startswith("/cover/"):
                aid = u.path.removeprefix("/cover/")
                if not self._host_ok() or not aid.isascii() or not aid.isdecimal() or len(aid) > 10 or not svc.available:
                    return self._json({"error": tr('Carátula no disponible')}, 404)
                with LOCK:
                    cover = svc.cover(int(aid))
                if cover is None:
                    return self._json({"error": tr('Carátula no disponible')}, 404)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("Content-Length", str(len(cover)))
                self.end_headers()
                self.wfile.write(cover)
                return
            opts = {tr('minutos'): q["min"]} if q.get("min", "").isdigit() else {}
            if q.get("ready") == "1":
                opts[tr('ready_only')] = True
            routes = {
                "/api/recommend": lambda: svc.recommend(q.get("mode", "new"), opts,
                                                        numeric(q["drop"], "carta") if "drop" in q else None,
                                                        numeric(q["revision"], "revisión") if "revision" in q else None),
                "/api/roulette": lambda: svc.roulette(numeric(q.get("n", 8), "casillas"), ready_only=q.get("ready") == "1"),
                "/api/profile": svc.profile,
                "/api/library": svc.library,
                "/api/onboarding": svc.onboarding,
                "/api/settings": svc.settings,
                "/api/diagnostics": svc.diagnostics,
            }
            if u.path == "/api/sync":
                if not self._host_ok():
                    return self._json({"error": tr('Origen no permitido')}, 403)
                return self._json(sync.status() if sync else {"state": "unavailable"})
            if u.path == "/api/language" and self._host_ok():
                return self._json(self.language_settings())
            if u.path in routes:
                return self._guard(routes[u.path])
            if u.path.startswith("/api/"):
                return self._json({"error": tr('No encontrado')}, 404)
            if not self._host_ok():
                return self._json({"error": tr('Origen no permitido')}, 403)
            return self._static(u.path.lstrip("/"))

        def do_POST(self):
            with using(self.language_settings()["language"]):
                self._post()

        def _post(self):
            u = urlparse(self.path)
            if self.headers.get("X-Playmind") != "1":       # solo nuestra propia interfaz
                return self._json({"error": tr('Petición no permitida')}, 403)
            try:
                body = self._body()
            except json.JSONDecodeError:
                return self._json({"error": tr("Se esperaba un objeto JSON")}, 400)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            if not self._host_ok():
                return self._json({"error": tr('Origen no permitido')}, 403)
            if u.path == "/api/language":
                return self.set_language(body.get("preference"))
            if u.path == "/api/sync":
                return self._json(sync.start() if sync else {"state": "unavailable"})
            if u.path == "/api/window/show":                # segunda instancia: trae la ventana al frente
                if "show" in hooks:
                    hooks["show"]()
                return self._json({"ok": True})
            routes = {
                "/api/mood": lambda: svc.recommend(str(body.get("mode", "new")), body,
                                                    numeric(body["drop"], "carta") if body.get("drop") is not None else None,
                                                    numeric(body["revision"], "revisión") if body.get("revision") is not None else None),
                "/api/act": lambda: svc.act(numeric(body["id"], "juego"), str(body["action"]), str(body.get("origin", "legacy"))),
                "/api/feedback": lambda: svc.session_feedback(numeric(body["id"], "juego"), numeric(body["t"], "fecha", float), str(body["answer"])),
                "/api/session-profile": lambda: svc.update_session_profile(numeric(body["id"], "juego"), body),
                "/api/settings": lambda: svc.update_settings(body),
            }
            if u.path not in routes:
                return self._json({"error": tr('No encontrado')}, 404)
            return self._guard(routes[u.path])

    return Handler


def start_server(library: Path, port: int = 47821, sync=None, hooks: dict | None = None, system_locale=None):
    """Crea el servidor sin bloquear. Devuelve (httpd, url, svc). Lanza OSError si no hay puerto libre."""
    svc = Playmind(library)
    for p in range(port, port + 10):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), make_handler(svc, sync, hooks, system_locale))
            return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/", svc
        except OSError:
            continue
    raise OSError(tr('No hay ningún puerto libre entre 47821 y 47830.'))


def serve(library: Path, port: int = 47821, open_browser: bool = True, sync_enabled: bool = False):
    sync = None
    if sync_enabled:
        from sync import Sync
        sys.path.insert(0, str(HERE.parent / "spike"))
        sync = Sync(library.parent)
    try:
        httpd, url, svc = start_server(library, port, sync)
    except OSError as e:
        sys.exit(str(e))
    print(tr('PLAYMIND abierto en {0}  (Ctrl+C para cerrar)', url))
    if sync and (not svc.available or svc.partial):
        sync.start()
    elif not svc.available:
        print(tr('Aviso: no encuentro {0}. Ejecuta antes el spike.', library))
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print(tr('PLAYMIND cerrado.'))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="PLAYMIND — interfaz local")
    ap.add_argument("--library", default=str(DEFAULT_LIB))
    ap.add_argument("--port", type=int, default=47821)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--sync", action="store_true", help="Permitir la lectura progresiva de la biblioteca predeterminada")
    a = ap.parse_args()
    library = Path(a.library).resolve()
    if a.sync and library.name != "library.json":
        ap.error("--sync necesita una biblioteca llamada library.json")
    serve(library, a.port, not a.no_browser, a.sync)
