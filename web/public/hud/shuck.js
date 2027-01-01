// The corn game's view: looking down into a bucket of corn, one ear in the hand, husk coming off strip by strip
// (Gathering page, kind "shuck"). Pictures: lsl/Meshes/Gather/corn_film.py. What is under a strip, and what an
// ear gives, comes from the server (web/includes/Shuck.php) the moment the strip starts to tear.
(function () {
'use strict';
const W = 700, H = 500, EW = 220, EH = 500, TIP = 56, CUFF = 410, FOOT = 473, COB = 131, PPM = 1800, HAND = { x: 350, y: 262, s: .97 }, LYING = .50;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const ART = '/img/gather/', V = '?v=1', pic = {}, NAMES = ['bucket', 'cob0', 'cob1', 'cob2', 'back', 'stalk', 's0', 's1', 's2', 'i0', 'i1', 'i2', 'silk0', 'silk1', 'silk2', 'berries', 'wax'];
let ready = null;
const load = () => ready || (ready = Promise.all(NAMES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + 'corn_' + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

// How the six lie: middle and turn. Every round shakes them a little.
const LIE = [[168, 190, -24], [305, 118, 74], [492, 142, 31], [262, 318, -68], [408, 296, 12], [548, 336, -41]];
const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A bucket of corn. Click an ear to pick it up, then drag a strip of its husk down, or click it.');
let round = null, done = null, talk = null, ok = false, running = false, last = 0, hold = -1, lift = 0, going = null, peel = null, drop = null, aim = { x: 350, y: 250 }, down = null, bits = [], lie = [], cache = [], grab = null, endAt = 0;

// ── Sound: husk tearing, an ear put down, kernels pattering ──
let ac = null, bus = null, hiss = null, soundOn = true;
try { soundOn = localStorage.getItem('hushSound') !== '0'; } catch (_) {}
function audio() {
  if (ac || !soundOn) { if (ac && ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); bus = ac.createGain(); bus.gain.value = .5; bus.connect(ac.destination); hiss = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch (_) { ac = null; }
}
function knock(f, Q, sec, vol, wait = 0) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .005 + wait, s = ac.createBufferSource(), b = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = hiss; b.type = 'bandpass'; b.frequency.value = f; b.Q.value = Q;
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .002); a.gain.exponentialRampToValueAtTime(.0008, t + sec); s.connect(b); b.connect(a); a.connect(bus); s.start(t, Math.random() * .5, sec + .05);
}
function tone(f, sec, vol, wait = 0) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01 + wait, o = ac.createOscillator(), a = ac.createGain(); o.frequency.value = f; a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + .02); a.gain.exponentialRampToValueAtTime(.0006, t + sec); o.connect(a); a.connect(bus); o.start(t); o.stop(t + sec + .05);
}
const thud = () => { knock(190, 1.1, .13, 1.5); knock(900, 1.2, .07, .35, .01); };
const patter = () => { for (let i = 0; i < 26; i++) knock(700 + Math.random() * 1100, 5, .045, .25 + Math.random() * .55, .1 + Math.random() * .75); };
function rip(from, to) { for (let p = Math.ceil(from * 46); p < to * 46; p++) { knock(1700 + Math.random() * 3200, 1.3, .035 + Math.random() * .04, .22 + Math.random() * .4, Math.random() * .03); if (Math.random() < .3) knock(620, 1.5, .05, .3); } }

// ── One ear ──
const fatX = [.85, 1, 1.15], fatY = [.96, 1, 1.02];
const cobR = t => .0235 * (1 - .42 * Math.max(0, 1 - t / .16) ** 2.4) * (t < .55 ? 1 : 1 - .62 * ((t - .55) / .45) ** 2.1);
/** The third of the cob under strip k, as a path. */
function third(c, k) {
  const e = s => { const a = []; for (let i = 0; i <= 20; i++) { const t = i / 20; a.push([110 + cobR(t) * PPM * s, 473 - t * 342]); } return a; }, S = .53;
  const A = k === 0 ? e(-1.35) : e(k === 1 ? -S : S), B = k === 2 ? e(1.35) : e(k === 1 ? S : -S);
  c.beginPath(); A.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); for (let i = B.length - 1; i >= 0; i--) c.lineTo(B[i][0], B[i][1]); c.lineTo(B[0][0], 480); c.lineTo(A[0][0], 480); c.closePath();
}
const im = (c, n) => c.drawImage(pic[n], 0, 0, EW, EH);
/** A strip torn down as far as p: what still sits tight, and the rest folded over, its pale side showing. */
function strip(c, k, p) {
  const s = pic['s' + k], n = pic['i' + k], q = s.height / EH, y = TIP + p * (CUFF - TIP);
  if (p <= 0) return im(c, 's' + k);
  if (y < FOOT && p < .999) c.drawImage(s, 0, y * q, s.width, s.height - y * q, 0, y, EW, EH - y);
  const side = k - 1 || .22, len = y - TIP, short = mix(.96, .50, p * p), step = 5, far = 84 * p * p + 16 * p;
  for (let d = 0; d < len; d += step) {
    const u = d / (CUFF - TIP), sy = y - d - step, v = d / len, yy = y + d * short, dx = side * far * Math.pow(v, 1.5), grow = 1 + .22 * u;
    if (sy < 0) break;
    c.drawImage(n, 0, sy * q, n.width, step * q, 110 + dx - 110 * grow, yy, EW * grow, step * short + 1.2);
  }
  if (len > 14) { const G = c.createLinearGradient(0, y - 12, 0, y + 10); G.addColorStop(0, 'rgba(40,45,10,0)'); G.addColorStop(.5, 'rgba(40,45,10,.34)'); G.addColorStop(1, 'rgba(40,45,10,0)'); const w = 20 + 16 * Math.min(1, len / 90); c.fillStyle = G; c.beginPath(); c.ellipse(110 + (k - 1) * 30, y, w, 9, 0, 0, 6.3); c.fill(); }
}
function ear(c, e, torn, bare = 1) {            // torn: how far each strip is down; in its own 220 x 500 frame
  c.save(); c.translate(110, 250); c.scale(fatX[e.fat], fatY[e.fat]); c.translate(-110, -250);
  im(c, 'silk' + e.silk); im(c, 'back');
  for (let k = 0; k < 3; k++) if (e.off[k] !== null && torn[k] > 0) { c.save(); third(c, k); c.clip(); im(c, 'cob' + e.off[k]); c.restore(); }
  if (bare < 1) { c.save(); c.globalAlpha = 1 - bare; c.beginPath(); c.rect(0, 0, EW, mix(EH, 120, bare)); c.clip(); im(c, 'cob0'); c.restore(); }
  im(c, 'stalk');
  const order = [0, 2, 1]; for (const k of order) if (torn[k] < 1e-6) strip(c, k, 0);
  for (const k of order) if (torn[k] >= 1e-6) strip(c, k, torn[k]);
  c.restore();
}
/** An ear at rest, drawn once. */
function still(i) {
  const e = round.ears[i], key = e.fat + '/' + e.silk + '/' + e.off.join() + '/' + e.n, q = cache[i]; if (q && q.key === key) return q.c;
  const c = document.createElement('canvas'), k = 1.3; c.width = 420 * k; c.height = 660 * k; const x = c.getContext('2d'); x.scale(k, k); x.translate(100, 20); ear(x, e, e.off.map(v => v === null ? 0 : 1), e.n ? 0 : 1); cache[i] = { key, c }; return c;
}

