// The beeswax game's view: a piece of comb in a hive, bees on it, and your smoke (Gathering page, kind "smoke").
// Pictures: lsl/Meshes/Gather/hive_film.py. What happens is decided by the server (web/includes/SmokeHive.php): the page
// shows where the bees are. It does not know how much more smoke they will stand, only how they sound.
(function () {
'use strict';
const W = 700, H = 500, CX = 350, CY = 235, RX = 250, RY = 165, CELL = 13;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const rough = (x, k) => { const i = Math.floor(x), f = ease(x - i); return mix(hash(i + k * 57), hash(i + 1 + k * 57), f) * 2 - 1; };
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = { back: 'hive_back', old: 'hive_old', honey: 'hive_honey', fresh: 'hive_new', bee: 'hive_bee' };
let ready = null;
const load = () => ready || (ready = Promise.all(Object.entries(FILES).map(([k, n]) => new Promise(ok => { const i = new Image(); i.onload = () => { pic[k] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A piece of comb with bees on it. Click to blow smoke there. Press on a pale piece of wax and pull it away to take it.');
// comb: the picture of the comb; wax: each pale piece on its own; hold: what the pointer has hold of
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, comb = null, wax = [], bees = [], smoke = [], bits = [], fly = null, hold = null, mouse = null, shake = 0, buzz = 0, wisp = 0;

// ── Sound: the hum, a breath, the snap of wax, a sting ──
let ac = null, bus = null, hiss = null, soundOn = true, hum = null;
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
/** Many bees at once: higher and louder the crosser they are. Null: quiet. */
function humming(v) {
  if (!ac || !soundOn || (v === null && !hum)) return;
  const t = ac.currentTime;
  if (v === null) { hum.a.gain.setTargetAtTime(0, t, .15); hum.o.forEach(o => o.stop(t + .9)); hum = null; return; }
  if (!hum) { const a = ac.createGain(), b = ac.createBiquadFilter(); b.type = 'lowpass'; b.Q.value = .8; a.gain.value = 0; b.connect(a); a.connect(bus); const o = [1, 1.027, .983, 1.51].map(k => { const q = ac.createOscillator(), s = ac.createGain(); q.type = 'sawtooth'; q.frequency.value = 116 * k; s.gain.value = k > 1.4 ? .25 : .5; q.connect(s); s.connect(b); q.start(); q.k = k; return q; }); hum = { a, b, o }; }
  hum.o.forEach((o, i) => o.frequency.setTargetAtTime(116 * o.k * (1 + .17 * v) * (1 + .012 * Math.sin(t * (2.1 + i * .7))), t, .15));
  hum.b.frequency.setTargetAtTime(340 + 260 * v, t, .2); hum.a.gain.setTargetAtTime((.045 + .045 * v) * (1 + .25 * Math.sin(t * 1.7)), t, .2);
}
const breath = () => { knock(620, .7, .55, .55, 0, .12); knock(1500, .6, .4, .22, .03, .10); };
const snap = () => { knock(2100, 3, .03, 1.1); knock(1100, 2, .05, .8, .025); knock(2900, 4, .02, .6, .05); tone(392, .3, .09, .12); tone(523, .45, .09, .24); };
const ouch = () => { if (!ac || !soundOn) return; const t = ac.currentTime, o = ac.createOscillator(), b = ac.createBiquadFilter(), a = ac.createGain(); o.type = 'sawtooth'; b.type = 'lowpass'; b.frequency.value = 1500; o.frequency.setValueAtTime(190, t); o.frequency.linearRampToValueAtTime(330, t + .18); o.frequency.linearRampToValueAtTime(240, t + .6); a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(.3, t + .05); a.gain.exponentialRampToValueAtTime(.001, t + .7); o.connect(b); b.connect(a); a.connect(bus); o.start(t); o.stop(t + .75); };

// ── The comb, cell by cell. warp(): the same as in hive_film.py ──
const warp = (x, y) => [x + 5 * Math.sin(y / 61 + .7) + 3 * Math.sin(x / 47 + y / 83), y + 5 * Math.sin(x / 73) + 3 * Math.sin(y / 39 + x / 95)];
function sheet() { const c = document.createElement('canvas'), k = Math.max(1, cv.width / W); c.width = W * k; c.height = H * k; const q = c.getContext('2d'); q.scale(k, k); return [c, q]; }
function build(r) {
  const at = { old: [], honey: [] }, mine = r.pieces.map(() => []), s = r.id % 97;
  for (let j = -1; j < 27; j++) for (let i = -1; i < 33; i++) {
    const x0 = (i + .5 * (j & 1)) * CELL * Math.sqrt(3), y0 = j * CELL * 1.5, [x, y] = warp(x0, y0), a = Math.atan2((y - CY) / RY, (x - CX) / RX), q = Math.hypot((x - CX) / RX, (y - CY) / RY);
    let n = -1, near = 46; r.pieces.forEach((p, k) => { const d = Math.hypot(p.x - x, p.y - y) + 6 * rough(x0 / 21 + y0 / 17, k + s); if (d < near && q > .76) { near = d; n = k; } });
    const body = q < .93 + .05 * rough((a + 4) * 2.3, s), neck = y < CY && Math.abs(x - CX) < RX * (.70 + .20 * y / CY) + 9 * rough(y / 30, s + 2);
    if (n < 0 && !body && !neck) continue;
    const hex = [0, 1, 2, 3, 4, 5].map(k => { const t = (60 * k + 30) * Math.PI / 180; return warp(x0 + CELL * 1.05 * Math.cos(t), y0 + CELL * 1.05 * Math.sin(t)); });
    if (n >= 0) mine[n].push(hex); else (r.honey.some(([hx, hy, hr]) => Math.hypot(hx - x, hy - y) < hr * 1.12 + 7 * rough(x0 / 19 + y0 / 23, s + 7)) ? at.honey : at.old).push(hex);
  }
  const clip = (q, cells) => { q.beginPath(); for (const h of cells) { h.forEach((p, i) => q[i ? 'lineTo' : 'moveTo'](p[0], p[1])); q.closePath(); } q.clip(); };
  const layer = (q, cells, p) => { if (!cells.length) return; q.save(); clip(q, cells); q.drawImage(p, 0, 0, W, H); q.restore(); };
  const [c, q] = sheet(); layer(q, at.old, pic.old); layer(q, at.honey, pic.honey); comb = c;
  wax = r.pieces.map((p, i) => { const [w, k] = sheet(); layer(k, mine[i], pic.fresh); return { ...p, pic: w }; });
}

// ── Bees: nine to a clump, each with a place of its own in it ──
const EACH = 9;
function swarm(r) { bees = []; r.bees.forEach(b => { for (let i = 0; i < EACH; i++) { const n = b.id * 31 + i * 7 + r.id % 89, e = { clump: b.id, n, a: hash(n) * 6.28, r: 35 * Math.sqrt((i + .6) / EACH), turn: hash(n + 3) * 6.28, lag: hash(n + 5) * .22, lift: 0 }; const t = goal(e, b, 0); e.x = t[0]; e.y = t[1]; bees.push(e); } }); }
const goal = (e, b, t) => { const a = e.a + .5 * Math.sin(t * .17 + e.n) + t * .03 * (hash(e.n + 9) < .5 ? -1 : 1), r = e.r * (1 + .22 * Math.sin(t * .31 + e.n * 2)); return [b.x + r * Math.cos(a), b.y + r * Math.sin(a)]; };
function crawl(d, t) {
  const r = act && act.r ? act.r.round : round, wild = r.hum > 2 && (!act || act.go > .25);
  for (const e of bees) {
    const b = r.bees.find(q => q.id === e.clump); if (!b) continue; if (act && act.r && act.go < e.lag + (act.news.act === 'puff' ? .25 : 0)) continue;
    let [x, y] = goal(e, b, t);
    if (wild) { const k = t * (1.6 + hash(e.n)) + e.n; x = CX + 300 * Math.sin(k * .9 + e.a) * Math.cos(k * .37); y = CY + 205 * Math.sin(k * 1.13 + e.n); }
    else if (buzz > .05 && mouse && hash(e.n + 2) < .35) { x = mouse.x + 46 * Math.cos(t * 9 + e.n); y = mouse.y + 40 * Math.sin(t * 11 + e.n); }
    const dx = x - e.x, dy = y - e.y, far = Math.hypot(dx, dy), v = Math.min(far * (wild || buzz > .05 ? 6 : 3.4), wild ? 620 : 420); e.lift = mix(e.lift, wild || buzz > .05 && far > 30 ? 1 : 0, 1 - Math.exp(-d * 6));
    if (far > .6) { e.x += dx / far * v * d; e.y += dy / far * v * d; }
    const want = far > 3 ? Math.atan2(dy, dx) : e.turn + .5 * Math.sin(t * .8 + e.n) * d; let k = want - e.turn; k = Math.atan2(Math.sin(k), Math.cos(k)); e.turn += k * (1 - Math.exp(-d * (far > 14 ? 9 : 1.6)));
  }
}
function bee(e, t) {
  const hot = Math.max(e.lift, round.hum > 1 ? .35 : 0), s = 1 + .22 * e.lift, flap = hot > .2 ? Math.sin(t * 90 + e.n) : 0; g.save();
  g.fillStyle = `rgba(20,9,2,${.38 - .16 * e.lift})`; g.beginPath(); g.ellipse(e.x + 2 + 9 * e.lift, e.y + 4 + 16 * e.lift, 15, 9, e.turn, 0, 6.3); g.fill();
  g.translate(e.x + .5 * Math.sin(t * 19 + e.n), e.y); g.rotate(e.turn); g.scale(s, s); g.drawImage(pic.bee, -23, -16, 46, 33.5);
  for (const k of [1, -1]) { g.save(); g.translate(2, k * 4); g.rotate(k * (-.20 - .75 * hot - .28 * flap * hot)); g.fillStyle = `rgba(236,232,214,${.42 - .14 * hot})`; g.strokeStyle = 'rgba(90,66,36,.45)'; g.lineWidth = .5; g.beginPath(); g.ellipse(-9.5, k * 1.5, 10.5, 3.7, k * .10, 0, 6.3); g.fill(); g.stroke(); g.restore(); }
  g.restore();
}

// ── Smoke ──
const soft = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const q = c.getContext('2d'), f = q.createRadialGradient(32, 32, 2, 32, 32, 32); f.addColorStop(0, 'rgba(226,222,212,.55)'); f.addColorStop(.5, 'rgba(214,209,198,.24)'); f.addColorStop(1, 'rgba(205,200,190,0)'); q.fillStyle = f; q.fillRect(0, 0, 64, 64); return c; })();
function puff(x, y) { for (let i = 0; i < 34; i++) { const a = Math.random() * 6.28, v = 40 + Math.random() * 210; smoke.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .85, r: 12 + Math.random() * 14, grow: 46 + Math.random() * 40, t: -Math.random() * .22, life: 1.1 + Math.random() * .9, k: Math.random() * 9 }); } }

// ── The pointer: a click blows smoke, a pull on pale wax takes it ──
const spot = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && round.digs_left > 0 && !act;
const under = p => { let n = null, d = 44; for (const w of wax) { const e = Math.hypot(w.x - p.x, w.y - p.y); if (!round.pieces.find(q => q.id === w.id).gone && e < d) { d = e; n = w; } } return n; };
cv.addEventListener('pointerdown', e => { audio(); mouse = spot(e); if (!playing()) return; e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (_) {} hold = { from: mouse, now: mouse, wax: under(mouse), id: e.pointerId }; });
cv.addEventListener('pointermove', e => {
  mouse = spot(e); if (!hold || e.pointerId !== hold.id) { cv.style.cursor = playing() && under(mouse) ? 'grab' : 'pointer'; return; }
  hold.now = mouse; if (hold.wax && Math.hypot(mouse.x - hold.from.x, mouse.y - hold.from.y) > 36) { const h = hold; hold = null; go({ piece: h.wax.id }, h); }
});
cv.addEventListener('pointerup', e => { if (!hold || e.pointerId !== hold.id) return; const h = hold; hold = null; if (Math.hypot(h.now.x - h.from.x, h.now.y - h.from.y) > 14 && h.wax) return say('Pull a little further to snap it off.'); const x = Math.round(h.from.x), y = Math.round(h.from.y); breath(); puff(x, y); go({ x, y }, h); });
cv.addEventListener('pointercancel', () => { hold = null; }); cv.addEventListener('pointerleave', () => { mouse = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function go(what, h) { const a = act = { t: 0, go: 0, h, piece: what.piece || 0 }; done(what).then(r => { if (r) { a.r = r; a.news = r.news; } else a.fail = true; }, () => { a.fail = true; }); }

// ── Time ──
function advance(d, t) {
  for (const s of smoke) { s.t += d; if (s.t < 0) continue; const f = Math.exp(-d * 2.6); s.vx *= f; s.vy = s.vy * f - 26 * d; s.x += (s.vx + 16 * Math.sin(s.k + s.t * 3)) * d; s.y += s.vy * d; s.r += s.grow * d * (1 - .5 * s.t / s.life); } smoke = smoke.filter(s => s.t < s.life);
  for (const b of bits) { b.t += d; b.vy += 720 * d; b.x += b.vx * d; b.y += b.vy * d; } bits = bits.filter(b => b.y < H + 20 && b.t < 3);
  if (mouse && round.open && (wisp += d) > .07) { wisp = 0; smoke.push({ x: mouse.x, y: mouse.y - 6, vx: (Math.random() - .5) * 8, vy: -30, r: 3, grow: 11, t: 0, life: .9, k: Math.random() * 9, thin: true }); }
  shake = Math.max(0, shake - d * 2.4); buzz = Math.max(0, buzz - d * .8); if (fly) { fly.t += d; if (fly.t > .95) fly = null; } crawl(d, t); humming(round.open || act ? (act && act.r ? act.r.round : round).hum + buzz : (round.hum > 2 ? 2.4 : null));
  const a = act; if (!a) return; a.t += d; if (a.fail) { act = null; return; } if (!a.r) return;
  if (!a.go) {
    if (a.news.why === 'snap') { const w = wax.find(q => q.id === a.piece); snap(); fly = { w, t: 0, n: a.r.round.got - 1, dx: a.h.now.x - a.h.from.x, dy: a.h.now.y - a.h.from.y }; w.n = fly.n; for (let i = 0; i < 16; i++) bits.push({ x: w.x + (Math.random() - .5) * 60, y: w.y + (Math.random() - .5) * 40, vx: (Math.random() - .5) * 90, vy: -Math.random() * 70, d: 1 + Math.random() * 2.6, t: 0 }); }
    if (a.news.why === 'sting') { ouch(); shake = 1; buzz = 1; } if (a.news.why === 'face') buzz = Math.max(buzz, .4);
  }
  a.go += d; if (a.go > (a.news.act === 'puff' ? 1.15 : 1.05)) { act = null; a.r.tell(); }
}

// ── Drawing ──
const shelf = n => [W - 62 - n * 76, H - 42];
function piece(w, x, y, s, turn) { g.save(); g.translate(x, y); g.rotate(turn); g.scale(s, s); g.drawImage(w.pic, -w.x, -w.y, W, H); g.restore(); }
function draw(now) {
  const t = now / 1000, k = cv.width / W; g.setTransform(k, 0, 0, k, 0, 0); g.fillStyle = '#1c1006'; g.fillRect(0, 0, W, H); if (!ok || !round || !comb) return;
  g.save(); g.translate(shake * 5 * Math.sin(t * 52), shake * 3 * Math.sin(t * 43)); g.drawImage(pic.back, 0, 0, W, H); const v = g.createRadialGradient(CX, CY - 30, 90, CX, CY, 440); v.addColorStop(0, 'rgba(22,11,3,.42)'); v.addColorStop(1, 'rgba(12,5,1,.86)'); g.fillStyle = v; g.fillRect(-10, -10, W + 20, H + 20);
  g.save(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 20 * k; g.shadowOffsetX = 9 * k; g.shadowOffsetY = 13 * k; g.drawImage(comb, 0, 0, W, H);
  const gone = id => round.pieces.find(q => q.id === id).gone || (act && act.r && act.news.why === 'snap' && act.piece === id);
  for (const w of wax) { if (gone(w.id)) continue; const h = hold && hold.wax === w ? hold : act && act.piece === w.id && !act.r ? act.h : null; let dx = 0, dy = 0; if (h) { dx = (h.now.x - h.from.x) * .22; dy = (h.now.y - h.from.y) * .22; } g.shadowBlur = (h ? 14 : 9) * k; g.shadowOffsetX = 5 * k; g.shadowOffsetY = 7 * k; piece(w, w.x + dx, w.y + dy, 1, dx * .006); }
  g.restore();
  const hot = mouse && playing() && !hold ? under(mouse) : null; if (hot) { g.save(); g.globalAlpha = .22; g.globalCompositeOperation = 'lighter'; piece(hot, hot.x, hot.y, 1, 0); g.restore(); }
  for (const e of bees) if (e.lift < .3) bee(e, t);
  for (const e of bees) if (e.lift >= .3) bee(e, t);
  g.save(); g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 8 * k; g.shadowOffsetY = 4 * k;
  const got = wax.filter(w => gone(w.id) && !(fly && fly.w === w)); got.forEach((w, i) => { const [x, y] = shelf(w.n === undefined ? i : w.n); piece(w, x, y, .78, .3 * (hash(w.id) - .5)); });
  if (fly) { const q = ease(clamp(fly.t / .9, 0, 1)), [x, y] = shelf(fly.n); piece(fly.w, mix(fly.w.x + fly.dx * .6, x, q), mix(fly.w.y + fly.dy * .6, y, q) - 46 * Math.sin(q * Math.PI), mix(1.06, .78, q), .3 * (hash(fly.w.id) - .5) * q + .5 * Math.sin(q * Math.PI)); } g.restore();
  for (const b of bits) { g.fillStyle = '#efd9a0'; g.beginPath(); g.ellipse(b.x, b.y, b.d, b.d * .7, b.t * 6, 0, 6.3); g.fill(); }
  for (const s of smoke) { if (s.t < 0) continue; const q = s.t / s.life; g.globalAlpha = (s.thin ? .55 : .95) * Math.min(1, s.t * 9) * (1 - q) ** 1.4; g.drawImage(soft, s.x - s.r, s.y - s.r, s.r * 2, s.r * 2); } g.globalAlpha = 1; g.restore();
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; hold = null; humming(null); return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; if (ok && !act && !fly) build(round); }
  if (ok && comb) advance(d, now / 1000); draw(now); requestAnimationFrame(frame);
}
window.BeeHive = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); else if (hum) { hum.o.forEach(o => o.stop()); hum = null; } } return soundOn; },
  /** Show this round. finish({piece} or {x, y}) settles one go and resolves with {round, news, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { act = hold = fly = comb = null; smoke = []; bits = []; shake = buzz = 0; load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); build(round); swarm(round); }); }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
