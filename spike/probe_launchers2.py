"""Diagnóstico 2 (solo lectura, sobre copias): campos concretos de GOG Galaxy, Battle.net y Riot."""
import glob
import json
import os
import shutil
import sqlite3
import tempfile

PD = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
src = os.path.join(PD, "GOG.com", "Galaxy", "storage", "galaxy-2.0.db")
tmp = os.path.join(tempfile.mkdtemp(), "g.db")
shutil.copy2(src, tmp)
con = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
types = dict((t, i) for i, t in con.execute("select id, type from GamePieceTypes"))
for plat in ("epic", "uplay", "gog", "steam"):
    key = con.execute("select releaseKey from LibraryReleases where releaseKey like ? limit 1", (plat + "_%",)).fetchone()[0]
    print("=" * 20, key)
    for t in ("title", "originalTitle", "meta", "originalMeta", "originalImages", "reviewScore", "storeTags", "allGameReleases"):
        r = con.execute("select value from GamePieces where releaseKey=? and gamePieceTypeId=?", (key, types[t])).fetchone()
        print(f"  {t}: {(r[0][:260] if r else None)}")
    print("  ReleaseProperties:", con.execute("select * from ReleaseProperties where releaseKey=?", (key,)).fetchall())
print("dlc visibles:", con.execute("select count(*) from ReleaseProperties where isDlc=1").fetchone(),
      "ocultos:", con.execute("select count(*) from ReleaseProperties where isVisibleInLibrary=0").fetchone())
print("piezas storeTags con datos por plataforma:")
for plat in ("epic", "uplay", "gog", "steam"):
    n = con.execute("select count(distinct releaseKey) from GamePieces where gamePieceTypeId=? and releaseKey like ? and value like '%name%'",
                    (types["storeTags"], plat + "_%")).fetchone()[0]
    m = con.execute("select count(distinct releaseKey) from GamePieces where gamePieceTypeId=? and releaseKey like ?",
                    (types["meta"], plat + "_%")).fetchone()[0]
    print(f"  {plat}: storeTags={n} meta={m}")
print("userIds:", con.execute("select distinct userId from LibraryReleases").fetchall())
con.close()

agg = os.path.join(PD, "Battle.net", "Agent", "aggregate.json")
if os.path.exists(agg):
    d = json.load(open(agg, encoding="utf-8", errors="replace"))
    print("bnet aggregate keys:", list(d)[:10])
    print("bnet aggregate sample:", json.dumps(d)[:600])
pdb = os.path.join(PD, "Battle.net", "Agent", "product.db")
if os.path.exists(pdb):
    raw = open(pdb, "rb").read()
    import re
    print("bnet product.db strings:", sorted(set(s.decode() for s in re.findall(rb"[a-z0-9_]{3,20}", raw[:20000])))[:60])
for y in glob.glob(os.path.join(PD, "Riot Games", "Metadata", "*", "*.product_settings.yaml"))[:6]:
    txt = open(y, encoding="utf-8", errors="replace").read()
    print("riot", os.path.basename(y), [l for l in txt.splitlines() if "product_install_full_path" in l or "shortcut_name" in l][:2])
