// The bread game's view: a floured board from above, a lump of dough on it, a bowl of flour and a cup of water
// (Gathering page, kind "dough"). Pictures: lsl/Meshes/Gather/dough_film.py. How the dough feels comes from the
// server (web/includes/Dough.php) the moment a fold begins; until then it looks the way the last fold left it.
(function () {
'use strict';
const W = 700, H = 500, DW = 360, DH = 320, AT = { x: 350, y: 292 }, FLOUR = { x: 96, y: 103, r: 92 }, WATER = { x: 609, y: 100, r: 78 }, FIND = { x: 122, y: 408 };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = { board: 'dough_board', d: 'dough_d', start: 'dough_start', ball: 'dough_ball', berries: 'corn_berries', wax: 'corn_wax' };
let ready = null;
const load = () => ready || (ready = Promise.all(Object.entries(FILES).map(([n, f]) => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + f + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'Dough on a board. Drag it towards you to fold it, or click it. Click the bowl for a pinch of flour, the cup for a splash of water.');
// look: what the dough shows now {wet, smooth} or null (the heap). turn: how it lies. act: what is going on, one thing at a time.
let round = null, done = null, talk = null, ok = false, running = false, last = 0, look = null, turn = 0, act = null, aim = { x: 350, y: 250 }, down = null, bits = [], specks = [], strings = [], jig = 0, jigv = 0, rolled = null;
const flat = document.createElement('canvas'); flat.width = DW * 1.6; flat.height = DH * 1.6;      // the dough as it lies, drawn once, folded in strips
const fx = flat.getContext('2d');

// ── Sound: a soft thump, a dusting, a drip, little pats ──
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
const press = wet => { knock(130, 1, .16, 1.7, 0, .012); knock(300, 1.4, .09, .5, .01, .01); if (wet > 0) for (let i = 0; i < 4 * wet; i++) knock(700 + Math.random() * 900, 7, .03, .5, .03 + Math.random() * .16); };
const crackle = () => { for (let i = 0; i < 9; i++) knock(1500 + Math.random() * 2200, 2, .012, .35, Math.random() * .3); };
const dust = () => { knock(3200, .6, .28, .32, 0, .06); knock(2100, .7, .2, .2, .14, .05); };
const drip = () => { for (const w of [0, .11, .19]) tone(420 + Math.random() * 180, .10, .22, w, 900 + Math.random() * 300); knock(1400, 2, .07, .2, .02); };
const pat = k => { knock(230 + 40 * k, 1.3, .07, 1.1, 0, .006); tone(392 * Math.pow(1.26, k), .5, .13, .05); };

// ── The dough ──
/** Draw how it lies into `flat`: its picture, and what was put on it since the last fold. */
function lay() {
  fx.setTransform(1.6, 0, 0, 1.6, 0, 0); fx.clearRect(0, 0, DW, DH); fx.save(); fx.translate(DW / 2, DH / 2); fx.rotate(turn); fx.scale(.9, .9); fx.translate(-DW / 2, -DH / 2);
  if (look) { const s = pic.d, a = s.width / 5, b = s.height / 5; fx.drawImage(s, look.smooth * a, (look.wet + 2) * b, a, b, 0, 0, DW, DH); } else fx.drawImage(pic.start, 0, 0, DW, DH);
  fx.restore();
}
/** Flour or water lying on it: only on the dough, never beside it. */
function toss(what) { specks = []; for (let i = 0; i < (what === 'flour' ? 900 : 15); i++) { const a = Math.random() * 6.3, d = Math.abs(Math.random() + Math.random() - 1) * (what === 'flour' ? 92 : 78); specks.push({ what, x: d * 1.15 * Math.cos(a) - 6, y: d * .85 * Math.sin(a) - 6, s: what === 'flour' ? .5 + Math.random() * 1.5 : 4 + Math.random() * 9, a: Math.random() * 3.1, w: Math.random() }); } }
function topping(k) {
  for (const s of specks) { if (s.w > k) continue;
    if (s.what === 'flour') { g.fillStyle = `rgba(255,253,248,${.45 + .5 * s.a / 3.1})`; g.fillRect(s.x, s.y, s.s, s.s); continue; }
    g.save(); g.translate(s.x, s.y); g.rotate(s.a); const G = g.createRadialGradient(-s.s * .3, -s.s * .3, 0, 0, 0, s.s); G.addColorStop(0, 'rgba(235,246,250,.55)'); G.addColorStop(.6, 'rgba(120,120,95,.20)'); G.addColorStop(1, 'rgba(70,55,25,.42)'); g.fillStyle = G; g.beginPath(); g.ellipse(0, 0, s.s, s.s * .78, 0, 0, 6.3); g.fill(); g.restore();
    g.fillStyle = 'rgba(255,255,255,.9)'; g.beginPath(); g.ellipse(s.x - s.s * .32, s.y - s.s * .34, s.s * .17, s.s * .11, -.7, 0, 6.3); g.fill(); }
}
/** Folded as far as p (0..1): the far side lifts, comes over towards us and lies down on the rest. Drawn apart, so its shade stays on the dough. */
const work = document.createElement('canvas'); work.width = flat.width; work.height = flat.height; const wx = work.getContext('2d');
function folded(c, p) {
  const k = flat.width / DW, top = 26, crease = mix(top, DH * .47, ease(Math.min(1, p * 1.15))), len = crease - top, over = ease(clamp(p * 1.1 - .06, 0, 1)), lift = Math.sin(Math.PI * clamp(p, 0, 1)), mid = DW / 2;
  wx.setTransform(k, 0, 0, k, 0, 0); wx.globalCompositeOperation = 'source-over'; wx.clearRect(0, 0, DW, DH);
  const bend = Math.min(34, len * .45), cut = () => { wx.beginPath(); for (let x = 0; x <= DW; x += 6) { const u = Math.abs(x - mid) / 122; wx.lineTo(x, crease + bend * Math.pow(u, 3.2)); } wx.lineTo(DW, DH); wx.lineTo(0, DH); wx.closePath(); };      // the fold is round at its ends
  wx.save(); cut(); wx.clip(); wx.drawImage(flat, 0, 0, DW, DH); wx.restore();
  if (len > 2 && over > .01) {
    const h = len * over * .96, grow = 1 + .09 * lift;
    wx.save(); cut(); wx.clip(); wx.shadowColor = `rgba(46,24,4,${.35 + .3 * lift})`; wx.shadowBlur = (8 + 20 * lift) * k; wx.shadowOffsetY = (4 + 9 * lift) * k;
    wx.translate(mid, crease); wx.scale(grow, -1); wx.drawImage(flat, 0, 0, flat.width, crease * k, -mid, -h - top * h / len, DW, h + top * h / len); wx.restore();
  }
  wx.globalCompositeOperation = 'source-atop';                     // round over the fold, and darker where it turns away
  const s = wx.createLinearGradient(0, crease - 2, 0, crease + 58), f = Math.min(1, len / 40); s.addColorStop(0, `rgba(70,40,10,${.50 * f})`); s.addColorStop(.16, `rgba(70,40,10,${.10 * f})`); s.addColorStop(.34, `rgba(255,248,226,${.30 * f})`); s.addColorStop(1, 'rgba(255,248,226,0)'); wx.fillStyle = s; wx.fillRect(0, crease - 2, DW, 62);
  c.drawImage(work, 0, 0, DW, DH);
}

// ── Hands ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const near = (p, c) => Math.hypot(p.x - c.x, p.y - c.y) < c.r;
function hit(p) { if (near(p, FLOUR)) return 'flour'; if (near(p, WATER)) return 'water'; if (round.find && Math.hypot(p.x - FIND.x, p.y - FIND.y) < 50) return 'find'; if (Math.hypot((p.x - AT.x) / 1.15, p.y - AT.y) < 122) return 'fold'; return null; }
const busy = () => !ok || !round || !round.open || act;
function say(t) { if (talk) talk(t); }
cv.addEventListener('pointermove', e => { aim = at(e); if (down) { if (act && act.held) act.want = clamp((aim.y - down.y) / 170, .04, 1); else if (!act && aim.y - down.y > 8) fold(true); }
  const h = busy() ? null : hit(aim); cv.style.cursor = down ? 'grabbing' : h === 'fold' ? 'grab' : h ? 'pointer' : 'default'; });
cv.addEventListener('pointerdown', e => {
  audio(); aim = at(e); if (busy()) return; const h = hit(aim); if (!h) return;
  if (round.digs_left < (h === 'find' ? 2 : 1)) return say(h === 'find' && round.digs_left ? 'You would need two moves for that.' : 'No moves left. Roll it into balls.');
  if (h === 'fold') { down = { y: aim.y }; try { cv.setPointerCapture(e.pointerId); } catch (_) {} return; }
  ask({ kind: h, t: 0, x: h === 'find' ? FIND.x : (h === 'flour' ? FLOUR : WATER).x, y: h === 'find' ? FIND.y : (h === 'flour' ? FLOUR : WATER).y });
});
const up = () => { if (down && !act) fold(false); else if (act && act.held) { act.held = false; act.want = 1; } down = null; };      // one press, one fold
cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', () => { if (act && act.held) { act.held = false; act.want = 1; } down = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function ask(a) { act = a; done(a.kind).then(r => { if (r) a.r = r; else a.fail = true; }, () => { a.fail = true; }); }
function fold(held) { if (held && !down) return; lay(); ask({ kind: 'fold', t: 0, p: 0, want: held ? .05 : 1, held, after: 0 }); }

// ── Time ──
function crumbs(x, y, n, cols, s) { for (let i = 0; i < n; i++) bits.push({ x: x + (Math.random() - .5) * 190, y: y + (Math.random() - .5) * 26, vx: (Math.random() - .5) * 90, vy: 20 + Math.random() * 60, s: s * (.5 + Math.random()), t: 0, col: cols[Math.random() * cols.length | 0] }); }
function cloud(x, y, n) { for (let i = 0; i < n; i++) bits.push({ x: x + (Math.random() - .5) * 60, y: y + (Math.random() - .5) * 40, vx: (Math.random() - .5) * 60, vy: (Math.random() - .7) * 40, s: 10 + Math.random() * 20, t: 0, soft: 1 }); }
function settle(r) { look = r.look; if (!r.on) specks = []; }
function advance(d) {
  for (const b of bits) { b.t += d; b.x += b.vx * d; b.y += b.vy * d; b.vx *= 1 - 3 * d; b.vy *= 1 - 3 * d; if (b.soft) b.s += 26 * d; } bits = bits.filter(b => b.t < (b.soft ? .9 : 2.2));
  jigv += (-260 * jig - (look && look.smooth >= 3 ? 9 : 17) * jigv) * d; jig += jigv * d;                     // dough that is nearly right wobbles for longer
  for (const s of strings) s.t += d; strings = strings.filter(s => s.t < .7);
  const a = act; if (!a) return;
  a.t += d;
  if (a.fail) { if (a.kind !== 'fold' || (a.p -= d / .2) <= 0) { act = null; down = null; } return; }
  if (a.kind === 'fold') {
    const was = a.p; if (!a.after) a.p = clamp(a.p + clamp(a.want - a.p, -6 * d, (a.held ? 8 : 2.1) * d), 0, a.r ? 1 : .55);
    if (a.r && !a.said && a.p > .35) { a.said = true; const w = a.r.look.wet; if (w < 0) { crackle(); crumbs(AT.x, AT.y - 20, -9 * w, ['#efe2c4', '#e2d0a6', '#fff8e8'], 4); } if (w > 0) strings = Array.from({ length: 4 * w + 1 }, () => ({ x: (Math.random() - .5) * 150, t: 0, w: 2 + Math.random() * 3 })); }
    if (a.p > .985 && !a.held) a.p = 1; else if (a.p >= .995) a.p = 1;
    if (a.p >= 1 && was < 1) { press(a.r.look.wet); a.from = true; }
    if (a.p >= 1) { a.after += d; if (a.after > .14 && !a.turned) { a.turned = true; a.old = document.createElement('canvas'); a.old.width = flat.width; a.old.height = flat.height; const o = a.old.getContext('2d'); o.setTransform(1.6, 0, 0, 1.6, 0, 0); folded(o, 1); settle(a.r); turn += 1.35 + Math.random() * .5; lay(); jigv = look.smooth >= 3 ? 1.9 : 1.2; } if (a.after > .62) { act = null; down = null; a.r.tell(); } }
  } else if (a.kind === 'flour' || a.kind === 'water') {
    if (a.r && !a.on && a.t > .42) { a.on = a.t; toss(a.kind); if (a.kind === 'flour') { dust(); cloud(AT.x, AT.y - 30, 16); } else drip(); }
    if (a.on && a.t > a.on + .55) { act = null; a.r.tell(); }
  } else if (a.kind === 'find') { if (a.r && a.t > .8) { act = null; a.r.tell(); tone(440, .5, .2); tone(554, .7, .16, .08); } }
  else if (a.kind === 'roll') {
    if (a.r && !a.go) { a.go = a.t; a.n = a.r.n; a.hit = 0; rolled = null; }
    if (a.go) { const u = a.t - a.go; if (a.hit < a.n && u > .45 + .42 * a.hit) { pat(a.hit); a.hit++; } if (!a.n && !a.sad && u > .35) { a.sad = true; knock(150, 1, .2, 1.3, 0, .02); } if (u > (a.n ? .75 + .42 * a.n : 1)) { rolled = a.n; act = null; a.r.tell(); } }
  }
}

// ── Drawing ──
function shade(w, h, a) { g.save(); g.filter = 'blur(' + 7 * cv.width / W + 'px)'; g.fillStyle = `rgba(24,10,0,${a})`; g.beginPath(); g.ellipse(10, 14, w, h, 0, 0, 6.3); g.fill(); g.restore(); }
function glow(c, r) { const G = g.createRadialGradient(c.x, c.y, r * .5, c.x, c.y, r * 1.25); G.addColorStop(0, 'rgba(255,240,190,.28)'); G.addColorStop(1, 'rgba(255,240,190,0)'); g.fillStyle = G; g.fillRect(c.x - r * 1.3, c.y - r * 1.3, r * 2.6, r * 2.6); }
function draw(now) {
  const t = now / 1000; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.fillStyle = '#6a4526'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  g.drawImage(pic.board, 0, 0, W, H);
  const a = act, spot = busy() || down ? null : hit(aim), moves = round.digs_left;
  if (spot === 'flour' && moves) glow(FLOUR, FLOUR.r); if (spot === 'water' && moves) glow(WATER, WATER.r);
  const f = a && a.kind === 'find' ? a : null;
  if (round.find) { const v = f ? ease(clamp(f.t / .8, 0, 1)) : 0, s = 1 + .03 * Math.sin(t * 2.4) + .5 * v; if (!f) glow(FIND, 52); g.save(); g.globalAlpha = 1 - v * v; g.translate(FIND.x, FIND.y - 80 * v); g.scale(s, s); g.drawImage(pic[round.find], -55, -48, 110, 97); g.restore(); }
  const roll = a && a.kind === 'roll' && a.go ? a : null, u = roll ? roll.t - roll.go : 0, n = roll ? roll.n : rolled;
  const big = roll ? (roll.n ? 1 - ease(clamp(u / (.5 + .42 * roll.n), 0, 1)) : 1) : rolled ? 0 : 1, slump = roll && !roll.n ? ease(clamp((u - .3) / .5, 0, 1)) : rolled === 0 ? 1 : 0;
  if (big > .02) {
    g.save(); g.translate(AT.x, AT.y); const wob = jig, half = a && a.kind === 'fold' ? .44 * ease(Math.min(1, a.p * 1.15)) * (a.turned ? 1 - ease(clamp((a.after - .14) / .34, 0, 1)) : 1) : 0;
    g.save(); g.translate(0, 92 * half); shade(118 * big * (1 + .14 * slump), 96 * big * (1 + .08 * slump) * (1 - half), .46); g.restore(); g.scale(big * (1 + wob + .14 * slump), big * (1 - wob * .8 + .06 * slump));
    if (a && a.kind === 'fold' && !a.turned) { g.translate(-DW / 2, -DH / 2); folded(g, a.p); }
    else {
      if (a && a.kind === 'fold') { const k = ease(clamp((a.after - .14) / .34, 0, 1)); g.save(); g.rotate(-.5 * (1 - k)); g.drawImage(flat, -DW / 2, -DH / 2, DW, DH); g.restore(); if (k < 1) { g.globalAlpha = 1 - k; g.drawImage(a.old, -DW / 2, -DH / 2, DW, DH); g.globalAlpha = 1; } }
      else g.drawImage(flat, -DW / 2, -DH / 2, DW, DH);
      if (specks.length) topping(a && a.on ? clamp((a.t - a.on) / .35, 0, 1) : 1);
    }
    g.restore();
  }
  for (const s of strings) { const k = s.t / .7, x = AT.x + s.x, y0 = AT.y - 40, y1 = y0 - 12 - 74 * ease(Math.min(1, k * 1.6)); g.strokeStyle = `rgba(214,182,122,${.95 * (1 - k)})`; g.lineCap = 'round'; g.lineWidth = s.w * (1 - .75 * k); g.beginPath(); g.moveTo(x, y0); g.quadraticCurveTo(x + 3, (y0 + y1) / 2 + 8, x * .6 + AT.x * .4, y1); g.stroke(); }
  if (n) for (let i = 0; i < n; i++) { const k = roll ? clamp((u - .30 - .42 * i) / .3, 0, 1) : 1; if (k <= 0) continue; const s = ease(k) * (1 + .18 * Math.sin(Math.PI * k)), x = AT.x + (i - (n - 1) / 2) * 118, y = AT.y + (i % 2 ? -12 : 8); g.save(); g.translate(x, y); g.scale(s, s); shade(42, 36, .42); g.rotate(i * 2.1); g.drawImage(pic.ball, -74, -68, 148, 137); g.restore(); }
  if (a && (a.kind === 'flour' || a.kind === 'water') && (!a.on || a.t < a.on + .2)) {             // a pinch or a few drops on their way over
    const k = ease(clamp(a.t / .42, 0, 1)), x = mix(a.x, AT.x, k), y = mix(a.y, AT.y - 40, k) - 50 * Math.sin(Math.PI * k); g.save(); g.globalAlpha = a.on ? clamp(1 - (a.t - a.on) / .2, 0, 1) : 1;
    for (let i = 0; i < (a.kind === 'flour' ? 46 : 7); i++) { const q = i * 2.4, r = Math.sqrt(i) * (a.kind === 'flour' ? 2.9 : 7); g.fillStyle = a.kind === 'flour' ? '#fffdf6' : 'rgba(214,236,242,.9)'; g.beginPath(); g.ellipse(x + r * Math.cos(q), y + r * Math.sin(q), a.kind === 'flour' ? 2.4 : 5, a.kind === 'flour' ? 2 : 6.5, 0, 0, 6.3); g.fill(); }
    g.restore();
  }
  for (const b of bits) { const k = b.soft ? .16 * (1 - b.t / .9) : clamp(2.2 - b.t, 0, 1); if (b.soft) { const G = g.createRadialGradient(b.x, b.y, 0, b.x, b.y, b.s); G.addColorStop(0, `rgba(255,253,246,${k})`); G.addColorStop(1, 'rgba(255,253,246,0)'); g.fillStyle = G; } else { g.globalAlpha = k; g.fillStyle = b.col; } g.beginPath(); g.ellipse(b.x, b.y, b.s, b.s * .8, b.s, 0, 6.3); g.fill(); g.globalAlpha = 1; }
  if (spot === 'fold' && moves) { const q = t * 46 % 40, x = AT.x, y = AT.y - 44 + q; g.strokeStyle = `rgba(90,52,18,${.75 * (1 - q / 44)})`; g.lineWidth = 4; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(x - 12, y); g.lineTo(x, y + 11); g.lineTo(x + 12, y); g.stroke(); }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok) advance(d); draw(now); requestAnimationFrame(frame);
}
window.DoughBoard = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Roll it into balls: the page's button. False while something else is going on. */
  roll() { audio(); if (busy()) return false; ask({ kind: 'roll', t: 0 }); return true; },
  /** Show this round. finish(what) settles a move and resolves with {look, on, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) {
      act = down = null; bits = []; strings = []; specks = []; jig = jigv = 0; look = r.dough; rolled = r.open ? null : r.got; turn = r.id * 2.4 % 6.28;
      if (r.on) toss(r.on);
      load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); lay(); });
    }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
