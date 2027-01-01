// The leech game's view: a bare foot in the dark water of a bog, and what comes swimming (Gathering page, kind "still").
// Pictures: lsl/Meshes/Gather/bog_film.py. What happens comes from the server (web/includes/HoldStill.php): the page
// shows the shadows and how fat the settled ones are. Time only goes by while the pointer rests still on the foot.
(function () {
'use strict';
const W = 700, H = 500, FOOT = { x: 134, y: 130, w: 360, h: 470 }, MID = { x: 352, y: 232 }, MOMENT = 2.1, STIR = 18;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t;
const ART = '/img/gather/', V = '?v=1', pic = {}, FILES = { bank: 'bog_bank', foot: 'bog_foot', clay: 'rope_clay' };
let ready = null;
const load = () => ready || (ready = Promise.all(Object.entries(FILES).map(([k, n]) => new Promise(ok => { const i = new Image(); i.onload = () => { pic[k] = i; ok(true); }; i.onerror = () => ok(false); i.src = ART + n + '.webp' + V; }))).then(a => {
  const good = a.every(Boolean); if (!good) { ready = null; return false; }
  const c = pic.deep = document.createElement('canvas'), x = c.getContext('2d'); c.width = pic.foot.width; c.height = pic.foot.height;       // the foot as the bog colours it
  x.drawImage(pic.foot, 0, 0); x.globalCompositeOperation = 'source-atop'; const q = x.createLinearGradient(0, 0, 0, c.height * .56); q.addColorStop(0, 'rgba(66,60,24,.66)'); q.addColorStop(.7, 'rgba(74,66,30,.52)'); q.addColorStop(1, 'rgba(74,66,30,0)'); x.fillStyle = q; x.fillRect(0, 0, c.width, c.height); return true;
}));

const cv = document.createElement('canvas'), g = cv.getContext('2d'); cv.className = 'sw-water'; cv.tabIndex = 0; cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', 'Your bare foot in dark water, with leeches about. Rest the pointer on your foot, or hold the space bar, and keep still.');
// hold: the pointer on the foot: since when, and where it came to rest. wait: this moment so far (0..1).
let round = null, done = null, talk = null, ok = false, running = false, last = 0, act = null, all = [], rings = [], drops = [], up = 0, hold = null, key = false, wait = 0, twitch = 0, calm = 0;

// ── Sound: bog water, a tickle, a pop ──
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
const plop = (v = .22, f = 260) => { tone(f + Math.random() * 60, .12, v, 0, f * 2.1); knock(700, 1.5, .09, v); };
const gush = () => { knock(620, .6, .5, .8, 0, .05); knock(1900, .6, .6, .22, .06, .08); for (let i = 0; i < 9; i++) tone(380 + Math.random() * 500, .08, .08, .2 + Math.random(), 900 + Math.random() * 400); };
const tickle = () => { for (let i = 0; i < 7; i++) knock(2300 + 160 * i, 7, .014, .22, i * .04); tone(196, .35, .07, .05, 150); };
const pluck = w => { knock(420, 2, .05, .9, w, .004); tone(240, .09, .22, w, 620); };

// ── Who is about ──
const SEATS = [[336, 214, -.35], [374, 250, .42], [343, 296, .12]], FAR = [0, 104, 178, 256];
const way = s => Math.PI + s.side / 359 * Math.PI, place = s => { const a = way(s), r = FAR[Math.min(3, s.far)]; return [MID.x + r * 1.18 * Math.cos(a), MID.y - 10 + r * .84 * Math.sin(a)]; };
const LONG = [36, 45, 58], FAT = [6.2, 9.4, 14.5];
function sync(r, jump) {
  const seen = new Set();
  for (const s of r.shadows) { seen.add(s.id); let o = all.find(x => x.id === s.id); const [x, y] = place(s); if (!o) { const a = way(s), d = jump ? 1 : 1.5; all.push(o = { id: s.id, x: MID.x + (x - MID.x) * d, y: MID.y + (y - MID.y) * d, a: a + Math.PI, on: 0, size: 0, full: 0, see: jump ? 1 : 0, p: Math.random() * 6 }); } o.tx = x; o.ty = y; o.near = 1 - (s.far - 1) / 3; o.mode = 'swim'; }
  for (const s of r.on) {
    seen.add(s.id); let o = all.find(x => x.id === s.id); if (!o) all.push(o = { id: s.id, a: 0, on: 1, full: s.size, see: 1, p: Math.random() * 6 });
    if (o.seat === undefined) { const used = all.filter(x => x.mode === 'on').map(x => x.seat); o.seat = [0, 1, 2].find(i => !used.includes(i)) || 0; [o.tx, o.ty] = SEATS[o.seat]; if (jump || o.x === undefined) { o.x = o.tx; o.y = o.ty; o.a = SEATS[o.seat][2] + 1.57; o.on = 1; } }
    o.mode = 'on'; o.size = s.size;
  }
  for (const o of all) if (!seen.has(o.id) && o.mode !== 'gone') { const full = o.mode === 'on', a = full ? (o.x < MID.x ? Math.PI : 0) + .5 : Math.atan2(o.y - MID.y, o.x - MID.x); o.mode = 'gone'; o.tx = o.x + 260 * Math.cos(a); o.ty = o.y + 190 * Math.sin(a) + (full ? 30 : 0); o.t = 0; }
}

// ── Keeping still ──
const at = e => { const b = cv.getBoundingClientRect(); return { x: (e.clientX - b.left) / b.width * W, y: (e.clientY - b.top) / b.height * H }; };
const onFoot = p => p.y > 118 && p.y < 372 && Math.abs(p.x - MID.x) < 66;
const say = t => { if (talk) talk(t); };
const playing = () => ok && round && round.open && round.digs_left > 0 && !(act && act.kind === 'lift');
function point(e) {
  const p = at(e); if (!onFoot(p)) { hold = null; return; }
  if (!hold) hold = { t: 0, x: p.x, y: p.y };
  hold.px = p.x; hold.py = p.y;
}
cv.addEventListener('pointerdown', e => { audio(); point(e); if (!hold && playing()) say('Rest the pointer on your foot, and keep still.'); });
cv.addEventListener('pointermove', point); cv.addEventListener('pointerleave', () => { hold = null; }); cv.addEventListener('pointercancel', () => { hold = null; });
cv.addEventListener('pointerup', e => { if (e.pointerType === 'touch') hold = null; }); cv.addEventListener('contextmenu', e => e.preventDefault());
cv.addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); audio(); key = true; } }); cv.addEventListener('keyup', e => { if (e.code === 'Space') key = false; }); cv.addEventListener('blur', () => { key = false; });
function ask(kind, stirred) { const a = act = { kind, t: 0 }; wait = 0; done(kind, stirred).then(r => { if (r) a.r = r; else a.fail = true; }, () => { a.fail = true; }); }
function lift() { audio(); if (!ok || !round || !round.open || act || !round.moments) return false; hold = null; ask('lift', false); return true; }

