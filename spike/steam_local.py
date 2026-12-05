"""
PLAYMIND — Spike Steam, parte 1: lectura de archivos LOCALES (sin red, sin claves, sin contraseñas).

Qué lee (solo lectura):
  <Steam>/config/libraryfolders.vdf           bibliotecas en cada disco
  <biblioteca>/steamapps/appmanifest_*.acf   juegos instalados (nombre, tamaño, carpeta)
  <Steam>/config/loginusers.vdf              usuario más reciente
  <Steam>/userdata/<id>/config/localconfig.vdf   horas (minutos), horas 2 semanas, última partida
  <Steam>/userdata/<id>/7/remote/sharedconfig.vdf  colecciones antiguas («favorite»)
  <Steam>/userdata/<id>/config/cloudstorage/cloud-storage-namespace-1.json  colecciones nuevas

Lo que NO puede saber sin red: la lista completa de juegos comprados que nunca has abierto en este
equipo (eso necesita la Web API, ver steam_store.py) y los nombres de juegos no instalados.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

STEAMID64_BASE = 76561197960265728

# Appids que nunca son juegos (redistribuibles, herramientas de Steam)
KNOWN_NON_GAMES = {228980, 1070560, 1391110, 1628350, 1493710, 1826330, 2180100, 1161040}  # redistribuibles y runtimes


# ---------------------------------------------------------------------------
# Parser de VDF/ACF en texto (formato KeyValues de Valve)
# ---------------------------------------------------------------------------
_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|(//[^\n]*)|([^\s{}"]+)')


def parse_vdf(text: str) -> dict:
    """Parser tolerante: claves sin distinción de mayúsculas se conservan tal cual; las claves
    duplicadas se quedan con el último valor. Devuelve dicts anidados de str."""
    stack: list[dict] = [{}]
    key: Optional[str] = None
    for m in _TOKEN.finditer(text):
        quoted, brace, comment, bare = m.groups()
        if comment is not None:
            continue
        if brace == "{":
            new: dict = {}
            stack[-1][key if key is not None else ""] = new
            stack.append(new)
            key = None
        elif brace == "}":
            if len(stack) > 1:
                stack.pop()
            key = None
        else:
            tok = quoted if quoted is not None else bare
            if quoted is not None:
                tok = tok.replace('\\"', '"').replace("\\\\", "\\")
            if key is None:
                key = tok
            else:
                stack[-1][key] = tok
                key = None
    return stack[0]


def ci_get(d: dict, *path, default=None):
    """Acceso por ruta sin distinguir mayúsculas (Valve mezcla 'Apps' y 'apps')."""
    cur = d
    for p in path:
        if not isinstance(cur, dict):
            return default
        low = {k.lower(): k for k in cur}
        k = low.get(p.lower())
        if k is None:
            return default
        cur = cur[k]
    return cur


# ---------------------------------------------------------------------------
# Localizar Steam
# ---------------------------------------------------------------------------
def find_steam_root(explicit: Optional[str] = None) -> Optional[Path]:
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    candidates = []
    if sys.platform == "win32":
        try:
            import winreg
            for hive, sub, val in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                   (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
                try:
                    with winreg.OpenKey(hive, sub) as k:
                        candidates.append(Path(winreg.QueryValueEx(k, val)[0]))
                except OSError:
                    pass
        except ImportError:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            if os.environ.get(env):
                candidates.append(Path(os.environ[env]) / "Steam")
    candidates += [Path.home() / ".steam" / "steam", Path.home() / ".local/share/Steam"]
    for c in candidates:
        if (c / "config").exists():
            return c
    return None


# ---------------------------------------------------------------------------
# Modelo de salida
# ---------------------------------------------------------------------------
@dataclass
class LocalApp:
    appid: int
    name: Optional[str] = None
    installed: Optional[bool] = None
    size_bytes: Optional[int] = None
    install_dir: Optional[str] = None
    library: Optional[str] = None
    minutes: Optional[int] = None           # tiempo total registrado en este cliente
    minutes_2wks: Optional[int] = None
    last_played: Optional[int] = None       # epoch (s)
    favorite: bool = False
    collections: list = field(default_factory=list)
    hidden: bool = False


@dataclass
class LocalScan:
    steam_root: Optional[str]
    account_id: Optional[int]
    steamid64: Optional[str]
    persona: Optional[str]
    libraries: list
    apps: dict                              # appid -> LocalApp
    sources_found: dict                     # archivo -> bool
    warnings: list

    def to_json(self) -> dict:
        d = asdict(self)
        d["apps"] = {str(k): asdict(v) for k, v in self.apps.items()}
        return d


def _read(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _int(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def scan(steam_root: Optional[Path], account_id: Optional[int] = None) -> LocalScan:
    warnings, found, apps = [], {}, {}
    if steam_root is None:
        return LocalScan(None, None, None, None, [], {}, {}, ["No se ha encontrado la instalación de Steam."])

    def app(aid: int) -> LocalApp:
        if aid not in apps:
            apps[aid] = LocalApp(aid)
        return apps[aid]

    # 1. Bibliotecas e instalados
    libs = []
    txt = _read(steam_root / "config" / "libraryfolders.vdf") or _read(steam_root / "steamapps" / "libraryfolders.vdf")
    found["libraryfolders.vdf"] = txt is not None
    if txt:
        root = ci_get(parse_vdf(txt), "libraryfolders") or {}
        for k, v in root.items():
            if isinstance(v, dict) and ci_get(v, "path"):
                libs.append(ci_get(v, "path"))
            elif isinstance(v, str) and k.isdigit():      # formato antiguo
                libs.append(v)
    if str(steam_root) not in libs:
        libs.insert(0, str(steam_root))
    n_manifests = 0
    for lib in libs:
        sa = Path(lib) / "steamapps"
        for mf in sorted(sa.glob("appmanifest_*.acf")):
            data = ci_get(parse_vdf(_read(mf) or ""), "AppState") or {}
            aid = _int(ci_get(data, "appid"))
            if aid is None:
                continue
            n_manifests += 1
            a = app(aid)
            a.name = ci_get(data, "name") or a.name
            a.installed = True
            a.size_bytes = _int(ci_get(data, "SizeOnDisk"))
            a.install_dir = ci_get(data, "installdir")
            a.library = lib
            lp = _int(ci_get(data, "LastPlayed"))
            if lp:
                a.last_played = max(a.last_played or 0, lp)
    found["appmanifest_*.acf"] = n_manifests > 0

    # 2. Usuario
    persona, sid64 = None, None
    txt = _read(steam_root / "config" / "loginusers.vdf")
    found["loginusers.vdf"] = txt is not None
    if txt:
        users = ci_get(parse_vdf(txt), "users") or {}
        best = None
        for sid, info in users.items():
            if not isinstance(info, dict):
                continue
            ts = _int(ci_get(info, "Timestamp")) or 0
            recent = ci_get(info, "MostRecent") == "1"
            score = (recent, ts)
            if best is None or score > best[0]:
                best = (score, sid, ci_get(info, "PersonaName"))
        if best:
            sid64, persona = best[1], best[2]
    ud = steam_root / "userdata"
    if account_id is None and sid64 and _int(sid64):
        account_id = _int(sid64) - STEAMID64_BASE
    if account_id is None and ud.exists():           # fallback: carpeta de usuario más reciente
        dirs = [d for d in ud.iterdir() if d.is_dir() and d.name.isdigit() and d.name != "0"]
        if dirs:
            account_id = int(max(dirs, key=lambda d: d.stat().st_mtime).name)
            warnings.append("Usuario deducido por la carpeta userdata más reciente.")
    if account_id is not None and sid64 is None:
        sid64 = str(account_id + STEAMID64_BASE)

    # 3. Horas y última partida
    if account_id is not None:
        txt = _read(ud / str(account_id) / "config" / "localconfig.vdf")
        found["localconfig.vdf"] = txt is not None
        if txt:
            root = parse_vdf(txt)
            apps_node = ci_get(root, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps") \
                or ci_get(root, "UserLocalConfigStore", "Software", "Valve", "Steam", "Apps") or {}
            for k, v in apps_node.items():
                aid = _int(k)
                if aid is None or not isinstance(v, dict):
                    continue
                pt, p2, lp = _int(ci_get(v, "Playtime")), _int(ci_get(v, "Playtime2wks")), _int(ci_get(v, "LastPlayed"))
                if pt is None and lp is None and p2 is None:
                    continue
                a = app(aid)
                a.minutes = pt if pt is not None else a.minutes
                a.minutes_2wks = p2
                if lp:
                    a.last_played = max(a.last_played or 0, lp)
        # 4. Colecciones / favoritos
        txt = _read(ud / str(account_id) / "7" / "remote" / "sharedconfig.vdf")
        found["sharedconfig.vdf"] = txt is not None
        if txt:
            node = ci_get(parse_vdf(txt), "UserRoamingConfigStore", "Software", "Valve", "Steam", "apps") or {}
            for k, v in node.items():
                aid = _int(k)
                if aid is None or not isinstance(v, dict):
                    continue
                tags = ci_get(v, "tags") or {}
                names = list(tags.values()) if isinstance(tags, dict) else []
                if names:
                    a = app(aid)
                    a.collections = sorted(set(a.collections) | set(names))
                    a.favorite = a.favorite or "favorite" in names
                if ci_get(v, "Hidden") == "1":
                    app(aid).hidden = True
        cs = ud / str(account_id) / "config" / "cloudstorage" / "cloud-storage-namespace-1.json"
        txt = _read(cs)
        found["cloud-storage-namespace-1.json"] = txt is not None
        if txt:
            try:
                for entry in json.loads(txt):
                    key, val = entry[0], entry[1]
                    if not key.startswith("user-collections.") or val.get("is_deleted"):
                        continue
                    coll = json.loads(val.get("value") or "{}")
                    cid, cname = coll.get("id", ""), coll.get("name") or key
                    for aid in coll.get("added", []):
                        a = app(int(aid))
                        if cid == "favorite":
                            a.favorite = True
                        elif cid == "hidden":
                            a.hidden = True
                        else:
                            a.collections = sorted(set(a.collections) | {cname})
            except (ValueError, KeyError, TypeError, IndexError) as e:
                warnings.append(f"No se pudo interpretar cloud-storage-namespace-1.json: {e}")
    else:
        warnings.append("No se ha podido identificar la cuenta de Steam en este equipo.")

    for aid in list(apps):
        if aid in KNOWN_NON_GAMES:
            del apps[aid]
    return LocalScan(str(steam_root), account_id, sid64, persona, libs, apps, found, warnings)


if __name__ == "__main__":
    s = scan(find_steam_root(sys.argv[1] if len(sys.argv) > 1 else None))
    print(json.dumps(s.to_json(), ensure_ascii=False, indent=1)[:4000])
