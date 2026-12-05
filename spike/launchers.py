"""
PLAYMIND — Conectores de otras plataformas (solo lectura, sin cuentas ni contraseñas).

Cada conector devuelve `Entry` con lo que sabe y declara lo que no (None = desconocido, Doc. 01 §4.2).

  galaxy   GOG Galaxy 2.0 (base de datos local): propiedad de TODAS las plataformas conectadas
           (Epic, GOG, Ubisoft, Steam…), horas, última partida, géneros, imágenes, DLC, ocultos y
           referencias cruzadas a Steam (para fusionar duplicados y obtener etiquetas).
  epic     Manifiestos de Epic Games Launcher: instalados.
  riot     Riot Client: LoL, TFT, Valorant, LoR, 2XKO instalados.
  xbox     Carpetas XboxGames con MicrosoftGame.config: instalados de la app Xbox.
  ubisoft  Registro de Ubisoft Connect: instalados.
  amazon   Amazon Games (SQLite local): instalados.
  itch     itch app (SQLite local): instalados.

Las bases de datos se leen sobre una COPIA temporal y en modo solo lectura.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional

PD = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
LAD = os.environ.get("LOCALAPPDATA", "")
AD = os.environ.get("APPDATA", "")

PLATFORM_NAMES = {"steam": "Steam", "epic": "Epic Games", "gog": "GOG", "uplay": "Ubisoft Connect", "riot": "Riot",
                  "xbox": "Xbox", "amazon": "Amazon Games", "itch": "itch.io", "battlenet": "Battle.net", "origin": "EA"}


@dataclass
class Entry:
    platform: str                       # steam | epic | gog | uplay | riot | xbox | amazon | itch
    key: str                            # identificador en su plataforma
    name: str
    installed: Optional[bool] = None
    minutes: Optional[int] = None
    minutes_2wks: Optional[int] = None  # actividad en los últimos 14 días, si la plataforma la deja ver
    last_played: Optional[int] = None   # epoch
    minutes_is_lower_bound: bool = False  # p. ej. Riot: los registros rotan, las horas son un mínimo
    free_catalog: bool = False          # gratuito de la plataforma, sin rastro de haberlo jugado
    steam_appid: Optional[int] = None   # referencia cruzada si se conoce
    group: Optional[str] = None         # id de juego común entre plataformas (Galaxy gameId)
    tags: list = field(default_factory=list)
    images: dict = field(default_factory=dict)
    is_dlc: bool = False
    hidden: bool = False
    launch: Optional[dict] = None       # {"type":"uri","value":...} | {"type":"exe","args":[...]}
    source: str = ""                    # conector que lo aportó


def _json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _text(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _copy_ro(path: str) -> Optional[sqlite3.Connection]:
    if not path or not os.path.exists(path):
        return None
    tmp = os.path.join(tempfile.mkdtemp(prefix="playmind_"), os.path.basename(path))
    shutil.copy2(path, tmp)
    for ext in ("-wal", "-shm"):
        if os.path.exists(path + ext):
            shutil.copy2(path + ext, tmp + ext)
    return sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)


# Géneros y temas de GOG Galaxy (estilo IGDB) → etiquetas de Steam que entiende tag_map.json
GALAXY_TAGS = {
    "Platform": "Platformer", "Role-playing (RPG)": "RPG", "Shooter": "Shooter", "Adventure": "Adventure",
    "Strategy": "Strategy", "Real Time Strategy (RTS)": "RTS", "Turn-based strategy (TBS)": "Turn-Based Strategy",
    "Tactical": "Tactical", "Puzzle": "Puzzle", "Racing": "Racing", "Sport": "Sports", "Simulator": "Simulation",
    "Fighting": "Fighting", "Hack and slash/Beat 'em up": "Hack and Slash", "Point-and-click": "Point & Click",
    "Indie": "Indie", "Arcade": "Arcade", "Visual Novel": "Visual Novel", "Card & Board Game": "Card Game",
    "Music": "Rhythm", "MOBA": "MOBA", "Quiz/Trivia": "Trivia", "Pinball": "Arcade",
    "Open world": "Open World", "Action": "Action", "Fantasy": "Fantasy", "Science fiction": "Sci-fi",
    "Horror": "Horror", "Survival": "Survival", "Stealth": "Stealth", "Comedy": "Funny", "Historical": "Historical",
    "Sandbox": "Sandbox", "Warfare": "War", "Mystery": "Mystery", "Thriller": "Thriller", "Drama": "Story Rich",
    "Kids": "Family Friendly", "Party": "Party Game", "4X (explore, expand, exploit, and exterminate)": "4X",
    "Educational": "Education", "Romance": "Romance", "Business": "Economy", "Erotic": "Sexual Content",
}


def galaxy() -> tuple[list[Entry], dict]:
    path = os.path.join(PD, "GOG.com", "Galaxy", "storage", "galaxy-2.0.db")
    con = _copy_ro(path)
    if con is None:
        return [], {"found": False}
    try:
        types = {t: i for i, t in con.execute("select id, type from GamePieceTypes")}
        pieces: dict[str, dict] = {}
        want = {types.get(t): t for t in ("title", "meta", "originalImages", "allGameReleases") if t in types}
        for rk, tid, val in con.execute("select releaseKey, gamePieceTypeId, value from GamePieces"):
            if tid in want:
                try:
                    pieces.setdefault(rk, {})[want[tid]] = json.loads(val)
                except (ValueError, TypeError):
                    pass
        props = {rk: (dlc, vis, gid) for rk, dlc, vis, gid in
                 con.execute("select releaseKey, isDlc, isVisibleInLibrary, gameId from ReleaseProperties")}
        times = {rk: m for _, rk, m in con.execute("select userId, releaseKey, minutesInGame from GameTimes")}
        last = {}
        for _, rk, d in con.execute("select userId, gameReleaseKey, lastPlayedDate from LastPlayedDates"):
            try:
                last[rk] = int(datetime.strptime(d[:19], "%Y-%m-%d %H:%M:%S").timestamp())
            except (TypeError, ValueError):
                pass
        out = []
        for (rk,) in con.execute("select releaseKey from LibraryReleases"):
            plat, _, key = rk.partition("_")
            p = pieces.get(rk, {})
            title = (p.get("title") or {}).get("title") or ""
            if not title:
                continue
            meta = p.get("meta") or {}
            tags = [GALAXY_TAGS[g] for g in (meta.get("genres") or []) + (meta.get("themes") or []) if g in GALAXY_TAGS]
            steam = None
            for rel in ((p.get("allGameReleases") or {}).get("releases") or []):
                m = re.fullmatch(r"steam_(\d+)", rel)
                if m:
                    steam = int(m.group(1))
                    break
            if plat == "steam":
                steam = int(key) if key.isdigit() else steam
            imgs = p.get("originalImages") or {}
            dlc, vis, gid = props.get(rk, (0, 1, None))
            out.append(Entry(
                platform=plat, key=key, name=title, minutes=times.get(rk), last_played=last.get(rk), steam_appid=steam,
                group=str(gid) if gid else None, tags=list(dict.fromkeys(tags)), is_dlc=bool(dlc), hidden=not vis,
                images={k: v for k, v in {"header": imgs.get("horizontalCover") or imgs.get("background"),
                                          "portrait": imgs.get("verticalCover")}.items() if v},
                launch={"type": "uri", "value": f"goggalaxy://openGameView/{rk}"}, source="galaxy",
            ))
        return out, {"found": True, "releases": len(out)}
    finally:
        con.close()


def epic() -> list[Entry]:
    out = []
    for item in glob.glob(os.path.join(PD, "Epic", "EpicGamesLauncher", "Data", "Manifests", "*.item")):
        try:
            d = _json(item)
        except (OSError, ValueError):
            continue
        cats = d.get("AppCategories") or []
        if "games" not in cats or d.get("bIsIncompleteInstall"):
            continue                                    # motores, plugins y descargas a medias fuera
        app = d.get("AppName")
        out.append(Entry("epic", d.get("CatalogItemId") or app, d.get("DisplayName") or app, installed=True,
                         launch={"type": "uri", "value": f"com.epicgames.launcher://apps/{app}?action=launch&silent=true"},
                         source="epic"))
    return out


RIOT_PRODUCTS = {   # Riot no está en Steam: etiquetas curadas a mano, en orden de importancia (como los votos de Steam)
    "league_of_legends": ("League of Legends", ["MOBA", "PvP", "Team-Based", "Competitive", "Strategy", "Multiplayer",
                                                "eSports", "Fantasy", "Action", "Free to Play", "Online Co-Op"]),
    "teamfighttactics": ("Teamfight Tactics", ["Auto Battler", "Strategy", "PvP", "Competitive", "Multiplayer",
                                              "Turn-Based Strategy", "Fantasy", "Free to Play", "Colorful"]),
    "valorant": ("VALORANT", ["FPS", "Tactical", "Hero Shooter", "Competitive", "PvP", "Shooter", "Team-Based",
                              "eSports", "Multiplayer", "First-Person", "Free to Play"]),
    "bacon": ("Legends of Runeterra", ["Card Battler", "Trading Card Game", "Strategy", "Card Game", "PvP",
                                       "Turn-Based", "Fantasy", "Deckbuilding", "Free to Play"]),
    "lion": ("2XKO", ["2D Fighter", "Fighting", "Team-Based", "PvP", "Competitive", "Multiplayer", "Online Co-Op",
                      "Fantasy", "Free to Play", "Stylized"]),
}


RIOT_GAME_LOG_DEFAULT_MIN = 30           # si no se puede medir la partida, una de LoL/TFT ronda la media hora


def _riot_install_root() -> Optional[str]:
    base = os.path.join(PD, "Riot Games")
    for y in glob.glob(os.path.join(base, "Metadata", "*", "*.product_settings.yaml")):
        m = re.search(r'product_install_root:\s*"([^"]+)"', _text(y))
        if m and os.path.isdir(m.group(1)):
            return m.group(1)
    return None


def riot_league_matches(league_dir: str) -> list[tuple[str, int, int]]:
    """Partidas en Logs/GameLogs: una carpeta por partida, con fecha de inicio en el nombre y la última
    escritura como final. El registro distingue LoL de TFT (las mascotas solo existen en TFT).
    Devuelve [(producto, inicio_epoch, minutos)]."""
    root = os.path.join(league_dir, "Logs", "GameLogs")
    out = []
    if not os.path.isdir(root):
        return out
    for d in os.listdir(root):
        try:
            start = int(datetime.strptime(d[:19], "%Y-%m-%dT%H-%M-%S").timestamp())
        except ValueError:
            continue
        path = os.path.join(root, d)
        files = [os.path.join(path, f) for f in os.listdir(path)] if os.path.isdir(path) else []
        if not files:
            continue
        end = max(int(os.path.getmtime(f)) for f in files)
        mins = (end - start) / 60
        if not 5 <= mins <= 90:
            mins = RIOT_GAME_LOG_DEFAULT_MIN
        product = "league_of_legends"
        r3d = next((f for f in files if f.endswith("r3dlog.txt")), None)
        if r3d:
            try:
                with open(r3d, encoding="utf-8", errors="replace") as fh:
                    head = fh.read(200_000)
                if "PetTFT" in head and "disabled for non TFT" not in head:
                    product = "teamfighttactics"
            except OSError:
                pass
        out.append((product, start, int(round(mins))))
    return out


def riot(now: Optional[float] = None) -> list[Entry]:
    """Riot no guarda horas jugadas en local. Se reconstruye la actividad a partir de sus registros:
    · LoL/TFT: una carpeta por partida (inicio y fin) → partidas, minutos y actividad de 2 semanas.
    · Valorant: fecha del último ShooterGame.log.
    · Cualquier producto: carpeta de metadatos = estuvo instalado alguna vez.
    Las horas son un MÍNIMO (los registros rotan). Si el Riot Client está instalado, los juegos
    gratuitos de Riot que nunca has abierto se añaden como «gratis, sin instalar»."""
    now = now or time.time()
    base = os.path.join(PD, "Riot Games")
    client = None
    try:
        client = _json(os.path.join(base, "RiotClientInstalls.json")).get("rc_default")
    except (OSError, ValueError):
        pass
    if client and not os.path.exists(client):
        client = None
    seen: dict[str, dict] = {}
    for d in glob.glob(os.path.join(base, "Metadata", "*.live")):
        product = os.path.basename(d).split(".")[0]
        if product not in RIOT_PRODUCTS:
            continue
        info = seen.setdefault(product, {"installed": False, "ever": True})
        y = os.path.join(d, os.path.basename(d) + ".product_settings.yaml")
        if os.path.exists(y):
            m = re.search(r'product_install_full_path:\s*"([^"]+)"', _text(y))
            info["installed"] = bool(m and os.path.isdir(m.group(1)))
            if m and product == "league_of_legends":
                info["dir"] = m.group(1)
    # Actividad de LoL y TFT
    league_dir = seen.get("league_of_legends", {}).get("dir")
    if not league_dir:
        root = _riot_install_root()
        if root and os.path.isdir(os.path.join(root, "League of Legends")):
            league_dir = os.path.join(root, "League of Legends")
    act: dict[str, dict] = {}
    if league_dir:
        for product, start, mins in riot_league_matches(league_dir):
            a = act.setdefault(product, {"minutes": 0, "m2w": 0, "last": 0, "matches": 0})
            a["minutes"] += mins; a["matches"] += 1
            a["last"] = max(a["last"], start + mins * 60)
            if now - start <= 14 * 86400:
                a["m2w"] += mins
    # Valorant: solo la fecha de la última sesión
    vlogs = glob.glob(os.path.join(LAD, "VALORANT", "Saved", "Logs", "ShooterGame*.log"))
    if vlogs:
        a = act.setdefault("valorant", {"minutes": None, "m2w": None, "last": 0, "matches": 0})
        a["last"] = max(int(os.path.getmtime(f)) for f in vlogs)
        if now - a["last"] <= 14 * 86400:
            a["m2w"] = None                      # sabemos que jugó, no cuánto
        seen.setdefault("valorant", {"installed": False, "ever": True})
    out = []
    for product, (name, tags) in RIOT_PRODUCTS.items():
        info, a = seen.get(product), act.get(product)
        if info is None and a is None and not client:
            continue
        launch = {"type": "exe", "args": [client, f"--launch-product={product}", "--launch-patchline=live"]} if client else None
        e = Entry("riot", product, name, installed=bool(info and info["installed"]), tags=tags, launch=launch, source="riot")
        if a:
            e.minutes = a["minutes"]; e.minutes_2wks = a["m2w"]
            e.last_played = a["last"] or None
            e.minutes_is_lower_bound = True
        elif info is None:
            e.free_catalog = True                # nunca instalado: gratis en tu cuenta de Riot
            e.minutes = 0
        out.append(e)
    return out


def xbox() -> list[Entry]:
    out = []
    for drive in "CDEFGHIJ":
        root = f"{drive}:\\XboxGames"
        if not os.path.isdir(root):
            continue                                    # solo la carpeta estándar: nada de escanear discos
        for g in os.listdir(root):
            cfg = os.path.join(root, g, "Content", "MicrosoftGame.config")
            if not os.path.exists(cfg):
                continue                                # p. ej. «GameSave» no es un juego
            txt = _text(cfg)
            name = re.search(r'DefaultDisplayName="([^"]+)"', txt)
            ident = re.search(r'<Identity[^>]*Name="([^"]+)"', txt)
            out.append(Entry("xbox", ident.group(1) if ident else g, name.group(1) if name else g, installed=True,
                             launch={"type": "uri", "value": "xbox://"}, source="xbox"))
    return out


def ubisoft() -> list[Entry]:
    try:
        import winreg
    except ImportError:
        return []
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                gid = winreg.EnumKey(k, i)
                try:
                    with winreg.OpenKey(k, gid) as sk:
                        d = winreg.QueryValueEx(sk, "InstallDir")[0]
                except OSError:
                    continue                            # entrada sin carpeta: restos de una desinstalación
                if os.path.isdir(d):
                    out.append(Entry("uplay", gid, os.path.basename(d.rstrip("/\\")), installed=True,
                                     launch={"type": "uri", "value": f"uplay://launch/{gid}/0"}, source="ubisoft"))
    except OSError:
        pass
    return out


def amazon() -> list[Entry]:
    con = _copy_ro(os.path.join(LAD, "Amazon Games", "Data", "Games", "Sql", "GameInstallInfo.sqlite"))
    if con is None:
        return []
    try:
        return [Entry("amazon", gid, title, installed=bool(inst), launch={"type": "uri", "value": f"amazon-games://play/{gid}"},
                      source="amazon")
                for gid, title, inst in con.execute("select Id, ProductTitle, Installed from DbSet")]
    except sqlite3.Error:
        return []
    finally:
        con.close()


def itch() -> list[Entry]:
    con = _copy_ro(os.path.join(AD, "itch", "db", "butler.db"))
    if con is None:
        return []
    try:
        rows = con.execute("select caves.id, games.title, games.classification from caves join games on games.id = caves.game_id")
        return [Entry("itch", cid, title, installed=True, launch={"type": "uri", "value": f"itch://caves/{cid}/launch"},
                      source="itch") for cid, title, cls in rows if cls in (None, "game")]
    except sqlite3.Error:
        return []
    finally:
        con.close()


CONNECTORS = {"galaxy": galaxy, "epic": epic, "riot": riot, "xbox": xbox, "ubisoft": ubisoft, "amazon": amazon, "itch": itch}


def scan_all() -> tuple[list[Entry], dict]:
    """Ejecuta todos los conectores. Un conector que falla no detiene a los demás."""
    entries, report = [], {}
    for name, fn in CONNECTORS.items():
        t0 = time.perf_counter()
        try:
            res = fn()
            extra = {}
            if isinstance(res, tuple):
                res, extra = res
            entries += res
            report[name] = {"ok": True, "entries": len(res), "seconds": round(time.perf_counter() - t0, 2), **extra}
        except Exception as e:                       # noqa: BLE001 — un conector roto no tumba el resto
            report[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return entries, report


# ---------------------------------------------------------------------------
# Fusión de duplicados (Doc. 01 §4.3)
# ---------------------------------------------------------------------------
_EDITION = re.compile(r"\b(game of the year|goty|definitive|deluxe|complete|ultimate|gold|premium|enhanced|remastered|"
                      r"director'?s cut|anniversary|special|standard|digital|collector'?s)( edition)?\b|\bedition\b", re.I)


def norm_title(t: str) -> str:
    t = t.lower().replace("&", "and")
    t = re.sub(r"[™®©]", "", t)
    t = _EDITION.sub("", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()
