import ast
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
import json
import re
import string
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import engine
from i18n import detect_language, english, using
from library_io import load_state, save_state
from service import MASCOT, Playmind
from sync import Sync, _STEP
from ui import make_handler


class Labels(HTMLParser):
    def __init__(self):
        super().__init__()
        self.strings = set()

    def handle_starttag(self, tag, attrs):
        self.strings.update(value for key, value in attrs if value and key in ("title", "aria-label", "placeholder"))

    def handle_data(self, text):
        if text.strip():
            self.strings.add(text.strip())


class TestCatalog(unittest.TestCase):
    def test_static_labels_and_dynamic_translation_calls_have_entries(self):
        catalog = english()
        labels = Labels()
        labels.feed((ROOT / "ui/index.html").read_text(encoding="utf-8"))
        common = {"PLAYMIND", "PLAY", "MIND", "Mood", "MINDY", "5", "30 min", "English", "Español"}
        required = labels.strings - common
        required.update(engine.DIM_LABEL.values())
        required.update(engine.REASON_TEXT.values())
        required.update(label for _, label in engine.DEFAULTS["label_thresholds"])
        required.update(value for variants in [*MASCOT.values(), *engine.DIM_REASONS.values()] for value in variants)
        required.update(text for _, text, _ in _STEP)
        for file in ("engine.py", "service.py", "ui.py", "desktop.py", "cli.py"):
            tree = ast.parse((ROOT / file).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("tr", "native_text")
                        and node.args and isinstance(node.args[0], ast.Constant)):
                    required.add(node.args[0].value)
        for file in ("app.js", "dealer.js", "roulette.js"):
            source = (ROOT / "ui" / file).read_text(encoding="utf-8")
            required.update(json.loads(value) for value in re.findall(r'\bt\(("(?:[^"\\]|\\.)*")', source))
        self.assertEqual(required - catalog.keys(), set())
        formatter = string.Formatter()
        for source, target in catalog.items():
            with self.subTest(message=source):
                self.assertEqual({name for _, name, _, _ in formatter.parse(source) if name is not None},
                                 {name for _, name, _, _ in formatter.parse(target) if name is not None})

    def test_weighted_detection_and_sync_progress_in_both_languages(self):
        self.assertEqual(detect_language("fr-FR,es-MX;q=0.8,en;q=0.4"), "es")
        self.assertEqual(detect_language("es;q=0.2,en-US;q=0.9"), "en")
        self.assertEqual(detect_language("es;q=0,fr-FR"), "en")
        self.assertEqual(detect_language("es_ES"), "es")
        sync = Sync(Path("."))
        sync._on_line("[red] 20/30 (60s)")
        with using("en"):
            self.assertEqual(sync.status()["message"], "Looking up games on Steam (20/30)…")
        with using("es"):
            self.assertEqual(sync.status()["message"], "Consultando la tienda de Steam (20/30)…")


class TestLanguageEndpoint(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.library = Path(directory.name) / "library.json"
        self.state = self.library.with_name("state.json")
        self.serve()

    def serve(self, native_locale=None):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Playmind(self.library), system_locale=native_locale))
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def req(self, path, language="en-GB", data=None):
        headers = {"Accept-Language": language}
        if data is not None:
            headers.update({"Content-Type": "application/json", "X-Playmind": "1"})
        request = urllib.request.Request(self.base + path, headers=headers,
                                         data=json.dumps(data).encode() if data is not None else None)
        try:
            result = urllib.request.urlopen(request)
        except urllib.error.HTTPError as error:
            result = error
        with result:
            return result.code, json.loads(result.read())

    def test_manual_language_survives_restart_and_can_return_to_auto_with_no_library(self):
        self.assertEqual(self.req("/api/language", "es-MX")[1], {"preference": "auto", "language": "es"})
        self.assertEqual(self.req("/api/language", data={"preference": "es"})[1]["language"], "es")
        self.assertEqual(self.req("/api/language", data={"preference": "fr"})[0], 400)
        state = load_state(self.state)
        state["blocked"] = [19]
        save_state(self.state, state)
        self.serve("en-US")
        self.assertEqual(self.req("/api/language")[1]["preference"], "es")
        self.assertEqual(self.req("/api/language", "es-ES", {"preference": "auto"})[1]["language"], "en")
        self.assertEqual(load_state(self.state)["blocked"], [19])
        self.assertEqual(self.req("/api/library")[1]["error"], "I haven’t read your library yet.")

    def test_english_mood_preserves_protocol_keys_and_translates_runtime_copy(self):
        record = {"appid": 42, "name": "Puzzle Night", "type": "game", "installed": True, "hours": 10,
                  "favorite": True, "tags": ["Puzzle", "Relaxing", "Short", "Singleplayer"]}
        self.library.write_text(json.dumps({"games": [record]}), encoding="utf-8")
        status, result = self.req("/api/mood", data={"energia": 5, "concentracion": 5, "minutos": 30, "ready_only": True})
        self.assertEqual(status, 200)
        self.assertTrue(result["ready_only"])
        rec = result["recs"][0]
        self.assertIn("It’s one of your favorites.", rec["reasons"])
        self.assertEqual(rec["launch_label"], "Play on Steam")
        self.assertEqual(rec["name"], "Puzzle Night")
        self.assertEqual(self.req("/api/roulette?n=bad")[1]["error"], "Invalid number: slots")
        self.assertIn("Es uno de tus favoritos.", self.req("/api/recommend", "es-ES")[1]["recs"][0]["reasons"])