// ── Hands ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
function over(p, x, y, turn, s) { const a = -turn, dx = p.x - x, dy = p.y - y; return { x: (dx * Math.cos(a) - dy * Math.sin(a)) / s + 110, y: (dx * Math.sin(a) + dy * Math.cos(a)) / s + 250 }; }
const findAt = () => { const [x, y] = lie[round.find.ear]; return [mix(x, 350, .18), mix(y, 250, .18)]; };
function hit(p) {                    // what is there: {find} {strip} {ear} or null
  if (hold >= 0) { const e = round.ears[hold], q = over(p, HAND.x, HAND.y, 0, HAND.s), w = 50 * fatX[e.fat]; if (q.y > 30 && q.y < 490 && Math.abs(q.x - 110) < w + 12) { const k = q.x < 110 - w * .34 ? 0 : q.x > 110 + w * .34 ? 2 : 1; return { strip: k, on: e.off[k] === null }; } }
  if (round.find && !round.find.took) { const [x, y] = findAt(); if (Math.hypot(p.x - x, p.y - y) < 46) return { find: 1 }; }
  let best = null; for (let i = 0; i < 6; i++) { if (i === hold) continue; const [x, y, t] = lie[i], q = over(p, x, y, t, LYING), d = Math.abs(q.x - 110); if (q.y > 15 && q.y < 500 && d < 74 && (!best || d < best.d)) best = { ear: i, d }; }
  return best;
}
const busy = () => !ok || !round || !round.open || peel || going || grab;
cv.addEventListener('pointermove', e => { aim = at(e); if (peel && down) { peel.want = clamp((aim.y - down.y) / 250, .03, 1); return; }
  if (down && !peel && down.strip !== undefined && aim.y - down.y > 9) tear(down.strip, true);
  const h = busy() ? null : hit(aim); cv.style.cursor = h ? (h.strip !== undefined ? (h.on ? 'grab' : 'default') : 'pointer') : hold >= 0 && !busy() ? 'pointer' : 'default'; if (down) cv.style.cursor = 'grabbing'; });
