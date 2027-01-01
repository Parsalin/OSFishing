// The grasshopper game's view: a sunny meadow, three grasshoppers and a straw hat (Gathering page,
// kind "hat"). Pictures: lsl/Meshes/Gather/meadow_film.py. The rules (Meadow.tick) are the same as
// HatTrick::meadow in web/includes/HatTrick.php, which decides the catch. Change both.
(function () {
'use strict';
const W = 700, H = 500, TICK = .05, FLAT = .743;
const SCARE = 3, FALL = 7, LIFT = 40, NEXT = 48, SETTLE = 14, LATE = 5, R = 80, WIDE = 130;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const far = (x, y, x2, y2) => Math.sqrt((x - x2) ** 2 + ((y - y2) / FLAT) ** 2);

// ── The rules ──
class Meadow {
  constructor(l) { this.l = l; this.k = 0; this.h = l.hoppers.map(p => ({ p, i: 0, fly: false, at: 0, dur: 0, under: false, gone: false })); this.seen = null; }
  leap(h) { const a = h.p[h.i], b = this.next(h); h.fly = true; h.at = 0; h.dur = 14 + Math.floor(Math.floor(far(a[0], a[1], b[0], b[1])) / 30); if (this.seen) this.seen('leap', h); }
  next(h) { return h.p[(h.i + 1) % h.p.length]; }
  land(h) { h.i = (h.i + 1) % h.p.length; h.fly = false; h.at = 0; }
  tick() {
    const k = ++this.k;
    for (const h of this.h) {
      if (h.gone || h.under) continue;
      h.at++;
      if (h.fly) { if (h.at >= h.dur) { this.land(h); if (this.seen) this.seen('land', h); } }
      else if (h.at >= h.p[h.i][2]) this.leap(h);
    }
    for (const d of this.l.drops) {
      const s = k - d.t; if (s !== SCARE && s !== FALL && s !== LIFT) continue;
      this.h.forEach((h, n) => {
        if (h.gone) return;
        const q = h.fly ? this.next(h) : h.p[h.i], r = far(q[0], q[1], d.x, d.y);
        if (s === SCARE) { if (!h.fly && !h.under && h.at >= SETTLE && r < WIDE) { this.leap(h); d.scared = true; } }
        else if (s === FALL) { if (r < R && (!h.fly || h.dur - h.at <= LATE)) h.under = true; }
        else if (h.under) {
          if (d.got.includes(n)) { h.gone = true; h.under = false; return; }
          if (h.fly) this.land(h);
          h.under = false; this.leap(h);
        }
      });
    }
  }
}
if (typeof module !== 'undefined') { module.exports = { Meadow, far, K: { FALL, LIFT, NEXT, SETTLE } }; return; }

// ── Pictures ──
const ART = '/img/gather/', V = '?v=1', pic = {};
const NAMES = ['hat_ground', 'hat_flat', 'hat_tip', 'hat_up', 'hat_g0', 'hat_g1', 'hat_g2', 'hat_g3', 'hat_f0', 'hush_wax', 'hush_herbs', ...['sit', 'leap'].flatMap(p => [0, 1, 2, 3, 4].map(i => `hat_${p}_${i}`))];
let ready = null;
const load = () => ready || (ready = Promise.all(NAMES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (good) crisp(); else ready = null; return good; }));
// Grasshoppers are the colour of grass. Here they have to be seen: a little brighter, with a dark edge
function crisp() {
  for (const n of NAMES) if (/_(sit|leap)_/.test(n)) {
    const i = pic[n], c = document.createElement('canvas'), q = c.getContext('2d'); c.width = i.width; c.height = i.height;
    q.shadowColor = 'rgba(24,34,0,.95)'; q.shadowBlur = 5; q.drawImage(i, 0, 0); q.drawImage(i, 0, 0); q.shadowColor = 'transparent';
    q.globalCompositeOperation = 'lighter'; q.globalAlpha = .38; q.drawImage(i, 0, 0); q.globalAlpha = 1; pic[n] = c;
  }
}
// Tall grass and flowers: picture, foot x, foot y, size
const CLUMPS = [['g0', 70, 150, 1], ['g2', 214, 118, .9], ['f0', 330, 122, .8], ['g1', 462, 128, 1], ['g3', 628, 142, 1], ['g1', 24, 262, 1], ['g3', 168, 262, .8], ['g0', 400, 236, .74], ['g2', 668, 276, 1.05], ['f0', 560, 250, .72], ['g1', 286, 348, .74], ['g3', 486, 366, .8], ['f0', 96, 400, .95], ['g2', 30, 462, 1.25], ['g0', 236, 486, 1], ['g1', 620, 452, 1.2], ['g3', 676, 494, 1.2]]
  .map(([n, x, y, s], i) => ({ n: 'hat_' + n, x, y, s, flip: i % 2, p: i * 1.7, push: 0, v: 0 }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A meadow with grasshoppers. Click where one is going to land.');
let round = null, field = null, drop = null, finished = null, running = false, last = 0, due = 0, wait = null, ok = false, bits = [], lifted = null, kept = [];
let aim = { x: 350, y: 300 }, held = { x: 350, y: 470 }, touching = false;

// ── Sound: dry flicks, whirring wings, a hat on grass ──
let ac = null, out = null, hiss = null, soundOn = true;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) { if (ac && ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); out = ac.createGain(); out.gain.value = .5; out.connect(ac.destination); hiss = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch (_) { ac = null; }
}
function puffSound(f, q, sec, vol, whirr) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .005, s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; b.type = 'bandpass'; b.frequency.value = f; b.Q.value = q;
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .006); a.gain.exponentialRampToValueAtTime(.0008, t + sec); s.connect(b); b.connect(a);
  if (whirr) { const o = ac.createOscillator(), m = ac.createGain(), k = ac.createGain(); o.type = 'square'; o.frequency.value = whirr; m.gain.value = .5; k.gain.value = .5; o.connect(m); m.connect(k.gain); a.connect(k); k.connect(out); o.start(t); o.stop(t + sec); } else a.connect(out);
  s.start(t, Math.random() * .5, sec + .05);
}

