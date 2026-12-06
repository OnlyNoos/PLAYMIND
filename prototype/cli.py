"""
PLAYMIND — Línea de comandos del prototipo. Usa el motor con TU biblioteca real (salida del spike).

    python cli.py                         ¿A qué juego hoy? (tres recomendaciones)
    python cli.py otra                    otra tanda (excluye las anteriores durante 6 h)
    python cli.py mood --energia 2 --concentracion 3 --minutos 45
    python cli.py elegido "hades"         lo he elegido (se mide si lo juegas de verdad)
    python cli.py jugar "hades"           elegido + lo abre en Steam (o lo instala si no está)
    python cli.py hoyno 1145360           descartar: hoy no me apetece (no aprende nada)
    python cli.py nointeresa <juego>      descartar: no me interesa
    python cli.py yajugado <juego>        ya lo he jugado (sin opinión)
    python cli.py nomegusto <juego>       lo probé y no me gustó
    python cli.py megusta <juego>         me gusta (o «buena idea» si no lo has jugado)
    python cli.py favorito <juego>        marcar como favorito
    python cli.py terminado <juego>       lo he completado
    python cli.py guardar | bloquear | nuncamas | rejugar <juego>
    python cli.py preferencia gestion love      (love | like | dislike | hate | quitar)
    python cli.py regla "Turn-Based" never      (avoid | never | quitar)
    python cli.py instalados on|off       solo recomendar juegos instalados
    python cli.py onboarding              marca favoritos y no deseados entre tus más jugados
    python cli.py perfil                  qué ha aprendido el motor de ti
    python cli.py buscar <texto>          buscar un juego
    python cli.py diagnostico             ¿acierta? resultado de tus elecciones (Δ horas a 7 días)

<juego> puede ser el appid o parte del nombre.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import (DIM_LABEL, DIMS, Context, build_features, build_profile,  # noqa: E402
                    choice_outcome, load_tag_map, q_ignore_of, recommend)
from library_io import load_library, load_state, mark_completed, save_state, to_user_state  # noqa: E402
from i18n import detect_language, system_language, tr, using

DEFAULT_LIB = HERE.parent / "spike" / "out" / "library.json"
SLOT = {"afinidad": "PRINCIPAL", "alternativa": "ALTERNATIVA", "descubrimiento": "DESCUBRIMIENTO"}


def out(s=""):
    print(s)


def find_game(games, query):
    q = query.strip().lower()
    if q.isdigit():
        hit = [g for g in games if g.id == int(q)]
        if hit:
            return hit[0]
    exact = [g for g in games if g.name.lower() == q]
    if exact:
        return exact[0]
    part = sorted([g for g in games if q in g.name.lower() and g.type == "game"], key=lambda g: len(g.name))
    if not part:
        sys.exit(tr('No encuentro ningún juego que coincida con «{0}». Prueba: python cli.py buscar {1}', query, query))
    if len(part) > 1:
        out(tr('Varias coincidencias, uso «{0}». Otras: ', part[0].name) + ", ".join(f"{g.name} ({g.id})" for g in part[1:6]))
    return part[0]


def steam_url(g):
    return f"steam://rungameid/{g.id}" if g.installed else f"steam://install/{g.id}"


def show(res, games_by_id):
    if res.continue_game:
        g = res.continue_game
        out(tr('\n▶ Continuar con {0} — llevas {1:.1f} h estas dos semanas.', g.name, g.hours_2wks))
    if not res.recs:
        out("\n" + (res.notices[-1] if res.notices else tr('Sin recomendaciones.')))
        return
    out(tr('\n¿A qué jugamos hoy?\n'))
    for i, r in enumerate(res.recs, 1):
        g = r.scored.game
        hrs = tr('sin datos de horas') if g.hours is None else (tr('sin empezar') if g.hours == 0 else tr('{0:.1f} h jugadas', g.hours))
        inst = {True: tr('instalado'), False: tr('no instalado'), None: tr('instalación desconocida')}[g.installed]
        out(f"{i}. {g.name}   [{tr(SLOT[r.slot])} · {r.label}]")
        out(tr('   {0} · {1} · appid {2} · {3}: python cli.py jugar {4}', hrs, inst, g.id,
               tr('jugar' if g.installed else 'instalar'), g.id))
        for x in r.reasons:
            out(f"   ✓ {x}")
        for x in r.now:
            out(f"   → {x}")
        for x in r.warnings:
            out(f"   ! {x}")
        out()
    for n in res.notices:
        out(f"ℹ {n}")
    out(tr('Responde con: elegido · otra · hoyno · nointeresa · yajugado · nomegusto · megusta · guardar  + <juego>'))


def cmd_recommend(args, games, data, lib, tm, ctx=None):
    now = time.time()
    lg = data["last_generation"]
    if lg["ids"] and lg["chosen"] is None and now - lg["t"] > 60:
        data["shown"] += [[a, lg["t"], 1.0] for a in lg["ids"]]   # la tanda anterior no se eligió
        lg["ids"] = []
    st = to_user_state(data, lib)
    res = recommend(games, st, tm, ctx=ctx)
    show(res, {g.id: g for g in games})
    data["last_generation"] = {"t": now, "ids": [r.scored.game.id for r in res.recs], "chosen": None}


def main(argv=None):
    with using(detect_language(system_language())):
        return _parse_cli(argv)


def _parse_cli(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=tr('PLAYMIND (prototipo)'))
    ap.add_argument("cmd", nargs="?", default="recomendar")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--library", default=str(DEFAULT_LIB))
    ap.add_argument("--state", default=None)
    ap.add_argument("--lang", choices=["auto", "en", "es"])
    ap.add_argument("--energia", "--energy", type=float); ap.add_argument("--concentracion", "--focus", type=float)
    ap.add_argument("--minutos", "--minutes", type=int); ap.add_argument("--social", choices=["solo", "coop", "pvp"])
    ap.add_argument("--familiaridad", "--familiarity", choices=["conocido", "nuevo", "sorpresa", "known", "new", "surprise"])
    a = ap.parse_args(argv)

    lib = Path(a.library)
    state_path = Path(a.state) if a.state else lib.with_name("state.json")
    data = load_state(state_path)
    preference = a.lang or data.get("language", "auto")
    with using(preference if preference in ("en", "es") else detect_language(system_language())):
        return _run(a, lib, state_path, data)


def _run(a, lib, state_path, data):
    if not lib.exists():
        sys.exit(tr("No encuentro {0}. Ejecuta primero el lector de biblioteca desde la carpeta spike.", lib))
    tm = load_tag_map()
    games = load_library(lib)
    mark_completed(games, data)
    by_id = {g.id: g for g in games}
    cmd, rest = a.cmd.lower(), a.args
    cmd = COMMAND_ALIASES.get(cmd, cmd)
    now = time.time()

    def target():
        if not rest:
            lg = data["last_generation"]["ids"]
            sys.exit(tr('Indica el juego (appid o nombre).') + (tr(' Última tanda: {0}', lg) if lg else ""))
        return find_game(games, " ".join(rest))

    if cmd in ("recomendar", "r", "hoy"):
        cmd_recommend(a, games, data, lib, tm)
    elif cmd == "otra":
        if now - data["session"]["t"] > 6 * 3600:
            data["session"] = {"t": now, "excluded": []}
        data["session"]["excluded"] += data["last_generation"]["ids"]
        data["session"]["t"] = now
        cmd_recommend(a, games, data, lib, tm)
    elif cmd == "mood":
        fam = {"conocido": "known", "nuevo": "new", "sorpresa": "surprise"}.get(a.familiaridad, a.familiaridad)
        ctx = Context(energy=None if a.energia is None else a.energia / 10,
                      concentration=None if a.concentracion is None else a.concentracion / 10,
                      minutes=a.minutos, social=a.social, familiarity=fam)
        cmd_recommend(a, games, data, lib, tm, ctx)
    elif cmd in CLI_ACTIONS:
        g = target()
        from service import Playmind
        r = Playmind(lib, state_path).act(g.id, CLI_ACTIONS[cmd])
        out(f"{g.name}: {r['message']}")
        if cmd == 'jugar' and not r.get("opened"):
            out(tr('Abre manualmente: {0}', r['url']))
        return                                   # el servicio ya ha guardado el estado
    elif cmd == "preferencia":
        if len(rest) != 2 or rest[0] not in DIMS:
            sys.exit(tr('Uso: preferencia <dimensión> <love|like|dislike|hate|quitar>. Dimensiones: ') + ", ".join(DIMS))
        if rest[1] in ("quitar", "remove"):
            data["explicit_prefs"].pop(rest[0], None)
        else:
            data["explicit_prefs"][rest[0]] = rest[1]
        out(tr('Preferencia guardada.'))
    elif cmd == "regla":
        if len(rest) != 2:
            sys.exit(tr('Uso: regla "<etiqueta de Steam>" <avoid|never|quitar>'))
        if rest[1] in ("quitar", "remove"):
            data["tag_rules"].pop(rest[0], None)
        else:
            data["tag_rules"][rest[0]] = rest[1]
        out(tr('Regla guardada.'))
    elif cmd == "instalados":
        data["only_installed"] = bool(rest and rest[0].lower() in ("on", "si", "sí", "yes", "1"))
        out(tr('Solo instalados: {0}', tr('sí' if data['only_installed'] else 'no')))
    elif cmd == "buscar":
        q = " ".join(rest).lower()
        for g in sorted((g for g in games if q in g.name.lower()), key=lambda g: g.name)[:25]:
            out(f"{g.id:>8}  {g.name}  [{g.type}]  {'' if g.hours is None else f'{g.hours:.1f} h'}")
    elif cmd == "perfil":
        st = to_user_state(data, lib)
        feats = {g.id: build_features(g, tm) for g in games}
        prof = build_profile(games, feats, st, q_ignore=q_ignore_of(tm))
        out(tr('\nEvidencias usadas: {0} juegos ({1} con opinión tuya)\n', len(prof.evidence), sum((1 for e in prof.evidence.values() if e[2] == 'explicit'))))
        out(tr('Lo que más te gusta → lo que menos (confianza entre paréntesis):'))
        for i in sorted(range(len(DIMS)), key=lambda i: -prof.P[i]):
            bar = "█" * int(abs(prof.P[i]) * 20)
            sign = "+" if prof.P[i] >= 0 else "−"
            out(f"  {DIMS[i]:<15} {sign}{abs(prof.P[i]):.2f} {bar:<20} ({prof.conf[i]:.0%})")
        top = sorted(prof.Q.items(), key=lambda kv: -kv[1])
        if top:
            out(tr('\nEtiquetas que destacan: ') + ", ".join(t for t, q in top[:8] if q > 0.05))
            low = [t for t, q in top[::-1][:6] if q < -0.05]
            if low:
                out(tr('Etiquetas que te atraen menos: ') + ", ".join(low))
        weak = [tr(DIM_LABEL[DIMS[i]]) for i in range(len(DIMS)) if prof.conf[i] < 0.3]
        if weak:
            out(tr('\nTodavía sé poco sobre: ') + ", ".join(weak))
        sinmeta = sum(1 for g in games if g.type == "game" and feats[g.id].conf == 0)
        if sinmeta:
            out(tr('\n{0} juegos sin etiquetas (relanza el spike con --sample mayor para clasificarlos).', sinmeta))
    elif cmd == "onboarding":
        played = sorted((g for g in games if g.type == "game" and (g.hours or 0) >= 1), key=lambda g: -g.hours)[:25]
        if not played:
            sys.exit(tr('No hay juegos con horas registradas.'))
        out(tr('Tus juegos más jugados:'))
        for i, g in enumerate(played, 1):
            op = data["opinions"].get(str(g.id), "")
            out(f"  {i:>2}. {g.name} ({g.hours:.0f} h) {('· ' + op) if op else ''}")
        try:
            fav = input(tr('\nNúmeros de tus FAVORITOS (3-5, separados por espacios; Enter para saltar): ')).split()
            bad = input(tr('Números de los que NO te gustaron (1-3; Enter para saltar): ')).split()
        except EOFError:
            fav, bad = [], []
        for n in fav:
            if n.isdigit() and 1 <= int(n) <= len(played):
                data["opinions"][str(played[int(n) - 1].id)] = "favorite"
        for n in bad:
            if n.isdigit() and 1 <= int(n) <= len(played):
                data["opinions"][str(played[int(n) - 1].id)] = "disliked"
        out(tr('Guardado. Prueba ahora: python cli.py'))
    elif cmd == "diagnostico":
        if not data["choices"]:
            out(tr('Aún no has elegido ninguna recomendación («elegido <juego>»).'))
        res = {}
        for c in data["choices"]:
            g = by_id.get(c["appid"])
            days = (now - c["t"]) / DAY_S
            outcome = tr('pendiente (< 7 días)') if days < 7 else tr(choice_outcome(c["hours_at_choice"], g.hours if g else None))
            res[outcome] = res.get(outcome, 0) + 1
            out(f"  {time.strftime('%d/%m', time.localtime(c['t']))}  {g.name if g else c['appid']}: {outcome}")
        if res:
            out(tr('\nResumen: ') + ", ".join(f"{k}: {v}" for k, v in res.items()))
            out(tr('(Para que cuente, relanza antes el spike: así se actualizan las horas.)'))
        gens = len(data["shown"]) // 3 + len(data["choices"])
        if gens:
            out(tr('Tasa de aceptación aproximada: {0}/{1} tandas', len(data['choices']), gens))
    else:
        sys.exit(tr("Comando desconocido. Usa --help para ver las opciones."))
    save_state(state_path, data)


DAY_S = 86400
CLI_ACTIONS = {"elegido": "chosen", "jugar": "play", "hoyno": "skip_today", "descartar": "skip_today",
               "nointeresa": "not_interested", "yajugado": "already_played", "nomegusto": "tried_disliked",
               "megusta": "like", "favorito": "favorite", "terminado": "completed", "guardar": "save",
               "bloquear": "block", "nuncamas": "never_again", "rejugar": "replay"}
COMMAND_ALIASES = {"recommend": "recomendar", "reroll": "otra", "choose": "elegido", "play": "jugar",
                   "skip": "hoyno", "not-interested": "nointeresa", "already-played": "yajugado",
                   "dislike": "nomegusto", "like": "megusta", "favorite": "favorito", "finish": "terminado",
                   "save": "guardar", "block": "bloquear", "never-again": "nuncamas", "replay": "rejugar",
                   "preference": "preferencia", "rule": "regla", "installed": "instalados",
                   "search": "buscar", "profile": "perfil", "diagnostics": "diagnostico"}

if __name__ == "__main__":
    main()
