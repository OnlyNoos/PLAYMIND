"""
Exporta casos de prueba (entrada + salida esperada) a fixtures/*.json para la implementación en Rust.
La versión Rust debe reproducir exactamente estas salidas (ids, huecos y puntuaciones a 6 decimales).

    python export_fixtures.py
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import DEFAULTS, Context, load_tag_map, recommend  # noqa: E402
from synthetic import PERSONAS, Persona, make_catalog, simulate_history  # noqa: E402


def state_json(st):
    d = asdict(st)
    return {k: sorted(v) if isinstance(v, set) else v for k, v in d.items()}


def case(name, games, st, ctx=None):
    tm = load_tag_map()
    res = recommend(games, st, tm, ctx=ctx)
    return {
        "name": name,
        "input": {"games": [asdict(g) for g in games], "state": state_json(st),
                  "context": asdict(ctx) if ctx else None},
        "expected": {
            "recs": [{"id": r.scored.game.id, "slot": r.slot, "label": r.label, "S": round(r.scored.S, 6),
                      "parts": {k: (None if v is None else round(v, 6)) for k, v in r.scored.parts.items()}}
                     for r in res.recs],
            "excluded": res.excluded,
            "continue": res.continue_game.id if res.continue_game else None,
        },
    }


def main():
    out = HERE / "fixtures"
    out.mkdir(exist_ok=True)
    tm = load_tag_map()
    cases = []
    for persona in PERSONAS:
        games = make_catalog(120, seed=len(persona), junk=3)
        p = Persona(persona, PERSONAS[persona], seed=1)
        st, _ = simulate_history(p, games, tm, seed=2)
        cases.append(case(f"persona_{persona}", games, st))
        if persona == "estratega":
            cases.append(case("mood_estratega_cansado", games, st, Context(energy=0.15, concentration=0.25, minutes=40)))
    for c in cases:
        (out / f"{c['name']}.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "engine_defaults.json").write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cases)} fixtures en {out}")


if __name__ == "__main__":
    main()
