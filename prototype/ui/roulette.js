"use strict";
/* PLAYMIND — Ruleta (modo 02 del Documento 01).
   - El motor elige los candidatos (6 u 8, todos pasan los filtros y son variados).
   - La ruleta decide con física real: velocidad inicial y frenada aleatorias (crypto.getRandomValues).
   - Todas las casillas miden lo mismo: misma probabilidad para cada juego. Nadie amaña el resultado. */

const WHEEL = { items: [], n: 8, angle: 0, vel: 0, decel: 0, phase: "idle", raf: 0, last: 0, autoStop: 0,
                windStart: 0, windFrom: 0, lastSeg: null, lastTick: 0, settle: null };
const R_OUT = 240, R_IN = 62, LABEL_R0 = 74, LABEL_R1 = 228;
const SEG_COLORS = [["#efa1c0", "#27112b"], ["#91dedb", "#27112b"], ["#f0bd83", "#27112b"],
                    ["#8e66b6", "#1c1028"], ["#c6afeb", "#27112b"], ["#56366d", "#fff3f5"],
                    ["#ffb4a5", "#27112b"], ["#426271", "#fff3f5"]];
/* El giro lo pide el usuario con un botón, así que la ruleta SIEMPRE gira (aunque Windows tenga las animaciones
   reducidas). Con movimiento reducido se acorta y se quitan adornos (destellos y confeti), nunca el giro. */
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const WIND_MS = 260;                    // anticipación: la rueda retrocede un poco antes de salir disparada

/* Sonido del puntero (WebAudio, sin archivos). Se recuerda si lo apagas. */
let audioCtx = null;
function tickSound(speed) {
  if (!FX.sound) return;
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const t = audioCtx.currentTime, o = audioCtx.createOscillator(), g = audioCtx.createGain();
    o.type = "triangle";
    o.frequency.setValueAtTime(1400 + Math.min(900, speed), t);
    o.frequency.exponentialRampToValueAtTime(500, t + 0.03);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.09, t + 0.003);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.045);
    o.connect(g).connect(audioCtx.destination);
    o.start(t); o.stop(t + 0.05);
  } catch (_) { /* sin audio: no pasa nada */ }
}
function winSound() {
  if (!FX.sound) return;
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
      const t = audioCtx.currentTime + i * 0.09, o = audioCtx.createOscillator(), g = audioCtx.createGain();
      o.type = "square"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.05, t + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
      o.connect(g).connect(audioCtx.destination); o.start(t); o.stop(t + 0.25);
    });
  } catch (_) { /* sin audio */ }
}

function rnd() {                       // [0, 1) con azar criptográfico
  const a = new Uint32Array(1);
  crypto.getRandomValues(a);
  return a[0] / 2 ** 32;
}

const SVGNS = "http://www.w3.org/2000/svg";
function sv(tag, attrs) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

/* Recorta el texto para que quepa en la casilla (medido con la fuente real, sin salirse del borde). */
const measureCtx = document.createElement("canvas").getContext("2d");
function fitLabel(text, maxPx, font) {
  measureCtx.font = font;
  if (measureCtx.measureText(text).width <= maxPx) return text;
  let lo = 0, hi = text.length;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (measureCtx.measureText(text.slice(0, mid).trimEnd() + "…").width <= maxPx) lo = mid; else hi = mid - 1;
  }
  return text.slice(0, lo).trimEnd() + "…";
}

function polar(r, deg) {
  const a = (deg - 90) * Math.PI / 180;          // 0° = arriba, sentido horario
  return [r * Math.cos(a), r * Math.sin(a)];
}

function drawWheel() {
  const g = $("#wheel-rot");
  g.replaceChildren();
  const n = WHEEL.items.length;
  if (!n) return;
  const seg = 360 / n;
  // ancho disponible para el texto: la cuerda más estrecha cerca del centro limita la altura, la longitud la limita el radio
  const font = `800 ${n > 6 ? 14 : 15}px "M PLUS Rounded 1c", "Segoe UI", sans-serif`;
  WHEEL.items.forEach((it, i) => {
    const a0 = i * seg, a1 = (i + 1) * seg;
    const [x0, y0] = polar(R_OUT, a0), [x1, y1] = polar(R_OUT, a1);
    const [c, ink] = SEG_COLORS[i % SEG_COLORS.length];
    const path = sv("path", { d: `M0 0 L${x0} ${y0} A${R_OUT} ${R_OUT} 0 0 1 ${x1} ${y1} Z`, fill: c, class: "seg", "data-i": i });
    g.append(path);
    const mid = a0 + seg / 2;
    // Texto radial, del centro hacia fuera, como en una ruleta física (la rueda gira: no hay «arriba» fijo)
    const label = fitLabel(it.name, LABEL_R1 - LABEL_R0, font);
    const [lx, ly] = polar(LABEL_R0, mid);
    const rot = mid - 90;
    const t = sv("text", { x: lx, y: ly, fill: ink, class: "seg-label", "dominant-baseline": "middle",
                           "text-anchor": "start", transform: `rotate(${rot} ${lx} ${ly})`, style: `font:${font}` });
    t.textContent = label;
    const title = sv("title", {}); title.textContent = it.name; t.append(title);
    g.append(t);
  });
  g.append(sv("circle", { r: R_OUT, class: "rim" }));
  for (let i = 0; i < n * 2; i++) {
    const [bx, by] = polar(R_OUT, i * seg / 2);
    g.append(sv("circle", { cx: bx, cy: by, r: 6, class: `bulb ${i % 2 ? "odd" : "even"}` }));
  }
  setRotation();
}

