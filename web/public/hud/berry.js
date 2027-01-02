// The berry game's view: a bush from the front, a basket in the grass below it (Gathering page, kind "shake").
// Pictures: lsl/Meshes/Gather/berry_film.py. Which bunches are ripe and where they land is decided by the server (web/includes/BerryShake.php):
// the page gets what can be seen (colour, how heavily they swing, the leaf below, the lean of the branch), and the rest once a branch is shaken.
(function () {
'use strict';
const W = 700, H = 500, FLOOR = 448, FOOT = 474, MOUTH = FOOT - 72, LEFT = 50, RIGHT = 650, GRAV = 1150, BIG = 1.16;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = ['bush', 'grass', 'fruit', 'basket', 'bird', 'leaf'];
let ready = null;
const load = () => ready || (ready = Promise.all(FILES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + 'berry_' + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A berry bush with a basket below it. Move over the bunches to see how they swing. Drag the basket to where the berries will land, then click a bunch to shake its branch.');
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, drag = null, press = null, mouse = null, bush = [], falls = [], lying = [], bits = [], bird = null, basket = 350, goal = 350, fill = 0, glow = 0, jolt = 0;

// ── Sound: leaves, berries in a basket, berries in the grass ──
let ac = null, bus = null, hiss = null, soundOn = true;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) { if (ac && ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); bus = ac.createGain(); bus.gain.value = .5; bus.connect(ac.destination); hiss = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch (_) { ac = null; }
}
function knock(f, Q, sec, vol, wait = 0, soft = .002) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .005 + wait, s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; s.loop = true; b.type = 'bandpass'; b.frequency.value = f; b.Q.value = Q;
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + soft); a.gain.exponentialRampToValueAtTime(.0008, t + soft + sec); s.connect(b); b.connect(a); a.connect(bus); s.start(t, Math.random() * .5); s.stop(t + soft + sec + .05);
}
function tone(f, sec, vol, wait = 0) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01 + wait, o = ac.createOscillator(), a = ac.createGain(); o.frequency.value = f; a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .008); a.gain.exponentialRampToValueAtTime(.0006, t + sec); o.connect(a); a.connect(bus); o.start(t); o.stop(t + sec + .05);
}
const leaves = v => { for (let i = 0; i < 5; i++) knock(2400 + Math.random() * 2800, 1.1, .06 + Math.random() * .07, v * (.10 + Math.random() * .14), i * .05 + Math.random() * .03, .015); };
const inBasket = () => { knock(520 + Math.random() * 420, 3, .05, .55); knock(1700 + Math.random() * 900, 4, .025, .22); };
const inGrass = () => { knock(260 + Math.random() * 160, 1.6, .05, .30); knock(3400, 1, .04, .06); };
const chime = () => { tone(440, .35, .10, .25); tone(660, .5, .10, .37); };
const peep = () => { if (!ac || !soundOn) return; for (let i = 0; i < 3; i++) { const t = ac.currentTime + .01 + i * .11, o = ac.createOscillator(), a = ac.createGain(); o.frequency.setValueAtTime(3100 + 500 * Math.random(), t); o.frequency.exponentialRampToValueAtTime(4300 - 700 * i, t + .06); a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(.022, t + .012); a.gain.exponentialRampToValueAtTime(.0004, t + .08); o.connect(a); a.connect(bus); o.start(t); o.stop(t + .1); } };