// ── Time ──
const ringAt = (x, y, s = 1) => rings.push({ x, y, s, t: 0 });
function advance(d) {
  rings.forEach(r => { r.t += d; }); rings = rings.filter(r => r.t < 2);
  for (const p of drops) { p.t += d; p.x += p.vx * d; p.y += p.vy * d; p.vy += 560 * d; if (p.y > p.to && p.vy > 0) { p.t = 9; if (Math.random() < .35 && p.to < 350) ringAt(p.x, p.to, .35); } } drops = drops.filter(p => p.t < 2);
  twitch = Math.max(0, twitch - d * 1.5);
  if (hold && playing()) {
    hold.t += d;
    if (hold.t < .4) { hold.x = hold.px; hold.y = hold.py; }                                        // still arriving
    else if (Math.hypot(hold.px - hold.x, hold.py - hold.y) > STIR) {                               // moved, and not just on the way out
      hold.off = (hold.off || 0) + d;
      if (hold.off > .22 && !act) { twitch = .6; for (let i = 0; i < 3; i++) ringAt(MID.x + (i - 1) * 46, 190 + 40 * i, 1.5); knock(520, 1, .25, .5, 0, .04); say('Your foot moved. They felt that.'); hold.t = 0; hold.off = 0; ask('still', true); }
    } else hold.off = 0;
  }
  const quiet = playing() && !act && (key || (hold && hold.t > .4 && !hold.off)); calm += ((quiet ? 1 : 0) - calm) * (1 - Math.exp(-d * 5));
  if (quiet) { wait += d / MOMENT; if (wait >= 1) ask('still', false); } else if (!act) wait = Math.max(0, wait - d * .6);
  const a = act;
  if (a) {
    a.t += d;
    if (a.fail) act = null;
    else if (a.r && a.kind === 'still') {
      if (a.go === undefined) { a.go = 0; sync(a.r.round); const n = a.r.news; if (n.left) plop(.2, 180); if (n.fled) ringAt(MID.x - 150 + Math.random() * 300, 110, .6); }
      a.go += d;
      if (a.r.news.settled && !a.bit && a.go > .55) { a.bit = true; twitch = 1; tickle(); }
      if (a.r.news.lump && !a.felt && a.go > .3) { a.felt = true; knock(260, 2, .08, .8); }
      if (a.go > (a.r.news.settled ? 1.0 : .45)) { act = null; a.r.tell(); }
    } else if (a.r) {
      if (a.go === undefined) { a.go = 0; sync(a.r.round); gush(); for (let i = 0; i < 5; i++) ringAt(MID.x + (i - 2) * 34, 170 + (i % 3) * 50, 1.3); }
      a.go += d; up = ease(clamp(a.go / 1.2, 0, 1)); if (a.go < 2 && Math.random() < d * 34) drip(1);
      if (a.go < d * 1.5) drip(30);
      if (a.go > 1.5 && !a.sung) { a.sung = true; const n = a.r.n; for (let i = 0; i < n; i++) { pluck(.24 * i); tone([392, 494, 587][i], .45, .11, .24 * n + .12 * i); } }
      if (a.go > 2.1 + .2 * a.r.n) { act = null; a.r.tell(); }
    }
  }
  for (const o of all) {
    o.p += d * (o.mode === 'on' ? 1.6 : 5.5); o.full += (o.size - o.full || 0) * (1 - Math.exp(-d * 2));
    const dx = o.tx - o.x, dy = o.ty - o.y, far = Math.hypot(dx, dy);
    if (o.mode === 'on') { const k = 1 - Math.exp(-d * 4.5); o.x += dx * k; o.y += dy * k; o.on += (1 - o.on) * k; let t = SEATS[o.seat][2] + 1.57 - o.a; t = Math.atan2(Math.sin(t), Math.cos(t)); o.a += t * k; }
    else {
      const sp = o.mode === 'gone' ? 1.1 : .75, k = 1 - Math.exp(-d * sp); if (o.mode === 'gone') { o.t += d; o.on *= Math.exp(-d * 2); }
      o.x += dx * k + 7 * d * Math.cos(o.p * .31); o.y += dy * k + 5 * d * Math.sin(o.p * .27); let t = (far > 16 ? Math.atan2(dy, dx) : Math.atan2(MID.y - o.y, MID.x - o.x)) - o.a; t = Math.atan2(Math.sin(t), Math.cos(t)); o.a += t * (1 - Math.exp(-d * 2.4));
    }
    o.see += ((o.mode === 'gone' ? 0 : 1) - o.see) * (1 - Math.exp(-d * (o.mode === 'gone' ? 1.1 : 1.6)));
  }
  all = all.filter(o => o.mode !== 'gone' || o.t < 4);
}
function drip(n) { for (let i = 0; i < n; i++) drops.push({ x: MID.x + (Math.random() - .5) * 110, y: 150 + Math.random() * 180, vx: (Math.random() - .5) * 60, vy: -Math.random() * 60, s: 1.2 + Math.random() * 2.2, t: 0, to: 200 + Math.random() * 150 }); }

