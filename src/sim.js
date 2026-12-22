/* ---------- Perihelion simulation core (shared by game + tuner) ---------- */
const W = 900, H = 1400, DT = 1 / 240, MAX_T = 14, WELL_M = 3.0e7, WELL_SOFT = 45 * 45;
const MAX_SPEED = 900, MOTE_R = 26, PORTAL_R = 44, COMET_R = 9;

function bodyPos(b, t) {
  if (b.t === 'moon') {
    const a = b.ph + b.w * t;
    return [b.cx + b.R * Math.cos(a), b.cy + b.R * Math.sin(a)];
  }
  return [b.x, b.y];
}

const NOMASS = { rock: 1, nebula: 1, worm: 1 }, NOSOLID = { nebula: 1, worm: 1 };
function massAt(b, t) {
  if (NOMASS[b.t]) return 0;
  if (b.t === 'pulsar') return b.m * (0.1 + 0.9 * (0.5 + 0.5 * Math.sin(2 * Math.PI * t / b.per + (b.ph || 0))));
  return b.t === 'repel' ? -b.m : b.m;
}
function accel(L, wells, x, y, t) {
  let ax = 0, ay = 0;
  for (const b of L.bodies) {
    if (NOMASS[b.t]) continue;
    const [bx, by] = bodyPos(b, t);
    const dx = bx - x, dy = by - y;
    const d2 = dx * dx + dy * dy + 100, inv = 1 / (d2 * Math.sqrt(d2));
    const m = massAt(b, t);
    ax += m * dx * inv; ay += m * dy * inv;
  }
  for (const w of wells) {
    const dx = w[0] - x, dy = w[1] - y;
    const d2 = dx * dx + dy * dy + WELL_SOFT, inv = 1 / (d2 * Math.sqrt(d2));
    ax += WELL_M * dx * inv; ay += WELL_M * dy * inv;
  }
  return [ax, ay];
}

/* advance one step; returns null or an end event */
function step(L, wells, s) {
  const [ax, ay] = accel(L, wells, s.x, s.y, s.t);
  s.vx += ax * DT; s.vy += ay * DT;
  for (const b of L.bodies) if (b.t === 'nebula' && (b.x - s.x) ** 2 + (b.y - s.y) ** 2 < b.r * b.r) { const f = 1 - b.k * DT; s.vx *= f; s.vy *= f; }
  s.x += s.vx * DT; s.y += s.vy * DT; s.t += DT;
  // wormholes: enter one mouth, leave the other with the same velocity
  if (s.wi >= 0) {
    const b = L.bodies[s.wi >> 1], mx = s.wi & 1 ? b.x2 : b.x, my = s.wi & 1 ? b.y2 : b.y;
    if ((mx - s.x) ** 2 + (my - s.y) ** 2 > b.r * b.r) s.wi = -1;
  } else {
    L.bodies.forEach((b, bi) => {
      if (b.t !== 'worm' || s.wi >= 0) return;
      for (let k = 0; k < 2; k++) {
        const mx = k ? b.x2 : b.x, my = k ? b.y2 : b.y;
        if ((mx - s.x) ** 2 + (my - s.y) ** 2 < (b.r * 0.55) ** 2) {
          const ox = k ? b.x : b.x2, oy = k ? b.y : b.y2;
          s.x = ox + (s.x - mx); s.y = oy + (s.y - my); s.wi = bi * 2 + (1 - k); s.warp = [mx, my, ox, oy]; return;
        }
      }
    });
  }
  for (const b of L.bodies) {
    if (NOSOLID[b.t]) continue;
    const [bx, by] = bodyPos(b, s.t);
    const rr = b.r + COMET_R * 0.6;
    if ((bx - s.x) ** 2 + (by - s.y) ** 2 < rr * rr) return { type: 'crash', body: b };
  }
  if (s.x < -90 || s.x > W + 90 || s.y < -90 || s.y > H + 90) return { type: 'out' };
  if (s.t > MAX_T) return { type: 'time' };
  return null;
}

function newState(L, v) { return { x: L.start[0], y: L.start[1], vx: v[0], vy: v[1], t: 0, wi: -1 }; }

/* run a full attempt with collection logic; used for verification */
function attempt(L, wells, v) {
  const s = newState(L, v), got = new Set();
  for (;;) {
    const e = step(L, wells, s);
    if (e) return { win: false, got: got.size, end: e.type };
    L.motes.forEach((m, i) => { if (!got.has(i) && (!L.seq || i === got.size) && (m.x - s.x) ** 2 + (m.y - s.y) ** 2 < (MOTE_R + COMET_R) ** 2) got.add(i); });
    if (got.size === L.motes.length && (L.portal.x - s.x) ** 2 + (L.portal.y - s.y) ** 2 < PORTAL_R * PORTAL_R) return { win: true, t: s.t };
  }
}

