"use strict";
/* PLAYMIND — interfaz. Sin dependencias. Todo el texto de datos se inserta con textContent. */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false)
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return el;
}

async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", body: JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Playmind": "1" },
  };
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || `Error ${r.status}`), { code: data.code, can_sync: data.can_sync });
  return data;
}

const say = (text) => { $("#bubble").textContent = text; };
let toastTimer;
function toast(text) {
  const t = $("#toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
}
function thinking(on) { $(".mindy").classList.toggle("thinking", on && FX.anim); }

/* ------------------------------------------------------------------ navegación */
const loaded = {};
function show(view) {
  $$(".nav").forEach((b) => {
    const active = b.dataset.view === view;
    b.classList.toggle("on", active);
    if (active) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  $$(".view").forEach((v) => v.classList.toggle("on", v.id === `view-${view}`));
  if (!loaded[view] && LOADERS[view]) { loaded[view] = true; LOADERS[view](); }
  const line = { roulette: t("Gira la ruleta. Lo que salga, se juega."), mood: t("Dime cómo estás y te busco algo a tu medida."), library: t("Aquí está todo. Sí, todo eso lo compraste tú."),
    profile: t("Esto es lo que he deducido. Si me equivoco, corrígeme."), settings: t("Cuanto más me cuentes, mejor reparto.") }[view];
  if (line) say(line);
  window.scrollTo({ top: 0 });
}
$$(".nav").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));

/* ------------------------------------------------------------------ cartas */
const SLOT = {
  afinidad: { rank: "A", suit: "♠", cls: "a", name: t("Tu apuesta segura") },
  alternativa: { rank: "K", suit: "♦", cls: "k", name: t("Una alternativa") },
  descubrimiento: { rank: "JK", suit: "✦", cls: "joker", name: t("El comodín") },
};
const TILTS = ["-0.8deg", "0deg", "0.8deg"];
const coverChoice = new Map();

function art(g, kind = "header") {
  const words = (g.name || "").match(/[\p{L}\p{N}]+/gu) || [];
  const initial = words.slice(0, 2).map((word) => Array.from(word)[0]).join("").toLocaleUpperCase() || "?";
  const tone = (Math.abs(g.id || 0) % 4) + 1;
  const wrap = h("div", { class: "art", "data-tone": tone, "aria-hidden": "true" }, h("span", { class: "fallback" }, initial));
  const options = [g.images?.[kind], ...(g.images?.alternates || []), g.images?.portrait].filter(Boolean);
  const key = `${g.id}:${kind}`;
  const previous = coverChoice.get(key);
  const sources = [...new Set([options[0]?.startsWith("/cover/") ? options[0] : null,
    options.includes(previous) ? previous : null, ...options].filter(Boolean))];
  if (!sources.length) return wrap;
  const img = h("img", { alt: "", loading: "lazy", decoding: "async" });
  img.addEventListener("load", () => {
    wrap.classList.add("has-cover");
    if (coverChoice.size >= 300) coverChoice.delete(coverChoice.keys().next().value);
    coverChoice.set(key, img.getAttribute("src"));
  });
  img.addEventListener("error", () => {
    if (sources.length) img.src = sources.shift();
    else img.remove();
  });
  img.src = sources.shift();
  wrap.append(img);
  return wrap;
}

function hoursText(hours) {
  if (hours === null || hours === undefined) return t("Horas desconocidas");
  if (hours === 0) return t("Sin empezar");
  return hours < 1 ? t("{0} min jugados", Math.round(hours * 60)) : t("{0} h jugadas", localeNumber.format(hours));
}

let shownIds = new Set();

function card(rec, i, isNew) {
  const s = SLOT[rec.slot] || SLOT.alternativa;
  const low = rec.label === t("Exploratoria");
  const hunch = rec.label === t("Coincidencia parcial");
  const ready = rec.launch_ready;
  const availability = ready ? t("Listo para jugar") : rec.installed === true ? t("Instalado · sin ruta") :
    rec.installed === false ? t("Requiere instalación") : t("Instalación sin verificar");
  const reasons = [
    ...rec.reasons.map((x) => h("li", {}, x)),
    ...rec.warnings.filter((x) => x !== t("Tendrás que instalarlo.")).map((x) => h("li", { class: "warn" }, x)),
    ...rec.now.filter((x) => x !== t("Ya está instalado: puedes empezar ahora.")).map((x) => h("li", { class: "now" }, x)),
  ];
  const menu = h("div", { class: "menu", id: `discard-${rec.id}` },
    discardItem(rec, "skip_today", t("Hoy no me apetece"), t("Mañana vuelve. No aprendo nada de esto.")),
    discardItem(rec, "not_interested", t("No me interesa"), t("Aparecerá mucho menos.")),
    discardItem(rec, "already_played", t("Ya lo he jugado"), t("Bajo su prioridad.")),
    discardItem(rec, "tried_disliked", t("Lo probé y no me gustó"), t("Se retira y sus estilos pierden peso en tu perfil.")),
  );
  const discardBtn = h("button", {
    class: "linkbtn", "aria-controls": menu.id, "aria-expanded": "false",
    onclick: (e) => { e.stopPropagation(); toggleMenu(menu, discardBtn); },
  }, t("Descartar"));
  const el = h("article", { class: `card ${s.cls}${isNew ? " new" : ""}`, style: `--tilt:${TILTS[i % 3]}`, "data-id": rec.id },
    h("div", { class: "back", "aria-hidden": "true" }),
    h("div", { class: "index", "aria-hidden": "true" }, h("b", {}, s.rank), h("i", {}, s.suit)),
    h("div", { class: "face" },
      art(rec),
      h("p", { class: "slotname" }, s.name),
      h("h3", {}, rec.name),
      h("div", { class: "badges" },
        h("span", { class: `badge match${low ? " low" : ""}${hunch ? " hunch" : ""}`,
          title: rec.personal_match ? t("Basado en tu historial, opiniones o juegos relacionados") : t("Con poca evidencia personal") }, rec.label),
        h("span", { class: "badge" }, hoursText(rec.hours)),
        h("span", { class: `badge${ready ? " ready" : ""}` }, availability),
        (rec.platforms || []).map((p) => h("span", { class: "badge plat" }, p)),
      ),
      h("div", { class: "actions" },
        h("button", { class: "btn small", disabled: rec.launch_available === false, onclick: () => play(rec, "hand") }, rec.launch_label || t("Jugar")),
        h("button", { class: "linkbtn", onclick: (e) => { DEALER.pop(e.currentTarget, "♥"); act(rec, "like"); } }, rec.played ? t("Me gusta") : t("Buena idea")),
        h("button", { class: "linkbtn", onclick: (e) => { DEALER.pop(e.currentTarget, "★"); act(rec, "save"); } }, t("Guardar")),
        h("span", { class: "discard" }, discardBtn, menu),
      ),
      h("ul", { class: "reasons" }, reasons.slice(0, 2)),
      reasons.length > 2 ? h("details", { class: "card-details" }, h("summary", {}, t("Más motivos")),
        h("ul", { class: "reasons" }, reasons.slice(2))) : null,
      sessionEditor(rec),
    ),
  );
  return el;
}

function discardItem(rec, action, label, help) {
  return h("button", { onclick: () => discard(rec, action) }, label, h("small", {}, help));
}

function toggleMenu(menu, btn) {
  const open = !menu.classList.contains("open");
  closeMenus();
  menu.classList.toggle("open", open);
  btn.setAttribute("aria-expanded", String(open));
  if (open) menu.querySelector("button").focus();
}
function closeMenus(restoreFocus = false) {
  $$(".menu.open").forEach((menu) => {
    menu.classList.remove("open");
    const trigger = menu.previousElementSibling;
    trigger.setAttribute("aria-expanded", "false");
    if (restoreFocus) trigger.focus();
  });
}
document.addEventListener("click", () => closeMenus());
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenus(true); });

