// The shrimp game's view: a rope running down into murky water, and what it does (Gathering page, kind "rope").
// Pictures: lsl/Meshes/Gather/rope_film.py. What happens down there comes from the server (web/includes/RopeTrap.php);
// the page only ever knows what the rope showed, until the trap is up.
(function () {
'use strict';
const W = 700, H = 500, HAND = { x: 452, y: 520 }, IN = { x: 352, y: 176 }, TRAP = { x: 348, y: 222, w: 340, h: 360 }, PULL = 130;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const ART = '/img/gather/rope_', V = '?v=1', pic = {}, FILES = ['bank', 'trap', 'shrimp', 'shell', 'clay'];
let ready = null;
const load = () => ready || (ready = Promise.all(FILES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A rope running down into dark water. Let it sit and watch what the rope does. Drag the rope towards you to haul the trap in.');
// act: what is going on, one thing at a time. hum: how much they nibble. lean: something heavy is in it. up: the trap is out of the water (0..1).
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, hum = -1, lean = 0, up = 0, rings = [], drops = [], down = null, pull = 0, off = { x: 0, y: 0, sag: 0 }, still = null, nib = 0;

// ── Sound: a creak, a plop, little knocks along the rope, water running off ──
let ac = null, bus = null, hiss = null, soundOn = true;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) { if (ac && ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); bus = ac.createGain(); bus.gain.value = .5; bus.connect(ac.destination); hiss = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch (_) { ac = null; }
}
function knock(f, Q, sec, vol, wait = 0, soft = .002) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .005 + wait, s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; b.type = 'bandpass'; b.frequency.value = f; b.Q.value = Q;
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + soft); a.gain.exponentialRampToValueAtTime(.0008, t + soft + sec); s.connect(b); b.connect(a); a.connect(bus); s.start(t, Math.random() * .5, soft + sec + .05);
}
function tone(f, sec, vol, wait = 0, to = 0) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01 + wait, o = ac.createOscillator(), a = ac.createGain(); o.frequency.setValueAtTime(f, t); if (to) o.frequency.exponentialRampToValueAtTime(to, t + sec * .7); a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .008); a.gain.exponentialRampToValueAtTime(.0006, t + sec); o.connect(a); a.connect(bus); o.start(t); o.stop(t + sec + .05);
}
const plop = (v = .25) => { tone(330 + Math.random() * 90, .12, v, 0, 760); knock(900, 1.5, .09, v); };
const creak = (n = 7) => { for (let i = 0; i < n; i++) knock(360 + 50 * i, 9, .03, .7, i * .045 + Math.random() * .02); };
const gush = () => { knock(900, .6, .5, .9, 0, .05); knock(2400, .6, .7, .35, .06, .08); for (let i = 0; i < 12; i++) tone(500 + Math.random() * 700, .07, .09, .2 + Math.random() * 1.1, 1100 + Math.random() * 600); };

// ── What the rope does ──
const FEEL = { in: .75, out: 1.25, heavy: 1.9, still: .5 };                     // seconds
function feel(what, t) {
  const o = { x: 0, y: 0, sag: 0 };
  if (what === 'in') { const k = Math.exp(-t * 4.2) * Math.sin(t * 34); o.x = -5 * k; o.y = -11 * Math.abs(k); o.sag = -.45 * Math.exp(-t * 4) * (t < .6 ? 1 : 0); }
  if (what === 'out') { const k = ease(clamp(t / .35, 0, 1)) * (1 - ease(clamp((t - .7) / .5, 0, 1))); o.sag = 1.5 * k; o.y = 7 * k; }
  if (what === 'heavy') { const k = ease(clamp(t / 1.1, 0, 1)) * (1 - .55 * ease(clamp((t - 1.3) / .6, 0, 1))); o.x = -34 * k; o.y = -15 * k; o.sag = -.55 * k; }
  return o;
}
const busy = () => !ok || !round || !round.open || act;
const say = t => { if (talk) talk(t); };
function ask(kind) { const a = act = { kind, t: 0, from: pull }; down = null; done(kind).then(r => { if (r) a.r = r; else a.fail = true; }, () => { a.fail = true; }); }
function sit() {
  audio(); if (busy()) return false;
  if (round.digs_left < 1) { say('The bait is long gone. Haul it in.'); return false; }
  say('You let it sit…'); ask('sit'); return true;
}
function haul() {
  audio(); if (busy()) return false;
  if (!round.rope.length) { say('It has only just gone in. Let it sit first.'); pull = 0; return false; }
  creak(9); ask('haul'); return true;
}