cv.addEventListener('pointerdown', e => {
  audio(); aim = at(e); if (busy()) return; const h = hit(aim);
  if (h && h.strip !== undefined) { if (h.on) { down = { y: aim.y, strip: h.strip }; try { cv.setPointerCapture(e.pointerId); } catch (_) {} } return; }
  if (h && h.find) return take();
  if (h && round.ears[h.ear].off.every(v => v !== null)) return say('That one is done.');
  if (h) return pick(h.ear);
  if (hold >= 0) pick(-1);
});
const up = () => { if (down && !peel && down.strip !== undefined) tear(down.strip, false); if (peel) peel.want = 1; down = null; };
cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', () => { if (peel) peel.want = 1; down = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function say(t) { if (talk) talk(t); }
function pick(i) { going = { from: hold, to: i, t: 0, hit: false }; if (i >= 0) { knock(1500, 1, .09, .4); say('Drag a strip of husk down. Click beside the ear to put it back.'); } else say('Pick an ear.'); }
function need() { const e = round.ears[hold]; return e.off.filter(v => v === null).length; }
function tear(k, drag) {
  if (hold < 0 || round.ears[hold].off[k] !== null) { down = null; return; }
  const i = hold, p = peel = { ear: i, k, p: 0, want: drag ? .05 : 1, r: null, after: 0 }; if (drag) delete down.strip; else down = null;       // one press, one strip: still held when it is off, it must not tear again
  done(i, k).then(r => { if (r) { p.r = r; } else { p.fail = true; } }, () => { p.fail = true; });
}
function take() {
  if (round.digs_left < 2) return say('You would need two pulls for that.');
  const [x, y] = findAt(), m = grab = { x, y, part: round.find.part, t: 0, r: null };
  done(-1, 0).then(r => { if (r) { m.r = r; tone(440, .5, .2); tone(554, .7, .16, .08); } else grab = null; }, () => { grab = null; });
}