function selectChip(chips, selected) {
  chips.forEach((chip) => {
    const active = chip === selected;
    chip.classList.toggle("on", active);
    chip.setAttribute("aria-pressed", String(active));
  });
}

function renderContinue(c) {
  const box = $("#continue");
  box.replaceChildren();
  if (!c) return;
  const coin = h("div", { class: "chipcoin", "aria-hidden": "true" }, h("span", {}, "▶"));
  box.append(h("div", { class: "continue" },
    coin,
    h("div", { class: "txt" },
      h("strong", {}, t("Continuar con {0}", c.name)),
      h("small", {}, t("Llevas {0} h estas dos semanas. Va en serio.", String(c.hours_2wks.toFixed(1)).replace(".", ",")))),
    h("button", { class: "btn alt small", disabled: c.launch_available === false, onclick: () => play(c, "continue") }, c.launch_label || t("Seguir jugando")),
    h("button", { class: "linkbtn on-dark", title: t("Mañana vuelve a aparecer"), onclick: async () => {
      await act(c, "skip_today"); renderContinue(null);
    } }, t("Hoy no")),
  ));
  DEALER.coin(coin);
}

function renderHand(data, { animate = true } = {}) {
  handRevision = data.revision;
  renderContinue(data.continue);
  renderSessionFeedback(data.session_feedback);
  const hand = $("#hand");
  const prev = shownIds;
  shownIds = new Set(data.recs.map((r) => r.id));
  hand.replaceChildren();
  if (!data.recs.length) {
    const why = data.notices.length ? data.notices[data.notices.length - 1] : t("Tu biblioteca está vacía.");
    const actions = [];
    if (data.mode_unavailable && activeMood) actions.push(h("button", { class: "btn small", onclick: () => show("mood") }, t("Cambiar compañía")));
    if (data.excluded.ya_mostrado_en_sesion) actions.push(h("button", { class: "btn small alt", onclick: () => deal("reset") }, t("Volver a ver cartas de esta sesión")));
    if (data.excluded.sin_afinidad) actions.push(h("button", { class: "btn small alt", onclick: () => show("profile") }, t("Ver mi perfil de gustos")));
    if (data.only_installed) actions.push(h("button", { class: "btn small alt", onclick: () => show("settings") }, t("Revisar el filtro global de instalación")));
    else if (data.ready_only) actions.push(h("button", { class: "btn small alt", onclick: () => {
      setReadyOnly(false);
      deal("new");
    } }, t("Permitir juegos sin instalar")));
    if (!actions.length) actions.push(h("button", { class: "btn small alt", onclick: () => show(activeMood ? "mood" : "library") }, activeMood ? t("Ajustar Mood") : t("Abrir Biblioteca")));
    hand.append(h("div", { class: "empty" }, h("strong", {}, t("No hay cartas con estos filtros.")), why,
      h("div", { class: "empty-actions" }, actions)));
  } else {
    data.recs.forEach((r, i) => hand.append(card(r, i, !prev.has(r.id))));
    if (animate) DEALER.deal($$(".card.new", hand));
  }
  $("#notices").replaceChildren(...(data.recs.length ? data.notices : data.notices.slice(0, -1)).map((n) => h("li", {}, n)));
  const note = $("#clock-note");
  note.hidden = !data.clock;
  note.textContent = data.clock || "";
  say(data.mascot);
}