// ── The hand ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const last_ = () => field.l.drops[field.l.drops.length - 1];
const free = () => field && ok && round.open && !wait && (!last_() || field.k >= last_().t + NEXT);
cv.addEventListener('pointermove', e => { aim = at(e); });
cv.addEventListener('pointerdown', e => { audio(); aim = at(e); if (e.pointerType === 'touch') { touching = true; try { cv.setPointerCapture(e.pointerId); } catch (_) {} } else throwHat(); });
cv.addEventListener('pointerup', e => { if (touching) { touching = false; aim = at(e); throwHat(); } });
cv.addEventListener('pointercancel', () => { touching = false; });
cv.addEventListener('contextmenu', e => e.preventDefault());
function throwHat() { if (free()) { drop = { t: field.k, x: Math.round(aim.x), y: Math.round(aim.y), got: [], from: { ...held } }; field.l.drops.push(drop); lifted = null; } }

function rustle(x, y, by) { for (const c of CLUMPS) { const r = far(x, y, c.x, c.y); if (r < 90) c.v += (c.x >= x ? 1 : -1) * by * (1 - r / 90); } }
function grassBits(x, y, n, up) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.3; bits.push({ x: x + Math.cos(a) * 84 * (n > 8 ? 1 : .1), y: y + Math.sin(a) * 60 * (n > 8 ? 1 : .1), z: 2, vx: Math.cos(a) * (20 + Math.random() * 60), vy: Math.sin(a) * 30, vz: up * (.5 + Math.random()), a: Math.random() * 6, s: 3 + Math.random() * 5, t: 0, c: Math.random() < .5 ? '#a9b64a' : '#d9c77a' }); } }
function seen(what, h) {
  const q = h.p[h.i];
  if (what === 'leap') { puffSound(3600, 1.2, .035, .16); puffSound(2300, 2.2, h.dur * TICK * .8, .05, 46); rustle(q[0], q[1], .7); grassBits(q[0], q[1], 3, 50); }
  else { puffSound(1500, .9, .05, .07); rustle(q[0], q[1], 1); }
}
function send() {
  const d = drop; wait = d; puffSound(420, .7, .22, .5); puffSound(2600, .7, .3, .12); rustle(d.x, d.y, 2.4); grassBits(d.x, d.y, 18, 90);
  const n = field.h.filter(h => h.under).length;
  finished(d.t, d.x, d.y).then(r => { if (r) { d.got = r.got; d.find = r.find; d.n = n; d.tell = () => r.tell(!!d.scared); } else { field.l.drops.pop(); field.h.forEach(h => { if (h.under) { h.under = false; h.at = 0; } }); drop = null; } }, () => { drop = null; field.l.drops.pop(); }).finally(() => { wait = null; });
}
function advance(d) {
  for (const c of CLUMPS) { c.v += (-c.push * 60 - c.v * 5) * d; c.push = clamp(c.push + c.v * d * 9, -.7, .7); }
  for (const b of bits) { b.t += d; b.x += b.vx * d; b.y += b.vy * d; b.z = Math.max(0, b.z + b.vz * d); b.vz -= 190 * d; b.a += d * 5; } bits = bits.filter(b => b.t < 1.1);
  const q = 1 - Math.exp(-d * 9); held.x += (350 + (aim.x - 350) * .72 - held.x) * q; held.y += (486 + (aim.y - 300) * .10 - held.y) * q;
  if (!field || !ok || wait) return;
  due += Math.min(d, .25);
  while (due >= TICK && !wait) {
    due -= TICK; field.tick(); const s = drop ? field.k - drop.t : -1;
    if (s === FALL && !drop.sent) { drop.sent = true; send(); }
    if (s === LIFT) { kept = drop.got.map((n, i) => ({ h: field.h[n], x: drop.x + (i ? 24 : -4), y: drop.y + i * 12, t: 0 })); if (drop.find) kept.push({ find: true, x: drop.x, y: drop.y, t: 0 }); lifted = drop; if (drop.tell) drop.tell(); drop = null; }
  }
}

