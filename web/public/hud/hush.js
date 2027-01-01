// The cricket game's view: a low walk-in under the log at dusk (Gathering page, kind "hush").
// Pictures: lsl/Meshes/Gather/hush_film.py. The rules (Creep.tick) are the same as Hush::run in
// web/includes/Hush.php, which decides the catch. Change both.
(function () {
'use strict';
const W = 700, H = 500, TICK = .05, FRAMES = 16;
const GRACE = 12, START = 3, LONG = 14, NEAR = .10, PAST = .55, MOST = 11900, CHIRP = 10;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;

// ── The rules ──
class Creep {
  constructor(c) { this.c = c; this.way = 0; this.nerves = 0; this.moved = 0; this.picked = false; this.k = 0; this.i = 0; this.at = 0; this.end = ''; this.runs = [0]; this.pickAt = -1; }
  get quiet() { return this.i % 2 === 1; }
  get share() { return this.way / this.c.way; }
  get canPick() { return !this.picked && this.c.find !== '' && this.share >= NEAR && this.share <= PAST; }
  tick(on, pick) {
    const c = this.c;
    if (this.at >= c.song[this.i]) { this.at = 0; this.moved = 0; this.i = (this.i + 1) % c.song.length; }
    if (on !== (this.runs.length % 2 === 0)) this.runs.push(0);
    this.runs[this.runs.length - 1]++;
    if (on) {
      this.way++;
      if (this.quiet && this.at >= GRACE) { this.moved++; if (this.moved === START || this.moved === LONG) this.nerves++; }
    }
    if (pick && this.canPick) { this.picked = true; this.pickAt = this.k; this.nerves++; }
    this.at++; this.k++;
    this.end = this.nerves >= c.nerve ? 'gone' : this.way >= c.way ? 'near' : '';
  }
}
if (typeof module !== 'undefined') { module.exports = { Creep }; return; }

// ── Pictures ──
const ART = '/img/gather/hush_', V = '?v=1', bits = {}, takes = {};
const load = name => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = `${ART}${name}.webp${V}`; });
const loadBits = () => bits.all || (bits.all = Promise.all(['cricket', 'front', 'back', 'hand', 'wax', 'herbs'].map(n => load(n).then(i => { bits[n] = i; }))).then(() => {
  const dusk = (i, ...stops) => {                                           // the evening falls on these too
  if (!i) return i;
  const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const q = c.getContext('2d');
  q.drawImage(i, 0, 0); q.globalCompositeOperation = 'source-atop'; const s = q.createLinearGradient(0, 0, 0, c.height);
  stops.forEach((col, n) => s.addColorStop(n / (stops.length - 1), col)); q.fillStyle = s; q.fillRect(0, 0, c.width, c.height); return c; };
  bits.hand = dusk(bits.hand, 'rgba(38,24,30,.30)', 'rgba(26,18,28,.55)', 'rgba(10,9,18,.88)');
  bits.wax = dusk(bits.wax, 'rgba(30,18,26,.18)', 'rgba(18,13,24,.5)');
  for (const n of ['front', 'back', 'cricket']) bits[n] = dusk(bits[n], 'rgba(30,18,26,.14)', 'rgba(18,13,24,.46)');
}));
const loadTake = k => takes[k] || (takes[k] = Promise.all([fetch(`${ART}${k}.json${V}`).then(r => r.json()).catch(() => null), ...Array.from({ length: FRAMES }, (_, i) => load(`${k}_${i}`))])
  .then(([at, ...pics]) => { const ok = !!at && pics.every(Boolean); return { at, pics, soft: ok ? pics.map(soft) : [], ok }; }));
// The next picture lies over this one a little smaller, so its edges fade out
function soft(i) {
  const c = document.createElement('canvas'); c.width = W; c.height = H; const q = c.getContext('2d'); q.drawImage(i, 0, 0, W, H); q.globalCompositeOperation = 'destination-in';
  for (const s of [q.createLinearGradient(0, 0, W, 0), q.createLinearGradient(0, 0, 0, H)]) { s.addColorStop(0, 'transparent'); s.addColorStop(.12, '#000'); s.addColorStop(.88, '#000'); s.addColorStop(1, 'transparent'); q.fillStyle = s; q.fillRect(0, 0, W, H); }
  return c;
}