function renderSessionFeedback(choice) {
  const box = $("#session-feedback");
  box.hidden = !choice;
  box.replaceChildren();
  if (!choice) return;
  const buttons = [["played", t("Sí")], ["did_not_play", t("No")], ["dismissed", t("Omitir")]];
  box.append(h("strong", {}, t("¿Llegaste a jugar a {0}?", choice.name)),
    h("div", { class: "feedback-buttons" }, buttons.map(([answer, label]) => h("button", {
      class: "linkbtn", onclick: async () => {
        try {
          await api("/api/feedback", { id: choice.id, t: choice.t, answer });
          renderSessionFeedback(null);
          loaded.settings = false;
          if (answer !== "dismissed") toast(t("Respuesta guardada."));
        } catch (e) { showError(e); }
      },
    }, label))));
}

function skeleton() {
  $("#hand").replaceChildren(...[0, 1, 2].map(() => h("div", { class: "skeleton", "aria-hidden": "true" })));
}

let dealing = false, queuedDeal = null, activeMood = null, quickMin = "", readyOnly = false, handRevision = null;

function requestHand(mode, drop) {
  const revision = mode === "replace" ? handRevision : undefined;
  if (activeMood) return api("/api/mood", { ...activeMood, mode, drop, revision, ready_only: readyOnly });
  const q = new URLSearchParams({ mode });
  if (quickMin) q.set("min", quickMin);
  if (readyOnly) q.set("ready", "1");
  if (drop !== undefined) q.set("drop", drop);
  if (revision !== undefined && revision !== null) q.set("revision", revision);
  return api(`/api/recommend?${q}`);
}

async function deal(mode = "new") {
  if (dealing) { queuedDeal = mode; return; }
  dealing = true;
  const btn = $("#reroll");
  btn.disabled = true; thinking(true);
  const moodAtRequest = Boolean(activeMood);
  const request = requestHand(mode).then((value) => ({ value }), (error) => ({ error }));
  let shuffling = null;
  try {
    if ($$("#hand .card").length) {
      await DEALER.gather();                       // el crupier recoge la mano anterior…
      $("#hand").replaceChildren();
      shownIds = new Set();
    } else if (!shownIds.size) {
      $("#hand").replaceChildren();
    }
    shuffling = DEALER.shuffle();                  // …baraja mientras el motor piensa…
    const { value: data, error } = await request;
    if (error) throw error;
    await shuffling.stop();
    $("#decide-sub").textContent = data.ready_only ? t("Una mano de juegos instalados para esta sesión.")
      : moodAtRequest ? t("Una mano repartida según tu ánimo de hoy.")
      : t("Tres cartas de tu biblioteca para elegir tu próxima partida.");
    renderHand(data);                              // …y reparte
    if (data.partial) watchFirstSync(true);
  } catch (e) {
    if (shuffling) await shuffling.stop();
    showError(e);
  } finally {
    btn.disabled = false; thinking(false); dealing = false;
    const next = queuedDeal;
    queuedDeal = null;
    if (next) deal(next);
  }
}
$("#reroll").addEventListener("click", () => deal("reroll"));

/* Ajustes rápidos de la mano (lo que Playnite y PlusOnePlay hacen bien: filtrar sin ir a otra pantalla) */
$$("#q-time .chip").forEach((b) => b.addEventListener("click", () => {
  selectChip($$("#q-time .chip"), b);
  activeMood = null;
  quickMin = b.dataset.min;
  deal("new");
}));
function setReadyOnly(value) {
  readyOnly = value;
  $("#q-installed").checked = value;
  $("#mood-form [name=ready_only]").checked = value;
}
$("#q-installed").addEventListener("change", (e) => {
  setReadyOnly(e.target.checked);
  deal("new");
});