function setRotation() { $("#wheel-rot").setAttribute("transform", `rotate(${(WHEEL.angle % 360).toFixed(3)})`); }

/* Puntero: cada vez que pasa una separación entre casillas, da un golpecito (y suena). */
function pointerTick(speed) {
  const p = $("#wheel .pointer");
  const now = performance.now();
  if (now - WHEEL.lastTick < 28) return;                   // a toda velocidad no hace falta un golpe por casilla
  WHEEL.lastTick = now;
  const kick = Math.min(26, 8 + speed / 60);
  if (p.animate) p.animate([{ transform: "rotate(0deg)" }, { transform: `rotate(${-kick}deg)` }, { transform: "rotate(0deg)" }],
    { duration: Math.max(70, 160 - speed / 12), easing: "cubic-bezier(.3,1.6,.5,1)" });
  tickSound(speed);
}

function checkBoundary() {
  const seg = 360 / WHEEL.items.length;
  const k = Math.floor(WHEEL.angle / seg);
  if (WHEEL.lastSeg !== null && k !== WHEEL.lastSeg) pointerTick(Math.abs(WHEEL.vel));
  WHEEL.lastSeg = k;
}

/* Luces del borde: persecución mientras gira, parpadeo al ganar. Dirigidas desde JS para que funcionen siempre. */
function lights(mode) {
  const bulbs = $$("#wheel .bulb");
  bulbs.forEach((b) => b.getAnimations && b.getAnimations().forEach((a) => a.cancel()));
  if (mode === "off" || reduceMotion || !document.body.animate) return;
  const frames = [{ fill: "#ffcf95", opacity: 1 }, { fill: "#fff3f5", opacity: 1 }, { fill: "#ff91bc", opacity: .55 }, { fill: "#ffcf95", opacity: 1 }];
  bulbs.forEach((b, i) => b.animate(frames, mode === "chase"
    ? { duration: 520, iterations: Infinity, delay: -(i * 65) % 520 }
    : { duration: 260, iterations: 6, delay: (i % 2) * 130 }));
}

function winnerIndex() {
  const n = WHEEL.items.length, seg = 360 / n;
  const under = ((360 - (WHEEL.angle % 360)) % 360 + 360) % 360;     // ángulo de la rueda bajo el puntero
  return Math.min(n - 1, Math.floor(under / seg));
}

function renderList() {
  $("#wheel-list").replaceChildren(...WHEEL.items.map((it) => h("li", {}, it.name, " ",
    h("button", { "aria-label": t("Quitar {0} de la ruleta (hoy no)", it.name), title: t("Hoy no: quitar de la ruleta"),
                  onclick: () => removeFromWheel(it) }, "×"))));
}

let wheelRequest = 0;
async function loadRoulette() {
  const request = ++wheelRequest;
  $("#wheel-result").replaceChildren();
  $("#spin").disabled = true;
  thinking(true);
  try {
    const installed = $("#w-installed").checked;
    const d = await api(`/api/roulette?n=${WHEEL.n}&ready=${installed ? 1 : 0}`);
    if (request !== wheelRequest) return;
    WHEEL.items = d.items;
    WHEEL.angle = 0;
    say(d.mascot);
    if (!d.items.length) {
      $("#wheel-rot").replaceChildren();
      $("#wheel-list").replaceChildren(h("li", {}, d.notices[0] || t("No hay juegos para la ruleta.")));
      $("#spin").disabled = true;
      return;
    }
    $("#spin").disabled = false;
    drawWheel(); renderList();
  } catch (e) {
    if (request === wheelRequest) showError(e);
  } finally {
    if (request === wheelRequest) thinking(false);
  }
}