/* build motes + portal from a spec's hidden solution path */
function buildLevel(spec) {
  const L = Object.assign({}, spec);
  const s = newState(L, spec.sol.v), pts = [];
  const tEnd = spec.portal;
  while (s.t < tEnd) {
    const e = step(L, spec.sol.wells || [], s);
    if (e) { L.broken = e.type + '@' + s.t.toFixed(2); break; }
    pts.push([s.x, s.y, s.t]);
  }
  const at = t => pts[Math.min(pts.length - 1, Math.max(0, Math.round(t / DT) - 1))];
  L.motes = spec.motes.map((t, i) => { const p = at(t); return { x: p[0], y: p[1], n: i }; });
  const p = at(tEnd);
  L.portal = { x: p[0], y: p[1] };
  L.path = pts;
  return L;
}

/* seeded rng */
function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/* score how interesting a path is: total turning */
function turning(pts) {
  let tot = 0;
  for (let i = 8; i < pts.length; i += 8) {
    const a = pts[i - 8], b = pts[i - 4] || a, c = pts[i];
    const a1 = Math.atan2(b[1] - a[1], b[0] - a[0]), a2 = Math.atan2(c[1] - b[1], c[0] - b[0]);
    let d = a2 - a1; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
    tot += Math.abs(d);
  }
  return tot;
}

/* a path is good if it stays inside a margin, doesn't crash, and keeps clear of bodies */
function pathOK(L, wells, v, T, margin) {
  const s = newState(L, v), pts = [];
  while (s.t < T) {
    if (step(L, wells, s)) return null;
    if (s.x < margin || s.x > W - margin || s.y < margin || s.y > H - margin) return null;
    pts.push([s.x, s.y, s.t]);
  }
  return pts;
}

/* procedural "Drift" level */
function genDrift(seed, depth) {
  const R = rng(seed);
  for (let tries = 0; tries < 150; tries++) {
    const bodies = [];
    const n = 2 + Math.floor(R() * Math.min(3, 1 + depth / 2));
    for (let i = 0; i < n && bodies.length < 5; i++) {
      const roll = R();
      const x = 140 + R() * 620, y = 220 + R() * 760;
      if (bodies.some(b => Math.hypot((b.cx ?? b.x) - x, (b.cy ?? b.y) - y) < 230)) continue;
      if (roll < 0.62 || depth < 1) bodies.push({ t: 'planet', x, y, r: 36 + R() * 34, m: 2e7 + R() * 5.5e7, hue: Math.floor(R() * 360) });
      else if (roll < 0.7) bodies.push({ t: 'repel', x, y, r: 22, m: 2.5e7 + R() * 2e7 });
      else if (roll < 0.78) bodies.push({ t: 'hole', x, y, r: 20, m: 8e7 + R() * 4e7 });
      else if (roll < 0.84 && depth > 3) bodies.push({ t: 'pulsar', x, y, r: 24, m: 6e7 + R() * 4e7, per: 1.8 + R() * 1.6, ph: R() * 6.28 });
      else if (roll < 0.9 && depth > 2) bodies.push({ t: 'nebula', x, y, r: 130 + R() * 90, k: 0.5 + R() * 0.7, seed: Math.floor(R() * 1e6) });
      else if (roll < 0.94 && depth > 1) { for (let q = 0; q < 3; q++) bodies.push({ t: 'rock', x: x + (R() - 0.5) * 200, y: y + (R() - 0.5) * 140, r: 18 + R() * 18, seed: Math.floor(R() * 1e6) }); }
      else {
        const Rr = 120 + R() * 60;
        bodies.push({ t: 'planet', x, y, r: 34, m: 3.8e7, hue: Math.floor(R() * 360) });
        bodies.push({ t: 'moon', cx: x, cy: y, R: Rr, w: (R() < .5 ? -1 : 1) * (0.5 + R() * 0.5), ph: R() * 6.28, r: 16, m: 0.7e7, hue: Math.floor(R() * 360) });
      }
    }
    const L = { start: [150 + R() * 600, 1240], bodies };
    const T = 2.2 + R() * 2.2 + Math.min(1.5, depth * 0.2);
    let best = null;
    for (let k = 0; k < 40; k++) {
      const ang = -Math.PI / 2 + (R() - 0.5) * 2.2, sp = 380 + R() * 420;
      const v = [Math.cos(ang) * sp, Math.sin(ang) * sp];
      const pts = pathOK(L, [], v, T, 50);
      if (!pts) continue;
      const tn = turning(pts);
      if (!best || tn > best.tn) best = { v, tn, pts };
    }
    if (!best || best.tn < (depth < 2 ? 1.1 : 1.6)) continue;
    const end = best.pts[best.pts.length - 1];
    if (Math.hypot(end[0] - L.start[0], end[1] - L.start[1]) < 320) continue;
    const nm = 3 + Math.floor(R() * 3);
    const motes = [];
    for (let i = 1; i <= nm; i++) motes.push(T * i / (nm + 1));
    const spec = { name: 'Drift ' + (depth + 1), start: L.start, bodies, wells: depth > 5 ? 2 : 1, seq: depth > 4 && R() < 0.3, preview: Math.max(0.45, 1.1 - depth * 0.06), sol: { v: best.v, wells: [] }, motes, portal: T, key: Math.floor(R() * 5) };
    return buildLevel(spec);
  }
  return null;
}
/* ---------- end core ---------- */