// ── Drawing ──
function shade(x, y, rx, ry, a) { g.save(); g.translate(x, y); g.scale(1, ry / rx); const G = g.createRadialGradient(0, 0, rx * .45, 0, 0, rx); G.addColorStop(0, `rgba(38,34,10,${a})`); G.addColorStop(1, 'rgba(38,34,10,0)'); g.fillStyle = G; g.fillRect(-rx, -rx, rx * 2, rx * 2); g.restore(); }
function hopperAt(h, f, t) {      // f: part of a tick gone by
  const a = h.p[h.i], b = field.next(h); let x = a[0], y = a[1], z = 0, pose = 'sit', sq = 1, want = Math.atan2(-(b[1] - a[1]) / FLAT, b[0] - a[0]), turn = want;
  const before = h.p[(h.i + h.p.length - 1) % h.p.length], came = Math.atan2(-(a[1] - before[1]) / FLAT, a[0] - before[0]);
  if (h.fly) { const u = clamp((h.at + f) / h.dur, 0, 1), len = far(a[0], a[1], b[0], b[1]); x = mix(a[0], b[0], u); y = mix(a[1], b[1], u); z = 4 * u * (1 - u) * (44 + len * .36); pose = 'leap'; }
  else {
    const s = h.at + f, left = a[2] - s; let dd = want - came; while (dd > Math.PI) dd -= Math.PI * 2; while (dd < -Math.PI) dd += Math.PI * 2;
    turn = came + dd * ease(clamp((s - SETTLE) / 5, 0, 1)); if (s > SETTLE && s < SETTLE + 5 && Math.abs(dd) > .4) z = Math.sin((s - SETTLE) / 5 * Math.PI) * 4;
    if (left < 9) { const c = ease(clamp((9 - left) / 7, 0, 1)); sq = 1 - c * .17; x -= Math.cos(want) * 6 * c; y += Math.sin(want) * 4 * c; }      // it leans back first
    else if (s < 4) sq = .84 + s * .04; else sq = 1 + Math.sin(t * 5 + a[0]) * .012;
  }
  return { x, y, z, pose, sq, turn };
}
function hopper(o, size, alpha = 1) {
  let d = o.turn * 180 / Math.PI; d = ((d % 360) + 540) % 360 - 180; const flip = Math.abs(d) > 90; if (flip) d = (d > 0 ? 180 : -180) - d;
  const im = pic[`hat_${o.pose}_${clamp(Math.round((d + 90) / 45), 0, 4)}`]; if (!im) return;
  const w = 110 * size, h = 90 * size; g.save(); g.globalAlpha = alpha; g.translate(o.x, o.y - o.z); g.scale(flip ? -1 : 1, o.sq); g.drawImage(im, -w / 2, -h * .53, w, h); g.restore();
}
function hatPic(name, x, y, size, turn, alpha = 1) { const im = pic['hat_' + name], w = 260 * size, h = 270 * size; g.save(); g.globalAlpha = alpha; g.translate(x, y); g.rotate(turn); g.drawImage(im, -w / 2, -h * .58, w, h); g.restore(); }
function findPic(x, y, f, a) { const im = pic[f.part === 'wax' ? 'hush_wax' : 'hush_herbs'], w = f.part === 'wax' ? 62 : 58, h = w * im.height / im.width; g.globalAlpha = a; g.drawImage(im, x - w / 2, y - h * .6, w, h); g.globalAlpha = 1; }

