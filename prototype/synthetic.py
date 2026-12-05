"""
Generador de bibliotecas y jugadores sintéticos para evaluar el motor (Documento 02, §11.2).

Cada jugador sintético tiene un gusto «verdadero» oculto (vector de 12 dimensiones).
El disfrute real de un juego = gusto · dimensiones del juego + ruido. A partir de ahí
se simulan horas jugadas, abandonos, opiniones, etc., con los sesgos del mundo real
(el multijugador con amigos acumula horas sin ser favorito; juegos comprados y nunca abiertos).
El motor solo ve lo observable. Así podemos medir si recupera el gusto oculto.
"""
from __future__ import annotations

import math
import random

from engine import DIMS, Game, UserState, build_features

# Arquetipos con etiquetas realistas, ordenadas por relevancia (como los votos de Steam)
ARCHETYPES = {
    "roguelike_accion": ["Action Roguelike", "Roguelike", "Action", "Hack and Slash", "Indie", "Difficult", "Great Soundtrack", "Singleplayer"],
    "roguelite_cartas": ["Deckbuilding", "Roguelite", "Card Battler", "Strategy", "Turn-Based", "Indie", "Singleplayer", "Replay Value"],
    "soulslike": ["Souls-like", "Difficult", "Action RPG", "Dark Fantasy", "Atmospheric", "RPG", "Singleplayer", "Exploration"],
    "metroidvania": ["Metroidvania", "Platformer", "Exploration", "Action", "Indie", "Atmospheric", "Difficult", "Singleplayer"],
    "survival_craft": ["Open World Survival Craft", "Survival", "Crafting", "Base Building", "Open World", "Co-op", "Exploration", "Sandbox"],
    "survival_horror": ["Survival Horror", "Horror", "Atmospheric", "Story Rich", "Third Person", "Singleplayer", "Psychological Horror"],
    "city_builder": ["City Builder", "Simulation", "Management", "Building", "Strategy", "Economy", "Relaxing", "Singleplayer"],
    "colony_sim": ["Colony Sim", "Base Building", "Survival", "Management", "Strategy", "Simulation", "Sandbox", "Procedural Generation"],
    "automation": ["Automation", "Base Building", "Simulation", "Strategy", "Crafting", "Building", "Sandbox", "Co-op"],
    "grand_strategy": ["Grand Strategy", "Strategy", "Historical", "Simulation", "4X", "Management", "Economy", "Singleplayer"],
    "4x": ["4X", "Strategy", "Turn-Based Strategy", "Space", "Exploration", "Turn-Based", "Replay Value", "Singleplayer"],
    "tactics": ["Turn-Based Tactics", "Tactical", "Strategy", "Turn-Based", "RPG", "Squad", "Difficult", "Singleplayer"],
    "rts": ["RTS", "Strategy", "Base Building", "Multiplayer", "Competitive", "Sci-fi", "Singleplayer"],
    "crpg": ["CRPG", "RPG", "Story Rich", "Choices Matter", "Turn-Based", "Fantasy", "Party-Based RPG", "Singleplayer"],
    "openworld_rpg": ["Open World", "RPG", "Story Rich", "Action RPG", "Exploration", "Fantasy", "Atmospheric", "Singleplayer"],
    "jrpg": ["JRPG", "RPG", "Story Rich", "Anime", "Turn-Based", "Fantasy", "Great Soundtrack", "Singleplayer"],
    "narrativo": ["Story Rich", "Walking Simulator", "Atmospheric", "Narration", "Exploration", "Short", "Singleplayer", "Indie"],
    "novela_visual": ["Visual Novel", "Story Rich", "Anime", "Choices Matter", "Romance", "Multiple Endings", "Singleplayer"],
    "puzle": ["Puzzle", "Logic", "Indie", "Relaxing", "Minimalist", "Singleplayer", "Atmospheric"],
    "puzle_programacion": ["Programming", "Puzzle", "Automation", "Logic", "Indie", "Singleplayer"],
    "aventura_grafica": ["Point & Click", "Adventure", "Puzzle", "Story Rich", "Comedy", "Singleplayer", "Classic"],
    "misterio_exploracion": ["Exploration", "Mystery", "Puzzle", "Space", "Story Rich", "Atmospheric", "Singleplayer", "Adventure"],
    "cozy_granja": ["Farming Sim", "Life Sim", "Cozy", "Relaxing", "Pixel Graphics", "Crafting", "Co-op", "Singleplayer"],
    "cozy_puzle": ["Cozy", "Relaxing", "Puzzle", "Casual", "Wholesome", "Cute", "Singleplayer", "Short"],
    "fps_campana": ["FPS", "Shooter", "Action", "Story Rich", "Singleplayer", "Sci-fi", "Linear", "Atmospheric"],
    "shooter_competitivo": ["FPS", "Competitive", "PvP", "Shooter", "Multiplayer", "Team-Based", "Tactical", "eSports"],
    "battle_royale": ["Battle Royale", "PvP", "Shooter", "Multiplayer", "Free to Play", "Survival", "Third-Person Shooter"],
    "moba": ["MOBA", "PvP", "eSports", "Multiplayer", "Strategy", "Team-Based", "Free to Play", "Competitive"],
    "mmorpg": ["MMORPG", "Massive Multiplayer", "RPG", "Open World", "Fantasy", "Free to Play", "Co-op", "PvP"],
    "coop_accion": ["Online Co-Op", "Co-op", "Action", "Shooter", "Looter Shooter", "Multiplayer", "PvE", "Sci-fi"],
    "plataformas_precision": ["Precision Platformer", "Platformer", "Difficult", "2D", "Indie", "Great Soundtrack", "Singleplayer"],
    "carreras": ["Racing", "Driving", "Sports", "Simulation", "Multiplayer", "Singleplayer", "Competitive"],
    "sandbox_creativo": ["Sandbox", "Creative", "Building", "Physics", "Level Editor", "Co-op", "Multiplayer"],
    "inmersivo": ["Immersive Sim", "Stealth", "Atmospheric", "FPS", "Story Rich", "Sci-fi", "Singleplayer"],
    "space_sim": ["Space Sim", "Space", "Simulation", "Exploration", "Open World", "Trading", "Flight", "Multiplayer"],
    "party": ["Party Game", "Multiplayer", "Local Co-Op", "Funny", "Casual", "Family Friendly", "PvP"],
}
FILLER_TAGS = ["Indie", "Great Soundtrack", "Pixel Graphics", "Fantasy", "Sci-fi", "Atmospheric", "Funny",
               "2D", "3D", "Colorful", "Early Access", "Classic", "Dark", "Female Protagonist"]


