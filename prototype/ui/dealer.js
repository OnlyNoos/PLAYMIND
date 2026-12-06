"use strict";
/* PLAYMIND — El crupier: animaciones y sonidos de mesa.
   - Repartir: las cartas salen del mazo boca abajo, vuelan en arco y se dan la vuelta al caer.
   - Otra mano: el crupier recoge las cartas al mazo, baraja mientras piensa y vuelve a repartir.
   - Descartar: la carta sale despedida y llega una nueva del mazo.
   - Jugar: la carta se levanta y cae una ficha encima. Me gusta/Guardar: un corazón o una estrella.
   Todo con Web Animations (JS): funciona aunque Windows tenga los efectos reducidos, y se apaga en Ajustes.
   Se carga antes que app.js; no depende de él. */

const FX = (() => {
  const read = (k, def) => { try { const v = localStorage.getItem(k); return v === null ? def : v === "on"; } catch (_) { return def; } };
  const fx = {
    sound: read("pm-sound", read("pm-wheel-sound", true)),
    anim: read("pm-anim", true),
    set(key, on) {
      fx[key] = on;
      try { localStorage.setItem(key === "sound" ? "pm-sound" : "pm-anim", on ? "on" : "off"); } catch (_) { /* sin almacenamiento */ }
      document.dispatchEvent(new CustomEvent("pm-fx", { detail: { key, on } }));
    },
    ok() { return fx.anim && !!document.body.animate; },
    _ctx: null,
    audio() {
      if (!fx.sound) return null;
      try { fx._ctx = fx._ctx || new (window.AudioContext || window.webkitAudioContext)(); return fx._ctx; } catch (_) { return null; }
    },
  };
  return fx;
})();

// El audio del navegador arranca en pausa hasta el primer gesto: se reanuda con el primer clic
document.addEventListener("pointerdown", () => { if (FX._ctx && FX._ctx.state === "suspended") FX._ctx.resume(); }, { passive: true });

const SFX = {
  /* Roce de carta: ruido filtrado muy corto. */
  flick(pitch = 1) {
    const ac = FX.audio(); if (!ac) return;
    const t = ac.currentTime, len = 0.07, buf = ac.createBuffer(1, Math.ceil(ac.sampleRate * len), ac.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 2;
    const src = ac.createBufferSource(), bp = ac.createBiquadFilter(), g = ac.createGain();
    src.buffer = buf; bp.type = "bandpass"; bp.frequency.value = 2600 * pitch; bp.Q.value = 0.9;
    g.gain.value = 0.22;
    src.connect(bp).connect(g).connect(ac.destination); src.start(t);
  },
  /* Golpe seco al caer la carta en el tapete. */
  land() {
    const ac = FX.audio(); if (!ac) return;
    const t = ac.currentTime, o = ac.createOscillator(), g = ac.createGain();
    o.type = "sine"; o.frequency.setValueAtTime(180, t); o.frequency.exponentialRampToValueAtTime(70, t + 0.08);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.12, t + 0.004); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.1);
    o.connect(g).connect(ac.destination); o.start(t); o.stop(t + 0.12);
  },
  /* Ficha de póker: dos tonos metálicos. */
  chip() {
    const ac = FX.audio(); if (!ac) return;
    [2300, 3150, 2700].forEach((f, i) => {
      const t = ac.currentTime + i * 0.06, o = ac.createOscillator(), g = ac.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.07, t + 0.003); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
      o.connect(g).connect(ac.destination); o.start(t); o.stop(t + 0.14);
    });
  },
};

