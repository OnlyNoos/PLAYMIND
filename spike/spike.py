"""
PLAYMIND — Spike técnico de Steam (Documento 00, punto F.4).

Uso (Windows, desde D:\\PLAYMIND\\spike):
    python spike.py --offline            # solo archivos locales, sin red (segundos)
    python spike.py                      # + metadatos de 60 juegos priorizados (~6-8 min)
    python spike.py --sample 200         # muestra mayor
    python spike.py --all                # toda la biblioteca conocida (puede tardar mucho)
    set STEAM_API_KEY=xxxx && python spike.py   # + lista completa de juegos comprados (tu clave personal)

Salida en ./out (datos personales: no se sube a ningún sitio):
    report.md      informe de cobertura, tiempos y límites
    library.json   biblioteca lista para el motor  ->  python ..\\prototype\\cli.py
    local_scan.json, cache/  datos brutos (relanzar reutiliza la caché)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "prototype"))

import launchers  # noqa: E402
import steam_local  # noqa: E402
import steam_store  # noqa: E402

PLATFORM_ORDER = ["steam", "epic", "gog", "uplay", "riot", "xbox", "amazon", "itch"]
SYNTH_BASE = 2_000_000_000          # ids internos para juegos sin ficha de Steam (los appid reales son < 10^8)


def synth_id(key: str) -> int:
    import zlib
    return SYNTH_BASE + zlib.crc32(key.encode("utf-8")) % 1_000_000_000


def steam_source(a) -> dict:
    return {"platform": "steam", "key": str(a.appid), "installed": a.installed,
            "launch": {"type": "uri", "value": f"steam://rungameid/{a.appid}" if a.installed else f"steam://install/{a.appid}"}}


def entry_source(e) -> dict:
    return {"platform": e.platform, "key": e.key, "installed": e.installed, "launch": e.launch, "name": e.name}

NON_GAME_NAME = re.compile(r"\b(soundtrack|ost|dedicated server|sdk|redistributable|demo|playtest|"
                           r"benchmark|wallpaper|artbook|art book|editor|tools?)\b", re.I)
# Software que Steam clasifica como «game» (hallazgo con tu biblioteca: Wallpaper Engine, Bongo Cat)
SOFTWARE_TAGS = {"Utilities", "Software", "Design & Illustration", "Animation & Modeling", "Video Production",
                 "Audio Production", "Photo Editing", "Web Publishing", "Software Training", "Desktop Companion",
                 "Game Development"}
TYPE_MAP = {"game": "game", "dlc": "dlc", "demo": "demo", "music": "soundtrack", "mod": "game",
            "application": "software", "tool": "tool", "video": "software", "series": "software",
            "episode": "software", "hardware": "software", "advertising": "software"}


def prioritise(apps: dict) -> list:
    """Instalados → jugados recientemente → más horas → resto (§R3 de la revisión)."""
    def key(a):
        return (0 if a.installed else 1, -(a.last_played or 0), -(a.minutes or 0), a.appid)
    return [a.appid for a in sorted(apps.values(), key=key)]


def classify(app, details, tags=None) -> tuple[str, str]:
    """(tipo, origen_del_tipo)"""
    if tags and SOFTWARE_TAGS & set(tags[:5]):
        return "software", "etiquetas"
    if details and details.get("success"):
        return TYPE_MAP.get((details.get("type") or "").lower(), "unknown"), "appdetails"
    if app.name and NON_GAME_NAME.search(app.name):
        return "tool", "nombre"
    if details and not details.get("success"):
        return ("game" if (app.installed or app.minutes) else "unknown"), "retirado_de_tienda"
    return "game", "sin_verificar"


def tag_coverage(tags: list, tag_map: dict) -> float:
    if not tags:
        return 0.0
    known = tag_map["tags"]
    w = [1.0 if i < 5 else 0.7 for i in range(min(10, len(tags)))]
    return sum(wi for wi, t in zip(w, tags) if t in known) / sum(w)


def preserve_store_metadata(current: dict, previous: dict) -> None:
    """Conserva datos públicos de fichas previas. La biblioteca local manda en horas y organización."""
    richness = {"ninguna": 0, "generos": 1, "steamspy_tags": 2, "store_tags": 3}
    old_tags = previous.get("tags") or []
    if old_tags and (not current["tags"] or richness.get(previous.get("tag_source"), 0) >
                     richness.get(current.get("tag_source"), 0)):
        current["tags"] = old_tags
        current["tag_source"] = previous.get("tag_source")
    if previous.get("metadata") == "ok" and current["metadata"] != "ok":
        if current["type_source"] not in ("appdetails", "etiquetas") and previous.get("type_source") in ("appdetails", "etiquetas"):
            current["type"], current["type_source"] = previous["type"], previous["type_source"]
        current["metadata"] = "ok"
        current["descriptors"] = previous.get("descriptors") or current["descriptors"]
    if previous.get("reviews_total") and not current["reviews_total"]:
        current["reviews_total"], current["reviews_pos"] = previous["reviews_total"], previous.get("reviews_pos", 0)
    if not current["similar"]:
        current["similar"] = previous.get("similar") or []
    if not current.get("images", {}).get("header") and previous.get("images"):
        current["images"] = previous["images"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Spike técnico de Steam para PLAYMIND")
    ap.add_argument("--steam", help="Ruta de Steam (si no se detecta sola)")
    ap.add_argument("--account", type=int, help="ID de cuenta (carpeta de userdata) si hay varias")
    ap.add_argument("--sample", type=int, default=60, help="Juegos a consultar en red (por prioridad)")
    ap.add_argument("--all", action="store_true", help="Consultar todos")
    ap.add_argument("--expand", action="store_true", help="Ampliar la cobertura sin releer las fichas ya guardadas")
    ap.add_argument("--tags", choices=["both", "store", "steamspy", "none"], default="store",
                    help="store (por defecto): página de la tienda, etiquetas + reseñas en 1 petición")
    ap.add_argument("--reviews-api", action="store_true", help="probar también la API appreviews")
    ap.add_argument("--offline", action="store_true", help="No usar la red (solo caché y archivos locales)")
    ap.add_argument("--api-key", default=os.environ.get("STEAM_API_KEY"), help="Clave personal de Web API")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--similar", choices=["seeds", "all", "none"], default="seeds",
                    help="«Más como este» de Steam: de tus juegos clave (favoritos y más jugados), de todos o de ninguno")
    ap.add_argument("--no-platforms", action="store_true", help="Solo Steam (sin GOG Galaxy, Epic, Riot…)")
    ap.add_argument("--preview", action="store_true", help="Publicar una biblioteca local provisional, sin peticiones de red")
    args = ap.parse_args(argv)
    if args.preview:
        args.offline, args.api_key, args.similar = True, None, "none"

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        previous = {row["appid"]: row for row in json.loads((out / "library.json").read_text(encoding="utf-8"))["games"]}
    except (OSError, ValueError, KeyError):
        previous = {}
    tag_map = json.loads((HERE.parent / "prototype" / "tag_map.json").read_text(encoding="utf-8"))
    t_start = time.time()

    # 1. Local
    root = steam_local.find_steam_root(args.steam)
    t0 = time.perf_counter()
    scan = steam_local.scan(root, args.account)
    t_local = time.perf_counter() - t0
    (out / "local_scan.json").write_text(json.dumps(scan.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[local] Steam: {scan.steam_root}  cuenta: {scan.account_id}  apps: {len(scan.apps)}  ({t_local:.2f}s)")
    if not scan.steam_root:
        print("No se encontró Steam. Usa --steam \"C:\\ruta\\a\\Steam\"")

    fetcher = steam_store.Fetcher(out / "cache", offline=args.offline)

    # 2. Propiedad completa (opcional)
    owned = None
    if args.api_key and scan.steamid64:
        owned = steam_store.owned_games(fetcher, args.api_key, scan.steamid64)
        if owned:
            for g in owned:
                a = scan.apps.get(g["appid"]) or steam_local.LocalApp(g["appid"])
                a.name = a.name or g.get("name")
                if g.get("playtime_forever") is not None:
                    a.minutes = max(a.minutes or 0, int(g["playtime_forever"]))
                if g.get("rtime_last_played"):
                    a.last_played = max(a.last_played or 0, int(g["rtime_last_played"]))
                if a.installed is None:
                    a.installed = False
                scan.apps[g["appid"]] = a
            print(f"[owned] {len(owned)} juegos en propiedad")
        else:
            print("[owned] Sin datos: revisa la clave o que los detalles de juegos del perfil sean públicos")
    if owned is not None or root:
        for a in scan.apps.values():          # con manifiestos leídos, lo no encontrado = no instalado
            if a.installed is None and scan.sources_found.get("appmanifest_*.acf"):
                a.installed = False

    # 2b. Otras plataformas (GOG Galaxy, Epic, Riot, Xbox, Ubisoft, Amazon, itch)
    steam_owned = set(scan.apps)
    sources: dict[int, list] = {}            # appid -> fuentes no Steam
    externals: dict[str, dict] = {}          # juegos sin ficha de Steam, agrupados
    launch_report = {}
    if not args.no_platforms:
        entries, launch_report = launchers.scan_all()
        installed_epic = {launchers.norm_title(e.name) for e in entries if e.source == "epic"}
        epic_read = launch_report.get("epic", {}).get("ok")
        by_title = {launchers.norm_title(a.name): aid for aid, a in scan.apps.items() if a.name}
        group_of: dict = {}                    # ("g", gameId) | ("t", título normalizado) -> grupo
        for e in entries:
            if e.platform == "epic" and e.source == "galaxy" and epic_read:
                e.installed = launchers.norm_title(e.name) in installed_epic
            if e.is_dlc:
                continue
            if e.platform == "steam" and e.steam_appid:
                steam_owned.add(e.steam_appid)
            aid = e.steam_appid or by_title.get(launchers.norm_title(e.name))
            if aid:
                a = scan.apps.get(aid)
                if a is None:
                    a = scan.apps[aid] = steam_local.LocalApp(aid, name=e.name)
                if e.minutes is not None:
                    a.minutes = max(a.minutes or 0, e.minutes)
                if e.last_played:
                    a.last_played = max(a.last_played or 0, e.last_played)
                if e.hidden and e.platform != "steam":
                    a.hidden = a.hidden or (aid not in steam_owned)
                if e.platform != "steam":
                    sources.setdefault(aid, []).append(entry_source(e))
                if not a.name:
                    a.name = e.name
                continue
            nt = launchers.norm_title(e.name)
            gkey = group_of.get(("g", e.group)) or group_of.get(("t", nt)) or e.group or nt
            if e.group:
                group_of[("g", e.group)] = gkey
            group_of[("t", nt)] = gkey
            x = externals.setdefault(gkey, {"name": e.name, "entries": []})
            x["entries"].append(e)
        print(f"[plataformas] " + ", ".join(f"{k}: {v.get('entries', 'error')}" for k, v in launch_report.items()))
        # Juegos sin referencia a Steam: buscar su ficha por nombre exacto (sin red solo usa la caché)
        limit = None if args.all else args.sample
        for gkey, x in list(externals.items())[:limit]:
            if all(e.platform == "riot" for e in x["entries"]):
                continue                          # Riot no está en Steam: etiquetas propias
            aid = steam_store.search_app(fetcher, x["name"])
            if not aid:
                continue
            a = scan.apps.get(aid) or steam_local.LocalApp(aid, name=x["name"])
            for e in x["entries"]:
                if e.minutes is not None:
                    a.minutes = max(a.minutes or 0, e.minutes)
                if e.last_played:
                    a.last_played = max(a.last_played or 0, e.last_played)
                sources.setdefault(aid, []).append(entry_source(e))
            scan.apps[aid] = a
            del externals[gkey]
    for aid, a in scan.apps.items():          # instalado = alguna fuente lo tiene instalado
        if aid not in steam_owned:
            srcs = sources.get(aid, [])
            a.installed = True if any(s["installed"] for s in srcs) else (
                False if any(s["installed"] is False for s in srcs) else None)

    # 3. Metadatos
    order = prioritise(scan.apps)
    cached = steam_store.Fetcher(out / "cache", offline=True)
    if args.expand and not args.all:
        missing = [aid for aid in order if not previous.get(aid, {}).get("tags")
                   and not (cached.cache_dir / "store_tags" / f"{aid}.json").exists()]
        missing.sort(key=lambda aid: (not scan.apps[aid].installed, not scan.apps[aid].favorite,
                                      not scan.apps[aid].collections, -(scan.apps[aid].minutes or 0)))
        sample = missing[:args.sample]
    else:
        sample = order if args.all else order[:args.sample]
    meta = {}
    t0 = time.perf_counter()
    online_ids = set(sample)
    finished = 0
    for aid in order:
        a = scan.apps[aid]
        source = fetcher if aid in online_ids else cached
        d = steam_store.appdetails(source, aid)
        m = {"details": d}
        is_game = classify(a, d)[0] == "game"
        if is_game:
            if args.reviews_api:
                m["reviews"] = steam_store.reviews(source, aid)
            if args.tags in ("both", "store"):
                page = steam_store.store_page(source, aid)
                m["store_tags"] = (page or {}).get("tags")
                if not m.get("reviews") and page and page.get("reviews"):
                    m["reviews"] = page["reviews"]
            if args.tags in ("both", "steamspy"):
                m["steamspy_tags"] = steam_store.steamspy_tags(source, aid)
        meta[aid] = m
        if not args.offline and aid in online_ids:
            finished += 1
            if finished % 10 == 0 or finished == len(sample):
                print(f"[red] {finished}/{len(sample)}  ({time.perf_counter() - t0:.0f}s)", flush=True)
    # 3b. Señal colaborativa: «Más como este» (Steam Play Next usa la misma idea, pero solo dentro de Steam)
    similar = {}
    if args.similar != "none":
        games_ids = [aid for aid in scan.apps if aid in meta and classify(scan.apps[aid], meta[aid].get("details"),
                                                                          meta[aid].get("store_tags"))[0] == "game"]
        if args.similar == "seeds":
            fav = [aid for aid in games_ids if scan.apps[aid].favorite]
            top = sorted(games_ids, key=lambda a: -(scan.apps[a].minutes or 0))[:80]
            games_ids = list(dict.fromkeys(fav + [a for a in top if (scan.apps[a].minutes or 0) >= 120]))
        for i, aid in enumerate(games_ids, 1):
            source = cached if args.expand and aid not in online_ids else fetcher
            lst = steam_store.morelike(source, aid)
            if lst:
                similar[aid] = lst
            if not args.offline and (i % 20 == 0 or i == len(games_ids)):
                print(f"[parecidos] {i}/{len(games_ids)}", flush=True)
    t_net = time.perf_counter() - t0

    # 4. Biblioteca para el motor
    now = time.time()
    library, cov_rows, unmapped = [], [], Counter()
    for aid, a in scan.apps.items():
        m = meta.get(aid, {})
        d = m.get("details")
        typ, typ_src = classify(a, d, m.get("store_tags") or m.get("steamspy_tags"))
        name = (d or {}).get("name") or a.name
        if not name:                     # sin nombre ni ficha en la tienda: no se puede recomendar algo así
            # Aún no sincronizado o retirado: no se recomienda hasta tener ficha (se ve en la Biblioteca)
            name, typ, typ_src = f"App {aid}", "unknown", ("sin_nombre" if aid in meta else "pendiente_de_sincronizar")
        tags, tag_src = [], "ninguna"
        for src in ("store_tags", "steamspy_tags"):
            if m.get(src):
                tags, tag_src = list(m[src]), src
                break
        cats = (d or {}).get("categories", []) if d else []
        if not tags and d and d.get("success"):
            tags, tag_src = list(d.get("genres", [])), "generos"
        tags += [c for c in cats if c not in tags]
        if aid in meta and typ == "game":
            cov = tag_coverage(m.get("store_tags") or m.get("steamspy_tags") or [], tag_map)
            cov_rows.append((aid, name, tag_src, cov))
            for t in (m.get("store_tags") or m.get("steamspy_tags") or [])[:10]:
                if t not in tag_map["tags"]:
                    unmapped[t] += 1
        rv = m.get("reviews") or {}
        # Si localconfig.vdf se leyó bien y Steam no tiene horas para esta app, nunca se ha jugado con
        # esta cuenta (Steam solo escribe Playtime al jugar). Se marca como inferido, no como dato.
        minutes, hours_src = a.minutes, "registro"
        galaxy_ok = launch_report.get("galaxy", {}).get("found")
        if minutes is None and ((aid in steam_owned and scan.sources_found.get("localconfig.vdf"))
                                or (aid in sources and galaxy_ok)):
            minutes, hours_src = 0, "inferido_sin_registro"
        elif minutes is None:
            hours_src = "desconocido"
        srcs = ([steam_source(a)] if aid in steam_owned else []) + sources.get(aid, [])
        if not srcs:
            srcs = [steam_source(a)]
        installed = True if any(s["installed"] is True for s in srcs) else a.installed
        store_images = {"header": (d or {}).get("header_image"), "alternates": [(d or {}).get("capsule_image")]}
        library.append({
            "appid": aid, "name": name, "type": typ, "type_source": typ_src,
            "installed": installed,
            "hours": round(minutes / 60, 2) if minutes is not None else None,
            "hours_source": hours_src,
            "hours_2wks": round(a.minutes_2wks / 60, 2) if a.minutes_2wks is not None else None,
            "last_played_days": round((now - a.last_played) / 86400, 1) if a.last_played else None,
            "favorite": a.favorite, "hidden": a.hidden, "collections": a.collections,
            "tags": tags, "tag_source": tag_src,
            "descriptors": (d or {}).get("descriptors", []) if d else [],
            "reviews_pos": rv.get("positive", 0), "reviews_total": rv.get("total", 0),
            "metadata": "ok" if aid in meta and d else "pendiente",
            "sources": srcs, "platforms": sorted({s["platform"] for s in srcs}, key=PLATFORM_ORDER.index), "images": store_images,
            "similar": similar.get(aid, []),
        })
        if aid in previous:
            preserve_store_metadata(library[-1], previous[aid])
    # Juegos de otras plataformas sin ficha de Steam (Riot, exclusivos de Epic/GOG, Xbox…)
    for gkey, x in externals.items():
        es = x["entries"]
        mins = [e.minutes for e in es if e.minutes is not None]
        lasts = [e.last_played for e in es if e.last_played]
        inst = [e.installed for e in es]
        tags = list(dict.fromkeys(t for e in es for t in e.tags))
        imgs = next((e.images for e in es if e.images), {})
        from_galaxy = any(e.source == "galaxy" for e in es)
        minutes = max(mins) if mins else (0 if from_galaxy else None)
        m2w = [e.minutes_2wks for e in es if e.minutes_2wks is not None]
        lower = any(e.minutes_is_lower_bound for e in es)
        library.append({
            "appid": synth_id(gkey), "name": x["name"], "type": "game", "type_source": "plataforma",
            "installed": True if any(i for i in inst) else (False if any(i is False for i in inst) else None),
            "hours": round(minutes / 60, 2) if minutes is not None else None,
            "hours_source": ("registro_minimo" if lower else "registro") if mins else (
                "inferido_sin_registro" if from_galaxy else "desconocido"),
            "hours_2wks": round(max(m2w) / 60, 2) if m2w else None,
            "free_catalog": all(e.free_catalog for e in es), "last_played_days": round((now - max(lasts)) / 86400, 1) if lasts else None,
            "favorite": False, "hidden": all(e.hidden for e in es), "collections": [],
            "tags": tags, "tag_source": "plataforma" if tags else "ninguna", "descriptors": [],
            "reviews_pos": 0, "reviews_total": 0, "metadata": "plataforma",
            "sources": [entry_source(e) for e in es], "images": imgs,
            "platforms": sorted({e.platform for e in es}, key=lambda p: PLATFORM_ORDER.index(p) if p in PLATFORM_ORDER else 99),
        })
    library.sort(key=lambda g: g["appid"])
    lib_doc = {"generated": time.strftime("%Y-%m-%d %H:%M"), "source": "steam-spike", "partial": args.preview,
               "account_id": scan.account_id, "platform_scan": launch_report, "games": library}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=out, suffix=".tmp", delete=False) as target:
        tmp = Path(target.name)
        try:
            json.dump(lib_doc, target, ensure_ascii=False, indent=1)
            target.close()
            tmp.replace(out / "library.json")
        finally:
            tmp.unlink(missing_ok=True)

    if args.preview:
        print(f"[preview] Biblioteca local con {sum(g['type'] == 'game' for g in library)} juegos", flush=True)
        return

    # 5. Informe
    write_report(out, scan, owned, sample, meta, library, cov_rows, unmapped, fetcher, t_local, t_net,
                 args, time.time() - t_start)
    print(f"\nListo. Informe: {out / 'report.md'}\nBiblioteca: {out / 'library.json'}")


def write_report(out, scan, owned, sample, meta, library, cov_rows, unmapped, fetcher, t_local, t_net, args, total):
    games = [g for g in library if g["type"] == "game"]
    L = []
    w = L.append
    w("# PLAYMIND — Informe del spike técnico de Steam\n")
    w(f"Generado: {time.strftime('%Y-%m-%d %H:%M')} · Duración total: {total:.0f} s · "
      f"Modo: {'sin red' if args.offline else 'con red'} · Muestra: {len(sample)}\n")
    w("## 1. Archivos locales\n")
    w("| Archivo | Encontrado |\n| --- | --- |")
    for k, v in scan.sources_found.items():
        w(f"| `{k}` | {'✅' if v else '❌'} |")
    w(f"\nCuenta: `{scan.account_id}` · Bibliotecas: {len(scan.libraries)} · Lectura local: **{t_local:.2f} s**\n")
    for x in scan.warnings:
        w(f"- ⚠ {x}")
    inst = sum(1 for g in library if g["installed"])
    with_hours = sum(1 for g in library if g["hours"])
    with_last = sum(1 for g in library if g["last_played_days"] is not None)
    fav = sum(1 for g in library if g["favorite"])
    w("\n## 2. Qué sabemos de tu biblioteca\n")
    w("| Dato | Apps |\n| --- | --- |")
    w(f"| Apps detectadas (total) | {len(library)} |")
    w(f"| Instaladas | {inst} |")
    w(f"| Con horas > 0 | {with_hours} |")
    w(f"| Con última partida | {with_last} |")
    w(f"| Favoritos de Steam | {fav} |")
    w(f"| Ocultas en Steam | {sum(1 for g in library if g['hidden'])} |")
    w(f"| Propiedad completa vía Web API | {'sí, ' + str(len(owned)) + ' juegos' if owned else 'no (sin clave o perfil privado)'} |")
    never = sum(1 for g in library if g["hours_source"] == "inferido_sin_registro")
    w(f"\n**Conclusión R1:** sin clave de API se conocen los instalados, las horas y la última partida, y además "
      f"{never} apps sin horas registradas (probablemente nunca jugadas) que Steam guarda en tu configuración "
      "local o en tus colecciones. Lo único que no se ve son comprados que este cliente nunca ha registrado.\n")
    w("## 2b. Otras plataformas\n")
    rep = json.loads((out / "library.json").read_text(encoding="utf-8")).get("platform_scan", {})
    w("| Conector | Resultado |\n| --- | --- |")
    for k, v in rep.items():
        w(f"| {k} | {('✅ ' + str(v.get('entries')) + ' entradas') if v.get('ok') else ('❌ ' + v.get('error', ''))} |")
    pc = Counter(p for g in games for p in g.get("platforms", []))
    w("\n| Plataforma | Juegos |\n| --- | --- |")
    for p, n in pc.most_common():
        w(f"| {launchers.PLATFORM_NAMES.get(p, p)} | {n} |")
    multi = sum(1 for g in games if len(g.get("platforms", [])) > 1)
    w(f"\nJuegos que tienes en más de una plataforma (fusionados en uno): **{multi}**.\n")
    w("## 3. Tipos (filtro de «no juegos», R4)\n")
    w("| Tipo | Apps |\n| --- | --- |")
    for t, n in Counter(g["type"] for g in library).most_common():
        w(f"| {t} | {n} |")
    w("\n| Origen del tipo | Apps |\n| --- | --- |")
    for t, n in Counter(g["type_source"] for g in library).most_common():
        w(f"| {t} | {n} |")
    w("\n## 4. Fuentes de red\n")
    w("| Fuente | Peticiones | Caché | Correctas | Vacías | Errores | HTTP 429 | s/petición |\n| --- | --- | --- | --- | --- | --- | --- | --- |")
    for src, s in fetcher.stats.items():
        spr = s["seconds"] / s["requests"] if s["requests"] else 0
        w(f"| {src} | {s['requests']} | {s['cache_hits']} | {s['ok']} | {s['empty']} | {s['errors']} | {s['http_429']} | {spr:.2f} |")
    if fetcher.disabled:
        w("\nFuentes desactivadas por fallos seguidos (no disponibles desde tu red en esta ejecución): "
          + ", ".join(sorted(fetcher.disabled)) + "\n")
    w(f"\nTiempo de red: **{t_net:.0f} s** para {len(sample)} apps.")
    if sample and t_net > 0 and not args.offline:
        per = t_net / len(sample)
        w(f" Ritmo: {per:.1f} s/app → biblioteca completa ({len(library)} apps): **≈ {per * len(library) / 60:.0f} min** "
          "(confirma R3: la primera sincronización debe ser progresiva).\n")
    sampled_games = [m for aid, m in meta.items() if classify(scan.apps[aid], m.get("details"), m.get("store_tags"))[0] == "game"]
    if sampled_games:
        def pct(k):
            return 100 * sum(1 for m in sampled_games if m.get(k)) / len(sampled_games)
        w("\n| Cobertura en juegos de la muestra | % |\n| --- | --- |")
        w(f"| Etiquetas de la tienda | {pct('store_tags'):.0f} % |")
        w(f"| Etiquetas SteamSpy | {pct('steamspy_tags'):.0f} % |")
        w(f"| Reseñas | {100 * sum(1 for m in sampled_games if (m.get('reviews') or {}).get('total')) / len(sampled_games):.0f} % |")
        both = [m for m in sampled_games if m.get("store_tags") and m.get("steamspy_tags")]
        if both:
            ov = sum(len(set(m["store_tags"][:10]) & set(m["steamspy_tags"][:10])) / 10 for m in both) / len(both)
            w(f"| Coincidencia top-10 tienda vs SteamSpy | {100 * ov:.0f} % |")
    w("\n## 5. Calidad de la tabla etiqueta → dimensiones (R2)\n")
    if cov_rows:
        covs = [c for *_, c in cov_rows]
        w(f"Cobertura ponderada media de las 10 etiquetas principales: **{100 * sum(covs) / len(covs):.0f} %** "
          f"(objetivo ≥ 80 %). Juegos con cobertura < 50 %: {sum(1 for c in covs if c < 0.5)} de {len(covs)}.\n")
        w("### Etiquetas sin correspondencia más frecuentes (candidatas a añadir a `tag_map.json`)\n")
        w("| Etiqueta | Juegos |\n| --- | --- |")
        for t, n in unmapped.most_common(40):
            w(f"| {t} | {n} |")
        w("\n### Peor cubiertos\n")
        w("| Juego | Fuente | Cobertura |\n| --- | --- | --- |")
        for aid, name, src, c in sorted(cov_rows, key=lambda r: r[3])[:15]:
            w(f"| {name} | {src} | {100 * c:.0f} % |")
    else:
        w("Sin datos de etiquetas (modo sin red o muestra vacía).")
    w("\n## 6. Siguiente paso\n")
    w("1. `python ..\\prototype\\cli.py` para ver qué te recomendaría el motor con esta biblioteca.")
    w("2. Añadir a `tag_map.json` las etiquetas de la tabla 5 y relanzar (la caché evita repetir peticiones).")
    w("3. Llevar estas cifras al Documento 03.")
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