function step(t) {
  const dt = Math.min(0.05, (t - WHEEL.last) / 1000);
  WHEEL.last = t;
  if (WHEEL.phase === "windup") {                           // retrocede ~14° con suavidad y sale disparada
    const k = Math.min(1, (t - WHEEL.windStart) / WIND_MS);
    WHEEL.angle = WHEEL.windFrom - 14 * Math.sin(k * Math.PI / 2);
    if (k >= 1) { WHEEL.phase = "spinning"; WHEEL.last = t; }
  } else if (WHEEL.phase === "settle") {                    // pequeño rebote final contra el puntero
    const st = WHEEL.settle, k = Math.min(1, (t - st.t0) / st.ms);
    const e = Math.sin(k * Math.PI) * (1 - k);             // sube y vuelve, amortiguado
    WHEEL.angle = st.base + st.amp * e;
    if (k >= 1) { WHEEL.angle = st.base; setRotation(); return finish(); }
  } else {
    if (WHEEL.phase === "braking") WHEEL.vel = Math.max(0, WHEEL.vel - WHEEL.decel * dt * (0.55 + WHEEL.vel / 1600));
    else WHEEL.vel = Math.max(0, WHEEL.vel - 25 * dt);     // rozamiento leve mientras gira libre
    WHEEL.angle += WHEEL.vel * dt;
    if (WHEEL.phase === "braking" && WHEEL.vel <= 6) return startSettle(t);
  }
  setRotation();
  checkBoundary();
  WHEEL.raf = requestAnimationFrame(step);
}

/* El rebote nunca cambia la casilla ganadora: su amplitud se limita a lo que queda hasta la separación. */
function startSettle(t) {
  const seg = 360 / WHEEL.items.length;
  const into = ((WHEEL.angle % seg) + seg) % seg;            // cuánto ha entrado la rueda en la casilla actual
  const room = Math.min(into, seg - into) - 0.8;
  const amp = -Math.max(0, Math.min(3.2, room));             // retrocede un poco, como si el puntero la frenase
  WHEEL.phase = "settle";
  WHEEL.settle = { t0: t, ms: 420, base: WHEEL.angle, amp };
  WHEEL.raf = requestAnimationFrame(step);
}

function spin() {
  if (!WHEEL.items.length) return;
  if (WHEEL.phase === "spinning") return brake();
  if (WHEEL.phase !== "idle") return;
  $$(".seg.win").forEach((s) => s.classList.remove("win"));
  $$("#wheel .win-ring").forEach((r) => r.remove());
  $("#wheel-result").replaceChildren();
  WHEEL.vel = (reduceMotion ? 700 : 900) + rnd() * 700;   // grados/segundo
  WHEEL.phase = "windup";
  WHEEL.windStart = WHEEL.last = performance.now();
  WHEEL.windFrom = WHEEL.angle;
  WHEEL.lastSeg = null;
  $("#wheel").classList.add("spinning");
  $("#spin").textContent = t("¡Para!");
  $("#spin-hint").textContent = t("Pulsa Para (o la barra espaciadora) cuando quieras. Si no, freno yo en unos segundos.");
  thinking(true);
  lights("chase");
  say(t("Girando… las casillas miden todas lo mismo, eh."));
  const auto = reduceMotion ? 1800 + rnd() * 1200 : 4500 + rnd() * 2500;
  WHEEL.autoStop = setTimeout(brake, WIND_MS + auto);
  WHEEL.raf = requestAnimationFrame(step);
}

function brake() {
  if (WHEEL.phase === "windup") { clearTimeout(WHEEL.autoStop); WHEEL.autoStop = setTimeout(brake, WIND_MS); return; }
  if (WHEEL.phase !== "spinning") return;
  clearTimeout(WHEEL.autoStop);
  WHEEL.phase = "braking";
  WHEEL.decel = 260 + rnd() * 260;                        // frenada aleatoria: el resultado no se puede «clavar»
  const btn = $("#spin");
  btn.textContent = t("Frenando…"); btn.classList.add("braking"); btn.disabled = true;
}

