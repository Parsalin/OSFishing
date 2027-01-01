// The minnow game's water: fish shadows and a net you draw through them (Gathering page, kind "sweep").
// The rules (swim, Sweep.tick) are the same as in web/includes/NetSweep.php, which decides the catch.
// Change both, or the screen and the catch no longer agree.
(function () {
'use strict';
const W = 700, H = 500, TICK = .05, NET = 30, REACH = 560, MOST = 250;
const rnd = (a, b) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const turnTo = (a, b) => { const d = (b - a) % 6.28319; return d > 3.14159 ? d - 6.28319 : d < -3.14159 ? d + 6.28319 : d; };

// ── The rules ──
function swim(mid, f, t) {
  return [350 + 150 * Math.sin(t * mid[0] + mid[1]) + f[0] + 34 * Math.sin(t * f[2] + f[3]) + 18 * Math.sin(t * f[4] + f[5]),
          250 + 95 * Math.sin(t * mid[2] + mid[3]) + f[1] + 28 * Math.sin(t * f[6] + f[7]) + 15 * Math.sin(t * f[8] + f[9])];
}
class Sweep {
  constructor(l, from) {
    this.l = l; this.from = from; this.path = []; this.v = 0; this.r = 0; this.far = 0; this.glint = false;
    this.off = l.fish.map(() => [0, 0]); this.fear = l.fish.map(() => 0); this.hit = l.fish.map(() => false);
  }
  tick(x, y) {
    const l = this.l, k = this.path.length, n = l.fish.length, last = this.path[k - 1];
    const d = k ? Math.hypot(x - last[0], y - last[1]) : 0;
    this.path.push([x, y]); this.far += d; this.v += (d / TICK - this.v) * .26;
    const r = this.r = this.v / l.pace;
    if (l.glint && r <= 1.45 && Math.hypot(x - l.glint[0], y - l.glint[1]) < NET) this.glint = true;
    const at = l.fish.map((f, i) => { const p = swim(l.mid, f, this.from + k * TICK); return [p[0] + this.off[i][0], p[1] + this.off[i][1]]; });
    for (let i = 0; i < n; i++) {
      const dx = at[i][0] - x, dy = at[i][1] - y, q = Math.max(1, Math.hypot(dx, dy)), o = this.off[i];
      if (r > 1.45 && q < 135) this.fear[i] = 1.2;
      if (this.fear[i] > 0) { const s = 220 * Math.min(1, this.fear[i]) * TICK / q; o[0] += dx * s; o[1] += dy * s; this.fear[i] -= TICK; }
      else if (r < .45 && k > 10 && q < 85) { const s = 62 * TICK / q; o[0] += dx * s; o[1] += dy * s; }
      else {
        o[0] *= .97; o[1] *= .97;
        if (q < NET && r >= .45 && !this.hit[i]) {
          this.hit[i] = true;
          for (let j = 0; j < n; j++) if (j !== i && !this.hit[j] && this.fear[j] <= 0 && (i * 7 + j * 3) % 10 < 3
            && Math.hypot(at[j][0] - at[i][0], at[j][1] - at[i][1]) < 90) this.fear[j] = .7;
        }
      }
    }
  }
  get passed() { return this.hit.filter(Boolean).length; }
}
if (typeof module !== 'undefined') { module.exports = { Sweep, swim }; return; }

// ── The picture ──
const cv = document.createElement('canvas'), g = cv.getContext('2d');
cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A stream from above, with fish shadows');
let sx = 1, sy = 1, bed = null, round = null, start = 0, onLift = null, busy = false, running = false, last = 0;
let fish = [], rings = [], net = null, hand = { x: W / 2, y: H / 2, on: false }, press = null, glintT = rnd(0, 9);
const clock = () => performance.now() / 1000 - start;
function size() {
  const w = Math.round(cv.clientWidth * (window.devicePixelRatio || 1)), h = Math.round(cv.clientHeight * (window.devicePixelRatio || 1));
  if (!w || !h || (bed && w === cv.width && h === cv.height)) return;
  cv.width = w; cv.height = h; sx = w / W; sy = h / H; bed = drawBed();
}
// The bed of the stream: stones of every size, dropped at random, big ones last
function drawBed() {
  const b = document.createElement('canvas'); b.width = cv.width; b.height = cv.height;
  const q = b.getContext('2d'); q.scale(sx, sy);
  q.fillStyle = '#a89c7c'; q.fillRect(0, 0, W, H);
  for (let i = 0; i < 70; i++) { const x = rnd(0, W), y = rnd(0, H), r = rnd(40, 130), f = q.createRadialGradient(x, y, 0, x, y, r), c = Math.random() < .5 ? '205,192,152' : '112,104,80'; f.addColorStop(0, `rgba(${c},.28)`); f.addColorStop(1, `rgba(${c},0)`); q.fillStyle = f; q.fillRect(x - r, y - r, 2 * r, 2 * r); }
  for (let i = 0; i < 5200; i++) { q.fillStyle = `hsla(${rnd(32, 60)} 18% ${rnd(28, 76)}% / .4)`; q.fillRect(rnd(0, W), rnd(0, H), rnd(.7, 1.9), rnd(.7, 1.9)); }
  const drift = Array.from({ length: 9 }, () => [rnd(0, W), rnd(0, H), rnd(40, 110)]), near = () => { const d = drift[Math.floor(rnd(0, 9))], a = rnd(0, 6.28), r = d[2] * Math.sqrt(-2 * Math.log(Math.random() + 1e-6)) * .6; return [d[0] + Math.cos(a) * r, d[1] + Math.sin(a) * r]; };
  const stone = (x, y, r) => {
    const a = rnd(0, 6.28), k = rnd(.62, .95), l = rnd(30, 52), n = 9, p = [];
    for (let i = 0; i < n; i++) { const t = i / n * 6.283, rr = r * rnd(.86, 1.08); p.push([Math.cos(t) * rr, Math.sin(t) * rr * k]); }
    const path = (ox, oy, s) => { q.beginPath(); for (let i = 0; i <= n; i++) { const c = p[i % n], d = p[(i + 1) % n], mx = (c[0] + d[0]) / 2 * s + ox, my = (c[1] + d[1]) / 2 * s + oy; i ? q.quadraticCurveTo(c[0] * s + ox, c[1] * s + oy, mx, my) : q.moveTo(mx, my); } };
    q.save(); q.translate(x, y); q.rotate(a);
    q.fillStyle = 'rgba(20,26,20,.35)'; path(r * .09, r * .12, 1.05); q.fill();
    const f = q.createRadialGradient(-r * .3, -r * .35, r * .1, 0, 0, r * 1.1), h = rnd(38, 75), s = rnd(7, 17);
    f.addColorStop(0, `hsl(${h} ${s}% ${l + 9}%)`); f.addColorStop(1, `hsl(${h} ${s}% ${l - 9}%)`);
    q.fillStyle = f; path(0, 0, 1); q.fill(); q.restore();
  };
  for (let i = 0; i < 300; i++) stone(...near(), rnd(3, 10));
  for (let i = 0; i < 90; i++) stone(rnd(0, W), rnd(0, H), rnd(2, 6));
  for (let i = 0; i < 26; i++) stone(...near(), rnd(12, 24));
  for (let i = 0; i < 6; i++) stone(rnd(0, W), rnd(0, H), rnd(30, 54));
  q.fillStyle = 'rgba(40,122,132,.36)'; q.fillRect(0, 0, W, H);
  return b;
}

// ── The hand. Press, draw, let go; or click, move, click. ──
const at = e => { const b = cv.getBoundingClientRect(); hand.x = (e.clientX - b.left) / b.width * W; hand.y = (e.clientY - b.top) / b.height * H; };
cv.addEventListener('pointerdown', e => {
  at(e); hand.on = true;
  if (net) return lift();
  if (busy || !round || !round.open) return;
  try { cv.setPointerCapture(e.pointerId); } catch (_) {}
  press = { at: performance.now(), moved: 0 };
});
cv.addEventListener('pointermove', e => { const x = hand.x, y = hand.y; at(e); hand.on = true; if (press) press.moved += Math.hypot(hand.x - x, hand.y - y); });
cv.addEventListener('pointerleave', () => { if (!net) hand.on = false; });
addEventListener('pointerup', () => {
  if (!press) return;
  const click = performance.now() - press.at < 350 && press.moved < 14;
  if (!net) { if (!click) press = null; else press.click = true; return; }   // the shadows weren't back yet
  press = null;
  if (!click) lift();                                                        // only a click: the net stays in until the next
});
function dip() {
  const x = clamp(hand.x, 12, W - 12), y = clamp(hand.y, 12, H - 12);
  net = { x, y, ox: x, oy: y, s: new Sweep(round, clock()) };
  rings.push({ x, y, t: 0 });
  if (press && press.click) press = null;
}
function lift() {
  const n = net; net = null; press = null;
  rings.push({ x: n.x, y: n.y, t: 0 });
  if (n.s.path.length < 6) return;                                           // never really went in: doesn't count
  busy = true;
  onLift(Math.round(n.s.from * 100) / 100, n.s.path.map(p => p.join(',')).join(';')).finally(() => { busy = false; });
}
function step(d) {
  const t = clock();
  if (!net && press && !busy && fish.every(f => Math.hypot(f.lx, f.ly) < 14)) dip();
  while (net && t >= net.s.from + net.s.path.length * TICK) {
    // The net follows the hand through the water, a little behind
    net.ox = net.x; net.oy = net.y;
    net.x = Math.round(clamp(net.x + (hand.x - net.x) * .36, 12, W - 12) * 10) / 10;
    net.y = Math.round(clamp(net.y + (hand.y - net.y) * .36, 12, H - 12) * 10) / 10;
    const was = net.s.hit.slice(); net.s.tick(net.x, net.y);
    net.s.hit.forEach((h, i) => { if (h && !was[i]) rings.push({ x: fish[i].x, y: fish[i].y, t: .15 }); });
    if (net.s.far > REACH || net.s.path.length >= MOST) lift();
  }
  fish.forEach((f, i) => {
    const p = swim(round.mid, round.fish[i], t), s = net && net.s, o = s ? s.off[i] : [0, 0];
    if (s) { f.lx += (o[0] - f.lx) * (1 - Math.exp(-d * 22)); f.ly += (o[1] - f.ly) * (1 - Math.exp(-d * 22)); }
    else { const k = Math.exp(-d * 1.7); f.lx *= k; f.ly *= k; }              // they come back
    const x = p[0] + f.lx, y = p[1] + f.ly, vx = (x - f.x) / d, vy = (y - f.y) / d, v = Math.min(300, Math.hypot(vx, vy));
    if (f.seen && v > 4) f.a += clamp(turnTo(f.a, Math.atan2(vy, vx)), -1, 1) * Math.min(1, d * (v > 90 ? 9 : 3));
    if (!f.seen) { const q = swim(round.mid, round.fish[i], t + .2); f.a = Math.atan2(q[1] - p[1], q[0] - p[0]); f.seen = true; }
    f.x = x; f.y = y; f.fear = s ? Math.max(0, s.fear[i]) : 0; f.hit = !!(s && s.hit[i]);
    f.twitch = s && s.r > 1.12 && s.r <= 1.45 && Math.hypot(x - net.x, y - net.y) < 125 ? .5 : Math.max(0, f.twitch - d);
    f.t += d * (3 + Math.min(v, 200) * .07);
  });
  glintT += d; rings.forEach(o => { o.t += d; }); rings = rings.filter(o => o.t < 1.3);
}
function shadow(f) {
  const w = Math.sin(f.t * 2.2) * (f.fear ? .5 : .26), L = 22 * f.s, j = f.twitch ? Math.sin(f.twitch * 60) * 1.6 : 0;
  g.save(); g.translate(f.x + j, f.y); g.rotate(f.a);
  for (const [k, a] of [[1.3, .12], [1.1, .20], [.9, .36]]) {       // soft edges: three sizes over each other
    const l = L * k, h = 7.6 * f.s * k;
    g.fillStyle = `rgba(9,26,30,${f.hit ? a * .45 : a})`; g.beginPath(); g.moveTo(l, 0);
    g.bezierCurveTo(l * .6, -h * 1.15, -l * .25, -h, -l * .75, w * 5);
    g.quadraticCurveTo(-l * 1.05, -h * .2 + w * 9, -l * 1.3, -h * .75 + w * 13); g.quadraticCurveTo(-l * 1.12, w * 10, -l * 1.3, h * .75 + w * 13); g.quadraticCurveTo(-l * 1.05, h * .2 + w * 9, -l * .75, w * 5);
    g.bezierCurveTo(-l * .25, h, l * .6, h * 1.15, l, 0); g.fill();
  }
  g.restore();
}
function draw(now) {
  const t = now / 1000;
  g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(bed, 0, 0); g.setTransform(sx, 0, 0, sy, 0, 0);
  const tw = Math.pow(Math.max(0, Math.sin(glintT * 1.3)), 6), gl = round.glint;   // something shiny, now and then
  if (gl && tw > .02) { const q = g.createRadialGradient(gl[0], gl[1], 0, gl[0], gl[1], 15); q.addColorStop(0, `rgba(205,255,235,${tw * .9})`); q.addColorStop(1, 'rgba(160,240,215,0)'); g.fillStyle = q; g.fillRect(gl[0] - 16, gl[1] - 16, 32, 32); }
  fish.forEach(shadow);
  g.lineWidth = 2.2;                                                  // light moving on the water
  for (let i = 0; i < 13; i++) {
    g.strokeStyle = `rgba(214,244,246,${.07 + .05 * Math.sin(t * .7 + i * 2.1)})`; g.beginPath();
    const ph = i * 1.9, y0 = (i * 97.3 % 1) * 40 + i * 41 - 20 + 16 * Math.sin(t * .21 + ph);
    for (let x = -20; x <= W + 20; x += 35) { const y = y0 + 17 * Math.sin(x * .013 + ph + t * .33) + 9 * Math.sin(x * .031 - t * .52 + ph * 3) + x * (.12 * Math.sin(ph)); x < 0 ? g.moveTo(x, y) : g.lineTo(x, y); }
    g.stroke();
  }
  for (const o of rings) { g.strokeStyle = `rgba(230,250,250,${.5 * (1 - o.t / 1.3)})`; g.lineWidth = 1.6; g.beginPath(); g.ellipse(o.x, o.y, 8 + o.t * 42, 7 + o.t * 37, 0, 0, 6.3); g.stroke(); }
  if (net || (hand.on && round.open)) {                                      // the net: in the water, or waiting above it
    const k = net ? clamp((clock() - net.s.from) / TICK - net.s.path.length + 1, 0, 1) : 0;
    const x = net ? net.ox + (net.x - net.ox) * k : hand.x, y = net ? net.oy + (net.y - net.oy) * k : hand.y;
    g.globalAlpha = net ? 1 : .55; g.lineCap = 'round';
    g.strokeStyle = 'rgba(8,22,28,.35)'; g.lineWidth = 7; g.beginPath(); g.moveTo(x + 24, y + 28); g.lineTo(x + 78, y + 96); g.stroke();
    g.strokeStyle = '#8f6a3e'; g.lineWidth = 7; g.beginPath(); g.moveTo(x + 20, y + 23); g.lineTo(x + 72, y + 88); g.stroke();
    g.strokeStyle = '#b98d58'; g.lineWidth = 2; g.beginPath(); g.moveTo(x + 20, y + 21); g.lineTo(x + 71, y + 85); g.stroke();
    g.fillStyle = 'rgba(225,232,220,.13)'; g.beginPath(); g.ellipse(x, y, NET, NET * .94, 0, 0, 6.3); g.fill();
    g.strokeStyle = 'rgba(232,236,222,.28)'; g.lineWidth = .8; g.beginPath();
    for (let i = 0; i < 12; i++) { const a = i / 12 * 6.283; g.moveTo(x, y); g.quadraticCurveTo(x + Math.cos(a + .5) * 17, y + Math.sin(a + .5) * 16, x + Math.cos(a) * NET, y + Math.sin(a) * NET * .94); }
    for (const q of [.36, .68]) { g.moveTo(x + NET * q, y); g.ellipse(x, y, NET * q, NET * q * .94, 0, 0, 6.3); } g.stroke();
    g.strokeStyle = '#c9c2ae'; g.lineWidth = 3; g.beginPath(); g.ellipse(x, y, NET, NET * .94, 0, 0, 6.3); g.stroke(); g.globalAlpha = 1;
  }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; net = null; press = null; return; }
  const d = clamp((now - last) / 1000, .001, .1); last = now;
  size(); if (bed) { step(d); draw(now); }
  requestAnimationFrame(frame);
}
window.NetWater = {
  el: cv,
  /** Show this round. lifted(from, path) sends a sweep and resolves when it is settled. */
  show(r, lifted) {
    onLift = lifted;
    if (!round || round.id !== r.id) {
      start = performance.now() / 1000 - Math.max(r.age, r.end || 0); net = null; press = null; rings = [];
      fish = r.fish.map(f => ({ x: 0, y: 0, lx: 0, ly: 0, a: 0, s: f[10], t: rnd(0, 9), fear: 0, twitch: 0, hit: false, seen: false }));
    }
    round = r;
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
