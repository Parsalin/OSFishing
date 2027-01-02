// The herb game's view: a tangled patch, and a cut sprig to compare with (Gathering page, kind "match").
// Pictures: lsl/Meshes/Gather/herb_film.py. Which sprigs are right is decided by the server (web/includes/LookAlike.php):
// the page gets what can be seen from above, and an underside only once its leaf has been turned.
(function () {
'use strict';
const W = 700, H = 500, CW = 224, CH = 136, HOLD = .55, TAP = .22, BIG = 1.13;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = { leaves: 'herb_leaves', soil: 'herb_soil', open: 'herb_snips_open', shut: 'herb_snips_shut' };
let ready = null, dark = null;
const load = () => ready || (ready = Promise.all(Object.entries(FILES).map(([k, n]) => new Promise(ok => { const i = new Image(); i.onload = () => { pic[k] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => {
  const good = a.every(Boolean); if (!good) { ready = null; return false; }
  dark = document.createElement('canvas'); dark.width = pic.leaves.width; dark.height = pic.leaves.height; const q = dark.getContext('2d'); q.drawImage(pic.leaves, 0, 0); q.globalCompositeOperation = 'source-in'; q.fillStyle = '#060803'; q.fillRect(0, 0, dark.width, dark.height); return true; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'A patch of herbs, and a cut sprig of the right one. Hold on a sprig to turn a leaf over. Click one to snip it.');
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, hold = null, mouse = null, bits = [], sprigs = [], sample = null, got = [], flash = 0, glow = 0;

// ── Sound: leaves, a snip, a sting ──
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
const rustle = () => { for (let i = 0; i < 6; i++) knock(2600 + Math.random() * 2600, 1.2, .05 + Math.random() * .05, .16 + Math.random() * .14, i * .045 + Math.random() * .03, .012); };
const snip = () => { knock(5200, 5, .05, .5, 0, .03); knock(3300, 7, .03, 1.2, .09); knock(1500, 3, .05, .7, .095); };
const chime = () => { tone(440, .35, .10, .25); tone(660, .5, .10, .37); };
const ouch = () => { knock(6200, 1, .30, .5, .10, .05); knock(3900, 2, .18, .35, .14, .03); };

// ── A sprig: where its leaves sit. Lies along +X, its foot at -60, its tip at 50 ──
const LEN = 58;
function grow(p, n) {
  const r = k => hash(n * 3.7 + k), L = [], bend = (r(1) - .5) * 22, at = x => { const t = (x + 60) / 110; return [x, bend * Math.sin(t * Math.PI * .9)]; };
  const put = (x, side, size, k, i) => L.push({ x, side, size: size * (.93 + .14 * r(k)), a: side * (58 + 9 * (r(k + 1) - .5) - (x + 30) * .14), dim: .20 * r(k + 2), i });
  if (p.pairs) for (let i = 0; i < 3; i++) { const x = -32 + i * 31 + 3 * (r(i + 20) - .5), s = [50, 51, 41][i]; put(x, -1, s, 30 + i * 9, L.length); put(x, 1, s, 34 + i * 9, L.length); }
  else for (let i = 0; i < 6; i++) put(-39 + i * 15.5, i % 2 ? 1 : -1, [48, 50, 51, 49, 43, 37][i], 30 + i * 9, L.length);
  L.push({ x: 46, side: 0, size: 38, a: (r(9) - .5) * 14, dim: .05, i: L.length });
  return { ...p, leaves: L, at, flip: p.pairs ? 2 : 2, lift: p.turned ? 1 : 0, n };
}
/** f: 1 its face is up, -1 its back. */
function leaf(src, col, row, l, pos, f, big, dx = 0, dy = 0) {
  const k = l.size * big / (CW * .88); g.save(); g.translate(pos[0] + dx, pos[1] + dy); g.rotate(l.a * Math.PI / 180); g.scale(k, k * Math.max(.06, Math.abs(f)) * (f < 0 ? -1 : 1)); g.drawImage(src, col * CW, row * CH, CW, CH, -CW * .07, -CH / 2, CW, CH); g.restore();
}
function sprig(s, t, o = {}) {
  const sway = o.still ? 0 : .012 * Math.sin(t * .9 + s.n) + .006 * Math.sin(t * 2.1 + s.n * 2), turn = (s.turn || 0) * Math.PI / 180 + sway; g.save(); g.translate(o.x === undefined ? s.x : o.x, o.y === undefined ? s.y : o.y); g.rotate(turn + (o.spin || 0)); g.scale(o.k || BIG, o.k || BIG); g.globalAlpha = o.fade === undefined ? 1 : o.fade;
  const c = Math.cos(-turn - (o.spin || 0)), q = Math.sin(-turn - (o.spin || 0)), drop = o.drop || 7, sx = (4 * c - drop * q), sy = (4 * q + drop * c), alpha = g.globalAlpha;
  const order = [...s.leaves].sort((a, b) => (a.i === s.flip) - (b.i === s.flip) || a.size - b.size);
  const look = l => { const f = l.i === s.flip ? 1 - 2 * ease(s.lift) : 1, back = f < 0; return [l, f, back ? (s.under === undefined ? 2 : s.under ? 1 : 2) : 0, l.i === s.flip ? 1 + .20 * Math.min(1, s.lift * 2) : 1]; };
  g.globalAlpha = alpha * .5; for (const l of order) { const [, f, , b] = look(l), up = l.i === s.flip ? 1 + Math.sin(Math.PI * Math.min(1, s.lift)) * 1.2 : 1; leaf(dark, s.tooth, 0, l, s.at(l.x), f, b * 1.03, sx * up, sy * up); }
  g.globalAlpha = alpha; const stem = w => { g.beginPath(); for (let i = 0; i <= 12; i++) { const x = -60 + 108 * i / 12, [a, b] = s.at(x); g[i ? 'lineTo' : 'moveTo'](a, b); } g.lineWidth = w; g.stroke(); }; g.lineCap = 'round';
  g.strokeStyle = 'rgba(5,7,3,.45)'; g.save(); g.translate(sx * .6, sy * .6); stem(5); g.restore(); g.strokeStyle = s.red ? '#4c1418' : '#3f5322'; stem(5.6); g.strokeStyle = s.red ? '#a33f3d' : '#86a04c'; stem(3.6); g.strokeStyle = s.red ? 'rgba(232,150,132,.55)' : 'rgba(214,228,150,.55)'; g.save(); g.translate(0, -.8); stem(1); g.restore();
  for (const l of order) { const [, f, row, b] = look(l); leaf(pic.leaves, s.tooth, row, l, s.at(l.x), f, b); if (l.dim > .02) { g.globalAlpha = alpha * l.dim; leaf(dark, s.tooth, row, l, s.at(l.x), f, b); g.globalAlpha = alpha; } }
  if (o.hot) { g.globalCompositeOperation = 'lighter'; g.globalAlpha = o.hot; for (const l of order) { const [, f, row, b] = look(l); leaf(pic.leaves, s.tooth, row, l, s.at(l.x), f, b); } g.globalCompositeOperation = 'source-over'; }
  g.restore();
}
function build(r) {
  sprigs = r.sprigs.map(p => grow(p, p.look)); sample = grow({ ...r.sample, turned: 1, turn: -24 }, 77); got = sprigs.filter(s => s.cut && s.right);
}
/** What the server told us since: new undersides, cuts, and at the end which ones were right. */
function learn(r) { for (const p of r.sprigs) { const s = sprigs.find(q => q.id === p.id); if (s) { if (s.lift < 1 && p.under !== undefined) s.under = p.under; Object.assign(s, { turned: p.turned, cut: p.cut, right: p.right, under: p.under }); } } }

// ── The cloth the cut sprig lies on ──
let cloth = null;
function linen() {
  const c = document.createElement('canvas'); c.width = 420; c.height = 340; const q = c.getContext('2d'); q.fillStyle = '#c9bb9c'; q.fillRect(0, 0, 420, 340);
  for (let i = 0; i < 420; i += 3) { q.fillStyle = `rgba(${hash(i) < .5 ? '70,52,28' : '255,246,224'},${.05 + .10 * hash(i + 3)})`; q.fillRect(i, 0, 1.6, 340); } for (let i = 0; i < 340; i += 3) { q.fillStyle = `rgba(${hash(i + 9) < .5 ? '70,52,28' : '255,246,224'},${.05 + .10 * hash(i + 5)})`; q.fillRect(0, i, 420, 1.6); }
  const f = q.createLinearGradient(0, 0, 420, 340); f.addColorStop(0, 'rgba(255,244,214,.22)'); f.addColorStop(.48, 'rgba(60,40,18,.10)'); f.addColorStop(.52, 'rgba(255,244,214,.12)'); f.addColorStop(1, 'rgba(40,26,10,.34)'); q.fillStyle = f; q.fillRect(0, 0, 420, 340);
  q.strokeStyle = 'rgba(92,66,36,.5)'; q.setLineDash([7, 5]); q.lineWidth = 1.5; q.strokeRect(11, 11, 398, 318); cloth = c;
}
const SAMPLE = [100, 398];
const shelf = i => [44 + i * 56, 473];

// ── The pointer: hold to turn a leaf, click to cut ──
const spot = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && round.digs_left > 0 && !act;
const under = p => { let n = null, d = 64; for (const s of sprigs) { const e = Math.hypot(s.x - p.x, s.y - p.y); if (!s.cut && e < d) { d = e; n = s; } } return n; };
cv.addEventListener('pointerdown', e => { audio(); mouse = spot(e); if (!playing()) return; e.preventDefault(); const s = under(mouse); if (!s) return; try { cv.setPointerCapture(e.pointerId); } catch (_) {} hold = { s, t: 0, id: e.pointerId, from: mouse, can: !s.turned && round.turns > 0, said: false }; });
cv.addEventListener('pointermove', e => { mouse = spot(e); if (hold && e.pointerId === hold.id && Math.hypot(mouse.x - hold.from.x, mouse.y - hold.from.y) > 40) letGo(); cv.style.cursor = playing() && under(mouse) ? 'pointer' : 'default'; });
function letGo() { hold = null; }
cv.addEventListener('pointerup', e => {
  if (!hold || e.pointerId !== hold.id) return; const h = hold; hold = null;
  if (h.t < TAP || !h.can && !h.said) { snip(); go(h.s, true); } else if (h.can) say('Hold a little longer to turn the leaf.');
});
cv.addEventListener('pointercancel', letGo); cv.addEventListener('pointerleave', () => { if (!hold) mouse = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
function go(s, cut) { const a = act = { t: 0, go: 0, s, cut }; done({ sprig: s.id, cut: cut ? 1 : 0 }).then(r => { if (r) { a.r = r; a.news = r.news; } else a.fail = true; }, () => { a.fail = true; }); }

// ── Time ──
function advance(d) {
  for (const b of bits) { b.t += d; b.vy += 300 * d; b.vx *= Math.exp(-d * 1.5); b.x += (b.vx + 18 * Math.sin(b.t * 7 + b.k)) * d; b.y += b.vy * d * .7; b.a += b.w * d; } bits = bits.filter(b => b.t < b.life);
  flash = Math.max(0, flash - d * 1.6); glow = round.open ? 0 : Math.min(1, glow + d * 1.2);
  if (hold) {
    hold.t += d;
    if (hold.can) { const q = clamp((hold.t - TAP * .6) / (HOLD - TAP * .6), 0, 1); hold.s.lift = .42 * q; if (q >= 1) { const s = hold.s; hold = null; rustle(); go(s, false); } }
    else if (hold.t > HOLD && !hold.said) { hold.said = true; say(hold.s.turned ? 'You have looked at that one. Click to snip it.' : 'No more turning: the leaves are wilting.'); }
  }
  const busy = act && !act.cut ? act.s : hold && hold.can ? hold.s : null;
  for (const s of sprigs) if (s !== busy) { const to = s.turned || (!round.open && s.cut && s.under !== undefined) ? 1 : 0; s.lift += clamp(to - s.lift, -d * 3, d * 3); }
  const a = act; if (!a) return; a.t += d; if (a.fail) { act = null; return; } if (!a.r) { if (!a.cut) a.s.lift = Math.min(.46, a.s.lift + d); return; }
  if (!a.go) {
    learn(a.r.round);
    if (a.cut) { const f = foot(a.s); for (let i = 0; i < 9; i++) bits.push({ x: f[0], y: f[1], vx: (Math.random() - .5) * 130, vy: -50 - Math.random() * 90, a: Math.random() * 6, w: (Math.random() - .5) * 9, s: .05 + Math.random() * .06, t: 0, k: i, life: .8 + Math.random() * .7 }); if (a.news.why === 'herb') chime(); if (a.news.why === 'nettle') { ouch(); flash = 1; } a.n = got.length; }
  }
  a.go += d; if (!a.cut) a.s.lift = Math.max(a.s.lift, Math.min(1, .46 + a.go * 1.5));
  if (a.go > (a.cut ? 1.15 : .75)) { if (a.cut && a.s.right) got.push(a.s); act = null; a.r.tell(); }
}
const foot = s => { const r = s.turn * Math.PI / 180, [x, y] = s.at(-54).map(v => v * BIG); return [s.x + x * Math.cos(r) - y * Math.sin(r), s.y + x * Math.sin(r) + y * Math.cos(r)]; };

// ── Drawing ──
function snips(x, y, a, shut, fade) { const p = shut ? pic.shut : pic.open, h = 150, w = h * p.width / p.height; g.save(); g.globalAlpha = fade; g.translate(x, y); g.rotate(a); g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 9; g.shadowOffsetX = 6; g.shadowOffsetY = 9; g.drawImage(p, -w / 2, -h * .10, w, h); g.restore(); }
function draw(now) {
  const t = now / 1000, k = cv.width / W; g.setTransform(k, 0, 0, k, 0, 0); g.globalAlpha = 1; g.fillStyle = '#17100a'; g.fillRect(0, 0, W, H); if (!ok || !round || !sample) return;
  g.save(); if (flash) g.translate(6 * flash * Math.sin(t * 55), 3 * flash * Math.sin(t * 47)); g.drawImage(pic.soil, -6, -4, W + 12, H + 8);
  for (const s of sprigs) if (s.cut) { const [x, y] = foot(s), r = s.turn * Math.PI / 180; g.save(); g.translate(x, y); g.rotate(r); g.strokeStyle = s.red ? '#7a2c2c' : '#647a38'; g.lineWidth = 5; g.lineCap = 'round'; g.beginPath(); g.moveTo(-6, 0); g.lineTo(3, 0); g.stroke(); g.fillStyle = '#cfd6a4'; g.beginPath(); g.ellipse(4, 0, 1.5, 2.4, 0, 0, 6.3); g.fill(); g.restore(); }
  const a = act, cutting = a && a.cut ? a.s : null, hot = mouse && playing() ? (hold ? hold.s : under(mouse)) : null;
  for (const s of sprigs) { if (s.cut || s === cutting || (hold && hold.s === s)) continue; if (glow && s.right) { g.save(); g.globalAlpha = .42 * glow; const f = g.createRadialGradient(s.x, s.y, 10, s.x, s.y, 88); f.addColorStop(0, '#ffe9a0'); f.addColorStop(1, 'rgba(255,233,160,0)'); g.fillStyle = f; g.fillRect(s.x - 90, s.y - 90, 180, 180); g.restore(); } sprig(s, t, { hot: s === hot ? .16 : 0, fade: !round.open && !s.right ? 1 - .45 * glow : 1 }); }
  if (hold) sprig(hold.s, t, { hot: .16 });
  const v = g.createRadialGradient(W / 2, H / 2, 210, W / 2, H / 2, 470); v.addColorStop(0, 'rgba(8,8,2,0)'); v.addColorStop(1, 'rgba(8,8,2,.55)'); g.fillStyle = v; g.fillRect(-8, -8, W + 16, H + 16);
  g.save(); g.translate(SAMPLE[0], SAMPLE[1] + 16); g.rotate(-.045); g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 14 * k; g.shadowOffsetX = 5 * k; g.shadowOffsetY = 7 * k; g.drawImage(cloth, -106, -86, 212, 172); g.restore();
  sprig(sample, t, { x: SAMPLE[0] + 6, y: SAMPLE[1] - 4, k: 1.06, still: true, drop: 4 });
  got.forEach((s, i) => { const [x, y] = shelf(i); sprig(s, t, { x, y, k: .40, spin: -s.turn * Math.PI / 180 - .2, still: true, drop: 6 }); });
  if (cutting) {
    const q = a.r ? a.go : 0, f = foot(cutting), r = cutting.turn * Math.PI / 180;
    if (!a.r || q < .12) sprig(cutting, t, { hot: .16 });
    else if (cutting.right) { const e = ease(clamp((q - .12) / .9, 0, 1)), [x, y] = shelf(a.n); sprig(cutting, t, { x: mix(cutting.x, x, e), y: mix(cutting.y, y, e) - 60 * Math.sin(e * Math.PI), k: mix(BIG, .40, e), spin: (-r - .2) * e, still: true, drop: 7 + 14 * Math.sin(e * Math.PI) }); }
    else { const e = clamp((q - .12) / .9, 0, 1); sprig(cutting, t, { x: cutting.x + 26 * e * Math.cos(r), y: cutting.y + 26 * e * Math.sin(r) + 30 * e * e, spin: .5 * e, fade: 1 - ease(clamp(e * 1.3 - .3, 0, 1)), still: true }); }
    snips(f[0], f[1], r + Math.PI / 2 + Math.PI, a.t > .11, a.r ? 1 - clamp((q - .25) / .25, 0, 1) : 1);
  }
  for (const b of bits) { g.save(); g.globalAlpha = Math.min(1, (b.life - b.t) * 3); g.translate(b.x, b.y); g.rotate(b.a); g.scale(b.s, b.s * (.35 + .65 * Math.abs(Math.sin(b.t * 6 + b.k)))); g.drawImage(pic.leaves, 0, 0, CW, CH, -CW / 2, -CH / 2, CW, CH); g.restore(); }
  if (hold && hold.can && hold.t > TAP * .6) { const q = clamp((hold.t - TAP * .6) / (HOLD - TAP * .6), 0, 1); g.strokeStyle = 'rgba(255,246,214,.85)'; g.lineWidth = 3; g.lineCap = 'round'; g.beginPath(); g.arc(hold.from.x, hold.from.y, 20, -Math.PI / 2, -Math.PI / 2 + q * 6.283); g.stroke(); }
  if (flash) { g.fillStyle = `rgba(190,40,20,${.22 * flash})`; g.fillRect(-8, -8, W + 16, H + 16); } g.restore();
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; hold = null; return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok && sample) advance(d); draw(now); requestAnimationFrame(frame);
}
window.HerbPatch = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. finish({sprig, cut}) settles one go and resolves with {round, news, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { act = hold = sample = null; bits = []; flash = glow = 0; load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); if (!cloth) linen(); build(round); }); }
    else if (sample) learn(r);
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