// ── Time ──
function crumbs(x, y, n, col, big) { for (let i = 0; i < n; i++) bits.push({ x: x + (Math.random() - .5) * 46, y: y + (Math.random() - .5) * 26, vx: (Math.random() - .5) * 130, vy: -40 - Math.random() * 90, a: Math.random() * 6.3, w: (Math.random() - .5) * 9, s: big ? 4.6 + Math.random() * 1.6 : 2 + Math.random() * 5, t: 0, col, big }); }
function advance(d) {
  for (const b of bits) { b.t += d; b.x += b.vx * d; b.y += b.vy * d; b.vy += (b.big ? 620 : 210) * d; b.a += b.w * d; if (!b.big) b.vx *= 1 - d; } bits = bits.filter(b => b.y < H + 20 && b.t < 2.5);
  if (going) { going.t += d / (going.from >= 0 && going.to >= 0 ? .5 : .34); if (going.from >= 0 && !going.hit && going.t > (going.to >= 0 ? .5 : .85)) { going.hit = true; thud(); } if (going.t >= 1) { hold = going.to; going = null; } }
  if (grab) { grab.t += d; if (grab.r && grab.t > .8) { const r = grab.r; grab = null; r.tell(); } }
  if (peel) {
    const q = peel, was = q.p;
    if (q.fail) { q.p -= d / .2; if (q.p <= 0) peel = down = null; return; }
    const most = q.r ? 1 : .20, sp = down ? 9 : 2.6; q.p = Math.min(most, q.p + clamp(q.want - q.p, 0, sp * d)); if (q.r) { round.ears[q.ear].off[q.k] = q.r.under; if (q.p > .97 && !down) q.p = 1; if (q.p > .995) q.p = 1; }
    if (q.p > was) { rip(was, q.p); if (Math.random() < (q.p - was) * 26) crumbs(HAND.x + (q.k - 1) * 34, HAND.y - 250 + (TIP + q.p * (CUFF - TIP)), 1, ['#b9c27a', '#d9dca6', '#9fb25e'][Math.random() * 3 | 0]); }
    if (q.p >= 1) {
      if (!q.after) { q.after = .0001; q.opened = q.r.n !== null; if (q.opened && q.r.n) { patter(); tone(523, .5, .16, .15); tone(784, .7, .13, .25); } }
      q.after += d;
      if (q.opened && q.r.n && q.after < .85) { const n = q.r.n > 1 ? 3 : 2; if (Math.random() < d * 40) crumbs(HAND.x, HAND.y - 110 + q.after * 240, n, ['#eab63a', '#f2c95c', '#d99a22'][Math.random() * 3 | 0], true); }
      if (q.after > (q.opened ? (q.r.n ? 1.25 : .55) : .12)) { const r = q.r; peel = down = null; if (q.opened) endAt = .5; r.tell(); }
    }
  } else if (endAt && !going) { endAt -= d; if (endAt <= 0) { endAt = 0; if (hold >= 0) going = { from: hold, to: -1, t: 0, hit: false }; } }
}