function showError(e) {
  if (e.code === "no_library") {
    if (e.can_sync) { syncScreen(); return; }
    $("#hand").replaceChildren(h("div", { class: "empty" }, h("strong", {}, t("Aún no conozco tu biblioteca.")),
      t("Abre una consola en la carpeta spike y ejecuta: python spike.py. Después recarga esta página.")));
    say(t("Sin biblioteca no hay baraja. Pásate por el spike y vuelve."));
  } else {
    toast(e.message);
  }
}

/* ------------------------------------------------------------------ sincronización (app de escritorio) */
let syncTimer = null, firstSyncWatching = false;
function watchFirstSync(preview, onProgress = () => {}) {
  if (firstSyncWatching) return;
  firstSyncWatching = true;
  let usable = preview;
  watchSync((state) => {
    onProgress(state);
    if (state.preview && !usable) {
      usable = true;
      deal("open");
    }
    if (state.state !== "running") firstSyncWatching = false;
  }, true);
}

function syncScreen() {
  const bar = h("div", { class: "sync-bar" }, h("i", { style: "width:2%" }));
  const msg = h("p", { class: "sync-msg" }, t("Preparando…"));
  $("#continue").replaceChildren();
  $("#hand").replaceChildren(h("div", { class: "empty sync" },
    h("strong", {}, t("Barajando tu biblioteca por primera vez")),
    t("Leo Steam, Epic, GOG, Ubisoft y Riot en tu PC y consulto la tienda de Steam para conocer cada juego. ")
    + t("Tarda unos minutos solo esta vez; después, segundos."), bar, msg));
  say(t("Dame un momento. Estoy contando tus juegos… son muchos, ¿eh?"));
  watchFirstSync(false, (st) => {
    bar.firstChild.style.width = `${Math.max(2, st.progress || 0)}%`;
    msg.textContent = st.message || "";
  });
}

async function watchSync(onTick, dealWhenDone = false) {
  clearTimeout(syncTimer);
  let st = await api("/api/sync").catch(() => ({ state: "error", message: t("No responde.") }));
  if (st.state === "idle") st = await api("/api/sync", {});
  onTick(st);
  if (st.state === "running") { syncTimer = setTimeout(() => watchSync(onTick, dealWhenDone), 1500); return; }
  if (st.state === "done") {
    Object.keys(loaded).forEach((k) => { loaded[k] = false; });
    if (dealWhenDone) deal("new");
  }
  if (st.state === "error") toast(st.message || t("No he podido leer tu biblioteca."));
}

async function act(rec, action, origin = "legacy") {
  try {
    const r = await api("/api/act", { id: rec.id, action, origin });
    toast(r.message);
    say(r.message);
    loaded.library = false; loaded.profile = false; loaded.settings = false;
    return r;
  } catch (e) { showError(e); }
}

async function play(rec, origin) {
  if (origin === "hand") DEALER.choose($(`.card[data-id="${rec.id}"]`));
  const r = await act(rec, "play", origin);
  if (r && !r.opened && r.url) window.location.href = r.url;     // si el servidor no pudo, que lo intente el navegador
}

async function discard(rec, action) {
  if (dealing) return;
  dealing = true;
  closeMenus();
  const el = $(`.card[data-id="${rec.id}"]`);
  const btn = $("#reroll");
  btn.disabled = true;
  try {
    const [r] = await Promise.all([act(rec, action), DEALER.toss(el)]);
    if (!r || queuedDeal) return;
    renderHand(await requestHand("replace", rec.id));
    say(r.message);
  } catch (e) {
    if (e.code === "stale_hand") queuedDeal ||= "open";
    showError(e);
  } finally {
    if (el?.isConnected) {
      el.getAnimations().forEach((a) => a.cancel());
      el.classList.remove("in-flight");
      el.style.removeProperty("opacity");
    }
    btn.disabled = false;
    dealing = false;
    const next = queuedDeal;
    queuedDeal = null;
    if (next) deal(next);
  }
}

/* ------------------------------------------------------------------ mood */
$("#mood-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  setReadyOnly(f.has("ready_only"));
  activeMood = {
    energia: Number(f.get("energia")), concentracion: Number(f.get("concentracion")),
    minutos: Number(f.get("minutos")), social: f.get("social") || null, familiaridad: f.get("familiaridad"),
  };
  const chips = $$("#q-time .chip");
  selectChip(chips, chips.find((chip) => Number(chip.dataset.min) === activeMood.minutos));
  show("decide");
  await deal("new");
});

/* ------------------------------------------------------------------ biblioteca */
let LIB = [], libFilter = "all", libLimit = 60;
const PLAT_LABEL = { steam: "Steam", epic: "Epic", gog: "GOG", uplay: "Ubisoft", riot: "Riot", xbox: "Xbox", amazon: "Amazon", itch: "itch.io" };
const FLAG = { favorite: "★", favorite_wish: "★", liked: "♥", saved: "⚑", completed: "✔", blocked: "⛔", hidden: "👁", tried_disliked: "✖", interest: "⚑" };

