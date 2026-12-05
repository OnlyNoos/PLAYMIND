"""
Pruebas del spike con una instalación de Steam SIMULADA (no toca tu Steam real).
Ejecutar desde spike/:  python -m unittest discover -s tests -v
"""
import io
import json
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "prototype"))

import spike  # noqa: E402
import steam_local  # noqa: E402

ACCOUNT = 12345678
SID64 = str(ACCOUNT + steam_local.STEAMID64_BASE)
NOW = int(time.time())


def build_fake_steam(root: Path, lib2: Path):
    (root / "config").mkdir(parents=True)
    (root / "steamapps").mkdir()
    (lib2 / "steamapps").mkdir(parents=True)
    p = str(lib2).replace("\\", "\\\\")
    (root / "config" / "libraryfolders.vdf").write_text(f'''"libraryfolders"
{{
	"0"
	{{
		"path"		"{str(root).replace(chr(92), chr(92) * 2)}"
		"apps" {{ "620" "1" }}
	}}
	"1"
	{{
		"path"		"{p}"
	}}
}}''', encoding="utf-8")

    def manifest(lib, appid, name, size=1000, lastplayed=None):
        lp = f'\n\t"LastPlayed"\t\t"{lastplayed}"' if lastplayed else ""
        (lib / "steamapps" / f"appmanifest_{appid}.acf").write_text(f'''"AppState"
{{
	"appid"		"{appid}"
	"name"		"{name}"
	"SizeOnDisk"		"{size}"
	"installdir"		"{name}"{lp}
}}''', encoding="utf-8")
    manifest(root, 620, "Portal 2", lastplayed=NOW - 3 * 86400)
    manifest(root, 228980, "Steamworks Common Redistributables")
    manifest(lib2, 1145360, "Hades")
    manifest(lib2, 999001, "Some Game Soundtrack")
    (root / "config" / "loginusers.vdf").write_text(f'''"users"
{{
	"{SID64}"
	{{
		"AccountName"		"noos"
		"PersonaName"		"Noos \\"El Cuervo\\""
		"MostRecent"		"1"
		"Timestamp"		"{NOW}"
	}}
}}''', encoding="utf-8")
    cfg = root / "userdata" / str(ACCOUNT) / "config"
    cfg.mkdir(parents=True)
    (cfg / "localconfig.vdf").write_text(f'''"UserLocalConfigStore"
{{
	"Software"
	{{
		"Valve"
		{{
			"Steam"
			{{
				"apps"
				{{
					"620" {{ "LastPlayed" "{NOW - 3 * 86400}" "Playtime" "840" }}
					"1145360" {{ "LastPlayed" "{NOW - 86400}" "Playtime" "3600" "Playtime2wks" "240" }}
					"292030" {{ "LastPlayed" "{NOW - 400 * 86400}" "Playtime" "6000" }}
					"440" {{ "cloud" {{ "last_sync_state" "synchronized" }} }}
				}}
			}}
		}}
	}}
}}''', encoding="utf-8")
    remote = root / "userdata" / str(ACCOUNT) / "7" / "remote"
    remote.mkdir(parents=True)
    (remote / "sharedconfig.vdf").write_text('''"UserRoamingConfigStore"
{ "Software" { "Valve" { "Steam" { "apps" {
	"620" { "tags" { "0" "favorite" "1" "Puzles" } }
	"440" { "Hidden" "1" }
} } } } }''', encoding="utf-8")
    cs = cfg / "cloudstorage"
    cs.mkdir()
    coll = {"id": "favorite", "name": "Favoritos", "added": [292030], "removed": []}
    (cs / "cloud-storage-namespace-1.json").write_text(json.dumps([
        ["user-collections.favorite", {"key": "user-collections.favorite", "timestamp": NOW,
                                       "value": json.dumps(coll), "is_deleted": False}],
    ]), encoding="utf-8")


class TestVdf(unittest.TestCase):
    def test_parse_nested_escapes_comments(self):
        txt = '// comentario\n"a" { "b" "x \\"y\\" z" "C" { "d" "1" } }'
        d = steam_local.parse_vdf(txt)
        self.assertEqual(d["a"]["b"], 'x "y" z')
        self.assertEqual(steam_local.ci_get(d, "A", "c", "D"), "1")


class TestStoreParsing(unittest.TestCase):
    def test_reviews_from_store_page(self):
        import steam_store
        html = ('<a data-tooltip-html="98% of the 1,552 user reviews in the last 30 days are positive.">'
                '<a data-tooltip-html="98% of the 175,214 user reviews in your language are positive">')
        r = steam_store.parse_store_reviews(html)
        self.assertEqual(r["total"], 175214)
        self.assertIsNone(steam_store.parse_store_reviews("<html></html>"))

    def test_software_detected_by_tags(self):
        """Hallazgo real: Wallpaper Engine y Bongo Cat figuran como «game» en Steam."""
        app = steam_local.LocalApp(431960, "Wallpaper Engine")
        typ, src = spike.classify(app, {"success": True, "type": "game"}, ["Utilities", "Design & Illustration", "Casual"])
        self.assertEqual((typ, src), ("software", "etiquetas"))