const cv = document.createElement('canvas'), g = cv.getContext('2d');
cv.className = 'hu-view'; cv.tabIndex = 0; cv.setAttribute('role', 'button'); cv.setAttribute('aria-label', 'Hold to creep closer while the cricket sings. Let go when it stops.');
let round = null, key = '', film = null, creep = null, done = null, say = null, running = false, last = 0, busy = false;
let start = 0, from = 0, due = 0, held = false, wantPick = false, shownWay = 0, hush = 0, fade = 1, over = 0, flinch = 0, pickT = 0, aside = 0, told = false, step = 0, rings = [], lastNerves = 0, sent = false;
const motes = Array.from({ length: 16 }, () => ({ x: Math.random() * W, y: 120 + Math.random() * 300, p: Math.random() * 6.3, s: .5 + Math.random() }));
const clock = () => performance.now() / 1000 - start;

// ── Sound: a real little song, if they want it ──
let ac = null, out = null, rustle = null, soundOn = true;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) return;
  try {
    ac = new (window.AudioContext || window.webkitAudioContext)(); out = ac.createGain(); out.gain.value = .5; out.connect(ac.destination);
    const b = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate), d = b.getChannelData(0); let hold = 0;
    for (let i = 0; i < d.length; i++) { if (Math.random() < .004) hold = Math.random(); hold *= .9985; d[i] = (Math.random() * 2 - 1) * (.15 + hold); }
    const s = ac.createBufferSource(); s.buffer = b; s.loop = true; const f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 2400; f.Q.value = .6; rustle = ac.createGain(); rustle.gain.value = 0;
    s.connect(f); f.connect(rustle); rustle.connect(out); s.start();
  } catch (_) { ac = null; }
}
function chirp(loud) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01, o = ac.createOscillator(), a = ac.createGain(), n = loud > .6 ? 4 : 2; o.type = 'sine'; o.frequency.value = 4450 + creep.c.take * 190; a.gain.value = 0;
  for (let i = 0; i < n; i++) { const u = t + i * .036; a.gain.setValueAtTime(0, u); a.gain.linearRampToValueAtTime(.10 * loud * (.35 + .65 * shownWay), u + .006); a.gain.linearRampToValueAtTime(0, u + .026); }
  o.connect(a); a.connect(out); o.start(t); o.stop(t + n * .036 + .02);
}

// ── The hand: hold to creep, let go to keep still. A press on a find picks it up. ──
function findAt() {
  if (!film || !creep || !creep.c.find) return null;
  const q = shownWay * (FRAMES - 1), i = Math.min(FRAMES - 2, Math.floor(q)), a = film.at[i].f, b = film.at[i + 1].f; if (!a || !b) return null;
  return [mix(a[0], b[0], q - i), mix(a[1], b[1], q - i), mix(a[2], b[2], q - i)];
}
const live = () => creep && !creep.end && film && !busy && round.open && fade <= .25;
cv.addEventListener('pointerdown', e => {
  audio(); if (ac && ac.state === 'suspended') ac.resume();
  if (!live()) return;
  try { cv.setPointerCapture(e.pointerId); } catch (_) {}
  const b = cv.getBoundingClientRect(), y = (e.clientY - b.top) / b.height * H, f = findAt(); let x = (e.clientX - b.left) / b.width * W; if (creep.c.flip) x = W - x;
  if (f && creep.canPick && Math.hypot(x - f[0], y - f[1]) < 62) wantPick = true; else held = true;
});
for (const t of ['pointerup', 'pointercancel', 'blur']) addEventListener(t, () => { held = false; });
cv.addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); if (live()) { audio(); held = true; } } });
cv.addEventListener('keyup', () => { held = false; });
cv.addEventListener('contextmenu', e => e.preventDefault());

