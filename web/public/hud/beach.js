// The beach game's view: wet sand from above, the sea at the top (Gathering page, kind "wave").
// Pictures: lsl/Meshes/Gather/beach_film.py. What lies where is decided by the server (web/includes/WaveLeft.php): the page gets the
// trails a wave leaves, what an edge looks like once the sand is brushed off it, and what a thing is once it is lifted.
(function () {
'use strict';
const W = 700, H = 500, CELL = 110, SHORE = 46, FAR = 560, RUB = 120;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = ['sand', 'dug', 'edges', 'things', 'crab', 'foam'];
// The same colours for shells and stones, so a colour never tells.
const TINTS = ['#e9b39c', '#ead9b8', '#c98a68', '#cdb9b4'];
let ready = null, edges = [], things = [];
const sheet = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
function tint(img, col) { const c = sheet(img.width, img.height), x = c.getContext('2d'); x.drawImage(img, 0, 0); x.globalCompositeOperation = 'multiply'; x.fillStyle = col; x.fillRect(0, 0, c.width, c.height); x.globalCompositeOperation = 'destination-in'; x.drawImage(img, 0, 0); return c; }
const load = () => ready || (ready = Promise.all(FILES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + 'beach_' + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; else { edges = TINTS.map(c => tint(pic.edges, c)); things = TINTS.map(c => tint(pic.things, c)); } return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'Wet sand with trails where the water ran around things. Hold and rub over the point of a trail to brush the sand away. Click what you uncovered to lift it.');
const pits = sheet(W, H), px = pits.getContext('2d'), dab = sheet(80, 80), dx = dab.getContext('2d'), bit = sheet(CELL * 2, CELL * 2), bx = bit.getContext('2d');
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, wave = null, rub = null, mouse = null, list = [], dust = [], fly = [], crab = null, wet = 0, glow = 0, foam = null, asked = 0;

// ── Sound: surf, sand, a shell ──
let ac = null, bus = null, hiss = null, soundOn = true, lastRub = 0;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) { if (ac && ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); bus = ac.createGain(); bus.gain.value = .5; bus.connect(ac.destination); hiss = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate); const d = hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch (_) { ac = null; }
}
function noise(f, Q, sec, vol, wait = 0, soft = .002, to = f) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .005 + wait, s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; s.loop = true; b.type = 'bandpass'; b.Q.value = Q; b.frequency.setValueAtTime(f, t); b.frequency.linearRampToValueAtTime(to, t + soft + sec);
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + soft); a.gain.exponentialRampToValueAtTime(.0008, t + soft + sec); s.connect(b); b.connect(a); a.connect(bus); s.start(t, Math.random()); s.stop(t + soft + sec + .05);
}
function tone(f, sec, vol, wait = 0) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01 + wait, o = ac.createOscillator(), a = ac.createGain(); o.frequency.value = f; a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .006); a.gain.exponentialRampToValueAtTime(.0006, t + sec); o.connect(a); a.connect(bus); o.start(t); o.stop(t + sec + .05);
}
const surf = () => { noise(420, .7, 1.7, .55, 0, 1.0, 900); noise(2600, .6, 2.3, .16, .5, .9, 5200); };
const grit = () => { noise(2600 + Math.random() * 1600, .9, .09, .12, 0, .02); };
const clink = () => { tone(2350, .09, .12); tone(3600, .06, .06, .02); tone(1870, .12, .07, .09); };
const thud = () => { noise(190, 1.4, .09, .5); noise(2400, .8, .08, .06); };
const chime = () => { tone(587, .35, .10, .2); tone(880, .5, .10, .32); };
const tick = () => noise(3800 + Math.random() * 900, 5, .012, .05);