// ── Hands: drag the rope towards you ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: (e.clientY - b.top) / b.height * H }; };
const onRope = p => { const k = clamp((p.y - IN.y) / (H - IN.y), 0, 1); return p.y > IN.y - 20 && Math.abs(p.x - mix(IN.x, HAND.x, k)) < 46; };
cv.addEventListener('pointerdown', e => { audio(); if (busy()) return; const p = at(e); if (!onRope(p)) return; down = p; try { cv.setPointerCapture(e.pointerId); } catch (_) {} });
cv.addEventListener('pointermove', e => { const p = at(e); if (down) { const was = pull; pull = clamp(p.y - down.y, 0, PULL); if (Math.floor(was / 30) < Math.floor(pull / 30)) knock(420, 8, .03, .6); if (pull >= PULL) haul(); } cv.style.cursor = down ? 'grabbing' : !busy() && onRope(p) ? 'grab' : 'default'; });
const letGo = () => { down = null; };
cv.addEventListener('pointerup', letGo); cv.addEventListener('pointercancel', letGo); cv.addEventListener('contextmenu', e => e.preventDefault());

// ── Time ──
const ringAt = (x, y, s = 1) => rings.push({ x, y, s, t: 0 });
function drip(n, x, y, w, sp = 1) { for (let i = 0; i < n; i++) drops.push({ x: x + (Math.random() - .5) * w, y, vx: (Math.random() - .5) * 120 * sp, vy: (-60 - Math.random() * 170) * sp, s: 1.2 + Math.random() * 2.6, t: 0, to: y + 20 + Math.random() * 90 }); }
function advance(d, now) {
  rings.forEach(r => { r.t += d; }); rings = rings.filter(r => r.t < 1.8);
  for (const p of drops) { p.t += d; p.x += p.vx * d; p.y += p.vy * d; p.vy += 620 * d; if (p.y > p.to && p.vy > 0) { p.t = 9; if (Math.random() < .3 && p.to < shore(p.x, 0) - 12) ringAt(p.x, p.to, .35); } } drops = drops.filter(p => p.t < 2);
  if (!down && !act) pull = Math.max(0, pull - 420 * d);
  const want = { x: 0, y: 0, sag: 0 }, a = act;
  if (round.open && hum > 0 && !(a && a.kind === 'haul')) {                      // they nibble: little trembles, in bursts
    nib += d * (hum === 2 ? 1 : .62); const burst = Math.max(0, Math.sin(nib * 2.3) + .55 * Math.sin(nib * 5.1 + 1) - (hum === 2 ? .15 : .75)), q = now / 1000;
    want.x += burst * (hum === 2 ? 2.6 : 1.5) * Math.sin(q * 57); want.y += burst * (hum === 2 ? 3.2 : 1.8) * Math.sin(q * 71 + 1);
    if (burst > .3 && Math.random() < d * 5 * hum) { ringAt(IN.x + off.x, IN.y + off.y, .3); knock(520 + Math.random() * 240, 10, .018, .16 * hum); }
  }
  want.x -= 12 * lean; want.y -= 5 * lean; want.sag -= .25 * lean;
  if (a) {
    a.t += d;
    if (a.fail) { act = null; pull = 0; return; }
    if (a.kind === 'sit') {
      if (a.t < 1.1) { if (!a.calm) { a.calm = true; } }
      else if (a.r) {
        if (a.go === undefined) { a.go = 0; const w = a.r.what; if (w === 'in') { knock(300, 2, .06, 1.1); knock(340, 2, .05, .9, .10); ringAt(IN.x, IN.y, .8); } if (w === 'heavy') creak(12); if (w === 'out') knock(180, 1.5, .12, .5, .05, .03); }
        a.go += d; const f = feel(a.r.what, a.go); want.x += f.x; want.y += f.y; want.sag += f.sag;
        if (a.r.what === 'in' && a.go - d < .22 && a.go >= .22) ringAt(IN.x, IN.y, 1);
        if (a.r.what === 'heavy' && a.go - d < .6 && a.go >= .6) { ringAt(IN.x - 20, IN.y - 8, 1.1); lean = 1; }
        if (a.go > FEEL[a.r.what]) { hum = a.r.hum; act = null; a.r.tell(); }
      }
    } else if (a.kind === 'haul') {
      want.sag -= .7; want.y += 4 * Math.sin(a.t * 9);
      if (a.r) {
        if (a.go === undefined) { a.go = 0; still = { n: a.r.n, find: a.r.find }; }
        a.go += d; up = ease(clamp(a.go / 2.1, 0, 1));
        if (!a.out && a.go > 1.05) { a.out = true; gush(); for (let i = 0; i < 7; i++) ringAt(TRAP.x + (i - 3) * 42, TRAP.y + 50 + (i % 2) * 34, 1.3); drip(70, TRAP.x, TRAP.y + 40, 280); }
        if (a.out && a.go < 2.6 && Math.random() < d * 40) drip(1, TRAP.x, TRAP.y + 100, 280, .25);
        if (a.go > 2.3 && !a.sung) { a.sung = true; const n = a.r.n + (a.r.find ? 1 : 0); if (!n) knock(160, 1, .2, 1, 0, .02); for (let i = 0; i < n; i++) tone([392, 494, 587, 659][i], .5, .15, .13 * i); }
        if (a.go > 2.8) { act = null; pull = 0; a.r.tell(); }
      }
    }
  }
  const k = 1 - Math.exp(-d * 30); off.x += (want.x - off.x) * k; off.y += (want.y - off.y) * k; off.sag += (want.sag - off.sag) * (1 - Math.exp(-d * 16));
}