const DEALER = (() => {
  const q = (s, r = document) => r.querySelector(s);
  const qa = (s, r = document) => [...r.querySelectorAll(s)];
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const EASE_OUT = "cubic-bezier(.16,.84,.3,1)";

  function shoeRect() {
    const s = q("#shoe");
    if (s && s.offsetParent) return s.getBoundingClientRect();
    return { left: innerWidth / 2 - 30, top: -140, width: 60, height: 84 };   // sin mazo visible: desde arriba
  }
  function center(r) { return [r.left + r.width / 2, r.top + r.height / 2]; }
  function tiltOf(el) { return parseFloat(getComputedStyle(el).getPropertyValue("--tilt")) || 0; }

  function bumpShoe() {
    const top = q("#shoe i:last-child");
    if (top && top.animate) top.animate([{ transform: "translate(0,0)" }, { transform: "translate(10px,-14px) rotate(8deg)", opacity: 0.2 },
      { transform: "translate(0,0)", opacity: 1 }], { duration: 260, easing: EASE_OUT });
  }

  /* Reparte las cartas indicadas desde el mazo. Devuelve una promesa que se cumple al terminar. */
  function deal(cards) {
    if (!cards.length) return Promise.resolve();
    if (!FX.ok()) {
      cards.forEach((c) => c.animate && c.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180 }));
      return Promise.resolve();
    }
    const [sx, sy] = center(shoeRect());
    const runs = cards.map((c, i) => {
      const r = c.getBoundingClientRect(), [cx, cy] = center(r);
      const dx = sx - cx, dy = sy - cy, tilt = tiltOf(c), delay = i * 170;
      const lift = Math.min(90, 40 + Math.abs(dx) * 0.08);
      setTimeout(() => { bumpShoe(); SFX.flick(1 + i * 0.08); }, delay);
      setTimeout(() => SFX.land(), delay + 560);
      c.classList.add("in-flight");
      const a = c.animate([
        { transform: `translate(${dx}px, ${dy}px) rotate(-28deg) rotateY(180deg) scale(.32)`, offset: 0 },
        { transform: `translate(${dx * 0.35}px, ${dy * 0.35 - lift}px) rotate(${tilt - 14}deg) rotateY(180deg) scale(.82)`, offset: 0.55 },
        { transform: `translate(0, -10px) rotate(${tilt + 3}deg) rotateY(60deg) scale(1.04)`, offset: 0.84 },
        { transform: `translate(0, 0) rotate(${tilt}deg) rotateY(0deg) scale(1)`, offset: 1 },
      ], { duration: 640, delay, easing: "cubic-bezier(.3,.7,.35,1)", fill: "backwards" });
      return a.finished.catch(() => {}).then(() => c.classList.remove("in-flight"));
    });
    return Promise.all(runs);
  }

  /* Recoge al mazo las cartas de la mesa (antes de «Otra mano»). */
  async function gather() {
    const cards = qa("#hand .card");
    if (!cards.length || !FX.ok()) return;
    const [sx, sy] = center(shoeRect());
    const runs = cards.reverse().map((c, i) => {
      const [cx, cy] = center(c.getBoundingClientRect());
      const tilt = tiltOf(c);
      setTimeout(() => SFX.flick(0.8), i * 90);
      c.classList.add("in-flight");
      return c.animate([
        { transform: `rotate(${tilt}deg) rotateY(0deg) scale(1)` },
        { transform: `translate(0, -18px) rotate(${tilt}deg) rotateY(100deg) scale(.95)`, offset: 0.3 },
        { transform: `translate(${sx - cx}px, ${sy - cy}px) rotate(20deg) rotateY(180deg) scale(.3)`, opacity: 0.9 },
      ], { duration: 420, delay: i * 90, easing: "cubic-bezier(.5,0,.75,.2)", fill: "forwards" }).finished.catch(() => {});
    });
    await Promise.all(runs);
  }

  /* Barajado en el mazo mientras el motor piensa. Llama a stop() para terminar en el siguiente corte. */
  function shuffle() {
    const shoe = q("#shoe");
    let running = true;
    if (!shoe || !shoe.offsetParent || !FX.ok()) return { stop: () => Promise.resolve() };
    const cards = qa("i", shoe);
    const done = (async () => {
      let n = 0;
      while (running || n < 1) {
        const half = cards.length / 2;
        const anims = cards.map((c, i) => {
          const left = i < half;
          return c.animate([
            { transform: "translate(0,0) rotate(0)" },
            { transform: `translate(${left ? -26 : 26}px, ${-6 - (i % 3) * 3}px) rotate(${left ? -10 : 10}deg)`, offset: 0.4 },
            { transform: `translate(${left ? -4 : 4}px, -2px) rotate(${left ? -2 : 2}deg)`, offset: 0.75 },
            { transform: "translate(0,0) rotate(0)" },
          ], { duration: 520, delay: (i % 2) * 40, easing: "ease-in-out" });
        });
        for (let k = 0; k < 5; k++) setTimeout(() => SFX.flick(0.9 + k * 0.05), 200 + k * 45);
        await Promise.all(anims.map((a) => a.finished.catch(() => {})));
        n++;
      }
    })();
    return { stop: () => { running = false; return done; } };
  }

  /* Descarte: la carta sale despedida hacia fuera. */
  function toss(card) {
    if (!card) return Promise.resolve();
    if (!FX.ok()) { card.style.opacity = "0"; return wait(120); }
    SFX.flick(0.7);
    const tilt = tiltOf(card), dir = card.getBoundingClientRect().left > innerWidth / 2 ? 1 : -1;
    card.classList.add("in-flight");
    return card.animate([
      { transform: `rotate(${tilt}deg)`, opacity: 1 },
      { transform: `translate(${dir * 30}px, -30px) rotate(${tilt + dir * 10}deg)`, opacity: 1, offset: 0.25 },
      { transform: `translate(${dir * 420}px, 260px) rotate(${tilt + dir * 80}deg) scale(.7)`, opacity: 0 },
    ], { duration: 520, easing: "cubic-bezier(.45,0,.8,.5)", fill: "forwards" }).finished.catch(() => {});
  }

  /* Elegir: la carta se levanta, brilla y cae una ficha encima. */
  function choose(card) {
    if (!card || !FX.ok()) { SFX.chip(); return; }
    const tilt = tiltOf(card);
    card.animate([
      { transform: `rotate(${tilt}deg) translateY(0) scale(1)`, boxShadow: "6px 7px 0 #160838" },
      { transform: "rotate(0deg) translateY(-16px) scale(1.04)", boxShadow: "0 0 0 6px #ffd23f, 10px 22px 0 #160838", offset: 0.35 },
      { transform: "rotate(0deg) translateY(-12px) scale(1.03)", boxShadow: "0 0 0 6px #ffd23f, 10px 20px 0 #160838", offset: 0.75 },
      { transform: `rotate(${tilt}deg) translateY(0) scale(1)`, boxShadow: "6px 7px 0 #160838" },
    ], { duration: 1500, easing: "ease-out" });
    const chip = document.createElement("span");
    chip.className = "poker-chip"; chip.setAttribute("aria-hidden", "true"); chip.textContent = t("¡A jugar!");
    card.append(chip);
    setTimeout(() => SFX.chip(), 330);
    chip.animate([
      { transform: "translate(-50%, -220px) rotateX(70deg) rotate(-200deg) scale(1.3)", opacity: 0 },
      { transform: "translate(-50%, 0) rotateX(0) rotate(-12deg) scale(1)", opacity: 1, offset: 0.3 },
      { transform: "translate(-50%, -8px) rotate(-6deg) scale(1.05)", opacity: 1, offset: 0.4 },
      { transform: "translate(-50%, 0) rotate(-10deg) scale(1)", opacity: 1, offset: 0.85 },
      { transform: "translate(-50%, 0) rotate(-10deg) scale(.9)", opacity: 0 },
    ], { duration: 1900, easing: "cubic-bezier(.2,.9,.3,1)" }).finished.catch(() => {}).then(() => chip.remove());
  }

  /* Un corazón (me gusta) o una estrella (guardar) que sube desde el botón. */
  function pop(btn, glyph) {
    if (!btn || !FX.ok()) return;
    const r = btn.getBoundingClientRect(), s = document.createElement("span");
    s.className = "fx-pop"; s.textContent = glyph; s.setAttribute("aria-hidden", "true");
    s.style.left = `${r.left + r.width / 2}px`; s.style.top = `${r.top}px`;
    document.body.append(s);
    s.animate([
      { transform: "translate(-50%, 0) scale(.4)", opacity: 0 },
      { transform: "translate(-50%, -26px) scale(1.25)", opacity: 1, offset: 0.3 },
      { transform: "translate(-50%, -70px) scale(1)", opacity: 0 },
    ], { duration: 900, easing: EASE_OUT }).finished.catch(() => {}).then(() => s.remove());
  }

  /* La moneda de «Continuar» da una vuelta al aparecer. */
  function coin(el) {
    if (el && FX.ok()) el.animate([{ transform: "rotateY(0)" }, { transform: "rotateY(540deg)" }],
      { duration: 900, easing: "cubic-bezier(.2,.8,.3,1)" });
  }

  return { deal, gather, shuffle, toss, choose, pop, coin };
})();
