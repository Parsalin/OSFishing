// The clay game's view: the face of a clay bank and a wire you draw through it (Gathering page, kind "cut").
// Pictures: lsl/Meshes/Gather/clay_film.py. What a cut brings is decided by the server (web/includes/CleanCut.php):
// the page only knows the clay that shows, the soil layers that loosely follow it, the stones and a worm's tail.
(function () {
'use strict';
const W = 700, H = 500, STEP = 25, HALF = 20, SHORT = 150, BIN = 10;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const rough = (x, k) => { const i = Math.floor(x), f = ease(x - i); return mix(hash(i + k * 57), hash(i + 1 + k * 57), f) * 2 - 1; };          // smooth noise, -1 to 1
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = { wall: 'cut_wall', clay: 'cut_clay', s0: 'cut_s0', s1: 'cut_s1', s2: 'cut_s2', worm: 'cut_worm', tail: 'cut_tail', lump: 'cut_lump' };
let ready = null;
const load = () => ready || (ready = Promise.all(Object.entries(FILES).map(([k, n]) => new Promise(ok => { const i = new Image(); i.onload = () => { pic[k] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'The face of a clay bank. Press, and draw a line along the clay from one side to the other.');
// bank: the picture of the bank as it is now; old: as it was before the last cut, fading. line: what is being drawn.
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, line = null, bank = null, old = null, fade = 1, bits = [], falls = [], tug = 0;

// ── Sound: a wire through wet clay, a slap, a scrape ──
let ac = null, bus = null, hiss = null, soundOn = true, pull = null;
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
/** The wire's hiss, louder the faster it is drawn. Null stops it. */
function slide(v) {
  if (!ac || !soundOn || (v === null && !pull)) return;
  if (v === null) { pull.a.gain.setTargetAtTime(0, ac.currentTime, .05); pull.s.stop(ac.currentTime + .4); pull = null; return; }
  if (!pull) { const s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; s.loop = true; b.type = 'bandpass'; b.Q.value = 1.3; a.gain.value = 0; s.connect(b); b.connect(a); a.connect(bus); s.start(); pull = { s, b, a }; }
  pull.b.frequency.setTargetAtTime(520 + Math.min(900, v * 1.6), ac.currentTime, .06); pull.a.gain.setTargetAtTime(Math.min(.34, v / 900), ac.currentTime, .05);
}
const slap = () => { knock(210, 1.1, .16, 1.5, 0, .004); knock(900, .9, .09, .6, .01); tone(94, .22, .4, 0, 62); };
const crumble = () => { for (let i = 0; i < 16; i++) knock(500 + Math.random() * 900, 2, .03, .34, .03 * i + Math.random() * .1); };
const scrape = () => { for (let i = 0; i < 5; i++) knock(2600 + 420 * i, 9, .10, .5, .025 * i, .01); tone(310, .12, .12, 0, 250); };

// ── The bank ──
const at = (y, x) => { const k = clamp(x, 0, W) / STEP, i = Math.min(y.length - 2, Math.floor(k)); return mix(y[i], y[i + 1], k - i); };
function paint(r, seed) {
  const c = document.createElement('canvas'), q = c.getContext('2d'), k = Math.max(1, cv.width / W); c.width = W * k; c.height = H * k; q.scale(k, k); q.drawImage(pic.wall, 0, 0, W, H);
  // Two thin layers of other soil: dark above the clay, pale and gritty below it
  r.layers.forEach((y, n) => {
    for (const [wide, a] of [[24, .11], [16, .15], [8, .20]]) {
      q.beginPath();
      for (let x = -4; x <= W + 4; x += 4) q.lineTo(x, at(y, x) + 3.4 * rough(x / 23, n + 3) - wide / 2 * (1 + .85 * rough(x / 13, n + 9 + wide)));
      for (let x = W + 4; x >= -4; x -= 4) q.lineTo(x, at(y, x) + 3.4 * rough(x / 23, n + 3) + wide / 2 * (1 + .85 * rough(x / 11, n + 31 + wide)));
      q.closePath(); q.fillStyle = n ? `rgba(232,204,150,${a * 1.05})` : `rgba(24,12,6,${a * 1.25})`; q.fill();
    }
    for (let i = 0; i < 330; i++) { const x = hash(i * 3.3 + n * 71) * W, d = .7 + 2.1 * hash(i * 7.7 + n); q.fillStyle = n ? `rgba(${hash(i) < .5 ? '240,216,168' : '176,142,96'},.6)` : 'rgba(18,9,4,.5)'; q.beginPath(); q.ellipse(x, at(y, x) + 3.4 * rough(x / 23, n + 3) + 19 * (hash(i * 9.1 + n) + hash(i * 4.3 + n) - 1), d, d * .75, 0, 0, 6.3); q.fill(); }
  });
  for (const s of r.clay) window_(q, s, seed);
  for (const s of r.stones) stone(q, s);
  return c;
}
/** Where the earth has crumbled away and the clay shows. */
function window_(q, s, seed) {
  const x0 = s.from * STEP, x1 = (s.from + s.y.length - 1) * STEP, a = x0 <= 0 ? -6 : x0 - 9, b = x1 >= W ? W + 6 : x1 + 9, mid = x => { const k = clamp((x - x0) / STEP, 0, s.y.length - 1), i = Math.min(s.y.length - 1, Math.floor(k)); return mix(s.y[i], s.y[Math.min(s.y.length - 1, i + 1)], k - i); };
  const half = x => { const l = a < 0 ? 1 : clamp((x - a) / 20, 0, 1), m = b > W ? 1 : clamp((b - x) / 20, 0, 1); return HALF * Math.sqrt(1 - (1 - l) ** 2) * Math.sqrt(1 - (1 - m) ** 2); };
  const edge = (grow, sh) => { q.beginPath(); for (let x = a; x <= b; x += 3) q.lineTo(x, mid(x) + sh - (half(x) + grow) * (1 + .10 * rough(x / 8, 1 + seed)) - 2 * rough(x / 29, 5)); for (let x = b; x >= a; x -= 3) q.lineTo(x, mid(x) + sh + (half(x) + grow) * (1 + .10 * rough(x / 9, 2 + seed)) + 2 * rough(x / 31, 6)); q.closePath(); };
  edge(3.5, 1); q.fillStyle = 'rgba(28,14,6,.5)'; q.fill();
  q.save(); edge(0, 0); q.clip(); q.drawImage(pic.clay, 0, 0, W, H);
  q.lineJoin = 'round';                                                       // the earth hangs over its upper edge a little; light catches the lower one
  for (const [w, al] of [[17, .13], [10, .18], [4, .26]]) { q.beginPath(); for (let x = a; x <= b; x += 3) q.lineTo(x, mid(x) - half(x) * (1 + .10 * rough(x / 8, 1 + seed)) - 2 * rough(x / 29, 5)); q.strokeStyle = `rgba(30,18,10,${al})`; q.lineWidth = w; q.stroke(); }
  q.beginPath(); for (let x = a; x <= b; x += 3) q.lineTo(x, mid(x) + half(x) * (1 + .10 * rough(x / 9, 2 + seed)) + 2 * rough(x / 31, 6) - 2); q.strokeStyle = 'rgba(255,250,238,.30)'; q.lineWidth = 2.5; q.stroke(); q.restore();
  for (let i = 0; i < (b - a) / 9; i++) { const x = mix(a, b, hash(i * 5.1 + seed + s.from)), up = hash(i * 2.7 + seed) < .5 ? -1 : 1, d = 1.4 + 3.2 * hash(i * 8.3 + s.from); q.fillStyle = hash(i * 4.9) < .5 ? '#5d3d22' : '#7d5733'; q.beginPath(); q.ellipse(x, mid(x) + up * half(x) + 3 * (hash(i * 6.1) - .5), d, d * .7, hash(i) * 3, 0, 6.3); q.fill(); }
}
function stone(q, s, dx = 0, dy = 0, turn = 0) {
  const p = pic['s' + s.id % 3], d = s.r * 2.5; q.save(); q.translate(s.x + dx, s.y + dy);
  if (!dx && !dy) { q.fillStyle = 'rgba(20,10,4,.42)'; q.beginPath(); q.ellipse(3, 4, s.r * 1.1, s.r * 1.02, 0, 0, 6.3); q.fill(); }
  q.rotate((hash(s.x) - .5) * 1.2 + turn); q.drawImage(p, -d / 2, -d / 2, d, d); q.restore();
}

// ── Drawing the wire through ──
const spot = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && round.digs_left > 0 && !act;
cv.addEventListener('pointerdown', e => {
  audio(); if (!playing()) return; const p = spot(e); e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (_) {}
  line = { pts: [[p.x, p.y]], way: 0, x: p.x, y: p.y, v: 0, id: e.pointerId };
});
cv.addEventListener('pointermove', e => {
  if (!line || e.pointerId !== line.id) return;
  for (const q of (e.getCoalescedEvents && e.getCoalescedEvents().length ? e.getCoalescedEvents() : [e])) {
    const p = spot(q), n = line.pts.length, f = line.pts[0];
    if (!line.way) { if (Math.abs(p.x - f[0]) < 6) { line.y = p.y; if (n === 1) f[1] = p.y; continue; } line.way = Math.sign(p.x - f[0]); }
    const l = line.pts[n - 1]; line.v += Math.hypot(p.x - line.x, p.y - line.y) * 6; line.x = p.x; line.y = p.y;
    if ((p.x - l[0]) * line.way >= 4) line.pts.push([p.x, p.y]);                                  // it only goes one way
    else if ((p.x - l[0]) * line.way < -45) say('The wire only pulls one way. Let go when you are done.');
  }
});
const drop = () => { line = null; slide(null); };
cv.addEventListener('pointercancel', drop); cv.addEventListener('lostpointercapture', e => { if (line && line.id === e.pointerId) finish(); }); cv.addEventListener('pointerup', e => { if (line && line.id === e.pointerId) finish(); });
cv.addEventListener('contextmenu', e => e.preventDefault());
function finish() {
  const p = line.pts, far = Math.abs(p[p.length - 1][0] - p[0][0]); drop();
  if (far < SHORT + 5) { if (p.length > 1) say('That is too short to cut anything. Draw right across the bank.'); else say('Press, and draw along the clay before you let go.'); return; }
  const a = act = { t: 0, pts: p }; done(p.map(q => Math.round(q[0]) + ',' + Math.round(q[1])).join(';')).then(r => { if (r) a.r = r; else a.fail = true; }, () => { a.fail = true; });
}
const along = (p, x) => { const w = Math.sign(p[p.length - 1][0] - p[0][0]); let i = 0; while (i < p.length - 2 && (p[i + 1][0] - x) * w < 0) i++; const a = p[i], b = p[i + 1]; return a[1] + (b[1] - a[1]) * clamp((x - a[0]) / (b[0] - a[0] || 1), 0, 1); };

// ── Time ──
function crumbs(x, y, n, clay) { for (let i = 0; i < n; i++) bits.push({ x: x + (Math.random() - .5) * 24, y: y + (Math.random() - .5) * 26, vx: (Math.random() - .5) * 70, vy: -Math.random() * 50, d: 1.2 + Math.random() * 3.6, c: clay ? '#a39a8c' : Math.random() < .5 ? '#5d3d22' : '#86603a', t: 0 }); }
function advance(d) {
  for (const b of bits) { b.t += d; b.vy += 720 * d; b.x += b.vx * d; b.y += b.vy * d; } bits = bits.filter(b => b.y < H + 20 && b.t < 3);
  for (const f of falls) { f.t += d; if (f.t > 0) { f.vy += 760 * d; f.y += f.vy * d; f.turn += f.spin * d; } } falls = falls.filter(f => f.y < H + 90);
  if (line) { line.v *= Math.exp(-d * 9); slide(line.v); } fade = Math.min(1, fade + d / .7); tug = Math.max(0, tug - d * 3);
  const a = act; if (!a) return;
  a.t += d;
  if (a.fail) { act = null; return; }
  if (!a.r) return;
  const n = a.r.news, p = a.pts, w = Math.sign(p[p.length - 1][0] - p[0][0]);
  if (a.go === undefined) {                                                    // what was cut comes away, piece by piece
    a.go = 0; a.slab = n.in.map((c, i) => ({ c, x: p[0][0] + w * i * BIN })); a.slab.forEach(s => { s.y = along(p, s.x); }); a.end = a.slab.length ? a.slab[a.slab.length - 1].x : p[0][0];
    if (n.snag) { scrape(); tug = 1; }
    old = bank; bank = paint(a.r.round, a.r.round.cuts * 13); fade = 0; a.hold = true;
    if (n.why !== 'clean' && n.why !== 'good') crumble();
    a.slab.forEach((s, i) => { if (!s.c && i % 2 === 0) crumbs(s.x, s.y, 3, false); });
    if (n.snag) { const s = round_(a).find(q => q.id === n.snag.id); if (s) falls.push({ stone: s, x: 0, y: 0, vy: -60, t: -.15, turn: 0, spin: 2.4 }); }
    if (n.worm) falls.push({ worm: true, x: a.worm[0], y: a.worm[1], vy: -120, t: -.1, turn: 0, spin: 1.3 });
  }
  a.go += d;
  if (a.r.n && !a.slapped && a.go > .62) { a.slapped = true; slap(); tone(330, .3, .10, .1); tone(440, .45, .10, .22); crumbs(a.slab[a.slab.length >> 1].x, H - 40, 10, true); }
  if (n.worm && !a.sung && a.go > .3) { a.sung = true; tone(523, .16, .09); tone(659, .22, .09, .1); }
  if (a.go > (a.r.n ? 1.35 : 1.0)) { act = null; a.r.tell(); }
}
const round_ = a => a.was.stones;

// ── Drawing ──
function wire(p, wet) {                                                         // the slit it leaves
  g.lineCap = g.lineJoin = 'round';
  for (const [dy, c, w] of [[1.6, 'rgba(255,240,214,.34)', 2.4], [0, `rgba(20,9,3,${wet ? .85 : .7})`, 3.2]]) { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); p.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](q[0], q[1] + dy)); g.stroke(); }
}
function bow(x, y, way) {                                                       // the cutter: its wire is in the bank, we see the bow and the handle
  g.save(); g.translate(x, y); g.rotate(way < 0 ? .5 : -.5 + Math.PI / 2 - .6); g.lineCap = 'round'; g.lineJoin = 'round';
  g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 6 * cv.width / W; g.shadowOffsetY = 4 * cv.width / W;
  const rod = () => { g.beginPath(); g.moveTo(-15, -3); g.lineTo(-15, 16); g.quadraticCurveTo(-15, 30, 0, 34); g.quadraticCurveTo(15, 30, 15, 16); g.lineTo(15, -3); g.stroke(); };
  g.strokeStyle = '#4d4a45'; g.lineWidth = 4.6; rod(); g.shadowColor = 'transparent'; g.strokeStyle = '#a8a39a'; g.lineWidth = 1.5; rod();
  g.strokeStyle = '#ece7da'; g.lineWidth = 1.3; g.beginPath(); g.moveTo(-15, 0); g.lineTo(15, 0); g.stroke();
  const q = g.createLinearGradient(-8, 0, 8, 0); q.addColorStop(0, '#9a6537'); q.addColorStop(.45, '#7a4a25'); q.addColorStop(1, '#43260f'); g.fillStyle = '#b08a3e'; g.fillRect(-5, 33, 10, 7); g.fillStyle = q; g.beginPath(); g.moveTo(-6, 39); g.bezierCurveTo(-10, 58, -6, 74, -9, 92); g.bezierCurveTo(-8, 104, 8, 104, 9, 92); g.bezierCurveTo(6, 74, 10, 58, 6, 39); g.closePath(); g.fill(); g.restore();
}
function slab(a) {                                                              // the clay that was cut: comes out towards us, then drops
  const t = a.go, out = ease(clamp(t / .35, 0, 1)), fall = t > .3 ? 900 * (t - .3) ** 2 : 0, keep = a.r.n;
  let i = 0; while (i < a.slab.length) {
    if (!a.slab[i].c) { i++; continue; } let j = i; while (j + 1 < a.slab.length && a.slab[j + 1].c) j++;
    const S = a.slab.slice(i, j + 1); i = j + 1; if (S.length < 2) continue;
    const lag = keep ? 0 : hash(S[0].x) * 60 * clamp(t * 3, 0, 1), y0 = fall + lag, e = k => Math.sqrt(1 - Math.max(0, 1 - k * 4) ** 2);
    const shape = dy => { g.beginPath(); S.forEach((s, n) => g.lineTo(s.x, s.y + dy - HALF * e(n / (S.length - 1)) * e(1 - n / (S.length - 1)) - 1)); S.slice().reverse().forEach((s, n) => g.lineTo(s.x, s.y + dy + HALF * e(n / (S.length - 1)) * e(1 - n / (S.length - 1)) + 1)); g.closePath(); };
    g.save(); g.translate(W / 2, 250); g.scale(1 + .05 * out, 1 + .05 * out); g.translate(-W / 2, -250); g.globalAlpha = clamp(t * 6, 0, 1);
    shape(y0 + 9 * out); g.fillStyle = '#5f574b'; g.fill(); shape(y0); g.save(); g.clip(); g.translate(0, y0); g.drawImage(pic.clay, 0, 0, W, H); g.fillStyle = 'rgba(255,252,240,.10)'; g.fillRect(0, 0, W, H); g.restore(); g.strokeStyle = 'rgba(255,252,240,.45)'; g.lineWidth = 1.4; shape(y0); g.stroke(); g.restore();
  }
}
function draw(now) {
  const t = now / 1000, k = cv.width / W; g.setTransform(k, 0, 0, k * (cv.height / H) / k, 0, 0); g.fillStyle = '#5a3d25'; g.fillRect(0, 0, W, H); if (!ok || !round || !bank) return;
  const jolt = tug * 4 * Math.sin(t * 60), shown = act && act.go === undefined ? act.was : act && act.r ? act.r.round : round;
  g.save(); g.translate(jolt, 0); if (fade < 1 && old) { g.drawImage(old, 0, 0, W, H); g.globalAlpha = ease(fade); } g.drawImage(bank, 0, 0, W, H); g.globalAlpha = 1;
  if (shown.worm && !(act && act.r && act.r.news.worm)) { const [x, y] = shown.worm, a = .16 * Math.sin(t * 2.1) + .10 * Math.sin(t * 5.3); g.fillStyle = 'rgba(18,8,3,.6)'; g.beginPath(); g.ellipse(x - 11, y + 5, 7, 5.5, 0, 0, 6.3); g.fill(); g.save(); g.translate(x - 11, y + 5); g.rotate(a); g.drawImage(pic.tail, -5, -18, 40, 32.7); g.restore(); }
  if (act && act.go === undefined) wire(act.pts, true); else if (act && act.go < .5) { g.globalAlpha = 1 - act.go * 2; wire(act.pts.filter(q => (q[0] - act.end) * Math.sign(act.pts[act.pts.length - 1][0] - act.pts[0][0]) <= 0), true); g.globalAlpha = 1; }
  if (act && act.go !== undefined) slab(act);
  for (const f of falls) { const y = f.y; if (f.stone) stone(g, f.stone, .01, y, f.turn); else { g.save(); g.translate(f.x, y); g.rotate(f.turn + .3 * Math.sin(t * 16)); g.drawImage(pic.worm, -42, -25, 84, 50); g.restore(); } }
  for (const b of bits) { g.fillStyle = b.c; g.beginPath(); g.ellipse(b.x, b.y, b.d, b.d * .8, b.t * 5, 0, 6.3); g.fill(); }
  if (line) { wire(line.pts.concat(Math.abs(line.x - line.pts[line.pts.length - 1][0]) < 8 ? [[line.x, line.y]] : [])); const e = line.pts[line.pts.length - 1]; bow(e[0], e[1], line.way || 1); }
  g.restore();
  const got = shown.got - (act && act.r && !act.slapped ? act.r.n : 0);          // what has come off so far
  for (let i = 0; i < got; i++) { g.save(); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 8 * k; g.shadowOffsetY = 3 * k; g.drawImage(pic.lump, W - 78 - i * 62, H - 70, 66, 60); g.restore(); }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; drop(); return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; if (ok && !act) bank = paint(round, round.cuts * 13); }
  if (ok) advance(d); draw(now); requestAnimationFrame(frame);
}
window.ClayBank = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); else if (pull) { pull.s.stop(); pull = null; } } return soundOn; },
  /** Show this round. finish(path) settles one cut and resolves with {round, news, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = path => { if (act) { act.was = round; act.worm = round.worm; } return finish(path); }; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { act = line = old = null; bits = []; falls = []; fade = 1; tug = 0; load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); bank = paint(round, round.cuts * 13); }); }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
