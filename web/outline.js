/* The border of an area, put together again from the vector tiles it is cut into, for KML and GeoJSON downloads of areas that
   have no file of their own (every area abroad, countries and states). window.OUTLINE.join(pieces) → GeoJSON MultiPolygon.
   OUTLINE.quarters(piece) → the tiles of the next zoom, [[x, y], …], through which its border runs: the land between needs no reading.
   OUTLINE.beyond(piece) → the neighbour tiles that its border runs on into.

   pieces: [{x, y, z, extent, rings}], rings as MVT.decode() gives them: closed, in the tile's units, reaching a little over the
   tile's edge. Each ring is cut at the edges; what runs along the cuts is not a border and falls away, and the remaining lines are
   joined across the tiles: where one leaves a tile, its continuation starts in the next. Tiles are simplified one by one, so the two
   ends may be a few units apart. */
window.OUTLINE = (() => {
'use strict';
const same = (a, b) => a[0] === b[0] && a[1] === b[1];
function clip(a, b, E) {   // the part of the segment inside the tile, or null (Liang and Barsky)
  const dx = b[0] - a[0], dy = b[1] - a[1];
  let t0 = 0, t1 = 1;
  for (const [p, q] of [[-dx, a[0]], [dx, E - a[0]], [-dy, a[1]], [dy, E - a[1]]]) {
    if (p === 0) { if (q < 0) return null; } else {
      const r = q / p;
      if (p < 0) { if (r > t1) return null; if (r > t0) t0 = r; } else { if (r < t0) return null; if (r < t1) t1 = r; }
    }
  }
  if (t0 >= t1) return null;
  const at = t => [a[0] + t * dx, a[1] + t * dy], edge = v => (Math.abs(v) < 1e-6 ? 0 : Math.abs(v - E) < 1e-6 ? E : v);
  return [t0 === 0 ? a : at(t0).map(edge), t1 === 1 ? b : at(t1).map(edge)];
}
function cut(ring, E) {   // {rings: closed ones inside the tile, lines: pieces from edge to edge}
  const inside = ring.every(([x, y]) => x >= 0 && y >= 0 && x <= E && y <= E);
  if (inside) return { rings: [ring], lines: [] };
  const lines = [];
  let line = null;
  for (let i = 1; i < ring.length; i++) {
    const s = clip(ring[i - 1], ring[i], E);
    if (!s || (s[0][0] === s[1][0] && (s[0][0] === 0 || s[0][0] === E)) || (s[0][1] === s[1][1] && (s[0][1] === 0 || s[0][1] === E))) { line = null; continue; }   // outside, or along the edge itself
    if (line && same(line[line.length - 1], s[0])) line.push(s[1]); else lines.push(line = s);
  }
  // the ring began somewhere inside the tile: its last piece continues in its first
  const first = lines[0], last = lines[lines.length - 1];
  if (lines.length > 1 && same(last[last.length - 1], first[0]) && same(first[0], ring[0])) { lines.pop(); lines[0] = [...last, ...first.slice(1)]; }
  return { rings: [], lines };
}
function quarters(t) {
  const half = t.extent / 2, slack = t.extent / 128, found = new Map();   // slack: with more detail the border runs a little differently
  for (const ring of t.rings) { const c = cut(ring, t.extent); for (const l of [...c.rings, ...c.lines]) for (let k = 1; k < l.length; k++) {
    const [a, b] = [l[k - 1], l[k]];
    for (const i of [0, 1]) for (const j of [0, 1]) if (Math.max(a[0], b[0]) >= i * half - slack && Math.min(a[0], b[0]) <= (i + 1) * half + slack && Math.max(a[1], b[1]) >= j * half - slack && Math.min(a[1], b[1]) <= (j + 1) * half + slack) found.set(2 * i + j, [2 * t.x + i, 2 * t.y + j]);
  } }
  return [...found.values()];
}
function beyond(t) {
  const E = t.extent;
  return t.rings.flatMap(r => cut(r, E).lines).flatMap(l => [l[0], l[l.length - 1]]).flatMap(([x, y]) => [...(x === 0 ? [[t.x - 1, t.y]] : x === E ? [[t.x + 1, t.y]] : []), ...(y === 0 ? [[t.x, t.y - 1]] : y === E ? [[t.x, t.y + 1]] : [])]);
}
const area = r => { let s = 0; for (let i = 1; i < r.length; i++) s += r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1]; return s / 2; };
function inRing(r, [px, py]) {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > py) !== (yj > py) && px < (xj - xi) * (py - yi) / (yj - yi) + xi) c = !c; }
  return c;
}
function join(pieces) {
  const E = pieces[0]?.extent || 4096, z = pieces[0]?.z, rings = [], open = [];
  for (const t of pieces) for (const ring of t.rings) {
    const c = cut(ring, E), move = l => l.map(([x, y]) => [t.x * E + x, t.y * E + y]);
    rings.push(...c.rings.map(move)); open.push(...c.lines.map(move));
  }
  // where the lines start: by the edge they start on, sorted along it
  const starts = new Map(), edges = p => [...(p[0] % E === 0 ? [[`v${p[0]}`, p[1]]] : []), ...(p[1] % E === 0 ? [[`h${p[1]}`, p[0]]] : [])], used = new Set();
  open.forEach((l, i) => { for (const [k, v] of edges(l[0])) (starts.get(k) || starts.set(k, []).get(k)).push([v, i]); });
  // At 180° and near the poles the map itself ends, and the border runs along that rim to the next line, however far. The area is on
  // the right of its border, so the way is down on the right edge of the world, left at the bottom, up on the left, right at the top.
  const world = 2 ** z * E, rim = ([x, y]) => (y === 0 ? x : x === world ? world + y : y === world ? 3 * world - x : x === 0 ? 4 * world - y : null);
  const corner = [[0, 0], [world, 0], [world, world], [0, world]], onRim = open.map((l, i) => [rim(l[0]), i]).filter(([s]) => s !== null);
  const next = (p, own) => {   // the nearest start on the same edge, and the corners of the world on the way there; `own`: the line itself may be it
    let best = null;
    const at = rim(p), take = (d, i) => { if ((i === own || !used.has(i)) && (!best || d < best.d)) best = { d, i, via: [] }; };
    if (at === null) { for (const [k, v] of edges(p)) for (const [w, i] of starts.get(k) || []) if (Math.abs(w - v) <= 200) take(Math.abs(w - v), i); return best; }
    for (const [s, i] of onRim) take((s - at + 4 * world + 2) % (4 * world), i);   // 2: the ends may have moved apart a little
    for (let k = Math.floor(at / world) + 1; best && k * world < at + best.d - 2; k++) best.via.push(corner[k % 4]);
    return best;
  };
  open.forEach((l, i) => {
    if (used.has(i)) return;
    used.add(i);
    const ring = l.slice();
    for (let n = 0; n <= open.length; n++) {
      const on = next(ring[ring.length - 1], i);
      ring.push(...(on?.via || []));
      if (!on || on.i === i) break;   // round, or a loose end: closed with a straight line
      used.add(on.i); ring.push(...open[on.i]);
    }
    ring.push(ring[0]); rings.push(ring);
  });
  const kept = rings.map(r => ({ r: r.filter((p, i) => !i || !same(p, r[i - 1])), a: area(r) })).filter(x => x.r.length > 3 && Math.abs(x.a) > 2).sort((a, b) => Math.abs(b.a) - Math.abs(a.a));
  if (!kept.length) return null;
  const way = Math.sign(kept[0].a), outer = kept.filter(x => Math.sign(x.a) === way).map(x => ({ ...x, holes: [] }));   // holes run the other way round
  for (const h of kept) if (Math.sign(h.a) !== way) outer.filter(o => Math.abs(o.a) > Math.abs(h.a) && inRing(o.r, h.r[0])).pop()?.holes.push(h.r);
  const n = 2 ** z * E, round = v => Math.round(v * 1e5) / 1e5;
  const deg = ([x, y]) => [round(x / n * 360 - 180), round(Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI)];
  const turn = (r, ccw) => { const d = r.map(deg); return (area(d) > 0) === ccw ? d : d.reverse(); };   // GeoJSON: outer rings counter-clockwise
  return { type: 'MultiPolygon', coordinates: outer.map(o => [turn(o.r, true), ...o.holes.map(h => turn(h, false))]) };
}
return { join, quarters, beyond };
})();
