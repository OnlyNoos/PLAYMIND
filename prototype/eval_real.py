"""Evalúa el motor con TU biblioteca real (salida del spike). Solo lectura: no toca el estado guardado.
Uso: python eval_real.py"""
import copy
import json
import sys
import time

from engine import Context, prepare, recommend, roulette
from service import DEFAULT_LIB, Playmind, clock_context
from library_io import load_state, to_user_state

sys.stdout.reconfigure(encoding="utf-8")
svc = Playmind()
games = svc.games()
data = load_state(svc.state_path)
st = to_user_state(data, svc.lib)
raw = json.loads(DEFAULT_LIB.read_text(encoding="utf-8"))["games"]

print("== Riot")
for g in raw:
    if "riot" in (g.get("platforms") or []):
        print(f"  {g['name']:<22} horas≥{g['hours']}  2 sem={g['hours_2wks']}  última={g['last_played_days']} d  "
              f"instalado={g['installed']}  catálogo_gratis={g.get('free_catalog')}")

sig = prepare(games, st, svc.tm)
seeds = sum(1 for g in games if g.similar)
hits = {k: v for k, v in sig.collab.items() if v[0] > 0}
print(f"\n== Intuición colectiva: {seeds} semillas con «Más como este», {len(hits)} juegos de tu biblioteca relacionados")
by = {g.id: g for g in games}
for gid, (r, best) in sorted(hits.items(), key=lambda kv: -kv[1][0])[:15]:
    g = by[gid]
    print(f"  {r:5.2f}  {g.name:<45} ← {best[0].name}  ({g.hours} h)")
fav = [g.name for g in games if st.opinions.get(g.id) in ("favorite", "favorite_wish")]
print(f"\n== Alta baraja: {len(fav)} favoritos")
print("== Momento:", sig.momentum[1].name if sig.momentum else "—")
print("== Corazonadas (etiquetas):", svc._hunches(games, sig))

def show(title, res):
    print(f"\n== {title}")
    if res.continue_game:
        print(f"  ▶ Continuar con {res.continue_game.name}")
    for r in res.recs:
        p = r.scored.parts
        k = "—" if p.get("K") is None else f"{p['K']:.2f}"
        print(f"  [{r.slot:<14}] {r.scored.game.name:<42} {r.label:<22} S={r.scored.S:4.0f} A={p['A']:.2f} K={k}")
        for x in r.reasons + r.now:
            print(f"      · {x}")

show("Decidir (ahora, " + time.strftime("%H:%M") + ")", recommend(copy.deepcopy(games), copy.deepcopy(st), svc.tm,
                                                                  ctx=clock_context()))
show("Decidir de madrugada (3:00)", recommend(copy.deepcopy(games), copy.deepcopy(st), svc.tm,
                                              ctx=clock_context(time.mktime((2026, 11, 24, 3, 0, 0, 0, 0, -1)))))
show("Ruleta (8)", roulette(copy.deepcopy(games), copy.deepcopy(st), svc.tm, n=8))
