const fs = require('fs');
(0,eval)(fs.readFileSync(__dirname + '/sim.js', 'utf8') + ';globalThis.S={buildLevel,pathOK,turning,attempt,genDrift,newState,step,W,H};');
const drafts = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const only = null, OUT = process.argv[3];
function trace(d, v, maxT) {
  const L = { start: d.start, bodies: d.bodies }, s = S.newState(L, v), pts = [];
  while (s.t < maxT) {
    const e = S.step(L, d.solWells || [], s);
    if (e || s.x < 50 || s.x > 850 || s.y < 50 || s.y > 1350) { while (pts.length && pts[pts.length - 1][2] > s.t - 0.25) pts.pop(); break; }
    // clearance from solid bodies
    pts.push([s.x, s.y, s.t]);
  }
  return pts;
}
function spec(d, v, T) { return { name: d.name, hint: d.hint, start: d.start, bodies: d.bodies, wells: d.wells, preview: d.preview, seq: d.seq || undefined, sol: { v, wells: d.solWells || [] }, motes: Array.from({ length: d.n }, (_, i) => +(T * (i + 1) / (d.n + 1)).toFixed(3)), portal: +T.toFixed(3) }; }
function robust(sp) {
  const L = S.buildLevel(sp); let ok = 0, n = 0; const v = sp.sol.v;
  const ang = Math.atan2(v[1], v[0]), m = Math.hypot(...v);
  for (let da = -1; da <= 1; da += 0.5) for (let ds = -0.02; ds <= 0.021; ds += 0.01) { n++; const a = ang + da * Math.PI / 180, s2 = m * (1 + ds); if (S.attempt(L, sp.sol.wells, [Math.cos(a) * s2, Math.sin(a) * s2]).win) ok++; }
  return ok / n;
}
const out = [];
for (const d of drafts) {
  if (only && d.name !== only) continue;
  let sp;
  if (d.v) { sp = spec(d, d.v, d.T); }
  else {
    const cands = [];
    for (let a = -175; a <= -5; a += 0.5) for (let m = d.minV || 430; m <= 880; m += 15) {
      const r = a * Math.PI / 180, v = [Math.round(Math.cos(r) * m), Math.round(Math.sin(r) * m)];
      const pts = trace(d, v, d.maxT || 5);
      if (!pts.length) continue;
      const T = pts[pts.length - 1][2]; if (T < (d.minT || 2)) continue;
      const end = pts[pts.length - 1]; if (Math.hypot(end[0] - d.start[0], end[1] - d.start[1]) < 300) continue;
      if (d.near && !d.near.every(([nx, ny, nd]) => pts.some(q => Math.hypot(q[0] - nx, q[1] - ny) < nd))) continue;
      if (d.warp && !pts.some((q, i) => i && Math.abs(q[0] - pts[i - 1][0]) + Math.abs(q[1] - pts[i - 1][1]) > 80)) continue;
      cands.push({ v, T, tn: S.turning(pts) });
    }
    cands.sort((x, y) => y.tn - x.tn);
    let best = null;
    for (const c of cands.slice(0, 200)) { const s = spec(d, c.v, c.T); c.rob = robust(s); c.sc = (c.rob < 0.3 ? 0.01 : 1) * c.tn * (0.3 + c.rob) * Math.sqrt(c.T); if (!best || c.sc > best.sc) { best = c; sp = s; } }
    if (!best) { console.log('NO PATH', d.name, cands.length); continue; }
  }
  const L = S.buildLevel(sp), r = S.attempt(L, sp.sol.wells, sp.sol.v);
  console.log(d.name.padEnd(18), 'v', sp.sol.v, '|v|', Math.round(Math.hypot(...sp.sol.v)), 'T', sp.portal, 'turn', S.turning(L.path).toFixed(2), 'rob', robust(sp).toFixed(2), L.broken || '', r.win ? 'WIN' : 'FAIL');
  out.push({ spec: sp, path: L.path.filter((_, i) => i % 6 === 0), motes: L.motes, portal: L.portal });
}
fs.writeFileSync(__dirname + '/tuned.json', JSON.stringify(out)); fs.writeFileSync(OUT, JSON.stringify(out.map(o => o.spec)));