function draw(now) {
  const t = now / 1000, S = 1.12; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.fillStyle = '#9c9a52'; g.fillRect(0, 0, W, H);
  if (!ok || !field) return;
  g.drawImage(pic.hat_ground, 0, 0, W, H); const f = wait ? 0 : clamp(due / TICK, 0, 1), things = [], air = [], s = drop ? field.k - drop.t + f : -1;
  for (const c of CLUMPS) things.push([c.y, () => { const im = pic[c.n], w = 170 * c.s, h = 190 * c.s, lean = Math.sin(t * 1.1 + c.x * .012 + c.p * .2) * .045 + Math.sin(t * 2.3 + c.p) * .018 + c.push; shade(c.x + 16 * c.s, c.y + 3, 44 * c.s, 14 * c.s, .3); g.save(); g.translate(c.x, c.y); g.transform(c.flip ? -1 : 1, 0, -lean, 1, 0, 0); g.drawImage(im, -w / 2, -h * .64, w, h); g.restore(); }]);
  const F = round.find, k = field.k;
  if (F && k >= F.t && !field.l.drops.some(d => d.find && d !== drop)) { if (!F.seen) { F.seen = true; rustle(F.x, F.y, 1.6); } const a = clamp((k - F.t) / 12, 0, 1); things.push([F.y - 1, () => { shade(F.x + 5, F.y + 2, 34, 15, .3 * a); findPic(F.x, F.y, F, a); const G = g.createRadialGradient(F.x, F.y - 4, 0, F.x, F.y - 4, 42); G.addColorStop(0, `rgba(255,244,190,${(.22 + .2 * Math.sin(t * 3)) * a})`); G.addColorStop(1, 'rgba(255,244,190,0)'); g.fillStyle = G; g.fillRect(F.x - 42, F.y - 46, 84, 84); }]); }
  for (const h of field.h) {
    if (h.gone || h.under) continue;
    const o = hopperAt(h, f, t); things.push([o.y - .5, () => shade(o.x + 6 + o.z * .5, o.y + 3 + o.z * .3, 38 - Math.min(12, o.z * .06), 15, .6 - Math.min(.22, o.z * .0016))]);
    if (o.z > 6) air.push([o.y, () => hopper(o, S)]); else things.push([o.y, () => hopper(o, S)]);
  }
  const down = drop && s >= FALL;
  if (down) things.push([drop.y + 40, () => { const u = LIFT - s, n = field.h.filter(h => h.under).length, busy = n && s > 13 && u > 7 ? Math.max(0, Math.sin(s * .42)) ** 3 : 0, j = busy * (1 + .5 * (n - 1)); shade(drop.x + 12, drop.y + 8, 116, 84, .5); hatPic(u > 7 ? 'flat' : u > 3 ? 'tip' : 'up', drop.x + Math.sin(s * 3.1) * 3.4 * j, drop.y - 4 - Math.abs(Math.sin(s * 2.3)) * 5 * j - (u < 7 ? (7 - u) * 1.5 : 0) + (s < FALL + 3 ? (s - FALL - 3) * -1.5 : 0), 1, Math.sin(s * 2.7) * .035 * j); }]);
  if (!drop && round.open) things.push([-1, () => shade(aim.x, aim.y, 98, 73, free() ? .46 : .16)]);      // where it would come down
  things.sort((a, b) => a[0] - b[0]).forEach(x => x[1]()); air.sort((a, b) => a[0] - b[0]).forEach(x => x[1]());

  for (const b of bits) { g.save(); g.globalAlpha = clamp(2.2 - b.t * 2, 0, 1); g.translate(b.x, b.y - b.z); g.rotate(b.a); g.fillStyle = b.c; g.fillRect(-b.s / 2, -.9, b.s, 1.8); g.restore(); }
  kept = kept.filter(c => c.t < 1); for (const c of kept) { c.t += .022; const u = ease(clamp((c.t - .25) / .75, 0, 1)), x = mix(c.x, held.x, u), y = mix(c.y, held.y - 30, u) - Math.sin(u * 3.14) * 50; if (c.find) findPic(x, y, round.find, 1 - u * u); else hopper({ x, y, z: 0, pose: 'sit', sq: 1, turn: .3 }, S * (1 - u * .35), 1 - u ** 4); }
  // The hat: in the hand, in the air, or on its way back
  if (!down && (round.open || drop)) {
    let x = held.x, y = held.y, size = 1.06, turn = (held.x - 350) * .0006 + Math.sin(t * 1.3) * .012;
    if (drop) { const u = ease(clamp(s / FALL, 0, 1)); x = mix(drop.from.x, drop.x, u); y = mix(drop.from.y, drop.y - 4, u) - Math.sin(u * 3.14) * 46; size = 1.06 + Math.sin(u * 3.14) * .12 - .06 * u; turn *= 1 - u; shade(drop.x + 12 * u, drop.y + 8, 98, 73, .3 + .15 * u); }
    else if (lifted) { const u = ease(clamp((k + f - lifted.t - LIFT) / 9, 0, 1)); x = mix(lifted.x, x, u); y = mix(lifted.y - 22, y, u) - Math.sin(u * 3.14) * 24; if (u >= 1) lifted = null; }
    hatPic('flat', x, y, size, turn);
  }
  // A cloud drifting over, a butterfly, warm light
  const cx = ((t * 16) % 1500) - 400; shade(cx, 210, 330, 190, .13);
  const bx = 350 + Math.sin(t * .23) * 300 + Math.sin(t * 1.3) * 22, by = 190 + Math.sin(t * .31 + 1) * 120 + Math.sin(t * 2.1) * 12, fl = .25 + .75 * Math.abs(Math.sin(t * 11)); shade(bx + 34, by + 44, 9, 5, .22); g.save(); g.translate(bx, by); g.rotate(Math.cos(t * .23) > 0 ? .5 : -.5); g.fillStyle = 'rgba(255,253,240,.95)'; for (const q of [-1, 1]) { g.beginPath(); g.ellipse(q * 4.6 * fl, -1.6, 4.8 * fl, 5.4, q * .5, 0, 6.3); g.ellipse(q * 3.4 * fl, 4, 3.3 * fl, 3.7, -q * .4, 0, 6.3); g.fill(); } g.fillStyle = '#4a4030'; g.fillRect(-.7, -4, 1.4, 9); g.restore();
  const L = g.createLinearGradient(0, 0, W, H); L.addColorStop(0, 'rgba(255,240,180,.20)'); L.addColorStop(.5, 'rgba(255,240,180,0)'); L.addColorStop(1, 'rgba(40,50,10,.18)'); g.fillStyle = L; g.fillRect(0, 0, W, H);
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; return; }
  const d = clamp((now - last) / 1000, .001, .25); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  advance(d); draw(now); requestAnimationFrame(frame);
}
window.HatMeadow = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. done(t, x, y) settles a drop and resolves with {got, find, tell()}: tell is called when the hat is lifted. */
  show(r, done, say) {
    finished = done; const same = round && round.id === r.id; if (same) r.find = round.find; round = r;
    if (!same) {
      ok = false; drop = lifted = wait = null; kept = []; bits = []; due = 0;
      field = new Meadow({ hoppers: r.hoppers, drops: r.drops.map(d => ({ ...d })) }); const back = Math.max(r.drops.length ? r.age : 0, r.end || 0) / TICK, from = r.drops.length ? Math.max(back, r.drops[r.drops.length - 1].t + LIFT + 1) : 0;
      while (field.k < from) field.tick(); field.seen = seen;
      load().then(good => { ok = good; if (!good && say) say('The pictures did not load. Close this and open it again.'); });
    }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