// ── Drawing ──
const shore = (x, t) => 372 + 13 * Math.sin(x * .011 + 1.3) + 6 * Math.sin(x * .031 + .4) + 4 * Math.sin(t * .55 + x * .006);
function water(t) {
  g.drawImage(pic.bank, 0, 0, pic.bank.width, pic.bank.height, 0, H - 210, W, 210);
  g.beginPath(); g.moveTo(0, 0); g.lineTo(W, 0); for (let x = W; x >= 0; x -= 14) g.lineTo(x, shore(x, t) + 16); g.closePath(); g.fillStyle = 'rgba(28,24,14,.38)'; g.fill();      // wet sand, where it has just been
  g.save(); g.beginPath(); g.moveTo(0, 0); g.lineTo(W, 0); for (let x = W; x >= 0; x -= 14) g.lineTo(x, shore(x, t)); g.closePath(); g.clip();
  const G = g.createLinearGradient(0, 0, 0, 388); G.addColorStop(0, '#16332f'); G.addColorStop(.45, '#1f443b'); G.addColorStop(.76, 'rgba(44,86,68,.97)'); G.addColorStop(.90, 'rgba(76,110,82,.74)'); G.addColorStop(1, 'rgba(120,138,104,.38)'); g.fillStyle = G; g.fillRect(0, 0, W, 392);
  for (let i = 0; i < 9; i++) {                                                  // murk: slow clouds of silt
    const x = (i * 173 + t * (5 + i % 3 * 2)) % 900 - 100, y = 40 + i * 61 % 260, r = 90 + i * 37 % 80, q = g.createRadialGradient(x, y, 0, x, y, r), a = .10 + .05 * Math.sin(t * .3 + i * 2); q.addColorStop(0, i % 2 ? `rgba(112,128,84,${a})` : `rgba(6,20,20,${a * 1.5})`); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  g.restore();
}
function shine(t) {
  g.save(); g.beginPath(); g.moveTo(0, 0); g.lineTo(W, 0); for (let x = W; x >= 0; x -= 14) g.lineTo(x, shore(x, t)); g.closePath(); g.clip();
  for (let i = 0; i < 46; i++) {                                                 // short glints, flatter and closer together further out
    const y = 10 + 350 * Math.pow((i * .618) % 1, 1.15), f = .45 + y / 420, x = ((i * 211.7 + 26 * Math.sin(t * .22 + i * 1.7)) % 780) - 40, l = (26 + i * 29 % 44) * f, a = Math.max(0, .17 * Math.sin(t * .8 + i * 2.4) + .05); if (a < .01) continue;
    g.strokeStyle = `rgba(196,222,206,${a})`; g.lineWidth = 1 + f; g.lineCap = 'round'; g.beginPath(); g.moveTo(x - l, y); g.quadraticCurveTo(x, y - 5 * f * Math.sin(t * .6 + i), x + l, y + 1.5); g.stroke();
  }
  g.strokeStyle = 'rgba(226,234,214,.34)'; g.lineWidth = 2.4; g.beginPath(); for (let x = 0; x <= W; x += 14) { const y = shore(x, t) - 1; x ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); g.restore();
  for (const r of rings) { const k = r.t / 1.8, s = r.s * (6 + 60 * ease(Math.min(1, k * 1.1))); g.strokeStyle = `rgba(214,234,220,${.55 * (1 - k)})`; g.lineWidth = 1.6; for (const m of [1, .58]) { g.beginPath(); g.ellipse(r.x, r.y, s * m, s * m * .46, 0, 0, 6.3); g.stroke(); } }
  for (const p of drops) { g.fillStyle = 'rgba(214,236,232,.8)'; g.beginPath(); g.ellipse(p.x, p.y, p.s * .7, p.s * 1.3, 0, 0, 6.3); g.fill(); }
}
/** A twisted rope along a curve: short leaning strands over a dark core. */
function rope(a, c, b, w, fade) {
  const P = k => [(1 - k) * (1 - k) * a.x + 2 * k * (1 - k) * c.x + k * k * b.x, (1 - k) * (1 - k) * a.y + 2 * k * (1 - k) * c.y + k * k * b.y];
  const len = Math.hypot(c.x - a.x, c.y - a.y) + Math.hypot(b.x - c.x, b.y - c.y), n = Math.round(len / 5.2), run = (pull / 5.2) % 2;
  g.lineCap = 'round';
  for (let i = 0; i <= n; i++) {
    const k = i / n, p = P(k), q = P(Math.min(1, k + .01)), an = Math.atan2(q[1] - p[1], q[0] - p[0]) + .62, s = w(k), al = fade ? fade(k) : 1; if (al <= .01) continue;
    g.globalAlpha = al; g.save(); g.translate(p[0], p[1]); g.rotate(an);
    g.fillStyle = '#3d3120'; g.beginPath(); g.ellipse(0, 0, s * .98, s * .56, 0, 0, 6.3); g.fill();
    g.fillStyle = Math.floor(i + run) % 2 ? '#b39c70' : '#9c8459'; g.beginPath(); g.ellipse(-s * .06, -s * .10, s * .84, s * .36, 0, 0, 6.3); g.fill();
    g.fillStyle = 'rgba(238,222,180,.5)'; g.beginPath(); g.ellipse(-s * .2, -s * .20, s * .42, s * .11, 0, 0, 6.3); g.fill(); g.restore();
  }
  g.globalAlpha = 1;
}
const LIE = [[6, 20, .3], [-34, -34, 2.5], [52, 76, 4.4]], FINDS = [-14, 84];
function trap(t) {
  const under = clamp((up - .5) / .28, 0, 1), s = mix(.66, 1.02, up), x = TRAP.x, y = mix(TRAP.y - 74, TRAP.y, up);
  g.save(); g.translate(x, y); g.scale(s, s); g.globalAlpha = clamp(up * 1.9, 0, 1) * mix(.5, 1, under);
  g.filter = under < 1 ? `blur(${(1 - under) * 5 * cv.width / W}px) brightness(${mix(.38, 1, under)}) sepia(${mix(.5, 0, under)})` : 'none';
  if (under > 0) { g.save(); g.filter = 'blur(' + 8 * cv.width / W + 'px)'; g.globalAlpha = .35 * under; g.fillStyle = '#04110f'; g.beginPath(); g.ellipse(6, 96, 150, 62, .55, 0, 6.3); g.fill(); g.restore(); }
  const inside = still || { n: 0 };
  if (inside.find) g.drawImage(pic[inside.find], FINDS[0] - 62, FINDS[1] - 72, 124, 113);
  for (let i = 0; i < inside.n; i++) {
    const [a, b, r] = LIE[i], flick = Math.pow(Math.max(0, Math.sin(t * (1.7 + .5 * i) + i * 2.3)), 14) * (act ? 1 : .8), h = 9 * flick;      // now and then one kicks
    g.save(); g.translate(a, b - h); g.rotate(r + .5 * flick * Math.sin(t * 40)); g.scale(1 - .16 * flick, 1); g.drawImage(pic.shrimp, -47, -54, 94, 108); g.restore();
  }
  g.drawImage(pic.trap, -TRAP.w / 2, -TRAP.h / 2, TRAP.w, TRAP.h); g.restore(); g.filter = 'none';
}
function draw(now) {
  const t = now / 1000; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.fillStyle = '#1f443b'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  water(t);
  const sway = { x: 3 * Math.sin(t * .7), y: 2 * Math.sin(t * .9 + 1) }, e = { x: IN.x + off.x + sway.x, y: IN.y + off.y + sway.y + pull * .20 }, hauling = act && act.kind === 'haul' && act.go !== undefined;
  if (up < .5) rope(e, { x: e.x - 10, y: e.y - 22 }, { x: e.x - 24, y: e.y - 58 }, k => 7.2 - 2 * k, k => .42 * (1 - k) * (1 - up * 2));                     // what you can still see of it under water
  if (up > .02) trap(t);
  const end = up > .5 ? { x: mix(e.x, TRAP.x + 76, (up - .5) * 2), y: mix(e.y, TRAP.y + 66, (up - .5) * 2) } : e, sag = (1 + off.sag) * mix(1, .25, clamp(pull / PULL, 0, 1)) * (hauling ? .3 : 1), h = { x: HAND.x + sway.x * .3, y: HAND.y };
  const c = { x: (end.x + h.x) / 2 - 6 + 26 * sag, y: (end.y + h.y) / 2 + 46 * sag };
  g.save(); g.filter = 'blur(' + 4 * cv.width / W + 'px)'; g.globalAlpha = .30; g.strokeStyle = '#06100d'; g.lineWidth = 9; g.beginPath(); g.moveTo(end.x + 6, end.y + 8); g.quadraticCurveTo(c.x + 16, c.y + 22, h.x + 18, h.y + 14); g.stroke(); g.restore();
  shine(t);
  rope(end, c, h, k => 7.2 + 5.2 * k);
  if (up < .5) { g.strokeStyle = 'rgba(220,236,222,.55)'; g.lineWidth = 1.5; g.beginPath(); g.ellipse(e.x, e.y + 1, 12, 5, 0, 0, 6.3); g.stroke(); }
  if (down && pull < PULL) { g.strokeStyle = `rgba(255,246,214,${.35 + .6 * pull / PULL})`; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.arc(h.x + 58, H - 52, 17, -1.57, -1.57 + 6.28 * pull / PULL); g.stroke(); }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok) advance(d, now); draw(now); requestAnimationFrame(frame);
}
window.RopeLine = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** The page's two buttons. False while something else is going on. */
  sit, haul,
  /** Show this round. finish('sit' or 'haul') settles it and resolves with {what, hum, n, find, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) {
      act = down = null; rings = []; drops = []; pull = nib = 0; off = { x: 0, y: 0, sag: 0 }; const f = r.rope; hum = f.length ? f[f.length - 1][1] : -1; lean = f.some(x => x[0] === 'heavy') ? 1 : 0;
      up = r.open ? 0 : 1; still = r.open ? null : { n: r.got, find: r.find };
      load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); if (!f.length && r.open) { ringAt(IN.x, IN.y, 1.5); ringAt(IN.x, IN.y, .8); plop(.35); } });
    }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