// ── The bush ──
function build(r) { bush = r.bush.map(c => ({ ...c, a: 0, v: 0, sh: 0, dip: 0, dv: 0, near: false, hue: clamp(c.red / 80 - .06, 0, 1) })); fill = r.got; basket = goal = r.basket; }
function learn(r) { for (const p of r.bush) { const c = bush.find(q => q.id === p.id); if (c) Object.assign(c, { shaken: p.shaken, ripe: p.ripe }); } }
const bare = c => c.shaken && c.ripe;
function leaf(x, y, a, len, flip, v, row = 0) { const k = len / 197; g.save(); g.translate(x, y); g.rotate(a); g.scale(k, k * flip); if (v < 1) g.filter = `brightness(${v})`; g.drawImage(pic.leaf, 0, row * 136, 224, 136, -16, -68, 224, 136); g.restore(); }
/** The twig a bunch hangs from: it points the way the branch leans, or straight down. */
function twig(c) {
  const r = k => hash(c.look + k), d = c.a * 20, s = c.lean || (r(1) < .5 ? -1 : 1);
  return c.lean ? [[c.x - s * 98, c.y - 20 - 16 * r(2)], [c.x - s * 58 + d * .4, c.y - 42], [c.x + d, c.y]] : [[c.x + (r(1) - .5) * 30, c.y - 86], [c.x + (r(3) - .5) * 16 + d * .4, c.y - 42], [c.x + d, c.y]];
}
const along = (q, t) => [0, 1].map(i => (1 - t) * (1 - t) * q[0][i] + 2 * t * (1 - t) * q[1][i] + t * t * q[2][i]);
function branch(c, t) {
  const q = twig(c), r = k => hash(c.look + k); g.lineCap = 'round';
  for (const [w, col] of [[6.5, 'rgba(8,8,4,.55)'], [4.6, '#3a2a1c'], [2, 'rgba(150,118,86,.75)']]) { g.strokeStyle = col; g.lineWidth = w; g.beginPath(); g.moveTo(...q[0]); g.quadraticCurveTo(...q[1], ...q[2]); g.stroke(); }
  for (let i = 0; i < 6; i++) { const e = .06 + i * .165, [x, y] = along(q, e), [x2, y2] = along(q, e + .03), dir = Math.atan2(y2 - y, x2 - x), side = i % 2 ? 1 : -1; leaf(x, y, dir + side * (.75 + .5 * r(i + 10)) + c.a * .5 + .025 * Math.sin(t * 1.3 + i + c.look), 34 + 15 * r(i + 20), 1, .62 + .26 * r(i + 30)); }
}
/** The big leaf below a bunch: it tips the way it will send the berries, and a longer one sends them further. */
function slide(c) { const s = Math.sign(c.tip), L = 62 + (Math.abs(c.tip) - 44) * 1.15, a = .40 + .14 * hash(c.look + 5) + c.dip; return { s, L, a, x: c.x - s * L * .42, y: c.y + c.leaf - L * .17 }; }
function bigLeaf(c) {
  if (!c.tip) return; const q = slide(c); g.strokeStyle = '#33261a'; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.moveTo(q.x - q.s * 52, q.y + 20); g.quadraticCurveTo(q.x - q.s * 22, q.y - 10, q.x, q.y); g.stroke();
  g.save(); g.translate(q.x, q.y); g.scale(q.s, 1); g.globalAlpha *= .5; leaf(5, 11, q.a, q.L, .8, .02); g.globalAlpha *= 2; leaf(0, 0, q.a, q.L, .8, 1.15, 0); g.restore();
}
function bunch(c, t) {
  const q = twig(c)[2], n = c.look % 3, a = c.a + .018 * Math.sin(t * 1.1 + c.look); g.save(); g.translate(q[0], q[1]); g.rotate(a);
  if (bare(c)) { g.strokeStyle = '#6f7a35'; g.lineWidth = 1.5; g.lineCap = 'round'; g.beginPath(); g.moveTo(0, -3); g.lineTo(1, 30); for (const [x, y] of [[-7, 14], [7, 19], [-6, 26]]) { g.moveTo(0, y - 6); g.lineTo(x, y); } g.stroke(); g.restore(); return; }
  g.scale(BIG, BIG); const al = g.globalAlpha; g.drawImage(pic.fruit, n * 120, 160, 120, 160, -24, -8, 48, 64); g.globalAlpha = al * c.hue; g.drawImage(pic.fruit, n * 120, 0, 120, 160, -24, -8, 48, 64); g.restore();
}
function berry(x, y, r, red) { g.drawImage(pic.fruit, 360, 160, 45, 45, x - r, y - r, r * 2, r * 2); const al = g.globalAlpha; g.globalAlpha = al * red; g.drawImage(pic.fruit, 360, 0, 45, 45, x - r, y - r, r * 2, r * 2); g.globalAlpha = al; }

