"""Auditoría de repetición: simula varios días de uso con TU biblioteca sobre una copia del estado.
Mide cuántos juegos distintos ves y cuáles se repiten. No toca tu estado real.
Uso: python audit_repeat.py [carpeta_de_datos]"""
import collections
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import library_io
import service

sys.stdout.reconfigure(encoding="utf-8")
src = Path(sys.argv[1] if len(sys.argv) > 1 else Path(os.environ["LOCALAPPDATA"]) / "PLAYMIND")
tmp = Path(tempfile.mkdtemp())
shutil.copy2(src / "library.json", tmp / "library.json")
if (src / "state.json").exists():
    shutil.copy2(src / "state.json", tmp / "state.json")

clock = [time.time()]
real_time = time.time
time.time = lambda: clock[0]            # reloj simulado para todo el proceso

svc = service.Playmind(tmp / "library.json")
names = {g.id: g.name for g in svc.games()}


def advance(h):
    clock[0] += h * 3600


deals, wheels = [], []
# 5 días; cada día: abre por la tarde, mira la mano, cambia el filtro de tiempo (reparto rápido) y pide «otra» una vez
for day in range(5):
    advance(24 if day else 0)
    r = svc.recommend("new"); deals.append([x["id"] for x in r["recs"]])
    advance(10 / 3600)                                   # 10 s después: toca «Una hora»
    r = svc.recommend("new", {"minutos": 60}); deals.append([x["id"] for x in r["recs"]])
    advance(2 / 60)
    r = svc.recommend("reroll"); deals.append([x["id"] for x in r["recs"]])
    advance(3)
    for _ in range(2):                                   # dos visitas a la ruleta
        w = svc.roulette(8); wheels.append([x["id"] for x in w["items"]])
        advance(0.5)

time.time = real_time
allseen = [g for d in deals for g in d]
c = collections.Counter(allseen)
print(f"MANOS: {len(deals)} manos, {len(allseen)} cartas, {len(c)} juegos distintos")
for gid, k in c.most_common(8):
    print(f"   {k:2d}×  {names[gid]}")
cw = collections.Counter(g for w in wheels for g in w)
print(f"RULETA: {len(wheels)} ruletas, {sum(cw.values())} casillas, {len(cw)} juegos distintos")
same = sum(1 for a, b in zip(wheels, wheels[1:]) if set(a) == set(b))
print(f"   ruletas idénticas a la anterior: {same}/{len(wheels) - 1}")
for gid, k in cw.most_common(5):
    print(f"   {k:2d}×  {names[gid]}")
