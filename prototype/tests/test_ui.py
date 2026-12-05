"""
Pruebas del servidor de la interfaz (rutas, seguridad local y acciones).
Ejecutar desde prototype/:  python -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import load_tag_map  # noqa: E402
from service import DAY, Playmind  # noqa: E402
from synthetic import PERSONAS, Persona, make_catalog, simulate_history  # noqa: E402
import ui  # noqa: E402


def write_library(path: Path):
    tm = load_tag_map()
    games = make_catalog(80, seed=3, junk=2)
    simulate_history(Persona("cozy", PERSONAS["cozy"], seed=1), games, tm, seed=2)
    doc = {"games": [{"appid": g.id, "name": g.name, "type": g.type, "installed": g.installed, "hours": g.hours,
                      "last_played_days": g.last_played_days, "hours_2wks": None, "tags": g.tags,
                      "favorite": g.id in (3, 5, 8), "hidden": g.id == 4, "reviews_pos": g.reviews_pos,
                      "reviews_total": g.reviews_total, "descriptors": []} for g in games]}
    path.write_text(json.dumps(doc), encoding="utf-8")


class TestUiServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        lib = Path(cls.tmp.name) / "library.json"
        write_library(lib)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ui.make_handler(Playmind(lib)))
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close(); cls.tmp.cleanup()

    def req(self, path, body=None, headers=None):
        h = {"X-Playmind": "1", "Content-Type": "application/json"} if body is not None else {}
        h.update(headers or {})
        r = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers=h)
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def j(self, path, body=None):
        code, raw = self.req(path, body)
        self.assertEqual(code, 200, raw)
        return json.loads(raw)

    def test_index_and_assets(self):
        for p in ("/", "/app.js", "/app.css", "/mindy.svg", "/roulette.js", "/fonts/dela-gothic-one-latin-400-normal.woff2"):
            code, _ = self.req(p)
            self.assertEqual(code, 200, p)

    def test_path_traversal_blocked(self):
        code, _ = self.req("/../service.py")
        self.assertNotEqual(code, 200)

    def test_foreign_host_rejected(self):
        code, _ = self.req("/api/profile", headers={"Host": "evil.example"})
        self.assertEqual(code, 403)

    def test_post_requires_header(self):
        r = urllib.request.Request(self.base + "/api/act", data=b'{"id":1,"action":"save"}',
                                   headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(r)
        self.assertEqual(cm.exception.code, 403)

    def test_recommend_flow(self):
        d = self.j("/api/recommend")
        self.assertEqual(len(d["recs"]), 3)
        self.assertNotIn(4, [r["id"] for r in d["recs"]], "oculto en Steam")
        first = d["recs"][0]["id"]
        self.j("/api/act", {"id": first, "action": "skip_today"})
        self.assertNotIn(first, [r["id"] for r in self.j("/api/recommend")["recs"]])
        ids = {r["id"] for r in self.j("/api/recommend")["recs"]}
        again = {r["id"] for r in self.j("/api/recommend?mode=reroll")["recs"]}
        self.assertFalse(ids & again, "otra mano no repite")

    def test_mood_profile_library_settings(self):
        d = self.j("/api/mood", {"energia": 2, "concentracion": 3, "minutos": 30, "familiaridad": "nuevo"})
        self.assertTrue(d["recs"])
        p = self.j("/api/profile")
        self.assertEqual(len(p["dims"]), 12)
        lib = self.j("/api/library")
        self.assertTrue(all(g["name"] for g in lib["games"]))
        s = self.j("/api/settings", {"tag_rules": {"Turn-Based": "never"}, "explicit_prefs": {"relajacion": "love"}})
        self.assertEqual(s["tag_rules"]["Turn-Based"], "never")
        self.assertEqual(s["explicit_prefs"]["relajacion"], "love")
        self.j("/api/settings", {"tag_rules": {"Turn-Based": "quitar"}})

    def test_roulette(self):
        d = self.j("/api/roulette?n=6")
        ids = [x["id"] for x in d["items"]]
        self.assertEqual(len(ids), 6)
        self.assertEqual(len(set(ids)), 6)
        self.assertTrue(all(x["launch_label"] and x["platforms"] for x in d["items"]))
        code, _ = self.req("/api/roulette?n=abc")
        self.assertEqual(code, 400)
        ready = self.j("/api/roulette?n=6&ready=1")["items"]
        self.assertTrue(ready)
        self.assertTrue(all(x["launch_ready"] for x in ready))
        self.assertFalse(self.j("/api/settings")["only_installed"])

    def test_platform_sources_and_launch(self):
        from service import best_source
        raw = {"sources": [
            {"platform": "steam", "key": "10", "installed": False, "launch": {"type": "uri", "value": "steam://install/10"}},
            {"platform": "epic", "key": "x", "installed": True, "launch": {"type": "uri", "value": "com.epicgames.launcher://apps/x?action=launch"}}]}
        self.assertEqual(best_source(10, raw, False)["label"], "Jugar en Epic", "instalado manda")
        raw["sources"][1]["installed"] = False
        self.assertEqual(best_source(10, raw, False)["label"], "Instalar en Steam")
        g = {"sources": [{"platform": "gog", "key": "1", "installed": None,
                          "launch": {"type": "uri", "value": "goggalaxy://openGameView/gog_1"}}]}
        self.assertEqual(best_source(2_000_000_123, g, None)["label"], "Abrir con GOG Galaxy")

    def test_launch_rejects_unknown_schemes(self):
        from service import launch_game
        self.assertFalse(launch_game({"type": "uri", "value": "file:///C:/Windows/System32/calc.exe"}))
        self.assertFalse(launch_game({"type": "uri", "value": "javascript:alert(1)"}))
        self.assertFalse(launch_game({"type": "exe", "args": ["/no/existe.exe"]}))

    def test_bad_action(self):
        code, _ = self.req("/api/act", {"id": 1, "action": "borrar_todo"})
        self.assertEqual(code, 400)
        code, _ = self.req("/api/act", {"id": 999999, "action": "save"})
        self.assertEqual(code, 404)

    def test_choice_and_diagnostics(self):
        d = self.j("/api/recommend")
        self.j("/api/act", {"id": d["recs"][0]["id"], "action": "chosen"})
        diag = self.j("/api/diagnostics")
        self.assertEqual(diag["choices"][0]["outcome"], "pendiente")

    def test_expired_hand_revision_does_not_replace_current_cards(self):
        hand = self.j("/api/recommend")
        current = self.j("/api/recommend?mode=reroll")
        query = f'?mode=replace&revision={hand["revision"]}&drop={hand["recs"][0]["id"]}'
        status, raw = self.req("/api/recommend" + query)
        self.assertEqual(status, 409)
        self.assertEqual(json.loads(raw)["code"], "stale_hand")
        result = self.j(f'/api/recommend?mode=replace&revision={current["revision"]}&drop={current["recs"][0]["id"]}')
        self.assertTrue({c["id"] for c in current["recs"][1:]} <= {c["id"] for c in result["recs"]})
        self.assertEqual(len(result["recs"]), len({c["slot"] for c in result["recs"]}))

    def test_cover_serves_a_known_steam_game_from_the_local_cache(self):
        root = Path(self.tmp.name) / "Steam"
        img = root / "appcache" / "librarycache" / "1" / "library_header.jpg"
        img.parent.mkdir(parents=True)
        (root / "steam.exe").touch()
        payload = b"\xff\xd8\xff fixture \xff\xd9"
        img.write_bytes(payload)
        (root.parent / "local_scan.json").write_text(json.dumps({"steam_root": str(root)}), encoding="utf-8")
        code, body = self.req("/cover/1")
        self.assertEqual((code, body), (200, payload))
        self.assertEqual(self.req("/cover/99999")[0], 404)
        code, body = self.req("/cover/1", headers={"Host": "evil.example"})
        self.assertIn(code, (403, 404))
        self.assertNotEqual(body, payload)


class TestSessionPlay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.library = Path(folder.name) / "library.json"
        self.now = 1_798_761_600

    def write(self, records, partial=False):
        self.library.write_text(json.dumps({"games": records, "partial": partial}), encoding="utf-8")
        return Playmind(self.library, clock=lambda: self.now)

    def records(self, size=9):
        return [{"appid": i, "name": f"Puzle {i}", "type": "game", "hours": 0,
                 "tags": ["Puzzle", "Casual", "Relaxing", "Short", "Singleplayer"],
                 "installed": i == size, "reviews_total": 300, "reviews_pos": 270} for i in range(1, size + 1)]

    def test_reopened_window_uses_state_from_previous_process(self):
        svc = self.write(self.records())
        previous = {r["id"] for r in svc.recommend("open")["recs"]}
        self.now += 20
        restarted = Playmind(self.library, clock=lambda: self.now)
        current = {r["id"] for r in restarted.recommend("open")["recs"]}
        self.assertEqual(len(current), 3)
        self.assertFalse(previous & current)

    def test_short_session_gives_the_ace_to_an_installed_game(self):
        records = self.records()
        records[-1].update(installed=False, sources=[{"platform": "epic", "key": "nine", "installed": True,
                                                       "launch": {"type": "uri", "value": "com.epicgames.launcher://apps/nine"}}])
        result = self.write(records).recommend("new", {"minutos": 30})
        self.assertEqual(result["recs"][0]["id"], 9)
        self.assertTrue(result["recs"][0]["installed"])

    def test_mood_finds_steam_modes_after_the_displayed_tags(self):
        records = self.records()
        for game in records[-4:]:
            game["tags"] = ["Puzzle", "Casual", "Relaxing", "Short"] + [f"Filler {i}" for i in range(16)] + ["Online Co-op"]
        svc = self.write(records)
        context = {"social": "coop", "minutos": 60, "energia": 4, "concentracion": 4}
        first = svc.recommend("new", context)["recs"]
        self.assertTrue(first)
        self.assertTrue(all(card["id"] >= 6 for card in first))
        self.now += 5
        result = svc.recommend("reroll", context)
        expected = set(range(6, 10)) - {card["id"] for card in first}
        self.assertEqual({card["id"] for card in result["recs"]}, expected)
        self.assertTrue(any("pocas opciones" in notice for notice in result["notices"]))

    def test_feedback_distinguishes_launcher_request_from_played(self):
        svc = self.write(self.records())
        with patch("service.launch_game", return_value=True):
            svc.act(9, "play")
        self.assertEqual(svc.diagnostics()["launcher_requests"], 1)
        self.assertIsNone(svc.recommend("open")["session_feedback"])
        self.now += 1800
        pending = svc.recommend("open")["session_feedback"]
        svc.session_feedback(pending["id"], pending["t"], "did_not_play")
        self.assertEqual(svc.diagnostics()["choices"][0]["outcome"], "no_confirmado")
        self.assertIsNone(svc.recommend("open")["session_feedback"])

    def test_preview_remains_usable_while_catalog_is_incomplete(self):
        svc = self.write(self.records(), partial=True)
        result = svc.recommend("open")
        self.assertTrue(result["partial"])
        self.assertEqual(len(result["recs"]), 3)

    def test_ready_only_uses_personal_time_and_a_launchable_installed_source(self):
        records = self.records(4)
        records[1]["installed"] = records[2]["installed"] = True
        records[2]["sources"] = [{"platform": "epic", "key": "missing", "installed": True}]
        svc = self.write(records)
        svc.update_session_profile(4, {"minutes": 50, "effort": "heavy"})
        ctx = {"ready_only": True, "minutos": 25}
        result = svc.recommend("new", ctx)
        self.assertEqual([r["id"] for r in result["recs"]], [2])
        self.assertEqual(result["excluded"]["sin_acceso_directo"], 1)
        self.assertFalse(svc.settings()["only_installed"])
        svc.update_session_profile(4, {"minutes": 20, "effort": "light"})
        resumed = Playmind(self.library, clock=lambda: self.now)
        self.assertEqual({r["id"] for r in resumed.recommend("new", ctx)["recs"]}, {2, 4})
        with self.assertRaises(ValueError):
            resumed.update_session_profile(4, {"minutes": -10, "effort": "light"})
        self.assertEqual(resumed.update_session_profile(4, {}), {"minutes": None, "effort": None})

    def test_unsatisfied_mode_can_recover_from_session_exclusions(self):
        records = self.records(3)
        svc = self.write(records)
        result = svc.recommend("new", {"social": "coop", "minutos": 40})
        self.assertTrue(result["mode_unavailable"])
        self.assertFalse(result["recs"])
        ctx = {"social": "solo", "minutos": 40}
        first = svc.recommend("new", ctx)
        self.assertTrue(first["recs"])
        self.assertFalse(svc.recommend("reroll", ctx)["recs"])
        self.assertEqual({c["id"] for c in svc.recommend("reset", ctx)["recs"]}, {c["id"] for c in first["recs"]})

    def test_diagnostics_waits_for_current_hours_and_keeps_choice_origin(self):
        svc = self.write(self.records())
        os.utime(self.library, (self.now, self.now))
        first = svc.recommend("open")["recs"][0]
        with patch("service.launch_game", return_value=True):
            svc.act(first["id"], "play", origin="library")
        self.now += 8 * DAY
        diag = svc.diagnostics()
        self.assertEqual(diag["choices"][0]["outcome"], "falta_actualizar")
        self.assertEqual(diag["choices"][0]["origin"], "library")
        self.assertEqual(diag["suggestion_choices"], 0)
        os.utime(self.library, (self.now, self.now))
        self.assertEqual(svc.diagnostics()["choices"][0]["outcome"], "no_jugado")

    def test_cover_candidates_include_absolute_gog_and_exact_riot_art(self):
        from service import images
        game = {"images": {"header": "//images-4.gog-statics.com/test.jpg"}}
        self.assertEqual(images(2_000_000_001, game)["header"], "https://images-4.gog-statics.com/test.jpg")
        riot = images(2_000_000_003, {"sources": [{"platform": "riot", "key": "teamfighttactics"}]})
        self.assertIn("/darkroom/900/", riot["header"])
        self.assertIn("tft-", riot["header"])
        self.assertGreaterEqual(len(images(1145360)["alternates"]), 4)

    def test_confirmed_service_shutdown_stays_in_library_without_launch_or_recommendation(self):
        closed = 2_251_176_494
        records = self.records()
        records[-1].update(appid=closed, name="Dauntless", sources=[{"platform": "epic", "key": "Jackal",
                                "installed": True, "launch": {"type": "uri", "value": "com.epicgames.launcher://apps/Jackal"}}])
        svc = self.write(records)
        archived = next(g for g in svc.library()["games"] if g["id"] == closed)
        self.assertFalse(archived["launch_available"])
        self.assertEqual(svc.recommend("new")["excluded"]["servicio_cerrado"], 1)





class TestDesktopRoutes(unittest.TestCase):
    """Rutas de la app de escritorio: sincronizar sin biblioteca y traer la ventana al frente."""

    def test_sync_and_show(self):
        import time as _t
        from sync import Sync
        tmp = tempfile.TemporaryDirectory()
        out = Path(tmp.name)
        shown = []

        class FakeSync(Sync):
            def _run(self):
                self._on_line("[red] 5/10  (3s)")
                write_library(out / "library.json")
                self._set(state="done", progress=100, message="¡Listo!")

        httpd, url, svc = ui.start_server(out / "library.json", port=47900, sync=FakeSync(out),
                                          hooks={"show": lambda: shown.append(1)})
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def call(path, body=None):
                r = urllib.request.Request(url.rstrip("/") + path, data=None if body is None else b"{}",
                                           headers={"X-Playmind": "1", "Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(r) as resp:
                        return resp.status, json.loads(resp.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())
            code, d = call("/api/recommend")
            self.assertEqual((code, d["code"], d["can_sync"]), (409, "no_library", True))
            self.assertEqual(call("/api/sync")[1]["state"], "idle")
            call("/api/sync", {})
            for _ in range(50):
                if call("/api/sync")[1]["state"] == "done":
                    break
                _t.sleep(0.05)
            self.assertEqual(call("/api/sync")[1]["state"], "done")
            self.assertEqual(call("/api/recommend")[0], 200, "con la biblioteca recién leída ya recomienda")
            self.assertEqual(call("/api/window/show", {})[0], 200)
            self.assertEqual(shown, [1])
        finally:
            httpd.shutdown(); httpd.server_close(); tmp.cleanup()


class TestClock(unittest.TestCase):
    def test_clock_context(self):
        import time as _t
        from service import clock_context
        def at(wday_offset, hour):
            base = _t.mktime((2026, 11, 23 + wday_offset, hour, 30, 0, 0, 0, -1))   # 23/11/2026 = lunes
            return clock_context(base)
        late = at(0, 3)
        self.assertTrue(late.implicit)
        self.assertLess(late.energy, 0.5)
        self.assertEqual(at(5, 15).minutes, 180, "sábado por la tarde: algo largo")
        self.assertIsNone(at(0, 20), "a las 20 h de un lunes la hora no dice nada")


if __name__ == "__main__":
    unittest.main()
