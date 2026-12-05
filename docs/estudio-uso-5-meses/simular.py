"""Simula cinco meses de uso con el servicio de PLAYMIND y un modelo explícito de conducta.

Los perfiles, catálogos, horarios y resultados de lanzamiento son sintéticos.
No lee los datos de la instalación ni abre lanzadores reales.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import tempfile
import time as real_time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
START = date(2027, 1, 1)
END = date(2027, 6, 1)
EPOCH = 1_798_761_600
DAY = 86400
POPULATION = 200

# cohort, weekly opportunity, time slots, patience with setup, friction with installing
LIVES = [
    ("Turnos cambiantes", (.21, .46), (25, 30, 45, 80), (8, 145), (.52, .92)),
    ("Familia y poco tiempo", (.16, .37), (15, 20, 30, 50), (6, 95), (.68, .99)),
    ("Estudios y exámenes", (.20, .52), (20, 35, 60, 120), (12, 155), (.38, .84)),
    ("Teletrabajo", (.22, .48), (35, 50, 90, 150), (12, 180), (.31, .75)),
    ("Noches con amigos", (.15, .41), (45, 60, 90, 130), (12, 175), (.26, .72)),
    ("Coleccionistas", (.20, .49), (30, 60, 100, 160), (10, 165), (.45, .90)),
    ("Fin de semana", (.12, .37), (25, 45, 85, 180), (9, 155), (.28, .76)),
    ("Juego frecuente", (.35, .63), (40, 60, 100, 180), (19, 215), (.17, .67)),
]

SHORT_GAMES = {"cozy_puzle", "puzle", "party", "carreras", "plataformas_precision",
               "roguelite_cartas", "roguelike_accion", "battle_royale", "novela_visual"}
LONG_GAMES = {"grand_strategy", "4x", "crpg", "jrpg", "openworld_rpg", "colony_sim", "automation", "mmorpg", "space_sim"}
CALM_GAMES = {"cozy_granja", "cozy_puzle", "novela_visual", "narrativo", "aventura_grafica", "city_builder", "puzle"}
HEAVY_GAMES = {"shooter_competitivo", "soulslike", "moba", "rts", "battle_royale", "fps_campana", "plataformas_precision"}
COMPLEX_GAMES = {"grand_strategy", "4x", "crpg", "puzle_programacion", "automation", "colony_sim", "tactics", "space_sim", "rts"}
SOCIAL_ONLY = {"moba", "mmorpg", "shooter_competitivo", "battle_royale", "coop_accion", "party"}
COOP_GAMES = {"survival_craft", "automation", "party", "sandbox_creativo", "coop_accion", "cozy_granja", "mmorpg"}
PVP_GAMES = {"moba", "shooter_competitivo", "battle_royale", "mmorpg", "party", "rts", "carreras"}


@dataclass
class Profile:
    id: int
    cohort: str
    taste: str
    library_size: int
    opportunity: float
    slots: tuple
    patience: float
    install_friction: float
    curiosity: float
    mood_frequency: float
    share_tendency: float
    routine: float
    platform_mix: int
    network: float


class VirtualClock:
    def __init__(self):
        self.value = EPOCH

    def time(self):
        return self.value

    def localtime(self, value=None):
        return real_time.gmtime(self.value if value is None else value)

    strftime = staticmethod(real_time.strftime)


def clamp(value, lower=0.0, upper=1.0):
    return min(upper, max(lower, value))


def create_profile(index, rng, personas):
    cohort, opportunity, slots, patience, install_friction = LIVES[index % len(LIVES)]
    size = rng.randint(125, 365) if cohort == "Coleccionistas" else rng.randint(18, 185)
    if index % 17 == 0:
        size = rng.randint(430, 770)
    return Profile(index + 1, cohort, rng.choice(list(personas)), size, rng.uniform(*opportunity),
                   slots, rng.uniform(*patience), rng.uniform(*install_friction), rng.uniform(.16, .92),
                   rng.uniform(.24, .81), rng.uniform(.13, .80), rng.uniform(.18, .86),
                   rng.choice((1, 1, 2, 2, 3, 4)), rng.uniform(.64, 1))


def make_library(profile, rng, engine, synthetic, tag_map):
    keys = list(synthetic.ARCHETYPES)
    axes = synthetic.PERSONAS[profile.taste]
    taste = {axis: clamp(axes.get(axis, 0) + rng.gauss(0, .23), -1.3, 1.3) for axis in engine.DIMS}
    persona = synthetic.Persona(profile.taste, taste, social_bias=rng.uniform(0, .45), seed=rng.randrange(2**30))
    classes = {gid: rng.choice(keys) for gid in range(1, profile.library_size + 1)}
    games = [synthetic.make_game(gid, key, rng) for gid, key in classes.items()]
    history, true_enjoyment = synthetic.simulate_history(persona, games, tag_map, frac_played=rng.uniform(.25, .65),
                                                         opinions=rng.randint(2, 10), seed=rng.randrange(2**30))
    platforms = ("steam", *rng.sample(("epic", "gog", "uplay", "riot", "xbox"), profile.platform_mix - 1))
    install_rate = rng.uniform(.045, .48)
    incomplete_rate = rng.uniform(.05, .25)
    truths, doc = {}, []
    for game in games:
        key = classes[game.id]
        modes = set()
        if key not in SOCIAL_ONLY:
            modes.add("solo")
        if key in COOP_GAMES:
            modes.add("coop")
        if key in PVP_GAMES:
            modes.add("pvp")
        length = rng.randint(10, 30) if key in SHORT_GAMES else rng.randint(48, 105) if key in LONG_GAMES else rng.randint(20, 65)
        intensity = .23 if key in CALM_GAMES else .84 if key in HEAVY_GAMES else .52
        complexity = .83 if key in COMPLEX_GAMES else .29 if key in CALM_GAMES else .51
        installed = rng.random() < install_rate * (1.3 if game.hours else .76)
        missing_art = rng.random() < (.15 if len(platforms) > 1 else .055)
        enjoyment = .52 + .46 * math.tanh(true_enjoyment[game.id] * 1.12)
        truths[game.id] = (modes, length, clamp(intensity + rng.gauss(0, .10)), clamp(complexity + rng.gauss(0, .10)),
                           enjoyment, missing_art, rng.randint(8, 76))
        observed_tags = game.tags if rng.random() > incomplete_rate else rng.sample(game.tags, rng.randint(0, 3))
        platform = rng.choice(platforms) if rng.random() < .61 else "steam"
        hours = game.hours if rng.random() > (.08 if platform == "steam" else .19) else None
        recent_hours = min(hours, rng.uniform(.25, 4)) if hours and (game.last_played_days or 15) < 14 else None
        doc.append({"appid": game.id, "name": game.name, "type": "game", "installed": installed,
                    "hours": hours, "hours_2wks": recent_hours, "last_played_days": game.last_played_days, "tags": observed_tags,
                    "reviews_pos": game.reviews_pos, "reviews_total": game.reviews_total, "platforms": [platform]})
    return {"games": doc}, truths, history.opinions


def session_params(profile, rng, weekday):
    minutes = rng.choice(profile.slots)
    if weekday >= 5 and rng.random() < .36:
        minutes = int(minutes * 1.45)
    fatigue = .22 if profile.cohort in ("Turnos cambiantes", "Familia y poco tiempo") else .05
    energy = round(clamp(rng.gauss(.58 - fatigue, .20)) * 10)
    focus = round(clamp(rng.gauss(.59 - fatigue, .21)) * 10)
    social = rng.choices(("", "solo", "coop", "pvp"), (3, 5, 6 if profile.cohort == "Noches con amigos" else 2, 1))[0]
    familiarity = rng.choices(("", "nuevo", "conocido", "sorpresa"),
                              (3, 4 if profile.curiosity > .55 else 2, 3, 1))[0]
    return {"energia": energy, "concentracion": focus, "minutos": minutes, "social": social, "familiaridad": familiarity}


def judge(rec, truth, mood, profile):
    modes, length, intensity, complexity, taste, _, download = truth
    minutes = mood["minutos"]
    mood_fit = 1 - .52 * max(0, intensity - mood["energia"] / 10) - .55 * max(0, complexity - mood["concentracion"] / 10)
    time_fit = clamp((minutes + 12) / length)
    social_fit = 1 if not mood["social"] or mood["social"] in modes else .17
    known = (rec.get("hours") or 0) > 0
    familiarity = mood["familiaridad"]
    familiar_fit = .65 if (familiarity == "nuevo" and known) or (familiarity == "conocido" and not known) else 1
    install_cost = 0 if rec["installed"] else profile.install_friction * (.10 + .23 * clamp(download / minutes))
    return clamp(.47 * taste + .20 * mood_fit + .15 * time_fit + .13 * social_fit + .05 * familiar_fit - install_cost)


def note_hand(counts, hand, truths, mood, previous, profile, mood_used):
    if mood_used:
        counts["mood_solicitudes"] += 1
    if not hand:
        counts["mano_vacia"] += 1
        if mood_used:
            counts["mood_sin_carta"] += 1
        if mood["minutos"] <= 60:
            counts["sesiones_cortas_sin_mano"] += 1
        return
    ids = {card["id"] for card in hand}
    if ids == previous:
        counts["misma_mano"] += 1
    if len(hand) < 3:
        counts["mano_incompleta"] += 1
    if mood["minutos"] <= 60:
        counts["sesiones_cortas"] += 1
        if not hand[0]["installed"]:
            counts["as_por_instalar_sesion_corta"] += 1
        if not any(card["installed"] for card in hand):
            counts["sin_instalados_en_sesion_corta"] += 1
    if mood_used:
        counts["consultas_mood"] += 1
        modes, length, intensity, complexity, _, _, _ = truths[hand[0]["id"]]
        if mood["social"] and mood["social"] not in modes:
            counts["mood_modalidad"] += 1
        if length > mood["minutos"] + 12:
            counts["mood_duracion"] += 1
        if intensity - mood["energia"] / 10 > .33 or complexity - mood["concentracion"] / 10 > .33:
            counts["mood_exigencia"] += 1
        if judge(hand[0], truths[hand[0]["id"]], mood, profile) < .51:
            counts["mood_encaje_bajo"] += 1
    counts["cartas_mostradas"] += len(hand)
    counts["cartas_sin_arte_oficial_modelado"] += sum(truths[card["id"]][5] for card in hand)


def simulate(profile, seed, folder, deps, baseline, strict):
    engine, synthetic, service, library_io, clock, tag_map, original_features = deps
    rng = random.Random(seed + profile.id * 15013)
    doc, truths, opinions = make_library(profile, rng, engine, synthetic, tag_map)
    profile_dir = folder / str(profile.id)
    profile_dir.mkdir()
    library = profile_dir / "library.json"
    library.write_text(json.dumps(doc), encoding="utf-8")
    initial_state = library_io.load_state(profile_dir / "state.json")
    initial_state["opinions"] = {str(key): value for key, value in opinions.items()}
    library_io.save_state(profile_dir / "state.json", initial_state)
    svc = service.Playmind(library)
    games_by_id = {game.id: game for game in svc.games()}
    # Las fichas y etiquetas son fijas durante este estudio. Cachear la función pura no altera la puntuación.
    features_by_id = {game.id: original_features(game, tag_map) for game in games_by_id.values()}
    engine.build_features = lambda game, tags, cfg=engine.DEFAULTS: features_by_id[game.id]
    counts = Counter()
    months = [0] * 5
    recent = []
    previous = set()
    last_hand_day = 0
    recent_play = {}
    last_active = None
    uninstall_day = None
    wait = rng.uniform(24, 200)
    delayed = baseline and wait > profile.patience
    first_day = rng.randint(0, 6)
    reschedule, leave_setup = rng.randint(2, 8), rng.random()
    if delayed:
        counts["espera_primera_sincronizacion_modelada"] += 1
    trial_day = first_day + (reschedule if delayed else 0)
    if delayed and leave_setup < (.43 if strict else .29):
        uninstall_day = first_day

    for day in range(trial_day, (END - START).days):
        if uninstall_day is not None:
            break
        day_rng = random.Random(seed + profile.id * 1000003 + day * 53089)
        use_draw, abandon_draw, choose_draw, start_draw, play_draw, feedback_draw, _, fallback_draw = [day_rng.random() for _ in range(8)]
        today = date.fromordinal(START.toordinal() + day)
        average = statistics.mean(recent) if recent else .48
        if last_active is not None and day - last_active > 27:
            forget = (.028 if strict else .008) * (1.30 - profile.routine) * (1.22 - average)
            if abandon_draw < forget:
                uninstall_day = day
                break
        use = profile.opportunity * (.48 + .92 * average) * (.8 + .35 * profile.routine)
        if today.weekday() >= 5 and profile.cohort in ("Fin de semana", "Noches con amigos"):
            use *= 1.55
        if profile.cohort == "Estudios y exámenes" and (103 <= day <= 118):
            use *= .38
        if last_active is not None and day - last_active > 17:
            use *= .60 if strict else .78
        if day != trial_day and use_draw > use:
            continue

        clock.value = EPOCH + day * DAY + day_rng.choice((12, 19, 21, 23)) * 3600
        for game in games_by_id.values():
            if game.last_played_days is not None:
                game.last_played_days += day - last_hand_day
            previous_hours = [(played_day, duration) for played_day, duration in recent_play.get(game.id, [])
                              if day - played_day < 14]
            if previous_hours or game.last_played_days is None or game.last_played_days >= 14:
                game.hours_2wks = sum(duration for _, duration in previous_hours) or None
            if game.id in recent_play:
                recent_play[game.id] = previous_hours
        last_hand_day = day
        service.random = SimpleNamespace(SystemRandom=lambda: random.Random(seed + profile.id * 113 + day))
        mood = session_params(profile, day_rng, today.weekday())
        mode_roll = day_rng.random()
        mood_used = mode_roll < profile.mood_frequency
        use_wheel = not mood_used and mode_roll > .86
        if mood_used:
            hand = svc.recommend("new", mood)["recs"]
        elif use_wheel:
            wheel = svc.roulette(6 if profile.curiosity < .55 else 8)["items"]
            hand = [day_rng.choice(wheel)] if wheel else []
            counts["ruletas"] += 1
        else:
            hand = svc.recommend("new" if baseline else "open", {"minutos": mood["minutos"]})["recs"]

        counts["sesiones"] += 1
        months[today.month - 1] += 1
        last_active = day
        if not use_wheel:
            counts["manos"] += 1
            if not mood_used:
                counts["aperturas_decidir"] += 1
                if hand and {card["id"] for card in hand} == previous:
                    counts["misma_mano_decidir"] += 1
            note_hand(counts, hand, truths, mood, previous, profile, mood_used)
            previous = {card["id"] for card in hand}
        first_hand = hand
        selected = max(hand, key=lambda card: judge(card, truths[card["id"]], mood, profile)) if hand else None
        utility = judge(selected, truths[selected["id"]], mood, profile) if selected else .23
        if utility < .55 and not use_wheel and fallback_draw < .45:
            counts["otra_mano"] += 1
            query = mood if mood_used and not baseline else {"minutos": mood["minutos"]}
            hand = svc.recommend("reroll", query)["recs"]
            alternative = max(hand, key=lambda card: judge(card, truths[card["id"]], mood, profile), default=None)
            if alternative and judge(alternative, truths[alternative["id"]], mood, profile) > utility:
                selected = alternative
                utility = judge(selected, truths[selected["id"]], mood, profile)

        played = False
        threshold = .49 + (.07 if strict else 0) + (.065 * (1 - profile.curiosity))
        if selected and utility >= threshold and choose_draw < clamp(.14 + utility * .86):
            counts["juegos_elegidos"] += 1
            game = games_by_id[selected["id"]]
            download = truths[game.id][6]
            accepted = start_draw < (.94 if selected["installed"] else .89) * (.91 + .09 * profile.network)
            service.launch_game = lambda _, accepted=accepted: accepted
            counts["solicitudes_aceptadas"] += bool(svc.act(game.id, "play")["opened"])
            install_possible = selected["installed"] or (mood["minutos"] >= download + 12 and play_draw > profile.install_friction * .52)
            played = accepted and install_possible and play_draw < clamp(.30 + utility * .75)
            if played:
                counts["partidas"] += 1
                game.installed = True
                duration = min(mood["minutos"], day_rng.randint(15, 95)) / 60
                game.hours = round((game.hours or 0) + duration, 2)
                game.last_played_days = 0
                recent_play.setdefault(game.id, []).append((day, duration))
                if utility > .63 and feedback_draw < .24:
                    svc.act(game.id, "like")
            elif not install_possible:
                counts["instalacion_interrumpe_eleccion"] += 1
            if not baseline and feedback_draw < (.35 if strict else .58):
                svc.session_feedback(game.id, clock.value, "played" if played else "did_not_play")
        elif first_hand and fallback_draw < .14:
            svc.act(first_hand[0]["id"], "skip_today")

        experience = clamp(utility * .62 + (.33 if played else .02))
        recent = (recent + [experience])[-6:]
        if counts["sesiones"] >= 2 and not played:
            misses = sum(value < .48 for value in recent)
            abandon = (misses / len(recent)) ** 2 * (.18 if strict else .115) * (1.13 - profile.routine)
            if abandon_draw < abandon:
                uninstall_day = day

    return {"perfil": profile.id, "cohorte": profile.cohort, "gusto": profile.taste, "biblioteca": profile.library_size,
            "plataformas": profile.platform_mix, "predisposicion_recomendar": profile.share_tendency,
            "sesiones_por_mes": months, "ultima_sesion_dia": last_active,
            "desinstala_dia": uninstall_day, "eventos": dict(counts)}


def would_recommend(row, seed, strict):
    sessions = row["eventos"].get("sesiones", 0)
    played = row["eventos"].get("partidas", 0)
    if sessions < 3 or played < 2:
        return False
    # Una sola respuesta virtual al final. Visitar más no crea más oportunidades de responder.
    id_ = row["perfil"]
    tendency = row["predisposicion_recomendar"]
    still_uses = bool(row["sesiones_por_mes"][4] and row["desinstala_dia"] is None)
    usefulness = .15 + .72 * played / sessions + (.16 if still_uses else 0)
    propensity = (.45 + .55 * tendency) * usefulness * (.78 if strict else 1)
    return random.Random(seed + id_ * 62549).random() < propensity


def summarize(rows):
    totals = Counter()
    for row in rows:
        totals.update(row["eventos"])
    uninstall = sum(row["desinstala_dia"] is not None for row in rows)
    keep = len(rows) - uninstall
    active = sum(row["sesiones_por_mes"][4] > 0 and row["desinstala_dia"] is None for row in rows)
    return {"personas": len(rows), "vuelven": sum(sum(row["sesiones_por_mes"]) >= 2 for row in rows),
            "instalado_final": keep, "activo_instalado_final": active, "instalado_inactivo_final": keep - active,
            "desinstalan": uninstall, "sin_uso_ultimos_30_dias": sum(row["ultima_sesion_dia"] is None or
            row["ultima_sesion_dia"] < (END - START).days - 30 for row in rows),
            "recomiendan": sum(row["recomendaria"] for row in rows),
            "usuarios_por_mes": [sum(row["sesiones_por_mes"][i] > 0 for row in rows) for i in range(5)],
            "sesiones_por_mes": [sum(row["sesiones_por_mes"][i] for row in rows) for i in range(5)],
            "eventos": dict(totals)}


def init_worker(source, directory, seed, baseline, strict):
    global worker_args
    sys.path[:0] = [str(source.resolve()), str(ROOT / "prototype")]
    import engine
    import library_io
    import service
    import synthetic

    clock = VirtualClock()
    service.time = library_io.time = clock
    dependencies = (engine, synthetic, service, library_io, clock, engine.load_tag_map(), engine.build_features)
    worker_args = (Path(directory), seed, baseline, strict, dependencies)


def run_profile(index):
    folder, seed, baseline, strict, dependencies = worker_args
    personas = dependencies[1].PERSONAS
    profile = create_profile(index, random.Random(seed + 8191 * index), personas)
    return simulate(profile, seed, folder, dependencies, baseline, strict)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "prototype")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=26_120_506)
    parser.add_argument("--baseline", action="store_true", help="Ejecutar el servicio original 0.5.0")
    parser.add_argument("--version", help="Identificador de la versión evaluada")
    parser.add_argument("--strict", action="store_true", help="Mismas personas con menor tolerancia a fallos")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 12:
        parser.error("--workers debe estar entre 1 y 12")
    with tempfile.TemporaryDirectory(prefix="playmind-study-") as directory:
        rows = []
        with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker,
                                 initargs=(args.source, directory, args.seed, args.baseline, args.strict)) as pool:
            futures = [pool.submit(run_profile, index) for index in range(POPULATION)]
            for done in as_completed(futures):
                rows.append(done.result())
                if len(rows) % 25 == 0:
                    print(f"{len(rows)}/{POPULATION}", flush=True)
        rows.sort(key=lambda row: row["perfil"])

    for row in rows:
        row["recomendaria"] = would_recommend(row, args.seed, args.strict)
    result = {"version": args.version or ("0.5.0" if args.baseline else "0.7.0"), "semilla": args.seed, "inicio": START.isoformat(),
              "fin_exclusivo": END.isoformat(), "dias": (END - START).days, "escenario": "exigente" if args.strict else "principal",
              "resumen": summarize(rows),
              "cohortes": {cohort: summarize([row for row in rows if row["cohorte"] == cohort]) for cohort, *_ in LIVES},
              "perfiles": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["resumen"], ensure_ascii=False))


if __name__ == "__main__":
    main()
