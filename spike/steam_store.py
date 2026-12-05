"""
PLAYMIND — Spike Steam, parte 2: metadatos por RED (opcional).

Fuentes que se prueban (el objetivo del spike es MEDIR cuáles funcionan, con qué cobertura y a qué ritmo):

  appdetails   store.steampowered.com/api/appdetails      tipo, nombre, géneros, categorías, descriptores
  reviews      store.steampowered.com/appreviews/<id>     reseñas positivas / totales
  store_tags   página de la tienda (InitAppTagModal)      etiquetas de usuario con votos  [scraping: solo spike]
  steamspy     steamspy.com/api.php                        etiquetas con votos (tercero)
  owned        IPlayerService/GetOwnedGames                lista completa de juegos (necesita TU clave de API)

Respeta límites: intervalo mínimo por servidor, espera ante 429 y caché en disco (relanzar continúa).
Solo usa la biblioteca estándar de Python.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

UA = "PLAYMIND-spike/0.1 (+uso personal, prueba técnica)"
MIN_INTERVAL = {"store.steampowered.com": 1.6, "steamspy.com": 1.1, "api.steampowered.com": 0.5}


class Fetcher:
    MAX_CONSECUTIVE_FAILURES = 3      # cortacircuitos: una fuente caída no bloquea todo el spike

    def __init__(self, cache_dir: Path, timeout: float = 10.0, offline: bool = False):
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.offline = offline
        self._last: dict[str, float] = {}
        self.stats: dict[str, dict] = {}
        self._fails: dict[str, int] = {}
        self.disabled: set[str] = set()

    def _stat(self, source: str) -> dict:
        return self.stats.setdefault(source, {"requests": 0, "cache_hits": 0, "ok": 0, "empty": 0,
                                              "errors": 0, "http_429": 0, "seconds": 0.0})

    def get(self, source: str, key: str, url: str, *, headers: Optional[dict] = None, as_text=False,
            transform=None):
        """Devuelve payload o None. Cachea las respuestas correctas (tras `transform`, para no guardar
        megas innecesarios). Tras varios fallos seguidos, desactiva la fuente durante esta ejecución."""
        st = self._stat(source)
        cpath = self.cache_dir / source / f"{key}.json"
        if cpath.exists():
            st["cache_hits"] += 1
            return json.loads(cpath.read_text(encoding="utf-8"))["payload"]
        if self.offline or source in self.disabled:
            return None
        payload = self._fetch(source, url, headers, as_text)
        if payload is None:
            self._fails[source] = self._fails.get(source, 0) + 1
            if self._fails[source] >= self.MAX_CONSECUTIVE_FAILURES:
                self.disabled.add(source)
                print(f"[aviso] {source}: {self._fails[source]} fallos seguidos, se desactiva en esta ejecución",
                      flush=True)
            return None
        self._fails[source] = 0
        if transform:
            payload = transform(payload)
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps({"url": url.split("key=")[0], "t": time.time(), "payload": payload},
                                    ensure_ascii=False), encoding="utf-8")
        return payload

    def _fetch(self, source, url, headers, as_text):
        st = self._stat(source)
        host = urllib.parse.urlparse(url).netloc
        for attempt in range(4):
            wait = MIN_INTERVAL.get(host, 1.0) - (time.monotonic() - self._last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            t0 = time.monotonic()
            self._last[host] = t0
            st["requests"] += 1
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw = r.read().decode("utf-8", errors="replace")
                st["seconds"] += time.monotonic() - t0
                return raw if as_text else json.loads(raw)
            except urllib.error.HTTPError as e:
                st["seconds"] += time.monotonic() - t0
                if e.code == 429:
                    st["http_429"] += 1
                    if attempt < 2:
                        time.sleep(30 * (attempt + 1))
                        continue
                if e.code in (500, 502, 503) and attempt < 3:
                    time.sleep(5)
                    continue
                st["errors"] += 1
                return None
            except (urllib.error.URLError, TimeoutError, ValueError, OSError):
                st["seconds"] += time.monotonic() - t0
                st["errors"] += 1
                if attempt < 1:
                    time.sleep(3)
                    continue
                return None
        st["errors"] += 1
        return None


# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
def appdetails(f: Fetcher, appid: int) -> Optional[dict]:
    p = f.get("appdetails", str(appid),
              f"https://store.steampowered.com/api/appdetails?appids={appid}&l=english&cc=es")
    st = f._stat("appdetails")
    if not p or str(appid) not in p:
        return None
    node = p[str(appid)]
    if not node.get("success"):
        st["empty"] += 1
        return {"success": False}
    d = node.get("data", {})
    st["ok"] += 1
    return {
        "success": True,
        "type": d.get("type"),
        "name": d.get("name"),
        "header_image": d.get("header_image"),
        "capsule_image": d.get("capsule_imagev5") or d.get("capsule_image"),
        "genres": [g.get("description") for g in d.get("genres", []) if g.get("description")],
        "categories": [c.get("description") for c in d.get("categories", []) if c.get("description")],
        "descriptors": [int(i) for i in (d.get("content_descriptors") or {}).get("ids", []) or []],
        "required_age": d.get("required_age"),
        "release": (d.get("release_date") or {}).get("date"),
        "fullgame": (d.get("fullgame") or {}).get("appid"),
    }


def reviews(f: Fetcher, appid: int) -> Optional[dict]:
    p = f.get("reviews", str(appid),
              f"https://store.steampowered.com/appreviews/{appid}?json=1&language=all&purchase_type=all"
              f"&num_per_page=1&filter=all",
              transform=lambda d: {"query_summary": (d or {}).get("query_summary")})
    st = f._stat("reviews")
    q = (p or {}).get("query_summary")
    if not q:
        return None
    st["ok" if q.get("total_reviews") else "empty"] += 1
    return {"positive": q.get("total_positive", 0), "total": q.get("total_reviews", 0),
            "desc": q.get("review_score_desc")}


_TAG_RE = re.compile(r"InitAppTagModal\(\s*\d+\s*,\s*(\[.*?\])\s*,", re.S)
_REV_RE = re.compile(r'data-tooltip-html="(\d+)% of the ([\d,.]+) user reviews ([^"]*?)"')


def parse_store_reviews(html: str) -> Optional[dict]:
    """Resumen de reseñas desde la propia página de la tienda (la API appreviews dejó de responder JSON
    en el spike del 22-11-2026). Se toma la fila con más reseñas que no sea «last 30 days»."""
    best = None
    for pct, n, scope in _REV_RE.findall(html or ""):
        if "30 days" in scope:
            continue
        total = int(n.replace(",", "").replace(".", ""))
        if best is None or total > best["total"]:
            best = {"positive": round(int(pct) / 100 * total), "total": total, "pct": int(pct)}
    return best


def store_tags(f: Fetcher, appid: int) -> Optional[list]:
    def extract(html):
        rv = parse_store_reviews(html)
        m = _TAG_RE.search(html or "")
        if not m:
            return {"tags": [], "reviews": rv}
        try:
            tags = json.loads(m.group(1))
        except ValueError:
            return {"tags": [], "reviews": rv}
        tags.sort(key=lambda t: -int(t.get("count", 0)))
        return {"tags": [t["name"] for t in tags if t.get("name")], "reviews": rv}

    p = f.get("store_tags", str(appid), f"https://store.steampowered.com/app/{appid}/?l=english",
              headers={"Cookie": "birthtime=0; lastagecheckage=1-0-1980; wants_mature_content=1"},
              as_text=True, transform=extract)
    st = f._stat("store_tags")
    if p is None:
        return None
    if isinstance(p, str):          # caché antigua con el HTML completo
        p = extract(p)
    if "reviews" not in p:          # caché de la primera versión: sin reseñas, se vuelve a pedir
        (f.cache_dir / "store_tags" / f"{appid}.json").unlink(missing_ok=True)
        return store_tags(f, appid)
    st["ok" if p["tags"] else "empty"] += 1
    return p


def store_page(f: Fetcher, appid: int) -> Optional[dict]:
    """Etiquetas + resumen de reseñas en UNA petición."""
    return store_tags(f, appid)


_MORELIKE_RE = re.compile(r'data-ds-appid="(\d+)"')


def parse_morelike(html: str, appid: int, limit: int = 60) -> list:
    out = []
    for m in _MORELIKE_RE.finditer(html):
        a = int(m.group(1))
        if a != appid and a not in out:
            out.append(a)
        if len(out) >= limit:
            break
    return out


def morelike(f: Fetcher, appid: int) -> Optional[list]:
    """«Más como este» de la tienda de Steam: juegos que el filtrado colaborativo de Steam relaciona con
    éste (lo que juega la gente a la que le gusta). Es la señal que no sale de las etiquetas. Orden =
    relevancia. Una petición por juego, cacheada."""
    return f.get("morelike", str(appid), f"https://store.steampowered.com/recommended/morelike/app/{appid}/",
                 headers={"Accept-Language": "es-ES"}, as_text=True,
                 transform=lambda html: parse_morelike(html, appid))


def steamspy_tags(f: Fetcher, appid: int) -> Optional[list]:
    p = f.get("steamspy", str(appid), f"https://steamspy.com/api.php?request=appdetails&appid={appid}")
    st = f._stat("steamspy")
    if p is None:
        return None
    tags = p.get("tags")
    if not isinstance(tags, dict) or not tags:
        st["empty"] += 1
        return []
    st["ok"] += 1
    return [k for k, _ in sorted(tags.items(), key=lambda kv: -int(kv[1]))]


def owned_games(f: Fetcher, key: str, steamid64: str) -> Optional[list]:
    url = ("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?"
           + urllib.parse.urlencode({"key": key, "steamid": steamid64, "include_appinfo": 1,
                                     "include_played_free_games": 1, "format": "json"}))
    p = f.get("owned", steamid64, url)
    games = ((p or {}).get("response") or {}).get("games")
    st = f._stat("owned")
    if games is None:
        st["empty"] += 1
        return None
    st["ok"] += 1
    return games


def search_app(f: Fetcher, name: str) -> Optional[int]:
    """Busca en la tienda de Steam un juego por nombre y devuelve su appid SOLO si el título normalizado
    coincide exactamente (mejor no clasificar que clasificar con la ficha de otro juego)."""
    from launchers import norm_title
    key = norm_title(name)
    if not key:
        return None
    p = f.get("search", re.sub(r"[^a-z0-9]+", "_", key)[:80],
              "https://store.steampowered.com/api/storesearch/?" + urllib.parse.urlencode({"term": name, "l": "english", "cc": "es"}))
    st = f._stat("search")
    for it in (p or {}).get("items", []):
        if norm_title(it.get("name", "")) == key:
            st["ok"] += 1
            return int(it["id"])
    st["empty"] += 1
    return None
