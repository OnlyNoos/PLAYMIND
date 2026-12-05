"""Sonda: qué deja Riot en el disco y qué favoritos/colecciones hay. Solo lectura."""
import json, os, sqlite3, shutil, tempfile, glob, time
from pathlib import Path

PD = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
LAD = Path(os.environ.get("LOCALAPPDATA", ""))
print("== Riot metadata")
for p in glob.glob(str(PD / "Riot Games" / "Metadata" / "*" / "*.product_settings.yaml")):
    print(p)
    print("  ", Path(p).read_text(encoding="utf-8", errors="replace")[:400].replace("\n", " | "))
ins = PD / "Riot Games" / "RiotClientInstalls.json"
print("== RiotClientInstalls", ins.exists())
if ins.exists():
    print(ins.read_text(encoding="utf-8", errors="replace")[:800])
for cand in [r"C:\Riot Games", r"D:\Riot Games", r"E:\Riot Games"]:
    if os.path.isdir(cand):
        print("== dir", cand, os.listdir(cand))
        gl = Path(cand) / "League of Legends" / "Logs" / "GameLogs"
        if gl.exists():
            ds = sorted(os.listdir(gl))
            print("  LoL GameLogs:", len(ds), ds[:3], ds[-3:])
        lg = Path(cand) / "League of Legends" / "Logs" / "LeagueClient Logs"
        if lg.exists():
            fs = sorted(os.listdir(lg)); print("  LoL client logs:", len(fs), fs[-2:])
for sub in ["VALORANT\\Saved\\Logs", "Riot Games\\Riot Client\\Logs\\Riot Client Logs", "Riot Games\\Riot Client\\Data"]:
    d = LAD / sub
    if d.exists():
        fs = sorted(d.iterdir(), key=lambda f: f.stat().st_mtime)
        print("==", d, len(fs))
        for f in fs[-4:]:
            print("   ", f.name, time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)), f.stat().st_size)
print("== Galaxy tags")
db = PD / "GOG.com" / "Galaxy" / "storage" / "galaxy-2.0.db"
if db.exists():
    tmp = Path(tempfile.mkdtemp()) / "g.db"; shutil.copy2(db, tmp)
    c = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
    tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
    print([t for t in tabs if "Tag" in t or "Fav" in t or "Hidden" in t or "Riot" in t])
    for t in ("UserReleaseTags", "ReleaseProperties"):
        if t in tabs:
            print(t, [r[1] for r in c.execute(f"pragma table_info({t})")])
    if "UserReleaseTags" in tabs:
        print(c.execute("select tag, count(*) from UserReleaseTags group by tag").fetchall()[:30])
    print("riot releases:", c.execute("select releaseKey from LibraryReleases where releaseKey like 'riot%' or releaseKey like 'generic%' limit 20").fetchall())
    print("platforms:", c.execute("select substr(releaseKey,1,instr(releaseKey,'_')-1) p, count(*) from LibraryReleases group by p").fetchall())
lib = Path(__file__).parent / "out" / "library.json"
if lib.exists():
    d = json.loads(lib.read_text(encoding="utf-8"))
    favs = [g for g in d["games"] if g.get("favorite")]
    print("== favoritos", len(favs))
    for g in sorted(favs, key=lambda g: -(g.get("hours") or 0)):
        print("  ", round(g.get("hours") or 0, 1), g.get("name"), (g.get("tags") or [])[:4])
    print("== riot en library:", [(g["name"], g.get("tags", [])[:3], g.get("hours")) for g in d["games"] if "riot" in (g.get("platforms") or [])])
    print("keys:", list(d["games"][0].keys()))
    cols = d.get("collections")
    print("collections:", cols if cols is None else list(cols)[:20])
