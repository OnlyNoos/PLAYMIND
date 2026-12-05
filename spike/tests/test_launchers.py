"""
Pruebas de los conectores multiplataforma con instalaciones SIMULADAS (GOG Galaxy, Riot, Epic).
Ejecutar desde spike/:  python -m unittest discover -s tests -v
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "prototype"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import launchers  # noqa: E402
import spike  # noqa: E402
from test_spike import build_fake_steam  # noqa: E402


def build_fake_galaxy(pd: Path):
    db = pd / "GOG.com" / "Galaxy" / "storage"
    db.mkdir(parents=True)
    con = sqlite3.connect(db / "galaxy-2.0.db")
    con.executescript("""
    create table GamePieceTypes(id integer, type text);
    create table GamePieces(releaseKey text, gamePieceTypeId integer, userId integer, value text, languageId integer);
    create table LibraryReleases(id integer, userId integer, releaseKey text);
    create table ReleaseProperties(releaseKey text, isDlc integer, isVisibleInLibrary integer, gameId text);
    create table GameTimes(userId integer, releaseKey text, minutesInGame integer);
    create table LastPlayedDates(userId integer, gameReleaseKey text, lastPlayedDate text);
    insert into GamePieceTypes values (1236,'meta'),(1244,'title'),(1016,'originalImages'),(1013,'allGameReleases');
    """)
    games = [
        # Portal 2 también en Epic: debe fusionarse con el de Steam por referencia cruzada
        ("epic_aaa", "Portal 2", ["Puzzle"], ["Science fiction"], ["steam_620", "epic_aaa"], 0, 1, "g1", 30, None),
        # Exclusivo de Epic sin Steam: juego propio con id sintético e imágenes de Galaxy
        ("epic_bbb", "Alan Wake 2", ["Adventure"], ["Horror", "Thriller"], ["epic_bbb"], 0, 1, "g2", 0, None),
        # El mismo juego en GOG (mismo gameId que el anterior): una sola entrada con dos fuentes
        ("gog_123", "Alan Wake 2", ["Adventure"], ["Horror"], ["gog_123"], 0, 1, "g2", 125, "2026-11-20 20:00:00"),
        # DLC: fuera
        ("gog_999", "Alternative Look for Ciri", [], [], ["gog_999"], 1, 1, "g3", None, None),
        # Oculto en Galaxy
        ("uplay_ccc", "Tom Clancy's The Division", ["Shooter", "Role-playing (RPG)"], ["Open world"], ["uplay_ccc"], 0, 0, "g4", 600, None),
        # Juego de Steam que Galaxy conoce pero que no está en la config local
        ("steam_4000", "Garry's Mod", ["Simulator"], ["Sandbox"], ["steam_4000"], 0, 1, "g5", 3000, None),
    ]
    for i, (rk, title, genres, themes, rels, dlc, vis, gid, mins, last) in enumerate(games):
        con.execute("insert into LibraryReleases values (?,?,?)", (i, 1, rk))
        con.execute("insert into GamePieces values (?,?,?,?,?)", (rk, 1244, 1, json.dumps({"title": title}), 0))
        con.execute("insert into GamePieces values (?,?,?,?,?)", (rk, 1236, 1, json.dumps({"genres": genres, "themes": themes}), 0))
        con.execute("insert into GamePieces values (?,?,?,?,?)", (rk, 1013, 1, json.dumps({"releases": rels}), 0))
        con.execute("insert into GamePieces values (?,?,?,?,?)", (rk, 1016, 1, json.dumps(
            {"background": f"https://images.gog.com/{rk}_bg.webp", "verticalCover": f"https://images.gog.com/{rk}_v.webp"}), 0))
        con.execute("insert into ReleaseProperties values (?,?,?,?)", (rk, dlc, vis, gid))
        if mins is not None:
            con.execute("insert into GameTimes values (?,?,?)", (1, rk, mins))
        if last:
            con.execute("insert into LastPlayedDates values (?,?,?)", (1, rk, last))
    con.commit(); con.close()


def build_fake_riot(pd: Path, install: Path):
    meta = pd / "Riot Games" / "Metadata" / "league_of_legends.live"
    meta.mkdir(parents=True)
    install.mkdir(parents=True)
    (meta / "league_of_legends.live.product_settings.yaml").write_text(
        f'product_install_full_path: "{install.as_posix()}"\nshortcut_name: "League of Legends.lnk"\n', encoding="utf-8")
    (pd / "Riot Games" / "RiotClientInstalls.json").write_text(json.dumps({"rc_default": "C:/Riot/RiotClientServices.exe"}))
    pbe = pd / "Riot Games" / "Metadata" / "league_of_legends.pbe"
    pbe.mkdir()
    (pbe / "league_of_legends.pbe.product_settings.yaml").write_text('product_install_full_path: "X:/nope"\n')


def build_fake_epic(pd: Path):
    man = pd / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    man.mkdir(parents=True)
    (man / "a.item").write_text(json.dumps({"DisplayName": "Unreal Engine", "AppName": "UE_5", "AppCategories": ["engines"]}))
    (man / "b.item").write_text(json.dumps({"DisplayName": "Alan Wake 2", "AppName": "Dill", "CatalogItemId": "bbb",
                                            "AppCategories": ["public", "games", "applications"]}))


class TestConnectors(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.pd = base / "ProgramData"
        build_fake_galaxy(self.pd)
        build_fake_riot(self.pd, base / "Riot Games" / "League of Legends")
        build_fake_epic(self.pd)
        self.old = (launchers.PD, launchers.LAD)
        launchers.PD = str(self.pd)
        (base / "emptylad").mkdir()
        launchers.LAD = str(base / "emptylad")

    def tearDown(self):
        launchers.PD, launchers.LAD = self.old
        self.tmp.cleanup()

    def test_norm_title(self):
        self.assertEqual(launchers.norm_title("The Witcher® 3: Wild Hunt – Game of the Year Edition"), "the witcher 3 wild hunt")
        self.assertEqual(launchers.norm_title("DARK SOULS™ III"), "dark souls iii")

    def test_galaxy_reader(self):
        entries, rep = launchers.galaxy()
        self.assertTrue(rep["found"])
        by = {e.platform + "_" + e.key: e for e in entries}
        self.assertEqual(by["epic_aaa"].steam_appid, 620)
        self.assertIn("Puzzle", by["epic_aaa"].tags)
        self.assertTrue(by["gog_999"].is_dlc)
        self.assertTrue(by["uplay_ccc"].hidden)
        self.assertEqual(by["gog_123"].minutes, 125)
        self.assertTrue(by["gog_123"].launch["value"].startswith("goggalaxy://"))

    def test_epic_and_riot(self):
        self.assertEqual([e.name for e in launchers.epic()], ["Alan Wake 2"], "motores y plugins fuera")
        riot = launchers.riot()
        self.assertEqual([(e.name, e.installed) for e in riot], [("League of Legends", True)], "PBE fuera")
        self.assertIn("MOBA", riot[0].tags)

    def test_riot_activity_from_logs(self):
        """Riot no guarda horas: se reconstruyen de las carpetas de partida (LoL vs TFT) y del log de Valorant."""
        import time as _t
        base = Path(self.tmp.name)
        league = base / "Riot Games" / "League of Legends"
        now = _t.time()
        def match(ts, mins, tft):
            name = _t.strftime("%Y-%m-%dT%H-%M-%S", _t.localtime(ts))
            d = league / "Logs" / "GameLogs" / name
            d.mkdir(parents=True)
            f = d / f"{name}_r3dlog.txt"
            f.write_text("Initialized companion for player X: PetTFTAvatar" if tft else
                         "Failed to initialize companion: Companion is disabled for non TFT gamemodes")
            os.utime(f, (ts + mins * 60, ts + mins * 60))
        match(now - 3 * 86400, 30, False)
        match(now - 2 * 86400, 40, False)
        match(now - 40 * 86400, 25, True)
        lad = base / "LocalAppData"
        v = lad / "VALORANT" / "Saved" / "Logs"; v.mkdir(parents=True)
        (v / "ShooterGame.log").write_text("x"); os.utime(v / "ShooterGame.log", (now - 100 * 86400,) * 2)
        client = base / "RiotClientServices.exe"; client.write_text("")
        (self.pd / "Riot Games" / "RiotClientInstalls.json").write_text(json.dumps({"rc_default": str(client)}))
        launchers.LAD = str(lad)
        by = {e.key: e for e in launchers.riot(now=now)}
        lol, tft, val = by["league_of_legends"], by["teamfighttactics"], by["valorant"]
        self.assertEqual((lol.minutes, lol.minutes_2wks), (70, 70))
        self.assertTrue(lol.minutes_is_lower_bound)
        self.assertEqual((tft.minutes, tft.minutes_2wks), (25, 0))
        self.assertAlmostEqual((now - val.last_played) / 86400, 100, delta=0.1)
        self.assertFalse(val.installed)
        self.assertTrue(by["bacon"].free_catalog, "con Riot Client, los gratuitos que no has abierto entran sin instalar")
        self.assertEqual(lol.launch["args"][1], "--launch-product=league_of_legends")

    def test_spike_merges_platforms(self):
        steam, lib2, out = Path(self.tmp.name) / "Steam", Path(self.tmp.name) / "L2", Path(self.tmp.name) / "out"
        build_fake_steam(steam, lib2)
        with redirect_stdout(io.StringIO()):
            spike.main(["--steam", str(steam), "--offline", "--out", str(out)])
        lib = json.loads((out / "library.json").read_text(encoding="utf-8"))
        games = lib["games"]
        portal = next(g for g in games if g["appid"] == 620)
        self.assertEqual(portal["platforms"], ["steam", "epic"], "Portal 2 fusionado: una entrada, dos fuentes")
        aw = [g for g in games if g["name"] == "Alan Wake 2"]
        self.assertEqual(len(aw), 1, "mismo juego en Epic y GOG = uno")
        self.assertEqual(aw[0]["platforms"], ["epic", "gog"])
        self.assertTrue(aw[0]["installed"], "instalado vía Epic")
        self.assertEqual(aw[0]["hours"], round(125 / 60, 2))
        self.assertGreaterEqual(aw[0]["appid"], spike.SYNTH_BASE)
        self.assertTrue(aw[0]["images"]["header"].startswith("https://images.gog.com/"))
        self.assertFalse(any(g["name"].startswith("Alternative Look") for g in games), "DLC fuera")
        div = next(g for g in games if "Division" in g["name"])
        self.assertTrue(div["hidden"])
        gmod = next(g for g in games if g["appid"] == 4000)
        self.assertEqual(gmod["platforms"], ["steam"], "propiedad de Steam conocida por Galaxy")
        self.assertEqual(gmod["hours"], 50.0)
        lol = next(g for g in games if g["name"] == "League of Legends")
        self.assertEqual(lol["platforms"], ["riot"])
        self.assertIsNone(lol["hours"], "Riot no da horas: desconocido, no cero")
        report = (out / "report.md").read_text(encoding="utf-8")
        self.assertIn("Otras plataformas", report)


if __name__ == "__main__":
    unittest.main()
