"""
PLAYMIND — Capa de servicio: todo lo que puede hacer el usuario, en un solo sitio.

La usan la CLI (`cli.py`) y la interfaz (`ui.py`). En el producto, estas funciones serán los
comandos de Tauri (Documento 05). Devuelven estructuras simples (dict/list) listas para JSON.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import random
import time
from pathlib import Path
from i18n import short_date, tr
from typing import Optional

from engine import (DEFAULTS, DIM_LABEL, DIMS, FAV_OPS, Context, choice_outcome, load_tag_map, prepare, recommend,
                    roulette, q_ignore_of)
from library_io import load_library, load_state, mark_completed, save_state, to_user_state

HERE = Path(__file__).resolve().parent
DEFAULT_LIB = HERE.parent / "spike" / "out" / "library.json"
DAY = 86400
SESSION_S = 6 * 3600
OPEN_ROTATION = 3 * DAY
COVER_FILES = ("library_header.jpg", "header.jpg", "library_600x900.jpg", "library_hero.jpg")

# Frases de MINDY (Doc. 01 §9: curioso, listo, un poco sarcástico; sin IA conversacional)
MASCOT = {
    "hello": ["¿Otra vez sin saber a qué jugar? Para eso estoy.",
              "He mirado tu biblioteca. Tenemos que hablar de tu backlog.",
              "Tres cartas. Una partida. Sin excusas."],
    "recommend": ["Repartidas. Elige con cabeza… o con el corazón.",
                  "La casa siempre gana, pero hoy juegas tú.",
                  "He hecho los cálculos. Tú pon las ganas."],
    "reroll": ["¿Exigente, eh? Barajo otra vez.", "Nada de eso te convence. Tomo nota.",
               "Vale, nueva mano. Esta vez sin farol."],
    "chosen": ["¡Buena jugada! En unos días comprobaré si de verdad lo jugaste.",
               "Decisión tomada. Eso ya es ganar."],
    "skip_today": ["Hoy no, entendido. Mañana vuelve a la baraja."],
    "not_interested": ["Anotado. Lo saco de la mesa."],
    "tried_disliked": ["Sin rencores. Aprendo de esto."],
    "like": ["¡Eso me sirve mucho!"],
    "empty": ["No me quedan cartas que repartir. Mira por qué abajo."],
    "mood": ["Dime cómo estás y te busco algo a tu medida."],
    "roulette": ["Todas las casillas son del mismo tamaño. Aquí manda la suerte, no yo.",
                 "Solo he puesto juegos que te pueden gustar. El resto es cosa del azar.",
                 "Gira, y lo que salga se juega. Son las reglas."],
}
PLATFORM_NAMES = {"steam": "Steam", "epic": "Epic", "gog": "GOG", "uplay": "Ubisoft", "riot": "Riot", "xbox": "Xbox",
                  "amazon": "Amazon", "itch": "itch.io"}
PLATFORM_ORDER = ["steam", "epic", "gog", "uplay", "riot", "xbox", "amazon", "itch"]
SYNTH_BASE = 2_000_000_000
RIOT_ART = {
    "league_of_legends": "f71cfae596f1cecf986b0d8b9aec4ca2:c095db82a08df4596cdeed991ac24c18/league-homepage-productcard-2.png",
    "valorant": "82a04f6bf37d1258c3242713d926c50b:a9101749edc9242665d310a120d3f710/v26-a6-website-productcardvisual-840x1413.jpg",
    "teamfighttactics": "7aed247394661fa134a3b97107fd758e:e4d38ef45929bb44449b938234bd9e73/tft-tfte26-web-product-card-840x1413-final-scha.png",
    "bacon": "bc6e4ca8873751a73ff448422c6d486f:91a14ad66b3c65b74afcadaf0ab375e7/lor-homepage-productcard-2.png",
    "lion": "c46cd7ad22e65b8bf49801f4c5881cd4:58a3417e4e2088f32e037499ebc230b7/2xko-homepage-productcard-2.png",
}
GOG_ART = {
    "1599280270": "https://images-4.gog-statics.com/a874011d557a8d749ecc8d4d708d93f283b911c3fb16ed61c38737ab116db6b7.jpg",
}


def _pick(key: str) -> str:
    lines = MASCOT[key]
    return tr(lines[int(time.time() // 7) % len(lines)])


def steam_url(appid: int, installed: Optional[bool]) -> str:
    return f"steam://rungameid/{appid}" if installed else f"steam://install/{appid}"


def images(appid: int, raw: Optional[dict] = None) -> dict:
    """El orden conserva la portada del juego antes de recurrir al arte de PLAYMIND."""
    raw = raw or {}
    own = raw.get("images") or {}
    header, portrait = own.get("header"), own.get("portrait")
    variants = [*(own.get("alternates") or [])]
    if appid < SYNTH_BASE:
        base = f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}"
        legacy = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}"
        header = header or f"{base}/header.jpg"
        portrait = portrait or f"{base}/library_600x900.jpg"
        variants.extend([f"{base}/library_header.jpg", f"{legacy}/header.jpg", f"{base}/capsule_616x353.jpg"])
    else:
        for src in raw.get("sources") or []:
            key = str(src.get("key", ""))
            if src.get("platform") == "riot" and key in RIOT_ART:
                variants.append(f"https://www.riotgames.com/darkroom/900/{RIOT_ART[key]}")
            if src.get("platform") == "gog" and key in GOG_ART:
                variants.append(GOG_ART[key])
    candidates = list(dict.fromkeys("https:" + url if url.startswith("//") else url
                                    for url in (header, *variants, portrait) if isinstance(url, str) and url))
    first = candidates[0] if candidates else ""
    vertical = ("https:" + portrait if portrait.startswith("//") else portrait) if isinstance(portrait, str) and portrait else first
    return {"header": first, "portrait": vertical, "alternates": candidates}


def mood_context(data: dict) -> Context:
    def bounded(name, high):
        value = data.get(name)
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (ValueError, TypeError) as error:
            raise ValueError(tr('Valor inválido: {0}', tr(name))) from error
        if not math.isfinite(number) or not 0 <= number <= high:
            raise ValueError(tr('Valor fuera de rango: {0}', tr(name)))
        return number

    energy, focus, minutes = bounded("energia", 10), bounded("concentracion", 10), bounded("minutos", 720)
    social = data.get("social") or None
    if social not in (None, "solo", "coop", "pvp"):
        raise ValueError(tr('Modalidad desconocida'))
    familiarity = data.get("familiaridad") or ""
    if familiarity not in ("", "conocido", "nuevo", "sorpresa"):
        raise ValueError(tr('Preferencia de familiaridad desconocida'))
    return Context(energy=None if energy is None else energy / 10,
                   concentration=None if focus is None else focus / 10, minutes=int(minutes) if minutes else None,
                   social=social, familiarity={"conocido": "known", "nuevo": "new", "sorpresa": "surprise"}.get(familiarity),
                   ready_only=data.get("ready_only") is True)


def best_source(appid: int, raw: Optional[dict], installed: Optional[bool]) -> dict:
    """Cómo lanzarlo: primero donde esté instalado, después por orden de plataforma."""
    srcs = (raw or {}).get("sources") or [{"platform": "steam", "key": str(appid), "installed": installed,
                                            "launch": {"type": "uri", "value": steam_url(appid, installed)}}]
    srcs = [x for x in srcs if x.get("launch")] or srcs
    pick = sorted(srcs, key=lambda x: (not x.get("installed"),
                                       PLATFORM_ORDER.index(x["platform"]) if x["platform"] in PLATFORM_ORDER else 99))[0]
    name = PLATFORM_NAMES.get(pick["platform"], pick["platform"])
    launch = pick.get("launch")
    via_galaxy = launch and launch.get("type") == "uri" and str(launch.get("value", "")).startswith("goggalaxy://")
    if pick.get("installed"):
        label = tr('Jugar en {0}', name)
    elif pick["platform"] == "steam":
        label = tr('Instalar en Steam')
    elif pick["platform"] == "riot":
        label = tr('Instalar con Riot Client')
    elif via_galaxy:
        label = tr('Abrir con GOG Galaxy')
    else:
        label = tr('Abrir en {0}', name)
    return {"platform": pick["platform"], "launch": launch, "installed": pick.get("installed"), "label": label}


def clock_context(now: Optional[float] = None) -> Optional[Context]:
    """§7.6 Lo que la hora dice de tu partida sin que lo digas tú. Pesa poco, no filtra y se puede apagar."""
    lt = time.localtime(now or time.time())
    h, weekend = lt.tm_hour, lt.tm_wday >= 5
    if h < 6:
        return Context(energy=0.35, concentration=0.4, minutes=45, implicit=True,
                       reason=tr('Son altas horas: algo que no te pida demasiado.'))
    if h >= 23:
        return Context(energy=0.45, concentration=0.5, minutes=60, implicit=True,
                       reason=tr('Ya es de noche: algo que no se coma la madrugada.'))
    if weekend and 10 <= h < 21:
        return Context(minutes=180, implicit=True, reason=tr('Es fin de semana: hay tiempo para algo largo.'))
    if not weekend and 7 <= h < 16:
        return Context(minutes=45, implicit=True, reason=tr('Entre semana a esta hora: algo que se pueda dejar a medias.'))
    return None


class StaleHand(ValueError):
    pass


class Playmind:
    def __init__(self, library: Path = DEFAULT_LIB, state: Optional[Path] = None, clock=None):
        self.lib = Path(library)
        self.state_path = Path(state) if state else self.lib.with_name("state.json")
        self.tm = load_tag_map()
        self._games_mtime = None
        self._games = []
        self._raw = {}
        self._partial = False
        self._cover_scan_mtime = None
        self._cover_root = None
        self.clock = clock or time.time

    # ---------------------------------------------------------------- datos
    @property
    def available(self) -> bool:
        return self.lib.exists()

    def games(self):
        m = self.lib.stat().st_mtime_ns
        if m != self._games_mtime:
            doc = json.loads(self.lib.read_text(encoding="utf-8"))
            self._games, self._games_mtime = load_library(self.lib, doc), m
            self._raw = {int(x["appid"]): x for x in doc["games"]}
            self._partial = bool(doc.get("partial"))
        return self._games

    @property
    def partial(self):
        if self.available:
            self.games()
        return self._partial

    def card_info(self, g) -> dict:
        raw = self._raw.get(g.id, {})
        src = best_source(g.id, raw, g.installed)
        if g.service_unavailable:
            src = {"launch": None, "installed": False, "label": tr('Servicio oficial cerrado')}
        plats = raw.get("platforms") or ["steam"]
        covers = images(g.id, raw)
        if 0 < g.id < SYNTH_BASE and self._cover_root:
            folder = self._cover_root / str(g.id)
            if folder.is_dir() and any((folder / name).is_file() for name in COVER_FILES):
                covers["header"] = f"/cover/{g.id}"
        return {"images": covers, "platforms": [PLATFORM_NAMES.get(p, p) for p in plats],
                "session_profile": {"minutes": g.session_minutes, "effort": g.session_effort},
                "launch_available": bool(src["launch"]), "launch_label": src["label"],
                "launch_ready": src["installed"] is True and bool(src["launch"]),
                "url": (src["launch"] or {}).get("value", "")}

    def cover(self, appid: int) -> Optional[bytes]:
        self.games()
        self._find_cover_cache()
        if self._cover_root is None or appid not in self._raw or not 0 < appid < SYNTH_BASE:
            return None
        for name in COVER_FILES:
            try:
                path = (self._cover_root / str(appid) / name).resolve()
                if self._cover_root not in path.parents or path.stat().st_size > 5_000_000:
                    continue
                data = path.read_bytes()
                if data.startswith(b"\xff\xd8\xff"):
                    return data
            except OSError:
                continue
        return None

    def _find_cover_cache(self):
        scan = self.lib.with_name("local_scan.json")
        try:
            mtime = scan.stat().st_mtime_ns
            if mtime == self._cover_scan_mtime:
                return
            self._cover_scan_mtime = mtime
            original = json.loads(scan.read_text(encoding="utf-8")).get("steam_root")
            root = Path(original).resolve() if original else None
            self._cover_root = (root / "appcache" / "librarycache").resolve() if root and (root / "steam.exe").is_file() else None
        except (OSError, ValueError):
            self._cover_root = None

    def _load(self):
        games = self.games()
        self._find_cover_cache()
        data = load_state(self.state_path)
        for g in games:
            g.completed = False
            profile = data["session_profiles"].get(str(g.id), {})
            g.session_minutes, g.session_effort = profile.get("minutes"), profile.get("effort")
            raw = self._raw[g.id]
            if raw.get("sources") and g.installed is True:
                preferred = best_source(g.id, raw, g.installed)
                g.installed_launchable = bool(preferred["launch"] and preferred["installed"])
        mark_completed(games, data)
        return games, data

    def _save(self, data):
        save_state(self.state_path, data)

    def _game(self, games, appid: int):
        for g in games:
            if g.id == int(appid):
                return g
        raise KeyError(tr('No existe el juego {0}', appid))

    # -------------------------------------------------------- recomendación
    def recommend(self, mode: str = "new", ctx: Optional[dict] = None, drop: Optional[int] = None,
                  revision: Optional[int] = None) -> dict:
        """replace conserva las otras cartas. reset vuelve a admitir las cartas excluidas por reroll.
        ctx: dict de Mood (energia/concentracion 0-10, minutos, social, familiaridad)."""
        if mode not in ("open", "new", "reroll", "replace", "reset"):
            raise ValueError(tr('Modo de reparto desconocido'))
        games, data = self._load()
        now = self.clock()
        lg = data["last_generation"]
        if mode == "replace" and revision is not None and (revision != data["deal_revision"] or drop not in lg["ids"]):
            raise StaleHand(tr('La mano cambió mientras elegías. He guardado tu opinión sobre la carta.'))
        if mode == "reroll":
            if now - data["session"]["t"] > SESSION_S:
                data["session"] = {"t": now, "excluded": []}
            data["session"]["excluded"] = list(dict.fromkeys(data["session"]["excluded"] + lg["ids"]))
            data["session"]["t"] = now
        elif mode == "reset":
            data["session"] = {"t": now, "excluded": []}
        keep = None
        if mode == "replace" and lg["ids"]:
            slots = lg.get("slots") or ["afinidad", "alternativa", "descubrimiento"][: len(lg["ids"])]
            keep = [(sl, a) for sl, a in zip(slots, lg["ids"]) if a != drop]
        # La mano anterior se cambió enseguida (filtro de tiempo, «solo instalados»…): apenas se miró, pesa menos
        if mode == "new" and lg["ids"] and lg["chosen"] is None and 0 <= now - lg["t"] < DEFAULTS["quick_redeal_s"]:
            for e in data["shown"]:
                if len(e) > 2 and e[1] == lg["t"] and e[0] in lg["ids"]:
                    e[2] = DEFAULTS["quick_redeal_weight"]
        context = None
        if ctx:
            context = mood_context(ctx)
        elif data.get("use_clock", True):
            context = clock_context(now)
        st = to_user_state(data, self.lib, now=now)
        if keep:                                  # lo que sigue en la mesa no se «cansa» por seguir ahí
            for _, a in keep:
                st.shown_not_chosen.pop(a, None)
        avoid = set(lg["ids"]) if mode == "open" and 0 <= now - lg["t"] < OPEN_ROTATION else None
        history = [hand for hand in data["recent_hands"] if 0 <= now - hand["t"] < OPEN_ROTATION][-4:]
        earlier = {gid for hand in history for gid in hand["ids"]}
        res = recommend(games, st, self.tm, ctx=context, keep=keep, partial_catalog=self._partial,
                        opening_avoid=avoid, recent_openings=earlier)
        ids = [r.scored.game.id for r in res.recs]
        fresh = [a for a in ids if not keep or a not in {k for _, k in keep}]
        data["last_generation"] = {"t": now if not keep else lg["t"], "ids": ids,
                                   "slots": [r.slot for r in res.recs], "chosen": None}
        data["shown"] = [e for e in data["shown"] if now - e[1] < 30 * DAY] + [[a, now, 1.0] for a in fresh]
        if ids and not keep:
            data["generations"] = data.get("generations", 0) + 1
            history = (history + [{"t": now, "ids": ids}])[-4:]
        data["recent_hands"] = history
        data["deal_revision"] += 1
        self._save(data)
        played_by = {g.id: g for g in games}
        cont = None
        if res.continue_game:
            g = res.continue_game
            cont = {"id": g.id, "name": g.name, "hours_2wks": g.hours_2wks, "installed": g.installed,
                    **self.card_info(g)}
        recs = [self._rec_json(r, data) for r in res.recs]
        key = "empty" if not recs else ("reroll" if mode == "reroll" else (
            "mood" if context is not None and not context.implicit else "recommend"))
        return {"recs": recs, "continue": cont, "notices": res.notices, "excluded": res.excluded,
                "revision": data["deal_revision"], "mode_unavailable": res.requested_mode_unavailable,
                "ready_only": bool(context and context.ready_only),
                "partial": self._partial, "session_feedback": self._pending_feedback(data, now),
                "mascot": _pick(key), "total": len(played_by), "only_installed": bool(data["only_installed"]),
                "clock": context.reason if context is not None and context.implicit else None}

    def _rec_json(self, r, data) -> dict:
        g = r.scored.game
        return {
            "id": g.id, "name": g.name, "slot": r.slot, "label": r.label, "score": round(r.scored.S),
            "personal_match": r.scored.grounded,
            "parts": {k: (None if v is None else round(v, 3)) for k, v in r.scored.parts.items()},
            "reasons": r.reasons, "now": r.now, "warnings": r.warnings,
            "hours": g.hours, "installed": g.installed, "tags": g.tags[:5],
            "played": bool(g.hours) or g.id in set(data["declared_played"]),
            **self.card_info(g),
        }

    # ---------------------------------------------------------------- ruleta
    def roulette(self, n: int = 8, ready_only: bool = False) -> dict:
        games, data = self._load()
        now = self.clock()
        st = to_user_state(data, self.lib, now=now)
        res = roulette(games, st, self.tm, n=int(n), ctx=clock_context(now) if data.get("use_clock", True) else None,
                       rng=random.SystemRandom(), ready_only=ready_only)
        w = DEFAULTS["roulette_impression_weight"]
        data["shown"] = [e for e in data["shown"] if now - e[1] < 30 * DAY] + [[r.scored.game.id, now, w] for r in res.recs]
        self._save(data)
        return {"items": [self._rec_json(r, data) for r in res.recs], "notices": res.notices,
                "only_installed": bool(data["only_installed"]),
                "mascot": _pick("roulette" if res.recs else "empty")}

    # ------------------------------------------------------------- feedback
    ACTIONS = {"chosen", "play", "skip_today", "not_interested", "already_played", "tried_disliked", "like",
               "favorite", "completed", "save", "block", "never_again", "replay", "unblock", "clear_opinion"}

    def act(self, appid: int, action: str, origin: str = "legacy") -> dict:
        if action not in self.ACTIONS:
            raise ValueError(tr('Acción desconocida: {0}', action))
        games, data = self._load()
        g = self._game(games, appid)
        now, k = self.clock(), str(g.id)
        msg = ""
        choice = None

        def add(key):
            if g.id not in data[key]:
                data[key].append(g.id)

        if action in ("chosen", "play"):
            if origin not in ("hand", "roulette", "continue", "library", "legacy"):
                raise ValueError(tr('Origen de la elección desconocido'))
            choice = {"appid": g.id, "t": now, "hours_at_choice": g.hours, "origin": origin}
            data["choices"].append(choice)
            if origin in ("hand", "legacy") and g.id in data["last_generation"]["ids"]:
                data["last_generation"]["chosen"] = g.id
            data["shown"] = [s for s in data["shown"] if s[0] != g.id]
            msg = _pick("chosen")
        elif action == "skip_today":
            data["skip_today"][k] = now; msg = _pick("skip_today")
        elif action == "not_interested":
            data["not_interested"][k] = data["not_interested"].get(k, 0) + 1
            msg = _pick("not_interested") + (tr(' No volverá.') if data["not_interested"][k] >= 2 else "")
        elif action == "already_played":
            add("declared_played"); msg = tr('Anotado. ¿Te gustó? Puedes decírmelo en la Biblioteca.')
        elif action == "tried_disliked":
            data["opinions"][k] = "tried_disliked"; msg = _pick("tried_disliked")
        elif action == "like":
            played = bool(g.hours) or g.id in data["declared_played"]
            data["opinions"][k] = "liked" if played else "interest"
            if not played:
                add("saved")
            msg = _pick("like") + ("" if played else tr(' Lo guardo para después.'))
        elif action == "clear_opinion":
            data["opinions"].pop(k, None); msg = tr('Opinión borrada.')
        elif action == "favorite":
            played = (g.hours or 0) >= 2 or g.id in data["declared_played"]
            data["opinions"][k] = "favorite" if played else "favorite_wish"
            if not played:
                add("saved")
            msg = tr('{0} entra en tu alta baraja: pesará mucho en lo que te recomiende.', g.name)
        elif action == "completed":
            add("completed"); msg = tr('¡Completado! Solo volverá si es rejugable.')
        elif action == "save":
            add("saved"); msg = tr('Guardado para después.')
        elif action == "block":
            add("blocked"); msg = tr('Bloqueado. No lo volverás a ver.')
        elif action == "unblock":
            data["blocked"] = [x for x in data["blocked"] if x != g.id]; msg = tr("Desbloqueado.")
        elif action == "never_again":
            add("never_again"); msg = tr('Entendido, no lo recomendaré más.')
        elif action == "replay":
            add("replay_wanted"); msg = tr('¡Rejugarlo! Vuelve a la baraja.')
        out = {"ok": True, "message": msg, "game": g.name}
        if action == "play":
            src = best_source(g.id, self._raw.get(g.id), g.installed)
            launch = src["launch"] or {}
            out["url"] = launch.get("value", "") if launch.get("type") == "uri" else ""
            out["opened"] = launch_game(launch)
            choice["launcher_requested"] = out["opened"]
            out["message"] = msg if out["opened"] else msg + tr(' No he podido abrir el launcher: ábrelo tú y búscalo allí.')
        self._save(data)
        return out

    def update_session_profile(self, appid: int, patch: dict):
        games, data = self._load()
        g = self._game(games, appid)
        minutes = patch.get("minutes")
        effort = patch.get("effort") or None
        if minutes is not None and (type(minutes) is not int or not 5 <= minutes <= 360):
            raise ValueError(tr('La sesión debe durar entre 5 y 360 minutos'))
        if effort not in (None, "light", "medium", "heavy"):
            raise ValueError(tr('Nivel de exigencia desconocido'))
        key = str(g.id)
        if minutes is None and effort is None:
            data["session_profiles"].pop(key, None)
        else:
            data["session_profiles"][key] = {"minutes": minutes, "effort": effort}
        self._save(data)
        return {"minutes": minutes, "effort": effort}

    def _pending_feedback(self, data, now):
        for choice in reversed(data["choices"]):
            age = now - choice["t"]
            if age > 10 * DAY:
                break
            if age >= 15 * 60 and "launcher_requested" in choice and "feedback" not in choice:
                raw = self._raw.get(choice["appid"])
                if raw:
                    return {"id": choice["appid"], "t": choice["t"], "name": raw["name"]}
        return None

    def session_feedback(self, appid: int, chosen_at: float, answer: str):
        if answer not in ("played", "did_not_play", "dismissed"):
            raise ValueError(tr('Respuesta de partida desconocida'))
        _, data = self._load()
        for choice in reversed(data["choices"]):
            if choice["appid"] == appid and choice["t"] == chosen_at:
                if "feedback" not in choice and "launcher_requested" in choice:
                    choice["feedback"] = answer
                    self._save(data)
                return {"ok": True}
        raise KeyError(tr('No encontré esa elección'))

    # --------------------------------------------------------------- perfil
    def profile(self) -> dict:
        games, data = self._load()
        st = to_user_state(data, self.lib)
        sig = prepare(games, st, self.tm)
        feats, prof = sig.feats, sig.prof
        top = sorted(prof.Q.items(), key=lambda kv: -kv[1])
        favs = sorted((g for g in games if st.opinions.get(g.id) in FAV_OPS), key=lambda g: -(g.hours or 0))
        played = sorted((g for g in games if g.id in prof.evidence and prof.evidence[g.id][0] > 0 and (g.hours or 0) >= 1),
                        key=lambda g: (-g.hours, g.id))
        trusted_collections = sorted({match.collection for match in sig.matches.values() if match.collection})
        return {
            "dims": [{"key": d, "label": tr(DIM_LABEL[d]), "value": round(prof.P[i], 3), "conf": round(prof.conf[i], 3),
                      "pref": data["explicit_prefs"].get(d)} for i, d in enumerate(DIMS)],
            "likes": [t for t, q in top[:10] if q > 0.05],
            "dislikes": [t for t, q in top[::-1][:8] if q < -0.05],
            "hunches": self._hunches(games, sig),
            "favorites": [{"id": g.id, "name": g.name, "hours": g.hours} for g in favs[:12]],
            "favorites_total": len(favs),
            "most_played": [{"name": g.name, "hours": g.hours} for g in played[:8]],
            "taste_collections": trusted_collections,
            "reference_count": sig.reference_count,
            "momentum": sig.momentum[1].name if sig.momentum else None,
            "evidence": len(prof.evidence),
            "explicit": sum(1 for e in prof.evidence.values() if e[2] == "explicit"),
            "unclassified": sum(1 for g in games if g.type == "game" and feats[g.id].conf == 0),
        }

    def _hunches(self, games, sig, n: int = 6) -> list:
        """Gustos que intuyo y aún no has demostrado: etiquetas que destacan en los juegos que la gente con tus
        gustos juega (y tienes en la biblioteca) pero que tu perfil todavía no recoge."""
        ign = q_ignore_of(self.tm)
        by_id = {g.id: g for g in games}
        acc, base = {}, {}
        for g in games:
            for t in g.tags[:10]:
                base[t] = base.get(t, 0) + 1
        for gid, (raw, _) in sig.collab.items():
            if raw <= 0 or gid not in by_id or gid in sig.prof.evidence:
                continue
            for r, t in enumerate(by_id[gid].tags[:10]):
                if t not in ign:
                    acc[t] = acc.get(t, 0.0) + raw / (1 + r / 5)
        tot_a, tot_b = sum(acc.values()) or 1, sum(base.values()) or 1
        lift = {t: (v / tot_a) / ((base.get(t, 0) + 2) / tot_b) for t, v in acc.items() if v > 0.3}
        known = {t for t, q in sig.prof.Q.items() if q > 0.1}
        return [t for t, _ in sorted(lift.items(), key=lambda kv: -kv[1]) if t not in known][:n]

    # ----------------------------------------------------------- biblioteca
    def library(self) -> dict:
        games, data = self._load()
        st = to_user_state(data, self.lib)
        out = []
        for g in games:
            if g.type != "game":
                continue
            flags = []
            op = st.opinions.get(g.id)
            if op: flags.append("favorite" if op in FAV_OPS else op)
            if g.id in st.blocked: flags.append("blocked")
            if g.id in st.hidden: flags.append("hidden")
            if g.id in st.saved: flags.append("saved")
            if g.completed: flags.append("completed")
            out.append({"id": g.id, "name": g.name, "hours": g.hours, "installed": g.installed,
                        "last_played_days": g.last_played_days, "tags": g.tags[:4], "flags": flags,
                        **self.card_info(g)})
        out.sort(key=lambda x: x["name"].lower())
        plat = {}
        for x in out:
            for p in x["platforms"]:
                plat[p] = plat.get(p, 0) + 1
        return {"games": out, "platforms": plat, "counts": {
            "total": len(out), "installed": sum(1 for x in out if x["installed"]),
            "unplayed": sum(1 for x in out if x["hours"] == 0),
            "favorites": sum(1 for x in out if "favorite" in x["flags"])}}

    def onboarding(self) -> list:
        games, data = self._load()
        played = sorted((g for g in games if g.type == "game" and (g.hours or 0) >= 1), key=lambda g: -g.hours)[:24]
        st = to_user_state(data, self.lib)
        return [{"id": g.id, "name": g.name, "hours": g.hours, "opinion": st.opinions.get(g.id),
                 **self.card_info(g)} for g in played]

    # -------------------------------------------------------------- ajustes
    def settings(self) -> dict:
        _, data = self._load()
        return {"only_installed": data["only_installed"], "explicit_prefs": data["explicit_prefs"],
                "tag_rules": data["tag_rules"], "use_steam_favorites": data.get("use_steam_favorites", True),
                "use_clock": data.get("use_clock", True),
                "dims": [{"key": d, "label": tr(DIM_LABEL[d])} for d in DIMS]}

    def update_settings(self, patch: dict) -> dict:
        _, data = self._load()
        if "only_installed" in patch:
            data["only_installed"] = bool(patch["only_installed"])
        if "use_steam_favorites" in patch:
            data["use_steam_favorites"] = bool(patch["use_steam_favorites"])
        if "use_clock" in patch:
            data["use_clock"] = bool(patch["use_clock"])
        for d, lvl in (patch.get("explicit_prefs") or {}).items():
            if d not in DIMS:
                continue
            if lvl in (None, "", "quitar"):
                data["explicit_prefs"].pop(d, None)
            elif lvl in ("love", "like", "dislike", "hate"):
                data["explicit_prefs"][d] = lvl
        for t, rule in (patch.get("tag_rules") or {}).items():
            if rule in (None, "", "quitar"):
                data["tag_rules"].pop(t, None)
            elif rule in ("avoid", "never"):
                data["tag_rules"][t] = rule
        self._save(data)
        return self.settings()

    # ---------------------------------------------------------- diagnóstico
    def diagnostics(self) -> dict:
        games, data = self._load()
        by_id = {g.id: g for g in games}
        now = self.clock()
        library_updated = self.lib.stat().st_mtime
        rows, summary = [], {}
        for c in data["choices"]:
            g = by_id.get(c["appid"])
            days = (now - c["t"]) / DAY
            if days < 7:
                outcome = "pendiente"
            elif library_updated < c["t"] + 7 * DAY:
                outcome = "falta_actualizar"
            else:
                outcome = choice_outcome(c["hours_at_choice"], g.hours if g else None)
            outcome = {"played": "confirmado", "did_not_play": "no_confirmado"}.get(c.get("feedback"), outcome)
            summary[outcome] = summary.get(outcome, 0) + 1
            rows.append({"date": short_date(c["t"]),
                         "name": g.name if g else str(c["appid"]), "outcome": outcome, "origin": c.get("origin", "legacy")})
        gens = max(data.get("generations", 0), len(data["choices"]))
        return {"choices": rows[::-1], "summary": summary, "acceptance": [len(data["choices"]), gens],
                "launcher_requests": sum(c.get("launcher_requested") is True for c in data["choices"]),
                "suggestion_choices": sum(c.get("origin") in ("hand", "roulette", "continue") for c in data["choices"])}


def launch_game(launch: dict) -> bool:
    """Abre el juego con el método que declara su fuente. Solo URIs de launchers conocidos o ejecutables
    que existan en disco (rutas leídas de los archivos del propio launcher, nunca de la interfaz)."""
    if not launch:
        return False
    try:
        if launch.get("type") == "uri":
            uri = str(launch.get("value", ""))
            if not uri.split(":", 1)[0] in {"steam", "com.epicgames.launcher", "goggalaxy", "uplay", "amazon-games",
                                             "itch", "xbox", "battlenet", "origin2"}:
                return False
            os.startfile(uri)                                     # Windows
            return True
        if launch.get("type") == "exe":
            args = [str(a) for a in launch.get("args") or []]
            if args and os.path.isfile(args[0]):
                subprocess.Popen(args, close_fds=True)
                return True
    except (AttributeError, OSError):
        return False
    return False