function advance(d) {
  fade = Math.max(0, fade - d * 1.6); flinch = Math.max(0, flinch - d * 2.2); if (pickT) pickT += d;
  if (live()) {
    if (!from) { from = clock(); due = 0; }
    due += Math.min(d, .25);
    while (due >= TICK && !creep.end) {
      due -= TICK;
      const was = creep.quiet; creep.tick(held, wantPick); if (creep.picked && !pickT) pickT = .001; wantPick = false;
      const left = creep.c.song[creep.i] - creep.at;
      if (!creep.quiet && creep.at % CHIRP === 1) { const loud = left > CHIRP * 2 ? 1 : left > CHIRP ? .6 : .32; rings.push({ t: 0, loud }); chirp(loud); }
      if (creep.nerves > lastNerves) { lastNerves = creep.nerves; flinch = 1; if (!creep.end && say) say(creep.pickAt === creep.k - 1 ? 'You picked something up. It heard that.' : 'It heard that. Keep still.'); }
      if (was && !creep.quiet && say && creep.share > PAST) say('');
      if (creep.k >= MOST) creep.end = 'left';
    }
  }
  const moving = held && live(); if (moving) step += d * 5.2;
  if (ac && rustle) rustle.gain.setTargetAtTime(moving && soundOn ? .07 : 0, ac.currentTime, .06);
  const way = creep && creep.c.find && !creep.picked && creep.share < PAST; aside += ((way ? 1 : 0) - aside) * (1 - Math.exp(-d * 3));
  if (live() && creep.canPick && !told && !creep.quiet && say) { told = true; say('Something is lying in the leaves. Click it to pick it up.'); }
  hush += ((creep && creep.quiet && !creep.end && round.open ? 1 : 0) - hush) * (1 - Math.exp(-d * 7));
  if (creep) shownWay += (creep.share - shownWay) * (1 - Math.exp(-d * 9));
  rings.forEach(r => { r.t += d * 1.5; }); rings = rings.filter(r => r.t < 1);
  if (creep && creep.end) {
    held = false; over += d;
    if (!sent && over > .75) {
      sent = true;
      if (creep.end === 'left') { key = ''; window.HushLog.show(round, done, say); return; }
      busy = true; done(Math.round(from * 100) / 100, creep.runs.join(','), creep.pickAt).finally(() => { busy = false; window.HushLog.show(round, done, say); });
    }
  }
}