async function loadLibrary() {
  try {
    const d = await api("/api/library");
    LIB = d.games;
    const c = d.counts;
    const plats = Object.entries(d.platforms || {}).sort((a, b) => b[1] - a[1]);
    $("#lib-sub").textContent = t("{0} juegos en {1} plataformas. {2} sin empezar, {3} instalados y {4} favoritos.", c.total, plats.length, c.unplayed, c.installed, c.favorites);
    const box = $(".filters", $("#view-library"));
    $$(".chip.plat-f", box).forEach((x) => x.remove());
    plats.filter(([, n]) => n > 0).forEach(([p, n]) => {
      const filter = `p:${PLAT_LABEL[p] || p}`;
      const b = h("button", { class: "chip plat-f", "data-f": filter, "aria-pressed": "false" }, `${PLAT_LABEL[p] || p} (${n})`);
      b.addEventListener("click", () => selectFilter(b));
      box.append(b);
    });
    const chips = $$("[data-f]", box);
    const selected = chips.find((b) => b.dataset.f === libFilter) || chips[0];
    libFilter = selected.dataset.f;
    selectChip(chips, selected);
    renderLibrary();
  } catch (e) { showError(e); }
}

function libMatches(g) {
  const q = $("#lib-q").value.trim().toLowerCase();
  if (q && !g.name.toLowerCase().includes(q)) return false;
  if (libFilter.startsWith("p:")) return (g.platforms || []).includes(libFilter.slice(2));
  switch (libFilter) {
    case "unplayed": return g.hours === 0;
    case "installed": return g.installed === true;
    case "favorite": return g.flags.includes("favorite");
    case "saved": return g.flags.includes("saved");
    case "blocked": return g.flags.includes("blocked") || g.flags.includes("hidden");
    default: return true;
  }
}

function renderLibrary() {
  const list = LIB.filter(libMatches);
  const grid = $("#lib-grid");
  grid.replaceChildren(...list.slice(0, libLimit).map(tile));
  if (!list.length) grid.append(h("div", { class: "empty" }, h("strong", {}, t("Nada por aquí.")), t("Prueba con otra búsqueda u otro filtro.")));
  $("#lib-count").textContent = list.length === 1 ? t("1 juego") : t("{0} de {1} juegos", Math.min(list.length, libLimit), list.length);
  $("#lib-more").hidden = list.length <= libLimit;
}

function tile(g) {
  const flags = [...new Set(g.flags.map((f) => FLAG[f]).filter(Boolean))].join(" ");
  const actions = h("div", { class: "tile-actions", hidden: true },
    h("button", { class: "btn small", disabled: g.launch_available === false, onclick: () => play(g, "library") }, g.launch_label || t("Jugar")),
    tileBtn(g, "favorite", t("Favorito")), tileBtn(g, "like", t("Me gusta")), tileBtn(g, "tried_disliked", t("No me gustó")),
    tileBtn(g, "completed", t("Terminado")), tileBtn(g, "save", t("Guardar")),
    g.flags.includes("blocked") ? tileBtn(g, "unblock", t("Desbloquear")) : tileBtn(g, "block", t("Bloquear")),
    sessionEditor(g),
  );
  const header = h("button", { class: "tile-header", "aria-expanded": "false" },
    art(g, "header"),
    h("div", { class: "meta" }, h("strong", { title: g.name }, g.name),
      h("small", {}, flags ? h("span", { class: "flag" }, flags) : null, hoursText(g.hours), g.installed ? t(", instalado") : ""),
      h("small", { class: "plats" }, (g.platforms || []).join(", "))));
  const tileElement = h("article", { class: "tile" }, header, actions);
  header.addEventListener("click", () => {
    const open = actions.hidden;
    actions.hidden = !open;
    tileElement.classList.toggle("open", open);
    header.setAttribute("aria-expanded", String(open));
  });
  return tileElement;
}

function sessionEditor(game) {
  const saved = game.session_profile || {};
  const minutes = h("input", { type: "number", min: 5, max: 360, inputmode: "numeric", placeholder: t("Sin ajustar"), value: saved.minutes ?? "" });
  const options = [["", t("Según etiquetas")], ["light", t("Ligera")], ["medium", t("Media")], ["heavy", t("Intensa")]];
  const effort = h("select", {}, options.map(([value, name]) => h("option", { value, selected: value === (saved.effort || "") }, name)));
  const hint = h("small", { class: "session-hint", "aria-live": "polite" }, t("Tu sesión habitual de juego. Afecta a las próximas manos."));
  const save = h("button", { class: "btn small alt", type: "submit" }, t("Guardar ficha"));
  const form = h("form", { class: "session-form", onsubmit: async (e) => {
    e.preventDefault();
    save.disabled = true;
    try {
      game.session_profile = await api("/api/session-profile", { id: game.id, minutes: minutes.value ? Number(minutes.value) : null, effort: effort.value });
      const tileGame = LIB.find((item) => item.id === game.id);
      if (tileGame) tileGame.session_profile = game.session_profile;
      hint.textContent = game.session_profile.minutes || game.session_profile.effort ? t("Ficha personal guardada.") : t("Ficha personal borrada.");
    } catch (error) { showError(error); }
    finally { save.disabled = false; }
  } }, h("label", {}, t("Minutos por sesión"), minutes), h("label", {}, t("Exigencia"), effort), hint, save);
  return h("details", { class: "session-editor" }, h("summary", {}, t("Ajustar sesión del juego")), form);
}