// ── The beach ──
const old = () => round && !round.open;
function build(r) { list = r.beach.map(b => ({ ...b, seen: b.bare ? 1 : 0, rub: 0, sent: !!b.bare, on: 0 })); }
function learn(r) { for (const b of r.beach) { const c = list.find(q => q.id === b.id); if (c) Object.assign(c, b); else if (!r.open) list.push({ ...b, seen: 0, rub: 0, sent: false, on: 0 }); } }
/** Where the water's edge is at x, for a wave that reaches `far`. */
const edge = (x, far, t) => far + 15 * Math.sin(x * .0115 + 1.3 + t * .5) + 8 * Math.sin(x * .029 - t * .8) + 3 * Math.sin(x * .071 + t * 1.7);
const reach = t => wave ? wave.far : SHORE + 7 * Math.sin(t * .9) + 4 * Math.sin(t * 1.7);
function dig(x, y, r, v) {
  dx.globalCompositeOperation = 'source-over'; dx.clearRect(0, 0, 80, 80); const k = pic.dug.width / W; dx.drawImage(pic.dug, (x - r) * k, (y - r) * k, r * 2 * k, r * 2 * k, 40 - r, 40 - r, r * 2, r * 2);
  const f = dx.createRadialGradient(40, 40, r * .2, 40, 40, r); f.addColorStop(0, `rgba(0,0,0,${v})`); f.addColorStop(1, 'rgba(0,0,0,0)'); dx.globalCompositeOperation = 'destination-in'; dx.fillStyle = f; dx.fillRect(0, 0, 80, 80); px.drawImage(dab, x - 40, y - 40);
}
function trail(c) {
  const v = c.on * (1 - .9 * Math.min(1, c.rub / RUB)) * (c.bare ? 0 : 1); if (v < .02 || c.up || (old() && c.is === 'whole')) return;
  const n = c.size / 100, L = 46 + 84 * n, sway = (hash(c.look + 4) - .5) * .30, k = .5 + .5 * n; g.lineCap = 'round';
  for (let q = 0; q < (n > .55 ? 3 : n > .3 ? 2 : 1); q++) for (const s of [-1, 1]) {
    const l = L * (1 - .30 * q), a = .52 - .15 * q + .10 * hash(c.look + 3), y0 = c.y - 2 - 9 * q * k, sp = (9 + 9 * n) * (1 - .34 * q), P = e => [c.x + s * (sp * Math.sin(Math.min(1, e * 4) * 1.57) + e * l * Math.sin(a) * (1 - .35 * e)) + e * l * sway + 1.2 * Math.sin(e * 7 + c.look + q), y0 + 7 * k * (1 - Math.min(1, e * 4)) - e * l * Math.cos(a)];
    const E = P(1), N = 16, pt = []; for (let i = 0; i <= N; i++) pt.push(P(i / N));
    for (const [ox, oy, w, col, al] of [[2.6, 2, 10 * k, '52,34,16', .16], [1.4, 1.1, 5 * k, '44,28,12', .26], [-1.2, -.9, 2.4 * k, '255,238,205', .50]]) {
      const f = g.createLinearGradient(pt[0][0], pt[0][1], E[0], E[1]); f.addColorStop(0, `rgba(${col},${(al * v * (1 - .3 * q)).toFixed(3)})`); f.addColorStop(.45, `rgba(${col},${(al * v * .62 * (1 - .3 * q)).toFixed(3)})`); f.addColorStop(1, `rgba(${col},0)`);
      g.fillStyle = f; g.beginPath(); for (const side of [1, -1]) for (let m = 0; m <= N; m++) { const i = side > 0 ? m : N - m, [ax, ay] = pt[Math.max(0, i - 1)], [bx2, by2] = pt[Math.min(N, i + 1)], h = Math.hypot(bx2 - ax, by2 - ay) || 1, r = side * w * .5 * (.35 + .65 * Math.sin(Math.PI * (.15 + .7 * i / N))); g.lineTo(pt[i][0] + ox - (by2 - ay) / h * r, pt[i][1] + oy + (bx2 - ax) / h * r); } g.closePath(); g.fill();
    }
  }
  const r = 7 + 9 * n, f = g.createRadialGradient(c.x - 2, c.y - 2, 1, c.x, c.y, r * 1.5); f.addColorStop(0, `rgba(238,208,160,${.42 * v})`); f.addColorStop(.55, `rgba(160,122,78,${.12 * v})`); f.addColorStop(.8, `rgba(48,32,16,${.30 * v})`); f.addColorStop(1, 'rgba(48,32,16,0)'); g.fillStyle = f; g.beginPath(); g.ellipse(c.x, c.y, r * 1.5, r * 1.2, 0, 0, 6.3); g.fill();
}
const face = c => things[c.look % TINTS.length], look = c => c.is === 'whole' ? 0 : c.is === 'broken' ? 1 + c.look % 2 : 3 + c.look % 2, turn = c => (hash(c.look + 7) - .5) * 2.2;
/** An edge sticking out of the sand: only the rim of it, and only what the server says it looks like. */
function rim(c, v, hot) {
  bx.globalCompositeOperation = 'source-over'; bx.clearRect(0, 0, 220, 220); bx.drawImage(edges[c.look % TINTS.length], c.jag * 220, c.ridge * 220, 220, 220, 0, 0, 220, 220);
  const r = 44 + 48 * v, f = bx.createRadialGradient(110, 16, r * .60, 110, 16, r + 16); f.addColorStop(0, '#000'); f.addColorStop(1, 'rgba(0,0,0,0)'); bx.globalCompositeOperation = 'destination-in'; bx.fillStyle = f; bx.fillRect(0, 0, 220, 220);
  g.save(); g.translate(c.x, c.y); g.rotate(turn(c)); const s = g.createRadialGradient(0, -20, 12, 0, -18, 56); s.addColorStop(0, `rgba(36,22,10,${.62 * v})`); s.addColorStop(1, 'rgba(36,22,10,0)'); g.fillStyle = s; g.fillRect(-60, -76, 120, 120);
  g.globalAlpha = v; g.drawImage(bit, -55, -36, CELL, CELL); if (hot) { g.globalCompositeOperation = 'lighter'; g.globalAlpha = .16; g.drawImage(bit, -55, -36, CELL, CELL); } g.restore();
}
function whole(c, i, x, y, s, a, v = 1) { g.save(); g.globalAlpha *= v; g.translate(x, y); g.rotate(a); g.scale(s, s); g.drawImage(i > 4 ? pic.things : face(c), i * 220, 0, 220, 220, -55, -55, CELL, CELL); g.restore(); }

