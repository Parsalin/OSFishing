// The glow grub game's view: a den of stones, a brass lamp, and what glows when it is covered (Gathering page,
// kind "lights"). Pictures: lsl/Meshes/Gather/grub_film.py. out() and place() are the same as in
// web/includes/LightsOut.php, which decides what a hand finds. Change both.
(function () {
'use strict';
const W = 700, H = 500, TICK = .05, FLAT = .743, LAMP = { x: 606, y: 366, w: 140, h: 245 };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;

// ── The rules ──
const wakes = (g, i, j) => g.wake + (j * 7 + i * 3) % 5 * 6;
const out = (g, i, j, n) => n >= wakes(g, i, j) && n < wakes(g, i, j) + g.stay;
function place(g, t) { let u = t % (2 * g.trip) / g.trip; if (u > 1) u = 2 - u; return [g.a[0] + (g.b[0] - g.a[0]) * u, g.a[1] + (g.b[1] - g.a[1]) * u]; }
if (typeof module !== 'undefined') { module.exports = { out, place }; return; }

// ── Pictures ──
const ART = '/img/gather/', V = '?v=1', pic = {}, NAMES = ['grub_lit', 'grub_dark', 'grub_lamp_on', 'grub_lamp_off', 'grub_g0', 'grub_g1', 'grub_m0', 'grub_m1', 'grub_clay', 'hush_hand'];
let ready = null;
const load = () => ready || (ready = Promise.all(NAMES.map(n => new Promise(ok => { const i = new Image(); i.onload = () => { pic[n] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => { const good = a.every(Boolean); if (!good) ready = null; return good; }));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'Stones by lamplight. Click the lantern to cover it and see what glows, then uncover it and click where a grub was.');
const veil = document.createElement('canvas'), q = veil.getContext('2d'); veil.width = W; veil.height = H;
let round = null, pending = [], dark = false, n = 0, lit = 1, hand = null, finished = null, lampSay = null, running = false, last = 0, ok = false, bits = [], motes = [], used = false, rung = {}, aim = { x: 350, y: 300 }, seen = [];
for (let i = 0; i < 26; i++) motes.push({ x: Math.random() * W, y: Math.random() * H, p: Math.random() * 6, s: .6 + Math.random() * 1.2 });
const sum = a => a.reduce((x, y) => x + y, 0);

// ── Sound: the lamp's click, a shimmer when one lights up, a pebble ──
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
function tone(f, sec, vol, x, rise = .15) {
  if (!ac || !soundOn) return;
  const t = ac.currentTime + .01, o = ac.createOscillator(), a = ac.createGain(), p = ac.createStereoPanner ? ac.createStereoPanner() : null; o.frequency.value = f; a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(vol, t + rise); a.gain.exponentialRampToValueAtTime(.0006, t + sec);
  o.connect(a); if (p) { p.pan.value = clamp((x - W / 2) / W * 1.4, -.8, .8); a.connect(p); p.connect(bus); } else a.connect(bus); o.start(t); o.stop(t + sec + .05);
}
const clink = () => { knock(2900, 9, .05, 1.1); knock(4700, 14, .16, .7, .012); knock(1300, 4, .05, .7, .05); };

// ── Hands and lamp ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: clamp((e.clientX - b.left) / b.width * W, 0, W), y: clamp((e.clientY - b.top) / b.height * H, 0, H) }; };
const onLamp = p => Math.abs(p.x - LAMP.x) < LAMP.w * .62 && Math.abs(p.y - LAMP.y) < LAMP.h * .54;
cv.addEventListener('pointermove', e => { aim = at(e); cv.style.cursor = ok && round && round.open ? onLamp(aim) || !dark ? 'pointer' : 'default' : 'default'; });
cv.addEventListener('pointerdown', e => {
  audio(); aim = at(e); if (!ok || !round || !round.open || hand) return;
  if (onLamp(aim)) return toggle();
  if (dark) return say('You can\'t see your hands in the dark. Uncover the lantern first.');
  reach(Math.round(aim.x), Math.round(aim.y));
});
cv.addEventListener('contextmenu', e => e.preventDefault());
function toggle() {
  used = true; clink();
  if (!dark) { dark = true; n = 0; rung = {}; say('Wait for the glow. Grubs brighten and dim, as if they breathe.'); }
  else { dark = false; pending.push(Math.max(1, Math.floor(n))); say('Now reach for where one was.'); }
  lampSay(dark);
}
function say(t) { if (talk) talk(t); }
let talk = null;
function reach(x, y) {
  const h = hand = { x, y, t: 0, got: null, back: 0 }; const sent = pending; pending = [];
  setTimeout(() => { knock(900, 2, .06, .9); knock(1900, 3, .05, .5, .09); knock(600, 2, .08, .5, .17); for (let i = 0; i < 9; i++) { const a = Math.random() * 6.3; bits.push({ x: x + Math.cos(a) * 12, y: y + Math.sin(a) * 8, z: 2, vx: Math.cos(a) * 45, vy: Math.sin(a) * 26, vz: 30 + Math.random() * 60, s: 1.5 + Math.random() * 2.4, t: 0 }); } }, 380);
  finished(sent.join(','), x, y).then(r => { if (r) { h.got = r; } else { pending = sent.concat(pending); hand = null; } }, () => { pending = sent.concat(pending); hand = null; });
}

// ── Time ──
function glows() {            // what glows now: [x, y, how bright, kind, turn]
  if (!dark) return seen;
  const j = round.darks.length + pending.length, t = sum(round.darks) + sum(pending) + n, list = [];
  round.grubs.forEach((b, i) => {
    if (round.gone.includes(i) || !out(b, i, j, n)) return;
    const w = wakes(b, i, j), s = n - w, [x, y] = place(b, t), beat = (1.9 + i * .23) / TICK, br = .5 - .5 * Math.cos(s / beat * 6.283);
    if (!rung[i]) { rung[i] = 1; tone([784, 932, 1047, 1245][i], 1.5, .16, x, .25); tone([1568, 1865, 2093, 2489][i], 1.0, .05, x, .35); }
    list.push([x, y, Math.min(1, s / 14, (b.stay - s) / 14) * (.20 + .80 * br), 'grub', Math.atan2((b.b[1] - b.a[1]) / FLAT, b.b[0] - b.a[0]), i, t]);
  });
  round.moss.forEach((m, i) => { const a = clamp((n - 6 - i * 5) / 22, 0, 1) * .74; if (a > 0) list.push([m[0], m[1], a, 'moss', 0, i, 0]); });
  return seen = list;
}
function advance(d) {
  for (const b of bits) { b.t += d; b.x += b.vx * d; b.y += b.vy * d; b.z = Math.max(0, b.z + b.vz * d); b.vz -= 330 * d; if (b.z === 0) b.vx = b.vy = 0; } bits = bits.filter(b => b.t < 1.3);
  lit = clamp(lit + (dark ? -d / .28 : d / .4), 0, 1); if (dark && ok) n += d / TICK;
  if (hand) {
    const h = hand; h.t += d;
    if (h.got && h.t > .75) { if (!h.back) { h.back = .0001; if (h.got.n) { tone(659, .5, .2, h.x, .02); tone(988, .7, .16, h.x, .1); } else if (h.got.find) { tone(440, .5, .2, h.x, .02); tone(554, .7, .16, h.x, .1); } } h.back += d / .55; if (h.back >= 1) { hand = null; h.got.tell(); } }
  }
}

// ── Drawing ──
function halo(c, x, y, r, rgb, a) { const G = c.createRadialGradient(x, y, 0, x, y, r); G.addColorStop(0, `rgba(${rgb},${a})`); G.addColorStop(.35, `rgba(${rgb},${a * .42})`); G.addColorStop(1, `rgba(${rgb},0)`); c.fillStyle = G; c.fillRect(x - r, y - r, r * 2, r * 2); }
function sprite(im, x, y, w, turn = 0, a = 1) { const h = w * im.height / im.width; g.save(); g.globalAlpha = a; g.translate(x, y); g.rotate(turn); g.drawImage(im, -w / 2, -h / 2, w, h); g.restore(); }
function draw(now) {
  const t = now / 1000; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.globalAlpha = 1; g.fillStyle = '#050607'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  const L = ease(lit), flick = 1 + .018 * Math.sin(t * 9.1) + .014 * Math.sin(t * 14.7 + 1);
  const list = glows(), A = 1 - L;
  if (A > .01) {                                          // what glows lights up the stone round it
    q.globalCompositeOperation = 'source-over'; q.clearRect(0, 0, W, H); for (const b of list) halo(q, b[0], b[1], b[3] === 'moss' ? 88 : 104, '255,255,255', clamp(b[2] * 1.15, 0, 1));
    q.globalCompositeOperation = 'source-in'; q.drawImage(pic.grub_dark, 0, 0, W, H); g.globalAlpha = A; g.drawImage(veil, 0, 0); g.globalAlpha = 1;
  }
  if (L > .005) {
    g.globalAlpha = L; g.drawImage(pic.grub_lit, 0, 0, W, H);
    round.moss.forEach((m, i) => { g.globalAlpha = L; halo(g, m[0] + 3, m[1] + 4, 34, '8,6,3', .5); sprite(pic['grub_m' + i % 2], m[0], m[1], 62, i * 1.9, L); });
    const C = round.clay; if (C && !round.took) { g.globalAlpha = L; halo(g, C.at[0] + 4, C.at[1] + 6, 46, '8,6,3', .6); sprite(pic.grub_clay, C.at[0], C.at[1], 68, 0, L); }
    g.globalAlpha = 1; g.globalCompositeOperation = 'multiply'; const G = g.createRadialGradient(LAMP.x - 90, LAMP.y - 10, 60, LAMP.x - 130, LAMP.y - 20, 640 * flick); G.addColorStop(0, `rgba(255,246,222,${L})`); G.addColorStop(.45, `rgba(226,186,132,${L})`); G.addColorStop(1, `rgba(74,50,38,${L})`); g.fillStyle = G; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'lighter';
    halo(g, LAMP.x, LAMP.y + 4, 250 * flick, '255,168,74', .20 * L); for (const m of motes) { const x = (m.x + t * 5 * m.s + Math.sin(t * .5 + m.p) * 14) % W, y = m.y + Math.sin(t * .3 + m.p * 2) * 18, r = Math.hypot(x - LAMP.x, y - LAMP.y); if (r < 330) { g.globalAlpha = L * (1 - r / 330) * (.3 + .25 * Math.sin(t + m.p)); g.fillStyle = '#ffdca0'; g.fillRect(x, y, m.s * 1.5, m.s * 1.5); } } g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
  }
  const soft = 3.2 * cv.width / W;                        // a blur: the shape doesn't tell moss from grub, the breathing does
  if (A > .01) for (const b of list) {
    const a = b[2] * A; g.globalCompositeOperation = 'lighter';
    if (b[3] === 'grub') { halo(g, b[0], b[1], 42, '70,255,205', a * .7); g.save(); g.filter = 'blur(' + soft + 'px)'; sprite(pic[Math.floor(b[6] / 9) % 2 ? 'grub_g1' : 'grub_g0'], b[0], b[1], 50, b[4] + 1.57 + Math.sin(b[6] * .12) * .12, clamp(a * 1.1, 0, 1)); g.restore(); }
    else { halo(g, b[0], b[1], 42, '70,255,205', a * .7); g.save(); g.filter = 'blur(' + soft + 'px)'; g.fillStyle = `rgba(150,255,222,${a * .75})`; g.translate(b[0], b[1]); g.rotate(b[5] * 1.9); g.beginPath(); g.ellipse(-4, 0, 15, 9, .3, 0, 6.3); g.ellipse(9, 3, 9, 7, 0, 0, 6.3); g.fill(); g.restore(); }
    g.globalCompositeOperation = 'source-over';
  }
  for (const b of bits) { g.globalAlpha = clamp(2.4 - b.t * 2, 0, 1) * L; g.fillStyle = '#8d7a62'; g.beginPath(); g.ellipse(b.x, b.y - b.z, b.s, b.s * .75, 0, 0, 6.3); g.fill(); } g.globalAlpha = 1;
  // The lamp, and a ring of light round it until it has been used once
  g.globalAlpha = .55; halo(g, LAMP.x, LAMP.y + LAMP.h * .45, 84, '0,0,0', .9 * L); g.globalAlpha = 1;
  if (L < 1) { g.save(); g.filter = 'brightness(.34)'; g.drawImage(pic.grub_lamp_off, LAMP.x - LAMP.w / 2, LAMP.y - LAMP.h / 2, LAMP.w, LAMP.h); g.restore(); g.globalCompositeOperation = 'lighter'; halo(g, LAMP.x, LAMP.y - 34, 26, '255,120,30', (.20 + .07 * Math.sin(t * 2)) * A); g.globalCompositeOperation = 'source-over'; }
  if (L > 0) { g.globalAlpha = L; g.drawImage(pic.grub_lamp_on, LAMP.x - LAMP.w / 2, LAMP.y - LAMP.h / 2, LAMP.w, LAMP.h); g.globalCompositeOperation = 'lighter'; halo(g, LAMP.x, LAMP.y + 20, 74 * flick, '255,180,90', .42 * L); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; }
  if (round.open && !used && !dark) { const u = t * .7 % 1; g.strokeStyle = `rgba(255,214,140,${.75 * (1 - u)})`; g.lineWidth = 3; g.beginPath(); g.ellipse(LAMP.x, LAMP.y + 6, 74 + u * 26, 118 + u * 26, 0, 0, 6.3); g.stroke(); }
  if (hand) {                                              // in from below, rummage, and back with it
    const h = hand, u = ease(clamp(h.t / .38, 0, 1)) * (1 - ease(clamp(h.back, 0, 1))), x = mix(h.x + 60, h.x, u) + (h.back ? 0 : Math.sin(h.t * 17) * 3.5 * u), y = mix(H + 190, h.y + 62, u), w = 176, im = pic.hush_hand, k = w * im.height / im.width; g.save(); g.filter = 'brightness(1.05) sepia(.25)'; g.translate(x, y); g.rotate((350 - h.x) * .0006); g.drawImage(im, -w * .5, -k * .33, w, k);
    const cut = im.height * .93; g.drawImage(im, 0, cut, im.width, im.height * .05, -w * .5, k * .595, w, H); g.restore();      // the arm goes on, out of the picture
    if (h.back && h.got) { const f = clamp(1.4 - h.back, 0, 1); if (h.got.n) { g.globalCompositeOperation = 'lighter'; halo(g, x, y - 50, 46, '70,255,205', .5 * f); g.globalCompositeOperation = 'source-over'; sprite(pic.grub_g0, x, y - 50, 58, .4, f); } else if (h.got.find) sprite(pic.grub_clay, x, y - 48, 64, 0, f); }
  }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; return; }
  const d = clamp((now - last) / 1000, .001, .25); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  advance(d); draw(now); requestAnimationFrame(frame);
}
window.GrubDen = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** Show this round. done(darks, x, y) settles a reach, resolves with {n, find, tell()}: tell is called when the hand is back.
   *  lamp(dark) hears of every click on the lamp. */
  show(r, done, lamp, words) {
    finished = done; lampSay = lamp; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { pending = []; dark = false; n = 0; lit = 1; hand = null; bits = []; seen = []; load().then(good => { ok = good; if (!good) say('The pictures did not load. Close this and open it again.'); }); }
    if (!r.open && dark) { dark = false; lamp(false); }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
