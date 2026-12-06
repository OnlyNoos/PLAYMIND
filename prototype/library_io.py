"""
Carga de una biblioteca real (salida del spike) y persistencia del estado del usuario en JSON.
En el producto esto lo hará SQLite (Documento 03); aquí basta un archivo para usar el motor a diario.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from engine import DEFAULTS, Game, UserState

DAY = 86400
# Cierre confirmado por Phoenix Labs: https://steamcommunity.com/app/331370/announcements/
CLOSED_SERVICE_IDS = {331370}
CLOSED_SERVICE_SOURCES = {("epic", "jackal")}


def load_library(path: Path, doc: Optional[dict] = None) -> list[Game]:
    if doc is None:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    games = []
    for g in doc["games"]:
        games.append(Game(
            id=int(g["appid"]), name=g.get("name") or f"App {g['appid']}", tags=list(g.get("tags") or []),
            type=g.get("type") or "game",
            installed=True if any(s.get("installed") is True for s in g.get("sources") or []) else g.get("installed"),
            hours=g.get("hours"),
            last_played_days=g.get("last_played_days"), hours_2wks=g.get("hours_2wks"),
            reviews_pos=int(g.get("reviews_pos") or 0), reviews_total=int(g.get("reviews_total") or 0),
            descriptors=list(g.get("descriptors") or []),
            similar=[int(x) for x in (g.get("similar") or [])],
            collections=tuple(dict.fromkeys(c.strip() for c in g.get("collections") or ()
                                            if isinstance(c, str) and c.strip())),
            service_unavailable=int(g["appid"]) in CLOSED_SERVICE_IDS or any(
                (s.get("platform"), str(s.get("key", "")).casefold()) in CLOSED_SERVICE_SOURCES
                for s in g.get("sources") or ()),
        ))
    return games


FAVORITE_MIN_HOURS = 2.0   # por debajo, el favorito es «este es de los míos, aún no lo he jugado»


def steam_flags(path: Path) -> tuple[set, set, set]:
    """(favoritos jugados, favoritos casi sin jugar, ocultos en Steam). Los dos primeros son gusto:
    nadie mete en Favoritos algo que no le tira. Los jugados pesan más (gusto demostrado)."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    fav = {int(g["appid"]) for g in doc["games"] if g.get("favorite") and (g.get("hours") or 0) >= FAVORITE_MIN_HOURS}
    want = {int(g["appid"]) for g in doc["games"] if g.get("favorite") and (g.get("hours") or 0) < FAVORITE_MIN_HOURS}
    hid = {int(g["appid"]) for g in doc["games"] if g.get("hidden")}
    return fav, want, hid


# ---------------------------------------------------------------------------
# Estado persistente
# ---------------------------------------------------------------------------
EMPTY = {
    "language": "auto",
    "opinions": {}, "explicit_prefs": {}, "tag_rules": {}, "blocked": [], "never_again": [],
    "replay_wanted": [], "not_interested": {}, "saved": [], "declared_played": [], "completed": [],
    "skip_today": {},            # appid -> epoch
    "shown": [],                 # [appid, epoch, peso] veces que lo viste y no lo elegiste (manos y ruleta)
    "generations": 0,            # manos repartidas (para la tasa de aceptación)
    "session": {"t": 0, "excluded": []},
    "last_generation": {"t": 0, "ids": [], "chosen": None},
    "deal_revision": 0,
    "recent_hands": [],
    "session_profiles": {},
    "choices": [],               # {appid, t, hours_at_choice}
    "only_installed": False,
    "use_steam_favorites": True,
    "use_clock": True,           # tener en cuenta la hora (§7.6)
}


def load_state(path: Path) -> dict:
    if Path(path).exists():
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return {**json.loads(json.dumps(EMPTY)), **data}
    return json.loads(json.dumps(EMPTY))


def save_state(path: Path, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)                         # escritura atómica: un cierre inesperado no corrompe el estado


def to_user_state(data: dict, library_path: Optional[Path] = None, now: Optional[float] = None,
                  session_hours: float = 6.0, cfg=DEFAULTS) -> UserState:
    now = now or time.time()
    st = UserState(
        opinions={int(k): v for k, v in data["opinions"].items()},
        explicit_prefs=dict(data["explicit_prefs"]), tag_rules=dict(data["tag_rules"]),
        blocked=set(map(int, data["blocked"])), never_again=set(map(int, data["never_again"])),
        replay_wanted=set(map(int, data["replay_wanted"])),
        not_interested={int(k): v for k, v in data["not_interested"].items()},
        saved=set(map(int, data["saved"])), declared_played=set(map(int, data["declared_played"])),
        skip_today={int(k) for k, t in data["skip_today"].items() if now - t < DAY},
        only_installed=bool(data.get("only_installed")),
    )
    # Cansancio de exposición: cada vez que lo ves y no lo eliges suma, y se olvida con el tiempo
    # (vida media de 2 días). Así una carta ignorada no vuelve mañana, pero tampoco desaparece para siempre.
    hl, win = cfg["fatigue_halflife_days"], cfg["fatigue_window_days"]
    for e in data["shown"]:
        a, t = int(e[0]), e[1]
        w = e[2] if len(e) > 2 else 1.0
        age = (now - t) / DAY
        if 0 <= age < win:
            st.shown_not_chosen[a] = st.shown_not_chosen.get(a, 0.0) + w * 0.5 ** (age / hl)
    st.recent_shown = list(dict.fromkeys(int(e[0]) for e in sorted(data["shown"], key=lambda x: -x[1])
                                         if (e[2] if len(e) > 2 else 1.0) >= 1.0))[: 3 * cfg["recent_generations"]]
    if now - data["session"]["t"] < session_hours * 3600:
        st.session_excluded = set(map(int, data["session"]["excluded"]))
    if library_path:
        fav, want, hid = steam_flags(library_path)
        st.hidden = hid
        if data.get("use_steam_favorites", True):
            for a in fav:
                st.opinions.setdefault(a, "favorite")
            for a in want:
                st.opinions.setdefault(a, "favorite_wish")
    return st


def mark_completed(games: list[Game], data: dict) -> None:
    done = set(map(int, data.get("completed", [])))
    for g in games:
        if g.id in done:
            g.completed = True