function tileBtn(g, action, label) {
  return h("button", {
    class: "btn small alt", onclick: async (e) => {
      e.stopPropagation();
      const r = await act(g, action);
      if (!r) return;
      const map = { favorite: "favorite", like: "liked", tried_disliked: "tried_disliked", completed: "completed", save: "saved", block: "blocked" };
      if (map[action] && !g.flags.includes(map[action])) g.flags.push(map[action]);
      if (action === "unblock") g.flags = g.flags.filter((f) => f !== "blocked");
      renderLibrary();
    },
  }, label);
}

$("#lib-q").addEventListener("input", () => { libLimit = 60; renderLibrary(); });
function selectFilter(b) {
  selectChip($$("#view-library .filters .chip"), b);
  libFilter = b.dataset.f; libLimit = 60; renderLibrary();
}
$$(".filters .chip[data-f]").forEach((b) => b.addEventListener("click", () => selectFilter(b)));
$("#lib-more").addEventListener("click", () => { libLimit += 60; renderLibrary(); });

/* ------------------------------------------------------------------ perfil */
const SHORT = { exploracion: t("Explorar"), combate: t("Combate"), construccion: t("Construir"), gestion: t("Gestión"), narrativa: t("Historia"),
  supervivencia: t("Sobrevivir"), puzle: t("Puzles"), competitividad: t("Competir"), cooperacion: t("Cooperar"), creatividad: t("Crear"),
  progresion: t("Progresión"), relajacion: t("Relax") };
const PREFS = [["", t("Lo que diga el mapa")], ["love", t("Me encanta")], ["like", t("Me gusta")], ["dislike", t("No mucho")], ["hate", t("Lo odio")]];
const NS = "http://www.w3.org/2000/svg";
const s = (tag, attrs) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); return el; };

async function loadProfile() {
  try {
    const p = await api("/api/profile");
    $("#prof-sub").textContent = t("{0} juegos aportan señales. {1} sirven de referencia para buscar parecidos.", p.evidence, p.reference_count)
      + (p.unclassified ? t(" {0} siguen sin clasificar.", p.unclassified) : "");
    drawRadar(p.dims);
    $("#favs-sub").textContent = p.favorites_total
      ? t("{0} favoritos. Los que ya jugaste pesan más al buscar parecidos.", p.favorites_total)
      : t("Marca favoritos en Steam o en la Biblioteca: son lo que más me enseña.");
    $("#favs").replaceChildren(...p.favorites.map((f) => h("span", { class: "tag fav" }, `★ ${f.name}`)));
    $("#most-played").replaceChildren(...(p.most_played.length ? p.most_played.map((g) =>
      h("span", { class: "tag" }, `${g.name} · ${localeNumber.format(Math.round(g.hours))} h`))
      : [h("span", { class: "small" }, t("Aún no tengo horas registradas que pueda usar."))]));
    $("#taste-collections").replaceChildren(...(p.taste_collections.length ? p.taste_collections.map((name) =>
      h("span", { class: "tag" }, name)) : [h("span", { class: "small" }, t("Aparecerán cuando haya varios juegos jugados y valorados en la misma colección."))]));
    $("#hunches").replaceChildren(...(p.hunches.length ? p.hunches.map((t) => h("span", { class: "tag hunch" }, t))
      : [h("span", { class: "small" }, t("Necesito favoritos o juegos con horas para intuir algo."))]));
    $("#momentum").hidden = !p.momentum;
    $("#momentum").textContent = p.momentum ? t("Estas dos semanas vas a tope con {0}: lo tengo en cuenta para lo que te apetece ahora.", p.momentum) : "";
    $("#likes").replaceChildren(...(p.likes.length ? p.likes.map((t) => h("span", { class: "tag" }, t)) : [h("span", { class: "small" }, t("Todavía nada claro."))]));
    $("#dislikes").replaceChildren(...(p.dislikes.length ? p.dislikes.map((t) => h("span", { class: "tag minus" }, t)) : [h("span", { class: "small" }, t("Nada destacable."))]));
    $("#prefs").replaceChildren(...p.dims.map((d) => {
      const sel = h("select", { "aria-label": t("Preferencia sobre {0}", SHORT[d.key]) }, PREFS.map(([v, l]) => h("option", { value: v, selected: (d.pref || "") === v }, l)));
      sel.addEventListener("change", async () => {
        await api("/api/settings", { explicit_prefs: { [d.key]: sel.value || "quitar" } });
        toast(t("Preferencia guardada.")); loadProfile();
      });
      return h("div", { class: "pref-row" }, h("span", {}, SHORT[d.key]), sel);
    }));
  } catch (e) { showError(e); }
}