// ── Drawing ──
function shade(x, y, turn, s, a) { g.save(); g.translate(x + 9, y + 13); g.rotate(turn); g.scale(s, s); g.filter = 'blur(' + 5 * cv.width / W + 'px)'; g.fillStyle = `rgba(10,4,0,${a})`; g.beginPath(); g.ellipse(0, 20, 54, 205, 0, 0, 6.3); g.fill(); g.restore(); }
function put(i, x, y, turn, s, torn) {
  g.save(); g.translate(x, y); g.rotate(turn); g.scale(s, s); g.translate(-110, -250);
  if (torn) ear(g, round.ears[i], torn, rub(i)); else g.drawImage(still(i), -100, -20, 420, 660); g.restore();
}
const rub = i => peel && peel.ear === i ? (peel.r && peel.r.n ? 1 - ease(clamp((peel.after - .1) / .8, 0, 1)) : 1) : round.ears[i].n ? 0 : 1;
function draw(now) {
  const t = now / 1000; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.fillStyle = '#2a1a10'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  g.drawImage(pic.bucket, 0, 0, W, H);
  const moving = going ? [going.from, going.to] : [], u = going ? ease(clamp(going.t, 0, 1)) : 0, spot = hit2();
  for (let i = 0; i < 6; i++) { if (i === hold && !going || moving.includes(i)) continue; const [x, y, a] = lie[i], h = spot && spot.ear === i ? 1 : 0; shade(x, y, a, LYING, .5); put(i, x, y - h * 4, a, LYING * (1 + .03 * h)); }
  if (round.find && !grab) { const [x, y] = findAt(), p = pic[round.find.part], s = 1 + .03 * Math.sin(t * 2.4); g.save(); g.translate(x, y); g.globalAlpha = .5; const G = g.createRadialGradient(0, 0, 4, 0, 0, 62); G.addColorStop(0, 'rgba(255,226,150,.75)'); G.addColorStop(1, 'rgba(255,226,150,0)'); g.fillStyle = G; g.fillRect(-62, -62, 124, 124); g.globalAlpha = 1; g.scale(s, s); g.drawImage(p, -50, -44, 100, 88); g.restore(); }
  if (hold >= 0 || going) { const k = going ? (going.from < 0 ? u : going.to < 0 ? 1 - u : 1) : 1; g.fillStyle = `rgba(20,10,4,${.34 * k})`; g.fillRect(0, 0, W, H); }
  if (going) for (const [i, v] of [[going.from, 1 - clamp(u * (going.to >= 0 ? 1.7 : 1), 0, 1)], [going.to, going.from >= 0 ? clamp(u * 1.7 - .7, 0, 1) : u]]) if (i >= 0) { const [x, y, a] = lie[i]; shade(mix(x, HAND.x, v), mix(y, HAND.y, v) + 14 * v, a * (1 - v), mix(LYING, HAND.s, v), .5); put(i, mix(x, HAND.x, v), mix(y, HAND.y, v), a * (1 - v), mix(LYING, HAND.s, v)); }
  if (hold >= 0 && !going) {
    const e = round.ears[hold], torn = e.off.map(v => v === null ? 0 : 1), sway = Math.sin(t * 1.1) * .008, pull = peel && !peel.after ? Math.sin(peel.p * 3) * .018 * (peel.k - 1) : 0; if (peel) torn[peel.k] = Math.max(1e-5, peel.p);
    shade(HAND.x, HAND.y + 14, sway, HAND.s, .5); put(hold, HAND.x, HAND.y, sway + pull, HAND.s, torn);
    if (round.open && !peel && spot && spot.strip !== undefined && spot.on) { const w = 50 * fatX[e.fat], x = HAND.x + (spot.strip - 1) * w * .66, y = HAND.y - 120 + (t * 46 % 40); g.strokeStyle = `rgba(255,255,240,${.75 * (1 - (t * 46 % 40) / 44)})`; g.lineWidth = 3.2; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(x - 9, y); g.lineTo(x, y + 9); g.lineTo(x + 9, y); g.stroke(); }
  }
  if (grab) { const v = ease(clamp(grab.t / .8, 0, 1)); g.save(); g.globalAlpha = 1 - v * v; g.translate(grab.x, grab.y - 80 * v); g.scale(1 + .5 * v, 1 + .5 * v); g.drawImage(pic[grab.part], -50, -44, 100, 88); g.restore(); }
  for (const b of bits) { g.save(); g.translate(b.x, b.y); g.rotate(b.a); g.globalAlpha = clamp(3 - b.t * 1.6, 0, 1); g.fillStyle = b.col; g.beginPath(); if (b.big) { g.ellipse(0, 0, b.s, b.s * .78, 0, 0, 6.3); g.fill(); g.fillStyle = 'rgba(255,250,215,.55)'; g.beginPath(); g.ellipse(-b.s * .25, -b.s * .25, b.s * .35, b.s * .22, 0, 0, 6.3); g.fill(); } else { g.ellipse(0, 0, b.s * 1.7, b.s * .32, 0, 0, 6.3); g.fill(); } g.restore(); }
}
const hit2 = () => busy() || down ? null : hit(aim);
function frame(now) {
  if (!cv.isConnected || !round) { running = false; return; }
  const d = clamp((now - last) / 1000, .001, .1); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  advance(d); draw(now); requestAnimationFrame(frame);
}
window.ShuckBucket = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. done(ear, strip) settles a pull (ear -1: pick up the find), resolves with {under, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) {
      hold = -1; going = peel = grab = down = null; bits = []; cache = []; endAt = 0;
      let s = r.id * 7919 % 2147483647 || 1; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647, flip = rnd() < .5; lie = LIE.map(([x, y, a]) => [(flip ? W - x : x) + (rnd() - .5) * 24, y + (rnd() - .5) * 18, ((flip ? -a : a) + (rnd() - .5) * 26 + (rnd() < .35 ? 180 : 0)) * Math.PI / 180]);
      load().then(good => { ok = good; if (!good) say('The pictures did not load. Close this and open it again.'); });
    }
    if (!r.open && hold >= 0 && !going) endAt = .6;
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