// ── The pointer: over the bush it stirs, on the grass it moves the basket, a click shakes ──
const spot = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && round.digs_left > 0 && !act;
const low = p => p.y > 385 || (Math.abs(p.x - basket) < 58 && p.y > FOOT - 150);
const under = p => { let n = null, d = 50; for (const c of bush) { const e = Math.hypot(c.x - p.x, c.y + 28 - p.y); if (e < d) { d = e; n = c; } } return n; };
function stir(p, from) {
  for (const c of bush) { const near = Math.hypot(c.x - p.x, c.y + 24 - p.y) < 52; if (near && !c.near && !bare(c)) { const s = Math.sign(p.x - (from ? from.x : p.x)) || (p.x < c.x ? 1 : -1); c.v += s * (.5 + 4.6 * Math.pow(c.swing / 100, 1.35)); leaves(.20); } c.near = near; }
}
cv.addEventListener('pointerdown', e => { audio(); const p = mouse = spot(e); if (!playing()) return; e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (_) {} if (low(p) && !(under(p) && p.y < 340)) { drag = { id: e.pointerId, off: Math.abs(p.x - basket) < 60 ? basket - p.x : 0 }; goal = clamp(p.x + drag.off, LEFT, RIGHT); } else press = { id: e.pointerId, c: under(p), from: p }; });
cv.addEventListener('pointermove', e => { const p = spot(e), was = mouse; mouse = p; if (drag && e.pointerId === drag.id) goal = clamp(p.x + drag.off, LEFT, RIGHT); else if (ok && round && round.open) stir(p, was); if (press && Math.hypot(p.x - press.from.x, p.y - press.from.y) > 16) press.c = null; cv.style.cursor = !playing() ? 'default' : drag ? 'grabbing' : under(p) && !under(p).shaken && p.y < 385 ? 'pointer' : low(p) ? 'grab' : 'default'; });
cv.addEventListener('pointerup', e => { if (drag && e.pointerId === drag.id) drag = null; if (!press || e.pointerId !== press.id) return; const c = press.c; press = null; if (!c || !playing()) return; if (c.shaken) return say('You have shaken that one already.'); go(c); });
const off = () => { drag = press = null; }; cv.addEventListener('pointercancel', off); cv.addEventListener('pointerleave', () => { if (!drag) mouse = null; for (const c of bush) c.near = false; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function go(c) {
  basket = goal = Math.round(clamp(goal, LEFT, RIGHT)); drag = null; const a = act = { t: 0, go: 0, c }; leaves(1); c.sh = 1;
  done({ branch: c.id, x: basket }).then(r => { if (r) { a.r = r; a.news = r.news; } else a.fail = true; }, () => { a.fail = true; });
}
/** One berry's way down: to the leaf, off its end, and to where it lands. */
function drop(c, i, n, land, caught) {
  const r = k => hash(c.look * 1.7 + i * 13 + k), x0 = c.x + (r(1) - .5) * 24, y0 = c.y + 12 + 42 * i / n, x3 = caught ? clamp(land + (r(2) - .5) * 30, basket - 34, basket + 34) : land + (r(2) - .5) * 46, y3 = caught ? MOUTH + (r(3) - .5) * 8 : FLOOR + 4 + 16 * r(3);
  const f = { i, wait: .05 + .30 * r(4), t: 0, r: 7.4 + 1.6 * r(5), hue: c.hue, x: x0, y: y0, caught, x3, y3, c, hit: false, roll: 0 }, q = c.tip ? slide(c) : null;
  if (q) { const y1 = Math.max(y0 + 6, c.y + c.leaf - 6), x1 = x0 + c.lean * 8; f.a = { x: x0, y: y0, x1, y1, T: Math.sqrt(2 * (y1 - y0) / GRAV) }; const x2 = q.x + q.s * q.L * .92 * Math.cos(q.a), y2 = q.y + q.L * .92 * Math.sin(q.a); f.s = { x2, y2, T: .10 + .05 * r(6) }; f.b = { x: x2, y: y2, vy: 20 }; }
  else f.b = { x: x0, y: y0, vy: 0 };
  f.b.T = (-f.b.vy + Math.sqrt(f.b.vy * f.b.vy + 2 * GRAV * (y3 - f.b.y))) / GRAV; falls.push(f);
}

// ── Time ──
function advance(d, t) {
  for (const c of bush) {
    if (c.sh > 0) { c.sh = Math.max(0, c.sh - d * 1.7); c.v += Math.sin(t * 46 + c.look) * 62 * c.sh * d; c.a += .12 * Math.sin(t * 44) * c.sh * d * 6; }
    c.v += (-46 * c.a - (1.5 + 2.2 * (1 - c.swing / 100)) * c.v) * d; c.a = clamp(c.a + c.v * d, -.9, .9); c.dv += (-240 * c.dip - 13 * c.dv) * d; c.dip += c.dv * d;
  }
  basket += (goal - basket) * (1 - Math.exp(-d * (drag ? 30 : 12))); jolt = Math.max(0, jolt - d * 5); glow = round.open ? 0 : Math.min(1, glow + d * 1.2);
  for (const b of bits) { b.t += d; b.x += (b.vx + 34 * Math.sin(b.t * 3.4 + b.k)) * d; b.y += (46 + b.vy) * d; b.vx *= Math.exp(-d); b.a += b.w * Math.cos(b.t * 3 + b.k) * d; } bits = bits.filter(b => b.t < b.life);
  for (const f of falls) {
    if (f.wait > 0) { f.wait -= d; continue; } f.t += d; let u = f.t;
    if (f.a) { if (u < f.a.T) { f.x = mix(f.a.x, f.a.x1, u / f.a.T); f.y = f.a.y + .5 * GRAV * u * u; continue; } if (!f.hit) { f.hit = true; f.c.dv += 1.1; knock(1900 + Math.random() * 700, 1.4, .03, .12); } u -= f.a.T; if (u < f.s.T) { const e = u / f.s.T; f.x = mix(f.a.x1, f.s.x2, e); f.y = mix(f.a.y1, f.s.y2, e) - 9 * Math.sin(e * Math.PI); continue; } u -= f.s.T; }
    const e = Math.min(1, u / f.b.T); f.x = mix(f.b.x, f.x3, e); f.y = f.b.y + f.b.vy * Math.min(u, f.b.T) + .5 * GRAV * Math.min(u, f.b.T) ** 2;
    if (e >= 1) { f.end = true; if (f.caught) { inBasket(); jolt = 1; } else { inGrass(); lying.push({ x: f.x3, y: f.y3, vx: (Math.random() - .5) * 90 + Math.sign(f.x3 - f.b.x) * 30, r: f.r, hue: f.hue, hop: 0, vy: -70 - Math.random() * 60 }); } }
  }
  falls = falls.filter(f => !f.end);
  for (const b of lying) { b.vy += 700 * d; b.hop = Math.min(0, b.hop + b.vy * d); if (b.hop === 0) { b.vy = b.vy > 60 ? -b.vy * .3 : 0; b.vx *= Math.exp(-d * 5); } b.x = clamp(b.x + b.vx * d, 12, W - 12); }
  fly(d);
  const a = act; if (!a) return; a.t += d; if (a.fail) { act = null; return; } if (!a.r || a.t < .42) return;
  if (!a.go) {
    const w = a.news; for (let i = 0, n = w.why === 'green' ? 8 : 3; i < n; i++) bits.push({ x: a.c.x + (Math.random() - .5) * 90, y: a.c.y - 10 + Math.random() * 50, vx: (Math.random() - .5) * 60, vy: 20 + Math.random() * 40, a: Math.random() * 6, w: 2 + Math.random() * 3, s: 20 + Math.random() * 16, t: 0, k: i * 1.7, life: 3 + Math.random() * 1.5 });
    learn(a.r.round); if (w.why !== 'green') for (let i = 0; i < 9; i++) drop(a.c, i, 9, w.land, w.why === 'catch');
    a.end = w.why === 'green' ? .9 : Math.max(...falls.filter(f => f.c === a.c).map(f => Math.max(0, f.wait) + (f.a ? f.a.T + f.s.T : 0) + f.b.T)) + .15;
  }
  a.go += d; if (a.go > a.end) { if (a.news.why === 'catch') fill++; if (a.news.herbs) chime(); act = null; a.r.tell(); }
}
/** A small bird comes for what was missed. It takes nothing that was caught. */
function fly(d) {
  const b = bird, still = lying.filter(q => q.hop === 0 && Math.abs(q.vx) < 12);
  if (!b) { if (still.length && !act) { const s = still[0].x < W / 2 ? -1 : 1; bird = { x: s < 0 ? -50 : W + 50, dir: -s, side: s, h: 0, hop: 0, rest: .7, peck: 0, n: 0 }; } return; }
  if (b.peck > 0) { const was = b.peck; b.peck = Math.max(0, b.peck - d * 3.4); if (was > .5 && b.peck <= .5) { const i = lying.indexOf(b.at); if (i >= 0) lying.splice(i, 1); knock(2600, 6, .015, .12); if (++b.n === 2) peep(); } if (!b.peck) b.rest = .10 + Math.random() * .22; return; }
  if (b.hop > 0) { b.hop = Math.max(0, b.hop - d * 4.2); const e = 1 - b.hop; b.x = mix(b.x0, b.x1, e); b.h = b.lift * Math.sin(e * Math.PI); if (!b.hop) { b.h = 0; b.rest = .06 + Math.random() * .12; } return; }
  if ((b.rest -= d) > 0) return;
  const at = still.slice().sort((p, q) => Math.abs(p.x - b.x) - Math.abs(q.x - b.x))[0]; let to;
  if (at) { const gap = at.x - b.x; if (Math.abs(gap) > 26 && Math.abs(gap) < 50 && Math.sign(gap) === b.dir) { b.peck = 1; b.at = at; return; } to = at.x - 38 * (Math.abs(gap) < 30 ? b.dir : Math.sign(gap)); if (Math.abs(to - b.x) < 5) { b.dir = Math.sign(gap); b.peck = 1; b.at = at; return; } } else to = b.side < 0 ? -70 : W + 70;
  if (!at && (b.x < -48 || b.x > W + 48) && b.n) { bird = null; return; }
  const go_ = clamp(to - b.x, -40, 40); b.dir = at && Math.abs(at.x - b.x) < 60 ? Math.sign(at.x - b.x) : Math.sign(go_); b.x0 = b.x; b.x1 = b.x + go_; b.hop = 1; b.lift = 7 + Math.abs(go_) * .22;
}

// ── Drawing ──
function drawBird(t) {
  const b = bird; if (!b) return; const p = b.peck ? Math.sin(Math.PI * clamp(b.peck, 0, 1)) : 0, k = .80, y = FLOOR + 14 - b.h, tilt = .98 * p - (b.hop ? .16 * Math.cos((1 - b.hop) * Math.PI) : 0) + (b.peck || b.hop ? 0 : .05 * Math.sin(t * 2.3));
  g.save(); g.translate(b.x, y); g.globalAlpha = .35; g.fillStyle = '#0a0d04'; g.beginPath(); g.ellipse(0, b.h + 2, 28, 5, 0, 0, 6.3); g.fill(); g.globalAlpha = 1; g.scale(b.dir * k, k);
  g.strokeStyle = '#5b3a26'; g.lineWidth = 2; g.lineCap = 'round'; const up = b.h > 2 ? 5 : 0; for (const x of [-3, 5]) { g.beginPath(); g.moveTo(x - 1, -18); g.lineTo(x - 4 - up, -9 + up * .4); g.lineTo(x - up, -up * .4); g.moveTo(x - up - 4, 1 - up * .4); g.lineTo(x - up + 6, 1 - up * .4); g.stroke(); }
  g.translate(0, -22); g.rotate(tilt); g.drawImage(pic.bird, -62, -56, 120, 80); g.restore();
}
function drawBasket() { const n = clamp(fill, 0, 3), y = FOOT - 150 + 2 * Math.sin(jolt * 9) * jolt; g.save(); g.globalAlpha = .45; g.fillStyle = '#080a03'; g.beginPath(); g.ellipse(basket + 8, FOOT - 1, 56, 9, 0, 0, 6.3); g.fill(); g.restore(); g.drawImage(pic.basket, n * 248, 0, 248, 320, basket - 62, y, 124, 160); }
function draw(now) {
  const t = now / 1000, k = cv.width / W; g.setTransform(k, 0, 0, k, 0, 0); g.globalAlpha = 1; g.fillStyle = '#141c0c'; g.fillRect(0, 0, W, H); if (!ok || !round || !bush.length) return;
  g.drawImage(pic.bush, 0, 0, W, H); const fade = c => round.open || (c.ripe && !c.shaken) ? 1 : 1 - .45 * glow, hot = playing() && mouse && mouse.y < 385 && !drag ? under(mouse) : null;
  for (const c of bush) { g.globalAlpha = fade(c); bigLeaf(c); } for (const c of bush) { g.globalAlpha = fade(c); branch(c, t); } g.globalAlpha = 1;
  if (glow) for (const c of bush) if (c.ripe && !c.shaken) { const f = g.createRadialGradient(c.x, c.y + 28, 8, c.x, c.y + 28, 66); f.addColorStop(0, `rgba(255,228,150,${.5 * glow})`); f.addColorStop(1, 'rgba(255,228,150,0)'); g.fillStyle = f; g.fillRect(c.x - 70, c.y - 42, 140, 140); }
  for (const c of bush) { g.globalAlpha = fade(c); bunch(c, t); if (c === hot && !c.shaken) { g.save(); g.globalCompositeOperation = 'lighter'; g.globalAlpha = .18; bunch(c, t); g.restore(); } } g.globalAlpha = 1;
  for (const b of bits) { g.globalAlpha = Math.min(1, (b.life - b.t) * 2); leaf(b.x, b.y, b.a, b.s, .35 + .6 * Math.abs(Math.sin(b.t * 2.6 + b.k)), .95, b.k > 7 ? 1 : 0); } g.globalAlpha = 1;
  for (const b of lying) berry(b.x, b.y + b.hop, b.r, b.hue); drawBird(t); drawBasket();
  for (const f of falls) if (!(f.caught && f.y > MOUTH + 6)) berry(f.x, f.y, f.r, f.hue);
  g.drawImage(pic.grass, 0, 62, W * 1.5, 103, 0, H - 44, W, 69);
  const v = g.createRadialGradient(W / 2, H / 2, 230, W / 2, H / 2, 480); v.addColorStop(0, 'rgba(6,8,2,0)'); v.addColorStop(1, 'rgba(6,8,2,.5)'); g.fillStyle = v; g.fillRect(0, 0, W, H);
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; off(); return; }
  const d = clamp((now - last) / 1000, .001, .04); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok && bush.length) advance(d, now / 1000); draw(now); requestAnimationFrame(frame);
}
window.BerryBush = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. finish({branch, x}) settles one shake and resolves with {round, news, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { act = drag = press = bird = null; bush = []; falls = []; lying = []; bits = []; glow = 0; load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); build(round); }); }
    else if (bush.length) learn(r);
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