function drawRadar(dims) {
  const svg = $("#radar");
  svg.replaceChildren();
  const n = dims.length, R0 = 30, R1 = 125;
  const rOf = (v) => R0 + ((Math.max(-1, Math.min(1, v * 2)) + 1) / 2) * (R1 - R0);   // ×2: los perfiles reales rara vez pasan de ±0,5
  const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;
  for (const [r, cls] of [[R1, .22], [rOf(0), .5], [R0, .15]]) {
    svg.append(s("polygon", { points: dims.map((_, i) => `${r * Math.cos(ang(i))},${r * Math.sin(ang(i))}`).join(" "),
      fill: "none", stroke: r === rOf(0) ? "#ffcf95" : "#c9b6d2", "stroke-opacity": cls, "stroke-width": r === rOf(0) ? 2 : 1.5,
      "stroke-dasharray": r === rOf(0) ? "5 5" : "" }));
  }
  dims.forEach((_, i) => svg.append(s("line", { x1: 0, y1: 0, x2: R1 * Math.cos(ang(i)), y2: R1 * Math.sin(ang(i)), class: "radar-axis" })));
  const pts = dims.map((d, i) => [rOf(d.value) * Math.cos(ang(i)), rOf(d.value) * Math.sin(ang(i))]);
  svg.append(s("polygon", { points: pts.map((p) => p.join(",")).join(" "), class: "radar-value" }));
  pts.forEach(([x, y], i) => svg.append(s("circle", { cx: x, cy: y, r: 5,
    class: dims[i].value >= 0 ? "radar-point" : "radar-point negative", opacity: .4 + .6 * dims[i].conf })));
  dims.forEach((d, i) => {
    const x = 148 * Math.cos(ang(i)), y = 148 * Math.sin(ang(i));
    const t = s("text", { x, y: y + 4, "text-anchor": Math.abs(x) < 10 ? "middle" : x > 0 ? "start" : "end" });
    t.textContent = SHORT[d.key];
    if (d.pref) t.setAttribute("class", "overridden");
    svg.append(t);
  });
}

/* ------------------------------------------------------------------ ajustes */
async function loadSettings() {
  try {
    const [st, onb, diag] = await Promise.all([api("/api/settings"), api("/api/onboarding"), api("/api/diagnostics")]);
    $("#opt-installed").checked = st.only_installed;
    $("#opt-favs").checked = st.use_steam_favorites;
    $("#opt-clock").checked = st.use_clock;
    $("#opt-anim").checked = FX.anim;
    $("#opt-sound").checked = FX.sound;
    renderRules(st.tag_rules);
    renderOnboarding(onb);
    renderDiag(diag);
  } catch (e) { showError(e); }
}
$("#opt-installed").addEventListener("change", async (e) => {
  const input = e.target;
  try {
    await api("/api/settings", { only_installed: input.checked });
    loaded.roulette = false;
    deal("new");
    toast(t("Filtro guardado."));
  } catch (error) {
    input.checked = !input.checked;
    showError(error);
  }
});
$("#opt-favs").addEventListener("change", async (e) => { await api("/api/settings", { use_steam_favorites: e.target.checked }); toast(t("Hecho.")); });
$("#resync").addEventListener("click", () => {
  const btn = $("#resync"), out = $("#resync-status");
  btn.disabled = true;
  watchSync((st) => {
    out.textContent = st.state === "unavailable" ? t("En la versión de navegador, ejecuta el spike.") : (st.message || "");
    if (st.state !== "running") btn.disabled = false;
  });
});
$("#opt-anim").addEventListener("change", (e) => { FX.set("anim", e.target.checked); toast(e.target.checked ? t("Animaciones activadas.") : t("Animaciones desactivadas.")); });
$("#opt-sound").addEventListener("change", (e) => { FX.set("sound", e.target.checked); if (e.target.checked) SFX.chip(); });
$("#opt-clock").addEventListener("change", async (e) => { await api("/api/settings", { use_clock: e.target.checked }); toast(t("Hecho.")); });
$("#rule-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const st = await api("/api/settings", { tag_rules: { [f.get("tag").trim()]: f.get("rule") } });
  e.target.reset(); renderRules(st.tag_rules); toast(t("Regla añadida."));
});

function renderRules(rules) {
  const entries = Object.entries(rules);
  $("#rules").replaceChildren(...(entries.length ? entries.map(([tag, r]) => h("span", { class: `tag${r === "never" ? " minus" : ""}` },
    `${tag} (${r === "never" ? t("nunca") : t("menos")})`,
    h("button", { "aria-label": t("Quitar la regla de {0}", tag), onclick: async () => {
      const st = await api("/api/settings", { tag_rules: { [tag]: "quitar" } }); renderRules(st.tag_rules);
    } }, "×"))) : [h("span", { class: "small" }, t("Sin reglas."))]));
}