function confetti() {
  if (reduceMotion || !document.body.animate) return;
  const wrap = $(".wheel-wrap");
  const colors = ["#ff3fa4", "#34f0ff", "#ffd23f", "#a6ff4d", "#fff5fb", "#7b5cff"];
  for (let i = 0; i < 44; i++) {
    const c = h("i", { class: "confetti", style: `background:${colors[i % colors.length]}` });
    wrap.append(c);
    const ang = rnd() * Math.PI * 2, dist = 120 + rnd() * 220;
    const dx = Math.cos(ang) * dist, dy = Math.sin(ang) * dist - 60;
    c.animate([
      { transform: "translate(-50%,-50%) rotate(0deg) scale(1)", opacity: 1 },
      { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) rotate(${rnd() * 720 - 360}deg) scale(.9)`, opacity: 1, offset: .7 },
      { transform: `translate(calc(-50% + ${dx * 1.1}px), calc(-50% + ${dy + 120}px)) rotate(${rnd() * 900}deg) scale(.6)`, opacity: 0 },
    ], { duration: 1100 + rnd() * 600, easing: "cubic-bezier(.15,.7,.3,1)" }).onfinish = () => c.remove();
  }
}

function finish() {
  cancelAnimationFrame(WHEEL.raf);
  clearTimeout(WHEEL.autoStop);
  WHEEL.phase = "idle";
  $("#wheel").classList.remove("spinning");
  const btn = $("#spin");
  btn.textContent = t("Girar otra vez"); btn.classList.remove("braking"); btn.disabled = false;
  $("#spin-hint").textContent = t("Pulsa Girar y, cuando quieras, Para. La frenada es aleatoria.");
  thinking(false);
  const i = winnerIndex();
  const win = WHEEL.items[i];
  const segEl = $(`.seg[data-i="${i}"]`);
  if (segEl) {
    segEl.classList.add("win");
    const ring = sv("path", { d: segEl.getAttribute("d"), class: "win-ring" });   // contorno completo, por encima de todo
    $("#wheel-rot").append(ring);
    if (ring.animate) ring.animate([{ opacity: 0 }, { opacity: 1 }, { opacity: .35 }, { opacity: 1 }],
      { duration: 900, easing: "ease-out" });
  }
  lights("win");
  confetti();
  winSound();
  const hub = $("#wheel .hub");
  if (hub && hub.animate) hub.animate([{ transform: "scale(1)" }, { transform: "scale(1.12)" }, { transform: "scale(1)" }],
    { duration: 420, easing: "cubic-bezier(.3,1.7,.5,1)" });
  say(t("¡{0}! La ruleta ha hablado.", win.name));
  const card = h("div", { class: "result" },
    art(win),
    h("div", {},
      h("h3", {}, win.name),
      h("div", { class: "badges" },
        h("span", { class: "badge match" }, win.label), h("span", { class: "badge" }, hoursText(win.hours)),
        (win.platforms || []).map((p) => h("span", { class: "badge plat" }, p))),
      h("ul", { class: "reasons" }, win.reasons.slice(0, 2).map((x) => h("li", {}, x)))),
    h("div", { class: "actions" },
      h("button", { class: "btn small", disabled: win.launch_available === false, onclick: () => play(win, "roulette") }, win.launch_label || t("Jugar")),
      h("button", { class: "linkbtn", onclick: spin }, t("Girar otra vez")),
      h("button", { class: "linkbtn", onclick: () => removeFromWheel(win, true) }, t("Hoy no, quítalo y gira"))),
  );
  $("#wheel-result").replaceChildren(card);
  if (card.animate) card.animate([{ transform: "translateY(18px) scale(.96)", opacity: 0 }, { transform: "none", opacity: 1 }],
    { duration: 380, easing: "cubic-bezier(.2,1.4,.4,1)" });
}

async function removeFromWheel(it, respin = false) {
  if (WHEEL.phase !== "idle") return;
  await act(it, "skip_today");
  await loadRoulette();
  if (respin) spin();
}

$("#spin").addEventListener("click", spin);
$("#reload-wheel").addEventListener("click", () => { if (WHEEL.phase === "idle") loadRoulette(); });
$$('#view-roulette .chip[data-n]').forEach((b) => b.addEventListener("click", () => {
  if (WHEEL.phase !== "idle") return;
  selectChip($$("#view-roulette .chip[data-n]"), b);
  WHEEL.n = Number(b.dataset.n);
  loadRoulette();
}));
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && $("#view-roulette").classList.contains("on") && WHEEL.phase === "spinning") { e.preventDefault(); brake(); }
});
$("#w-installed").addEventListener("change", (e) => {
  if (WHEEL.phase !== "idle") { e.target.checked = !e.target.checked; return; }
  loadRoulette();
});
function paintSound() {
  const b = $("#wheel-sound");
  b.textContent = FX.sound ? t("Sonido: sí") : t("Sonido: no");
  b.setAttribute("aria-pressed", String(FX.sound));
}
$("#wheel-sound").addEventListener("click", () => {
  FX.set("sound", !FX.sound);
  if (FX.sound) tickSound(300);
});
document.addEventListener("pm-fx", paintSound);
paintSound();
LOADERS.roulette = loadRoulette;