def make_game(gid: int, archetype: str, rng: random.Random, **kw) -> Game:
    base = list(ARCHETYPES[archetype])
    # ruido: intercambiar algún orden, quitar 0-2 etiquetas, añadir 0-3 de relleno
    for _ in range(rng.randint(0, 2)):
        i = rng.randrange(1, len(base)); j = max(0, i - 1)
        base[i], base[j] = base[j], base[i]
    for _ in range(rng.randint(0, 2)):
        if len(base) > 4:
            base.pop(rng.randrange(2, len(base)))
    for t in rng.sample(FILLER_TAGS, rng.randint(0, 3)):
        if t not in base:
            base.append(t)
    n = int(rng.lognormvariate(7, 2))
    pos = int(n * min(0.98, max(0.3, rng.gauss(0.82, 0.1))))
    name = f"{archetype.replace('_', ' ').title()} {gid}"
    return Game(gid, name, base, reviews_pos=pos, reviews_total=n, **kw)


def make_catalog(n: int, seed: int = 1, junk: int = 0) -> list[Game]:
    rng = random.Random(seed)
    keys = list(ARCHETYPES)
    games = [make_game(i + 1, rng.choice(keys), rng) for i in range(n)]
    for k in range(junk):  # bandas sonoras, servidores, herramientas
        games.append(Game(n + k + 1, f"Soundtrack {k}", ["Soundtrack"], type=rng.choice(["soundtrack", "tool", "software"])))
    return games


class Persona:
    """Jugador sintético con gusto oculto."""

    def __init__(self, name: str, taste: dict, social_bias: float = 0.0, seed: int = 0):
        self.name = name
        self.taste = [taste.get(d, 0.0) for d in DIMS]
        self.social_bias = social_bias            # horas extra en multijugador sin que guste más
        self.rng = random.Random(seed)

    def true_enjoyment(self, g: Game, tag_map) -> float:
        f = build_features(g, tag_map)
        # El gusto verdadero mira las dimensiones con ruido individual por juego
        return sum(t * x for t, x in zip(self.taste, f.x)) + self.rng.gauss(0, 0.15)


def simulate_history(persona: Persona, games: list[Game], tag_map, *, frac_played=0.45,
                     opinions=6, seed=0) -> UserState:
    """Rellena horas/instalación/completado en `games` y devuelve un UserState con opiniones explícitas
    como las que daría en el onboarding (favoritos y no deseados de su biblioteca)."""
    rng = random.Random(seed)
    st = UserState()
    real = [g for g in games if g.type == "game"]
    enjoy = {g.id: persona.true_enjoyment(g, tag_map) for g in real}
    for g in real:
        f = build_features(g, tag_map)
        e = enjoy[g.id]
        g.installed = rng.random() < 0.25
        if rng.random() < frac_played:
            social = persona.social_bias if ("pvp" in f.modes or "online" in f.modes) else 0.0
            hours = max(0.2, math.exp(1.2 + 2.2 * e + rng.gauss(0, 0.8)) + social * rng.uniform(40, 120))
            g.hours = round(hours, 1)
            g.last_played_days = rng.uniform(0, 900)
            g.completed = e > 0.25 and f.attrs["rejugabilidad"] < 0.6 and rng.random() < 0.6
        else:
            g.hours = 0.0
    played = sorted([g for g in real if g.hours and g.hours >= 1], key=lambda g: -g.hours)[:40]
    by_true = sorted(played, key=lambda g: -enjoy[g.id])
    for g in by_true[: opinions // 2 + 1]:
        st.opinions[g.id] = "favorite"
    for g in by_true[-(opinions // 2):]:
        st.opinions[g.id] = "tried_disliked"
    return st, enjoy


PERSONAS = {
    "estratega": dict(gestion=1.0, puzle=0.5, construccion=0.4, combate=-0.3, competitividad=-0.6, relajacion=0.1),
    "explorador_narrativo": dict(exploracion=1.0, narrativa=0.9, puzle=0.4, combate=-0.4, competitividad=-0.8),
    "accion_roguelike": dict(combate=1.0, progresion=0.5, gestion=-0.6, narrativa=-0.3, relajacion=-0.5),
    "cozy": dict(relajacion=1.0, construccion=0.4, creatividad=0.5, combate=-0.8, competitividad=-0.8, supervivencia=-0.5),
    "competitivo_con_amigos": dict(competitividad=0.6, cooperacion=0.6, combate=0.6, narrativa=-0.3),
    "superviviente_constructor": dict(supervivencia=1.0, construccion=0.9, exploracion=0.6, competitividad=-0.5),
}