function renderOnboarding(list) {
  const cycle = { undefined: "favorite", null: "favorite", favorite: "tried_disliked", favorite_wish: "tried_disliked", liked: "favorite", tried_disliked: "none", disliked: "none", interest: "favorite", none: "favorite" };
  $("#onb").replaceChildren(...list.map((g) => {
    const stamp = h("span", { class: "stamp" });
    const paint = () => {
      const fav = /^favorite/.test(g.opinion || "");
      stamp.className = "stamp" + (fav ? " fav" : /disliked/.test(g.opinion || "") ? " no" : "");
      stamp.textContent = fav ? t("Favorito") : /disliked/.test(g.opinion || "") ? t("No me gustó") : "";
      stamp.hidden = !stamp.textContent;
    };
    paint();
    const tile = h("button", { class: "tile", onclick: async () => {
      const next = cycle[g.opinion] || "favorite";
      if (next === "none") { g.opinion = null; await api("/api/act", { id: g.id, action: "clear_opinion" }); }
      else { await api("/api/act", { id: g.id, action: next }); g.opinion = next; }
      paint(); loaded.profile = false;
    } }, art(g, "header"), h("div", { class: "meta" }, h("strong", {}, g.name), h("small", {}, hoursText(g.hours))), stamp);
    return tile;
  }));
}

function renderDiag(d) {
  const box = $("#diag");
  if (!d.choices.length) { box.replaceChildren(h("p", { class: "small" }, t("Aún no has elegido ninguna recomendación. Pulsa «Jugar» en una carta y empezaré a medir."))); return; }
  const label = { confirmado: [t("Confirmaste que jugaste"), "ok"], no_confirmado: [t("Dijiste que no jugaste"), "bad"],
    exito: [t("Aumentaron las horas"), "ok"], intento: [t("Lo probaste"), ""], no_jugado: [t("Sin aumento de horas"), "bad"],
    pendiente: [t("Esperando una semana"), ""], falta_actualizar: [t("Horas pendientes de sincronizar"), ""], desconocido: [t("Sin datos"), ""] };
  const origins = { hand: t("Mano"), roulette: t("Ruleta"), continue: t("Continuar"), library: t("Biblioteca"), legacy: t("Historial anterior") };
  box.replaceChildren(
    h("p", {}, t("{0} elecciones desde una sugerencia · {1} solicitudes de apertura aceptadas por el sistema.", d.suggestion_choices, d.launcher_requests)),
    h("table", {}, h("tbody", {}, d.choices.slice(0, 15).map((c) => h("tr", {},
      h("td", {}, c.date), h("td", {}, c.name, h("small", { class: "diag-origin" }, origins[c.origin])),
      h("td", { class: (label[c.outcome] || [])[1] || "" }, (label[c.outcome] || [c.outcome])[0]))))),
  );
}

const LOADERS = { library: loadLibrary, profile: loadProfile, settings: loadSettings };

/* ------------------------------------------------------------------ arranque */
$$("#mood-form input[type=range]").forEach((input) => {
  const output = $("output", input.closest(".slider"));
  const update = () => { output.value = input.value; };
  input.addEventListener("input", update);
  update();
});
const MOOD_PRESETS = {
  descanso: [2, 2, 30, "solo", "conocido"],
  reto: [8, 8, 60, "solo", ""],
  amigos: [6, 5, 60, "coop", ""],
  descubrir: [5, 5, 60, "", "nuevo"],
};
const moodForm = $("#mood-form");
const presetButtons = $$("[data-preset]", moodForm);
moodForm.addEventListener("input", () => selectChip(presetButtons, null));
presetButtons.forEach((button) => button.addEventListener("click", () => {
  const names = ["energia", "concentracion", "minutos", "social", "familiaridad"];
  names.forEach((name, i) => { moodForm.elements[name].value = MOOD_PRESETS[button.dataset.preset][i]; });
  $$("input[type=range]", moodForm).forEach((input) => input.dispatchEvent(new Event("input")));
  selectChip(presetButtons, button);
}));

function resumePlaymind() {
  show("decide");
  deal("open");
}

const languageSelect = $("#opt-language");
languageSelect.value = localeSettings.preference;
languageSelect.addEventListener("change", async () => {
  languageSelect.disabled = true;
  try {
    const state = await api("/api/language", { preference: languageSelect.value });
    localeSettings.preference = state.preference;
    if (state.language !== appLanguage) {
      toast(t("Cambiando idioma…"));
      sessionStorage.setItem("playmind.returnToSettings", "1");
      location.reload();
      return;
    }
    toast(t("Hecho."));
  } catch {
    languageSelect.value = localeSettings.preference;
    toast(t("No he podido guardar el idioma."));
  }
  languageSelect.disabled = false;
});

if (sessionStorage.getItem("playmind.returnToSettings") === "1") {
  sessionStorage.removeItem("playmind.returnToSettings");
  show("settings");
  languageSelect.focus();
}
deal("open");