// ── Drawing ──
const shore = (x, t) => 378 + 11 * Math.sin(x * .012 + .6) + 6 * Math.sin(x * .029 + 2) + 3 * Math.sin(t * .5 + x * .006);
const edge = t => { g.beginPath(); g.moveTo(0, 0); g.lineTo(W, 0); for (let x = W; x >= 0; x -= 14) g.lineTo(x, shore(x, t)); g.closePath(); };
function water(t) {
  g.drawImage(pic.bank, 0, H - 220, W, 220); g.save(); edge(t); g.clip();
  const G = g.createLinearGradient(0, 0, 0, 392); G.addColorStop(0, '#33361b'); G.addColorStop(.5, '#4a4522'); G.addColorStop(.8, 'rgba(78,68,36,.94)'); G.addColorStop(1, 'rgba(98,84,50,.52)'); g.fillStyle = G; g.fillRect(0, 0, W, 400);
  for (let i = 0; i < 9; i++) { const x = (i * 173 + t * (3 + i % 3 * 2)) % 900 - 100, y = 30 + i * 61 % 290, r = 90 + i * 37 % 80, q = g.createRadialGradient(x, y, 0, x, y, r), a = .09 + .04 * Math.sin(t * .3 + i * 2); q.addColorStop(0, i % 2 ? `rgba(138,122,62,${a * 1.3})` : `rgba(18,20,6,${a * 1.7})`); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  g.restore();
}
/** One leech: a tapering ribbon that swims in waves, or sits and pulses. */
function leech(o, lit) {
  const s = o.on, f = clamp(o.full, 0, 2), lo = Math.floor(f), hi = Math.min(2, lo + 1), fr = f - lo, pulse = 1 + .05 * s * Math.sin(o.p * 1.3), n = 18;
  const L = mix(66, mix(LONG[lo], LONG[hi], fr), s) * (2 - pulse), B = mix(6.6, mix(FAT[lo], FAT[hi], fr), s) * pulse, A = [], Z = [];
  for (let i = 0; i <= n; i++) { const k = i / n, x = (k - .5) * L, y = (1 - s * .9) * 7.5 * Math.sin(k * 6.6 - o.p) * (.35 + .65 * (1 - k)) + s * 3.5 * Math.sin(k * 3.1) * (o.seat === 1 ? -1 : 1), w = B * Math.pow(Math.sin(Math.PI * clamp(k * .93 + .05, 0, 1)), .62) * mix(1, 1.22 - .55 * k, s); A.push([x, y - w]); Z.push([x, y + w]); }
  g.save(); g.translate(o.x, o.y); g.rotate(o.a); g.globalAlpha = o.see * mix(.62 + .30 * (o.near || 0), mix(.88, 1, lit), s);
  const shape = (k, dy) => { g.beginPath(); A.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0] * k, p[1] * k + dy)); Z.slice().reverse().forEach(p => g.lineTo(p[0] * k, p[1] * k + dy)); g.closePath(); };
  if (s > .5) { g.save(); g.globalAlpha *= .35; g.rotate(-o.a); g.translate(2, 4); g.rotate(o.a); shape(1.04, 0); g.fillStyle = '#0a0703'; g.fill(); g.restore(); }
  shape(1, 0); const q = g.createLinearGradient(0, -B, 0, B), c = lit > .5 ? ['#4b4a22', '#26260f', '#15130a'] : ['#2c2c14', '#17170a', '#0c0b05']; q.addColorStop(0, c[0]); q.addColorStop(.5, c[1]); q.addColorStop(1, c[2]); g.fillStyle = q; g.fill();
  if (s > .3) {                                                                  // a dull stripe, and a wet shine
    g.lineCap = 'round'; g.globalAlpha *= (s - .3) / .7; g.strokeStyle = 'rgba(150,92,34,.55)'; g.lineWidth = B * .16; g.beginPath(); A.forEach((p, i) => { const y = mix(p[1], Z[i][1], .68); if (i > 1 && i < n - 1) g[i > 2 ? 'lineTo' : 'moveTo'](p[0], y); }); g.stroke();
    g.strokeStyle = `rgba(226,232,196,${mix(.20, .55, lit)})`; g.lineWidth = B * .17; g.beginPath(); A.forEach((p, i) => { const y = mix(p[1], Z[i][1], .27); if (i > 4 && i < n - 5) g[i > 5 ? 'lineTo' : 'moveTo'](p[0], y); }); g.stroke();
  }
  g.restore();
}
function draw(now) {
  const t = now / 1000; g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.fillStyle = '#4a4522'; g.fillRect(0, 0, W, H); if (!ok || !round) return;
  water(t); const swim = all.filter(o => o.mode !== 'on'), sit = all.filter(o => o.mode === 'on');
  g.save(); edge(t); g.clip(); swim.filter(o => o.on < .5).forEach(o => leech(o, 0)); g.restore();
  const shake = twitch * 3.2 * Math.sin(t * 46), s = 1 + .07 * up, fx = shake, fy = .6 * shake + 1.4 * Math.sin(t * .8) * (1 - up) - 8 * up;
  g.save(); g.translate(MID.x + fx, 420 + fy); g.scale(s, s); g.translate(-MID.x, -420);
  g.save(); g.globalAlpha = .34 + .2 * up; g.fillStyle = '#050602'; g.beginPath(); g.ellipse(MID.x + 12 + 10 * up, 250 + 16 * up, 62, 122, 0, 0, 6.3); g.filter = 'blur(' + 9 * cv.width / W + 'px)'; g.fill(); g.restore();
  g.drawImage(up < 1 ? pic.deep : pic.foot, FOOT.x, FOOT.y, FOOT.w, FOOT.h); if (up > 0 && up < 1) { g.globalAlpha = up; g.drawImage(pic.foot, FOOT.x, FOOT.y, FOOT.w, FOOT.h); g.globalAlpha = 1; }
  sit.forEach(o => leech(o, up)); g.restore(); swim.filter(o => o.on >= .5).forEach(o => leech(o, 0));
  if (up > .6 && round.find) { g.globalAlpha = (up - .6) / .4; g.drawImage(pic.clay, 452, 372, 104, 95); g.globalAlpha = 1; }
  g.save(); edge(t); g.clip();
  for (let i = 0; i < 34; i++) {                                                 // dull glints of the sky
    const y = 12 + 350 * Math.pow((i * .618) % 1, 1.1), f = .45 + y / 420, x = ((i * 211.7 + 18 * Math.sin(t * .2 + i * 1.7)) % 780) - 40, l = (24 + i * 29 % 44) * f, a = Math.max(0, .13 * Math.sin(t * .6 + i * 2.4) + .03); if (a < .01) continue;
    g.strokeStyle = `rgba(206,204,160,${a})`; g.lineWidth = 1 + f; g.lineCap = 'round'; g.beginPath(); g.moveTo(x - l, y); g.quadraticCurveTo(x, y - 4 * f, x + l, y + 1); g.stroke();
  }
  for (const r of rings) { const k = r.t / 2, q = r.s * (6 + 62 * ease(Math.min(1, k * 1.1))); g.strokeStyle = `rgba(222,218,178,${.42 * (1 - k)})`; g.lineWidth = 1.5; for (const m of [1, .6]) { g.beginPath(); g.ellipse(r.x, r.y, q * m, q * m * .6, 0, 0, 6.3); g.stroke(); } }
  g.restore(); for (const p of drops) { g.fillStyle = 'rgba(226,224,190,.75)'; g.beginPath(); g.ellipse(p.x, p.y, p.s * .7, p.s * 1.3, 0, 0, 6.3); g.fill(); }
  if (round.open && round.digs_left > 0 && up === 0) {                           // where to rest, then how this moment goes by
    const x = hold ? hold.px : MID.x, y = hold ? hold.py : MID.y + 10, r = 27;
    if (calm < .5 && !act) { g.strokeStyle = `rgba(255,244,204,${(.42 + .22 * Math.sin(t * 2.6)) * (1 - calm * 2)})`; g.lineWidth = 2.5; g.setLineDash([7, 8]); g.beginPath(); g.ellipse(MID.x, MID.y + 8, 62, 118, 0, 0, 6.3); g.stroke(); g.setLineDash([]); }
    if (wait > .01) { g.lineCap = 'round'; g.lineWidth = 4; g.strokeStyle = 'rgba(10,10,4,.45)'; g.beginPath(); g.arc(x, y, r, 0, 6.3); g.stroke(); g.strokeStyle = 'rgba(255,236,176,.9)'; g.beginPath(); g.arc(x, y, r, -1.57, -1.57 + 6.28 * Math.min(1, wait)); g.stroke(); }
  }
}
function frame(now) {
  if (!cv.isConnected || !round) { running = false; hold = null; return; }
  const d = clamp((now - last) / 1000, .001, .05); last = now; const k = window.devicePixelRatio || 1, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k);
  if (w && h && (w !== cv.width || h !== cv.height)) { cv.width = w; cv.height = h; }
  if (ok) advance(d); draw(now); requestAnimationFrame(frame);
}
window.BogFoot = {
  el: cv,
  sound(on) { if (on !== undefined) { soundOn = on; try { localStorage.setItem('hushSound', on ? '1' : '0'); } catch (_) {} if (on) audio(); } return soundOn; },
  /** The page's button. False while something else is going on. */
  lift,
  /** Show this round. finish('still', stirred) or finish('lift') settles it and resolves with {round, news, n, tell()}: tell is called when it has been seen. */
  show(r, finish, words) {
    done = finish; talk = words; const same = round && round.id === r.id; round = r;
    if (!same) { act = hold = null; all = []; rings = []; drops = []; wait = twitch = calm = 0; up = r.open ? 0 : 1; sync(r, true); load().then(good => { ok = good; if (!good) return say('The pictures did not load. Close this and open it again.'); if (!r.moments && r.open) { ringAt(MID.x, 200, 1.6); ringAt(MID.x, 240, .9); plop(.3); } }); }
    if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  },
};
})();
