"""
Batería de pruebas del motor (Documento 02, §11 y §14).
Ejecutar desde prototype/:  python -m unittest discover -s tests -v
"""
import copy
import statistics
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import (DEFAULTS, DIMS, Context, Game, UserState, apply_feedback, build_features,  # noqa: E402
                    build_profile, choice_outcome, load_tag_map, recommend, score_game, similarity)
from synthetic import PERSONAS, Persona, make_catalog, simulate_history  # noqa: E402

TM = load_tag_map()


def _corr(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else 0.0


def _world(persona="estratega", size=300, seed=1, junk=5, social=0.0):
    games = make_catalog(size, seed=seed, junk=junk)
    p = Persona(persona, PERSONAS[persona], social_bias=social, seed=seed)
    st, enjoy = simulate_history(p, games, TM, seed=seed + 10)
    return games, st, enjoy, p


def _profile(games, st):
    feats = {g.id: build_features(g, TM) for g in games}
    return build_profile(games, feats, st), feats


# ---------------------------------------------------------------------------
# §11.1 Invariantes: deben cumplirse SIEMPRE
# ---------------------------------------------------------------------------
class TestInvariants(unittest.TestCase):
    def test_low_effort_can_override_favorites_within_the_requested_mode(self):
        games = [Game(i, f"Juego {i}", ["Puzzle", "Casual", "Short", "Online Co-op"], installed=i < 4,
                      dim_overrides={"intensidad": 5 if i < 4 else 1, "complejidad": 5 if i < 4 else 1})
                 for i in range(1, 7)]
        state = UserState(opinions={i: "favorite" for i in range(1, 4)})
        mood = Context(energy=.2, concentration=.2, minutes=30, social="coop")
        hand = recommend(games, state, TM, mood).recs
        self.assertEqual({card.scored.game.id for card in hand}, {4, 5, 6})

    def test_invariants_across_personas_and_sizes(self):
        for persona in PERSONAS:
            for size in (8, 120, 1000):
                with self.subTest(persona=persona, size=size):
                    games, st, _, _ = _world(persona, size, seed=size)
                    st.blocked = {g.id for g in games[:5]}
                    res = recommend(games, st, TM)
                    ids = [r.scored.game.id for r in res.recs]
                    self.assertEqual(len(ids), len(set(ids)), "sin duplicados")
                    n_cand = len(games) - sum(res.excluded.values())
                    self.assertEqual(len(ids), min(3, n_cand), "tres si hay candidatos suficientes")
                    by_id = {g.id: g for g in games}
                    for gid in ids:
                        self.assertEqual(by_id[gid].type, "game", "nunca un no-juego")
                        self.assertNotIn(gid, st.blocked, "nunca un bloqueado")
                        self.assertNotEqual(st.opinions.get(gid), "tried_disliked")
                    feats = {g.id: build_features(g, TM) for g in games}
                    for i, a in enumerate(ids):
                        for b in ids[i + 1:]:
                            self.assertLess(similarity(feats[a], feats[b]), 1.0, "nunca dos de la misma franquicia")

    def test_determinism(self):
        games, st, _, _ = _world("cozy", 400, seed=4)
        r1 = recommend(copy.deepcopy(games), copy.deepcopy(st), TM)
        r2 = recommend(copy.deepcopy(games), copy.deepcopy(st), TM)
        self.assertEqual([(r.scored.game.id, round(r.scored.S, 9)) for r in r1.recs],
                         [(r.scored.game.id, round(r.scored.S, 9)) for r in r2.recs])

    def test_every_rec_has_explanation_and_label(self):
        games, st, _, _ = _world("accion_roguelike", 300, seed=2)
        for r in recommend(games, st, TM).recs:
            self.assertTrue(r.reasons)
            self.assertIn(r.label, ("Muy buena coincidencia", "Buena coincidencia", "Exploratoria", "Descubrimiento"))

    def test_explanations_are_faithful(self):
        """Una razón «Te gusta X» solo aparece si la dimensión X sumó afinidad."""
        from engine import DIM_REASONS
        for persona in PERSONAS:
            games, st, _, _ = _world(persona, 300, seed=7)
            for r in recommend(games, st, TM).recs:
                for reason in r.reasons:
                    for i, d in enumerate(DIMS):
                        if reason in DIM_REASONS[d]:
                            self.assertGreater(r.scored.contrib[i], 0, f"{persona}: razón infiel «{reason}»")

    def test_hand_never_repeats_a_reason(self):
        """Ninguna mano repite la misma frase en dos cartas."""
        for persona in PERSONAS:
            for seed in (1, 2):
                games, st, _, _ = _world(persona, 300, seed=seed)
                res = recommend(games, st, TM)
                allr = [x for r in res.recs for x in r.reasons]
                self.assertEqual(len(allr), len(set(allr)), f"{persona}: {allr}")
                self.assertTrue(all(r.reasons for r in res.recs))


# ---------------------------------------------------------------------------
# §11.2 Calidad con jugadores sintéticos
# ---------------------------------------------------------------------------
class TestQuality(unittest.TestCase):
    def test_profile_recovers_hidden_taste(self):
        cs = []
        for persona in PERSONAS:
            for seed in (1, 2, 3):
                games, st, _, p = _world(persona, 300, seed=seed,
                                         social=0.8 if "amigos" in persona else 0.0)
                prof, _ = _profile(games, st)
                cs.append(_corr(prof.P, p.taste))
        self.assertGreater(statistics.mean(cs), 0.70, f"correlación media {statistics.mean(cs):.2f}")
        self.assertGreater(min(cs), 0.40, f"peor caso {min(cs):.2f}")

    def test_recommendations_beat_random(self):
        pct = {"afinidad": [], "alternativa": [], "descubrimiento": []}
        for persona in PERSONAS:
            for seed in (1, 2, 3):
                games, st, enjoy, _ = _world(persona, 500, seed=seed)
                ranks = sorted(enjoy[g.id] for g in games if g.type == "game")
                for r in recommend(games, st, TM).recs:
                    e = enjoy[r.scored.game.id]
                    pct[r.slot].append(sum(1 for x in ranks if x < e) / len(ranks))
        m = {k: statistics.mean(v) for k, v in pct.items() if v}
        self.assertGreater(m["afinidad"], 0.85, m)       # azar = 0,50
        self.assertGreater(m["alternativa"], 0.70, m)
        self.assertGreater(m["descubrimiento"], 0.55, m)  # el descubrimiento sacrifica algo de acierto a propósito


# ---------------------------------------------------------------------------
# §14 Escenarios concretos
# ---------------------------------------------------------------------------
def _g(i, name, tags, **kw):
    kw.setdefault("hours", 0.0)
    kw.setdefault("installed", True)
    return Game(i, name, tags, **kw)


EXPLORE = ["Exploration", "Open World", "Adventure", "Story Rich", "Atmospheric", "Singleplayer"]
PVP = ["PvP", "Competitive", "FPS", "Shooter", "Multiplayer", "eSports"]
STRAT = ["Grand Strategy", "Strategy", "Management", "4X", "Simulation", "Singleplayer"]
COZY_STRAT = ["City Builder", "Management", "Relaxing", "Building", "Strategy", "Singleplayer"]
ACTION = ["Action Roguelike", "Action", "Hack and Slash", "Bullet Hell", "Difficult", "Singleplayer"]
NARR = ["Story Rich", "Walking Simulator", "Linear", "Short", "Singleplayer"]


class TestScenarios(unittest.TestCase):
    def test_100h_multiplayer_with_friends_does_not_define_taste(self):
        games = [_g(1, "Shooter Amigos", PVP, hours=300.0, last_played_days=2)]
        games += [_g(i, f"Explora {i}", EXPLORE, hours=25.0, last_played_days=30) for i in range(2, 6)]
        games += [_g(i, f"Otro {i}", ACTION) for i in range(6, 12)]
        prof, _ = _profile(games, UserState())
        self.assertGreater(prof.P[DIMS.index("exploracion")], prof.P[DIMS.index("competitividad")])

    def test_explicit_opinion_beats_hours(self):
        games = [_g(1, "Shooter Amigos", PVP, hours=300.0), _g(2, "Explora A", EXPLORE, hours=3.0)]
        games += [_g(i, f"Relleno {i}", ACTION) for i in range(3, 9)]
        st = UserState(opinions={2: "favorite", 1: "disliked"})
        prof, _ = _profile(games, st)
        self.assertGreater(prof.P[DIMS.index("exploracion")], 0)
        self.assertLess(prof.P[DIMS.index("competitividad")], 0)

    def test_skip_today_does_not_touch_profile(self):
        games, st, _, _ = _world("cozy", 200, seed=3)
        before, _ = _profile(games, st)
        target = recommend(games, st, TM).recs[0].scored.game.id
        apply_feedback(st, target, "skip_today")
        after, _ = _profile(games, st)
        self.assertEqual(before.P, after.P)
        self.assertNotIn(target, [r.scored.game.id for r in recommend(games, st, TM).recs])

    def test_tried_disliked_excludes_and_teaches(self):
        games = [_g(1, "Fav", STRAT, hours=50.0), _g(2, "Probado", ACTION, hours=2.0)]
        games += [_g(i, f"C{i}", ACTION) for i in range(3, 8)] + [_g(i, f"S{i}", STRAT) for i in range(8, 12)]
        st = UserState(opinions={1: "favorite"})
        before, _ = _profile(games, st)
        apply_feedback(st, 2, "tried_disliked")
        after, _ = _profile(games, st)
        self.assertLess(after.P[DIMS.index("combate")], before.P[DIMS.index("combate")])
        self.assertNotIn(2, [r.scored.game.id for r in recommend(games, st, TM).recs])

    def test_not_interested_penalises_then_excludes(self):
        games, st, _, _ = _world("estratega", 150, seed=5)
        gid = recommend(games, st, TM).recs[0].scored.game.id
        feats = {g.id: build_features(g, TM) for g in games}
        prof = build_profile(games, feats, st)
        g = next(x for x in games if x.id == gid)
        s0 = score_game(g, feats[gid], prof, st, feats, [], None).S
        apply_feedback(st, gid, "not_interested")
        s1 = score_game(g, feats[gid], prof, st, feats, [], None).S
        self.assertAlmostEqual(s1, s0 * DEFAULTS["pen_not_interested"], places=6)
        apply_feedback(st, gid, "not_interested")
        self.assertNotIn(gid, [r.scored.game.id for r in recommend(games, st, TM).recs])

    def test_completed_linear_game_is_strongly_penalised_unless_replay(self):
        games = [_g(1, "Historia Lineal", NARR, hours=6.0, completed=True),
                 _g(2, "Roguelike Completado", ACTION, hours=60.0, completed=True)]
        games += [_g(i, f"R{i}", STRAT) for i in range(3, 8)]
        st = UserState()
        feats = {g.id: build_features(g, TM) for g in games}
        prof = build_profile(games, feats, st)
        lin = score_game(games[0], feats[1], prof, st, feats, [], None)
        rog = score_game(games[1], feats[2], prof, st, feats, [], None)
        self.assertLess(lin.mult, 0.5)
        self.assertGreater(rog.mult, 0.8)
        apply_feedback(st, 1, "replay")
        self.assertGreater(score_game(games[0], feats[1], prof, st, feats, [], None).mult, 0.95)

    def test_unknown_hours_are_not_zero(self):
        g = _g(1, "Desconocido", STRAT, hours=None)
        games = [g] + [_g(i, f"S{i}", ACTION, hours=10.0) for i in range(2, 6)]
        st = UserState()
        prof, feats = _profile(games, st)
        sc = score_game(g, feats[1], prof, st, feats, [], None)
        self.assertNotIn(1, prof.evidence)
        self.assertEqual(sc.novelty, 0.7)  # ni «nuevo» (1,0) ni «jugado»

    def test_unclassified_games_teach_nothing_about_dimensions(self):
        """Hallazgo del spike: favoritos sin etiquetas volvían negativo todo el perfil."""
        games = [_g(1, "Sin etiquetas A", [], hours=100.0), _g(2, "Sin etiquetas B", [], hours=50.0)]
        prof, _ = _profile(games, UserState(opinions={1: "favorite"}))
        self.assertTrue(all(abs(p) < 1e-9 for p in prof.P))
        self.assertIn(1, prof.evidence, "la opinión se conserva para D")

    def test_small_library_and_empty_results(self):
        games = [_g(1, "A", STRAT), _g(2, "B", ACTION)]
        res = recommend(games, UserState(), TM)
        self.assertEqual(len(res.recs), 2)
        res = recommend(games, UserState(blocked={1, 2}), TM)
        self.assertEqual(res.recs, [])
        self.assertIn("bloqueado", res.notices[-1])

    def test_reroll_excludes_in_session(self):
        games, st, _, _ = _world("explorador_narrativo", 200, seed=6)
        first = [r.scored.game.id for r in recommend(games, st, TM).recs]
        for gid in first:
            apply_feedback(st, gid, "reroll")
        second = [r.scored.game.id for r in recommend(games, st, TM).recs]
        self.assertFalse(set(first) & set(second))

    def test_content_rules(self):
        base = ["RPG", "Story Rich", "Open World", "Fantasy", "Exploration", "Atmospheric", "Singleplayer"]
        allowed = build_features(_g(1, "RPG adulto", base + ["Sexual Content"]), TM)
        review = build_features(_g(2, "Dudoso", ["Sexual Content"] + base), TM)
        excluded = build_features(_g(3, "Explícito", base, descriptors=[3]), TM)
        self.assertEqual(allowed.content, "ok")
        self.assertEqual(review.content, "review")
        self.assertEqual(excluded.content, "exclude")
        games = [_g(1, "RPG adulto", base + ["Sexual Content"]), _g(2, "Dudoso", ["Sexual Content"] + base),
                 _g(3, "Explícito", base, descriptors=[3]), _g(4, "Normal", STRAT)]
        res = recommend(games, UserState(), TM)
        ids = {r.scored.game.id for r in res.recs}
        self.assertNotIn(2, ids); self.assertNotIn(3, ids); self.assertIn(1, ids)
        self.assertEqual(res.excluded.get("pendiente_clasificacion"), 1)

    def test_tag_rule_never(self):
        games, st, _, _ = _world("estratega", 200, seed=8)
        st.tag_rules["Turn-Based"] = "never"
        for r in recommend(games, st, TM).recs:
            self.assertNotIn("Turn-Based", r.scored.game.tags[:10])

    def test_mood_tired_strategist(self):
        """«Si una persona disfruta de la estrategia pero hoy está agotada…» (Doc. 01, §7)."""
        games = [_g(1, "Fav Estrategia", STRAT, hours=120.0), _g(2, "Fav 2", STRAT, hours=80.0)]
        games += [_g(i, f"Gran Estrategia {i}", STRAT) for i in range(3, 9)]
        games += [_g(i, f"Ciudad Tranquila {i}", COZY_STRAT) for i in range(9, 15)]
        games += [_g(i, f"Plataformas {i}", ["Platformer", "Casual", "Relaxing", "Cute", "Singleplayer"]) for i in range(15, 21)]
        games += [_g(i, f"Accion {i}", ACTION) for i in range(21, 27)]
        st = UserState(opinions={1: "favorite", 2: "favorite"})
        normal = recommend(games, st, TM).recs[0].scored.game
        tired = recommend(games, st, TM, ctx=Context(energy=0.15, concentration=0.25, minutes=40)).recs[0].scored.game
        self.assertIn("Gran Estrategia", normal.name)
        self.assertIn("Ciudad Tranquila", tired.name, "estrategia menos exigente, no plataformas")

    def test_context_weight_is_redistributed(self):
        games, st, _, _ = _world("cozy", 100, seed=9)
        r = recommend(games, st, TM).recs[0].scored
        self.assertIsNone(r.parts["C"])
        p = r.parts; w = DEFAULTS["weights"]
        present = {k: weight for k, weight in w.items() if p.get(k) is not None}
        base = sum(weight * p[k] for k, weight in present.items()) / sum(present.values())
        self.assertAlmostEqual(r.S, min(100, 100 * base * r.mult), places=6)

    def test_choice_outcome(self):
        self.assertEqual(choice_outcome(10.0, 12.5), "exito")
        self.assertEqual(choice_outcome(10.0, 10.4), "intento")
        self.assertEqual(choice_outcome(10.0, 10.0), "no_jugado")
        self.assertEqual(choice_outcome(None, 3.0), "desconocido")


class TestIntuition(unittest.TestCase):
    """§5.8 Señal colaborativa, §5.9 momento, favoritos como alta baraja, §7.6 contexto implícito."""

    def _lib(self):
        fav = _g(1, "Alma Oscura", ACTION, hours=60.0, similar=[50, 51])
        others = [_g(i, f"Estrategia {i}", STRAT, hours=0.0) for i in range(10, 20)]
        hidden_gem = _g(50, "Joya Narrativa", NARR, hours=0.0)       # etiquetas que no encajan con su perfil
        same_tags = _g(60, "Otra Narrativa", NARR, hours=0.0)
        return [fav, hidden_gem, same_tags] + others

    def test_collab_lifts_game_people_with_your_taste_play(self):
        from engine import prepare, score_game
        games = self._lib()
        st = UserState(opinions={1: "favorite"})
        sig = prepare(games, st, TM)
        sc = {g.id: score_game(g, sig.feats[g.id], sig.prof, st, sig.feats, [], None, sig=sig) for g in games}
        self.assertGreater(sc[50].parts["K"], 0.6)
        self.assertEqual(sc[60].parts["K"], 0.5)
        self.assertGreater(sc[50].S, sc[60].S, "mismas etiquetas: gana el que la gente con tus gustos juega")
        res = recommend(games, st, TM)
        rec = next((r for r in res.recs if r.scored.game.id == 50), None)
        self.assertIsNotNone(rec)
        self.assertTrue(any("Alma Oscura" in x and "favoritos" in x for x in rec.reasons), rec.reasons)

    def test_no_collab_data_is_neutral(self):
        from engine import prepare, score_game
        games = [_g(1, "A", STRAT, hours=30.0), _g(2, "B", STRAT), _g(2_000_000_005, "Riot", PVP)]
        st = UserState()
        sig = prepare(games, st, TM)
        for g in games:
            self.assertIsNone(score_game(g, sig.feats[g.id], sig.prof, st, sig.feats, [], None, sig=sig).parts["K"])

    def test_favorites_weigh_more_than_hours(self):
        games = [_g(1, "Estrategia fav", STRAT, hours=5.0), _g(2, "Acción horas", ACTION, hours=40.0)]
        games += [_g(i, f"S{i}", STRAT) for i in range(10, 15)] + [_g(i, f"A{i}", ACTION) for i in range(20, 25)]
        p_none = _profile(games, UserState())[0]
        p_fav = _profile(games, UserState(opinions={1: "favorite"}))[0]
        i = DIMS.index("gestion")
        self.assertGreater(p_fav.P[i], p_none.P[i] + 0.2)

    def test_unplayed_favorite_counts_as_taste(self):
        games = [_g(1, "KH", ACTION, hours=0.0)] + [_g(i, f"S{i}", STRAT) for i in range(10, 16)]
        p = _profile(games, UserState(opinions={1: "favorite_wish"}))[0]
        self.assertGreater(p.P[DIMS.index("combate")], 0.1)

    def test_implicit_context_never_filters(self):
        from engine import Context
        games, st, _, _ = _world("estratega", 200, seed=4)
        ctx = Context(energy=0.3, concentration=0.3, minutes=45, implicit=True, reason="Es tarde.")
        a = [r.scored.game.id for r in recommend(copy.deepcopy(games), copy.deepcopy(st), TM).recs]
        b = recommend(copy.deepcopy(games), copy.deepcopy(st), TM, ctx=ctx)
        self.assertEqual(len(b.recs), 3)
        self.assertGreaterEqual(len(set(a) & {r.scored.game.id for r in b.recs}), 1, "la hora matiza, no sustituye")

    def test_momentum_points_to_recent_games(self):
        from engine import prepare
        games = [_g(1, "Racha", ACTION, hours=20.0, hours_2wks=12.0)] + [_g(i, f"S{i}", STRAT, hours=3.0) for i in range(10, 16)]
        sig = prepare(games, UserState(), TM)
        self.assertEqual(sig.momentum[1].id, 1)

    def test_hours_and_specific_styles_outweigh_popular_unrelated_games_during_rerolls(self):
        favorites = [
            _g(1, "Táctica favorita", STRAT, hours=135.0),
            _g(2, "Estrategia jugada", STRAT, hours=44.0),
            _g(3, "Simulador de gestión", STRAT, hours=36.0),
        ]
        games = favorites + [_g(i, f"Candidato estratégico {i}", STRAT) for i in range(10, 17)]
        games += [_g(i, f"Juego popular {i}", PVP, reviews_pos=9900, reviews_total=10000) for i in range(20, 32)]
        state = UserState(opinions={1: "favorite"}, session_excluded={1, 2, 3})
        cards_seen = set()
        for _ in range(3):
            hand = recommend(games, state, TM)
            for card in hand.recs:
                self.assertTrue(card.scored.grounded)
                self.assertIn(card.scored.game.id, range(10, 17))
                self.assertTrue(any("135 h" in reason or "44 h" in reason or "36 h" in reason for reason in card.reasons))
                cards_seen.add(card.scored.game.id)
            state.session_excluded.update(cards_seen)
        self.assertEqual(len(cards_seen), 7)
        self.assertFalse(recommend(games, state, TM).recs)

    def test_a_collection_needs_played_favorites_and_archives_do_not_shape_taste(self):
        from engine import prepare
        ready = [
            _g(1, "Plan favorito", STRAT, hours=15.0, collections=("Táctica",)),
            _g(2, "Otra favorita", STRAT, hours=9.0, collections=("Táctica",)),
            _g(3, "Sin etiquetas", [], collections=("Táctica",)),
            _g(4, "Archivado", PVP, hours=100.0, collections=("Z_Muertos",)),
            _g(5, "Software", STRAT, hours=900.0, type="software"),
            _g(6, "Desconocido", []),
        ]
        state = UserState(opinions={1: "favorite", 2: "favorite"})
        signals = prepare(ready, state, TM)
        self.assertEqual(signals.matches[3].collection, "Táctica")
        self.assertNotIn(6, signals.matches)
        self.assertNotIn(4, signals.prof.evidence)
        self.assertNotIn(5, signals.prof.evidence)
        self.assertEqual(recommend(ready, state, TM).excluded["coleccion_archivada"], 1)


class TestRoulette(unittest.TestCase):
    def test_roulette_candidates_are_valid_distinct_and_deterministic(self):
        from engine import roulette
        for persona in ("estratega", "cozy", "accion_roguelike"):
            games, st, enjoy, _ = _world(persona, 400, seed=12)
            st.blocked = {g.id for g in games[:10]}
            r1 = roulette(copy.deepcopy(games), copy.deepcopy(st), TM, n=8)
            r2 = roulette(copy.deepcopy(games), copy.deepcopy(st), TM, n=8)
            ids = [r.scored.game.id for r in r1.recs]
            self.assertEqual(ids, [r.scored.game.id for r in r2.recs], "determinista")
            self.assertEqual(len(ids), 8)
            self.assertEqual(len(set(ids)), 8)
            by = {g.id: g for g in games}
            feats = {g.id: build_features(g, TM) for g in games}
            for gid in ids:
                self.assertEqual(by[gid].type, "game")
                self.assertNotIn(gid, st.blocked)
                self.assertNotEqual(st.opinions.get(gid), "tried_disliked")
            for i, a in enumerate(ids):
                for b in ids[i + 1:]:
                    self.assertLess(similarity(feats[a], feats[b]), 1.0, "nunca dos de la misma franquicia")
            # Todas las casillas deben ser apuestas razonables: mejor que la media de la biblioteca
            ranks = sorted(enjoy[g.id] for g in games if g.type == "game")
            mean_pct = statistics.mean(sum(1 for x in ranks if x < enjoy[i]) / len(ranks) for i in ids)
            self.assertGreater(mean_pct, 0.70, f"{persona}: {mean_pct:.2f}")

    def test_roulette_varies_with_rng_but_stays_valid(self):
        """Con azar real, ruletas seguidas cambian, pero todas las casillas salen de lo mejor y pasan filtros."""
        import random
        from engine import roulette
        games, st, enjoy, _ = _world("estratega", 400, seed=5)
        sets = [frozenset(r.scored.game.id for r in roulette(copy.deepcopy(games), copy.deepcopy(st), TM, n=8,
                                                             rng=random.Random(i)).recs) for i in range(6)]
        self.assertGreaterEqual(len(set(sets)), 4, "seis ruletas casi idénticas")
        ranks = sorted(enjoy.values())
        for s in sets:
            self.assertEqual(len(s), 8)
            pct = statistics.mean(ranks.index(enjoy[g]) / len(ranks) for g in s if g in enjoy)
            self.assertGreater(pct, 0.6, "el azar no debe meter juegos malos")

    def test_exposure_fatigue_rotates_hands(self):
        """Lo que ves y no eliges se cansa (y se recupera con los días): tres manos seguidas no son la misma."""
        games, st, _, _ = _world("explorador_narrativo", 400, seed=3)
        seen = []
        for _ in range(3):
            ids = [r.scored.game.id for r in recommend(copy.deepcopy(games), st, TM).recs]
            seen.append(ids)
            for g in ids:
                st.shown_not_chosen[g] = st.shown_not_chosen.get(g, 0) + 1.0
        self.assertGreaterEqual(len({g for h in seen for g in h}), 7)

    def test_replace_one_card_keeps_the_others(self):
        """Descartar una carta: las otras dos siguen en su sitio y solo cambia el hueco descartado."""
        games, st, _, _ = _world("estratega", 300, seed=2)
        first = recommend(copy.deepcopy(games), st, TM).recs
        drop = first[1].scored.game.id
        st.skip_today.add(drop)
        keep = [(r.slot, r.scored.game.id) for r in first if r.scored.game.id != drop]
        again = recommend(copy.deepcopy(games), st, TM, keep=keep).recs
        ids = [r.scored.game.id for r in again]
        self.assertEqual(len(ids), 3)
        self.assertEqual(ids[0], first[0].scored.game.id)
        self.assertEqual(ids[2], first[2].scored.game.id)
        self.assertNotIn(drop, ids)

    def test_roulette_small_library(self):
        from engine import roulette
        games = [_g(1, "A", STRAT), _g(2, "B", ACTION), _g(3, "C", COZY_STRAT)]
        self.assertEqual(len(roulette(games, UserState(), TM, n=8).recs), 3)
        self.assertEqual(roulette(games, UserState(blocked={1, 2, 3}), TM).recs, [])


class TestPerformance(unittest.TestCase):
    def test_large_library_is_fast(self):
        games, st, _, _ = _world("superviviente_constructor", 1500, seed=11, junk=50)
        st.recent_shown = [g.id for g in games[:15]]
        t = time.perf_counter()
        recommend(games, st, TM)
        dt = time.perf_counter() - t
        self.assertLess(dt, 5.0, f"{dt:.2f}s en Python (Rust será 10-50× más rápido)")


if __name__ == "__main__":
    unittest.main()
