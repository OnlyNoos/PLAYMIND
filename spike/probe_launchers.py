"""Diagnóstico (solo lectura) de los datos de otros launchers. Trabaja sobre COPIAS temporales.
    python probe_launchers.py
"""
import glob
import json
import os
import shutil
import sqlite3
import tempfile
from collections import Counter

PD = os.environ.get("PROGRAMDATA", r"C:\ProgramData")


def galaxy():
    src = os.path.join(PD, "GOG.com", "Galaxy", "storage", "galaxy-2.0.db")
    if not os.path.exists(src):
        print("galaxy: no"); return
    tmp = os.path.join(tempfile.mkdtemp(), "g.db")
    shutil.copy2(src, tmp)
    con = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
    tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
    print("galaxy tables:", len(tables))
    for t in ("LibraryReleases", "GamePieces", "GamePieceTypes", "GameTimes", "LastPlayedDates", "InstalledExternalProducts",
              "InstalledProducts", "ProductPurchaseDates", "ReleaseProperties", "Products", "ExternalLibraryProducts"):
        if t in tables:
            cols = [c[1] for c in con.execute(f"pragma table_info({t})")]
            n = con.execute(f"select count(*) from {t}").fetchone()[0]
            print(f"  {t}: {n} filas, columnas {cols}")
    if "LibraryReleases" in tables:
        keys = [r[0] for r in con.execute("select releaseKey from LibraryReleases")]
        print("  plataformas en LibraryReleases:", Counter(k.split("_")[0] for k in keys).most_common())
    if "GamePieceTypes" in tables:
        print("  tipos de pieza:", [r for r in con.execute("select id, type from GamePieceTypes")][:40])
    if "GamePieces" in tables:
        for r in con.execute("select releaseKey, gamePieceTypeId, substr(value,1,120) from GamePieces limit 6"):
            print("   ", r)
    if "GameTimes" in tables:
        print("  GameTimes ejemplo:", con.execute("select * from GameTimes limit 3").fetchall())
    if "LastPlayedDates" in tables:
        print("  LastPlayed ejemplo:", con.execute("select * from LastPlayedDates limit 3").fetchall())
    con.close()


def epic():
    items = glob.glob(os.path.join(PD, "Epic", "EpicGamesLauncher", "Data", "Manifests", "*.item"))
    for it in items[:8]:
        d = json.load(open(it, encoding="utf-8"))
        print("epic:", d.get("DisplayName"), "|", d.get("AppName"), "|", d.get("CatalogNamespace"), "|", d.get("bIsApplication"),
              "|", d.get("AppCategories"))


def riot():
    p = os.path.join(PD, "Riot Games", "Metadata")
    print("riot metadata:", [os.path.basename(x) for x in glob.glob(os.path.join(p, "*"))][:10])


def bnet():
    p = os.path.join(PD, "Battle.net", "Agent")
    print("bnet agent:", os.listdir(p)[:15] if os.path.isdir(p) else None)


def xbox():
    for drive in "CDEFG":
        root = f"{drive}:\\XboxGames"
        if os.path.isdir(root):
            for g in os.listdir(root):
                cfg = os.path.join(root, g, "Content", "MicrosoftGame.config")
                print("xbox:", g, os.path.exists(cfg))


def reg():
    try:
        import winreg
    except ImportError:
        return
    for name, path in (("ubisoft", r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"),
                       ("gog", r"SOFTWARE\WOW6432Node\GOG.com\Games")):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
                n = winreg.QueryInfoKey(k)[0]
                subs = [winreg.EnumKey(k, i) for i in range(n)]
                print(name, "reg:", subs[:10])
                for s in subs[:3]:
                    with winreg.OpenKey(k, s) as sk:
                        vals = {winreg.EnumValue(sk, i)[0]: str(winreg.EnumValue(sk, i)[1])[:60] for i in range(winreg.QueryInfoKey(sk)[1])}
                        print("   ", s, {kk: vals[kk] for kk in list(vals)[:8]})
        except OSError as e:
            print(name, "reg error", e)


for f in (galaxy, epic, riot, bnet, xbox, reg):
    try:
        f()
    except Exception as e:  # diagnóstico: seguir con el resto
        print(f.__name__, "ERROR", type(e).__name__, e)