function hands(t) {
  const im = bits.hand; if (!im) return;
  const near = creep.end === 'near' ? ease(clamp(over / .42, 0, 1)) : 0, back = creep.end === 'gone' ? ease(clamp(over / .8, 0, 1)) * 40 : 0, k = .60, w = im.width * k, h = im.height * k, still = 1 - hush;
  for (const s of [-1, 1]) {
    const sway = Math.sin(step + (s > 0 ? 3.14 : 0)), x = W / 2 + s * mix(mix(228, 168, shownWay) + aside * 70, 50, near) + Math.sin(t * .8 + s) * 2 * still;
    const y = mix(mix(366, 312, shownWay), 158, near) + back - Math.max(0, sway) * 15 * (creep.end ? 0 : 1) + Math.sin(t * 1.1 + s * 2) * 2.2 * still;
    g.save(); g.translate(x, y + h * .30); g.scale(-s, 1); g.rotate(mix(.10, .50, near) + sway * .025); g.drawImage(im, -w * .47, -h * .30, w, h); g.restore();
  }
}
function draw(now) {
  const t = now / 1000, sx = cv.width / W, sy = cv.height / H; g.setTransform(sx, 0, 0, sy, 0, 0); g.fillStyle = '#0b0a12'; g.fillRect(0, 0, W, H);
  if (!film || !creep) return;
  const c = creep.c, q = clamp(shownWay, 0, 1) * (FRAMES - 1), i = Math.min(FRAMES - 2, Math.floor(q)), f = q - i, A = film.at[i].c, B = film.at[i + 1].c, r = B[2] / A[2];
  const ppm = A[2] * Math.pow(r, f), cx = mix(A[0], B[0], f), cy = mix(A[1], B[1], f), bob = Math.sin(step * 2) * 1.6;
  g.save(); if (c.flip) { g.translate(W, 0); g.scale(-1, 1); } g.translate(0, bob);
  const pic = (im, k, o) => g.drawImage(im, cx - o[0] * k, cy - o[1] * k, W * k, H * k);
  pic(film.pics[i], Math.pow(r, f) * 1.006, A); g.globalAlpha = ease(f); pic(film.soft[i + 1], Math.pow(r, f - 1) * 1.006, B); g.globalAlpha = 1;

  // The cricket, half under a leaf
  const s = .153 * ppm, jump = creep.end === 'gone' ? clamp(over / .55, 0, 1) : 0, sing = creep.quiet || creep.end ? 0 : Math.sin(t * 90) * .5, L = (im, x = 0, y = 0) => im && g.drawImage(im, cx - s / 2 + x, cy - s * .56 + y, s, s);
  L(bits.back);
  if (jump < 1 && !(creep.end === 'near' && over > .4)) {
    const jx = jump * 420 - flinch * s * .03, jy = -Math.sin(jump * 2.6) * 190 + sing * s / 500; L(bits.cricket, jx, jy);
    const hx = cx + s * .114 + jx, hy = cy - s * .06 + jy, alert = Math.max(hush, flinch);                    // feelers: waving, or pricked up
    g.strokeStyle = 'rgba(38,22,14,.95)'; g.lineCap = 'round'; g.lineWidth = Math.max(.7, s * .004);
    for (const k of [0, 1]) { const a = -1.0 + k * .55 + Math.sin(t * (1.7 + k * .6) + k * 2) * .24 * (1 - hush) - alert * .32, n = s * .28; g.beginPath(); g.moveTo(hx - k * s * .018, hy); g.quadraticCurveTo(hx + Math.cos(a - .5) * n * .6, hy + Math.sin(a - .5) * n * .6, hx + Math.cos(a) * n, hy + Math.sin(a) * n); g.stroke(); }
  }
  L(bits.front, 0, -Math.sin(jump * 3.14) * 16 - flinch * 3);
  for (const o of rings) { const R = s * .11 + o.t * (60 + s * .33) * (.55 + .45 * o.loud), a = (1 - o.t) * .55 * o.loud; g.strokeStyle = `rgba(255,222,160,${a})`; g.lineWidth = 2.2; for (const u of [-.5, 3.64]) { g.beginPath(); g.arc(cx, cy - s * .06, R, u - .62, u + .62); g.stroke(); } }

  const p = findAt(), im = c.find && bits[c.find === 'wax' ? 'wax' : 'herbs'];
  if (p && im && (!creep.picked || pickT < .7)) {
    const k = clamp(pickT / .7, 0, 1), w = (c.find === 'wax' ? .07 : .062) * p[2] * (1 - k * .3), h = w * im.height / im.width, x = p[0], y = p[1] + k * 130; g.globalAlpha = 1 - k; g.drawImage(im, x - w / 2, y - h * .62, w, h);
    if (creep.canPick) { const tw = .35 + .35 * Math.sin(t * 3.2), G = g.createRadialGradient(x, y - h * .1, 0, x, y - h * .1, w * .62); G.addColorStop(0, `rgba(255,236,190,${tw * .5})`); G.addColorStop(1, 'rgba(255,236,190,0)'); g.fillStyle = G; g.fillRect(x - w, y - w, w * 2, w * 2); }
    g.globalAlpha = 1;
  }
  g.restore();

  for (const m of motes) { const a = (.16 + .16 * Math.sin(t * .9 * m.s + m.p)) * (1 - hush * .8); m.p += .0009 * (1 - hush); const x = (m.x + Math.sin(m.p * 9 + m.y) * 30 + W) % W, y = m.y + Math.sin(m.p * 7) * 22; g.fillStyle = `rgba(255,214,150,${a})`; g.beginPath(); g.arc(x, y, 1.3 * m.s, 0, 6.3); g.fill(); }
  hands(t);
  const v = g.createRadialGradient(W / 2, cy, 90 - hush * 30, W / 2, cy, 470 - hush * 120); v.addColorStop(0, 'rgba(6,8,20,0)'); v.addColorStop(1, `rgba(6,8,20,${.5 + hush * .38})`); g.fillStyle = v; g.fillRect(0, 0, W, H);
  if (hush > .01) { g.fillStyle = `rgba(14,22,52,${hush * .26})`; g.fillRect(0, 0, W, H); }
  if (fade > 0) { g.fillStyle = `rgba(8,7,14,${Math.min(1, fade * 1.3)})`; g.fillRect(0, 0, W, H); }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; held = false; if (ac && rustle) rustle.gain.value = 0; return; }
  const d = clamp((now - last) / 1000, .001, .25); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  advance(d); draw(now); requestAnimationFrame(frame);
}
window.HushLog = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. finished(from, moves, pick) sends a cricket and resolves when it is settled; tell(text) is for a short line. */
  show(r, finished, tell) {
    done = finished; say = tell;
    if (!round || round.id !== r.id) start = performance.now() / 1000 - Math.max(r.age, r.end || 0);
    const k = `${r.id}:${r.n}`; round = r;
    if (r.open && (k !== key || (creep && creep.end && sent && !busy))) {
      key = k; const wait = film ? 900 : 0;                                  // let the last one sink in
      setTimeout(() => Promise.all([loadTake(r.cricket.take), loadBits()]).then(([f]) => {
        if (key !== k) return;
        film = f.ok ? f : null; creep = new Creep(r.cricket); from = 0; held = wantPick = sent = told = false; over = pickT = shownWay = lastNerves = flinch = 0; rings = []; fade = 1;
        if (!f.ok) { delete takes[r.cricket.take]; key = ''; if (say) say('The pictures did not load. Close this and open it again.'); }
      }), wait);
    }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