class TestScanAndSpike(unittest.TestCase):
    def test_partial_sync_preserves_store_data_without_restoring_old_personal_fields(self):
        from spike import preserve_store_metadata
        current = {"tags": [], "tag_source": "ninguna", "type": "unknown", "type_source": "sin_nombre",
                   "metadata": "pendiente", "descriptors": [], "reviews_total": 0, "reviews_pos": 0,
                   "similar": [], "images": {}, "hours": 42, "favorite": False, "collections": ["Nueva"]}
        previous = {"tags": ["Strategy"], "tag_source": "store_tags", "type": "game", "type_source": "appdetails",
                    "metadata": "ok", "descriptors": [2], "reviews_total": 100, "reviews_pos": 91,
                    "similar": [88], "images": {"header": "store.jpg"}, "hours": 9, "favorite": True,
                    "collections": ["Antigua"]}
        preserve_store_metadata(current, previous)
        self.assertEqual((current["tags"], current["similar"], current["type"]), (["Strategy"], [88], "game"))
        self.assertEqual((current["hours"], current["favorite"], current["collections"]), (42, False, ["Nueva"]))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.steam, self.lib2 = base / "Steam", base / "Biblioteca2"
        build_fake_steam(self.steam, self.lib2)
        # Aislar del PC real: los conectores de otras plataformas miran carpetas vacías
        import launchers
        self._old = (launchers.PD, launchers.LAD, launchers.AD)
        for d in ("pd", "lad", "ad"):
            (base / d).mkdir()
        launchers.PD, launchers.LAD, launchers.AD = str(base / "pd"), str(base / "lad"), str(base / "ad")

    def tearDown(self):
        import launchers
        launchers.PD, launchers.LAD, launchers.AD = self._old
        self.tmp.cleanup()

    def test_local_scan(self):
        s = steam_local.scan(self.steam)
        self.assertEqual(s.account_id, ACCOUNT)
        self.assertEqual(s.persona, 'Noos "El Cuervo"')
        self.assertNotIn(228980, s.apps, "redistribuibles fuera")
        self.assertTrue(s.apps[1145360].installed)
        self.assertEqual(s.apps[1145360].minutes, 3600)
        self.assertEqual(s.apps[1145360].minutes_2wks, 240)
        self.assertIsNone(s.apps[292030].installed, "no instalado aún desconocido antes de consolidar")
        self.assertTrue(s.apps[620].favorite)
        self.assertIn("Puzles", s.apps[620].collections)
        self.assertTrue(s.apps[292030].favorite, "favorito desde cloud-storage")
        self.assertTrue(s.apps[440].hidden)
        self.assertIsNone(s.apps[440].minutes, "sin Playtime = desconocido, no cero")

    def test_spike_offline_produces_library_and_report(self):
        out = Path(self.tmp.name) / "out"
        with redirect_stdout(io.StringIO()):
            spike.main(["--steam", str(self.steam), "--offline", "--out", str(out)])
        lib = json.loads((out / "library.json").read_text(encoding="utf-8"))
        by = {g["appid"]: g for g in lib["games"]}
        self.assertEqual(by[1145360]["hours"], 60.0)
        self.assertEqual(by[1145360]["hours_2wks"], 4.0)
        self.assertFalse(by[292030]["installed"], "con manifiestos leídos, lo ausente = no instalado")
        self.assertEqual(by[999001]["type"], "tool", "banda sonora detectada por nombre")
        self.assertAlmostEqual(by[292030]["last_played_days"], 400, delta=1)
        self.assertEqual(by[440]["hours"], 0.0, "localconfig leído y sin Playtime → 0 h inferido")
        self.assertEqual(by[440]["hours_source"], "inferido_sin_registro")
        self.assertTrue((out / "report.md").exists())
        report = (out / "report.md").read_text(encoding="utf-8")
        self.assertIn("Instaladas", report)

    def test_cli_runs_on_spike_output(self):
        out = Path(self.tmp.name) / "out"
        with redirect_stdout(io.StringIO()):
            spike.main(["--steam", str(self.steam), "--offline", "--out", str(out)])
        import cli
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(["--library", str(out / "library.json")])
        text = buf.getvalue()
        self.assertIn("Continuar con Hades", text, "4 h en dos semanas → Continuar")
        self.assertNotIn("Soundtrack", text)
        self.assertNotIn("App 440", text, "oculto en Steam")
        with redirect_stdout(io.StringIO()):
            cli.main(["--library", str(out / "library.json"), "hoyno", "portal"])
        st = json.loads((out / "state.json").read_text(encoding="utf-8"))
        self.assertIn("620", st["skip_today"])


if __name__ == "__main__":
    unittest.main()