// ── The hand: rub to brush, click to lift ──
const spot = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && !act && !wave;
const at = (p, d, f) => { let n = null; for (const c of list) { const e = Math.hypot(c.x - p.x, c.y - p.y); if (!c.up && f(c) && e < d) { d = e; n = c; } } return n; };
function brush(p, was) {
  const d = Math.hypot(p.x - was.x, p.y - was.y); if (d < 1) return; const n = Math.ceil(d / 9);
  for (let i = 1; i <= n; i++) dig(mix(was.x, p.x, i / n) + (Math.random() - .5) * 8, mix(was.y, p.y, i / n) + (Math.random() - .5) * 8, 20 + Math.random() * 10, .30);
  if (Math.random() < d / 16) dust.push({ x: p.x, y: p.y, vx: (p.x - was.x) * 5 + (Math.random() - .5) * 60, vy: (p.y - was.y) * 5 + (Math.random() - .5) * 60, t: 0, life: .35 + Math.random() * .3, r: 1 + Math.random() * 1.8 });
  const now = performance.now(); if (now - lastRub > 85) { lastRub = now; grit(); }
  if (crab && crab.is === 'in' && Math.hypot(crab.x - p.x, crab.y - p.y) < 105) { crab.is = 'run'; crab.dir = p.x < crab.x ? 1 : -1; crab.rest = 0; crab.go = .5; }
  for (const c of list) if (!c.up && !c.bare && Math.hypot(c.x - p.x, c.y - 4 - p.y) < 46) { c.rub += d; if (c.rub >= RUB && !c.sent) { c.sent = true; asked++; const wait = round.id; done({ act: 'brush', id: c.id }).then(r => { asked--; if (r && round.id === wait) { learn(r.round); r.tell(); } else if (!r) c.sent = false; }, () => { asked--; c.sent = false; }); } }
}
cv.addEventListener('pointerdown', e => { audio(); const p = mouse = spot(e); if (!playing()) return; e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (_) {} rub = { id: e.pointerId, p, far: 0 }; });
cv.addEventListener('pointermove', e => { const p = spot(e); mouse = p; if (rub && e.pointerId === rub.id && playing()) { rub.far += Math.hypot(p.x - rub.p.x, p.y - rub.p.y); if (rub.far > 9) brush(p, rub.p); rub.p = p; } cv.style.cursor = !playing() ? 'default' : rub ? 'grabbing' : at(p, 44, c => c.bare) ? 'pointer' : 'grab'; });
cv.addEventListener('pointerup', e => {
  if (!rub || e.pointerId !== rub.id) return; const far = rub.far, p = rub.p; rub = null; if (far > 9 || !playing()) return;
  const c = at(p, 46, q => q.bare); if (c) return lift(c); if (at(p, 52, () => true)) say('Hold and rub there, to brush the sand away.');
});
const off = () => { rub = null; }; cv.addEventListener('pointercancel', off); cv.addEventListener('pointerleave', () => { if (!rub) mouse = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function lift(c) { if (asked) return; const a = act = { t: 0, c }; grit(); done({ act: 'lift', id: c.id }).then(r => { if (r) a.r = r; else a.fail = true; }, () => { a.fail = true; }); }
/** The next wave. Nothing changes until it has covered the sand. */
function roll(next) { rub = null; wave = { t: 0, far: SHORE, next, swapped: false }; surf(); }

// ── Time ──
function hole() { for (let i = 0; i < 60; i++) { const x = 70 + Math.random() * (W - 140), y = 150 + Math.random() * 280; if (i > 58 || list.every(c => Math.hypot(c.x - x, c.y - y) > 74)) return { is: 'in', x, y, hx: x, hy: y, up: 0, peek: 1 + Math.random() * 2, dir: 1, go: 0, rest: 0, t: 0 }; } }
function advance(d, t) {
  if (wave) {
    const w = wave; w.t += d;
    if (!w.swapped) { w.far = mix(SHORE, FAR, ease(clamp(w.t / 1.25, 0, 1))); px.clearRect(0, 0, W, w.far - 34); for (const c of list) if (c.y < w.far - 20) c.on = c.seen = 0; if (crab && crab.y < w.far) crab = null; if (w.t > 1.3 && w.next) { w.swapped = true; w.back = w.t; px.clearRect(0, 0, W, H); list = []; crab = null; build(w.next.round); round = w.next.round; wet = 1; } else if (w.t > 1.3 && w.fail) { w.swapped = true; w.back = w.t; } }
    else { w.far = mix(FAR, SHORE, ease(clamp((w.t - w.back) / 2.1, 0, 1))); if (w.t - w.back >= 2.1) { const n = w.next; wave = null; crab = hole(); if (n && n.tell) n.tell(); } }
  }
  wet = Math.max(.35, wet - d * .09); glow = old() && !act ? Math.min(1, glow + d * 1.2) : 0;
  const line = reach(t), rising = wave && !wave.swapped; for (const c of list) { if (rising) continue; if (c.y > line + 26) c.on = Math.min(1, c.on + d * 2.2); if (c.bare && !c.up) c.seen = Math.min(1, c.seen + d * 2.6); }
  for (const b of dust) { b.t += d; b.x += b.vx * d; b.y += b.vy * d; b.vx *= Math.exp(-d * 6); b.vy *= Math.exp(-d * 6); } dust = dust.filter(b => b.t < b.life);
  scuttle(d);
  for (const f of fly) { f.t += d; if (!f.said && f.t > f.when) { f.said = true; f.sound(); } } fly = fly.filter(f => f.t < f.end);
  const a = act; if (!a) return; a.t += d; if (a.fail) { act = null; return; } if (!a.r || a.t < .15) return;
  if (!a.go) {
    const w = a.r.news, c = a.c; a.go = .001; learn(a.r.round); c.up = 1; for (let i = 0; i < 16; i++) { const q = i * .4; dust.push({ x: c.x + 20 * Math.cos(q), y: c.y + 16 * Math.sin(q), vx: 160 * Math.cos(q), vy: 120 * Math.sin(q), t: 0, life: .5 + Math.random() * .3, r: 1.2 + Math.random() * 2 }); } dig(c.x, c.y, 38, .9); dig(c.x, c.y, 30, .9);
    fly.push({ c, i: look(c), x: clamp(c.x, 74, W - 74), y: c.y, t: 0, end: w.why === 'whole' ? 2.0 : 1.7, good: w.why === 'whole', when: w.why === 'whole' ? .25 : 1.35, sound: w.why === 'whole' ? clink : thud, side: c.x < W / 2 ? -1 : 1 });
    if (w.part) fly.push({ c, i: w.part === 'glass' ? 5 : 6, x: c.x + (c.x < W / 2 ? 78 : -78), y: c.y + 12, t: -.55, end: 1.7, good: true, when: 0, sound: chime, side: 1 });
    a.end = w.part ? 2.2 : w.why === 'whole' ? 1.7 : 1.5;
  }
  a.go += d; if (a.go > a.end) { act = null; a.r.tell(); }
}
/** The crab: looks out of its hole, and runs off sideways when you come near. It takes nothing. */
function scuttle(d) {
  const c = crab; if (!c) return; c.t += d;
  if (c.is === 'in') { c.peek -= d; if (c.peek < 0) { c.out = !c.out; c.peek = c.out ? 1.6 + Math.random() * 2.5 : 1 + Math.random() * 2; } c.up += ((c.out ? 1 : 0) - c.up) * (1 - Math.exp(-d * 7)); return; }
  c.up = Math.min(1, c.up + d * 8); if (c.rest > 0) { c.rest -= d; return; } c.go -= d; c.x += c.dir * 235 * d; c.y += 22 * Math.sin(c.t * 3) * d; c.step = (c.step || 0) + d; if (c.step > .07) { c.step = 0; tick(); }
  if (c.go < 0) { c.go = .25 + Math.random() * .5; c.rest = .10 + Math.random() * .22; } if (c.x < -50 || c.x > W + 50) c.is = 'gone';
}

// ── Drawing ──
function drawCrab() {
  const c = crab; if (!c) return; g.fillStyle = 'rgba(30,18,8,.72)'; g.beginPath(); g.ellipse(c.hx, c.hy, 13, 9, 0, 0, 6.3); g.fill(); g.fillStyle = 'rgba(244,214,168,.30)'; for (let i = 0; i < 9; i++) { const a = i * 2.4; g.beginPath(); g.arc(c.hx + (17 + 5 * hash(i)) * Math.cos(a), c.hy + 2 + (12 + 5 * hash(i + 9)) * Math.sin(a), 2 + 1.5 * hash(i + 3), 0, 6.3); g.fill(); }
  if (c.is === 'gone') return;
  if (c.is === 'in') { if (c.up < .03) return; g.save(); g.beginPath(); g.ellipse(c.hx, c.hy, 13, 9, 0, 0, 6.3); g.rect(c.hx - 30, c.hy - 40, 60, 40); g.clip(); g.drawImage(pic.crab, c.hx - 27, c.hy - 24 + 20 * (1 - c.up), 54, 54); g.restore(); return; }
  g.save(); g.translate(c.x, c.y); g.fillStyle = 'rgba(30,18,8,.28)'; g.beginPath(); g.ellipse(4, 12, 24, 10, 0, 0, 6.3); g.fill(); g.lineCap = 'round'; g.lineJoin = 'round';
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) { const p = c.rest > 0 ? 0 : Math.sin(c.t * 34 + i * 1.7 + (s > 0 ? 2 : 0)), y = 3 + i * 4.2; for (const [w, col] of [[3.6, '#6b2a10'], [2.2, '#c8703a']]) { g.strokeStyle = col; g.lineWidth = w; g.beginPath(); g.moveTo(s * 10, y); g.lineTo(s * (19 + 2 * p), y - 4 + i * 2.2); g.lineTo(s * (26 + 4 * p), y + 3 + i * 3); g.stroke(); } }
  g.drawImage(pic.crab, -30, -30, 60, 60); g.restore();
}
function water(t) {
  const far = reach(t), deep = wave ? .80 : .66, line = []; for (let x = -10; x <= W + 10; x += 10) line.push([x, edge(x, far, t)]);
  const shape = o => { g.beginPath(); g.moveTo(-10, -10); for (const [x, y] of line) g.lineTo(x, y + o); g.lineTo(W + 10, -10); g.closePath(); };
  g.save(); g.globalAlpha = .22; g.fillStyle = '#2b1a0a'; shape(7); g.fill(); g.restore();
  g.save(); shape(0); g.clip(); const f = g.createLinearGradient(0, far - 420, 0, far + 20); f.addColorStop(0, `rgba(38,104,120,${deep + .12})`); f.addColorStop(.6, `rgba(70,142,146,${deep})`); f.addColorStop(.93, `rgba(150,192,178,${deep * .72})`); f.addColorStop(1, 'rgba(222,232,214,.35)'); g.fillStyle = f; g.fillRect(-10, -10, W + 20, far + 40);
  foam = foam || g.createPattern(pic.foam, 'repeat'); const pull = wave ? far * .82 : 10 * Math.sin(t * .7);
  for (const [al, k, sh] of [[.50, 1.1, 0], [.28, 1.9, 90]]) { g.save(); g.globalAlpha = al; g.translate(8 * Math.sin(t * .6 + sh), pull + sh); g.scale(k, k * .8); g.fillStyle = foam; g.fillRect(-60, (-pull - sh - 20) / (k * .8), (W + 120) / k, (far + 70) / (k * .8)); g.restore(); }
  g.restore();
  g.lineJoin = 'round'; for (const [o, w, al] of [[-9, 20, .22], [-4, 10, .42], [0, 4.5, .85]]) { g.strokeStyle = `rgba(255,255,250,${al})`; g.lineWidth = w; g.beginPath(); line.forEach(([x, y], i) => i ? g.lineTo(x, y + o) : g.moveTo(x, y + o)); g.stroke(); }
  g.fillStyle = 'rgba(255,255,252,.75)'; for (let i = 0; i < 90; i++) { const x = hash(i) * W, r = 1 + 3.4 * hash(i + 200) ** 2; g.beginPath(); g.arc(x, edge(x, far, t) - 1 - 20 * hash(i + 100) ** 2 + 2 * Math.sin(t * 2 + i), r, 0, 6.3); g.fill(); }
}
function draw(now) {
  const t = now / 1000, k = cv.width / W; g.setTransform(k, 0, 0, k, 0, 0); g.globalAlpha = 1; g.fillStyle = '#8f7049'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  g.drawImage(pic.sand, 0, 0, W, H); const s = g.createLinearGradient(0, 0, 0, H); s.addColorStop(0, `rgba(52,34,18,${.10 + .28 * wet})`); s.addColorStop(1, `rgba(52,34,18,${.26 * wet})`); g.fillStyle = s; g.fillRect(0, 0, W, H); g.fillStyle = `rgba(190,214,222,${.10 * wet})`; g.fillRect(0, 0, W, H);
  for (const c of list) trail(c); g.drawImage(pits, 0, 0); drawCrab();
  const hot = playing() && mouse && !rub ? at(mouse, 46, c => c.bare) : null;
  for (const c of list) {
    if (c.up) continue;
    if (glow && c.is === 'whole') { const f = g.createRadialGradient(c.x, c.y, 8, c.x, c.y, 74); f.addColorStop(0, `rgba(255,232,160,${.62 * glow})`); f.addColorStop(1, 'rgba(255,232,160,0)'); g.fillStyle = f; g.fillRect(c.x - 76, c.y - 76, 152, 152); whole(c, 0, c.x, c.y, .82, turn(c), glow * .95); continue; }
    if (c.seen > .01) { g.save(); g.globalAlpha = 1 - .35 * glow; rim(c, ease(c.seen), c === hot); g.restore(); }
  }
  for (const b of dust) { g.globalAlpha = .8 * (1 - b.t / b.life); g.fillStyle = b.r > 2 ? '#c9a574' : '#5d4226'; g.beginPath(); g.arc(b.x, b.y, b.r, 0, 6.3); g.fill(); } g.globalAlpha = 1;
  water(t);
  for (const f of fly) { if (f.t < 0) continue; const u = f.t, up = ease(clamp(u / .45, 0, 1)), a0 = turn(f.c);
    if (f.good) { const out = clamp((u - f.end + .45) / .45, 0, 1), y = clamp(f.y - 34 * up, 90, 430) + 330 * out * out, sh = 10 + 22 * up; g.save(); g.globalAlpha = .28 * (1 - out); g.fillStyle = '#20140a'; g.beginPath(); g.ellipse(f.x + sh * .5, y + sh + 12, 44 * (1 + .2 * up), 30, 0, 0, 6.3); g.fill(); g.restore(); const q = g.createRadialGradient(f.x, y, 14, f.x, y, 96); q.addColorStop(0, `rgba(255,240,190,${.5 * up * (1 - out)})`); q.addColorStop(1, 'rgba(255,240,190,0)'); g.fillStyle = q; g.fillRect(f.x - 98, y - 98, 196, 196); whole(f.c, f.i, f.x, y, (f.i > 4 ? .72 : 1) * (1 + .45 * up), a0 * (1 - up)); }
    else { const fl = clamp((u - .8) / .6, 0, 1), x = f.x + f.side * 250 * fl, y = f.y - 26 * up - 150 * Math.sin(fl * Math.PI * .8) + 60 * fl; whole(f.c, f.i, x, y, 1 + .32 * up - .5 * fl, a0 * (1 - up) + f.side * 7 * fl, 1 - clamp((u - 1.35) / .3, 0, 1)); } }
  const v = g.createRadialGradient(W / 2, H / 2, 250, W / 2, H / 2, 500); v.addColorStop(0, 'rgba(24,14,4,0)'); v.addColorStop(1, 'rgba(24,14,4,.42)'); g.fillStyle = v; g.fillRect(0, 0, W, H);
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; off(); return; }
  const d = clamp((now - last) / 1000, .001, .04); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok) advance(d, now / 1000); draw(now); requestAnimationFrame(frame);
}
window.BeachSand = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Another wave (the page's button). */
  wave() { if (!playing() || asked || !round.waves) return; audio(); roll(null); const w = wave; done({ act: 'wave' }).then(r => { if (r) w.next = r; else w.fail = true; }, () => { w.fail = true; }); },
  /** Show this round. finish({act, id}) settles one thing and resolves with {round, news, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id;
    if (!same) { round = r; act = wave = rub = crab = null; list = []; dust = []; fly = []; glow = 0; wet = .5; asked = 0; px.clearRect(0, 0, W, H); load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); if (round === r && !wave) { audio(); roll({ round: r }); } }); }
    else if (!wave) { round = r; if (ok) learn(r); }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
