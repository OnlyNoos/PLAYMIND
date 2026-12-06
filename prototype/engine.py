"""
PLAYMIND — Implementación de referencia del motor de recomendaciones.

Este archivo NO es el producto. Es la especificación ejecutable del Documento 02:
cada función lleva la sección del documento que implementa. Sirve para validar
que las fórmulas se comportan bien con bibliotecas sintéticas antes de portarlas
a Rust (core/recommendation). Si el documento y este código discrepan, es un bug
de uno de los dos y hay que corregirlo.

Sin dependencias externas: Python 3.10+ estándar.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from i18n import number, tr

DIMS = ["exploracion", "combate", "construccion", "gestion", "narrativa", "supervivencia",
        "puzle", "competitividad", "cooperacion", "creatividad", "progresion", "relajacion"]
ATTRS = ["intensidad", "complejidad", "dificultad", "sesion_larga", "rejugabilidad"]

DIM_LABEL = {
    "exploracion": "la exploración", "combate": "el combate", "construccion": "construir",
    "gestion": "la gestión", "narrativa": "las buenas historias", "supervivencia": "la supervivencia",
    "puzle": "resolver puzles", "competitividad": "competir", "cooperacion": "jugar en cooperativo",
    "creatividad": "crear libremente", "progresion": "sentir progresión", "relajacion": "las experiencias tranquilas",
}

DIM_REASONS = {   # tres maneras de decir lo mismo: cada juego usa una (estable), así la mano no suena a plantilla
    "exploracion": ["Te gusta explorar y aquí hay mucho que descubrir.",
                    "Tiene rincones de sobra para perderte, como a ti te gusta.",
                    "Es de los que premian curiosear, justo tu estilo."],
    "combate": ["Te gusta el combate y aquí es protagonista.",
                "Las peleas son el plato fuerte, y eso te va.",
                "Combate con chicha: de lo que más disfrutas."],
    "construccion": ["Te gusta construir y aquí podrás hacerlo a lo grande.",
                     "Levantar cosas desde cero es la gracia, y te encanta.",
                     "Construir es medio juego, y a ti eso te tira."],
    "gestion": ["Te gusta gestionar y este juego va de eso.",
                "Números, recursos y decisiones: tu terreno.",
                "Va de organizar y optimizar, como te gusta."],
    "narrativa": ["Te gustan las buenas historias y esta tiene peso.",
                  "La historia manda, y tú las disfrutas mucho.",
                  "Viene con trama de la que engancha, de las que buscas."],
    "supervivencia": ["Te gusta sobrevivir contra todo y aquí toca.",
                      "Aguantar con lo justo es la gracia, y te va.",
                      "Supervivencia pura, de la que disfrutas."],
    "puzle": ["Te gusta resolver puzles y aquí hay muchos.",
              "Te va a hacer pensar, y eso te gusta.",
              "Está lleno de acertijos, tu debilidad."],
    "competitividad": ["Te gusta competir y este juego va de eso.",
                       "Hay rivales a los que ganar, como a ti te gusta.",
                       "Es para picarse, y tú te picas a gusto."],
    "cooperacion": ["Te gusta jugar en cooperativo y aquí brilla.",
                    "Se disfruta mucho en compañía, tu forma favorita.",
                    "Pensado para jugar con gente, como te gusta."],
    "creatividad": ["Te gusta crear libremente y aquí hay espacio para ello.",
                    "Te deja crear a tu aire, y eso te encanta.",
                    "Hay sitio de sobra para tu creatividad."],
    "progresion": ["Te gusta sentir que progresas y aquí no para.",
                   "Subir de nivel y mejorar es constante, como te gusta.",
                   "Siempre hay algo que desbloquear, y eso te engancha."],
    "relajacion": ["Te gustan las experiencias tranquilas y esta lo es.",
                   "Es de los que relajan, justo lo que te va.",
                   "Sin prisas ni agobios, como a ti te gusta."],
}
DIM_REASON = {d: v[0] for d, v in DIM_REASONS.items()}     # compatibilidad: la primera variante


def dim_reason(dim: str, gid: int) -> str:
    v = DIM_REASONS[dim]
    return tr(v[(gid * 31 + DIMS.index(dim)) % len(v)])


def _ago(days: Optional[float]) -> str:
    if days is None:
        return tr('hace tiempo')
    if days < 60:
        if int(days) == 1:
            return tr("hace un día")
        return tr('hace {0} días', int(days))
    if days < 365:
        if int(days // 30) == 1:
            return tr("hace un mes")
        return tr('hace {0} meses', int(days // 30))
    y = days / 365
    return tr('hace más de un año') if y < 2 else tr('hace {0} años', int(y))


def _num(n: int) -> str:
    return number(n)

# ---------------------------------------------------------------------------
# §13 Parámetros por defecto (en el producto: archivo engine.toml)
# ---------------------------------------------------------------------------
DEFAULTS = {
    # §3 Representación
    "tag_rank_weights": [(5, 1.0), (10, 0.7), (20, 0.4)],   # (hasta rango, peso)
    "max_tags": 20,
    "confidence_tags_for_full": 4.0,
    "attr_prior_weight": 0.5,
    # §4 Perfil
    "explicit_signals": {          # señal s, peso alfa
        # Favoritos = la «alta baraja»: la señal más fuerte que da el jugador sin decirnos nada
        "favorite": (1.0, 2.5), "favorite_wish": (0.55, 0.8), "liked": (0.7, 1.35), "completed": (0.5, 0.8),
        "abandoned": (-0.4, 0.6), "disliked": (-0.8, 1.0), "tried_disliked": (-1.0, 1.0),
        "interest": (0.3, 0.4),
    },
    "implicit_min_hours": 1.0,
    "implicit_max_signal": 0.6,
    "implicit_alpha": 0.5,
    "implicit_href_min": 10.0,
    "implicit_href_percentile": 0.75,
    "social_discount": 0.5,
    "recency_floor": 0.6,
    "recency_days": 365.0,
    "baseline_prior": 0.3,
    "baseline_prior_weight": 10.0,
    "profile_lambda": 2.0,
    "profile_conf_lambda": 1.0,
    "explicit_pref_levels": {"love": 0.5, "like": 0.25, "dislike": -0.25, "hate": -0.5},
    "tag_lambda": 2.0,
    "tag_min_support": 2,
    # §5 Puntuación
    "weights": {"A": 52, "D": 12, "C": 22, "N": 10, "V": 8, "R": 3, "K": 12, "M": 6},
    "affinity_dim_share": 0.75,
    "affinity_gain": 2.0,
    "review_min": 20,
    "review_center": 0.70,
    "availability": {"installed": 1.0, "not_installed": 0.6, "unknown": 0.5},
    "recent_days": 14,
    "recent_generations": 5,
    # Penalizaciones (multiplicativas)
    "pen_played_24h": 0.85,
    "pen_shown_not_chosen": 0.75,        # elevado al cansancio de exposición (suma con olvido, ver library_io)
    "fatigue_halflife_days": 3.0,
    "fatigue_window_days": 14,
    "quick_redeal_s": 120,               # una mano sustituida en menos de 2 min apenas se ha mirado
    "quick_redeal_weight": 0.4,
    "roulette_impression_weight": 0.35,
    "roulette_temperature": 7.0,         # azar en la elección de casillas: más alto, más variado
    "pen_not_interested": 0.5,
    "not_interested_exclude_after": 2,
    "pen_tag_avoid": 0.5,
    "completed_floor": 0.2,
    "bonus_saved": 1.10,
    # §8 Selección
    "slot1_min_conf": 0.4,
    "mmr_gamma": 0.09,
    "max_sim_slot2": 0.75,
    "max_sim_slot3": 0.75,
    "discovery_min_novelty": 0.8,
    "discovery_min_affinity": 0.52,
    "discovery_weights": {"A": 52, "D": 7, "N": 22, "U": 4, "V": 7, "R": 4, "K": 14},
    # §5.8 Intuición colaborativa («Más como este» de Steam): K
    "collab_rank_halflife": 10.0,        # el puesto 10 de la lista pesa la mitad que el 1
    "collab_scale": 3.0,                 # calibrado con la biblioteca real: con 1,2 la mitad saturaba a 1,0
    "explain_min_collab": 0.62,
    "explain_min_tag_q": 0.15,
    # §5.9 Momento: hacia dónde van tus partidas de las últimas 2 semanas: M
    "momentum_min_hours": 1.0,
    # §7.6 Contexto implícito (la hora): pesa menos que el Mood declarado
    "implicit_context_weight": 8,
    # §7 Mood: primero lo que te gusta, luego lo que encaja hoy
    "mood_affinity_gate_quantile": 0.5,
    "mood_overshoot_tolerance": 0.15,   # cuánto más puede exigir el juego de lo que ofreces hoy
    "mood_overshoot_strength": 0.8,
    "short_session_minutes": 60,
    # §9 Explicaciones
    "label_thresholds": [(0.75, "Muy buena coincidencia"), (0.60, "Buena coincidencia")],  # sobre A, no sobre S
    "explain_min_pref": 0.15,
    "explain_min_dev": 0.10,
    "anchor_min_sim": 0.6,
    "anchor_min_signal": 0.5,
    "uncertain_conf": 0.3,
    # §8.5 Continuar
    # §8.6 Ruleta (modo 02)
    "roulette_size": 8,
    "roulette_pool": 40,
    "roulette_gamma": 0.15,
    "roulette_max_sim": 0.80,
    "continue_enabled": True,
    "continue_min_hours_2wks": 1.0,
}


def load_tag_map(path: Optional[Path] = None) -> dict:
    path = path or Path(__file__).with_name("tag_map.json")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Modelo de datos
# ---------------------------------------------------------------------------
@dataclass
class Game:
    id: int
    name: str
    tags: list[str]                       # etiquetas ordenadas por votos (más votada primero)
    type: str = "game"
    installed: Optional[bool] = None      # None = desconocido (nunca se interpreta como False)
    hours: Optional[float] = None         # None = desconocido (nunca se interpreta como 0)
    last_played_days: Optional[float] = None
    hours_2wks: Optional[float] = None    # horas en las últimas 2 semanas (Steam lo da en local)
    completed: bool = False
    reviews_pos: int = 0
    reviews_total: int = 0
    descriptors: list[int] = field(default_factory=list)
    franchise: Optional[str] = None
    content_reviewed_ok: bool = False     # el usuario revisó un caso dudoso y lo permitió
    dim_overrides: dict = field(default_factory=dict)
    similar: list = field(default_factory=list)   # «Más como este» de Steam (ids), por relevancia
    session_minutes: Optional[int] = None
    session_effort: Optional[str] = None
    installed_launchable: Optional[bool] = None
    collections: tuple[str, ...] = ()
    service_unavailable: bool = False


@dataclass
class Features:
    x: list[float]          # 12 dimensiones en [0,1]
    attrs: dict             # 5 atributos en [0,1]
    modes: set
    conf: float             # confianza de la ficha [0,1]
    tag_w: dict             # etiqueta -> peso por rango
    content: str            # "ok" | "exclude" | "review"
    franchise: Optional[str]
    verified_modes: set = field(default_factory=set)


@dataclass
class UserState:
    opinions: dict = field(default_factory=dict)        # gid -> clave de explicit_signals
    explicit_prefs: dict = field(default_factory=dict)  # dim -> love|like|dislike|hate
    tag_rules: dict = field(default_factory=dict)       # etiqueta -> avoid|never
    blocked: set = field(default_factory=set)
    hidden: set = field(default_factory=set)            # ocultos en Steam: el usuario ya los apartó
    never_again: set = field(default_factory=set)
    replay_wanted: set = field(default_factory=set)
    not_interested: dict = field(default_factory=dict)  # gid -> veces
    skip_today: set = field(default_factory=set)        # «hoy no me apetece» (caduca en 24 h)
    saved: set = field(default_factory=set)
    shown_not_chosen: dict = field(default_factory=dict)  # gid -> cansancio de exposición (veces vistas, con olvido)
    recent_shown: list = field(default_factory=list)    # gids mostrados en las últimas N generaciones
    session_excluded: set = field(default_factory=set)  # «otra recomendación» en esta sesión
    declared_played: set = field(default_factory=set)   # «ya lo he jugado» sin opinión
    only_installed: bool = False


@dataclass
class Context:  # §7 Mood Gaming (fase 2). Todos los campos en [0,1] salvo indicación.
    energy: Optional[float] = None
    concentration: Optional[float] = None
    minutes: Optional[int] = None
    social: Optional[str] = None            # solo | coop | pvp
    motivation: dict = field(default_factory=dict)  # dim -> peso [0,1]
    familiarity: Optional[str] = None       # known | new | surprise
    implicit: bool = False                  # deducido de la hora, no declarado: pesa poco y no filtra
    reason: Optional[str] = None            # frase para la explicación («Es tarde…»)
    ready_only: bool = False


# ---------------------------------------------------------------------------
# §3 Representación de cada juego
# ---------------------------------------------------------------------------
def _rank_weight(rank: int, cfg) -> float:
    for limit, w in cfg["tag_rank_weights"]:
        if rank < limit:
            return w
    return 0.0


def _noisy_or(values: list[float]) -> float:
    p = 1.0
    for v in values:
        p *= (1.0 - max(0.0, min(1.0, v)))
    return 1.0 - p


_FRANCHISE_RE = re.compile(r"\s*(?:[:\-–—]\s.*|\s+(?:\d+|[ivx]+)(?:\s.*)?)$", re.IGNORECASE)


def franchise_of(name: str) -> str:
    """Heurística: 'Dark Souls III' -> 'dark souls'; 'Hades II' -> 'hades'."""
    base, prev = name.strip(), None
    while base != prev:                      # «Final Fantasy XV: Windows Edition» → «Final Fantasy XV» → «Final Fantasy»
        prev, base = base, _FRANCHISE_RE.sub("", base).strip()
    return re.sub(r"[^a-z0-9 ]", "", (base or name).lower()).strip()


def q_ignore_of(tag_map: dict) -> frozenset:
    return frozenset((tag_map.get("q_ignore") or {}).get("tags", []))


def build_features(g: Game, tag_map: dict, cfg=DEFAULTS) -> Features:
    table = tag_map["tags"]
    pos = {k: [] for k in DIMS + ATTRS}
    neg = {k: [] for k in DIMS + ATTRS}
    attr_acc = {k: [] for k in ATTRS}
    tag_w, mapped_w = {}, 0.0
    mode_tags = tag_map["mode_tags"]
    modes = {mode_tags[tag] for tag in g.tags if tag in mode_tags}
    for rank, tag in enumerate(g.tags[: cfg["max_tags"]]):
        w = _rank_weight(rank, cfg)
        tag_w[tag] = w
        if tag not in table:
            continue
        if table[tag]:
            mapped_w += w
        for k, m in table[tag].items():
            if k in ATTRS:
                attr_acc[k].append((w, 0.5 + 0.5 * m))
            else:
                (pos if m >= 0 else neg)[k].append(w * abs(m))
    x = [_noisy_or(pos[k]) * (1.0 - _noisy_or(neg[k])) for k in DIMS]
    # Atributos = NIVELES, no presencia: media ponderada de lo que sugiere cada etiqueta,
    # contraída hacia 0,5 (§3.3). El noisy-OR los saturaba (un city builder salía «muy complejo»).
    attrs = {}
    for k in ATTRS:
        lv = attr_acc[k]
        sw = sum(w for w, _ in lv)
        attrs[k] = (sum(w * l for w, l in lv) + cfg["attr_prior_weight"] * 0.5) / (sw + cfg["attr_prior_weight"])
    for k, v in g.dim_overrides.items():          # la corrección del usuario manda
        if k in DIMS:
            x[DIMS.index(k)] = v / 5.0
        elif k in ATTRS:
            attrs[k] = v / 5.0
    conf = min(1.0, mapped_w / cfg["confidence_tags_for_full"])
    if g.dim_overrides:
        conf = max(conf, 0.8)
    # §6.2 contenido
    rules = tag_map["content_rules"]
    top = lambda n: set(g.tags[:n])
    if set(g.descriptors) & set(rules["exclude_descriptors"]) or \
            top(rules["exclude_tags"]["top_n"]) & set(rules["exclude_tags"]["tags"]):
        content = "exclude"
    elif top(rules["review_tags"]["top_n"]) & set(rules["review_tags"]["tags"]) and not g.content_reviewed_ok:
        content = "review"
    else:
        content = "ok"
    return Features(x, attrs, modes or {"solo"}, conf, tag_w, content, g.franchise or franchise_of(g.name), modes)


def similarity(fa: Features, fb: Features) -> float:
    """§8.1 sim = 0.7·cos(x) + 0.3·Jaccard ponderado de etiquetas; misma franquicia = 1."""
    if fa.franchise and fa.franchise == fb.franchise:
        return 1.0
    dot = sum(a * b for a, b in zip(fa.x, fb.x))
    na = math.sqrt(sum(a * a for a in fa.x)); nb = math.sqrt(sum(b * b for b in fb.x))
    cos = dot / (na * nb) if na > 0 and nb > 0 else 0.0
    keys = set(fa.tag_w) | set(fb.tag_w)
    inter = sum(min(fa.tag_w.get(k, 0), fb.tag_w.get(k, 0)) for k in keys)
    union = sum(max(fa.tag_w.get(k, 0), fb.tag_w.get(k, 0)) for k in keys)
    jac = inter / union if union else 0.0
    return 0.7 * cos + 0.3 * jac


# ---------------------------------------------------------------------------
# §4 Perfil del jugador
# ---------------------------------------------------------------------------
@dataclass
class Profile:
    mu: list[float]
    P: list[float]          # afinidad por dimensión [-1,1] (incluye capa explícita)
    conf: list[float]       # confianza por dimensión [0,1]
    Q: dict                 # afinidad por etiqueta [-1,1]
    evidence: dict          # gid -> (s, alfa, origen)
    href: float


def _percentile(vals, p):
    if not vals:
        return 0.0
    v = sorted(vals); i = (len(v) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def is_social_dominant(f: Features) -> bool:
    return ("pvp" in f.modes or "online" in f.modes) and "solo" not in f.modes


COLLECTION_ARCHIVE = re.compile(r"(?:[a-z0-9]+[ _.-]+)?(?:archivad[oa]s?|descartad[oa]s?|ocult[oa]s?|muert[oa]s?|abandonad[oa]s?)")


def archived_collection(g: Game) -> bool:
    return any(COLLECTION_ARCHIVE.fullmatch(name.casefold()) for name in g.collections)


def game_evidence(g: Game, f: Features, st: UserState, href: float, cfg=DEFAULTS):
    """§4.2 Señal s ∈ [-1,1] y peso α de un juego. Lo explícito sustituye a lo implícito."""
    op = st.opinions.get(g.id)
    if op is None and g.completed:
        op = "completed"
    if g.type != "game" or (g.id in st.hidden or g.id in st.blocked or g.id in st.never_again) and op not in (
            "disliked", "tried_disliked", "abandoned"):
        return None
    if op is not None:
        s, a = cfg["explicit_signals"][op]
        return s, a, "explicit"
    if archived_collection(g):
        return None
    if g.hours is None or g.hours < cfg["implicit_min_hours"]:
        return None
    e = min(1.0, math.log1p(g.hours) / math.log1p(3 * href))
    s = cfg["implicit_max_signal"] * e
    a = cfg["implicit_alpha"] * (0.55 + 1.45 * e)
    if is_social_dominant(f):
        a *= cfg["social_discount"]
    if g.last_played_days is not None:
        a *= cfg["recency_floor"] + (1 - cfg["recency_floor"]) * math.exp(-g.last_played_days / cfg["recency_days"])
    return s, a, "implicit"


def build_profile(games: list[Game], feats: dict, st: UserState, cfg=DEFAULTS,
                  q_ignore: frozenset = frozenset()) -> Profile:
    relevant = [g for g in games if g.type == "game" and g.id not in st.hidden and g.id not in st.blocked]
    played = [g.hours for g in relevant if g.hours is not None and g.hours >= cfg["implicit_min_hours"]]
    href = max(cfg["implicit_href_min"], _percentile(played, cfg["implicit_href_percentile"]))
    # Línea base μ: media de la biblioteca contraída hacia un prior (§4.3)
    k0, p0 = cfg["baseline_prior_weight"], cfg["baseline_prior"]
    sw = sum(feats[g.id].conf for g in relevant)
    mu = [(sum(feats[g.id].conf * feats[g.id].x[i] for g in relevant) + k0 * p0) / (sw + k0) for i in range(len(DIMS))]
    num = [0.0] * len(DIMS); W = [0.0] * len(DIMS); den = cfg["profile_lambda"]
    evidence = {}
    tag_acc = {}
    for g in games:
        f = feats[g.id]
        ev = game_evidence(g, f, st, href, cfg)
        if ev is None:
            continue
        s, a, origin = ev
        evidence[g.id] = ev
        # Una opinión sobre un juego sin clasificar no enseña nada sobre dimensiones (conf = 0):
        # el peso para el perfil se escala por la confianza de la ficha. La evidencia sí cuenta para D.
        a = a * f.conf
        if a == 0:
            continue
        den += a * abs(s)
        for i in range(len(DIMS)):
            dev = f.x[i] - mu[i]
            num[i] += a * s * dev
            W[i] += a * abs(s) * abs(dev)
        for t, w in list(f.tag_w.items())[:10]:
            if t in q_ignore:
                continue
            acc = tag_acc.setdefault(t, [0.0, 0.0, 0])
            acc[0] += a * s * w; acc[1] += a * w; acc[2] += 1
    P = [max(-1.0, min(1.0, 2.0 * num[i] / den)) for i in range(len(DIMS))]
    conf = [W[i] / (W[i] + cfg["profile_conf_lambda"]) for i in range(len(DIMS))]
    # Capa 1: preferencias explícitas (§4.4)
    for d, lvl in st.explicit_prefs.items():
        if d not in DIMS or lvl not in cfg["explicit_pref_levels"]:
            continue
        i = DIMS.index(d)
        P[i] = max(-1.0, min(1.0, P[i] + cfg["explicit_pref_levels"][lvl]))
        conf[i] = max(conf[i], 0.8)
    # Afinidad por etiqueta como «lift» sobre la señal media (§4.5)
    tot_s = sum(e[0] * e[1] for e in evidence.values()); tot_a = sum(e[1] for e in evidence.values())
    mean_s = tot_s / tot_a if tot_a else 0.0
    Q = {}
    for t, (sa, aa, n) in tag_acc.items():
        if n < cfg["tag_min_support"] or aa == 0:
            continue
        Q[t] = max(-1.0, min(1.0, (sa / aa - mean_s) * n / (n + cfg["tag_lambda"])))
    return Profile(mu, P, conf, Q, evidence, href)


# ---------------------------------------------------------------------------
# §6 Filtros duros
# ---------------------------------------------------------------------------
def exclusion_reason(g: Game, f: Features, st: UserState, cfg=DEFAULTS) -> Optional[str]:
    if g.type != "game":                     return "no_es_juego"
    if g.service_unavailable:               return "servicio_cerrado"
    if g.id in st.blocked:                   return "bloqueado"
    if g.id in st.hidden:                    return "oculto_en_steam"
    if f.content == "exclude":               return "contenido_excluido"
    if f.content == "review":                return "pendiente_clasificacion"
    if any(st.tag_rules.get(t) == "never" for t in g.tags[:10]): return "regla_usuario"
    if st.opinions.get(g.id) == "tried_disliked": return "no_le_gusto"
    if g.id in st.never_again:               return "no_volver_a_recomendar"
    if (archived_collection(g) and g.id not in st.replay_wanted and g.id not in st.saved
            and st.opinions.get(g.id) not in ("favorite", "favorite_wish", "liked", "interest")):
        return "coleccion_archivada"
    if st.not_interested.get(g.id, 0) >= cfg["not_interested_exclude_after"]: return "no_le_interesa"
    if g.id in st.skip_today:                return "hoy_no"
    if g.id in st.session_excluded:          return "ya_mostrado_en_sesion"
    if st.only_installed and g.installed is not True: return "no_instalado"
    return None


# ---------------------------------------------------------------------------
# §5 Puntuación
# ---------------------------------------------------------------------------
@dataclass
class Scored:
    game: Game
    S: float
    parts: dict
    mult: float
    contrib: list           # contribución por dimensión a la afinidad
    novelty: float
    uncertainty: float
    grounded: bool = False


def _wilson_lower(pos: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    p = pos / n
    return (p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / (1 + z * z / n)


def novelty_of(g: Game, st: UserState, D: float) -> float:
    if g.completed or st.opinions.get(g.id) == "completed":
        return 0.1
    h = g.hours
    if g.id in st.declared_played and not h:
        return 0.3
    if h is None:
        return 0.7 if st.opinions.get(g.id) is None else 0.3      # desconocido ≠ cero
    if h == 0:
        return 1.0
    if h < 2 and st.opinions.get(g.id) not in ("disliked", "abandoned"):
        return 0.8
    if g.last_played_days is not None and g.last_played_days > 180 and D >= 0.6:
        return 0.6                                                 # reencuentro con un olvidado
    return 0.3


def context_match(g: Game, f: Features, ctx: Optional[Context]) -> Optional[float]:
    """§7 Adecuación al contexto. None = sin contexto (el peso se redistribuye)."""
    if ctx is None:
        return None
    parts = []
    personal = PERSONAL_EFFORT.get(g.session_effort)
    if ctx.energy is not None:
        parts.append((1.0, 1 - abs(ctx.energy - (f.attrs["intensidad"] if personal is None else personal))))
    if ctx.concentration is not None:
        k = f.attrs["complejidad"] if personal is None else personal
        parts.append((1.0, max(0.0, 1 - max(0.0, k - ctx.concentration) - 0.3 * max(0.0, ctx.concentration - k))))
    if ctx.minutes is not None:
        want_long = min(1.0, ctx.minutes / 120)
        time_fit = min(1.0, ctx.minutes / g.session_minutes) if g.session_minutes else 1 - max(0.0, f.attrs["sesion_larga"] - want_long)
        parts.append((1.0, time_fit))
    if ctx.social is not None:
        parts.append((1.2, 1.0 if ctx.social in f.verified_modes else 0.0 if f.verified_modes else 0.5))
    if ctx.motivation:
        tot = sum(ctx.motivation.values())
        m = sum(w * f.x[DIMS.index(d)] for d, w in ctx.motivation.items()) / tot if tot else 0.5
        parts.append((1.2, m))
    if not parts:
        return None
    return sum(w * v for w, v in parts) / sum(w for w, _ in parts)


def short_session(ctx: Optional[Context], cfg=DEFAULTS) -> bool:
    return bool(ctx and not ctx.implicit and ctx.minutes is not None and 0 < ctx.minutes <= cfg.get("short_session_minutes", 60))


def fits_length(f: Features, ctx: Context, g: Optional[Game] = None) -> bool:
    if g is not None and g.session_minutes and ctx.minutes is not None:
        return g.session_minutes <= ctx.minutes
    return ctx.minutes is None or f.attrs["sesion_larga"] <= min(1.0, ctx.minutes / 120 + 0.25)


PERSONAL_EFFORT = {"light": 0.22, "medium": 0.56, "heavy": 0.84}


def mood_load_excess(f: Features, ctx: Context, g: Optional[Game] = None) -> float:
    offered = ((ctx.energy, "intensidad"), (ctx.concentration, "complejidad"))
    personal = PERSONAL_EFFORT.get(g.session_effort) if g else None
    return max((max(0.0, (f.attrs[attr] if personal is None else personal) - value)
                for value, attr in offered if value is not None), default=0.0)


def ready_for_short_session(s: Scored, f: Features, ctx: Context, affinity_floor: float) -> bool:
    return (s.game.installed is True and s.game.installed_launchable is not False and fits_length(f, ctx, s.game)
            and mood_load_excess(f, ctx, s.game) <= 0.20 and s.parts["C"] >= 0.58
            and (s.parts["A"] >= affinity_floor or s.parts["D"] >= 0.74))


def matches_familiarity(s: Scored, st: UserState, ctx: Context) -> bool:
    g = s.game
    played = (g.hours or 0) > 0 or g.id in st.declared_played or st.opinions.get(g.id) in ("favorite", "liked", "completed")
    if ctx.familiarity == "known":
        return played
    return not played and (g.hours == 0 or st.opinions.get(g.id) == "favorite_wish")


def collab_signal(games: list[Game], prof: Profile, cfg=DEFAULTS) -> dict:
    """§5.8 Afinidad colectiva. Para cada juego que te gusta (evidencia positiva) Steam sabe qué otros
    juegos le gustan a la misma gente. Si alguno está en tu biblioteca, suma; si viene de un juego que no
    te gustó, resta. Devuelve gid -> (bruto, semilla que más aportó). Capta gustos que las etiquetas no ven."""
    ids = {g.id for g in games}
    acc: dict = {}
    hl = cfg["collab_rank_halflife"]
    for seed in games:
        ev = prof.evidence.get(seed.id)
        if ev is None or not seed.similar or ev[0] == 0 or (0 < ev[0] < 0.65 and (seed.hours or 0) < 3):
            continue
        w_seed = ev[0] * min(1.0, ev[1])
        for rank, c in enumerate(seed.similar):
            if c not in ids or c == seed.id:
                continue
            w = w_seed / (1.0 + rank / hl)
            raw, best = acc.get(c, (0.0, None))
            if w > 0 and (best is None or w > best[1]):
                best = (seed, w)
            acc[c] = (raw + w, best)
    return acc


def momentum_vector(games: list[Game], feats: dict, prof: Profile, cfg=DEFAULTS) -> Optional[tuple]:
    """§5.9 Hacia dónde tiran tus partidas de las últimas 2 semanas (desviación sobre μ) y qué juego pesa más."""
    act = [(g, g.hours_2wks) for g in games if (g.hours_2wks or 0) >= cfg["momentum_min_hours"] and feats[g.id].conf > 0]
    if not act:
        return None
    tot = sum(h for _, h in act)
    v = [sum(h * (feats[g.id].x[i] - prof.mu[i]) for g, h in act) / tot for i in range(len(DIMS))]
    if math.sqrt(sum(a * a for a in v)) < 0.05:
        return None
    return v, max(act, key=lambda t: t[1])[0]


@dataclass
class TasteMatch:
    seed: Optional[Game] = None
    tags: tuple[str, ...] = ()
    strength: float = 0.0
    collection: Optional[str] = None
    members: tuple[Game, ...] = ()


def taste_matches(games: list[Game], feats: dict, prof: Profile, st: UserState, ignore: frozenset):
    """Cruza los géneros y estilos concretos de cada ficha con referencias jugadas del perfil."""
    references, collections = [], {}
    for g in games:
        ev = prof.evidence.get(g.id)
        if ev is None or ev[0] <= 0:
            continue
        op = st.opinions.get(g.id)
        explicit = op in ("favorite", "liked", "completed")
        hours = g.hours or 0
        if not explicit and (ev[2] != "implicit" or hours < 4):
            continue
        strength = min(1.0, math.log1p(hours) / math.log1p(3 * prof.href))
        if is_social_dominant(feats[g.id]):
            strength *= 0.76
        strength = max(strength, {"favorite": 1.0, "liked": 0.86, "completed": 0.67}.get(op, 0))
        references.append((strength, g))
        if op in ("favorite", "liked") and (hours >= 2 or g.id in st.declared_played):
            for name in g.collections:
                # Las carpetas de archivo no describen lo que quieres volver a jugar.
                if not COLLECTION_ARCHIVE.fullmatch(name.casefold()):
                    collections.setdefault(name, []).append((strength, g))
    references.sort(key=lambda pair: (-pair[0], -(pair[1].hours or 0), pair[1].id))
    by_franchise = Counter()
    anchors = []
    for strength, g in references:
        franchise = feats[g.id].franchise
        if by_franchise[franchise] >= 2 or not feats[g.id].tag_w:
            continue
        by_franchise[franchise] += 1
        anchors.append((strength, g))
        if len(anchors) == 36:
            break
    ignored = ignore | {"Action", "Adventure", "Casual", "3D", "2D"}
    tags = {g.id: {tag: w for tag, w in list(feats[g.id].tag_w.items())[:14] if tag not in ignored}
            for g in games if g.type == "game"}
    counts = Counter(tag for weights in tags.values() for tag in weights)
    rarity = {tag: 1 + math.log((len(tags) + 10) / (count + 10)) for tag, count in counts.items()}
    vectors = {gid: {tag: weight * rarity[tag] for tag, weight in weights.items()} for gid, weights in tags.items()}
    norms = {gid: math.sqrt(sum(w * w for w in weights.values())) for gid, weights in vectors.items()}
    dim_norm = {gid: math.sqrt(sum(x * x for x in f.x)) for gid, f in feats.items()}
    members = {name: tuple(g for _, g in sorted(group, key=lambda a: (-a[0], -(a[1].hours or 0), a[1].id)))
               for name, group in collections.items() if len(group) >= 2}
    out = {}
    for g in games:
        if g.type != "game":
            continue
        vector = vectors[g.id]
        links = []
        if vector:
            for strength, ref in anchors:
                if ref.id == g.id:
                    continue
                other = vectors[ref.id]
                shared = vector.keys() & other.keys()
                if not shared:
                    continue
                tag_sim = sum(vector[t] * other[t] for t in shared) / (norms[g.id] * norms[ref.id])
                dim_den = dim_norm[g.id] * dim_norm[ref.id]
                dim_sim = sum(a * b for a, b in zip(feats[g.id].x, feats[ref.id].x)) / dim_den if dim_den else 0
                if tag_sim < (0.50 if len(shared) == 1 else 0.24) or (len(shared) == 1 and dim_sim < 0.60):
                    continue
                link = (0.75 * tag_sim + 0.25 * dim_sim) * (0.40 + 0.60 * strength)
                links.append((link, ref, tuple(sorted(shared, key=lambda t: (-vector[t] * other[t], t))[:2])))
        links.sort(key=lambda row: (-row[0], row[1].id))
        link, seed, shared = links[0] if links else (0.0, None, ())
        if seed:
            other_style = next((w for w, ref, _ in links[1:] if feats[ref.id].franchise != feats[seed.id].franchise), 0)
            link = min(1.0, link + 0.12 * other_style)
        group, examples = None, ()
        for name in g.collections:
            peers = tuple(ref for ref in members.get(name, ()) if ref.id != g.id)
            if len(peers) >= 2 and len(peers) > len(examples):
                group, examples = name, peers
        if group or link >= 0.28:
            out[g.id] = TasteMatch(seed, shared, link, group, examples[:2])
    return out, sum(strength >= 0.5 for strength, g in references if feats[g.id].tag_w or g.similar or g.collections)


@dataclass
class Signals:   # todo lo que se calcula una vez por generación
    feats: dict
    prof: Profile
    collab: dict
    momentum: Optional[tuple]
    has_collab: bool
    matches: dict[int, TasteMatch]
    reference_count: int


def prepare(games: list[Game], st: UserState, tag_map: dict, cfg=DEFAULTS) -> Signals:
    feats = {g.id: build_features(g, tag_map, cfg) for g in games}
    ignored = q_ignore_of(tag_map)
    prof = build_profile(games, feats, st, cfg, ignored)
    collab = collab_signal(games, prof, cfg)
    matches, refs = taste_matches(games, feats, prof, st, ignored)
    return Signals(feats, prof, collab, momentum_vector(games, feats, prof, cfg), bool(collab), matches, refs)


SYNTH_BASE = 2_000_000_000   # ids de juegos sin ficha de Steam (Riot, exclusivos…): no salen en «Más como este»


def score_game(g: Game, f: Features, prof: Profile, st: UserState, feats: dict,
               recent_ids: list, ctx: Optional[Context], cfg=DEFAULTS,
               weights: Optional[dict] = None, sig: Optional[Signals] = None) -> Scored:
    W = dict(weights or cfg["weights"])
    if ctx is not None and ctx.implicit and "C" in W:
        W["C"] = cfg["implicit_context_weight"]
    # A — afinidad
    xt = [f.x[i] - prof.mu[i] for i in range(len(DIMS))]
    contrib = [prof.P[i] * xt[i] for i in range(len(DIMS))]
    a_dim = 0.5 + 0.5 * math.tanh(cfg["affinity_gain"] * sum(contrib))
    qs = [prof.Q[t] * w for t, w in list(f.tag_w.items())[:10] if t in prof.Q]
    a_tag = 0.5 + 0.5 * math.tanh(cfg["affinity_gain"] * (sum(qs) / len(qs))) if qs else 0.5
    sh = cfg["affinity_dim_share"]
    A = sh * a_dim + (1 - sh) * a_tag
    A = 0.5 + f.conf * (A - 0.5)                  # ficha pobre -> neutral
    profile_fit = A
    # D — evidencia de disfrute de ESTE juego
    ev = prof.evidence.get(g.id)
    if ev is not None and ev[0] != 0:
        D = 0.5 + 0.5 * ev[0]
    elif g.reviews_total >= cfg["review_min"]:
        q = _wilson_lower(g.reviews_pos, g.reviews_total)
        D = min(0.8, max(0.2, 0.5 + 0.6 * (q - cfg["review_center"])))
    else:
        D = 0.5
    # C — contexto
    C = context_match(g, f, ctx)
    if ctx is not None and ctx.familiarity == "new":
        W["N"] = W.get("N", 0) * 2
    elif ctx is not None and ctx.familiarity == "known":
        W["N"] = 0; W["D"] = W.get("D", 0) * 1.5
    # N — descubrimiento
    N = novelty_of(g, st, D)
    # V — disponibilidad
    av = cfg["availability"]
    V = av["installed"] if g.installed is True else av["not_installed"] if g.installed is False else av["unknown"]
    # R — variedad frente al historial reciente
    sims = [similarity(f, feats[r]) for r in recent_ids if r != g.id and r in feats]
    R = 1 - max(sims) if sims else 1.0
    # U — incertidumbre (solo la usa el hueco de descubrimiento)
    sx = sum(f.x)
    U = sum(f.x[i] * (1 - prof.conf[i]) for i in range(len(DIMS))) / sx if sx > 0 else 0.5
    # K — intuición colectiva (None si no hay datos: el peso se reparte, no castiga a Riot ni exclusivos)
    K = None
    if sig is not None and sig.has_collab and g.id < SYNTH_BASE:
        raw = sig.collab.get(g.id, (0.0, None))[0]
        K = 0.5 + 0.5 * math.tanh(raw / cfg["collab_scale"])
    match = sig.matches.get(g.id) if sig else None
    related = match.strength if match else 0.0
    own = ev is not None and ev[0] > 0 and (ev[2] == "explicit" or (g.hours or 0) >= 5)
    graph_link = sig.collab.get(g.id, (0.0, None)) if sig else (0.0, None)
    grounded = bool(own or g.id in st.saved or profile_fit >= 0.58 or related >= 0.37
                    or (match and match.collection) or (graph_link[0] >= 0.18 and graph_link[1]))
    if match:
        A += (1 - A) * (0.60 * related + (0.16 if match.collection else 0))
    if graph_link[1]:
        A += (1 - A) * 0.46 * math.tanh(max(0.0, graph_link[0]))
    if st.opinions.get(g.id) == "favorite":
        A = max(A, 0.78)
    # M — momento: encaja con hacia dónde van tus partidas de estas semanas
    M = None
    if sig is not None and sig.momentum is not None:
        v = sig.momentum[0]
        xt = [f.x[i] - prof.mu[i] for i in range(len(DIMS))]
        na = math.sqrt(sum(a * a for a in v)); nb = math.sqrt(sum(b * b for b in xt))
        M = 0.5 + 0.5 * (sum(a * b for a, b in zip(v, xt)) / (na * nb)) if na > 0 and nb > 0 else 0.5
        M = 0.5 + f.conf * (M - 0.5)
    parts = {"A": A, "D": D, "C": C, "N": N, "V": V, "R": R, "U": U, "K": K, "M": M}
    active = {k: w for k, w in W.items() if w > 0 and parts.get(k) is not None}
    base = sum(w * parts[k] for k, w in active.items()) / sum(active.values())
    # Penalizaciones multiplicativas (§5.7)
    m = 1.0
    if g.last_played_days is not None and g.last_played_days < 1:
        m *= cfg["pen_played_24h"]
    m *= cfg["pen_shown_not_chosen"] ** st.shown_not_chosen.get(g.id, 0)
    m *= cfg["pen_not_interested"] ** st.not_interested.get(g.id, 0)
    for t in g.tags[:10]:
        if st.tag_rules.get(t) == "avoid":
            m *= cfg["pen_tag_avoid"]
    if (g.completed or st.opinions.get(g.id) == "completed") and g.id not in st.replay_wanted:
        m *= cfg["completed_floor"] + (1 - cfg["completed_floor"]) * f.attrs["rejugabilidad"]
    if g.id in st.saved:
        m *= cfg["bonus_saved"]
    if ctx is not None and not ctx.implicit:
        # §7.4 Exceso de exigencia: si el juego pide claramente más energía o concentración de la que
        # tienes hoy, se penaliza de forma multiplicativa (no se compensa con afinidad).
        tol, k = cfg["mood_overshoot_tolerance"], cfg["mood_overshoot_strength"]
        for offered, demanded in ((ctx.concentration, f.attrs["complejidad"]), (ctx.energy, f.attrs["intensidad"])):
            if offered is not None:
                m *= 1 - k * max(0.0, demanded - offered - tol)
        if ctx.social and ctx.social not in f.verified_modes:
            m *= 0.62 if f.verified_modes else 0.78
        if ctx.minutes is not None and not fits_length(f, ctx, g):
            m *= 0.60 if g.session_minutes else 0.75
        if g.session_effort and mood_load_excess(f, ctx, g) > 0.20:
            m *= 0.72
    S = min(100.0, 100.0 * base * m)
    return Scored(g, S, parts, m, contrib, N, U, grounded)


def keep_personal_matches(scored, signals, excluded, keep=()):
    if signals.reference_count < 3:
        return scored
    kept = {gid for _, gid in keep}
    filtered = [s for s in scored if s.grounded or s.game.id in kept]
    if len(filtered) < len(scored):
        excluded["sin_afinidad"] = len(scored) - len(filtered)
    return filtered


# ---------------------------------------------------------------------------
# §8 Selección y diversidad
# ---------------------------------------------------------------------------
@dataclass
class Recommendation:
    slot: str
    scored: Scored
    label: str
    reasons: list
    now: list
    warnings: list
    keys: list = field(default_factory=list)   # clave de cada razón (para no repetir motivos en una mano)


@dataclass
class Result:
    recs: list
    excluded: dict          # motivo -> número de juegos
    notices: list           # avisos de incertidumbre / catálogo parcial
    continue_game: Optional[Game] = None   # §8.5 «Continuar con X» (fuera de los tres huecos)
    requested_mode_unavailable: bool = False


def recommend(games: list[Game], st: UserState, tag_map: dict, ctx: Optional[Context] = None,
              cfg=DEFAULTS, partial_catalog: bool = False, keep: Optional[list] = None,
              opening_avoid: Optional[set] = None, recent_openings: Optional[set] = None) -> Result:
    """keep: [(hueco, gid)] cartas que se quedan en la mesa (al descartar una, las otras no cambian)."""
    sig = prepare(games, st, tag_map, cfg)
    feats, prof = sig.feats, sig.prof
    recent_ids = list(dict.fromkeys(
        [g.id for g in games if g.last_played_days is not None and g.last_played_days <= cfg["recent_days"]]
        + st.recent_shown))
    excluded, cands = {}, []
    for g in games:
        r = exclusion_reason(g, feats[g.id], st, cfg)
        if not r and ctx and ctx.ready_only:
            if g.installed is not True:
                r = "no_instalado"
            elif g.installed_launchable is False:
                r = "sin_acceso_directo"
            elif not fits_length(feats[g.id], ctx, g):
                r = "no_cabe_en_la_sesion"
        if r:
            excluded[r] = excluded.get(r, 0) + 1
        else:
            cands.append(g)
    # §8.5 Continuar: el juego en curso no ocupa un hueco; se ofrece aparte
    cont = None
    short = short_session(ctx, cfg)
    explicit = ctx is not None and not ctx.implicit
    if cfg["continue_enabled"]:
        running = [g for g in cands if (g.hours_2wks or 0) >= cfg["continue_min_hours_2wks"]
                   and not g.completed and st.opinions.get(g.id) not in ("disliked", "abandoned")]
        if short:
            running = [g for g in running if g.installed is True and g.installed_launchable is not False
                       and fits_length(feats[g.id], ctx, g)]
        if explicit:
            running = [g for g in running if mood_load_excess(feats[g.id], ctx, g) <= 0.20]
        if explicit and ctx.familiarity == "new":
            running = []
        elif explicit and ctx.social:
            running = [g for g in running if ctx.social in feats[g.id].verified_modes]
        if running:
            cont = max(running, key=lambda g: (g.hours_2wks, -g.id))
            cands = [g for g in cands if g.id != cont.id]
    notices = []
    if partial_catalog:
        notices.append(tr('Seguimos analizando tu biblioteca: estas recomendaciones usan solo una parte.'))
    if not cands:
        return Result([], excluded, notices + ([] if cont else [explain_empty(excluded)]), cont)
    scored = [score_game(g, feats[g.id], prof, st, feats, recent_ids, ctx, cfg, sig=sig) for g in cands]
    if explicit and ctx.social:
        matching = [s for s in scored if ctx.social in feats[s.game.id].verified_modes]
        if matching:
            scored = matching
            if len(matching) < 3:
                notices.append(tr('Hay pocas opciones con el modo de juego que elegiste.'))
        else:
            notices.append(tr('No hay más coincidencias con la modalidad elegida. Puedes cambiar la compañía si te apetece.'))
            return Result([], excluded, notices, cont, requested_mode_unavailable=True)
    scored = keep_personal_matches(scored, sig, excluded, keep or ())
    if not scored:
        notices.append(tr('He agotado las coincidencias que puedo justificar con tus gustos y los filtros de hoy.'))
        return Result([], excluded, notices, cont)
    comfortable = set()
    if explicit and (ctx.energy is not None or ctx.concentration is not None):
        already_kept = {gid for _, gid in (keep or [])}
        comfortable = {s.game.id for s in scored if (s.game.session_effort or feats[s.game.id].conf >= cfg["uncertain_conf"])
                       and mood_load_excess(feats[s.game.id], ctx, s.game) <= 0.20}
        if comfortable:
            scored = [s for s in scored if s.game.id in comfortable or s.game.id in already_kept]
        if len(comfortable) < 3:
            notices.append(tr('Hay pocas fichas con la exigencia que has marcado. La mano puede tener menos cartas o incluir avisos.'))
    if explicit and ctx.familiarity in ("known", "new"):
        familiar = [s for s in scored if matches_familiarity(s, st, ctx)]
        if len(familiar) >= 3:
            scored = familiar
        elif len(scored) >= 3:
            notices.append(tr('Hay pocas opciones del tipo que elegiste. Completo la mano con otras alternativas.'))
    ready_floor = 0.28
    if explicit and ctx.familiarity != "surprise" and len(scored) > 3:
        # §7.3 El estado de ánimo no sustituye al perfil: solo compiten los juegos con afinidad
        # por encima del cuantil configurado (la mitad superior por defecto).
        a_sorted = sorted(s.parts["A"] for s in scored)
        gate = a_sorted[int(cfg["mood_affinity_gate_quantile"] * (len(a_sorted) - 1))]
        ready_floor = max(ready_floor, gate - 0.26)
        gated = [s for s in scored if s.parts["A"] >= gate or
                 (s.game.id in comfortable and len(comfortable) < 3) or
                 (short and ready_for_short_session(s, feats[s.game.id], ctx, ready_floor))]
        if len(gated) >= 3:
            scored = gated
    # Orden determinista: puntuación desc., desempate por id
    scored.sort(key=lambda s: (-s.S, s.game.id))
    if opening_avoid:
        fresh = [s for s in scored if s.game.id not in opening_avoid]
        if len(fresh) >= 3:
            new_round = [s for s in fresh if s.game.id not in (recent_openings or set())]
            if len(new_round) >= 3:
                fresh = new_round
            if short and not any(ready_for_short_session(s, feats[s.game.id], ctx, ready_floor) for s in fresh):
                previous_ready = next((s for s in scored if ready_for_short_session(s, feats[s.game.id], ctx, ready_floor)), None)
                if previous_ready:
                    fresh.append(previous_ready)
            scored = fresh
        elif fresh:
            scored = fresh + [s for s in scored if s.game.id in opening_avoid]
    picks: list[tuple[str, Scored]] = []

    def maxsim(s: Scored):
        return max((similarity(feats[s.game.id], feats[p.game.id]) for _, p in picks), default=0.0)

    def ready(s: Scored) -> bool:
        return short and ready_for_short_session(s, feats[s.game.id], ctx, ready_floor)

    by_gid = {s.game.id: s for s in scored}
    for slot, gid in (keep or []):
        if gid in by_gid:
            picks.append((slot, by_gid[gid]))
    kept_slots = {slot for slot, _ in picks}
    # Hueco 1 — alta afinidad
    if "afinidad" not in kept_slots:
        taken = {p.game.id for _, p in picks}
        available = [s for s in scored if s.game.id not in taken]
        pool1 = [s for s in available if feats[s.game.id].conf >= cfg["slot1_min_conf"]] or available
        if pool1:
            pool1 = [s for s in pool1 if s.game.id in comfortable] or pool1
            installed_fit = [s for s in available if ready(s)]
            if not installed_fit and short:
                notices.append(tr('No encontré un juego instalado que encaje bien en este rato.'))
            picks.insert(0, ("afinidad", (installed_fit or pool1)[0]))
    # Tus favoritos ya los conoces: como mucho uno por mano, para que la mano no sea un espejo de tu colección
    def known(s: Scored) -> bool:
        return st.opinions.get(s.game.id) in FAV_OPS + ("liked",)

    def fav_ok(s: Scored) -> bool:
        return not known(s) or not any(known(p) for _, p in picks)

    # Hueco 2 — alternativa diferente (MMR)
    taken = {p.game.id for _, p in picks}
    pool2 = [] if "alternativa" in kept_slots else \
        [s for s in scored if s.game.id not in taken and maxsim(s) < cfg["max_sim_slot2"] and fav_ok(s)]
    if pool2:
        best = max(pool2, key=lambda s: (s.S - cfg["mmr_gamma"] * 100 * maxsim(s) + 10 * ready(s), -s.game.id))
        picks.append(("alternativa", best))
    # Hueco 3 — descubrimiento
    chosen = {p.game.id for _, p in picks}
    dw = {**cfg["discovery_weights"], "C": 28} if explicit else cfg["discovery_weights"]
    disc = []
    for s in ([] if "descubrimiento" in kept_slots else scored):
        if s.game.id in chosen or s.novelty < cfg["discovery_min_novelty"]:
            continue
        if explicit and ctx.familiarity == "known":
            continue
        if s.game.id in st.opinions:                      # un descubrimiento no puede ser algo que ya opinaste
            continue
        if s.parts["A"] < cfg["discovery_min_affinity"] or maxsim(s) >= cfg["max_sim_slot3"]:
            continue
        rs = score_game(s.game, feats[s.game.id], prof, st, feats, recent_ids, ctx, cfg, weights=dw, sig=sig)
        disc.append((rs.S + 10 * ready(s), s))
    if disc:
        disc.sort(key=lambda t: (-t[0], t[1].game.id))
        picks.append(("descubrimiento", disc[0][1]))
    # Relleno si algún hueco quedó vacío (biblioteca pequeña o muy filtrada)
    for relax in (False, True):
        for s in sorted(scored, key=ready, reverse=True):
            if len(picks) >= 3:
                break
            if s.game.id not in {p.game.id for _, p in picks} and (relax or fav_ok(s)):
                open_slot = next(slot for slot in ("afinidad", "alternativa", "descubrimiento") if slot not in {name for name, _ in picks})
                picks.append((open_slot, s))
    order = {"afinidad": 0, "alternativa": 1, "descubrimiento": 2}
    picks.sort(key=lambda t: order.get(t[0], 1))               # cada carta en su sitio de la mesa
    if len(picks) < 3 and excluded.get("sin_afinidad"):
        notices.append(tr('Quedan pocas coincidencias justificadas con tus gustos.'))
    recs = dedupe_hand([explain(slot, s, feats, prof, st, games, cfg, sig, ctx) for slot, s in picks])
    weak = [r for r in recs if r.slot != "descubrimiento" and tr('poca información') in " ".join(r.warnings)]
    if weak:
        notices.append(tr('Todavía tenemos poca información sobre tus gustos en algunos tipos de juego.'))
    return Result(recs, excluded, notices, cont)


# ---------------------------------------------------------------------------
# §9 Explicaciones (solo citan factores que han contribuido)
# ---------------------------------------------------------------------------
REASON_TEXT = {
    "no_es_juego": "no son juegos (herramientas, bandas sonoras, demos…)",
    "bloqueado": "los has bloqueado", "contenido_excluido": "no cumplen los filtros de contenido",
    "pendiente_clasificacion": "están pendientes de revisar su contenido",
    "regla_usuario": "chocan con tus preferencias («nunca»)", "no_le_gusto": "los probaste y no te gustaron",
    "no_volver_a_recomendar": "pediste no volver a verlos", "no_le_interesa": "dijiste que no te interesan",
    "hoy_no": "hoy no te apetecen", "ya_mostrado_en_sesion": "ya te los hemos enseñado en esta sesión",
    "sin_acceso_directo": "no tienen una vía de arranque confirmada",
    "no_instalado": "no están instalados (filtro «solo instalados»)",
    "no_cabe_en_la_sesion": "piden una sesión más larga",
    "oculto_en_steam": "los tienes ocultos en Steam",
    "coleccion_archivada": "están en una colección de archivo",
    "servicio_cerrado": "su servicio oficial ha cerrado",
    "sin_afinidad": "faltan indicios de que encajen con tus gustos",
}


def explain_empty(excluded: dict) -> str:
    if not excluded:
        return tr('Tu biblioteca está vacía o aún no la hemos podido leer.')
    top = sorted(excluded.items(), key=lambda kv: -kv[1])[:3]
    return tr('No encontramos ningún juego que recomendar: ') + "; ".join(
        f"{n} {tr(REASON_TEXT.get(k, k))}" for k, n in top) + "."


FAV_OPS = ("favorite", "favorite_wish")


def explain(slot: str, s: Scored, feats: dict, prof: Profile, st: UserState, games, cfg=DEFAULTS,
            sig: Optional[Signals] = None, ctx: Optional[Context] = None) -> Recommendation:
    g, f = s.game, feats[s.game.id]
    reasons, keys, now, warnings = [], [], [], []
    def reference(other):
        favored = st.opinions.get(other.id) == "favorite"
        detail = f"{int(other.hours)} h" if (other.hours or 0) >= 1 else ""
        if favored:
            detail = tr('uno de tus favoritos, {0}', detail) if detail else tr('uno de tus favoritos')
        elif st.opinions.get(other.id) == "liked":
            detail = tr('te gustó, {0}', detail) if detail else tr('te gustó')
        return f"{other.name} ({detail})" if detail else other.name

    match = sig.matches.get(g.id) if sig else None
    if match and match.seed and match.strength >= 0.37:
        styles = tr(' y ').join(f"«{tag}»" for tag in match.tags)
        reasons.append(tr('Comparte {0} con {1}.', styles, reference(match.seed)))
        keys.append(f"style:{match.seed.id}:{match.tags[0]}")
    raw, related_by_steam = sig.collab.get(g.id, (0.0, None)) if sig else (0.0, None)
    if raw >= 0.18 and related_by_steam and (not match or related_by_steam[0] != match.seed or match.strength < 0.37):
        seed = related_by_steam[0]
        reasons.append(tr('Steam lo relaciona con {0}.', reference(seed)))
        keys.append(f"seed:{seed.id}")
    if match and match.collection:
        reasons.append(tr('Lo agrupaste en «{0}» con {1} y {2}, que ya has jugado.', match.collection, match.members[0].name, match.members[1].name))
        keys.append(f"collection:{match.collection}")
    # Su propia evidencia: si ya sabes que te gusta, decirlo es la mejor razón
    ev = prof.evidence.get(g.id)
    if ev is not None and ev[0] > 0:
        op = st.opinions.get(g.id)
        if op == "favorite":
            reasons.insert(0, tr('Es uno de tus favoritos.')); keys.insert(0, "own")
        elif op == "favorite_wish":
            reasons.insert(0, tr('Lo marcaste como favorito y apenas lo has empezado.')); keys.insert(0, "own")
        elif op == "liked":
            reasons.insert(0, tr('Te gustó cuando lo jugaste.')); keys.insert(0, "own")
        elif op == "completed" or g.completed:
            reasons.append(tr('Lo tienes marcado como terminado.')); keys.append("own")
        elif ev[2] != "explicit" and (g.hours or 0) >= 5:
            reasons.append(tr('Ya le has dedicado {0} h.', int(g.hours))); keys.append("own")
    if g.id in st.saved:
        reasons.append(tr('Lo guardaste para jugar más adelante.')); keys.append("saved")
    # Etiquetas concretas que te tiran (lo más específico: «Roguelite», «Turn-Based Tactics»…)
    qs = sorted(((prof.Q[t], t) for t in g.tags[:10] if prof.Q.get(t, 0) >= cfg["explain_min_tag_q"]), reverse=True)
    if qs and s.parts["A"] > 0.5:
        if len(qs) >= 2:
            reasons.append(tr('Tiene «{0}» y «{1}», dos cosas que te tiran.', qs[0][1], qs[1][1]))
        else:
            reasons.append(tr('Tiene «{0}», algo que te tira mucho.', qs[0][1]))
        keys.append(f"tag:{qs[0][1]}")
    # Dimensiones que realmente suben la afinidad (máximo dos: lo demás ya lo dicen las razones concretas)
    order = sorted(range(len(DIMS)), key=lambda i: -s.contrib[i])
    for i in order[:3]:
        xt = f.x[i] - prof.mu[i]
        if s.contrib[i] > 0 and prof.P[i] >= cfg["explain_min_pref"] and xt >= cfg["explain_min_dev"]:
            if sum(1 for k in keys if k.startswith("dim:")) < 2:
                reasons.append(dim_reason(DIMS[i], g.id)); keys.append(f"dim:{DIMS[i]}")
    if s.parts["D"] >= 0.6 and g.id not in prof.evidence:
        if g.reviews_total and g.reviews_total >= 50 and g.reviews_pos is not None:
            pct = round(100 * g.reviews_pos / g.reviews_total)
            reasons.append(tr('Un {0} % de sus {1} reseñas en Steam son positivas.', pct, _num(g.reviews_total)))
        else:
            reasons.append(tr('Está muy bien valorado por quienes lo han jugado.'))
        keys.append("reviews")
    if not reasons:
        reasons.append(tr('Aún tengo pocos indicios sobre cómo encaja en tus gustos.')); keys.append("bet")
    keys = [k if k != "own" else f"own:{g.id}" for k in keys]
    # Qué tiene de interesante ahora
    if s.novelty == 1.0:
        now.append((tr('No lo has empezado todavía.'), tr('Sigue sin estrenar: está esperándote.'),
                    tr('Lo tienes y aún no lo has abierto.'))[g.id % 3])
    elif s.novelty == 0.8:
        h = g.hours or 0
        now.append(tr('Solo le echaste {0} minutos: merece una oportunidad de verdad.', int(round(h * 60))) if h < 1 else
                   tr('Solo le echaste {0} h: merece una oportunidad de verdad.', number(h, 1)))
    elif s.novelty == 0.6:
        h = g.hours or 0
        now.append(tr('Le echaste {0} h y no lo tocas desde {1}.', int(h), _ago(g.last_played_days)) if h >= 1
                   else tr('No lo juegas desde {0} y te gustó.', _ago(g.last_played_days)))
    if g.installed and g.installed_launchable is not False:
        now.append(tr('Ya está instalado: puedes empezar ahora.'))
    if ctx and not ctx.implicit:
        if ctx.minutes and g.session_minutes and fits_length(f, ctx, g):
            now.insert(0, tr('Según tu ficha, una sesión te lleva {0} min.', g.session_minutes))
        elif short_session(ctx, cfg) and fits_length(f, ctx, g) and f.conf >= cfg["uncertain_conf"]:
            now.insert(0, tr('Por sus etiquetas, podría encajar en {0} min.', number(ctx.minutes)))
        elif ctx.social and ctx.social in f.verified_modes:
            mode = {"coop": tr('La ficha indica modo cooperativo.'), "pvp": tr('La ficha indica competición PvP.'),
                    "solo": tr('La ficha indica juego en solitario.')}[ctx.social]
            now.insert(0, mode)
        elif s.parts.get("C") is not None and s.parts["C"] >= 0.7 and f.conf >= cfg["uncertain_conf"]:
            now.insert(0, tr('Su exigencia encaja con la sesión que has marcado.'))
    elif ctx and ctx.reason and s.parts.get("C") is not None and s.parts["C"] >= 0.7:
        now.append(ctx.reason)
    M = s.parts.get("M")
    if M is not None and M >= 0.75 and sig is not None and sig.momentum and sig.momentum[1].id != g.id:
        now.append(tr('Va en la línea de lo que estás jugando estas semanas ({0}).', sig.momentum[1].name))
    if slot == "descubrimiento" and s.uncertainty > 0.5:
        now.append(tr('Explora un tipo de juego del que aún sabemos poco sobre ti.'))
    # Qué debes saber
    if f.attrs["dificultad"] >= 0.8:  warnings.append(tr('Es exigente: tiene fama de difícil.'))
    if f.attrs["sesion_larga"] >= 0.75: warnings.append(tr('Pide sesiones largas.'))
    if ctx and ctx.minutes and not fits_length(f, ctx, g):
        warnings.append(tr('Tu ficha indica {0} min por sesión.', g.session_minutes) if g.session_minutes else tr('Puede pedir más tiempo del que tienes hoy.'))
    if ctx and not ctx.implicit and ctx.social and ctx.social not in f.verified_modes:
        warnings.append(tr('La ficha no confirma el modo de juego que elegiste.'))
    if ctx and not ctx.implicit and mood_load_excess(f, ctx, g) > 0.20:
        warnings.append(tr('Puede exigir más energía o atención de la que has marcado.'))
    if f.attrs["complejidad"] >= 0.8: warnings.append(tr('Tiene una curva de aprendizaje considerable.'))
    if is_social_dominant(f):          warnings.append(tr('Es principalmente multijugador online.'))
    if g.installed is False:           warnings.append(tr('Tendrás que instalarlo.'))
    if f.conf < cfg["uncertain_conf"]: warnings.append(tr('Tenemos poca información sobre este juego.'))
    if not s.grounded:
        label = tr('Exploratoria')
    elif slot == "descubrimiento" and s.novelty >= cfg["discovery_min_novelty"] and g.id not in st.opinions and not (ctx and ctx.familiarity == "known"):
        label = tr('Descubrimiento')
    elif st.opinions.get(g.id) in FAV_OPS:
        label = tr('De tus favoritos')
    elif s.parts["A"] < cfg["label_thresholds"][-1][0] and (raw >= 0.18 or match and match.collection):
        label = tr('Coincidencia parcial')
    else:
        label = next((tr(lab) for th, lab in cfg["label_thresholds"] if s.parts["A"] >= th), tr('Exploratoria'))
    return Recommendation(slot, s, label, reasons[:4], now[:3], warnings, keys[:4])


def dedupe_hand(recs: list) -> list:
    """Una mano no repite motivos: si dos cartas dicen lo mismo («Te gusta el combate…»), la segunda se lo calla
    (siempre conserva al menos una razón propia)."""
    seen, texts = set(), set()
    for r in recs:
        if len(r.keys) != len(r.reasons):
            continue
        keep = [(t, k) for t, k in zip(r.reasons, r.keys) if k not in seen]
        if not keep:                                   # su único motivo ya salió: lo dice con otras palabras
            t, k = r.reasons[0], r.keys[0]
            if k.startswith("dim:"):
                t = next((tr(v) for v in DIM_REASONS[k[4:]] if tr(v) not in texts), t)
            keep = [(t, k)]
        r.reasons, r.keys = [t for t, _ in keep], [k for _, k in keep]
        seen.update(r.keys); texts.update(r.reasons)
    said = set()                                       # «Son altas horas…» y similares: una vez por mano
    for r in recs:
        r.now = [x for x in r.now if x not in said]
        said.update(r.now)
    return recs


# ---------------------------------------------------------------------------
# §10 Feedback
# ---------------------------------------------------------------------------
def apply_feedback(st: UserState, gid: int, action: str, played: Optional[bool] = None) -> None:
    """Aplica una respuesta del usuario. Ver tabla §10.1."""
    if action == "chosen":
        st.shown_not_chosen.pop(gid, None)
    elif action == "skip_today":
        st.skip_today.add(gid)                                   # sin efecto en el perfil
    elif action == "not_interested":
        st.not_interested[gid] = st.not_interested.get(gid, 0) + 1
    elif action == "tried_disliked":
        st.opinions[gid] = "tried_disliked"
    elif action == "already_played":
        st.declared_played.add(gid)                              # sin opinión: solo baja la novedad
    elif action == "like":
        st.opinions[gid] = "liked" if played else "interest"
        if not played:
            st.saved.add(gid)
    elif action == "save":
        st.saved.add(gid)
    elif action == "reroll":
        st.session_excluded.add(gid)
    elif action == "never_again":
        st.never_again.add(gid)
    elif action == "replay":
        st.replay_wanted.add(gid)
    elif action == "block":
        st.blocked.add(gid)


def record_shown(st: UserState, gids: list, chosen: Optional[int], cfg=DEFAULTS) -> None:
    for gid in gids:
        if gid != chosen:
            st.shown_not_chosen[gid] = st.shown_not_chosen.get(gid, 0) + 1
    st.recent_shown = (gids + st.recent_shown)[: 3 * cfg["recent_generations"]]


def choice_outcome(hours_at_choice: Optional[float], hours_after_7d: Optional[float]) -> str:
    """§11.3 Métrica principal: ¿se jugó de verdad lo elegido?"""
    if hours_at_choice is None or hours_after_7d is None:
        return "desconocido"
    delta = hours_after_7d - hours_at_choice
    return "exito" if delta >= 1.0 else "intento" if delta >= 0.25 else "no_jugado"


# ---------------------------------------------------------------------------
# §8.6 Ruleta (modo 02 del Documento 01)
# ---------------------------------------------------------------------------
def roulette(games: list[Game], st: UserState, tag_map: dict, n: Optional[int] = None,
             ctx: Optional[Context] = None, cfg=DEFAULTS, rng=None, ready_only: bool = False) -> Result:
    """Elige entre 6 y 8 candidatos que superan TODOS los filtros, variados entre sí (MMR) y sacados de lo
    mejor puntuado. El motor NO elige el ganador: la ruleta de la interfaz lo decide con azar real y
    todas las casillas tienen el mismo tamaño (misma probabilidad). Así no sale nada que odies o no
    puedas jugar, pero tampoco hay trampa a favor de ningún juego."""
    n = max(2, min(12, n or cfg["roulette_size"]))
    sig = prepare(games, st, tag_map, cfg)
    feats, prof = sig.feats, sig.prof
    recent_ids = list(dict.fromkeys(
        [g.id for g in games if g.last_played_days is not None and g.last_played_days <= cfg["recent_days"]]
        + st.recent_shown))
    excluded, cands = {}, []
    for g in games:
        r = exclusion_reason(g, feats[g.id], st, cfg)
        if not r and ready_only:
            if g.installed is not True:
                r = "no_instalado"
            elif g.installed_launchable is False:
                r = "sin_acceso_directo"
        if r:
            excluded[r] = excluded.get(r, 0) + 1
        else:
            cands.append(g)
    if not cands:
        return Result([], excluded, [explain_empty(excluded)])
    scored = [score_game(g, feats[g.id], prof, st, feats, recent_ids, ctx, cfg, sig=sig) for g in cands]
    scored = keep_personal_matches(scored, sig, excluded)
    if not scored:
        return Result([], excluded, [tr('No quedan juegos para la ruleta con afinidad suficiente y estos filtros.')])
    if ctx is not None and not ctx.implicit and ctx.familiarity != "surprise" and len(scored) > n:
        a_sorted = sorted(x.parts["A"] for x in scored)
        gate = a_sorted[int(cfg["mood_affinity_gate_quantile"] * (len(a_sorted) - 1))]
        gated = [x for x in scored if x.parts["A"] >= gate]
        if len(gated) >= n:
            scored = gated
    scored.sort(key=lambda x: (-x.S, x.game.id))
    pool = scored[: max(cfg["roulette_pool"], 4 * n)]
    # Con rng, cada ruleta es distinta: se sortea entre los buenos con probabilidad ∝ exp(S/T), penalizando el
    # parecido con lo ya elegido. Sin rng (pruebas), elige siempre el mejor: determinista.
    T, top = cfg["roulette_temperature"], pool[0].S

    def choose(cands, value):
        if rng is None:
            return max(cands, key=lambda x: (value(x), -x.game.id))
        ws = [math.exp((value(x) - top) / T) for x in cands]
        r, acc = rng.random() * sum(ws), 0.0
        for x, w in zip(cands, ws):
            acc += w
            if acc >= r:
                return x
        return cands[-1]

    picks: list[Scored] = [choose(pool, lambda x: x.S)]

    def maxsim(x: Scored) -> float:
        return max(similarity(feats[x.game.id], feats[p.game.id]) for p in picks)

    for limit in (cfg["roulette_max_sim"], 0.999):          # 2.ª pasada: solo evita la misma franquicia
        while len(picks) < n:
            ok = [x for x in pool if x not in picks and maxsim(x) < limit]
            if not ok:
                break
            picks.append(choose(ok, lambda x: x.S - cfg["roulette_gamma"] * 100 * maxsim(x)))
    recs = [explain("ruleta", x, feats, prof, st, games, cfg, sig, ctx) for x in picks]
    return Result(recs, excluded, [])
