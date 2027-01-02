/* Everyplace Maps — borders that change with zoom, and "what's here" for any point.
 * Data: one PMTiles file per layer in tiles/, prefix search shards in search/, export shapes in shapes/.
 * Layer list, colours and zoom ranges: layers.json (copied from config/layers.json by the build). */
(() => {
'use strict';
const REPO = location.hostname.endsWith('.github.io') ? `${location.hostname.split('.')[0]}/${location.pathname.split('/')[1]}` : 'Ganeshbasavarajappa/allplace-maps';   // follows the repository's name
const STREETS = 'https://tiles.openfreemap.org/styles/liberty';
// label fonts are served with the app (web/fonts, fetched at build time) so borders never depend on a font server
const GLYPHS = `${location.origin}${location.pathname.replace(/[^/]*$/, '')}fonts/{fontstack}/{range}.pbf`;
const FONT = ['Noto Sans Regular'];
const SATELLITE = {
  tiles: ['https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg'],
  attribution: '<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless 2016</a> by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2016)',
};
// OpenStreetMap vector tiles (OpenMapTiles schema) for the road, railway and water views, on any base map
const OMT = { type: 'vector', url: 'https://tiles.openfreemap.org/planet' };   // its TileJSON carries the OpenFreeMap / OpenMapTiles / OSM credit
// Heights: Mapterhorn terrain tiles (Copernicus GLO-30 DEM, finer national DEMs in places), terrarium encoding, free for websites
const DEM = { tiles: ['https://tiles.mapterhorn.com/{z}/{x}/{y}.webp'], tileSize: 512, maxzoom: 12, encoding: 'terrarium',
  attribution: '<a href="https://mapterhorn.com/attribution" target="_blank" rel="noopener">Terrain © Mapterhorn</a>' };
// Sea depth for a tapped spot at sea: Mapzen terrain tiles on AWS Open Data (ETOPO1 bathymetry offshore)
const BATHY = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png';
// OpenHistoricalMap (CC0): borders of the past, with their dates. Its lines and labels are drawn; its areas answer a tap.
const OHM = { type: 'vector', url: 'https://vtiles.openhistoricalmap.org/maps/ohm.json' };
const OHM_ADMIN = 'https://vtiles.openhistoricalmap.org/maps/ohm_admin.json';
const THIS_YEAR = new Date().getFullYear();
// Draws Arabic, Urdu, Persian and Hebrew names. Not 0.3.0: MapLibre 4.7.1 can't load it, and then leaves such names out, and every label after them in the same tile
const lib = f => new URL(`lib/${f}`, location.href).href;   // the map library and its helpers, as published on npm, with their versions in the names (web/lib/LICENSES.txt)
const RTL_JS = lib('mapbox-gl-rtl-text-0.2.3.js');
const CONTOURS_JS = lib('maplibre-contour-0.2.0.js');   // contour lines made in the browser from the DEM
const VIEWS = [
  { id: 'rail', label: 'Railways and stations' },
  { id: 'air', label: 'Airports' },
  { id: 'water', label: 'Rivers, lakes, waterfalls, dams and canals' },
  { id: 'hike', label: 'Mountains, trails and camps' },
  { id: 'sights', label: 'Sights: landmarks, museums, temples, forts' },
  { id: 'nature', label: 'Parks, reserves and forests' },
  { id: 'detail', label: 'Hotels, shops, bus stops and house numbers' },
  { id: 'terrain', label: 'Land heights: colours, hill shading, contour lines' },
  { id: '3d', label: '3D: hills and buildings' },
  { id: 'history', label: 'Borders in the past (OpenHistoricalMap)' },
];
// named places (pipeline/spots.py): kind -> [label, map view that draws it, icon shape, colour]
const KIND = { city: ['City or town', null, 'dot', '#334155'], falls: ['Waterfall', 'water', 'drop', '#0369a1'], dam: ['Dam', 'water', 'wall', '#1e40af'], lake: ['Lake or reservoir', 'water', 'wave', '#1d4ed8'], beach: ['Beach', 'water', 'wave', '#b45309'],
  spring: ['Hot spring', 'water', 'drop', '#be123c'], boat: ['Boating and water sports', 'water', 'wave', '#0f766e'], river: ['River', 'water', 'wave', '#1d4ed8'], canal: ['Canal', 'water', 'wave', '#1d4ed8'],
  peak: ['Hill or mountain', 'hike', 'tri', '#92400e'], volcano: ['Volcano', 'hike', 'tri', '#b91c1c'], pass: ['Mountain pass', 'hike', 'tri', '#64748b'], cave: ['Cave', 'hike', 'arch', '#57534e'], view: ['Viewpoint', 'hike', 'eye', '#7c3aed'], camp: ['Camp site', 'hike', 'tri', '#15803d'], glacier: ['Glacier', 'hike', 'tri', '#0ea5e9'], canyon: ['Canyon or gorge', 'hike', 'arch', '#b45309'], nature: ['Natural sight', 'hike', 'tri', '#166534'],
  temple: ['Temple', 'sights', 'spire', '#c2410c'], worship: ['Place of worship', 'sights', 'spire', '#7c2d12'], fort: ['Fort or castle', 'sights', 'wall', '#78350f'], palace: ['Palace', 'sights', 'wall', '#a16207'], monument: ['Monument or statue', 'sights', 'spire', '#475569'], ruins: ['Ruins or historic site', 'sights', 'arch', '#78716c'],
  museum: ['Museum', 'sights', 'arch', '#6d28d9'], park: ['Park or reserve', 'sights', 'tree', '#15803d'], zoo: ['Zoo or aquarium', 'sights', 'tree', '#4d7c0f'], garden: ['Garden', 'sights', 'tree', '#16a34a'], fun: ['Amusement park', 'sights', 'eye', '#db2777'], island: ['Island', 'sights', 'wave', '#0891b2'],
  tower: ['Tower or tall building', 'sights', 'tower', '#334155'], bridge: ['Bridge or tunnel', 'sights', 'bridge', '#0f766e'], stadium: ['Stadium or sports ground', 'sights', 'ring', '#1d4ed8'], square: ['Square, street or road', 'sights', 'ring', '#a16207'], uni: ['University', 'sights', 'arch', '#4338ca'],
  theatre: ['Theatre, hall or library', 'sights', 'arch', '#be185d'], market: ['Market or shopping centre', 'sights', 'bag', '#c2410c'], sight: ['Notable place', 'sights', 'star', '#b45309'], region: ['Natural region', null, 'dot', '#57534e'], embassy: ['Embassy or consulate', null, 'dot', '#1e3a8a'] };
const OSM = { label: 'Place', color: '#0f766e' };   // a shop, bus stop, hotel … straight from the OpenStreetMap tiles
const LEVELS = ['village', 'panchayat', 'town', 'taluk', 'district', 'state', 'country'];   // most detailed first; town: outside India
const ROWS = ['hood', ...LEVELS, 'ward', 'ac', 'pc', 'pin', 'zip', 'postal', 'school', 'police', 'sea'];
// what an area is called in search results and in the sheet (abroad, `kind` in its tile says it: "Congressional district")
const AREA = { town: 'Town', ac: 'Assembly constituency', pc: 'Lok Sabha constituency', ward: 'City ward', zip: 'Postcode area', hood: 'Neighbourhood', police: 'Police station limits', school: 'School district' }, ABROAD = { ac: 'State legislature district', pc: 'Parliament constituency', ward: 'Council ward', police: 'Police force area' };
const ICON = {
  share: '<svg viewBox="0 0 24 24"><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.2 10.9l7.6-3.8M8.2 13.1l7.6 3.8"/></svg>',
  star: '<svg viewBox="0 0 24 24"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>',
  pin: '<svg viewBox="0 0 24 24"><path d="M12 21s-7-6.1-7-11.5A7 7 0 0 1 19 9.5C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
  doc: '<svg viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/></svg>',
  flag: '<svg viewBox="0 0 24 24"><path d="M5 21V4M5 4h11l-2 4 2 4H5"/></svg>',
  down: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
  phone: '<svg viewBox="0 0 24 24"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>',
  go: '<svg viewBox="0 0 24 24"><path d="M12 2.8l9.2 9.2-9.2 9.2L2.8 12z"/><path d="M9 14.5V12a1 1 0 0 1 1-1h4.5M12.5 8.8l2.2 2.2-2.2 2.2"/></svg>',
  msg: '<svg viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/></svg>',
  near: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/><path d="M10.5 7.5v6M7.5 10.5h6"/></svg>',
  copy: '<svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>',
};

const ZONE = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
const NUM = /-(IN|PK|BD|NP)$/i.test(navigator.language || '') || /^Asia\/(Kolkata|Calcutta|Karachi|Dhaka|Kath?mandu)$/.test(ZONE) ? 'en-IN' : 'en-US';   // 14,63,723 on the subcontinent, 1,463,723 elsewhere
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s || '').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]/gu, '');
const store = {
  get(k, d) { try { const v = localStorage.getItem('bm.' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('bm.' + k, JSON.stringify(v)); } catch { /* private mode */ } },
};
async function getJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error(`${r.status} ${url}`); return readJSON(r); }
// the site stores its search and shape files gzipped (pipeline/pack.py) to stay under GitHub Pages' size limit; a local build has plain JSON
async function gunzip(b) { return b[0] === 0x1f && b[1] === 0x8b ? new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()) : b; }
async function readJSON(r) { return JSON.parse(new TextDecoder().decode(await gunzip(new Uint8Array(await r.arrayBuffer())))); }

let CFG, BUILD, LAYERS = [], PLACES = [], map, V = '', SV = '';   // data version; search files' version (+ search index)
const BY = {}, PM = {}, HEAD = {};
let base = store.get('base', 'streets');
let visible = new Set();
let views = new Set(store.get('views', []).filter(v => v !== 'history' && v !== '3d' && (v === 'roads' || VIEWS.some(x => x.id === v))));
let nav = null;                // compass, shown in 3D
let selected = null;           // {id, fid}
let here = null;               // {ll, hits, title}
let measuring = false, mPts = [];
let year = Math.max(1, Math.min(THIS_YEAR, Math.round(+store.get('year', 1950)) || 1950));   // borders in the past: the year shown
let sheetSeq = 0;              // newest sheet request wins; older async results are dropped
let tapTimer = null;           // a single tap waits briefly so a double-tap can zoom instead

/* ------------------------------------------------------------------ start */
async function init() {
  bindEarly();   // SOS and the sheet work even while (or if) the rest of the app can't load
  const again = u => getJSON(u).catch(() => new Promise(r => setTimeout(r, 1000)).then(() => getJSON(u)));   // a phone's first request after waking up may fail
  try {
    [CFG, BUILD] = await Promise.all(['layers.json', 'build.json'].map(again));
  } catch (e) {
    if (!/^404 /.test(e.message)) throw e;   // the site is there, this file did not arrive
    notice('The map data hasn’t been built yet. It appears here after the first GitHub Actions build finishes.');
    CFG ||= { levels: [], overlays: [] }; BUILD = { layers: [] };
  }
  V = encodeURIComponent(BUILD.built || '');
  SV = encodeURIComponent([BUILD.built || '', BUILD.search || '', BUILD.spots, BUILD.world].filter(x => x != null).join('-'));   // pipeline/search_index.py changes search files after the build
  const present = new Set(BUILD.layers);
  LAYERS = [...CFG.levels.map(l => ({ ...l, kind: 'level' })), ...CFG.overlays.map(l => ({ ...l, kind: 'overlay' }))]
    .filter(l => present.has(l.id));
  PLACES = (CFG.places || []).map(l => ({ ...l, kind: 'place' })).filter(l => present.has(l.id));   // stations, airports: drawn by map views
  [...LAYERS, ...PLACES].forEach(L => { BY[L.id] = L; L.keys = (BUILD.parts?.[L.id] || []).map(p => (p ? `${L.id}--${p}` : L.id)); if (!L.keys.length) L.keys = [L.id]; });   // '' = the file without a part
  visible = new Set(store.get('visible', LAYERS.filter(l => l.kind === 'level' || l.on).map(l => l.id)).filter(id => BY[id]));
  // a layer added since this browser last opened the app is shown if it is on by default
  const known = new Set(store.get('known', ['country', 'state', 'district', 'taluk', 'village', 'ac', 'pc', 'pin', 'police', 'ward']));
  LAYERS.forEach(L => { if (!known.has(L.id) && (L.kind === 'level' || L.on)) visible.add(L.id); });
  store.set('known', [...new Set([...known, ...LAYERS.map(l => l.id)])]);

  maplibregl.setRTLTextPlugin(RTL_JS, true).catch(() => { /* already set */ });
  const proto = new pmtiles.Protocol();
  maplibregl.addProtocol('pmtiles', proto.tile);
  maplibregl.addProtocol('land', landTile);
  for (const L of [...LAYERS, ...PLACES]) for (const key of L.keys) {
    const p = new pmtiles.PMTiles(new URL(`tiles/${key}.pmtiles?v=${V}${key === 'spot' ? `-${BUILD.spots || ''}` : BUILD.versions?.[key] ? `-${BUILD.versions[key]}` : ''}`, location.href).href);
    proto.add(p); PM[key] = p;
  }

  const hy = Math.round(+hashParams().y);   // a link to the borders of a past year
  if (hy >= 1 && hy <= THIS_YEAR) { year = hy; views.add('history'); }
  if (!webglOK()) {   // no map, but search, "what's here" and exports still work
    notice('This browser has WebGL turned off, so the map can’t be drawn. Search and “What’s at my location” still work.');
    $('#layersBtn').hidden = $('#tiltBtn').hidden = $('.zooms').hidden = true;
    bindUI();
    if (views.has('history')) yearBar(true);
    openFromHash(hashParams());
    return;
  }
  if (+(hashParams().map || '').split('/')[4] > 0) tilt(true);   // a link to a tilted map opens in 3D
  map = new maplibregl.Map({
    container: 'map', style: await buildStyle(false), center: [79.5, 22.5], zoom: innerWidth < 600 ? 3.7 : 4.2, hash: 'map',
    attributionControl: false, maxPitch: views.has('3d') ? 75 : 0, dragRotate: views.has('3d'), pitchWithRotate: true,   // a link's direction counts only where turning is allowed
    transformCameraUpdate: () => ({}),   // changes nothing, but lets a flight go on when 3D is switched on or off on the way
  });
  keepGround(map);
  for (const m of ['flyTo', 'fitBounds']) { const go = map[m].bind(map); map[m] = (...a) => { letGo(); return go(...a); }; }   // going to a place you picked ends the following of your live location
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: '<a href="#" data-about>Boundary data sources</a>' }), 'bottom-right');
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 90 }), 'bottom-left');
  map.on('dragstart', letGo);
  map.on('idle', () => { settle(); hint(); });
  map.on('moveend', () => { clearTimeout(settleTimer); settleTimer = setTimeout(settle, 500); });   // idle may not come while a map file is slow
  map.on('moveend', () => { if (views.has('3d') && map.terrain && stretch() !== stretched) raise(); });   // not on zoomend: the library still counts with the old heights then
  map.on('render', moveRoofs);
  map.on('moveend', leanOn);
  for (const e of ['rotatestart', 'pitchstart']) map.on(e, ev => { if (ev.originalEvent && views.has('3d')) leaning = null; });   // turned by hand: that counts
  const hands = n => { fingers = n; if (!n) setTimeout(leanOn, 50); };
  for (const e of ['touchstart', 'touchend', 'touchcancel']) map.on(e, ev => hands(ev.originalEvent.touches.length));
  map.on('mousedown', () => hands(1)); addEventListener('mouseup', () => { if (fingers) hands(0); });
  map.on('click', e => {
    if (inSky(e.point)) return;
    if (measuring) return addPoint(e.lngLat);
    clearTimeout(tapTimer);
    if (dir.on) { tapTimer = setTimeout(() => dirTap(e), 280); return; }
    const poi = poiAt(e.point);
    const river = !poi && riverAt(e.point);
    tapTimer = setTimeout(async () => {
      if (poi && !poi.low) return showHere(poi.ll, { poi });
      const my = sheetSeq, solid = (pt, ll) => within(buildingUnder(pt, ll).catch(() => null), 1500), front = poi && await solid(map.project(poi.ll), poi.ll);
      if (my !== sheetSeq) return;
      if (poi && !(front && drawnTall(front) > 12)) return showHere(poi.ll, { poi });   // an icon hidden by a tower can't be seen, so it isn't meant
      const b = views.has('3d') ? await solid(e.point, e.lngLat) : null;   // in 3D: the building under the finger, not the ground behind it
      if (my !== sheetSeq) return;
      if (b && b.height !== NO_HEIGHT) return showHere(b.ll, { building: b, poi: { layer: 'osm', fid: 0, props: { class: 'building', name: `Building, ${tallText(b)}` }, ll: b.ll } });
      showHere(b ? b.ll : e.lngLat, { river, building: b });
    }, 280);
  });
  map.on('styleimagemissing', e => { if (ICON_DRAW[e.id]) map.addImage(e.id, drawIcon(e.id), { pixelRatio: 2 }); });
  map.on('dblclick', () => clearTimeout(tapTimer));
  map.on('zoomstart', () => clearTimeout(tapTimer));
  map.on('style.load', () => { drawMeasure(); drawDir(); drawNear(); showMe(); if (selected) paintSel(selected, true); apply3D(); });
  cleanAreas().catch(() => {});
  bindUI();
  if (views.has('history')) yearBar(true);

  const q = hashParams();
  let opened = false;   // open the linked spot when the map is ready, or after 8 s if some map file never loads (offline)
  const open = () => { if (!opened) { opened = true; openFromHash(q); } };
  map.once('load', open);
  setTimeout(open, 8000);
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || new URLSearchParams(location.search).has('sw'))) navigator.serviceWorker.register('sw.js').catch(() => {});
}

function webglOK() {
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch { return false; }
}

/* ------------------------------------------------------------------ style */
const lighten = hex => { const n = parseInt(hex.slice(1), 16), f = c => Math.round(c + (255 - c) * 0.55); return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`; };

// the street map's own roads and road names: shown unless Roads is set to Hidden (Layers)
const isBaseRoad = l => /^transportation/.test(l['source-layer'] || '') && !l.metadata?.['bm:view'];
let roads = store.get('roads', null) || (views.has('roads') ? 'big' : 'plain');   // none | plain | big (big roads and highway numbers)
async function setRoads(v) {
  roads = v; store.set('roads', v);
  if (map && base === 'streets') for (const l of map.getStyle()?.layers || []) if (isBaseRoad(l)) map.setLayoutProperty(l.id, 'visibility', v === 'none' ? 'none' : 'visible');
  if (views.has('roads') !== (v === 'big')) await setView('roads', v === 'big');
}

async function baseStyle() {
  if (base === 'streets') {
    try {
      const s = await getJSON(STREETS);
      // hide the base map's own borders: ours replace them and show India's official outline
      s.layers.forEach(l => { if (l['source-layer'] === 'boundary') (l.layout ||= {}).visibility = 'none'; });
      s.layers.forEach(l => { if (isBaseRoad(l) && roads === 'none') (l.layout ||= {}).visibility = 'none'; });
      return s;
    } catch (e) { console.warn('street map unavailable', e); toast('Street map unavailable, showing borders only'); }
  }
  return { version: 8, sources: {}, layers: [{ id: 'bg', type: 'background', paint: { 'background-color': base === 'satellite' ? '#0b1220' : '#eef1f4' } }] };
}

let contourWait = null;
async function buildStyle(waitForContours = true) {
  const s = await baseStyle();
  s.glyphs ||= GLYPHS;
  const sat = base === 'satellite';
  if (sat) {
    s.sources.sat = { type: 'raster', tiles: SATELLITE.tiles, tileSize: 256, maxzoom: 15, attribution: SATELLITE.attribution };
    s.layers.push({ id: 'sat', type: 'raster', source: 'sat' });
  }
  s.sources.openmaptiles ||= OMT;
  let contours = null;
  if (views.has('terrain')) {
    if (waitForContours || contourReady) contours = await contourSource();
    else contourWait ||= contourSource().then(c => { contourWait = null; if (c && map && views.has('terrain')) restyle(); });   // don't hold up the map for it
  }
  if (relief()) {
    s.sources.land = { type: 'raster', tiles: [landURL()], tileSize: 512, maxzoom: DEM.maxzoom };   // see landTile(): drawn here from the same heights
    s.sources.dem = { type: 'raster-dem', ...DEM, ...(contours ? { tiles: [contours.dem] } : {}) };   // shares the contour tool's tile cache
    s.sources.dem3d = { type: 'raster-dem', ...DEM };   // 3D gets its own source: MapLibre renders that better than one shared with hill shading
  }
  if (contours) s.sources.contours = { type: 'vector', tiles: [contours.url], maxzoom: 15 };
  // map views: hills and water under the roads, highlighted roads and railways above the base map's own, their labels above our borders
  const vl = viewLayers(sat, !!contours);
  if (relief()) {   // the colours lie under the base map's water and roads; without them (or over photos) the tiles still give the numbers
    const water = s.layers.findIndex(l => ['water', 'waterway'].includes(l['source-layer']));
    s.layers.splice(water < 0 ? s.layers.length : water, 0, { id: 'land', type: 'raster', source: 'land', paint: { 'raster-opacity': heights.tint && !sat ? LAND_ALPHA : 0, 'raster-fade-duration': 200 } });
  }
  if (views.has('3d')) {
    s.layers.forEach(l => { if (l.type === 'fill-extrusion') (l.layout ||= {}).visibility = 'none'; });   // ours have their height as colour
    s.sky = { 'sky-color': '#8fc1ee', 'horizon-color': '#e4eef7', 'fog-color': '#e4eef7', 'sky-horizon-blend': 0.7, 'horizon-fog-blend': 0.7, 'fog-ground-blend': 0.9 };
  }
  const firstRoad = s.layers.findIndex(l => ['transportation', 'building', 'aeroway'].includes(l['source-layer']) || l.type === 'symbol');
  s.layers.splice(firstRoad < 0 ? s.layers.length : firstRoad, 0, ...vl.low);
  const lastRoad = s.layers.map(l => l['source-layer']).lastIndexOf('transportation');
  s.layers.splice(lastRoad < 0 ? s.layers.length : lastRoad + 1, 0, ...vl.lines);

  const sel = ['boolean', ['feature-state', 'sel'], false];
  const halo = sat ? 'rgba(0,0,0,.8)' : 'rgba(255,255,255,.95)';
  const vis = L => ({ visibility: visible.has(L.id) && !views.has('history') ? 'visible' : 'none' });   // the past replaces today's borders
  const each = (list, fn) => list.forEach(L => L.keys.forEach(k => fn(L, k)));
  const add = (k, layer) => s.layers.push({ ...layer, metadata: { 'bm:key': k } });   // setVisible finds a layer's parts by this key
  each([...LAYERS, ...PLACES], (L, k) => { const u = 'pmtiles://' + PM[k].source.getKey(), b = BUILD.bounds?.[k];   // known bounds: a file is opened only when the map shows a place it covers
    s.sources['s_' + k] = b ? { type: 'vector', tiles: [`${u}/{z}/{x}/{y}`], bounds: b.slice(0, 4), minzoom: b[4], maxzoom: b[5] } : { type: 'vector', url: u }; });
  const small = [...LAYERS].reverse();       // most detailed first, so bigger borders draw on top
  const areas = LAYERS.filter(L => L.geom !== 'point'), dots = LAYERS.filter(L => L.geom === 'point');
  each(small.filter(L => L.geom !== 'point'), (L, k) => {
    const sea = L.draw === 'sea';             // sea zones also tint the 12 and 24 nautical mile bands
    add(k, { id: 'f_' + k, type: 'fill', source: 's_' + k, 'source-layer': L.id, minzoom: sea ? 3 : L.tiles[0], layout: vis(L),
      paint: { 'fill-color': sea ? (sat ? '#7dd3fc' : '#0284c7') : '#2563eb',
        'fill-opacity': sea ? ['case', sel, 0.22, ['match', ['get', 'rank'], 0, 0.18, 1, 0.13, 2, 0.06, 0]] : ['case', sel, 0.14, 0] } });
  });
  each(small.filter(L => L.geom !== 'point'), (L, k) => {
    if (L.draw === 'sea') return seaLines(L, k, sat).forEach(l => add(k, { ...l, layout: { ...l.layout, ...vis(L) } }));
    const w = L.width, stops = [];
    for (let i = 0; i < w.length; i += 2) stops.push(w[i], w[i + 1]);
    add(k, { id: 'l_' + k, type: 'line', source: 's_' + k, 'source-layer': L.id, minzoom: L.minzoom,
      layout: { ...vis(L), 'line-join': 'round', 'line-cap': 'round' },
      paint: { 'line-color': sat ? lighten(L.color) : L.color, 'line-width': ['interpolate', ['linear'], ['zoom'], ...stops], 'line-opacity': 0.9,
        ...(L.dash ? { 'line-dasharray': L.dash } : {}) } });
  });
  each(areas, (L, k) => {
    add(k, { id: 'h_' + k, type: 'line', source: 's_' + k, 'source-layer': L.id, layout: { visibility: visible.has(L.id) ? 'visible' : 'none', 'line-join': 'round' },   // the outline of a picked border, also in the past
      paint: { 'line-color': '#2563eb', 'line-width': ['case', sel, 4, 0], 'line-opacity': ['case', sel, 1, 0] } });
  });
  each(dots, (L, k) => {   // point overlays (postal codes): a dot and the code, from their own zoom
    add(k, { id: 'l_' + k, type: 'circle', source: 's_' + k, 'source-layer': L.id, minzoom: L.minzoom, layout: vis(L),
      paint: { 'circle-radius': 3, 'circle-color': L.color, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } });
  });
  if (views.has('3d')) s.layers.push({ ...buildingLayers(sat), id: 'v_buildings', source: 'openmaptiles' });   // above every border line, below the names
  each(dots, (L, k) => {
    add(k, { id: 'n_' + k, type: 'symbol', source: 's_' + k, 'source-layer': L.id, minzoom: L.labels[0],
      layout: { ...vis(L), 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11, 'text-anchor': 'top', 'text-offset': [0, 0.5] },
      paint: { 'text-color': sat ? '#fff' : L.color, 'text-halo-color': halo, 'text-halo-width': 1.5 } });
  });
  each(areas, (L, k) => {
    add(k, { id: 'n_' + k, type: 'symbol', source: 's_' + k, 'source-layer': L.id + '_label',
      minzoom: L.labels[0], maxzoom: L.labels[1],
      layout: { ...vis(L), 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': L.kind === 'level' ? 12.5 : 11,
        'text-max-width': 8, 'text-padding': 6, 'symbol-sort-key': ['id'] },
      paint: { 'text-color': sat ? '#fff' : (L.kind === 'level' ? '#1f2937' : L.color), 'text-halo-color': halo, 'text-halo-width': 1.5 } });
    if (L.draw === 'sea') {   // names of maritime boundaries along the lines, with the treaty year
      add(k, { id: `n_${k}:lines`, type: 'symbol', source: 's_' + k, 'source-layer': 'sea_lines', minzoom: 5, filter: ['has', 'name'],
        layout: { ...vis(L), 'symbol-placement': 'line', 'symbol-spacing': 420, 'text-max-angle': 30, 'text-font': FONT, 'text-size': 10.5,
          'text-field': ['case', ['has', 'year'], ['concat', ['get', 'name'], ' (', ['get', 'year'], ')'], ['get', 'name']] },
        paint: { 'text-color': sat ? '#e0f2fe' : '#075985', 'text-halo-color': halo, 'text-halo-width': 1.4 } });
    }
  });
  if (views.has('history')) { s.sources.ohm = OHM; s.layers.push(...historyLayers(sat)); }
  s.layers.push(...vl.labels);   // stations, airports, road numbers: above the border labels, so they win label collisions
  s.sources.measure = { type: 'geojson', data: { type: 'FeatureCollection', features: [] } };
  s.layers.push({ id: 'm_fill', type: 'fill', source: 'measure', filter: ['==', ['geometry-type'], 'Polygon'], paint: { 'fill-color': '#f59e0b', 'fill-opacity': 0.18 } });
  s.layers.push({ id: 'm_line', type: 'line', source: 'measure', filter: ['==', ['geometry-type'], 'LineString'], paint: { 'line-color': '#d97706', 'line-width': 2.5, 'line-dasharray': [2, 1] } });
  s.layers.push({ id: 'm_pt', type: 'circle', source: 'measure', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 5, 'circle-color': '#fff', 'circle-stroke-color': '#d97706', 'circle-stroke-width': 2.5 } });
  s.sources.dir = { type: 'geojson', data: { type: 'FeatureCollection', features: [] } };
  const road = (id, on, color, width) => s.layers.push({ id, type: 'line', source: 'dir', filter: ['==', ['get', 'on'], on], layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': color, 'line-width': width } });
  road('dir_alt_edge', false, '#fff', 8); road('dir_alt', false, '#94a3b8', 5);
  road('dir_edge', true, '#fff', 10); road('dir_line', true, '#1d4ed8', 6);
  s.sources.near = { type: 'geojson', data: { type: 'FeatureCollection', features: [] } };   // the Nearby list, and a tapped river
  s.layers.push({ id: 'near_river', type: 'line', source: 'near', filter: ['==', ['geometry-type'], 'LineString'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#1d4ed8', 'line-width': 6, 'line-opacity': 0.55 } });
  s.layers.push({ id: 'near_pt', type: 'circle', source: 'near', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 8, 'circle-color': ['get', 'color'], 'circle-stroke-color': '#fff', 'circle-stroke-width': 2.5 } });
  s.layers.push({ id: 'near_name', type: 'symbol', source: 'near', filter: ['==', ['geometry-type'], 'Point'], layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 12, 'text-anchor': 'top', 'text-offset': [0, 0.8], 'text-max-width': 8 }, paint: { 'text-color': sat ? '#fff' : '#111827', 'text-halo-color': halo, 'text-halo-width': 1.6 } });
  s.sources.me = { type: 'geojson', data: { type: 'FeatureCollection', features: [] } };
  s.layers.push({ id: 'me_acc', type: 'fill', source: 'me', paint: { 'fill-color': '#2563eb', 'fill-opacity': 0.14, 'fill-outline-color': '#2563eb' } });
  s.sources['route-at'] = { type: 'geojson', data: { type: 'FeatureCollection', features: [] } };
  s.layers.push({ id: 'route_at', type: 'circle', source: 'route-at', paint: { 'circle-radius': 7, 'circle-color': '#92400e', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2.5 } });
  return s;
}

// Maritime boundaries come from their own tile layer (sea_lines): the zones' own outlines would also run along every coast.
function seaLines(L, k, sat) {
  const c = sat ? '#7dd3fc' : L.color;
  const w = (a, b, d) => ['interpolate', ['linear'], ['zoom'], 2, a, 6, b, 10, d];
  const line = (style, paint, minzoom = L.minzoom) => ({ id: `l_${k}:${style}`, type: 'line', source: 's_' + k, 'source-layer': 'sea_lines', minzoom,
    filter: ['==', ['get', 'style'], style], layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': c, ...paint } });
  return [
    line('baseline', { 'line-color': sat ? '#cbd5e1' : '#64748b', 'line-width': 0.8, 'line-dasharray': [2, 2], 'line-opacity': 0.8 }, 5),
    line('limit', { 'line-width': w(0.8, 1.3, 2), 'line-dasharray': [0, 2] }),     // 200 nautical mile limit: dots (round caps)
    line('median', { 'line-width': w(0.7, 1.3, 2), 'line-dasharray': [3, 2] }),    // median lines and claims not settled by treaty
    line('unsettled', { 'line-color': sat ? '#fda4af' : '#be123c', 'line-width': w(0.7, 1.3, 2), 'line-dasharray': [1.5, 1.5] }),
    line('joint', { 'line-width': w(0.7, 1.3, 2), 'line-dasharray': [4, 2, 1, 2] }),
    line('agreed', { 'line-width': w(0.8, 1.6, 2.4) }),                            // treaties and court rulings
  ];
}

/* ------------------------------------------------------------------ map views (OpenStreetMap roads, railways, water; terrain) */
function viewLayers(sat, hasContours) {
  const out = { low: [], lines: [], labels: [] };
  const lay = (group, view, l) => out[group].push({ source: 'openmaptiles', ...l, id: 'v_' + l.id, metadata: { 'bm:view': view },
    layout: { ...l.layout, visibility: views.has(view) ? 'visible' : 'none' } });
  const halo = sat ? 'rgba(0,0,0,.8)' : 'rgba(255,255,255,.95)';
  const z = (...stops) => ['interpolate', ['linear'], ['zoom'], ...stops];
  const cls = (...c) => ['match', ['get', 'class'], c, true, false];
  const notTunnel = ['!=', ['get', 'brunnel'], 'tunnel'];

  if (views.has('terrain')) {   // the elevation sources exist only while this view is on
    lay('low', 'terrain', { id: 'hillshade', type: 'hillshade', source: 'dem',
      paint: { 'hillshade-exaggeration': 0.5, 'hillshade-shadow-color': '#3f3424', 'hillshade-accent-color': '#3f3424', 'hillshade-highlight-color': '#ffffff' } });
    if (hasContours) {
      lay('low', 'terrain', { id: 'contour', type: 'line', source: 'contours', 'source-layer': 'contours', minzoom: 10,
        paint: { 'line-color': sat ? 'rgba(255,255,255,.5)' : 'rgba(84,41,8,.5)', 'line-width': ['match', ['get', 'level'], 1, 1.2, 0.55] } });
      lay('low', 'terrain', { id: 'contour_label', type: 'symbol', source: 'contours', 'source-layer': 'contours', minzoom: 11, filter: ['>', ['get', 'level'], 0],
        layout: { 'symbol-placement': 'line', 'symbol-spacing': 260, 'text-field': ['concat', ['number-format', ['get', 'ele'], {}], ' m'], 'text-font': FONT, 'text-size': 11,
          'text-pitch-alignment': 'viewport' },   // upright in 3D: lying on the slope they can't be read
        paint: { 'text-color': sat ? '#fff' : '#5b2a08', 'text-halo-color': halo, 'text-halo-width': 1.4 } });
    }
    lay('labels', 'terrain', { id: 'peak', type: 'circle', 'source-layer': 'mountain_peak', minzoom: 9, filter: cls('peak', 'volcano'),
      paint: { 'circle-radius': 3, 'circle-color': '#854d0e', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } });
    lay('labels', 'terrain', { id: 'peak_name', type: 'symbol', 'source-layer': 'mountain_peak', minzoom: 9, filter: cls('peak', 'volcano'),
      layout: { 'text-field': ['case', ['has', 'ele'], ['concat', ['coalesce', ...PEAK_NAME, 'Peak'], '\n', ['number-format', ['get', 'ele'], {}], ' m'], ['coalesce', ...PEAK_NAME, '']],
        'symbol-sort-key': ['-', 0, ['to-number', ['get', 'ele'], 0]],   // where names would overlap, the highest peak keeps its name
        'text-font': FONT, 'text-size': 12.5, 'text-anchor': 'top', 'text-offset': [0, 0.5], 'text-max-width': 8 },
      paint: { 'text-color': sat ? '#fff' : '#431407', 'text-halo-color': halo, 'text-halo-width': 2 } });
  }

  // water: lakes, reservoirs and tanks (seasonal ones lighter), rivers, canals and streams
  lay('low', 'water', { id: 'water', type: 'fill', 'source-layer': 'water', filter: ['all', ['!=', ['get', 'class'], 'ocean'], notTunnel],
    paint: { 'fill-color': '#2563eb', 'fill-opacity': ['case', ['==', ['get', 'intermittent'], 1], 0.22, 0.42] } });
  lay('low', 'water', { id: 'water_edge', type: 'line', 'source-layer': 'water', minzoom: 11, filter: ['!=', ['get', 'class'], 'ocean'],
    paint: { 'line-color': '#1d4ed8', 'line-width': 0.7, 'line-opacity': 0.7 } });
  lay('low', 'water', { id: 'river', type: 'line', 'source-layer': 'waterway', filter: cls('river', 'canal'), layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': ['match', ['get', 'class'], 'canal', '#0e7490', '#1d4ed8'], 'line-width': z(4, 0.6, 8, 1.4, 12, 3, 16, 7) } });
  lay('low', 'water', { id: 'stream', type: 'line', 'source-layer': 'waterway', minzoom: 11, filter: ['!', cls('river', 'canal')], layout: { 'line-cap': 'round' },
    paint: { 'line-color': '#3b82f6', 'line-width': z(11, 0.6, 16, 2.2), 'line-opacity': ['case', ['==', ['get', 'intermittent'], 1], 0.55, 0.9] } });
  lay('labels', 'water', { id: 'river_name', type: 'symbol', 'source-layer': 'waterway', minzoom: 8, filter: ['all', ['has', 'name'], cls('river', 'canal')],
    layout: { 'symbol-placement': 'line', 'symbol-spacing': 320, 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-letter-spacing': 0.06 },
    paint: { 'text-color': sat ? '#bfdbfe' : '#1e40af', 'text-halo-color': halo, 'text-halo-width': 1.4 } });
  lay('labels', 'water', { id: 'lake_name', type: 'symbol', 'source-layer': 'water_name', minzoom: 7,
    filter: ['all', ['==', ['geometry-type'], 'Point'], ['!', cls('ocean')]],
    layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-max-width': 7 },
    paint: { 'text-color': sat ? '#bfdbfe' : '#1e3a8a', 'text-halo-color': halo, 'text-halo-width': 1.4 } });

  // parks and protected areas: national parks, nature reserves, wildlife sanctuaries, reserve forests (OpenStreetMap)
  const poly = ['match', ['geometry-type'], ['Polygon', 'MultiPolygon'], true, false];
  lay('low', 'nature', { id: 'park', type: 'fill', 'source-layer': 'park', filter: poly,
    paint: { 'fill-color': '#16a34a', 'fill-opacity': sat ? 0.2 : 0.14 } });
  lay('low', 'nature', { id: 'park_edge', type: 'line', 'source-layer': 'park', filter: poly,
    paint: { 'line-color': sat ? '#86efac' : '#15803d', 'line-width': z(4, 0.6, 10, 1.5, 14, 2.6), 'line-dasharray': [3, 1.5] } });
  lay('labels', 'nature', { id: 'park_name', type: 'symbol', 'source-layer': 'park', minzoom: 6,
    filter: ['match', ['geometry-type'], ['Point', 'MultiPoint'], true, false],
    layout: { 'text-field': ['coalesce', ['get', 'name_en'], ['get', 'name']], 'text-font': FONT, 'text-size': 11.5, 'text-max-width': 8,
      'symbol-sort-key': ['coalesce', ['get', 'rank'], 99] },
    paint: { 'text-color': sat ? '#dcfce7' : '#166534', 'text-halo-color': halo, 'text-halo-width': 1.5 } });

  // named places: waterfalls and dams with the water view, peaks and camps with the mountains, temples and forts with the sights
  if (BY.spot) for (const g of ['water', 'hike', 'sights']) {
    const kinds = Object.keys(KIND).filter(k => KIND[k][1] === g && k !== 'river');
    lay('labels', g, { id: `spot_${g}`, type: 'symbol', source: 's_' + BY.spot.keys[0], 'source-layer': 'spot', filter: ['match', ['get', 'k'], kinds, true, false],
      layout: { 'icon-image': ['concat', 'bm-k-', ['get', 'k']], 'icon-size': z(5, 0.7, 11, 0.95), 'symbol-sort-key': ['get', 'i'], 'text-optional': true, 'icon-allow-overlap': ['step', ['zoom'], false, 12, true],
        'text-field': ['coalesce', ['get', 'en'], ['get', 'name']], 'text-font': FONT, 'text-size': 11.5, 'text-max-width': 8,
        'text-variable-anchor': ['top', 'bottom', 'right', 'left'], 'text-radial-offset': 0.95, 'text-justify': 'auto' },
      paint: { 'text-color': sat ? '#fff' : { water: '#1e3a8a', hike: '#713f12', sights: '#7c2d12' }[g], 'text-halo-color': halo, 'text-halo-width': 1.5 } });
  }
  lay('lines', 'hike', { id: 'trail_case', type: 'line', 'source-layer': 'transportation', minzoom: 12, filter: cls('path', 'track'), layout: { 'line-cap': 'round' },
    paint: { 'line-color': halo, 'line-width': z(12, 2, 16, 5) } });
  lay('lines', 'hike', { id: 'trail', type: 'line', 'source-layer': 'transportation', minzoom: 12, filter: cls('path', 'track'),
    paint: { 'line-color': '#b45309', 'line-width': z(12, 1, 16, 2.6), 'line-dasharray': [2.5, 1.2] } });
  lay('labels', 'hike', { id: 'trail_name', type: 'symbol', 'source-layer': 'transportation_name', minzoom: 13, filter: ['all', ['has', 'name'], cls('path', 'track')],
    layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11 },
    paint: { 'text-color': sat ? '#fff' : '#92400e', 'text-halo-color': halo, 'text-halo-width': 1.4 } });

  // house numbers, shops and services (OpenStreetMap)
  const poiName = ['coalesce', ['get', 'name_en'], ['get', 'name'], ''];
  lay('labels', 'detail', { id: 'poi_dot', type: 'circle', 'source-layer': 'poi', minzoom: 15,
    paint: { 'circle-radius': z(15, 2, 18, 4), 'circle-stroke-color': '#fff', 'circle-stroke-width': 1,
      'circle-color': ['match', ['get', 'class'], ['hospital', 'pharmacy', 'doctors', 'clinic', 'dentist'], '#dc2626', ['school', 'college', 'library'], '#7c3aed',
        ['bus', 'railway', 'fuel', 'parking'], '#1d4ed8', ['police', 'fire_station', 'town_hall', 'post', 'bank', 'atm'], '#0f766e', '#c2410c'] } });
  lay('labels', 'detail', { id: 'poi_name', type: 'symbol', 'source-layer': 'poi', minzoom: 15.5, filter: ['!=', poiName, ''],
    layout: { 'text-field': poiName, 'text-font': FONT, 'text-size': 11, 'text-anchor': 'top', 'text-offset': [0, 0.5], 'text-max-width': 8, 'symbol-sort-key': ['coalesce', ['get', 'rank'], 99] },
    paint: { 'text-color': sat ? '#fff' : '#374151', 'text-halo-color': halo, 'text-halo-width': 1.4 } });
  lay('labels', 'detail', { id: 'housenumber', type: 'symbol', 'source-layer': 'housenumber', minzoom: 17,
    layout: { 'text-field': ['get', 'housenumber'], 'text-font': FONT, 'text-size': 11 },
    paint: { 'text-color': sat ? '#fff' : '#6b7280', 'text-halo-color': halo, 'text-halo-width': 1.2 } });

  // roads: expressways and national / state highways with their numbers (OpenStreetMap ref, e.g. NH48, SH17)
  const major = cls('motorway', 'trunk', 'primary', 'secondary');
  const color = ['match', ['get', 'class'], 'motorway', '#b91c1c', 'trunk', '#ea580c', 'primary', '#f59e0b', 'secondary', '#facc15', '#fde68a'];
  const wid = (m, t, p, o) => ['match', ['get', 'class'], 'motorway', m, 'trunk', t, 'primary', p, o];
  // every other road OpenStreetMap has (the tiles carry them from zoom 12-14): drawn first, so the big roads sit on top
  const local = cls('tertiary', 'minor', 'service', 'busway');
  lay('lines', 'roads', { id: 'road_local_case', type: 'line', 'source-layer': 'transportation', minzoom: 9, filter: ['all', local, notTunnel],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': sat ? 'rgba(15,23,42,.6)' : '#9ca3af', 'line-width': z(9, ['match', ['get', 'class'], 'tertiary', 1.6, 0.8], 13, ['match', ['get', 'class'], 'tertiary', 5, 'service', 2.4, 3.6], 16, ['match', ['get', 'class'], 'tertiary', 13, 'service', 6, 10]) } });
  lay('lines', 'roads', { id: 'road_local', type: 'line', 'source-layer': 'transportation', minzoom: 9, filter: ['all', local, notTunnel],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': ['match', ['get', 'class'], 'tertiary', '#fde68a', '#ffffff'], 'line-width': z(9, ['match', ['get', 'class'], 'tertiary', 0.9, 0.4], 13, ['match', ['get', 'class'], 'tertiary', 3.6, 'service', 1.4, 2.6], 16, ['match', ['get', 'class'], 'tertiary', 11, 'service', 4.5, 8]) } });
  lay('lines', 'roads', { id: 'road_track', type: 'line', 'source-layer': 'transportation', minzoom: 12, filter: ['==', ['get', 'class'], 'track'],
    paint: { 'line-color': sat ? '#fde68a' : '#a16207', 'line-width': z(12, 0.8, 16, 2.4), 'line-dasharray': [3, 1.5] } });
  lay('lines', 'roads', { id: 'road_path', type: 'line', 'source-layer': 'transportation', minzoom: 14, filter: ['==', ['get', 'class'], 'path'],
    layout: { 'line-cap': 'round' }, paint: { 'line-color': sat ? '#f1f5f9' : '#64748b', 'line-width': z(14, 0.8, 17, 2), 'line-dasharray': [0, 2] } });
  lay('lines', 'roads', { id: 'road_case', type: 'line', 'source-layer': 'transportation', minzoom: 5, filter: ['all', major, notTunnel],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': sat ? 'rgba(15,23,42,.7)' : '#fff', 'line-width': z(5, wid(2.4, 2.2, 1.4, 1), 10, wid(6, 5.4, 4.2, 3.2), 15, wid(15, 13, 11, 9)) } });
  lay('lines', 'roads', { id: 'road', type: 'line', 'source-layer': 'transportation', minzoom: 5, filter: ['all', major, notTunnel],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': color, 'line-width': z(5, wid(1.4, 1.2, 0.8, 0.5), 10, wid(4, 3.4, 2.6, 2), 15, wid(11, 9.5, 8, 6.5)) } });
  // warnings, worldwide from OpenStreetMap: roads and bridges under construction, fords, roads closed to the public
  const building = ['in', '_construction', ['to-string', ['get', 'class']]], ford = ['==', ['get', 'brunnel'], 'ford'];
  lay('lines', 'roads', { id: 'road_build_case', type: 'line', 'source-layer': 'transportation', minzoom: 9, filter: building,
    paint: { 'line-color': sat ? 'rgba(15,23,42,.7)' : '#fff', 'line-width': z(9, 3.5, 14, 8, 17, 16) } });
  lay('lines', 'roads', { id: 'road_build', type: 'line', 'source-layer': 'transportation', minzoom: 9, filter: building,
    paint: { 'line-color': '#dc2626', 'line-width': z(9, 2, 14, 5, 17, 11), 'line-dasharray': [1.2, 0.8] } });
  lay('lines', 'roads', { id: 'ford', type: 'line', 'source-layer': 'transportation', minzoom: 11, filter: ford,
    paint: { 'line-color': '#0284c7', 'line-width': z(11, 3, 16, 10), 'line-dasharray': [0.7, 0.5] } });
  lay('lines', 'roads', { id: 'road_closed', type: 'line', 'source-layer': 'transportation', minzoom: 13,
    filter: ['all', ['any', ['==', ['get', 'access'], 'no'], ['==', ['get', 'access'], false]], cls('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'minor')],
    layout: { 'line-cap': 'round' },
    paint: { 'line-color': '#b91c1c', 'line-width': z(13, 1.4, 17, 3.2), 'line-dasharray': [0, 2.4] } });
  lay('labels', 'roads', { id: 'hazard_label', type: 'symbol', 'source-layer': 'transportation', minzoom: 13, filter: ['any', building, ford],
    layout: { 'symbol-placement': 'line-center', 'text-font': FONT, 'text-size': 11, 'text-max-angle': 40,
      'text-field': ['case', ford, 'Ford', ['==', ['get', 'brunnel'], 'bridge'], 'Bridge under construction', 'Under construction'] },
    paint: { 'text-color': ['case', ford, '#075985', '#991b1b'], 'text-halo-color': halo, 'text-halo-width': 1.6 } });
  lay('labels', 'roads', { id: 'road_ref', type: 'symbol', 'source-layer': 'transportation_name', minzoom: 6,
    filter: ['all', ['has', 'ref'], ['<=', ['length', ['to-string', ['get', 'ref']]], 9], major],
    layout: { 'symbol-placement': 'line', 'symbol-spacing': 380, 'text-field': ['get', 'ref'], 'text-font': FONT, 'text-size': 10.5,
      'text-rotation-alignment': 'viewport', 'text-pitch-alignment': 'viewport', 'text-padding': 6 },
    paint: { 'text-color': ['match', ['get', 'class'], 'secondary', '#422006', '#fff'], 'text-halo-color': color, 'text-halo-width': 2.4 } });
  if (base !== 'streets') {   // the street map labels its own roads
    lay('labels', 'roads', { id: 'road_name', type: 'symbol', 'source-layer': 'transportation_name', minzoom: 13, filter: ['has', 'name'],
      layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11 },
      paint: { 'text-color': sat ? '#fff' : '#334155', 'text-halo-color': halo, 'text-halo-width': 1.3 } });
  }

  // railways (track pattern), metro lines; overview lines and stations worldwide from our own rail tiles
  const rail = ['all', ['==', ['get', 'class'], 'rail'], notTunnel];
  if (BY.rail) {   // Natural Earth overview lines until OpenStreetMap's railways are in the tiles (main lines from 8, all from 10)
    lay('lines', 'rail', { id: 'rail_overview', type: 'line', source: 's_' + BY.rail.keys[0], 'source-layer': 'rail_lines', maxzoom: 10,
      filter: ['==', ['get', 'kind'], 'rail'], layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: { 'line-color': sat ? '#f8fafc' : '#374151', 'line-width': z(3, 0.5, 6, 1, 9, 1.8), 'line-opacity': z(9.2, 0.9, 10, 0) } });
  }
  lay('lines', 'rail', { id: 'rail', type: 'line', 'source-layer': 'transportation', minzoom: 4, filter: rail,
    paint: { 'line-color': sat ? '#f8fafc' : '#1f2937', 'line-width': z(4, 0.6, 8, 1.4, 12, 3, 16, 5) } });
  lay('lines', 'rail', { id: 'rail_ties', type: 'line', 'source-layer': 'transportation', minzoom: 8, filter: rail,
    paint: { 'line-color': sat ? '#1f2937' : '#fff', 'line-width': z(8, 0.6, 12, 1.6, 16, 3), 'line-dasharray': [3, 3] } });
  lay('lines', 'rail', { id: 'metro', type: 'line', 'source-layer': 'transportation', minzoom: 9, filter: ['==', ['get', 'class'], 'transit'],
    layout: { 'line-cap': 'round' }, paint: { 'line-color': '#7c3aed', 'line-width': z(9, 1, 12, 2.5, 16, 5) } });
  if (BY.rail && BUILD.counts?.rail !== 0) {   // stations: big junctions from zoom 7, other stations from 8-9, halts and metro from 11; the code in brackets
    const station = (id, extra) => lay('labels', 'rail', { id, type: 'symbol', source: 's_' + BY.rail.keys[0], 'source-layer': 'rail', ...extra,
      layout: { 'icon-image': ['match', ['get', 'kind'], 'metro', 'bm-metro', 'halt', 'bm-halt', 'bm-train'],
        'icon-size': z(6, 0.75, 12, 1), 'symbol-sort-key': ['get', 'z'], 'text-optional': true,
        'text-field': ['case', ['has', 'ref'], ['concat', ['get', 'name'], ' (', ['get', 'ref'], ')'], ['get', 'name']],
        'text-font': FONT, 'text-size': ['case', ['<=', ['get', 'z'], 7], 12, 11], 'text-max-width': 9,
        'text-variable-anchor': ['top', 'bottom', 'right', 'left'], 'text-radial-offset': 0.95, 'text-justify': 'auto', ...extra.layout },
      paint: { 'text-color': sat ? '#fff' : '#111827', 'text-halo-color': halo, 'text-halo-width': 1.5 } });
    station('station', { maxzoom: 11, layout: {} });                                    // zoomed out: stations take turns, so the map stays readable
    station('station_all', { minzoom: 11, layout: { 'icon-allow-overlap': true } });   // zoomed in: every station's icon, names where they fit
  } else {   // no stations in this build (the rail layer may still have its overview lines): OpenFreeMap's stations, from zoom 12
    const omt = ['all', cls('railway', 'rail'), ['!', ['match', ['get', 'subclass'], ['subway_entrance', 'train_station_entrance', 'tram_stop', 'platform'], true, false]]];
    lay('labels', 'rail', { id: 'station_osm', type: 'symbol', 'source-layer': 'poi', minzoom: 12, filter: ['all', omt, ['has', 'name']],
      layout: { 'icon-image': 'bm-train', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-optional': true,
        'text-variable-anchor': ['top', 'bottom', 'right', 'left'], 'text-radial-offset': 0.95, 'text-max-width': 8 },
      paint: { 'text-color': sat ? '#fff' : '#111827', 'text-halo-color': halo, 'text-halo-width': 1.5 } });
  }
  if (BY.airport) {   // airports: big international ones from zoom 3 (code only until zoom 8), others with flights from 5, airfields from 7
    const src = 's_' + BY.airport.keys[0];
    lay('lines', 'air', { id: 'runway', type: 'line', source: src, 'source-layer': 'runways', minzoom: 9,
      paint: { 'line-color': sat ? '#e2e8f0' : '#64748b', 'line-width': z(9, 1.5, 12, 5, 15, 22) } });
    lay('labels', 'air', { id: 'airport', type: 'symbol', source: src, 'source-layer': 'airport',
      layout: { 'icon-image': ['match', ['get', 'kind'], 'international', 'bm-air-intl', 'scheduled', 'bm-air-dom', 'bm-air-field'],
        'icon-size': z(3, 0.8, 8, 1), 'symbol-sort-key': ['match', ['get', 'kind'], 'international', 0, 'scheduled', 1, 2], 'text-optional': true,
        'text-field': ['step', ['zoom'], ['coalesce', ['get', 'iata'], ['get', 'name']], 8,
          ['case', ['has', 'iata'], ['concat', ['get', 'name'], ' (', ['get', 'iata'], ')'], ['get', 'name']]],
        'text-font': FONT, 'text-size': 11.5, 'text-max-width': 9,
        'text-variable-anchor': ['top', 'bottom', 'right', 'left'], 'text-radial-offset': 1, 'text-justify': 'auto' },
      paint: { 'text-color': sat ? '#e0f2fe' : '#0c4a6e', 'text-halo-color': halo, 'text-halo-width': 1.5 } });
  }
  return out;
}

let contourLib = null, contourReady = null;   // Promise<{dem, url} | null>, loaded the first time the terrain view is on
function contourSource() {
  return contourLib ||= new Promise(resolve => {
    const give = v => { clearTimeout(timer); if (!v) contourLib = null; contourReady = v; resolve(v); };   // a failed load is retried next time
    const timer = setTimeout(() => give(null), 10000);
    const sc = Object.assign(document.createElement('script'), { src: CONTOURS_JS, async: true });
    sc.onload = () => {
      try {
        const dem = new mlcontour.DemSource({ url: DEM.tiles[0], encoding: 'terrarium', maxzoom: DEM.maxzoom, worker: true, cacheSize: 100, timeoutMs: 15000 });
        dem.setupMaplibre(maplibregl);
        give({ dem: dem.sharedDemProtocolUrl, url: dem.contourProtocolUrl({ multiplier: 1, elevationKey: 'ele', levelKey: 'level', contourLayer: 'contours',
          thresholds: { 9: [200, 1000], 10: [100, 500], 11: [50, 250], 12: [20, 100], 13: [10, 50] } }) });   // zoom: [minor, major] metres
      } catch (e) { console.warn('contours', e); give(null); }
    };
    sc.onerror = () => { console.warn('contour library unavailable'); give(null); };
    document.head.append(sc);
  });
}

// Rebuild the style. Terrain is switched off first: MapLibre 4.7's style diff can't change terrain (it falls back to
// reloading everything), and apply3D() switches it back on once the elevation source is in the new style.
async function restyle(waitForContours = true) {
  const s = await buildStyle(waitForContours);
  if (!map) return;
  try { map.setTerrain(null); } catch { /* none set */ }
  map.setStyle(s);
  apply3D();
}

// 3D needs the elevation source, which buildStyle adds while terrain or 3D is on
function apply3D() {
  if (!map) return;
  const on = views.has('3d');
  showTilt();
  if (!on) { stretched = 0; tagRoofs().catch(() => {}); }
  if (on && !map.getSource('dem3d')) return;   // the style is still loading: style.load calls this again
  try { on ? raise() : map.setTerrain(null); } catch (e) { console.warn('terrain', e); }
  if (on) {
    map.setMaxPitch(75); map.dragRotate.enable(); map.touchZoomRotate.enableRotation();
    if (!nav) { nav = new maplibregl.NavigationControl({ showZoom: false, visualizePitch: true }); map.addControl(nav, 'bottom-right'); }
    if (map.getPitch() < 5 || leaning?.pitch === 0) lean({ pitch: 60 });   // flat, or just on its way back to flat
  } else {
    if (nav) { map.removeControl(nav); nav = null; }
    map.dragRotate.disable(); map.touchZoomRotate.disableRotation();
    flatten();
  }
}
function showTilt() {   // the button, the sky and the legend: at once, the map follows when its style is ready
  const on = views.has('3d'), b = $('#tiltBtn');
  b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); document.body.classList.toggle('tilted', on);
  drawLegend();
}
// Turning to a tilt: finished also when something else moves the map meanwhile (a new live position, a search result)
let leaning = null, leanTries = 0, fingers = 0;   // {pitch, bearing?} while on the way; fingers (or a mouse button) down
function lean(v) { leaning = v; leanTries = 0; if (!map.isMoving() && !fingers) map.easeTo({ ...v, duration: 800 }); }   // else at the end of that movement
function leanOn() {   // at the end of every movement
  if (!leaning || map.isMoving() || fingers) return;   // never out of someone's hands: the last finger up calls this again
  const there = Math.abs(map.getPitch() - leaning.pitch) < 1 && !(leaning.bearing === 0 && map.getBearing());
  if (!there && leanTries++ < 5) return void setTimeout(() => { if (leaning && !map.isMoving() && !fingers) map.easeTo({ ...leaning, duration: 500 }); });
  leaning = null;
  if (!views.has('3d')) { if (!there) map.jumpTo({ pitch: 0, bearing: 0 }); map.setMaxPitch(0); }
}
function flatten() {   // flat again and facing north: there is no compass any more
  if (map.getPitch() || map.getBearing()) lean({ pitch: 0, bearing: 0 });
  else { leaning = null; map.setMaxPitch(0); }
}
// 3D brings the land heights with it, and takes them away again if they were not on before
function tilt(on) {
  on ? views.add('3d') : views.delete('3d');
  if (on && !views.has('terrain')) { views.add('terrain'); heights.hillsBy3d = true; }
  else if (!on && heights.hillsBy3d) { views.delete('terrain'); heights.hillsBy3d = false; }
}
let settleTimer = null, soonTimer = null;
function soon() { soonTimer ||= setTimeout(() => { soonTimer = null; if (map && !map.isMoving()) { settle(); hint(); } }, 300); }   // elevation has arrived: show it without waiting for the other map files
function settle() {   // the map has come to rest: the colour scale, its numbers and the roof tags follow what is on screen
  clearTimeout(settleTimer);
  if (!relief()) return;
  setScale();
  tagRoofs().catch(e => console.warn('roof tags', e));
}

async function setView(id, on) {
  if (id === '3d') tilt(on); else on ? views.add(id) : views.delete(id);
  if (id === 'terrain') heights.hillsBy3d = false;   // chosen by hand now
  store.set('views', [...views].filter(v => v !== 'history' && v !== '3d' && !(v === 'terrain' && heights.hillsBy3d)));   // the past and 3D are not kept for the next visit: a link to them is
  if (id === 'history') {   // the year bar and the sheet follow, map or not
    if (on && measuring) setMeasure(false);
    if (on && dir.on) setDir(false);
    yearBar(on);
    if (!on) { const b = $('#histBox'); if (b) b.innerHTML = ''; } else if ($('#histBox')) refreshHist();
  }
  if (!map) return;
  if (id === 'history') {
    await restyle();   // a different set of borders
  } else if (id === 'terrain' || id === '3d') {
    showTilt();
    await restyle(false);
    if (on !== views.has(id)) return;   // pressed again meanwhile
    if (!relief()) grids.clear();
    const z = map.getZoom();
    if (on && id === '3d') toast(z < 9 ? 'Zoom in on hills or a town to see them rise' : z < BUILDINGS_FROM ? 'Zoom in to a town to see its buildings' : matchMedia('(pointer: coarse)').matches ? 'Two fingers: twist to turn, slide up or down to tilt' : 'Drag with the right mouse button to turn and tilt', 4500);
    else if (on && z < 9) toast('Zoom in to see contour lines');
  } else {
    for (const l of map.getStyle()?.layers || []) if (l.metadata?.['bm:view'] === id) map.setLayoutProperty(l.id, 'visibility', on ? 'visible' : 'none');
  }
}

/* ------------------------------------------------------------------ heights: land in colours, hills and buildings in 3D */
// The terrain view colours the land by height, shades the hills and draws contour lines; the 3D view (the 3D button) tilts the
// map, raises the hills and stands the buildings up in the colour of their height. The legend explains both and opens the settings.
const RAMP = ['#eef7dc', '#cbe09b', '#d9c06a', '#ca9748', '#a96a37', '#7e4327', '#4c211a'];   // low to high; every step is darker, so it also reads without telling green from brown
const LAND_ALPHA = 0.78;
const TALL = [[0, '#b9acf4'], [10, '#9d8bee'], [25, '#8068e7'], [50, '#6448da'], [100, '#4a30ad'], [200, '#2b186e']];   // buildings: from this many metres, this colour
const NOT_KNOWN = '#bcc3cc';
const NO_HEIGHT = 5;        // the street map's tiles give a building without a height or number of floors exactly 5 m
const BUILDINGS_FROM = 14;  // zoom from which the tiles have building heights
const heights = { lo: 0, hi: 0, min: null, max: null, tint: store.get('tint', true), stretch: 'auto', hillsBy3d: false, failed: false };   // lo–hi: the colour scale; min, max: what is on screen
const relief = () => views.has('terrain') || views.has('3d');
const metres = m => `${(Math.round(m) + 0).toLocaleString(NUM)} m`;   // + 0: no "-0"

// Elevation tiles as grids of 256 × 256 heights: the colours, the numbers in the legend and the height in the chip come from them
const GRID = 256, grids = new Map();   // 'z/x/y' -> {z, x, y, h: Float32Array once loaded, p: Promise<h>}
function landGrid(z, x, y) {
  const k = `${z}/${x}/${y}`, old = grids.get(k);
  if (old) { grids.delete(k); grids.set(k, old); return old.p; }   // used again: the last to go
  const g = { z, x, y, h: null };
  g.p = (async () => {
    const r = await fetch(DEM.tiles[0].replace('{z}', z).replace('{x}', x).replace('{y}', y));
    if (r.status === 404 || r.status === 204) return new Float32Array(GRID * GRID);   // no elevation tile there: open sea
    if (!r.ok) throw new Error(`${r.status} elevation tile`);
    const img = await createImageBitmap(await r.blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }), W = img.width, s = W / GRID;
    let px;
    if (canvasNoisy()) {
      if (typeof VideoFrame === 'undefined') throw new Error('no exact pixel reads in this browser');
      px = await readFrame(img, 0, 0, W, W);
    } else {
      const c = Object.assign(document.createElement('canvas'), { width: W, height: W }).getContext('2d', { willReadFrequently: true });
      c.drawImage(img, 0, 0);
      px = c.getImageData(0, 0, W, W).data;
    }
    const h = new Float32Array(GRID * GRID);
    for (let j = 0, n = 0; j < GRID; j++) for (let i = 0; i < GRID; i++, n++) { const o = (Math.floor(j * s) * W + Math.floor(i * s)) * 4; h[n] = px[o] * 256 + px[o + 1] + px[o + 2] / 256 - 32768; }
    return h;
  })();
  g.p.then(h => { g.h = h; heights.failed = false; soon(); }, () => { grids.delete(k); heights.failed = true; soon(); });
  grids.set(k, g);
  if (grids.size > Math.max(48, innerWidth * innerHeight / 60000)) grids.delete(grids.keys().next().value);
  return g.p;
}
function heightNow(ll) {   // height of the land from the grids already here: no download; null when none covers the spot
  for (let z = Math.min(DEM.maxzoom, Math.round(map.getZoom())), i = 0; z >= 0 && i < 5; z--, i++) {
    const t = MVT.tileAt(((ll.lng + 540) % 360) - 180, ll.lat, z), h = grids.get(`${z}/${t.x}/${t.y}`)?.h;
    if (h) return h[Math.min(GRID - 1, Math.floor(t.fy * GRID)) * GRID + Math.min(GRID - 1, Math.floor(t.fx * GRID))];
  }
  return null;
}
const rgbOf = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
const landRGB = Array.from({ length: 256 }, (_, i) => {
  const x = i / 255 * (RAMP.length - 1), k = Math.min(RAMP.length - 2, Math.floor(x)), a = rgbOf(RAMP[k]), b = rgbOf(RAMP[k + 1]);
  return a.map((v, c) => Math.round(v + (b[c] - v) * (x - k)));
});
// The colours are drawn in the browser, tile by tile: "land://<lowest>/<highest>/z/x/y"
async function landTile({ url }) {
  const [lo, hi, z, x, y] = url.slice(7).split('/').map(Number), h = await landGrid(z, x, y), out = new ImageData(GRID, GRID), d = out.data;
  if (hi > lo) for (let n = 0, o = 0; n < h.length; n++, o += 4) {
    if (h[n] === 0 || h[n] < -500) continue;   // the sea is exactly 0 in this data: it stays as the base map draws it
    const c = landRGB[Math.max(0, Math.min(255, Math.round((h[n] - lo) / (hi - lo) * 255)))];
    d[o] = c[0]; d[o + 1] = c[1]; d[o + 2] = c[2]; d[o + 3] = 255;
  }
  return { data: await createImageBitmap(out) };
}
const landURL = () => `land://${heights.lo}/${heights.hi}/{z}/{x}/{y}`;
const PEAK_NAME = ['name:en', 'name:latin', 'name_en', 'name'].map(k => ['get', k]);   // name_en is the local name where there is no English one

// Where the screen looks at the ground, from the camera alone. The library's own answer reads the terrain back from the
// graphics card, far too slow for many points. All in pixels at the zoom of the map, from its middle: x east, y north, z up.
function camera() {
  const c = map.getContainer(), W = c.clientWidth, H = c.clientHeight, p = map.getPitch() * Math.PI / 180, b = map.getBearing() * Math.PI / 180;
  return { W, H, D: 1.5 * H, sp: Math.sin(p), cp: Math.cos(p), sb: Math.sin(b), cb: Math.cos(b), p };   // D: distance to the middle of the map, for the library's field of view (36.87°)
}
const inSky = pt => { const c = camera(); return (pt.y - c.H / 2) * c.sp + c.D * c.cp <= 0; };   // a tap above the horizon
function groundAt(c, px, py) {   // a point above the horizon counts as the ground far away in that direction
  const dy = Math.max(py - c.H / 2, -c.D * Math.tan(Math.min(1.5, 84 * Math.PI / 180 - c.p))), t = c.D * c.cp / (dy * c.sp + c.D * c.cp);
  const right = (px - c.W / 2) * t, fwd = c.D * (c.cp * (c.D * c.sp - dy * c.cp) / (c.D * c.cp + dy * c.sp) - c.sp);
  return [right * c.cb + fwd * c.sb, fwd * c.cb - right * c.sb];
}
function onScreen(c, ll, up) {   // the point `up` metres above the ground at ll, on the screen; null behind the camera
  const M = maplibregl.MercatorCoordinate, world = 512 * 2 ** map.getZoom(), a = M.fromLngLat(ll), o = M.fromLngLat(map.getCenter());
  const e = (a.x - o.x) * world, n = (o.y - a.y) * world, x = e * c.cb - n * c.sb, y = e * c.sb + n * c.cb;
  const z = ((map.queryTerrainElevation(ll) ?? 0) + up) * a.meterInMercatorCoordinateUnits() * world;
  const away = c.D + y * c.sp - z * c.cp;
  return away > c.D * 0.05 ? { x: c.W / 2 + x * c.D / away, y: c.H / 2 - (y * c.cp + z * c.sp) * c.D / away } : null;
}

// The colour scale runs from the lowest to the highest land on screen, in round numbers, so that flat places show their
// rises too. It moves only when the land on screen has clearly left it, not with every small pan.
function setScale() {
  const c = camera(), z = Math.min(DEM.maxzoom, Math.round(map.getZoom())), world = 512 * 2 ** map.getZoom(), o = maplibregl.MercatorCoordinate.fromLngLat(map.getCenter().wrap());
  const q = [[0, 0], [c.W, 0], [c.W, c.H], [0, c.H]].map(([x, y]) => { const g = groundAt(c, x, y); return [o.x + g[0] / world, o.y - g[1] / world]; });
  const seen = (x, y) => q.every(([ax, ay], i) => { const [bx, by] = q[(i + 1) % 4]; return (bx - ax) * (y - ay) - (by - ay) * (x - ax) >= 0; });
  let min = Infinity, max = -Infinity;
  const xs = q.map(p => p[0]), ys = q.map(p => p[1]);
  for (const g of grids.values()) {
    if (!g.h || g.z > z || g.z < z - 3) continue;
    const s = 1 / 2 ** g.z / GRID, w = s * GRID, x0 = g.x * w, y0 = g.y * w;
    if (x0 > Math.max(...xs) || x0 + w < Math.min(...xs) || y0 > Math.max(...ys) || y0 + w < Math.min(...ys)) continue;
    for (let j = 1; j < GRID; j += 3) for (let i = 1; i < GRID; i += 3) {
      const h = g.h[j * GRID + i];
      if ((h < min || h > max) && h !== 0 && h > -500 && seen(x0 + (i + 0.5) * s, y0 + (j + 0.5) * s)) { min = Math.min(min, h); max = Math.max(max, h); }
    }
  }
  if (min > max) { heights.min = heights.max = null; return drawLegend(); }   // only sea, or nothing loaded yet
  heights.min = min; heights.max = max;
  const step = [500, 200, 100, 50, 20, 10].find(s => s <= Math.max(20, max - min) / 8) || 5;
  const lo = min < 0 && min > -0.2 * step ? 0 : Math.floor(min / step) * step, hi = Math.max(lo + 20, Math.ceil(max / step) * step), slack = (max - min) * 0.03;
  if (heights.hi > heights.lo && min >= heights.lo - slack && max <= heights.hi + slack && heights.hi - heights.lo <= 1.5 * (hi - lo)) return drawLegend();
  heights.lo = lo; heights.hi = hi;
  map.getSource('land')?.setTiles([landURL()]);
  drawLegend();
}

// Hills are drawn taller than they are when zoomed out, or they would not show; at street level, next to buildings, true to scale.
const stretch = () => (heights.stretch !== 'auto' ? heights.stretch : (z => (z < 6 ? 10 : z < 8 ? 6 : z < 10 ? 4 : z < 13.5 ? 2 : 1))(map.getZoom()));
let stretched = 0;
// MapLibre 4.7.1 keeps the camera above the ground in the middle of the map, with three faults that show over raised hills:
// after an animated move it stands on the height of the place it left, until the map is dragged; heights that arrive during a
// drag count as a climb, which zooms the map or, high up, leaves it dead; and so does ground that is not loaded yet.
function keepGround(m) {
  const ready = m._prepareElevation, apply = m._applyUpdatedTransform, T = Object.getPrototypeOf(m.transform), again = T.recalculateZoom;
  if (!ready || !m._updateElevation || !apply || !again) return;
  let to = null, k = null, k0 = 0;   // an animated move: where it goes, how far it is now (0 to 1) and at the step before
  let from = null;   // the middle of the map when a drag began, and the height the camera was given for it
  const ground = (ll, t) => m.terrain.getElevationForLngLatZoom(ll, t.tileZoom);
  m._prepareElevation = function (ll) { to = ll; k0 = 0; ready.call(this, ll); };
  m._updateElevation = v => { k = v; };   // the library asks before the map has made its step: the height comes after it
  m._applyUpdatedTransform = function (t) {
    if (k !== null && this.terrain) {
      if (!to) { this._prepareElevation(t.center); t.elevation = ground(t.center, t); }   // 3D was switched on during the move
      // The place may come to rest beside the middle (a card covers half the map, a double tap zooms about a finger): once it is on screen, the ground in the middle counts
      const h = ground(t.project(to).dist(t.project(t.center)) < Math.max(t.width, t.height) ? t.center : to, t);
      t.elevation = k < 1 ? t.elevation + (h - t.elevation) * (k - k0) / (1 - k0) : h;   // evenly over the rest of the way
      t.minElevationForCurrentTile = this.terrain.getMinTileElevationForLngLatZoom(t.center, t.tileZoom);
      k0 = k; from = null;
    }
    k = null;
    apply.call(this, t);
  };
  m.on('moveend', () => { to = null; m._elevationFreeze = false; if (m.terrain) m.triggerRepaint(); });
  m.on('render', () => { if (m.terrain && !m._elevationFreeze) from = { ll: m.getCenter(), h: m.transform.elevation }; });
  m.on('data', e => {   // heights arrive while a finger moves the map: the camera goes up with the ground, the view stays
    if (!from || !m.terrain || !m._elevationFreeze || e.sourceId !== 'dem3d' || !e.tile?.dem) return;
    const { x, y, z } = e.tile.tileID.canonical, c = maplibregl.MercatorCoordinate.fromLngLat(from.ll.wrap()), n = 2 ** z;
    if (Math.floor(c.x * n) !== x || Math.floor(c.y * n) !== y) return;
    const h = ground(from.ll, m.transform), by = h - from.h;
    if (by) for (const t of [m.transform, m._requestedCameraState]) if (t) t.elevation += by;
    from.h = h;
  });
  T.recalculateZoom = function (terrain) {   // after a drag: the camera stays where it is, so above other ground the zoom is another
    const c = this.pointLocation(this.centerPoint, terrain), high = Math.cos(this._pitch) * this.cameraToCenterDistance / this._pixelPerMeter;
    if (terrain.getMinMaxElevation(terrain._getOverscaledTileIDFromLngLatZoom(c, this.tileZoom).tileID).minElevation === null) return;
    const h = ground(c, this), left = high + this.elevation - h;   // how high it would be above the ground there
    if (left > high / 2 && left < high * 2) again.call(this, terrain);
    else { this.center = c; this.elevation = h; }   // more than one zoom level, or below the ground (the library fails then): keep the zoom instead
    from = { ll: this.center, h: this.elevation };
  };
}
function raise() {
  stretched = stretch();
  if (map.terrain) { map.terrain.exaggeration = stretched; return map.triggerRepaint(); }   // setTerrain() on top of a terrain leaves the old one's textures in the graphics memory (MapLibre 4.7)
  const tiles = map.style.sourceCaches.dem3d;   // after a change of style the height tiles are still here: 4.7.1 would download them again, and then never count them as loaded (no "load", no "idle")
  tiles.reload = () => {};
  try { map.setTerrain({ source: 'dem3d', exaggeration: stretched }); } finally { delete tiles.reload; }
}

function buildingLayers(sat) {
  const h = ['get', 'render_height'], grow = v => ['interpolate', ['linear'], ['zoom'], BUILDINGS_FROM, 0, BUILDINGS_FROM + 0.5, v];
  return { id: 'buildings', type: 'fill-extrusion', 'source-layer': 'building', minzoom: BUILDINGS_FROM, filter: ['!=', ['get', 'hide_3d'], true],   // hide_3d: an outline whose parts are drawn one by one
    paint: { 'fill-extrusion-height': grow(h), 'fill-extrusion-base': grow(['get', 'render_min_height']), 'fill-extrusion-opacity': sat ? 0.85 : 0.95,
      'fill-extrusion-color': ['case', ['==', h, NO_HEIGHT], NOT_KNOWN, ['step', h, TALL[0][1], ...TALL.slice(1).flat()]] } };
}

// Tags with the height on the roofs of the tallest buildings on screen that no other building hides
let roofs = [], tagging = 0;   // [{ll, h, el}]
async function tagRoofs() {
  const my = ++tagging, put = [], next = [];
  if (views.has('3d') && map.getZoom() >= BUILDINGS_FROM + 0.7 && map.getLayer('v_buildings')) {
    const c = camera(), free = freeArea(), blocks = ['#legend', '#fabs', '#hint'].map(q => $(q).getBoundingClientRect());   // a tag must not lie under these
    const covered = p => p.x < 30 || p.x > c.W - 30 || p.y < free.top + 24 || p.y > free.bottom || blocks.some(b => p.x + 30 > b.left && p.x - 30 < b.right && p.y + 6 > b.top && p.y - 28 < b.bottom);
    const all = map.querySourceFeatures('openmaptiles', { sourceLayer: 'building', filter: ['all', ['>=', ['get', 'render_height'], 12], ['!=', ['get', 'hide_3d'], true]] })
      .sort((a, b) => b.properties.render_height - a.properties.render_height);
    for (const f of all.slice(0, 600)) {
      if (put.length >= 9) break;
      const b = bboxOf(f.geometry), ll = { lng: (b[0] + b[2]) / 2, lat: (b[1] + b[3]) / 2 }, h = f.properties.render_height, p = onScreen(c, ll, h);
      if (!p || covered(p) || put.some(q => Math.abs(q.x - p.x) < 62 && Math.abs(q.y - p.y) < 30)) continue;
      const part = await partAt(ll, h).catch(() => null);
      if (my !== tagging) return;
      if (part && (!part.tag || next.some(r => r.of === part.of && r.h === h && distKm(r.ll, ll) < 0.06))) continue;   // one tag for each tower of a building mapped in parts
      const s = sight(c, p), m = 111320, back = { lng: ll.lng + s.east * h / (m * Math.cos(ll.lat * Math.PI / 180)), lat: ll.lat + s.north * h / m };   // the ground behind the roof
      const hit = await buildingAlong(s, back, map.queryTerrainElevation(ll) ?? 0).catch(() => null);
      if (my !== tagging) return;
      if (hit && hit.at > h + 1) continue;   // another building stands in front of it
      put.push(p); next.push({ ll, h, of: part?.of, el: Object.assign(document.createElement('span'), { textContent: metres(part?.tag || h) }) });
    }
  }
  for (const r of roofs) r.el.remove();
  roofs = next; $('#roofs').append(...roofs.map(r => r.el));
  moveRoofs();
}
function moveRoofs() {
  if (!roofs.length) return;
  const c = camera();
  for (const r of roofs) { const p = onScreen(c, r.ll, r.h); r.el.hidden = !p; if (p) r.el.style.transform = `translate(${p.x.toFixed(1)}px,${p.y.toFixed(1)}px) translate(-50%,-100%)`; }
}

// Along the line of sight through a point of the screen: metres over the ground, away from the viewer, for each metre down
function sight(c, pt) {
  const dy = pt.y - c.H / 2, down = dy * c.sp + c.D * c.cp, right = (pt.x - c.W / 2) / down, fwd = (c.D * c.sp - dy * c.cp) / down;
  return { east: right * c.cb + fwd * c.sb, north: fwd * c.cb - right * c.sb };
}
// The building under a finger in the tilted map. The library's own query leaves out the height of the land, so this follows
// the line of sight back from the ground behind the building: it is hit where that line passes over its walls below its roof.
const buildingUnder = async (pt, ll) => (map.getZoom() < BUILDINGS_FROM || inSky(pt) ? null : buildingAlong(sight(camera(), pt), ll, map.queryTerrainElevation(ll) ?? 0));
async function buildingAlong(s, ll, level) {   // from the ground at ll, `level` metres high (as the library counts), towards the viewer
  const t = MVT.tileAt(ll.lng, ll.lat, 14), perM = 2 ** 14 / (40075016.686 * Math.cos(ll.lat * Math.PI / 180));   // tile widths in a metre
  const v = [-s.east * perM, s.north * perM], a = [t.x + t.fx, t.y + t.fy], TOP = 900;   // in tile widths; y runs south
  const tiles = new Set(Array.from({ length: 19 }, (_, i) => [a[0] + v[0] * i * TOP / 18, a[1] + v[1] * i * TOP / 18].map(Math.floor).join('/')));
  const spot = h => { const n = 2 ** 14, x = (a[0] + v[0] * h) / n, y = (a[1] + v[1] * h) / n; return { lng: x * 360 - 180, lat: Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180 / Math.PI }; };
  let best = null;
  for (const k of tiles) {
    const [x, y] = k.split('/').map(Number), B = await buildingTile(x, y), E = B.extent, ax = (a[0] - x) * E, ay = (a[1] - y) * E, vx = v[0] * E, vy = v[1] * E;
    for (const F of B.feats) {
      const roof = F.props.render_height, base = F.props.render_min_height || 0, far = roof + 60;   // 60: it may stand lower than the ground behind it
      if (Math.max(ax, ax + vx * far) < F.box[0] || Math.min(ax, ax + vx * far) > F.box[2] || Math.max(ay, ay + vy * far) < F.box[1] || Math.min(ay, ay + vy * far) > F.box[3]) continue;
      const cuts = [0];   // heights at which the line of sight crosses the outline
      let inside = false;
      for (const r of F.rings) for (let i = 1; i < r.length; i++) {
        const [px, py] = r[i - 1], ex = r[i][0] - px, ey = r[i][1] - py;
        if ((py > ay) !== (py + ey > ay) && ax < px + ex * (ay - py) / ey) inside = !inside;
        const d = vx * ey - vy * ex; if (Math.abs(d) < 1e-9) continue;
        const h = ((px - ax) * ey - (py - ay) * ex) / d, s = ((px - ax) * vy - (py - ay) * vx) / d;
        if (h > 0 && s >= 0 && s < 1) cuts.push(h);
      }
      cuts.sort((p, q) => p - q); cuts.push(Infinity);
      for (let i = inside ? 0 : 1; i < cuts.length - 1; i += 2) {
        if (cuts[i] > far) break;
        const foot = spot((cuts[i] + Math.min(cuts[i + 1], 2 * roof - cuts[i])) / 2), rise = level - (map.queryTerrainElevation(foot) ?? 0);   // a spot inside the walls, and how much higher the ground behind is
        const at = Math.min(cuts[i + 1], roof - rise);   // the highest point of the line within the walls: the one nearest to the viewer
        if (at >= Math.max(cuts[i], base - rise) && !(best?.at >= at)) best = { at, height: F.props.part?.whole || roof, part: roof, ll: foot };
      }
    }
  }
  return best;
}
const buildingTiles = new Map();   // 'x/y' -> Promise of the decoded buildings of a zoom-14 tile, the last few
function buildingTile(x, y, raw) {   // raw: the tile, if it is here already
  const k = `${x}/${y}`;
  if (!buildingTiles.has(k)) {
    const p = Promise.resolve(raw || omtTile(14, x, y)).then(b => {
      const B = b?.length ? MVT.decode(b, 'building', 3) : { extent: 4096, feats: [] }, drawn = [], outlines = [], wholes = new Map();
      for (const F of B.feats) (F.props.hide_3d === true ? outlines : drawn).push(F);
      B.feats = drawn; B.outlines = { extent: B.extent, feats: outlines };
      // hide_3d: the outline of a building that is mapped in parts (a podium, tiers, a spire). The parts are drawn; each learns how tall the whole is.
      for (const F of drawn) {
        const round = outlines.filter(o => F.box[0] > o.box[0] - 4 && F.box[1] > o.box[1] - 4 && F.box[2] < o.box[2] + 4 && F.box[3] < o.box[3] + 4);
        if (round.length) for (const { props } of MVT.hitsIn({ extent: B.extent, feats: round }, { fx: (F.box[0] + F.box[2]) / 2 / B.extent, fy: (F.box[1] + F.box[3]) / 2 / B.extent })) wholes.has(props) ? wholes.get(props).push(F) : wholes.set(props, [F]);
      }
      for (const [o, parts] of wholes) {
        const top = Math.max(...parts.map(F => F.props.render_height)), whole = Math.max(top, o.render_height > NO_HEIGHT ? o.render_height : 0);
        for (const F of parts) F.props.part = { of: o, whole, tag: F.props.render_height === top ? whole   // what its roof tag says; none where a higher part adjoins, so each tower of a pair has one, and a tier has none
          : parts.some(G => G.props.render_height > F.props.render_height && G.box[0] < F.box[2] + 4 && G.box[2] > F.box[0] - 4 && G.box[1] < F.box[3] + 4 && G.box[3] > F.box[1] - 4) ? null : F.props.render_height };
      }
      return B;
    });
    p.catch(() => buildingTiles.delete(k));
    buildingTiles.set(k, p);
    if (buildingTiles.size > Math.max(8, innerWidth * innerHeight / 160000)) buildingTiles.delete(buildingTiles.keys().next().value);
  }
  return buildingTiles.get(k);
}
async function partAt(ll, h) {   // {of, whole, tag} of the part with its middle at ll and its roof at h, if it belongs to a bigger building
  const t = MVT.tileAt(ll.lng, ll.lat, 14), B = await buildingTile(t.x, t.y), x = t.fx * B.extent * 2, y = t.fy * B.extent * 2;
  return B.feats.find(F => F.props.part && F.props.render_height === h && Math.abs(F.box[0] + F.box[2] - x) < 6 && Math.abs(F.box[1] + F.box[3] - y) < 6)?.props.part;
}
const drawnTall = b => b.part * 512 * 2 ** map.getZoom() / (40075016.686 * Math.cos(b.ll.lat * Math.PI / 180)) * camera().sp;   // a building's height on the screen, in pixels
const tallText = ({ height: h, part: p }) => (p > NO_HEIGHT && p < h * 0.95 ? `${metres(p)} here, ${metres(h)} at its highest` : `about ${metres(h)} tall`);
function buildingHTML() {
  const b = here?.building, h = b?.height;
  if (h == null) return '';
  if (h === NO_HEIGHT) return views.has('3d') ? plainRow(NOT_KNOWN, 'Building', 'Height not known yet', 'OpenStreetMap has no height for it, so 3D draws it 5 m tall') : '';
  const floors = Math.max(1, Math.round(h / 3.66));   // the tiles count 3.66 m a floor where only the number of floors is mapped
  const t = tallText(b);
  return plainRow(TALL.filter(([m]) => h >= m).pop()[1], 'Building', t.charAt(0).toUpperCase() + t.slice(1), `${h <= 100 && t.startsWith('a') ? `As tall as about ${floors} floor${floors === 1 ? '' : 's'} · h` : 'H'}eight from OpenStreetMap`);
}

function drawLegend() {
  const el = $('#legend');
  el.hidden = !map || !relief();
  if (el.hidden) return;
  const colours = heights.tint && base !== 'satellite', on = heights.min != null, x = views.has('3d') ? stretch() : 1;
  const mix = hex => { const b = rgbOf('#f8f4f0'); return `rgb(${rgbOf(hex).map((v, i) => Math.round(v * LAND_ALPHA + b[i] * (1 - LAND_ALPHA))).join()})`; };   // as it looks on the map
  const tall = views.has('3d') && map.getZoom() >= BUILDINGS_FROM;
  el.innerHTML = `<span class="lg-t">Land above sea level</span>
    ${!on ? `<span class="lg-n"><b>${heightNow(map.getCenter()) != null ? 'No land on screen' : heights.failed ? 'Couldn’t load the heights' : 'Loading…'}</b></span>` : colours ? `<span class="lg-bar" style="background:linear-gradient(90deg,${RAMP.map(mix).join()})"></span><span class="lg-n"><b>${metres(heights.lo)}</b><b>${metres(heights.hi)}</b></span>`
      : `<span class="lg-n"><b>${metres(heights.min)} to ${metres(heights.max)}</b></span>`}
    ${x > 1 ? `<span class="lg-t">Hills stretched ${x}×</span>` : ''}
    ${tall ? `<span class="lg-t">Buildings, metres tall</span><span class="lg-steps">${TALL.map(([m, c]) => `<i style="--c:${c}">${m || ''}</i>`).join('')}</span><span class="lg-t"><i class="lg-dot" style="background:${NOT_KNOWN}"></i>height not known</span>` : ''}`;
  el.setAttribute('aria-label', `Heights. ${on ? `Land on screen from ${metres(heights.min)} to ${metres(heights.max)} above sea level.` : ''} Press for settings and examples.`);
}

const SEE = [   // name, latitude, longitude, zoom, bearing, tilt
  ['Nandi Hills', 13.3702, 77.6835, 13.2, 20, 66], ['Mount Everest', 27.9881, 86.925, 11.6, 25, 68], ['Grand Canyon', 36.13, -112.11, 12.2, -20, 55],
  ['Burj Khalifa, Dubai', 25.2017, 55.2773, 14.8, 30, 62], ['Manhattan, New York', 40.7525, -73.9815, 15, 30, 62], ['Lower Parel, Mumbai', 18.9995, 72.826, 15.3, 20, 62],
];
function heightsPanel() {
  const seg = [['auto', 'Auto'], [1, '1×'], [2, '2×'], [3, '3×']], touch = matchMedia('(pointer: coarse)').matches;
  openPanel(`<h2>Heights</h2>
    ${heights.min != null ? `<p>Land on screen: from <b>${metres(heights.min)}</b> to <b>${metres(heights.max)}</b> above sea level, a difference of <b>${metres(heights.max - heights.min)}</b>.</p>` : ''}
    <label><input type="checkbox" data-view="3d" ${views.has('3d') ? 'checked' : ''}>3D: hills and buildings</label>
    <label><input type="checkbox" data-tint ${heights.tint ? 'checked' : ''}>Colour the land by its height</label>
    ${views.has('3d') ? `<div class="seg" role="group" aria-label="How tall hills are drawn"><span>Draw hills</span>${seg.map(([v, t]) => `<button data-stretch="${v}" aria-pressed="${heights.stretch === v}">${t}</button>`).join('')}</div>
    <p class="note">1× is their true height. Auto stretches hills while you are zoomed out, so they show, and draws them true at street level. Buildings are never stretched.</p>` : ''}
    <div class="links"><button data-tool="measure">${ICON.doc}Height profile along a line you draw</button></div>
    ${views.has('3d') ? `<h3>Look around</h3><p>${touch ? 'Twist with two fingers to turn. Slide two fingers up or down to tilt.' : 'Drag with the right mouse button to turn and tilt.'} Press the compass to face north again. Tap a building or a hill for its height.</p>` : ''}
    <h3>See it in 3D</h3><div class="chips see">${SEE.map(([n], i) => `<button data-see="${i}">${esc(n)}</button>`).join('')}</div>
    <p class="note">Land heights come from 30 m elevation data, which includes trees and buildings. Building heights come from OpenStreetMap volunteers; many buildings have none yet: they are grey and drawn 5 m tall. For building work, flying or flood safety, use an official survey.</p>`);
}
async function seeIn3d(i) {
  const [, lat, lng, zoom, bearing, pitch] = SEE[i];
  closePanel(); $('#sheetClose').click();
  heights.stretch = 'auto';
  if (!views.has('3d')) await setView('3d', true);
  leaning = null;
  map.flyTo({ center: [lng, lat], zoom, bearing, pitch, duration: 2500 });
}

/* ------------------------------------------------------------------ icons drawn in the page (no icon files to fetch) */
const ICON_DRAW = {
  'bm-train': g => { tile(g, '#1f2937'); train(g, '#fff'); },
  'bm-halt': g => { tile(g, '#4b5563', 4); train(g, '#fff'); },
  'bm-metro': g => { tile(g, '#7c3aed', 11); g.fillStyle = '#fff'; g.font = 'bold 12px system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('M', 11, 11.5); },
  'bm-air-intl': g => { tile(g, '#0369a1', 11); plane(g); },
  'bm-air-dom': g => { tile(g, '#0ea5e9', 11); plane(g); },
  'bm-air-field': g => { tile(g, '#64748b', 11); plane(g); },
};
for (const [k, [, , shape, color]] of Object.entries(KIND)) ICON_DRAW['bm-k-' + k] = g => { tile(g, color, 11); g.fillStyle = g.strokeStyle = '#fff'; g.lineWidth = 1.8; g.lineCap = g.lineJoin = 'round'; SHAPE[shape](g); };
const poly = (g, ...p) => { g.beginPath(); p.forEach(([x, y]) => g.lineTo(x, y)); g.closePath(); g.fill(); };
const SHAPE = {
  dot: g => { g.beginPath(); g.arc(11, 11, 4, 0, 7); g.fill(); },
  tri: g => poly(g, [11, 5], [17, 15.5], [5, 15.5]),
  drop: g => { g.beginPath(); g.moveTo(11, 4.5); g.quadraticCurveTo(16, 11, 15, 13.5); g.arc(11, 13, 4, 0.2, Math.PI - 0.2); g.quadraticCurveTo(6, 11, 11, 4.5); g.fill(); },
  wave: g => { for (const y of [8, 11.5, 15]) { g.beginPath(); g.moveTo(5.5, y); g.quadraticCurveTo(8.2, y - 3, 11, y); g.quadraticCurveTo(13.8, y + 3, 16.5, y); g.stroke(); } },
  wall: g => poly(g, [5.5, 16], [5.5, 6], [8, 6], [8, 8.5], [9.8, 8.5], [9.8, 6], [12.2, 6], [12.2, 8.5], [14, 8.5], [14, 6], [16.5, 6], [16.5, 16]),
  spire: g => { poly(g, [11, 4], [15, 10], [7, 10]); g.fillRect(6.5, 11, 9, 5); },
  arch: g => { g.beginPath(); g.moveTo(6, 16); g.lineTo(6, 11); g.arc(11, 11, 5, Math.PI, 0); g.lineTo(16, 16); g.stroke(); },
  eye: g => { g.beginPath(); g.arc(11, 11, 5.2, 0, 7); g.stroke(); g.beginPath(); g.arc(11, 11, 1.8, 0, 7); g.fill(); },
  tree: g => { g.beginPath(); g.arc(11, 9, 4.6, 0, 7); g.fill(); g.fillRect(10, 12, 2, 5); },
  tower: g => { poly(g, [11, 3.5], [12.4, 8], [14.6, 17], [7.4, 17], [9.6, 8]); },
  bridge: g => { g.beginPath(); g.moveTo(4.5, 13.5); g.lineTo(17.5, 13.5); g.moveTo(7.5, 6); g.lineTo(7.5, 16); g.moveTo(14.5, 6); g.lineTo(14.5, 16); g.moveTo(4.5, 11.5); g.quadraticCurveTo(6.5, 10.5, 7.5, 7); g.quadraticCurveTo(11, 14, 14.5, 7); g.quadraticCurveTo(15.5, 10.5, 17.5, 11.5); g.stroke(); },
  ring: g => { g.beginPath(); g.ellipse(11, 11, 6, 4.2, 0, 0, 7); g.stroke(); g.beginPath(); g.ellipse(11, 11, 2.4, 1.3, 0, 0, 7); g.fill(); },
  bag: g => { poly(g, [6, 9], [16, 9], [15.2, 16.5], [6.8, 16.5]); g.beginPath(); g.arc(11, 9, 2.8, Math.PI, 0); g.stroke(); },
  star: g => { poly(g, ...[...Array(10)].map((_, i) => [11 + (i % 2 ? 2.9 : 6.6) * Math.sin(i * Math.PI / 5), 11.3 - (i % 2 ? 2.9 : 6.6) * Math.cos(i * Math.PI / 5)])); },
};
function rrect(g, x, y, w, h, r) {   // canvas roundRect is missing before iOS 16
  r = Math.min(r, w / 2, h / 2);
  g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath();
}
function tile(g, color, r = 5) {   // 22 px rounded square (r 11: circle) with a white edge
  g.fillStyle = '#fff'; rrect(g, 0, 0, 22, 22, r + 1); g.fill();
  g.fillStyle = color; rrect(g, 1.5, 1.5, 19, 19, r); g.fill();
}
function train(g, c) {
  g.fillStyle = c; rrect(g, 6.5, 4, 9, 10.5, 2.5); g.fill();
  g.fillStyle = '#1f2937'; g.fillRect(8, 5.8, 6, 3.4);
  g.beginPath(); g.arc(8.8, 12, 0.9, 0, 7); g.arc(13.2, 12, 0.9, 0, 7); g.fill();
  g.strokeStyle = c; g.lineWidth = 1.4; g.beginPath(); g.moveTo(8.5, 15); g.lineTo(7, 18); g.moveTo(13.5, 15); g.lineTo(15, 18); g.stroke();
}
function plane(g) {
  g.fillStyle = '#fff'; g.beginPath();
  for (const [x, y] of [[11, 3.5], [12, 5], [12, 9], [17.5, 12.4], [17.5, 13.8], [12, 12.2], [12, 15.8], [13.8, 17.2], [13.8, 18.4], [11, 17.6],
    [8.2, 18.4], [8.2, 17.2], [10, 15.8], [10, 12.2], [4.5, 13.8], [4.5, 12.4], [10, 9], [10, 5]]) g.lineTo(x, y);
  g.closePath(); g.fill();
}
function drawIcon(id) {
  const c = Object.assign(document.createElement('canvas'), { width: 44, height: 44 }), g = c.getContext('2d');
  g.scale(2, 2); ICON_DRAW[id](g);
  return g.getImageData(0, 0, 44, 44);
}

/* ------------------------------------------------------------------ places: stations and airports */
function poiAt(pt) {   // the symbol under a tap: a station, airport, named place, or a shop, bus stop or peak of the street map
  const own = { v_station: 'rail', v_station_all: 'rail', v_airport: 'airport', v_spot_water: 'spot', v_spot_hike: 'spot', v_spot_sights: 'spot', near_pt: 'near' };
  const order = map.getStyle().layers, solid = order.findIndex(l => l.id === 'v_buildings');
  const layers = order.filter(l => (own[l.id] || (['symbol', 'circle'].includes(l.type) && ['poi', 'mountain_peak'].includes(l['source-layer']))) && map.getLayoutProperty(l.id, 'visibility') !== 'none').map(l => l.id);
  const near = f => { const q = map.project(f.geometry.coordinates); return (q.x - pt.x) ** 2 + (q.y - pt.y) ** 2; };
  const f = (layers.length ? map.queryRenderedFeatures([[pt.x - 16, pt.y - 16], [pt.x + 16, pt.y + 16]], { layers }) : [])
    .filter(f => f.geometry.type === 'Point' && near(f) <= 16 ** 2).sort((a, b) => near(a) - near(b) || !own[a.layer.id] - !own[b.layer.id])[0];   // the icon under the finger, not its label
  if (!f) return null;
  const [lng, lat] = f.geometry.coordinates, layer = own[f.layer.id] || 'osm';
  if (layer === 'near') return near_.list[f.properties.ni]?.poi || null;
  return { layer, fid: f.id ?? f.properties.fid, props: { ...f.properties, name: f.properties.name_en || f.properties['name:en'] || f.properties.name }, ll: { lng, lat }, low: order.findIndex(l => l.id === f.layer.id) < solid };   // low: buildings in 3D are drawn over it
}
// A place's details from its tile (for search results and shared links, where nothing is drawn yet)
async function placeAt(id, fid, lng, lat, row) {
  if (id === 'spot' && row?.k === 'city') return null;   // cities are in the search only: a temple near the centre is not the city
  const L = BY[id], z = L.tiles[1], t = MVT.tileAt(lng, lat, z);
  const r = await PM[L.keys[0]].getZxy(z, t.x, t.y);
  const here0 = { lng, lat };
  const near = (r?.data ? MVT.points(r.data, id, t) : []).filter(p => distKm(p, here0) < 0.15)   // ids change between builds; the spot doesn't
    .sort((a, b) => (b.id === fid) - (a.id === fid) || distKm(a, here0) - distKm(b, here0));
  return near.find(p => p.id === fid || id !== 'spot' || norm(p.props.name) === norm(row?.d || row?.n || '')) || null;
}
// How near to go to a place that was found: `z` from its size, where that is known (pipeline/spots.py). Else by its kind: a desert or an island is larger than a temple, and as a rule the better known is the larger one (i = 0, 1, 2)
const NEAR = { city: 11, region: [5, 6, 7], island: [8, 9, 11], lake: [9, 10, 12], park: [9, 10, 11], nature: [10, 11, 13], canal: [8, 9, 11], river: 11, glacier: [10, 11, 12], canyon: [11, 12, 13], volcano: 12, peak: 13, pass: 13, beach: 13 };
const nearZoom = ({ k, i, z, name }) => {
  const d = k === 'park' && !/nation|nacional|nazional|reserv|wild|sanctu|biosph/i.test(name) ? 13 : NEAR[k] ?? 14;   // a park in a city
  return z || (Array.isArray(d) ? d[Math.min(2, i ?? 2)] : d);
};
async function openPlace(id, fid, ll, opts = {}) {
  const my = ++sheetSeq, L = BY[id], r = opts.row, found = await placeAt(id, fid, ll.lng, ll.lat, r).catch(() => null);
  if (my !== sheetSeq) return;   // something newer was opened meanwhile
  const props = found?.props || (r ? { name: r.d || r.n, k: r.k || 'city', q: r.q, i: r.i, z: r.z } : {}), view = id === 'spot' ? KIND[props.k]?.[1] : L.view;   // cities are in the search only
  if (view && !views.has(view) && map) { await setView(view, true); if (!$('#panel').hidden) layersPanel(); if (my !== sheetSeq) return; }
  if (!opts.keepView && map) {
    const pad = fitPad();
    map.flyTo({ center: ll, zoom: id === 'airport' ? 12 : id === 'spot' ? nearZoom(props) : 14, offset: [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2], duration: 1200 });
  }
  showHere(found ? { lng: found.lng, lat: found.lat } : ll, { keepView: true, poi: { layer: id, fid, props } });
}
function poiHTML(poi) {
  if (poi.layer === 'wiki' || (poi.layer === 'osm' && !/peak|volcano/.test(poi.props.class || ''))) return '';   // the title says it all
  const p = poi.props, L = poi.layer === 'spot' ? { color: KIND[p.k]?.[3] || '#334155' } : BY[poi.layer] || OSM, kindWord = poiKind(poi), extra = [], links = [];
  if (poi.layer === 'rail') {
    if (p.ref) extra.push(`Station code ${p.ref}`);
    if (p.op) extra.push(p.op);
    if (p.wd && !lookUp()) links.push(`<a href="https://www.wikidata.org/wiki/${encodeURIComponent(p.wd)}" target="_blank" rel="noopener">Wikidata</a>`);
  } else if (poi.layer !== 'airport') {
    if (p.ele > 0 && /peak|volcano|pass|glacier/.test(p.k || p.class)) extra.push(`${Number(p.ele).toLocaleString(NUM)} m high`);
    if (p.en) extra.push(p.en);
    if (p.h) extra.push(p.h === 2 ? 'Part of a UNESCO World Heritage Site' : 'UNESCO World Heritage Site');
    if (p.name && !lookUp()) links.push(`<a href="https://en.wikipedia.org/wiki/Special:Search?search=${encodeURIComponent(p.en || p.name)}" target="_blank" rel="noopener">Look it up on Wikipedia</a>`);
  } else {
    if (p.iata) extra.push(`IATA ${p.iata}`);
    if (p.icao) extra.push(`ICAO ${p.icao}`);
    if (p.city) extra.push(p.city);
    if (/^https?:\/\//.test(p.web || '')) links.push(`<a href="${esc(p.web)}" target="_blank" rel="noopener">Website</a>`);
    if (/^https?:\/\//.test(p.wiki || '')) links.push(`<a href="${esc(p.wiki)}" target="_blank" rel="noopener">Wikipedia</a>`);
  }
  if (poi.layer === 'spot' && !links.length && !extra.some(Boolean)) return '';
  return `<div class="row"><span class="k"><i style="background:${L.color}"></i>${esc(kindWord)}</span>
    <span class="v plain">${['spot', 'osm'].includes(poi.layer) ? '' : esc(p.name || '')}${extra.some(Boolean) ? `<small>${esc(extra.filter(Boolean).join(' · '))}</small>` : ''}${links.length ? `<small class="links">${links.join(' · ')}</small>` : ''}</span></div>`;
}
function poiKind(poi) {
  const k = poi.props.kind;
  if (poi.layer === 'spot') return KIND[poi.props.k]?.[0] || 'Place';
  if (poi.layer === 'osm') return osmKind(poi.props);
  if (poi.layer === 'wiki') return (poi.props.about || 'Place').replace(/^./, c => c.toUpperCase());
  return poi.layer === 'rail' ? ({ halt: 'Railway halt', metro: 'Metro station' }[k] || 'Railway station')
    : ({ international: 'International airport', scheduled: 'Airport (scheduled flights)' }[k] || 'Airfield (no scheduled flights)');
}

/* ------------------------------------------------------------------ nearest postal code (outside India) */
function distKm(a, b) {
  const R = 6371, rad = Math.PI / 180, dLat = (b.lat - a.lat) * rad, dLng = (b.lng - a.lng) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
// GeoNames lists some territories under their own code where Natural Earth keeps them inside the country
const POSTAL_ALSO = { FR: ['RE', 'GF', 'GP', 'MQ', 'YT', 'PM', 'BL', 'MF'], NO: ['SJ'], FI: ['AX'] };
const pointTiles = new Map();   // 'key/z/x/y' -> Promise<points>, the last few decoded
function tilePoints(L, z, x, y) {
  const id = `${L.keys[0]}/${z}/${x}/${y}`;
  if (!pointTiles.has(id)) {
    pointTiles.set(id, PM[L.keys[0]].getZxy(z, x, y).then(r => (r?.data ? MVT.points(r.data, L.id, { z, x, y }) : [])).catch(() => []));
    if (pointTiles.size > 80) pointTiles.delete(pointTiles.keys().next().value);
  }
  return pointTiles.get(id);
}
// in Paris, Lyon and Marseille the number of the arrondissement ends the code: the Eiffel Tower is in 75007, though the middle of 75016 is nearer
const byNumber = hits => { const m = hits.country?.props.iso2 === 'FR' && [hits.hood?.props.name, ...(hits.hood?.more || [])].map(n => /^(Paris|Lyon|Marseille)\D{1,3}(\d{1,2})\s*(er|e)\b/i.exec(n || '')).find(Boolean); return m ? { paris: '750', lyon: '690', marseille: '130' }[m[1].toLowerCase()] + m[2].padStart(2, '0') : ''; };
async function nearestPostal(ll, iso2, want = '', state = null) {   // want: this code only
  const L = LAYERS.find(l => l.lookup === 'nearest');
  if (!L || !iso2 || iso2 === 'IN') return null;   // India has PIN code areas
  const codes = new Set([iso2, ...(POSTAL_ALSO[iso2] || [])]), MAX = 30;
  const z = L.tiles[1], t = MVT.tileAt(ll.lng, ll.lat, z), w = 40075 * Math.cos(ll.lat * Math.PI / 180) / 2 ** z;   // tile width, km
  // q (set by the build): 2 = a regular code; 1 = position estimated by GeoNames; 0 = a code for one organisation
  // (a court, a company) or a PO box. Take the nearest regular code; the others only if no regular code is near.
  // A few codes have a wrong position (one of Phetchaburi in Pattaya, across the gulf): when the nearest is some way off and of another state, one of this state counts if it
  // is at most 15 km farther. Not in a city: Buenos Aires and the province around it have one name.
  let best = null, any = null, ours = null;
  const names = [state?.name, state?.local].map(n => n && plain(n)).filter(Boolean), known = {};
  const fits = p => (known[p.props.region || ''] ??= [plain(p.props.region)].some(r => r && names.some(n => r.startsWith(n) || n.startsWith(r))));
  const scan = async (dx, dy) => {
    for (const p of await tilePoints(L, z, t.x + dx, t.y + dy)) {
      if (!codes.has(p.props.cc) || (want && p.props.name !== want)) continue;
      const d = distKm(ll, p), h = { ...p, d, key: L.keys[0] };
      if (!any || d < any.d) any = h;
      if ((p.props.q ?? 2) < 2) continue;
      if (!best || d < best.d) best = h;
      if ((!ours || d < ours.d) && fits(p)) ours = h;
    }
  };
  await scan(0, 0);
  // a neighbouring tile is read only if its edge is nearer than the best code so far
  const ex = [t.fx * w, (1 - t.fx) * w], ey = [t.fy * w, (1 - t.fy) * w];
  for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {
    const edge = Math.hypot(dx ? ex[dx > 0 ? 1 : 0] : 0, dy ? ey[dy > 0 ? 1 : 0] : 0);
    if (edge < (best?.d ?? MAX)) await scan(dx, dy);
  }
  const pick = best && best.d < MAX ? (best.d > 3 && ours && !fits(best) && ours.d < best.d + 15 ? ours : best) : any;
  return pick && pick.d < MAX ? pick : null;
}

/* ------------------------------------------------------------------ road warnings and protected areas at a point */
// Read from the OpenStreetMap tile under the spot (OpenFreeMap, zoom 14), so they work with any map view and without WebGL.
let omtTiles = null;   // Promise<tile URL template>
function omtURL(z, x, y) {
  omtTiles ||= getJSON(OMT.url).then(j => j.tiles[0]).catch(e => { omtTiles = null; throw e; });
  return omtTiles.then(t => t.replace('{z}', z).replace('{x}', x).replace('{y}', y));
}
async function omtTile(z, x, y) {
  const r = await fetch(await omtURL(z, x, y));
  if (!r.ok) return null;
  return gunzip(new Uint8Array(await r.arrayBuffer()));
}
const HAZARDS = {   // most serious first
  bridge: ['Bridge under construction', 'OpenStreetMap marks a bridge here as unfinished. It may end suddenly: don’t cross it, even if a route tells you to.'],
  build: ['Road under construction', 'OpenStreetMap marks a road here as unfinished. It may be closed or end suddenly: follow the signs on the ground.'],
  ford: ['Ford: the road crosses water', 'Don’t drive or walk through flowing or flood water. It can be deeper and faster than it looks.'],
  closed: ['Road closed to the public', 'OpenStreetMap marks a public road here as closed or private.'],
};
const PUBLIC_ROADS = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'minor'];
function hazardOf(p) {
  if (String(p.class || '').endsWith('_construction')) return p.brunnel === 'bridge' ? 'bridge' : 'build';
  if (p.brunnel === 'ford') return 'ford';
  // OpenMapTiles also gives private driveways and gated estates access=no: only public roads count
  return (p.access === 'no' || p.access === false) && PUBLIC_ROADS.includes(p.class) ? 'closed' : null;
}
const PARK_WORDS = { national_park: 'National park', nature_reserve: 'Nature reserve', protected_area: 'Protected area' };
const parkKind = c => PARK_WORDS[c] || (c ? c.charAt(0).toUpperCase() + c.slice(1).replace(/_/g, ' ') : 'Protected area');
async function surroundings(ll, zoom = 16) {
  const t = MVT.tileAt(ll.lng, ll.lat, 14), home = await omtTile(14, t.x, t.y);
  if (!home || !home.length) return { hazards: [], parks: [], building: null };
  const tileM = 40075016.686 * Math.cos(ll.lat * Math.PI / 180) / 2 ** 14;   // tile width, metres
  // "here" is about a fingertip at the zoom the map was tapped at: 30 to 300 m
  const reach = Math.min(300, Math.max(30, 18 * tileM / 512 * 2 ** (14 - zoom)));
  const near = {};
  const scan = (buf, dx, dy) => {
    for (const f of MVT.lines(buf, 'transportation', { ...t, fx: t.fx - dx, fy: t.fy - dy }, p => hazardOf(p))) {
      const k = hazardOf(f.props), m = f.d / f.extent * tileM;
      if (m <= reach && !(near[k] <= m)) near[k] = m;
    }
  };
  scan(home, 0, 0);
  const r = reach / tileM;   // a road just across the tile edge: read that tile too
  const sx = t.fx < r ? -1 : t.fx > 1 - r ? 1 : 0, sy = t.fy < r ? -1 : t.fy > 1 - r ? 1 : 0;
  const nb = [...new Set([[sx, 0], [0, sy], [sx, sy]].filter(([dx, dy]) => dx || dy).map(d => d.join()))].map(k => k.split(',').map(Number));
  const bufs = await Promise.all(nb.map(([dx, dy]) => omtTile(14, t.x + dx, t.y + dy).catch(() => null)));
  bufs.forEach((buf, i) => { if (buf && buf.length) scan(buf, ...nb[i]); });
  const seen = new Set(), parks = [];
  for (const h of MVT.hits(home, 'park', t)) {
    const name = h.props.name_en || h.props.name || h.props['name:latin'] || '', cls = String(h.props.class || '');
    if (!seen.has(name + '|' + cls)) { seen.add(name + '|' + cls); parks.push({ name, cls }); }
  }
  const B = await buildingTile(t.x, t.y, home).catch(() => null), at = L => (B ? MVT.hitsIn(L(B), t).map(h => h.props) : []), max = a => Math.max(0, ...a);   // the warnings don't hang on it
  const parts = at(b => b), part = max(parts.map(p => p.render_height)), tallest = max([...parts, ...at(b => b.outlines)].map(p => p.part?.whole || p.render_height));
  return { coast: MVT.decode(home, 'water', 3, p => p.class === 'ocean').feats.length > 0, hazards: Object.keys(HAZARDS).filter(k => k in near).map(k => ({ kind: k, m: near[k] })), parks, built: B ? B.feats.reduce((n, F) => n + F.rings.length, 0) : 0, building: tallest > 0 ? { height: tallest, part: part || tallest } : null };
}
const inTown = env => env?.built >= 250;   // buildings in the tile (the tiles join those of one height into one feature), 1 to 2.4 km wide
// a protected quarter of a town (the banks of the Seine in Paris) has no gate and asks nobody for a permit. In India a plain "protected area" is a sanctuary or a reserve forest, also beside houses
const quarter = (p, h) => inTown(h.env) && (/heritage|histor|monument|conservation_area|landscape|unesco|patrimoine/.test(p.cls) || (!isIndia(h.hits) && /^(protected_area)?$/.test(p.cls)));
const gated = h => (h.env?.parks || []).filter(p => !quarter(p, h));
function warnHTML() {
  return (here?.env?.hazards || []).map(({ kind, m }) => `<div class="warn" role="note"><b>⚠ ${esc(HAZARDS[kind][0])}</b>
    <span class="dist">${m < 15 ? 'here' : `about ${Math.round(m / 5) * 5} m away`}</span><small>${esc(HAZARDS[kind][1])}</small></div>`).join('');
}
function parkHTML() {
  const inKA = /karnataka/i.test(here?.hits.state?.props.name || ''), india = !!here && isIndia(here.hits);
  const rule = p => (quarter(p, here) ? 'special rules may apply here, for building work or drones for example' : india ? 'entry may need a permit: check with the park or forest authority before you go' : 'some ask for a ticket or a permit: check the official site before you go');
  return (here?.env?.parks || []).map(p => `<div class="row"><span class="k"><i style="background:#16a34a"></i>Protected area</span>
    <span class="v plain">${esc(p.name || parkKind(p.cls))}<small>${esc(parkKind(p.cls))} · ${rule(p)}</small>
    ${inKA ? '<small class="links"><a href="https://aranyavihaara.karnataka.gov.in/" target="_blank" rel="noopener">Trek bookings: Aranya Vihaara (Karnataka Forest Department)</a></small>' : ''}</span></div>`).join('');
}

/* ------------------------------------------------------------------ location codes */
function codesHTML(ll, india) {
  if (!window.GEO) return `<div class="coords">${ll.lat.toFixed(5)}, ${ll.lng.toFixed(5)}</div>`;
  const c = GEO.codes(ll.lat, ll.lng);
  if (!india) c.digipin = null;   // India Post's grid also covers neighbouring countries: show it only in India
  const b = (label, v) => (v ? `<button class="code" data-copy="${esc(v)}" aria-label="Copy ${esc(label)} ${esc(v)}"><span>${esc(label)}</span>${esc(v)}</button>` : '');
  return `<div class="codes">${b('Lat, long', c.dec)}${b('Plus Code', c.plus)}${b('DIGIPIN', c.digipin)}
    <details><summary>More formats: degrees, UTM, MGRS</summary><div class="codes">${b('Degrees', c.dms)}${b('UTM', c.utm)}${b('MGRS', c.mgrs)}</div></details>
    <small class="note">Tap a code to copy it. They work offline, and the Plus Code works anywhere in the world.</small></div>`;
}
async function copyText(text, what = 'Copied') {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = Object.assign(document.createElement('textarea'), { value: text });
    document.body.append(ta); ta.select();
    try { document.execCommand('copy'); } finally { ta.remove(); }
  }
  toast(`${what}: ${text.length > 40 ? text.slice(0, 40) + '…' : text}`);
}

/* ------------------------------------------------------------------ height and sea depth at a point */
// Safari's private browsing (and some privacy settings) add noise to pixels read back from a canvas; one unit of
// noise in the red channel would be 256 m. Test once with known colours; if they come back changed, read the
// image through VideoFrame instead (as MapLibre does), or give no height at all.
let noisyCanvas;
function canvasNoisy() {
  if (noisyCanvas === undefined) {
    try {
      const c = Object.assign(document.createElement('canvas'), { width: 5, height: 5 });
      const g = c.getContext('2d', { willReadFrequently: true });
      for (let i = 0; i < 25; i++) { const v = i * 4; g.fillStyle = `rgb(${v},${v + 1},${v + 2})`; g.fillRect(i % 5, Math.floor(i / 5), 1, 1); }
      const d = g.getImageData(0, 0, 5, 5).data;
      noisyCanvas = d.some((v, i) => i % 4 !== 3 && v !== i);
    } catch { noisyCanvas = true; }
  }
  return noisyCanvas;
}
async function readFrame(img, x, y, w, h) {
  const frame = new VideoFrame(img, { timestamp: 0 });
  try {
    const fmt = frame.format || '';
    if (!/^(RGB|BGR)/.test(fmt)) throw new Error(`pixel format ${fmt}`);
    const out = new Uint8ClampedArray(w * h * 4);
    await frame.copyTo(out, { rect: { x, y, width: w, height: h }, layout: [{ offset: 0, stride: w * 4 }] });
    if (fmt.startsWith('BGR')) for (let i = 0; i < out.length; i += 4) [out[i], out[i + 2]] = [out[i + 2], out[i]];
    return out;
  } finally { frame.close(); }
}
const demTiles = new Map();   // url -> Promise<{w, h, read(x, y, w, h)}>, the last few tiles
function demTile(url) {
  if (!demTiles.has(url)) {
    const p = (async () => {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      const img = await createImageBitmap(await r.blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
      const W = img.width, H = img.height;
      if (canvasNoisy()) {
        if (typeof VideoFrame === 'undefined') throw new Error('no exact pixel reads in this browser');
        return { w: W, h: H, read: (x, y, w, h) => readFrame(img, x, y, w, h) };
      }
      const c = Object.assign(document.createElement('canvas'), { width: W, height: H });
      const g = c.getContext('2d', { willReadFrequently: true });
      g.drawImage(img, 0, 0);
      const px = g.getImageData(0, 0, W, H).data;
      return { w: W, h: H, read: async (x, y, w, h) => {
        const out = new Uint8ClampedArray(w * h * 4);
        for (let j = 0; j < h; j++) out.set(px.subarray(((y + j) * W + x) * 4, ((y + j) * W + x + w) * 4), j * w * 4);
        return out;
      } };
    })();
    p.catch(() => demTiles.delete(url));
    demTiles.set(url, p);
    if (demTiles.size > 6) demTiles.delete(demTiles.keys().next().value);
  }
  return demTiles.get(url);
}
async function heightAt(lng, lat, land) {   // metres; terrarium encoding: (R * 256 + G + B / 256) - 32768
  if (Math.abs(lat) > 85) return null;
  const z = land ? DEM.maxzoom : 7, n = 2 ** z, s = Math.sin(lat * Math.PI / 180);
  const xf = (lng + 180) / 360 * n, yf = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n;
  const x = Math.floor(xf), y = Math.floor(yf);
  const t = await demTile((land ? DEM.tiles[0] : BATHY).replace('{z}', z).replace('{x}', x).replace('{y}', y));
  const x0 = Math.max(0, Math.min(t.w - 3, Math.floor((xf - x) * t.w) - 1)), y0 = Math.max(0, Math.min(t.h - 3, Math.floor((yf - y) * t.h) - 1));
  const px = await t.read(x0, y0, 3, 3), vals = [];
  for (let i = 0; i < 36; i += 4) vals.push(px[i] * 256 + px[i + 1] + px[i + 2] / 256 - 32768);
  const m = vals.sort((a, b) => a - b)[4];      // median of the 3x3 pixels around the spot
  return m > -11000 && m < 9000 ? m : null;     // outside that, the data or the read is wrong
}
function plainRow(color, k, v, sub = '') {
  return `<div class="row"><span class="k"><i style="background:${color}"></i>${esc(k)}</span><span class="v plain">${esc(v)}${sub ? `<small>${esc(sub)}</small>` : ''}</span></div>`;
}
const htmlRow = (color, k, html, sub = '') => `<div class="row"><span class="k"><i style="background:${color}"></i>${esc(k)}</span><span class="v plain">${html}${sub ? `<small>${esc(sub)}</small>` : ''}</span></div>`;   // html: already escaped
const elevHTML = () => heightHTML() + buildingHTML();
function heightHTML() {
  const e = here?.elev;
  if (e === undefined && here?.land && relief()) return '<div class="hold">Height…</div>';   // it comes first now: the rows below must not move under a finger when it arrives
  if (e == null || !Number.isFinite(e)) return '';
  const m = Math.round(e), fmt = x => Math.abs(x).toLocaleString(NUM);
  if (!here.land) return m < -5 ? plainRow('#0c4a6e', 'Sea depth', `About ${fmt(m)} m`, 'Approximate, from a 1.8 km ocean depth grid (ETOPO1)') : '';
  return plainRow('#92400e', 'Height', `${fmt(m)} m ${m >= 0 ? 'above' : 'below'} sea level`, `About ${fmt(Math.round(m * 3.28084))} ft · 30 m elevation data, trees and buildings included`);
}

// The chip under the search box: the place in the middle of the map, from the border tiles already on screen (nothing is
// downloaded for it), and which borders appear on zooming in. It keeps saying where you are when no name label is in view.
function hint() {
  if (!map) return;
  const z = map.getZoom(), lv = LAYERS.filter(l => l.kind === 'level' && visible.has(l.id)), names = {};
  const ids = lv.filter(l => z >= l.minzoom).flatMap(L => L.keys.map(k => 'f_' + k)).filter(id => map.getLayer(id));
  if (z >= 4) for (const f of map.queryRenderedFeatures(map.project(map.getCenter()), { layers: ids })) {
    names[f.sourceLayer] ||= f.properties.name;
    if (f.sourceLayer === 'country') names.iso2 ||= (!f.properties.f && f.properties.iso2) || 'IN';
    if (f.sourceLayer === 'state' && f.properties.country && !f.properties.o) names.of ||= f.properties.country;   // the finer outline: see whose()
  }
  if (names.of && names.iso2 && names.iso2 !== 'IN' && !ARGUED.has(names.iso2)) names.country = names.of;
  const chain = lv.map(l => names[l.id]).filter((n, i, all) => n && n !== all[i - 1]).slice(z >= 6 ? -3 : -2);
  const indian = /^India$/i.test(names.country || ''), next = lv.find(l => z < l.minzoom && !(names.country && (indian ? l.id === 'town' : ['taluk', 'panchayat', 'village'].includes(l.id))));   // towns are outside India, taluks and villages in it
  const more = next && z < 9 ? `zoom in for ${next.id === 'town' ? 'town' : next.label.toLowerCase()} borders` : '';
  const h = $('#hint');
  const high = relief() ? heightNow(map.getCenter()) : null;
  h.textContent = [high ? metres(high) : '', chain.join(' › '), more].filter(Boolean).join(' · ');
  h.hidden = !h.textContent;
  h.setAttribute('aria-label', `Middle of the map: ${h.textContent}. Press for details.`);
}
// a pin on the tapped spot, and the map nudged when a card would cover it
let pin = null;
function setPin(ll) {
  if (pin) { pin.remove(); pin = null; }
  if (map && ll) pin = new maplibregl.Marker({ color: '#dc2626' }).setLngLat(ll).addTo(map);
}
function freeArea() {   // the part of the map no bar or card covers, in pixels
  const box = q => { const e = $(q); return e && !e.hidden ? e.getBoundingClientRect() : null; };
  const wide = isWide(), sheet = box('#sheet') || box('#panel'), bar = box('#dirBar') || box('#measureBar') || box('#yearBar') || box('#top');
  const a = { left: 16, top: (bar?.bottom || 60) + 14, right: innerWidth - 66, bottom: innerHeight - 20 };
  if (wide) { a.left = Math.max(sheet?.right || 0, box('#tabs')?.right || 0) + 20; a.top = sheet ? 20 : a.top; } else a.bottom = (sheet?.top ?? box('#tabs').top) - 14;
  return a;
}
const isWide = () => getComputedStyle($('#tabs')).flexDirection === 'column';   // tabs down the side (style.css decides), not along the bottom
function revealSpot(ll) {
  if (!map) return;
  if (map.isEasing()) { const h = here; return void map.once('moveend', () => { if (here === h) revealSpot(ll); }); }   // on its way to the place: a pan now would stop it half-way
  const a = freeArea(), p = map.project(ll);
  if (a.right - a.left < 80 || a.bottom - a.top < 60) return;   // hardly any map in view: leave it
  const dx = p.x < a.left ? p.x - a.left - 30 : p.x > a.right ? p.x - a.right + 30 : 0;
  const dy = p.y - 40 < a.top ? p.y - 60 - a.top : p.y > a.bottom ? p.y - (a.top + a.bottom) / 2 - 15 : 0;
  if (dx || dy) map.panBy([dx, dy], { duration: 350 });
}

/* ------------------------------------------------------------------ selection */
function paintSel(s, on) {
  if (!s || !map || !map.getSource('s_' + s.key)) return;
  try { map.setFeatureState({ source: 's_' + s.key, sourceLayer: s.key.split('--')[0], id: s.fid }, { sel: on }); } catch { /* style reloading */ }
}
function select(key, fid) {          // key = layer id, or "village--<part>" for split layers
  paintSel(selected, false);
  selected = key ? { key, fid } : null;
  paintSel(selected, true);
}

/* ------------------------------------------------------------------ what's here */
async function head(key) {   // where a layer's file reaches and its zoom levels: from build.json (pipeline/tilehead.py), else from the file
  const b = BUILD.bounds?.[key];
  return (HEAD[key] ||= b ? { minLon: b[0], minLat: b[1], maxLon: b[2], maxLat: b[3], minZoom: b[4], maxZoom: b[5] } : await PM[key].getHeader());
}
async function lookup(lng, lat) {
  const hits = {}, MORE = new Set(['hood', 'ac', 'school']);   // these nest or overlap: a neighbourhood in a bigger one, the districts of two chambers, elementary and high schools
  await Promise.all(LAYERS.filter(L => L.lookup !== 'nearest').flatMap(L => L.keys.map(async key => {   // points (postal) are matched by distance
    try {
      const p = PM[key], h = await head(key);
      if (lng < h.minLon || lng > h.maxLon || lat < h.minLat || lat > h.maxLat) return;
      const t = MVT.tileAt(lng, lat, h.maxZoom);
      const r = await p.getZxy(t.z, t.x, t.y);
      if (!r || !r.data) return;
      const found = MVT.hits(r.data, L.id, t).sort((a, b) => (a.props.rank ?? 0) - (b.props.rank ?? 0));   // sea zones overlap: most specific first
      if (found.length && (!hits[L.id] || hits[L.id].props.rank > found[0].props.rank)) hits[L.id] = { ...found[0], key, more: MORE.has(L.id) ? found.slice(1).map(f => f.props.name) : undefined, rest: L.id === 'town' ? found.slice(1) : undefined };
    } catch (e) { console.warn('lookup', key, e); }
  })));
  if (hits.town && hits.country?.props.iso2 === 'US') {   // South Chicago, a township of the 1880s without inhabitants, comes after Chicago
    const all = [hits.town, ...hits.town.rest], i = all.findIndex(x => x.props.t === 'City' && x.props.pop >= 1e5);
    if (i > 0 && !all[0].props.pop) { const [city] = all.splice(i, 1); hits.town = { ...hits.town, ...city, rest: all.map(({ id, props }) => ({ id, props })) }; }
  }
  const num = n => (/^\d{1,3}$/.test(n || '') ? `No. ${n}` : n), hood = hits.hood;   // Milan's are called "1" to "9"
  if (hood) hits.hood = { ...hood, props: { ...hood.props, name: num(hood.props.name) }, more: hood.more?.map(num) };
  for (const step of [whose, ashore, agree, whose]) await step(hits, lng, lat).catch(e => console.warn(step.name, e));   // whose() again: agree() may have moved the state across the border
  const s = hits.state?.props, c = hits.country?.props, of = hits.district?.props.country;
  if (s && c && of && norm(s.country) === norm(c.name) && ![norm(c.name), norm(c.within)].includes(norm(of))) delete hits.district;   // China's districts have the whole of Hong Kong as one of them; those of Puerto Rico are listed with the United States, and stay
  if (s && c && norm(s.name) === norm(c.name) && !String(s.code || '').replace(/.*~$/, '').startsWith(c.iso2)) delete hits.state;   // the whole of a small country, as Gibraltar; the canton of Luxembourg has a code of its own
  // Kenya's sub-counties are its constituencies; the outlines carry some names of the first draft
  if (c?.iso2 === 'KE' && hits.pc && ['Buret', 'Cental Imenti', 'Dagoretti', 'Dujis', 'Gachoka', 'Homa Bay', 'Kilimani', 'Mukurweni', 'Mwingi East', 'Nithi', 'Siakago'].includes(hits.district?.props.name)) hits.district = { ...hits.district, props: { ...hits.district.props, name: hits.pc.props.name } };
  return hits;
}
/* The nearest area of a layer that passes `keep`, within so many km. */
async function nearest(key, lng, lat, km, keep) {
  const id = key.split('--')[0], z = (await head(key)).maxZoom, n = 2 ** z, t = MVT.tileAt(lng, lat, z), far = km * n / (40075 * Math.max(0.05, Math.cos(lat * Math.PI / 180)));   // in tiles
  let best = null;
  for (const [dx, dy] of [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {   // the tile of the spot, and those whose edge is near enough
    const gap = Math.hypot(dx < 0 ? t.fx : dx && 1 - t.fx, dy < 0 ? t.fy : dy && 1 - t.fy);
    if (gap > Math.min(far, best?.d ?? 1)) continue;
    const r = await PM[key].getZxy(z, (t.x + dx + n) % n, t.y + dy), D = r?.data && MVT.decode(r.data, id, 3, keep);
    for (const f of D ? MVT.linesNear(D, { fx: t.fx - dx, fy: t.fy - dy }, far * D.extent) : []) if (!best || f.d / D.extent < best.d) best = { id: f.id, props: f.props, d: f.d / D.extent };
  }
  return best && { id: best.id, props: best.props, key };
}
/* The countries' outlines are coarse beside a border as well: Konstanz lay in Switzerland. Most states' are fine (o = a coarse one), and so are the
   towns' (cc = the code of their country): the country that they name counts, or the one that a coarse state and the district agree on, if it is within
   5 km. The smallest countries have fine outlines (f), and India's is the Survey of India's: those are right, and what reaches into them from outside is not.
   Between two countries that argue about their border (as ARGUED in pipeline/spots.py) the map's own line stays. */
const ARGUED = new Set('IL PS SY LB UA RU GE MA EH AM AZ RS XK SD SS EG KE GY VE CN BT TW CY PK KG TJ UZ'.split(' '));
async function whose(hits, lng, lat) {
  const c = hits.country?.props, s = hits.state?.props, of = id => hits[id]?.props.country || '', cc = hits.town?.props.cc;
  if (!c?.iso2 || c.iso2 === 'IN') return;
  const named = n => p => norm(p.name) === norm(n), says = c.f ? null : s?.country && !s.o ? named(s.country) : cc ? p => p.iso2 === cc : of('state') && of('state') === of('district') ? named(of('state')) : null;
  if (says && !says(c)) {
    const f = await nearest(hits.country.key, lng, lat, 5, p => p.iso2 && p.iso2 !== 'IN' && says(p));
    if (f && !(f.props.f && s?.o) && !(ARGUED.has(c.iso2) && ARGUED.has(f.props.iso2))) hits.country = f;
  }
  const now = hits.country.props;
  for (const id of ['district', 'state']) if (of(id) && norm(of(id)) !== norm(now.name) && (now.f || hits[id].props.o)) delete hits[id];
  if (now.f && cc) {
    const own = [hits.town, ...(hits.town.rest || [])].filter(t => t.props.cc === now.iso2);
    if (own.length) hits.town = { ...hits.town, id: own[0].id, props: own[0].props, rest: own.slice(1) }; else delete hits.town;
  }
}
/* The outlines of countries and states are coarse along a coast: parts of Lagos and many an atoll lie outside them. Where there is land, the nearest ones within 20 km count. */
async function ashore(hits, lng, lat) {
  if (!['town', 'district', 'hood', 'state'].some(id => hits[id])) return;
  for (const id of ['country', 'state']) {
    const key = BY[id]?.keys[0], of = norm(id === 'state' ? hits.country?.props.name : hits.state?.props.country || hits.district?.props.country);
    if (hits[id] || !key || (id === 'state' && !of)) continue;
    const f = await nearest(key, lng, lat, 20, p => !of || norm(id === 'state' ? p.country : p.name) === of);
    if (f) hits[id] = f;
  }
  const s = hits.state?.props, c = hits.country?.props, key = BY.district?.keys.find(abroad);   // the old town of Stockholm, on its island: the nearest district of this state within 3 km
  if (!hits.district && s && c && key && c.iso2 !== 'IN') {
    const f = await nearest(key, lng, lat, 3, p => norm(p.country) === norm(c.name) && [s.name, s.local].some(n => plain(n) && plain(n) === plain(p.state)));
    if (f) hits.district = f;
  }
}
// the name of an area without the words that say what it is: "Kota Bogor" is Bogor, the city. As plain() in pipeline/build.py
const WHAT = new Set('county district province provincia provincea provincie department departamento département departement municipality município municipio city region región prefecture governorate regency kota kabupaten raion rayon kreis landkreis stadt borough council division shi xian qu of de the'.split(' '));
const plain = s => norm(String(s || '').split(/([^\p{L}\p{N}]+)/u).filter(w => !WHAT.has(w.toLowerCase())).join('').replace(/([^市县縣区區郡])[市县縣区區郡]$/u, '$1')) || norm(s);
/* Abroad, towns, districts and states come from different sources, and near a border they can disagree. The finer outline decides:
   the constituencies say which state this is, a town area as large as a district says which district, and the district says which state it is in. */
async function agree(hits, lng, lat) {
  const like = (a, b) => !!norm(a) && norm(a) === norm(b), size = (a, b) => a.rank - b.rank;   // rank: 4 more is twice the size
  const named = (t, p) => [t.name, t.local].some(n => plain(n) && [p.name, p.local].some(o => plain(o) === plain(n))), towns = [hits.town, ...(hits.town?.rest || [])].filter(Boolean).map(t => t.props);
  const says = ['pc', 'ac', 'school', 'zip'].map(id => hits[id]?.props).filter(p => p?.country && p.state).map(p => p.state), at = hits.state?.props;
  let sure = !!at?.country && says.length > 1 && says.every(x => like(x, says[0]));
  if (sure && !like(says[0], at.name)) {   // the Statue of Liberty stands on an island of New York in New Jersey's waters
    const f = await nearest(hits.state.key, lng, lat, 5, p => like(p.name, says[0]) && like(p.country, at.country));
    if (f) hits.state = f; else sure = false;
  }
  const land = hits.district?.props.country;
  if (land && !towns.some(t => named(t, hits.district.props))) {   // Seoul's city hall is in Jung-gu, not in the next district
    const f = await nearest(hits.district.key, lng, lat, 3, p => p.country === land && towns.some(t => named(t, p) && Math.abs(size(p, t)) <= 6));
    if (f) hits.district = f;
  }
  const d = hits.district?.props, s = hits.state?.props;
  if (d?.country && s && size(d, s) >= 2 && towns.some(t => named(t, s) && Math.abs(size(t, s)) < 12)) return delete hits.district;   // the whole state is one city, and the old district is larger than it: one that reaches over Moscow from outside
  if (!d?.country || !d.state || !s || like(d.state, s.name)) return;
  const coarse = s.o && !sure, f = coarse ? await nearest(hits.state.key, lng, lat, 5, p => like(p.name, d.state) && like(p.country, d.country)) : await nearest(hits.district.key, lng, lat, 3, p => like(p.state, s.name));
  if (coarse) { if (f) hits.state = f; } else if (f) hits.district = f; else delete hits.district;   // Moscow is no part of the district around it
}

async function showHere(ll, opts = {}) {
  if (dir.on) setDir(false);
  if (!opts.mine) letGo();
  const my = ++sheetSeq;
  ll = { lng: ((ll.lng + 540) % 360) - 180, lat: ll.lat };
  $('#results').hidden = true; closePanel();
  openSheet('<div class="loading">Looking up this spot…</div>');
  setPin(ll);
  // road warnings and protected areas (OpenStreetMap tile under the spot), read alongside the borders
  const envP = surroundings(ll, map ? map.getZoom() : 16).catch(e => { console.warn('surroundings', e); return null; });
  const hits = await lookup(ll.lng, ll.lat);
  const iso2 = hits.country?.props.iso2, sure = byNumber(hits), own = sure && await nearestPostal(ll, iso2, sure).catch(() => null);
  const post = hits.zip ? null : own || await nearestPostal(ll, iso2, '', hits.state?.props).catch(() => null);   // some countries have areas for their codes
  if (post) hits.postal = { id: post.id, key: post.key, lng: post.lng, lat: post.lat, props: { ...post.props, km: own ? null : post.d } };
  if (opts.mine && hits.country) store.set('country', { iso2: hits.country.props.iso2, name: hits.country.props.name });   // for SOS
  if (my !== sheetSeq) return;
  const top = topOf(hits);
  const early = await within(envP, 300);   // usually ready by now: then a warning can lead the sheet without moving anything later
  if (my !== sheetSeq) return;
  here = { ll, hits, land: !!top, elev: undefined, poi: opts.poi || null, river: opts.river || null, building: opts.building || early?.building || null, env: early || undefined, envP, warnTop: !!early, more: opts.more || '',
    title: opts.poi ? opts.poi.props.name || poiKind(opts.poi) : opts.river || (top ? hits[top].props.name : hits.sea ? hits.sea.props.name : 'Unmapped area') };
  const z = map ? map.getZoom() : 99;
  const pick = LEVELS.find(id => hits[id] && visible.has(id) && z >= BY[id].minzoom - 0.5) || top || (hits.sea ? 'sea' : null);
  select(pick ? hits[pick].key : null, pick ? hits[pick].id : 0);
  if (!opts.keepView && map && map.getZoom() < 4) map.easeTo({ center: ll, zoom: 6 });
  renderHere();
  if (!(map && !opts.keepView && map.getZoom() < 4)) revealSpot(ll);
  if (views.has('history')) refreshHist();
  setHash({ at: `${ll.lat.toFixed(5)},${ll.lng.toFixed(5)}`, sel: null, n: null, poi: opts.poi && BY[opts.poi.layer] ? `${opts.poi.layer}:${opts.poi.fid}${opts.poi.layer === 'spot' ? `:${opts.poi.props.k}` : ''}` : null, ...(opts.poi?.layer === 'spot' ? { n: here.title } : {}) });
  if (!early) envP.then(v => {   // arrived late: added below the rows, so nothing the user may be tapping moves
    if (my !== sheetSeq || !v) return;
    here.env = v; here.building ||= v.building;
    const w = $('#warnBox'), pr = $('#parkRow'), el = $('#elevRow');
    if (el) el.innerHTML = elevHTML();
    if (w) w.innerHTML = warnHTML();
    if (pr) pr.innerHTML = parkHTML();
    fillPlan(my);
  });
  fillPlan(my);
  const e = await heightAt(ll.lng, ll.lat, !!top).catch(() => null);   // land: Mapterhorn; sea: ocean depth grid
  if (my !== sheetSeq) return;
  here.elev = e;
  const row = $('#elevRow');
  if (row) row.innerHTML = elevHTML();
}

// rows shown for a spot: sea zones only when the spot is not on land (the zones' coastal edges are approximate)
const borough = (h, n) => /^(london|royal) borough of /i.test(n) && ['town', 'district', 'state'].some(k => norm(h.hits[k]?.props.name) === norm(n.replace(/^(london|royal) borough of /i, '')));   // has a row already
// the district layer's area is the same as the town's (d: 1, pipeline/world.py) or as the whole state (pipeline/build.py)
const twice = h => { const d = h.hits.district?.props; return !!d?.country && (!!(h.hits.state && d.d) || [h.hits.town, ...(h.hits.town?.rest || [])].some(t => t && (t.props.d === 1 || (norm(t.props.name) === norm(d.name) && norm(t.props.t) === norm(d.t))))); };
const topOf = hits => LEVELS.find(id => hits[id] && !(id === 'district' && twice({ hits })));   // the smallest area with a row: it names the spot
// the town at the spot and what it lies in (a municipality, a county that the district layer lacks), each place once
function townsOf(hits) {
  const had = (twice({ hits }) ? ['state'] : ['district', 'state']).map(k => hits[k]?.props).filter(Boolean);
  const same = (a, b) => norm(a.name) === norm(b.name) && !(Math.abs(a.rank - b.rank) >= 4);   // rank: 4 more is twice the size. New York is a city, a county and a state, Berlin is one place
  const fresh = ({ props: p }, i) => { if (i && had.some(x => same(x, p))) return false; had.push(p); return true; };
  return hits.town ? [hits.town, ...(hits.town.rest || [])].filter(fresh) : [];
}
const shownRows = h => ROWS.filter(id => h.hits[id] && !(id === 'sea' && h.land) && !(id === 'hood' && borough(h, h.hits.hood.props.name)) && !(id === 'district' && twice(h)));

function chainText(id, p) {
  const up = k => { const n = here?.hits[k]?.props.name; return n && norm(n) !== norm(p.name) ? n : ''; };   // a town's tile doesn't repeat where it is: the other borders say it
  const within = here?.hits.state?.props.within || '';   // Normandie; Greater London, England
  const around = (here?.hits.town?.rest || []).map(x => x.props).filter(x => norm(x.name) !== norm(p.name)), whole = here?.hits.state && here.hits.district?.props.d;   // whole: the district is the state again
  const nation = p.country && norm(here?.hits.country?.props.within) === norm(p.country) ? here.hits.country.props.name : p.country;   // Puerto Rico, not the United States
  const over = p.d ? '' : around.find(x => x.d === 1)?.name || (whole ? around[around.length - 1]?.name : up('district')) || '';   // d: as large as the district or larger
  const parts = { village: [p.taluk, p.district, p.state], panchayat: [p.taluk, p.district, p.state], town: here?.hits.country?.props.iso2 === 'SG' && p.d ? [] : [over, up('state'), within, up('country')], taluk: [p.district, p.state],   // Singapore is not in its Central Region
    district: [p.within, p.country ? up('state') || p.state : p.state, p.country ? within : '', nation], state: [p.within, nation], country: [p.within] }[id] || [];
  const words = { village: 'Village', panchayat: 'Gram panchayat', town: p.t || 'Town', taluk: 'Taluk / tehsil', district: p.t || (p.country ? 'District or county' : 'District'), state: p.t || 'State', country: p.t || 'Country' };
  const had = new Set(), names = parts.join(', ').split(', ').filter(x => x && !had.has(norm(x)) && had.add(norm(x)));   // New York, New York, United States: once is enough
  return [words[id] || BY[id]?.label, names.join(', ')].filter(Boolean).join(id === 'country' ? ' of ' : ' in ');
}

/* Where a state or a province is itself a constituency of the lower house of parliament: the chamber, and the layer that has it */
const SEATS = { AR: 'Chamber of Deputies', BE: ['Chamber of Representatives', 'district'], BR: 'Chamber of Deputies', CH: 'National Council', CO: 'Chamber of Representatives', CR: 'Legislative Assembly', CY: 'House of Representatives', CZ: 'Chamber of Deputies',
  ES: ['Congress of Deputies', 'district'], HN: 'National Congress', KH: 'National Assembly', MZ: 'Assembly of the Republic', PE: 'Congress', PT: 'Assembly of the Republic', PY: 'Chamber of Deputies', RO: 'parliament', SV: 'Legislative Assembly',
  TR: ['Grand National Assembly', 'state', 'the largest are split'], UY: 'Chamber of Representatives',
  AL: 'Parliament', AT: ['National Council', 'state', 'divided into regional ones'], BG: ['National Assembly', 'state', 'Sofia and Plovdiv are split'], DO: ['Chamber of Deputies', 'state', 'the largest are split'],
  EC: ['National Assembly', 'state', 'the largest are split'], GT: ['Congress', 'state', 'the capital city is one of its own'], IQ: 'Council of Representatives', LK: ['Parliament', 'district'], NO: 'Storting',
  SE: ['Riksdag', 'state', 'Stockholm, Skåne and Västra Götaland are split'], BO: ['Chamber of Deputies', 'state', 'for about half of its seats'], EE: 'Riigikogu', FI: 'Parliament', NI: 'National Assembly',
  PG: ['National Parliament', 'district', 'some were split in 2022'], ZA: ['National Assembly', 'state', 'for half of its seats'] };
// where the constituencies are older than the counties, or several districts vote together (by the beginning of the name, or the ISO code)
const votesWith = (house, name, ...codes) => Object.fromEntries(codes.map(c => [c, `Votes for the ${house} with the constituency ${name}`]));
const SEATS_BUT = { NO: { innlandet: 'Two constituencies for the Storting: Hedmark and Oppland', agder: 'Two constituencies for the Storting: Aust-Agder and Vest-Agder', vestland: 'Two constituencies for the Storting: Hordaland and Sogn og Fjordane',
  trondelag: 'Two constituencies for the Storting: Nord-Trøndelag and Sør-Trøndelag', svalbard: '', janmayen: '', bouvet: '' }, LK: { kilinochchi: 'Votes for the Parliament with Jaffna', mannar: 'Votes for the Parliament with the constituency Vanni', mullaitivu: 'Votes for the Parliament with the constituency Vanni',
  vavuniya: 'Votes for the Parliament with the constituency Vanni' },
  PG: { 'PG-NCD': 'Three open electorates for the National Parliament: Moresby North-East, North-West and South' },
  DK: { 'DK-81': 'Also a constituency for the Folketing (North Jutland)', 'DK-82': 'Two constituencies for the Folketing: East Jutland and West Jutland', 'DK-83': 'Two constituencies for the Folketing: Funen and South Jutland',
    'DK-84': 'Four constituencies for the Folketing: Copenhagen, Greater Copenhagen, North Zealand and Bornholm', 'DK-85': 'Also a constituency for the Folketing' },
  EE: { harju: 'Four constituencies for the Riigikogu: three in Tallinn, and one with Rapla County', rapla: 'Votes for the Riigikogu with Harju County', hiiu: 'Votes for the Riigikogu with Lääne and Saare counties',
    laaneviru: 'Also a constituency for the Riigikogu', laane: 'Votes for the Riigikogu with Hiiu and Saare counties', saare: 'Votes for the Riigikogu with Hiiu and Lääne counties', jarva: 'Votes for the Riigikogu with Viljandi County',
    viljandi: 'Votes for the Riigikogu with Järva County', jogeva: 'Votes for the Riigikogu with Tartu County', tartu: 'Two constituencies for the Riigikogu: the city of Tartu, and the county with Jõgeva',
    voru: 'Votes for the Riigikogu with Põlva and Valga counties', valga: 'Votes for the Riigikogu with Põlva and Võru counties', polva: 'Votes for the Riigikogu with Valga and Võru counties' },
  FI: { 'FI-18': 'Two constituencies for the Parliament: Helsinki and the rest of Uusimaa', ...votesWith('Parliament', 'Häme', 'FI-06', 'FI-16'), ...votesWith('Parliament', 'Southeast Finland', 'FI-02', 'FI-04', 'FI-09'), ...votesWith('Parliament', 'Savo-Karelia', 'FI-13', 'FI-15'),
    ...votesWith('Parliament', 'Vaasa', 'FI-03', 'FI-07', 'FI-12'), ...votesWith('Parliament', 'Oulu', 'FI-05', 'FI-14') },
  IS: { 'IS-1': 'Three constituencies for the Althing: Reykjavík North, Reykjavík South and Southwest', 'IS-7': 'Votes for the Althing with the constituency Northeast (Hornafjörður: South)', ...votesWith('Althing', 'South', 'IS-2', 'IS-8'), ...votesWith('Althing', 'Northwest', 'IS-3', 'IS-4', 'IS-5'), ...votesWith('Althing', 'Northeast', 'IS-6') } };
// where everybody votes for the same lists
const ONE_SEAT = { AM: 'National Assembly', GE: 'Parliament', IL: 'Knesset', MC: 'National Council', MD: 'Parliament', ME: 'Parliament', NA: 'National Assembly', NL: 'House of Representatives', RS: 'National Assembly', SK: 'National Council', SM: 'Grand and General Council',
  TL: 'National Parliament' };
function seatsNote(id, name, code) {   // a region that is its only province has no row for the province
  const own = Object.entries(SEATS_BUT[here?.hits.country?.props.iso2] || {}).find(([k]) => k === code || norm(name).replace(/ø/g, 'o').startsWith(k));
  if (own) return id === (here.hits.country.props.iso2 === 'LK' ? 'district' : 'state') ? own[1] : '';
  const s = [SEATS[here?.hits.country?.props.iso2]].flat(), level = s[1] || 'state';
  return s[0] && (id === level || (id === 'state' && level === 'district' && here.hits.district?.props.d)) ? `Also a constituency for the ${s[0]}${s[2] ? ` (${s[2]})` : ''}` : '';
}
const abroad = key => { const [id, part] = key.split('--'); return id === 'district' ? part === 'world' : !!part && id in ABROAD; };   // a file of other countries: their outlines are in the tiles only
const called = (id, part) => (part && ABROAD[id]) || AREA[id] || BY[id]?.label || '';   // part: a file of other countries
const rowName = (id, p) => ({ sea: 'Sea zone', postal: 'Postal code', district: p.t || (p.country ? 'District / county' : 'District'), state: p.t || 'State', town: p.t || 'Town or municipality', country: p.t || 'Country' }[id] || p.kind || called(id));
function rowHTML(id, h) {
  if (id === 'town' && h.rest?.length) return townsOf(here ? here.hits : { town: h }).map(x => rowHTML(id, { id: x.id, props: x.props, key: h.key })).join('');
  const L = BY[id], p = h.props, extra = [];
  if (id === 'village') {
    if (p.gp && !here?.hits.panchayat) extra.push(`Gram panchayat: ${p.gp}`);
    if (p.block) extra.push(`Block: ${p.block}`);
    if (p.alt) extra.push(`Survey of India name: ${p.alt}`);
  }
  if (id === 'ac' && p.pc) extra.push(`Lok Sabha: ${p.pc}`);
  if (id === 'pin' && p.office) extra.push(p.office);
  if (id === 'zip' && p.city) extra.push(p.city);
  if (id === 'zip' && /^United States/.test(p.country)) extra.push('Area as drawn for the 2020 census; ZIP codes have changed in places since');
  if (['state', 'district'].includes(id) && p.within) extra.push(`In ${p.within}`);
  if (id === 'state' && /^[A-Z]{2}-[A-Z0-9]{1,3}$/.test(p.code)) extra.push(`ISO code ${p.code}`);
  if (id === 'district' && p.y) extra.push(`As drawn for ${p.y}: some borders have changed since`);
  if (id === 'country' && p.within) extra.push(`${{ 'Associated state': 'In free association with', 'Leased area': 'In' }[p.t] || 'Of'} ${p.within}`);
  if (['town', 'zip'].includes(id) && p.pop) extra.push(`About ${Number(p.pop).toLocaleString(NUM)} people`);
  if (['ac', 'school'].includes(id) && h.more?.length) extra.push(h.more.join(', '));
  if (id === 'pc' && p.seats) extra.push(`${p.seats} seats`);
  if (id === 'postal') {
    extra.push([p.place, p.region].filter(Boolean).join(', '));
    if (p.km != null) extra.push(`Nearest postal code, about ${Math.max(1, Math.round(p.km))} km away`);
    if (['CA', 'NL', 'GB', 'IE', 'MT', 'CL', 'AR', 'BR', 'CN'].includes(p.cc)) extra.push('only the first part of the code');
  }
  if (id === 'ward' && p.city) extra.push(p.city);
  if (id === 'hood') extra.push([p.alt, [...new Set([...(h.more || []), p.city])].filter(x => x && x !== p.name && !(here && borough(here, x))).join(', ')].filter(Boolean).join(' · '));
  if (p.note) extra.push(p.note);
  if (id === 'country') extra.push('Tap for its capital, currency, languages and more', ONE_SEAT[p.iso2] && norm(here?.hits.state?.props.country || p.name) === norm(p.name) ? `All of it is one constituency for the ${ONE_SEAT[p.iso2]}` : '');
  if (id === 'state' || id === 'district') extra.push(seatsNote(id, p.name, p.code));
  return `<div class="row"><span class="k"><i style="background:${L.color}"></i>${esc(rowName(id, p))}</span>
    <span class="v" data-show="${h.key}:${h.id}" role="button" tabindex="0">${esc(p.name)}${p.local ? ` <span class="loc">${esc(p.local)}</span>` : ''}${extra.some(Boolean) ? `<small>${esc(extra.filter(Boolean).join(' · '))}</small>` : ''}</span>
    ${canSave(h.key) ? `<button class="dl" data-dl="${h.key}:${h.id}:kml" aria-label="Download the border of ${esc(p.name)} as KML">KML</button>` : ''}</div>`;
}

// official land-record (Record of Rights) portals: link out only. Arunachal Pradesh, Meghalaya, Mizoram and Nagaland have none.
const LAND = { andhrapradesh: ['Meebhoomi', 'meebhoomi.ap.gov.in'], assam: ['Dharitree', 'ilrms.assam.gov.in'], bihar: ['Bihar Bhumi', 'biharbhumi.bihar.gov.in'],
  chhattisgarh: ['Bhuiyan', 'bhuiyan.cg.nic.in'], goa: ['DSLR Goa', 'dslr.goa.gov.in'], gujarat: ['AnyRoR', 'anyror.gujarat.gov.in'], haryana: ['Jamabandi', 'jamabandi.nic.in'],
  himachalpradesh: ['HimBhoomi', 'himbhoomilmk.nic.in'], jharkhand: ['Jharbhoomi', 'jharbhoomi.jharkhand.gov.in'], karnataka: ['Bhoomi', 'landrecords.karnataka.gov.in'],
  kerala: ['ReLIS', 'revenue.kerala.gov.in'], madhyapradesh: ['MP Bhulekh', 'webgis2.mpbhulekh.gov.in'], maharashtra: ['Mahabhulekh', 'bhulekh.mahabhumi.gov.in'],
  manipur: ['Loucha Pathap', 'louchapathap.nic.in'], odisha: ['Bhulekh Odisha', 'bhulekh.ori.nic.in'], punjab: ['Jamabandi', 'jamabandi.punjab.gov.in'],
  rajasthan: ['Apna Khata', 'apnakhata.rajasthan.gov.in'], sikkim: ['ILRMS', 'ilrms.sikkim.gov.in'], tamilnadu: ['e-Services', 'eservices.tn.gov.in'],
  telangana: ['Bhu Bharati', 'bhubharati.telangana.gov.in'], tripura: ['e-Jami', 'jami.tripura.gov.in'], uttarpradesh: ['UP Bhulekh', 'upbhulekh.gov.in'],
  uttarakhand: ['Bhulekh', 'bhulekh.uk.gov.in'], westbengal: ['Banglarbhumi', 'banglarbhumi.gov.in'], andaman: ['Dweep Bhoomi', 'dweepbhoomi.andamannicobar.gov.in'],
  chandigarh: ['Jamabandi', 'revenue.chd.gov.in'], dadra: ['SUGAM', 'sugam.dddgov.in'], delhi: ['Bhu-lekh', 'dlrc.delhi.gov.in'],
  jammu: ['Revenue Department', 'jkrevenue.nic.in'], ladakh: ['Ladakh Land Records', 'landrecords.ladakh.gov.in'], puducherry: ['Nilamagal', 'nilamagal.py.gov.in'] };
function landRecords(state) {
  const n = norm(state);
  return LAND[n] || LAND[Object.keys(LAND).find(k => ['andaman', 'dadra', 'delhi', 'jammu'].includes(k) && n.includes(k))] || null;
}
// the land register of every EU country, explained on the European e-Justice Portal: who keeps it, how to ask, what it costs
const EU = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE'.split(' '));
// other countries' land registers (web/guides.js): of the state where each state keeps its own
function register(hits) {
  const code = hits.country?.props.iso2, p = hits.state?.props || {}, s = norm(`${p.name || ''} ${p.within || ''}`), all = (window.GUIDE?.land || []).filter(x => x.c === code);
  return all.find(x => x.s && s.includes(norm(x.s))) || all.find(x => !x.s && !(x.not && s.includes(norm(x.not)))) || null;
}
const euLand = (iso2 = '') => (EU.has(iso2) ? `https://e-justice.europa.eu/topics/registers-business-insolvency-land/land-registers-eu-countries/${iso2 === 'GR' ? 'el' : iso2.toLowerCase()}_en` : '');
function renderHere() {
  const { ll, hits } = here;
  const top = topOf(hits);
  const inKA = /karnataka/i.test(hits.state?.props.name || '');
  const saved = isSaved(ll), land = isIndia(hits) ? landRecords(hits.state?.props.name) : null;
  const where = top ? chainText(top, hits[top].props)
    : hits.sea ? (hits.sea.props.country ? `Sea · ${hits.sea.props.country}` : 'International waters')
    : 'No boundary data for this spot';
  const sub = here.river ? `River · ${where.replace(/^\w[^,]* in /, '')}` : here.poi ? [poiKind(here.poi), [...new Set([hits.district?.props.name, hits.state?.props.name || hits.country?.props.name])].filter(Boolean).join(', ')].filter(Boolean).join(' · ') : where;
  const elev = `<div id="elevRow">${elevHTML()}</div>`;   // first while the map is about heights
  const about = lookUp() ? `<div id="aboutBox">${here.about || '<div class="hold"></div>'}</div><div id="shotBox">${here.shots || ''}</div>` : '';
  openSheet(`
    <h2 class="sh-title">${esc(here.title)}${!here.poi && top && hits[top].props.local ? ` <span class="loc">${esc(hits[top].props.local)}</span>` : ''}</h2>
    <div class="sh-sub">${esc(sub)}</div>
    <div id="histBox">${histHTML()}</div>
    <div class="actions main"><button class="primary" data-act="dir">${ICON.go}Directions</button>
      <button data-act="save" aria-pressed="${saved}">${ICON.star}${saved ? 'Saved' : 'Save'}</button>
      <button data-act="share">${ICON.share}Share</button></div>
    ${hasMore(here.poi) ? `<div id="moreBox">${here.more || MORE_BTN}</div>` : ''}${here.warnTop ? warnHTML() : ''}
    ${here.poi ? `<div class="rows">${poiHTML(here.poi)}</div>` : ''}${here.poi || here.river ? `${about}<div id="planBox"></div>` : ''}
    <div class="rows">${relief() ? elev : ''}${shownRows(here).map(id => rowHTML(id, hits[id])).join('')}${relief() ? '' : elev}<div id="nowRow">${nowHTML()}</div><div id="quakeRow">${here.quake || ''}</div><div id="parkRow">${parkHTML()}</div></div>
    ${here.poi || here.river ? '' : `${about}<div id="planBox"></div>`}
    <div id="warnBox">${here.warnTop ? '' : warnHTML()}</div>
    ${codesHTML(ll, isIndia(hits))}
    <h3 class="sh-h">More</h3>
    <div class="links">
      <button data-act="near">${ICON.near}What is near this spot</button>
      <a href="https://www.google.com/maps/search/?api=1&query=${ll.lat.toFixed(6)},${ll.lng.toFixed(6)}" target="_blank" rel="noopener">${ICON.pin}Google Maps</a>
      ${land ? `<a href="https://${land[1]}/" target="_blank" rel="noopener">${ICON.doc}Land records (${esc(land[0])})</a>` : ''}
      ${here.land && euLand(hits.country?.props.iso2) ? `<a href="${euLand(hits.country.props.iso2)}" target="_blank" rel="noopener">${ICON.doc}Land register of ${esc(hits.country.props.name)}</a>` : ''}
      ${here.land && register(hits) ? `<a href="${esc(register(hits).u)}" target="_blank" rel="noopener">${ICON.doc}Land register: ${esc(register(hits).n)}</a>` : ''}
      <a href="https://www.mapillary.com/app/?lat=${ll.lat.toFixed(6)}&lng=${ll.lng.toFixed(6)}&z=17" target="_blank" rel="noopener">${ICON.pin}Street photos (Mapillary)</a>
      <a href="${esc(issueURL())}" target="_blank" rel="noopener">${ICON.flag}Report a wrong border</a>
      <a href="https://www.openstreetmap.org/note/new#map=18/${ll.lat.toFixed(5)}/${ll.lng.toFixed(5)}" target="_blank" rel="noopener">${ICON.pin}Add a missing road or place</a>
    </div>
    ${inKA ? '<div class="note">Survey numbers and plot borders: use the Dishaank app (KSRSAC, Government of Karnataka).</div>' : ''}
    <div class="note">Tap a name to outline it. Borders are indicative, not for legal use.${lookUp() ? ` Weather: ${out('https://open-meteo.com/', 'Open-Meteo.com')}.` : ''}</div>`);
  watchAbout(sheetSeq); fillNow(sheetSeq);
}

const STORY = new Set(['town', 'village', 'hood', 'taluk', 'district', 'state', 'ac', 'pc', 'ward', 'zip', 'pin']);   // areas that may have an article; a postal code: about the places around it
const SMALL = new Set(['town', 'village', 'hood', 'zip', 'pin']), CODES = new Set(['zip', 'pin']);   // SMALL: with weather and photos. CODES: a number says nothing, so the card lists where it is
async function aboutArea(my, id, key, fid, name, c) {
  const hits = await lookup(c[0], c[1]).catch(() => ({}));
  if (my !== sheetSeq) return;
  const own = hits[id]?.id === fid ? hits[id].props : null, h = { ll: { lng: c[0], lat: c[1] }, hits: own ? hits : {}, title: name, land: true };   // the middle of a bent area may lie outside it
  if (window.ABOUT) h.subjects = CODES.has(id) ? subjects(h) : [{ name, kind: own ? rowName(id, own) : called(id, key.split('--')[1]), q: ABOUT.qid(own?.wd) }, ...subjects(h).filter(x => norm(x.name) !== norm(name) && LEVELS.indexOf(x.id) > LEVELS.indexOf(id))];
  here = h;
  if ($('#midBox') && own) $('#midBox').innerHTML = `<h3 class="sh-h">At the middle of this area</h3>${shownRows(h).filter(x => ['town', 'taluk', 'district', 'state', 'country'].includes(x)).map(x => rowHTML(x, hits[x])).join('')}`;   // it may reach into others
  if (own && ['town', 'district', 'state'].includes(id) && $('#sheetBody .sh-sub')) $('#sheetBody .sh-sub').textContent = chainText(id, own);   // the tile knows more: County in Illinois, United States
  watchAbout(my); if ($('#nowRow')) { $('#nowRow').innerHTML = nowHTML(); fillNow(my); }
}
let lastRow = null;   // the search result in the sheet, for its Directions button
/* a single boundary, opened from search, a shared link or a row tap */
async function openFeature(id, fid, row, opts = {}) {
  if (dir.on) setDir(false);
  if (near_.river.length) setNear(near_.list);
  const my = ++sheetSeq;
  const L = BY[id], asked = row?.v ? `${id}--${row.v}` : opts.key, key = L.keys.includes(asked) ? asked : L.keys[0];   // older links don't name the part
  select(key, fid); setPin(null);
  lastRow = row ? { ...row, l: id } : null;
  let f = null;
  if (L.export && !abroad(key)) { try { f = await getJSON(`shapes/${id}/${fid}.json?v=${V}`); } catch { /* no shape file */ } }
  if (my !== sheetSeq) return;
  const name = f?.properties.name || row?.d || row?.n || '';
  const parents = row?.p || (f ? [f.properties.district, f.properties.state].filter(Boolean).join(', ') : '');
  const bbox = row?.b || (f && bboxOf(f.geometry));
  if (!opts.keepView && map) {
    if (bbox) map.fitBounds([[bbox[0], bbox[1]], [bbox[2], bbox[3]]], { padding: fitPad(), maxZoom: 12.5, duration: 900 });
    else if (row?.c) {   // offset (not padding: padding would stick to the map and break later fits)
      const pad = fitPad();
      map.flyTo({ center: row.c, zoom: 13.5, offset: [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2], duration: 1200 });
    }
  }
  if (!lastRow?.b && !lastRow?.c && bbox) lastRow = { n: name, l: id, p: parents, b: bbox };
  setHash({ sel: `${key}:${fid}`, n: name || null, at: null, poi: null });
  openSheet(`
    <h2 class="sh-title">${esc(name)}</h2>
    <div class="sh-sub">${esc(row ? kindOf({ ...row, l: id }) : called(id, key.split('--')[1]))}${parents ? ' in ' + esc(parents) : ''}</div>
    <div class="actions main">
      ${lastRow?.b || lastRow?.c || bbox ? `<button class="primary" data-act="dir-sel">${ICON.go}Directions</button>` : ''}
      <button data-act="share-sel">${ICON.share}Share</button>
      ${canSave(key) ? `<button data-dl="${key}:${fid}:kml">${ICON.down}KML (Google Earth)</button><button data-dl="${key}:${fid}:geojson">${ICON.down}GeoJSON</button>` : ''}
    </div>
    <div id="ctryBox"></div>${CODES.has(id) ? '<div class="rows" id="midBox"></div>' : ''}
    ${lookUp() && STORY.has(id) ? `${SMALL.has(id) ? '<div class="rows"><div id="nowRow"></div></div>' : ''}<div id="aboutBox"><div class="hold"></div></div>${SMALL.has(id) ? '<div id="shotBox"></div>' : ''}` : ''}
    <div id="sightBox"></div><div id="inBox"></div>
    <div class="note">Tap anywhere inside to see every border, the height and more for that spot.</div>`);
  if (id === 'state' || key === 'district--in') fillInside(my, id, name, parents);
  if (key === 'district--in') fillSights(my, `IN-${areaKey(parents.split(', ')[0])}`, name, name);
  else if (id === 'state') countryOf(parents.split(', ').pop()).then(c => c && (c.c === 'IN' ? fillSights(my, `IN-${areaKey(name)}`, '', name) : fillSights(my, c.c, name, name)));
  if ((CODES.has(id) || (lookUp() && STORY.has(id))) && (row?.c || bbox)) aboutArea(my, id, key, fid, name, row?.c || [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2]);
  if (id === 'country') { const c = await countryOf(name); if (my === sheetSeq && c) { $('#ctryBox').innerHTML = countryHTML(c); fillFacts(c, my); const t = $('#sheet .sh-title'); if (t) t.textContent = `${c.n} ${flag(c.c)}`; } }
}

function fitPad() {   // room for the bars, tabs and card around a place the map flies to
  const wide = isWide(), w = innerWidth, h = innerHeight;
  const p = wide ? { top: 76, left: Math.min($('#tabs').offsetWidth + 420, w * 0.62), right: 66, bottom: 30 }
    : { top: 76, left: 24, right: 64, bottom: Math.min(h * 0.5, 420) + 60 };
  if (p.top + p.bottom > h - 90) { p.bottom = Math.max(10, h - 90 - p.top); }
  if (p.left + p.right > w - 90) { p.left = Math.max(10, w - 90 - p.right); }
  return p;
}
function bboxOf(g) {
  const b = [180, 90, -180, -90];
  const walk = c => { if (typeof c[0] === 'number') { b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]); } else c.forEach(walk); };
  walk(g.coordinates); return b;
}

/* What an area is divided into (web/search/~~<country>.json, made by pipeline/search_index.py): the states of a country, the districts of
   a state, the taluks of a district in India. */
const WITHIN = { country: ['state', 'states, provinces or regions'], state: ['district', 'districts or counties'], district: ['taluk', 'taluks'] };
let inside = null;
async function fillInside(my, id, name, parents = '') {
  const up = parents.split(', ').filter(Boolean), [file, part] = id === 'country' ? [areaKey(name), ''] : id === 'state' ? [areaKey(up[up.length - 1]), areaKey(name)] : [`india-${areaKey(up[0])}`, areaKey(name)];
  const list = (await getJSON(`search/~~${file}.json?v=${SV}`).catch(() => null))?.[part];
  if (my !== sheetSeq || !$('#inBox') || !list?.length) return;
  const by = new Intl.Collator('en', { numeric: true });
  inside = { layer: WITHIN[id][0], what: id === 'state' && file === 'india' ? 'districts' : WITHIN[id][1], name, list: list.sort((a, b) => by.compare(a[0], b[0])) };
  drawInside(list.length <= 16);
}
function drawInside(all) {
  const { list, what, name } = inside, box = $('#inBox');
  if (box) box.innerHTML = `<h3 class="sh-h">${list.length} ${list.length === 1 ? what.replace(/ies\b/g, 'y').replace(/s\b/g, '') : what} in ${esc(name)}</h3><div class="chips see">${list.slice(0, all ? undefined : 12).map(([n], i) => `<button data-in="${i}">${esc(n)}</button>`).join('')}${all ? '' : `<button class="all" data-act="inside-all">Show all ${list.length}</button>`}</div>`;
}
async function openInside(i) {
  const { layer, list } = inside, [n, f] = list[i], row = (await shard(shardKey(norm(n)))).find(r => r.l === layer && r.f === f && !r.d);
  if (row) openFeature(layer, f, row); else toast('That border could not be opened. Try the search.');
}

/* ------------------------------------------------------------------ export */
function toKML(f, id) {
  const p = f.properties, x = s => esc(s);
  const ring = r => `<LinearRing><coordinates>${r.map(c => c[0] + ',' + c[1]).join(' ')}</coordinates></LinearRing>`;
  const poly = rs => `<Polygon><outerBoundaryIs>${ring(rs[0])}</outerBoundaryIs>${rs.slice(1).map(r => `<innerBoundaryIs>${ring(r)}</innerBoundaryIs>`).join('')}</Polygon>`;
  const g = f.geometry, geom = g.type === 'Polygon' ? poly(g.coordinates) : `<MultiGeometry>${g.coordinates.map(poly).join('')}</MultiGeometry>`;
  const desc = Object.entries(p).filter(([k]) => !['fid', 'name'].includes(k)).map(([k, v]) => (k === 'wd' ? `wikidata: https://www.wikidata.org/wiki/Q${v}` : `${k}: ${v}`)).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>${x(p.name)} (${x(p.kind || p.t || called(id))})</name>
<Style id="b"><LineStyle><color>ffeb6325</color><width>3</width></LineStyle><PolyStyle><color>33eb6325</color></PolyStyle></Style>
<Placemark><name>${x(p.name)}</name><description>${x(desc + '\nSource: Everyplace Maps (open data, indicative only)')}</description><styleUrl>#b</styleUrl>${geom}</Placemark>
</Document></kml>`;
}
const fileSafe = s => String(s).replace(/[^\p{L}\p{N} _-]+/gu, '').trim().replace(/\s+/g, '_') || 'map';
function saveBlob(blob, name) {
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast(`Downloaded ${name}`);
}
/* Any area as GeoJSON: India's districts and below from their files, all others joined from the map's tiles (outline.js), in as much
   detail as 48 tiles give. The search files know where an area is (b: the box of its main parts, far: the boxes of what lies outside b);
   from there only tiles that hold a piece are followed to the next zoom. Without a box, the tiles around the spot are read. */
const hasFile = key => !!BY[key.split('--')[0]]?.export && !abroad(key);
const canSave = key => { const L = BY[key?.split('--')[0]]; return !!L && L.lookup !== 'nearest' && L.kind !== 'place' && (hasFile(key) || !!window.OUTLINE); };
async function shapeOf(key, fid) {
  const [id, part] = key.split('--'), h = here?.hits?.[id], MOST = 48;
  const file = hasFile(key) && await getJSON(`shapes/${id}/${fid}.json?v=${V}`).catch(e => { if (!window.OUTLINE) throw e; });   // left out when the site grows too large (pipeline/pack.py)
  if (file) return file;
  const { minZoom, maxZoom } = await head(key), known = h && [h, ...(h.rest || [])].find(x => x.id === fid)?.props, name = known?.name || lastRow?.d || lastRow?.n;
  const mine = r => r.l === id && r.f === fid && (r.v || '') === (part || ''), row = lastRow && mine(lastRow) ? lastRow : name && (await shard(shardKey(norm(name))).catch(() => [])).find(mine);
  const read = async (z, tiles) => {   // the area's pieces in these tiles
    const n = 2 ** z, got = [];
    await pool([...tiles], 6, async ([x, y]) => {
      const r = y >= 0 && y < n ? await PM[key].getZxy(z, x, y) : null;
      const D = r?.data && MVT.decode(r.data, id, 3, p => !name || p.name === name), fs = D ? D.feats.filter(F => F.id === fid) : [];
      if (fs.length) got.push({ x, y, z, extent: D.extent, rings: fs.flatMap(F => F.rings), props: fs[0].props });
    });
    return got;
  };
  let z = maxZoom, pieces = [];
  const spot = row?.c ? { lng: row.c[0], lat: row.c[1] } : here?.ll, n = () => 2 ** z;
  const some = list => new Map(list.map(([x, y]) => [((x % n()) + n()) % n(), y]).map(t => [t.join('/'), t]));   // each tile once; west of 180° is the map's other end
  if (row?.b) {
    const all = most => {   // the tiles of its boxes at this zoom, null if there are more than `most`
      const list = [];
      for (const b of [row.b, ...(row.far || [])]) {
        const p = MVT.tileAt(b[0], Math.min(85, b[3]), z), q = MVT.tileAt(Math.min(b[2], b[0] + 359.99), Math.max(-85, b[1]), z);
        if ((q.x - p.x + 1) * (q.y - p.y + 1) > most) return null;
        for (let x = p.x; x <= q.x; x++) for (let y = p.y; y <= q.y; y++) list.push([x, y]);
      }
      const tiles = some(list);
      return tiles.size > most ? null : tiles;
    };
    let first;
    while (!(first = all(z > minZoom ? MOST : Infinity))) z--;
    pieces = await read(z, first.values());
    while (z < maxZoom) {
      let next = pieces.flatMap(OUTLINE.quarters);
      if (next.length > MOST) break;
      z++;
      const seen = new Set(), finer = [];
      while (next.length) {   // and wherever the border leads from there
        for (const k of next) seen.add(k.join('/'));
        const got = await read(z, next);
        finer.push(...got);
        next = [...some(got.flatMap(OUTLINE.beyond))].filter(([k]) => !seen.has(k)).map(([, t]) => t);
      }
      if (!finer.length) break;
      pieces = finer;
    }
  } else if (spot) for (; z >= minZoom; z--) {   // from the spot to the neighbours of every tile that holds a piece
    const t = MVT.tileAt(spot.lng, spot.lat, z), around = (x, y) => [-1, 0, 1].flatMap(i => [-1, 0, 1].map(j => [x + i, y + j])), seen = new Set();
    let todo = some(around(t.x, t.y));
    pieces = [];
    while (todo.size && seen.size + todo.size <= MOST * 3) {
      for (const k of todo.keys()) seen.add(k);
      const got = await read(z, todo.values());
      pieces.push(...got);
      todo = new Map([...some(got.flatMap(p => around(p.x, p.y)))].filter(([k]) => !seen.has(k)));
    }
    if (!todo.size && pieces.length <= MOST) break;
  }
  const geometry = pieces.length && OUTLINE.join(pieces);
  if (!geometry) throw new Error(`no outline for ${key} ${fid}`);
  const { wd, rank, d, o, f, code, ...p } = pieces[0].props;
  return { type: 'Feature', properties: { fid, ...p, ...(code ? { code } : {}), ...(wd ? { wd } : {}), ...(pieces[0].z < maxZoom ? { detail: 'simplified' } : {}), source: BY[id].attribution }, geometry };
}
async function download(key, fid, fmt) {
  const id = key.split('--')[0];
  try {
    const slow = setTimeout(() => toast('Putting the border together…'), 700), f = await shapeOf(key, fid).finally(() => clearTimeout(slow));
    const blob = fmt === 'kml'
      ? new Blob([toKML(f, id)], { type: 'application/vnd.google-earth.kml+xml' })
      : new Blob([JSON.stringify({ type: 'FeatureCollection', features: [f] })], { type: 'application/geo+json' });
    saveBlob(blob, `${fileSafe(`${f.properties.name} ${f.properties.kind || f.properties.t || called(id)}`)}.${fmt}`);
  } catch (e) { console.warn(e); toast('Download failed — try again'); }
}

/* ------------------------------------------------------------------ search */
const shards = new Map();
function shard(key) {
  if (!shards.has(key)) shards.set(key, fetch(`search/${encodeURIComponent(key)}.json?v=${SV}`)
    .then(r => (r.ok ? readJSON(r) : r.status === 404 ? [] : Promise.reject(new Error(r.status)))).catch(() => { shards.delete(key); return []; }));
  return shards.get(key);
}
// coordinates, Plus Codes (short ones near the map, or followed by a place: "XH9C+7R Bengaluru"), MGRS and DIGIPIN
async function codeSearch(text) {
  if (!window.GEO) return null;
  const t = (text || '').trim(), g = GEO.parse(t, viewCenter());
  if (g) return g;
  const m = t.match(/^([23456789CFGHJMPQRVWX]{4,6}\+[23456789CFGHJMPQRVWX]{2,7})[\s,]+(\S.{2,})$/i);
  if (!m) return null;
  const r = (await search(m[2]))?.find(x => !x.spot);
  const c = r && (r.c || (r.b && [(r.b[0] + r.b[2]) / 2, (r.b[1] + r.b[3]) / 2]));
  const p = c && GEO.parse(m[1], { lng: c[0], lat: c[1] });
  return p ? { ...p, code: `${m[1].toUpperCase()} ${m[2].trim()}` } : null;
}
const SPOT = { color: '#334155', label: 'Location' };
// Spelling-tolerant search: names that sound alike share a consonant skeleton. pipeline/search_index.py writes the index
// (web/search/~<first 3 letters of the skeleton>.json) and must make the same skeletons: Bangalore and Bengaluru are "bnglr".
function skeleton(s) {
  s = norm(s).replace(/ph/g, 'f').replace(/w/g, 'v').replace(/q/g, 'k').replace(/z/g, 'j')
    .replace(/([bcdfgjklmnpqrstvx])h+/g, '$1').replace(/(.)\1+/gu, '$1');
  const first = s ? String.fromCodePoint(s.codePointAt(0)) : '';
  return first + s.slice(first.length).replace(/[aeiouy]/g, '');
}
const LATIN = /^[\p{Script=Latin}\p{Nd}]/u;
const shardKey = n => [...n].slice(0, LATIN.test(n) ? 3 : 2).join('');   // n: a norm()ed name. Other scripts: 2 letters (as shard_key() in pipeline/*.py)
const head3 = s => [...s].slice(0, 3).join('');   // a shard key: the first 3 characters (as pipeline/*.py slice them)
const sounds = new Map();
function soundShard(key) {   // a missing file (no names with that start) is remembered as empty; a failed fetch is tried again
  if (!sounds.has(key)) sounds.set(key, fetch(`search/${encodeURIComponent('~' + key)}.json?v=${SV}`)
    .then(r => (r.ok ? readJSON(r) : r.status === 404 ? {} : Promise.reject(new Error(r.status)))).catch(() => { sounds.delete(key); return {}; }));
  return sounds.get(key);
}
// other ways to write the beginning of a name: "saint basil's" for St. Basil's Cathedral, "mt everest", "the little mermaid"
const WAYS = [[/^(?:st\.?|saint)\s+(?=\S)/i, ['st ', 'saint ']], [/^mt\.?\s+(?=\S)/i, ['mount ']], [/^ft\.?\s+(?=\S)/i, ['fort ']], [/^the\s+(?=\S)/i, ['']]];
const otherWays = s => WAYS.flatMap(([from, to]) => (from.test(s) ? to.map(x => norm(s.replace(from, x))) : [])).filter(n => [...n].length >= 3 && n !== norm(s));
// How different two spellings are: the letters to change, as a part of the longer one. With `head`, a is compared with the beginning of b only.
function unlike(a, b, head) {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let was = row[0]; row[0] = i;
    for (let j = 1; j <= b.length; j++) { const up = row[j]; row[j] = Math.min(up + 1, row[j - 1] + 1, was + (a[i - 1] === b[j - 1] ? 0 : 1)); was = up; }
  }
  return (head ? Math.min(...row) : row[b.length]) / Math.max(1, a.length, head ? 0 : b.length);
}
async function soundAlike(q, filters, seen) {   // rows whose names sound like q: _sound 1 = the whole name, 2 = its start
  const sk = skeleton(q), n = [...sk].length;
  if (n < 3 || !LATIN.test(norm(q)) || [...norm(q)].length < 4 || /\d/.test(q)) return [];   // like the index: no short names, no codes
  const want = [];
  for (const [key, list] of Object.entries(await soundShard(head3(sk)))) {   // a whole name that sounds the same counts only
    for (const [s, i] of list) if (s.startsWith(sk)) want.push({ key, i, how: s === sk && n >= 4 ? 1 : 2, len: s.length });   // for 4+ letters: Hebbal ≠ Hubli
  }
  want.sort((a, b) => a.how - b.how || a.len - b.len);
  const top = want.slice(0, 80);
  const got = Object.fromEntries(await Promise.all([...new Set(top.map(w => w.key))].slice(0, 8).map(async k => [k, await shard(k)])));
  const out = [];
  for (const w of top) {
    const r = got[w.key]?.[w.i], id = r && `${r.l}:${r.f}:${r.v ?? ''}`;
    if (!r || !BY[r.l] || seen.has(id)) continue;
    if (filters.length) { r._p ||= norm(r.p); if (!filters.every(f => r._p.includes(f))) continue; }
    seen.add(id);
    out.push({ ...r, _sound: w.how });
  }
  return out;
}
// The map knows the areas of a code's first part only: "SW1A 1AA" and "SW1A" lie in SW1, "K1P 1J1" in K1P, "1012 AB" in 1012, "90210-1234" in 90210
const codeArea = t => (/^([a-z]{1,2}\d{1,2})(?:[a-z]?\s*\d[a-z]{2}|[a-z])$/i.exec(t) || /^([a-z]\d[a-z])\s*\d[a-z]\d$/i.exec(t) || /^(\d{4})\s*[a-z]{2}$/i.exec(t) || /^(\d{5})-\d{4}$/.exec(t))?.[1];
async function search(text) {
  const spot = await codeSearch(text);
  if (spot) return [{ spot, l: '_spot', n: spot.code, p: `${spot.kind} · ${spot.lat.toFixed(5)}, ${spot.lng.toFixed(5)}` }];
  const [first, ...rest] = text.split(',');
  const nq = norm(first), filters = rest.map(norm).filter(Boolean);
  if ([...nq].length < (LATIN.test(nq) ? 3 : 2) && !/^[a-z]\d$/.test(nq)) return null;   // M1, N1: postcode districts
  const sk = skeleton(first);
  if ([...sk].length >= 3 && LATIN.test(nq) && !/\d/.test(first)) soundShard(head3(sk));   // start loading the sound-alike index alongside
  const asked = [nq, ...otherWays(first)], exact = r => asked.includes(r._n);
  const rows = (await Promise.all([...new Set(asked.map(shardKey))].map(shard))).flat();
  const order = Object.fromEntries([...LAYERS.map((l, i) => [l.id, i]), ...PLACES.map(l => [l.id, LAYERS.length])]);   // places: one group
  const ctr = viewCenter(), k = Math.cos(ctr.lat * Math.PI / 180);
  const far = r => {   // squared distance (degrees) from the middle of the map
    const c = r.c || (r.b && [(r.b[0] + r.b[2]) / 2, (r.b[1] + r.b[3]) / 2]);
    return c ? ((((c[0] - ctr.lng + 540) % 360) - 180) * k) ** 2 + (c[1] - ctr.lat) ** 2 : 1e9;
  };
  const out = [], seen = new Set();
  for (const r of rows) {
    if (!BY[r.l]) continue;
    r._n ||= norm(r.n);
    if (!asked.some(n => r._n.startsWith(n))) continue;
    if (filters.length) { r._p ||= norm(r.p); if (!filters.every(f => r._p.includes(f))) continue; }
    out.push(r); seen.add(`${r.l}:${r.f}:${r.v ?? ''}`);
  }
  const part = !out.length && codeArea(text.trim());
  if (part) out.push(...(await shard(shardKey(norm(part)))).filter(r => r.l === 'zip' && BY.zip && norm(r.n) === norm(part)));
  // Ranking: how well the name matches plus how big the place is, so a district that sounds like the query (Tumkur:
  // Tumakuru) comes before a village that matches it exactly, and a code typed exactly (BLR, SBC) comes first.
  //   match: exact 0; starts with the query, or the whole name sounds the same 1.5; starts the way the query sounds, or another name of a city sounds the same 3
  //   level: district or bigger 0, taluk 1, other areas (constituencies, PIN areas, police limits, wards) 2, village, neighbourhood or place 3.5
  // For a station or airport, an exact alternate name counts as exact only if it is a code: an old name or a keyword such
  // as the city it serves ("Bengaluru" for HAL Airport) must not push the districts down.
  // An exact other name of a landmark (Mont-Saint-Michel) counts for nearly as much as its name. A name that only shares the consonants
  // with the query (Sagar for Sigiriya: more than half of the letters differ) comes after those that were typed.
  for (const r of await soundAlike(first, filters, seen).catch(() => [])) out.push({ ...r, _off: unlike(nq, norm(r.n), r._sound === 2) > 0.5 ? 2.5 : 0 });
  const place = r => BY[r.l]?.kind === 'place', code = r => r.d && place(r) && /^[A-Z0-9]{2,5}$/.test(r.n);
  const SPOTS = [0.4, 1.2, 2.4, 3.5];   // capitals and cities of a million, known widely, known in the region, the rest
  const LEVEL = { country: 0, state: 0, district: 0, taluk: 1, panchayat: 3.5, village: 3.5, hood: 3.5 };
  const level = r => (r.l === 'spot' || r.l === 'town' ? SPOTS[r.i] ?? 3.5 : place(r) ? 3.5 : r.l === 'district' && r.i ? 2.5 : LEVEL[r.l] ?? 2);   // districts outside India (i: 1): 48,000 of them must not bury India's places
  // other scripts: norm() drops vowel signs, so मूल and माली look the same; the name spelt as typed comes first
  const typed = first.trim().normalize('NFC'), vowels = r => (LATIN.test(nq) || r.n.normalize('NFC').startsWith(typed) ? 0 : 1);
  const match = r => (r._sound ? (r._sound === 1 && !(r.d && !r.a && ['spot', 'town'].includes(r.l)) ? 1.5 : 3) + r._off : !exact(r) ? 1.5 : r.d && place(r) && !code(r) ? (r.l === 'spot' && r.k !== 'city' ? 0.8 : 1.5) : 0);
  const score = r => (r.l === 'country' && !r._sound && exact(r) ? -2 : !r._sound && r._n === nq && code(r) ? -1 : match(r) + level(r) + 4 * vowels(r));
  out.sort((a, b) => score(a) - score(b) || !!a._sound - !!b._sound || order[a.l] - order[b.l] || (a.i ?? 0) - (b.i ?? 0)
    || a.n.length - b.n.length || far(a) - far(b) || a.n.localeCompare(b.n));
  // sound-alikes help when the name was not found; when it was, a few are enough
  const hit = out.some(r => !r._sound && exact(r) && level(r) < 2), typedN = out.filter(r => !r._sound).length;
  let left = hit ? 3 : typedN >= 8 ? 6 : 40;
  const res = oncePerPlace(out).filter(r => !r._sound || (!(hit && (r._sound === 2 || r._off)) && left-- > 0)).filter(fewOfMany(nq)).slice(0, 40);   // Karnataka was found: no Korint Kanalı
  if (map && map.getZoom() >= 12 && [...nq].length >= 3 && !/^\d+$/.test(nq)) {   // shops, hotels, bus stops around the middle of the map: after the best few
    const near = await nearNamed(nq).catch(() => []);
    res.splice(typedN < 5 ? typedN : 3, 0, ...near.slice(0, typedN < 5 ? 8 : 4));
  }
  return res;
}
function fewOfMany(nq) {   // Bangkok has 33 constituencies, Paris 18: three of such a row are enough until a number is typed. India's have names, with the number in brackets
  const seen = {};
  return r => {
    const stem = r.n.replace(/\d+(st|nd|rd|th|re|e)?\b|\b[IVX]+$/g, '#'), k = `${r.l}:${r.p}:${stem}`;
    if (!['pc', 'ac', 'ward'].includes(r.l) || /\d/.test(nq) || stem === r.n || /\)$/.test(r.n)) return true;
    return (seen[k] = (seen[k] || 0) + 1) <= 3;
  };
}
function oncePerPlace(rows) {   // Berlin is a state, a district and a town with the same border: the best of them is enough. So is one of the names of a place
  const seen = new Map(), ids = new Set();
  return rows.filter(r => {
    const id = `${r.l}:${r.f}:${r.v ?? ''}`;
    if (ids.has(id)) return false;
    ids.add(id);
    if (!r.b || !['country', 'state', 'district', 'town', 'taluk'].includes(r.l)) return true;
    const k = norm(r.d || r.n), area = b => Math.max(1e-9, (b[2] - b[0]) * (b[3] - b[1])), same = (a, b) => {
      const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
      return w > 0 && h > 0 && (w * h) / Math.max(area(a), area(b)) > 0.7;
    };
    const had = seen.get(k) || seen.set(k, []).get(k);
    if (had.some(x => x.l !== r.l && same(x.b, r.b))) return false;
    had.push(r); return true;
  });
}
/* Streets and addresses anywhere in the world. Photon (komoot) and OpenStreetMap's Nominatim are free services for fair use: they are asked
   once, when the person presses the row for it or Enter finds nothing here, never while typing, and a second apart. */
const addr = { last: 0, kept: new Map() };
const NUMBER_LAST = new Set('DE AT CH NL BE DK NO SE FI IS IT ES PT PL CZ SK HU RO BG GR TR HR SI RS RU UA BR AR MX CL CO PE'.split(' '));   // Hauptstraße 5, but 5 High Street
const streetLine = (street, no, cc) => (!street || !no ? street || '' : NUMBER_LAST.has(cc) ? `${street} ${no}` : `${no} ${street}`);
async function onIndia(ll) {   // the map's own border decides, as for a tap
  const key = BY.country?.keys[0], t = key && MVT.tileAt(ll.lng, ll.lat, (await head(key)).maxZoom), r = key && await PM[key].getZxy(t.z, t.x, t.y);
  return !!r?.data && MVT.hits(r.data, 'country', t)[0]?.props.iso2 === 'IN';
}
function findAddress(text) {   // rows like those of search(), null when neither service answers; the same question is asked once
  const q = text.trim().slice(0, 200), c = viewCenter(), close = map && map.getZoom() >= 5 ? c : null, key = `${q}|${close ? `${c.lat.toFixed(0)},${c.lng.toFixed(0)}` : ''}`;
  if (!addr.kept.has(key)) {
    addr.kept.set(key, askAddress(q, close).catch(() => null).then(rows => { if (!rows) addr.kept.delete(key); return rows; }));
    if (addr.kept.size > 30) addr.kept.delete(addr.kept.keys().next().value);
  }
  return addr.kept.get(key);
}
async function inTurn(url, args) {   // Photon and Nominatim: one request after the other, 1.1 s apart
  const at = addr.last = Math.max(Date.now(), addr.last + 1100);   // its turn, taken before the wait
  await new Promise(r => setTimeout(r, at - Date.now()));
  const stop = new AbortController(), late = setTimeout(() => stop.abort(), 12000);
  try {
    const r = await fetch(`${url}?${new URLSearchParams(args)}`, { signal: stop.signal });
    if (!r.ok) throw new Error(`${r.status} ${url}`);
    return await r.json();
  } finally { clearTimeout(late); }
}
const NOMINATIM = 'https://nominatim.openstreetmap.org/';
async function askAddress(q, close) {
  let found = null;
  try {
    found = (await inTurn('https://photon.komoot.io/api/', { q, limit: '10', lang: 'en', ...(close ? { lat: close.lat.toFixed(1), lon: close.lng.toFixed(1) } : {}) })).features.map(f => {
      const p = f.properties, line = streetLine(p.street, p.housenumber, p.countrycode), what = p.osm_key === 'highway' ? 'street' : p.housenumber && !p.name ? 'address' : p.osm_value;
      return { name: p.name || line || p.postcode, near: [p.name ? line : '', p.locality || p.district, [p.city || p.county, p.postcode].filter(Boolean).join(' ')], far: [p.state, p.country], cc: p.countrycode, what, ll: { lng: +f.geometry.coordinates[0], lat: +f.geometry.coordinates[1] } };
    });
  } catch (e) { console.warn('photon', e); }
  if (!found) try {
    found = (await inTurn(`${NOMINATIM}search`, { q, format: 'jsonv2', addressdetails: '1', limit: '10', 'accept-language': 'en' })).map(x => {
      const a = x.address || {}, cc = (a.country_code || '').toUpperCase(), line = streetLine(a.road, a.house_number, cc), what = x.category === 'highway' ? 'street' : a.house_number && !x.name ? 'address' : x.type;
      return { name: x.name || line || String(x.display_name || '').split(',')[0], near: [x.name && x.name !== a.road ? line : '', a.suburb || a.neighbourhood, [a.city || a.town || a.village || a.county, a.postcode].filter(Boolean).join(' ')], far: [a.state, a.country], cc, what, ll: { lng: +x.lon, lat: +x.lat } };
    });
  } catch (e) { console.warn('nominatim', e); }
  if (!found) return null;
  const rows = [], had = new Set();
  for (const x of found) {
    if (!x.name || !Number.isFinite(x.ll.lng) || !Number.isFinite(x.ll.lat)) continue;
    const far = ['PK', 'CN'].includes(x.cc) && await onIndia(x.ll).catch(() => false) ? ['India'] : x.far;   // India's outline follows the Survey of India here too
    const p = [...new Set([...x.near, ...far].map(s => String(s || '').trim()).filter(s => s && norm(s) !== norm(x.name)))].join(', '), id = `${norm(x.name)}|${norm(p)}`;
    if (had.has(id)) continue;   // the pieces of one street
    had.add(id);
    rows.push({ l: '_osm', addr: true, n: x.name, p, c: [x.ll.lng, x.ll.lat], poi: { layer: 'osm', fid: 0, props: { name: x.name, class: String(x.what || 'place') }, ll: x.ll } });
  }
  return rows;
}
/* Opening hours, phone, website … of a named shop, hotel or sight: what OpenStreetMap knows (web/tags.js puts it into words), by way of
   Nominatim. Asked only when the button is pressed: its rules. */
const BARE = /^(address|street|house|residential|building|yes|bus|bus_stop|gate|entrance|waste_basket|drinking_water|peak|volcano|saddle|water|city|town|village|hamlet|suburb|neighbourhood|quarter|locality|borough|isolated_dwelling|farm|administrative|postcode|region|river|canal|island|pass|glacier|lake|square|bridge|canyon|primary|secondary|tertiary|trunk|motorway|unclassified|living_street|pedestrian|footway|track|path)$/;
const hasMore = p => !!window.TAGS && !!p?.props.name && ['osm', 'spot', 'wiki'].includes(p.layer) && ![p.props.class, p.props.subclass, p.layer === 'spot' && p.props.k].some(x => x && BARE.test(x));
const MORE_BTN = '<button class="press" data-act="more">Opening hours, phone and website</button>';
/* The very place, never another one of its name or beside it: the same Wikidata number where both have one; otherwise the same name (in any
   language), the same kind, and the nearest within 100 m for a shop and 300 m for a sight, or the spot lies inside it. */
const GENERIC = /^(shop|office|place|attraction|information|sport|sports_centre|pitch|lodging|railway|music|art_gallery|town_hall|hindu|muslim|christian|buddhist|sikh|jain|jewish|taoist|shinto|bahai)$/;   // the street map's own word for many kinds
const A_SIGHT = x => (/^(tourism|historic|leisure|natural|man_made|building|waterway)$/.test(x.category) && !/^(hotel|hostel|guest_house|motel|apartment|information|picnic_site)$/.test(x.type))
  || /^(place_of_worship|theatre|cinema|arts_centre|library|university|college|marketplace|planetarium|monastery|public_bath|boat_rental|conference_centre|events_venue|mall|department_store|fountain|clock)$/.test(x.type);
async function findMore({ layer, props }, ll) {   // as Nominatim gives it, null if it isn't there
  const args = { format: 'jsonv2', extratags: '1', namedetails: '1', addressdetails: '1', 'accept-language': 'en' }, mine = [props.name, props.en].map(n => norm(n)).filter(Boolean);
  const q = window.ABOUT?.qid(props.q || props.wd), word = props.subclass || props.class || '', shop = layer === 'osm';
  const far = x => { const [s, n, w, e] = (x.boundingbox || []).map(Number); return ll.lat >= s && ll.lat <= n && ll.lng >= w && ll.lng <= e ? 0 : distKm(ll, { lat: +x.lat, lng: +x.lon }) * 1000; };
  const it = x => {
    const wd = x?.extratags?.wikidata;
    if (!x?.osm_id || (q && wd)) return !!x?.osm_id && wd.split(';').includes(q);
    return [x.name, ...Object.values(x.namedetails || {})].some(n => mine.includes(norm(n))) && far(x) <= (shop ? 100 : 300) && (shop ? !word || GENERIC.test(word) || x.type === word || x.type === 'place_of_worship' : props.k === 'embassy' ? x.type === 'diplomatic' : A_SIGHT(x));
  };
  if (shop) { const x = await inTurn(`${NOMINATIM}reverse`, { ...args, lat: ll.lat.toFixed(6), lon: ll.lng.toFixed(6), zoom: '18', layer: 'poi' }); if (it(x)) return x; }
  const d = shop ? 0.002 : 0.02, list = await inTurn(`${NOMINATIM}search`, { ...args, q: props.en || props.name, limit: '10', bounded: '1', viewbox: [ll.lng - d, ll.lat + d, ll.lng + d, ll.lat - d].map(v => v.toFixed(5)).join() });
  return list.filter(it).sort((a, b) => far(a) - far(b) || Object.keys(b.extratags || {}).length - Object.keys(a.extratags || {}).length)[0] || null;
}
async function fillMore(my) {
  const h = here, box = () => (my === sheetSeq && here === h ? $('#moreBox') : null);
  if (!h?.poi || !box()) return;
  box().innerHTML = '<div class="hold">Asking OpenStreetMap…</div>';
  const x = await findMore(h.poi, h.poi.ll || h.ll).catch(e => { console.warn('more', e); return undefined; }), a = x?.address || {}, add = `https://www.openstreetmap.org/note/new#map=18/${h.ll.lat.toFixed(5)}/${h.ll.lng.toFixed(5)}`;
  const line = [streetLine(a.road || a.pedestrian, a.house_number, (a.country_code || '').toUpperCase()), a.suburb || a.neighbourhood, [a.city || a.town || a.village, a.postcode].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const zone = h.now?.zone, free = x && zone ? (await daily('holidays'))?.[(a.country_code || '').toUpperCase()] : null, today = zone && new Intl.DateTimeFormat('en-CA', { timeZone: zone }).format(new Date());   // 2027-01-26
  const rows = x ? TAGS.rows(x.extratags || {}, line, zone, free ? free.find(([day]) => day === today)?.[1] || '' : undefined) : [], known = rows.some(r => r.k !== 'Address');
  if (x !== undefined) h.more = `${rows.length ? `<div class="rows facts">${rows.map(factRow).join('')}</div>` : ''}
    <p class="note">${known ? `${norm(x.name) === norm(h.title) ? '' : `Written down as “${esc(x.name)}”. `}From OpenStreetMap, by volunteers: call before you go. ${out(`https://www.openstreetmap.org/${encodeURIComponent(x.osm_type)}/${+x.osm_id}`, 'See or correct it')}` : `OpenStreetMap has no opening hours or phone number of this place yet. ${out(add, 'Add them')}`}</p>`;
  const b = box();
  if (b) b.innerHTML = h.more || `<p class="note">${navigator.onLine === false ? 'This needs a connection.' : 'OpenStreetMap’s service does not answer. Try again in a minute.'}</p>${MORE_BTN}`;
}
const addrRow = text => ({ go: 'addr', n: 'Search streets and addresses', p: `“${text.trim().slice(0, 60)}” anywhere in the world`, text });
const addrNone = res => `<li class="empty">${res ? 'No street or address found. Add the town or the country, or try another spelling.' : navigator.onLine === false ? 'Streets and addresses need a connection.' : 'The address search does not answer. Try again in a minute.'}</li>`;
const ADDR_FROM = '<li class="empty from">Streets and addresses: © OpenStreetMap contributors</li>';
const kindOf = r => (r.l === 'town' && r.i <= 1 ? 'City' : called(r.l, r.v));   // i: 0 = a million people, 1 = 100,000
const tagOf = r => (r.l === 'spot' ? { label: KIND[r.k]?.[0] || 'Place', color: KIND[r.k]?.[3] || '#334155' } : r.l === '_osm' ? { label: osmKind(r.poi.props), color: OSM.color } : BY[r.l] ? { label: kindOf(r), color: BY[r.l].color } : SPOT);
function nameIn(r, typed) {   // another name of a place with its own in brackets; "Sea of Japan", not "Japanse Zee (Sea of Japan)", if its own has the typed words too
  const q = norm(String(typed || '').split(',')[0]), w = (r.d || '').split(/[^\p{L}\p{N}'’]+/u);
  return !r.d ? r.n : q && w.some((_, i) => norm(w.slice(i).join('')).startsWith(q)) ? r.d : `${r.n} (${r.d})`;
}
function setupSearch() {
  const input = $('#q'), ul = $('#results');
  let list = [], cur = -1, timer, seq = 0;
  const cancel = () => { clearTimeout(timer); seq++; };
  const line = (r, i) => {
    if (r.go) return `<li role="option" class="more" data-i="${i}" aria-selected="${i === cur}">${ICON.near}<span>${esc(r.n)}<small>${esc(r.p)}</small></span></li>`;
    const L = tagOf(r);
    return `<li role="option" data-i="${i}" aria-selected="${i === cur}">${esc(nameIn(r, input.value))}<span class="tag" style="background:${L.color}">${esc(L.label)}</span><small>${esc(r.p)}</small></li>`;
  };
  const render = () => {
    if (!list.some(r => !r.go)) { ul.innerHTML = `<li class="empty">No matches. Try another spelling, or add a district after a comma: “Hosur, Krishnagiri”.${map && map.getZoom() < 12 ? ' For a shop, hotel or bus stop, zoom in to its town first, or use Nearby.' : ''}</li>${list.map(line).join('')}`; ul.hidden = false; return; }
    ul.innerHTML = list.map(line).join('') + (list.some(r => r.addr) ? ADDR_FROM : '');
    ul.hidden = false;
  };
  const more = (res, text) => (text.trim().length >= 3 && navigator.onLine !== false ? [...res, addrRow(text)] : res);
  const streets = async text => {   // ask the address services and show what they find
    cancel();
    const my = seq;
    list = []; cur = -1; ul.innerHTML = '<li class="empty">Searching streets and addresses…</li>'; ul.hidden = false;
    const res = await findAddress(text);
    if (my !== seq || ul.hidden) return;   // typed on, or went on with the map meanwhile
    list = res || [];
    if (list.length) render(); else ul.innerHTML = addrNone(res);
  };
  const pick = r => {
    if (r.go) return streets(r.text);
    cancel();
    ul.hidden = true; input.blur();
    input.value = r.d || r.n;
    $('#clearQ').hidden = false;
    if (r.spot) {   // a typed location: go there and show what's there
      const ll = { lng: r.spot.lng, lat: r.spot.lat };
      if (map) { const pad = fitPad(); map.flyTo({ center: ll, zoom: Math.max(map.getZoom(), 15), offset: [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2], duration: 1200 }); }
      return showHere(ll, { keepView: true });
    }
    if (r.poi) { map?.flyTo({ center: r.c, zoom: Math.max(map.getZoom(), 16) }); return showHere(r.poi.ll, { poi: r.poi, keepView: true }); }
    if (BY[r.l]?.kind !== 'place' && !visible.has(r.l)) setVisible(r.l, true);
    if (BY[r.l]?.kind === 'place') openPlace(r.l, r.f, { lng: r.c[0], lat: r.c[1] }, { row: r });
    else openFeature(r.l, r.f, r);
  };
  input.addEventListener('input', () => {
    $('#clearQ').hidden = !input.value;
    cancel();
    const my = seq;
    timer = setTimeout(async () => {
      const slow = setTimeout(() => { if (my === seq && [...norm(input.value)].length > 2) { ul.innerHTML = '<li class="empty">Searching…</li>'; ul.hidden = false; } }, 350);
      const res = await search(input.value).catch(e => { console.warn('search', e); return null; }).finally(() => clearTimeout(slow));
      if (my !== seq) return;
      if (res === null) { list = []; ul.hidden = true; return; }
      list = more(res, input.value); cur = -1; render();
    }, 160);
  });
  input.addEventListener('keydown', e => {
    if (e.key === 'Escape') { cancel(); ul.hidden = true; }   // also while streets and addresses are being asked for
    if (ul.hidden || !list.length) return;
    if (e.key === 'ArrowDown') { cur = Math.min(cur + 1, list.length - 1); render(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { cur = Math.max(cur - 1, 0); render(); e.preventDefault(); }
  });
  $('#searchbox').addEventListener('submit', async e => {
    e.preventDefault();
    if (!ul.hidden && cur >= 0 && list[cur]) return pick(list[cur]);
    cancel();
    const my = seq, res = await search(input.value);
    if (my !== seq) return;
    if (res && res.length) pick(res[0]);
    else if (input.value.trim().length >= 3) streets(input.value);   // nothing here by that name: a street or an address
  });
  ul.addEventListener('click', e => { const li = e.target.closest('li[data-i]'); if (li) pick(list[+li.dataset.i]); });
  $('#clearQ').onclick = () => { cancel(); list = []; input.value = ''; $('#clearQ').hidden = true; ul.hidden = true; input.focus(); };
}

/* ------------------------------------------------------------------ get help: where am I, and whom to call */
// SOS must work while the app is still loading, offline (the service worker keeps this file and the numbers) and on a
// slow network: the call buttons show at once, and the location fills in as the GPS fix and the lookups arrive.
let emergency = null;   // Promise<{numbers, labels}>: Google libphonenumber's emergency numbers, made at deploy time
function emergencyNumbers() {
  return emergency ||= getJSON('emergency.json').then(j => ({ numbers: j.numbers || {}, labels: j.labels || {} }))
    .catch(() => { emergency = null; return { numbers: {}, labels: {} }; });
}
const within = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(null), ms))]);   // null if it takes longer
const isIndia = hits => hits?.country?.props.iso2 === 'IN' || (!hits?.country && hits?.sea?.props.country === 'India');
function helpMessage(ll, acc, hits, env) {   // plain characters only, so an SMS stays in the cheap 160-character encoding
  const c = window.GEO ? GEO.codes(ll.lat, ll.lng) : { dec: `${ll.lat.toFixed(5)}, ${ll.lng.toFixed(5)}` };
  const place = LEVELS.map(id => hits[id]?.props.name).filter(Boolean).join(', ');
  const at = `${ll.lat.toFixed(5)},${ll.lng.toFixed(5)}`;
  return ['I need help. I am here:', `${c.dec} (accuracy about ${Math.round(acc)} m)`, c.plus && `Plus Code: ${c.plus}`,
    isIndia(hits) && c.digipin && `DIGIPIN: ${c.digipin}`, place && `Place: ${place}`,
    hits.police && `${rowName('police', hits.police.props)}: ${hits.police.props.name}`,
    env?.parks?.length && `Inside: ${env.parks.map(p => p.name || parkKind(p.cls)).join(', ')}`,
    `Map: ${location.origin}${location.pathname}#map=16/${at.replace(',', '/')}&at=${at}`].filter(Boolean).join('\n');
}
let help = null, helpWatch = null, helpText = '';   // the open SOS sheet's state
function stopWatch() {
  if (helpWatch != null) navigator.geolocation.clearWatch(helpWatch);
  helpWatch = null;
}
function stopHelp() { stopWatch(); help = null; }
function setPart(id, html) {   // replace a part of the SOS sheet only when it changed, so a button never moves under a finger
  const el = $('#' + id);
  if (el && el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
}
function renderHelp() {
  if (!help || help.my !== sheetSeq) return;
  const { fix, err, hits, env, em } = help;
  const country = hits ? (hits.country ? { iso2: hits.country.props.iso2, name: hits.country.props.name } : null) : help.last;
  const list = (country && em?.numbers[country.iso2]) || [], labels = (country && em?.labels[country.iso2]) || {};
  setPart('sosWhere', list.length ? `Emergency numbers in ${esc(country.name)}${hits ? '' : ' (your last known location)'}`
    : em ? 'Emergency number: 112 works on mobile networks in many countries' : 'Loading the local emergency numbers…');
  setPart('sosCalls', (list.length ? list.slice(0, 5) : ['112']).map((n, i) => `<a class="call${i ? '' : ' main'}" href="tel:${esc(n)}">
    ${i ? '' : ICON.phone}<span>${i ? esc(n) : `Call ${esc(n)}`}${labels[n] ? `<small>${esc(labels[n])}</small>` : ''}</span></a>`).join(''));
  if (help.home) setPart('sosHome', `<div class="sos-home"><span>${esc(demonym(help.home.of))} embassy or consulate nearest to you<small>${esc([help.home.name, help.home.town].filter(Boolean).join(', '))}, ${fmtDist(help.home.km * 1000)} away</small></span><a class="call" href="tel:${esc(digits(help.home.tel))}">${ICON.phone}<span>${esc(help.home.tel)}</span></a></div>`);
  if (!fix) {
    setPart('sosLoc', err === 'denied'
      ? '<div class="warn"><b>Location access is off</b><small>Allow location for this site in your browser settings, then tap SOS again. You can still call.</small></div>'
      : err ? '<div class="warn"><b>No GPS fix yet</b><small>Move into the open if you can. This keeps trying while it is open.</small></div>'
      : '<div class="loading">Finding your location… allow location access if your phone asks.</div>');
    return;
  }
  const ll = { lng: fix.coords.longitude, lat: fix.coords.latitude };
  helpText = helpMessage(ll, fix.coords.accuracy, hits || {}, env);
  const placeNote = hits ? '' : help.slow ? ' · place not found yet (slow connection)' : ' · looking up the place…';
  setPart('sosLoc', `<h3 class="sh-h">Your location <span>accuracy about ${Math.round(fix.coords.accuracy)} m${placeNote}</span></h3>
    <pre class="msg">${esc(helpText)}</pre>
    <div class="actions">
      <a class="primary" href="sms:?&body=${encodeURIComponent(helpText)}">${ICON.msg}Send by SMS</a>
      <a href="https://wa.me/?text=${encodeURIComponent(helpText)}" target="_blank" rel="noopener">${ICON.msg}WhatsApp</a>
      <button data-act="help-share">${ICON.share}Share</button>
      <button data-act="help-copy">${ICON.copy}Copy</button>
    </div>`);
}
function helpSheet() {
  if (measuring) setMeasure(false);
  if (dir.on) setDir(false);
  setPin(null);
  closePanel(); $('#results').hidden = true; select(null); stopHelp();
  const my = ++sheetSeq;
  help = { my, fix: null, err: null, hits: null, env: null, em: null, last: store.get('country', null) };
  openSheet(`<h2 class="sh-title">Get help</h2><div class="sh-sub" id="sosWhere"></div><div class="sos-calls" id="sosCalls"></div><div id="sosLoc"></div><div id="sosHome"></div>
    <div class="note">If you are lost, stay where you are and save battery: someone who stays put is found faster. A text message often gets through when a call can’t.</div>
    <div class="note">Numbers from Google’s libphonenumber data; check the local numbers when you travel.</div>`);
  renderHelp();
  emergencyNumbers().then(em => { if (help?.my === my) { help.em = em; renderHelp(); } });
  if (!navigator.geolocation) { help.err = 'unsupported'; return renderHelp(); }
  let looked = null, settle = null, lookups = 0;
  // no deadline before the first fix (the permission prompt may take a while); after it, 15 s to improve the accuracy
  setTimeout(() => { if (help?.my === my && !help.fix && !help.err) { help.err = 'slow'; renderHelp(); } }, 30000);
  const wid = helpWatch = navigator.geolocation.watchPosition(async p => {
    if (help?.my !== my) return navigator.geolocation.clearWatch(wid);   // a newer SOS sheet has its own watch
    if (sheetSeq !== my) return stopHelp();                              // this sheet was closed
    if (help.fix && p.coords.accuracy >= help.fix.coords.accuracy) return;
    help.fix = p; help.err = null;
    renderHelp();
    if (p.coords.accuracy <= 15) stopWatch();
    else settle ||= setTimeout(() => { if (help?.my === my) stopWatch(); }, 15000);
    if (map && !looked) map.flyTo({ center: [p.coords.longitude, p.coords.latitude], zoom: Math.max(map.getZoom(), 15), duration: 1000 });
    const ll = { lng: p.coords.longitude, lat: p.coords.latitude };
    if (looked && distKm(looked, ll) < 0.1) return;   // look the place up again only if the fix moved 100 m
    looked = ll;
    const n = ++lookups, current = () => help?.my === my && n === lookups;   // a slower, older lookup never overwrites a newer one
    setTimeout(() => { if (current() && !help.hits) { help.slow = true; renderHelp(); } }, 6000);
    const found = lookup(ll.lng, ll.lat).then(hits => {
      if (!current()) return null;
      help.hits = hits; help.slow = false;
      if (hits.country) store.set('country', { iso2: hits.country.props.iso2, name: hits.country.props.name });
      renderHelp();
      return hits;
    }).catch(() => null);
    surroundings(ll).then(env => { if (current() && env) { help.env = env; renderHelp(); } }).catch(() => {})
      .then(() => found).then(hits => hits && nearestMission(hits, ll)).then(m => { if (current() && m) { help.home = m; renderHelp(); } }).catch(() => {});   // after all that matters more
  }, e => {
    if (help?.my !== my) return navigator.geolocation.clearWatch(wid);
    if (sheetSeq !== my) return stopHelp();   // the sheet was closed: don't keep the GPS on
    if (e.code === 1) { stopWatch(); help.err = 'denied'; }
    else if (!help.fix) help.err = 'slow';   // timeouts: keep watching
    renderHelp();
  }, { enableHighAccuracy: true, maximumAge: 10000, timeout: 30000 });
}
async function shareText(text) {
  try { if (navigator.share) { await navigator.share({ text }); return; } } catch (e) { if (e.name === 'AbortError') return; }
  copyText(text, 'Copied your location');
}

/* ------------------------------------------------------------------ measure */
const R = 6371008.8, rad = d => d * Math.PI / 180;
function dist(a, b) {
  const dφ = rad(b[1] - a[1]), dλ = rad(b[0] - a[0]);
  const h = Math.sin(dφ / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dλ / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
function area(pts) {   // spherical polygon area (m²)
  let s = 0;
  for (let i = 0; i < pts.length; i++) { const a = pts[i], b = pts[(i + 1) % pts.length]; s += rad(b[0] - a[0]) * (2 + Math.sin(rad(a[1])) + Math.sin(rad(b[1]))); }
  return Math.abs(s * R * R / 2);
}
const fmtDist = m => (m < 1000 ? `${m.toFixed(0)} m` : `${(m / 1000).toFixed(m < 10000 ? 2 : 1)} km`);
function fmtArea(m2) {
  const acres = m2 / 4046.8564224;
  const big = m2 >= 1e6 ? `${(m2 / 1e6).toFixed(2)} km²` : `${(m2 / 1e4).toFixed(2)} ha`;
  const g = Math.round(acres * 40);
  const guntas = acres < 100 ? ` (${Math.floor(g / 40)} acres ${g % 40} guntas)` : '';
  return `${big} · ${acres.toFixed(2)} acres${guntas}`;
}
function addPoint(ll) { mPts.push([ll.lng, ll.lat]); drawMeasure(); }
function drawMeasure() {
  if (!map || !map.getSource('measure')) return;
  const dots = mRoute && mPts.length > 1 ? [mPts[0], mPts[mPts.length - 1]] : mPts;   // a route from a file: its two ends
  const f = dots.map(c => ({ type: 'Feature', geometry: { type: 'Point', coordinates: c } }));
  if (mPts.length > 1) f.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: mPts } });
  if (mPts.length > 2 && !mRoute) f.push({ type: 'Feature', geometry: { type: 'Polygon', coordinates: [[...mPts, mPts[0]]] } });
  map.getSource('measure').setData({ type: 'FeatureCollection', features: f });
  let d = 0; for (let i = 1; i < mPts.length; i++) d += dist(mPts[i - 1], mPts[i]);
  $('#mDist').textContent = fmtDist(d);
  $('#mArea').textContent = mPts.length > 2 && !mRoute ? `Area ${fmtArea(area(mPts))}` : '';
}
function setMeasure(on) {
  if (on && dir.on) setDir(false);
  measuring = on;
  $('#measureBar').hidden = !on;
  if (on) { closeSheet(); closePanel(); if (views.has('history')) setView('history', false); toast('Tap the map to measure, or open a GPX or KML route'); }
  else { mPts = []; mRoute = false; mName = null; drawMeasure(); }
  if (map) map.getCanvas().style.cursor = on ? 'crosshair' : '';
  syncUI();
}

/* ------------------------------------------------------------------ trek planner */
// A route is the measure tool's points (tapped on the map) or a GPX / KML / GeoJSON file. The sheet gives its length,
// climb, elevation profile and walking time, the borders it crosses, the protected areas it enters and road warnings near it.
let route = null;   // the route in the sheet: {my, pts, name, samples, total, hs, x, y, at, ptHs}
function sampleRoute(pts, max, minStep) {   // points every `step` metres along the route (at most ~max), with the distance to each
  let total = 0;
  for (let i = 1; i < pts.length; i++) total += dist(pts[i - 1], pts[i]);
  const step = Math.max(total / max, minStep), out = [{ c: pts[0], d: 0 }];
  let carried = 0, along = 0;
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i], seg = dist(a, b);
    let t = step - carried;
    while (t <= seg) {
      const k = t / seg;
      out.push({ c: [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k], d: along + t });
      t += step;
    }
    carried = seg - (t - step);
    along += seg;
  }
  if (out[out.length - 1].d < total - 1) out.push({ c: pts[pts.length - 1], d: total });
  return { samples: out, total };
}
function climbOf(hs) {   // climb and descent, ignoring wobbles under 5 m (elevation data noise)
  let up = 0, down = 0, ref = hs.find(Number.isFinite);
  for (const h of hs) {
    if (!Number.isFinite(h)) continue;
    if (h - ref >= 5) { up += h - ref; ref = h; } else if (ref - h >= 5) { down += ref - h; ref = h; }
  }
  return { up, down };
}
// Naismith's rule: 5 km an hour, plus an hour for every 600 m climbed
function walkTime(m, up) {
  const h = m / 5000 + up / 600, hh = Math.floor(h), mm = Math.round((h - hh) * 60 / 5) * 5;
  return mm === 60 ? `${hh + 1} h` : hh ? `${hh} h${mm ? ` ${mm} min` : ''}` : `${Math.max(mm, 5)} min`;
}
async function pool(items, n, fn) {   // fn over items, n at a time (OpenFreeMap asks apps for at most 4 parallel requests)
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(n, items.length) }, async () => { while (next < items.length) await fn(items[next++]); }));
}
async function lookupMany(pts) {   // lookup() on the levels (country … village) for many points, reading each tile once
  const out = pts.map(() => ({})), cache = new Map();
  await Promise.all(LAYERS.filter(L => LEVELS.includes(L.id)).flatMap(L => L.keys.map(async key => {
    try {
      const p = PM[key], h = await head(key);
      for (let i = 0; i < pts.length; i++) {
        const [lng, lat] = pts[i];
        if (out[i][L.id] || lng < h.minLon || lng > h.maxLon || lat < h.minLat || lat > h.maxLat) continue;
        const t = MVT.tileAt(lng, lat, h.maxZoom), k = `${key}/${t.z}/${t.x}/${t.y}`;
        if (!cache.has(k)) cache.set(k, p.getZxy(t.z, t.x, t.y).then(r => (r?.data ? MVT.decode(r.data, L.id, 3) : null), () => null));
        const D = await cache.get(k), f = D && MVT.hitsIn(D, t).sort((a, b) => (a.props.rank ?? 0) - (b.props.rank ?? 0))[0];   // towns nest: the smallest
        if (f) out[i][L.id] = f;
      }
    } catch (e) { console.warn('lookupMany', key, e); }
  })));
  return out;
}
async function alongRoute(samples, tight = 0) {   // tight: only what is within that many metres, for a route that follows the roads
  let checked = 0, rough = 0, read = 0, failed = 0;   // protected areas the route enters and road warnings near it (OpenFreeMap zoom 14)
  const tiles = new Map();
  for (const s of samples) {
    const t = MVT.tileAt(s.c[0], s.c[1], 14), k = `${t.x}/${t.y}`;
    if (!tiles.has(k)) tiles.set(k, []);
    tiles.get(k).push({ s, t });
  }
  let keys = [...tiles.keys()];
  const partial = keys.length > 40;   // a long route: an even spread of 40 tiles (each one is a download)
  if (partial) keys = Array.from({ length: 40 }, (_, j) => keys[Math.floor(j * keys.length / 40)]);
  const reach = tight || Math.min(150, (samples[1]?.d ?? 40) / 2 + 30), parks = new Map(), warns = [];
  await pool(keys, 4, async k => {
    const list = tiles.get(k), buf = await omtTile(14, list[0].t.x, list[0].t.y).catch(() => null);
    if (!buf) return void failed++;
    read++;
    if (!buf.length) return;
    const tileM = 40075016.686 * Math.cos(list[0].s.c[1] * Math.PI / 180) / 2 ** 14;
    const P = MVT.decode(buf, 'park', 3), W = MVT.decode(buf, 'transportation', 2, p => hazardOf(p)), U = MVT.decode(buf, 'transportation', 2, p => p.surface === 'unpaved' && p.class !== 'path'), near = reach / tileM * W.extent;
    for (const { s, t } of list) {
      for (const h of MVT.hitsIn(P, t)) {
        const name = h.props.name_en || h.props.name || h.props['name:latin'] || '', cls = String(h.props.class || ''), id = name || cls;
        if (!parks.has(id) || parks.get(id).d > s.d) parks.set(id, { name, cls, d: s.d });
      }
      checked++; if (MVT.linesNear(U, t, 15 / tileM * U.extent).length) rough++;
      for (const f of MVT.linesNear(W, t, near)) warns.push({ kind: hazardOf(f.props), d: s.d });
    }
  });
  const last = {}, hazards = warns.sort((a, b) => a.d - b.d).filter(w => {   // one warning per kind within 300 m of route
    if (w.d - (last[w.kind] ?? -1e9) < 300) return false;
    last[w.kind] = w.d; return true;
  });
  return { parks: [...parks.values()].sort((a, b) => a.d - b.d), hazards, partial: partial || failed > 0, unread: !read, rough: checked ? rough / checked : 0 };
}
const PW = 360, PH = 132, PP = { l: 44, r: 10, t: 10, b: 22 };   // profile drawing size and margins
function profileSVG(samples, hs) {
  const ok = hs.map((h, i) => [samples[i].d, h]).filter(([, h]) => Number.isFinite(h));
  if (ok.length < 2) return null;
  const lo = Math.min(...ok.map(p => p[1])), hi = Math.max(...ok.map(p => p[1]));
  const span = Math.max(hi - lo, 20), base = lo - (span - (hi - lo)) / 2, total = samples[samples.length - 1].d || 1;
  const x = d => PP.l + (PW - PP.l - PP.r) * d / total, y = h => PP.t + (PH - PP.t - PP.b) * (1 - (h - base) / span);
  const every = Math.ceil(ok.length / 400), top = ok.findIndex(p => p[1] === hi), low = ok.findIndex(p => p[1] === lo);   // ~400 points drawn
  const drawn = ok.filter((_, i) => i % every === 0 || i === ok.length - 1 || i === top || i === low);
  const line = drawn.map(([d, h], i) => `${i ? 'L' : 'M'}${x(d).toFixed(1)},${y(h).toFixed(1)}`).join('');
  const fill = `${line}L${x(ok[ok.length - 1][0]).toFixed(1)},${PH - PP.b}L${x(ok[0][0]).toFixed(1)},${PH - PP.b}Z`;
  const fmt = m => Math.round(m).toLocaleString(NUM);
  return { x, y, svg: `<svg class="profile" viewBox="0 0 ${PW} ${PH}" tabindex="0" role="img"
    aria-label="Elevation profile, ${fmt(lo)} to ${fmt(hi)} metres over ${fmtDist(total)}. Use the arrow keys to move along it.">
    <path d="${fill}" fill="rgba(146,64,14,.16)"/><path d="${line}" fill="none" stroke="#92400e" stroke-width="2" stroke-linejoin="round"/>
    <line class="axis" x1="${PP.l}" x2="${PW - PP.r}" y1="${PH - PP.b}" y2="${PH - PP.b}"/>
    <text x="${PP.l - 5}" y="${y(hi) + 4}" text-anchor="end">${fmt(hi)} m</text><text x="${PP.l - 5}" y="${y(lo) + 1}" text-anchor="end">${fmt(lo)} m</text>
    <text x="${PP.l}" y="${PH - 6}">0</text><text x="${PW - PP.r}" y="${PH - 6}" text-anchor="end">${fmtDist(total)}</text>
    <g class="cur" style="display:none"><line y1="${PP.t}" y2="${PH - PP.b}"/><circle r="4.5"/></g></svg>` };
}
function setRouteAt(c) {   // the point on the map that matches the place on the profile
  const s = map?.getSource('route-at');
  if (s) s.setData({ type: 'FeatureCollection', features: c ? [{ type: 'Feature', geometry: { type: 'Point', coordinates: c } }] : [] });
}
function routeCursor(i) {
  const s = route?.samples?.[i], svg = $('#sheet svg.profile');
  if (!s || !svg || !route.x) return;
  route.at = i;
  const h = route.hs[i], X = route.x(s.d).toFixed(1), g = svg.querySelector('.cur'), l = g.querySelector('line'), c = g.querySelector('circle');
  g.style.display = '';
  l.setAttribute('x1', X); l.setAttribute('x2', X);
  if (Number.isFinite(h)) { c.setAttribute('cx', X); c.setAttribute('cy', route.y(h).toFixed(1)); c.style.display = ''; } else c.style.display = 'none';
  const at = $('#profAt');
  if (at) at.textContent = `At ${fmtDist(s.d)}: ${Number.isFinite(h) ? `${Math.round(h).toLocaleString(NUM)} m above sea level` : 'height not available'}`;
  setRouteAt(s.c);
}
function scrubProfile(e) {   // tap or drag on the profile (or hover with a mouse)
  const svg = e.target.closest?.('svg.profile');
  if (!svg || !route?.x) return;
  const r = svg.getBoundingClientRect(), S = route.samples;
  const d = Math.max(0, Math.min(1, ((e.clientX - r.left) / r.width * PW - PP.l) / (PW - PP.l - PP.r))) * route.total;
  let i = 0;
  while (i < S.length - 1 && S[i + 1].d <= d) i++;
  if (i < S.length - 1 && S[i + 1].d - d < d - S[i].d) i++;
  routeCursor(i);
}

// GPX (tracks, then routes, then waypoints), KML (the longest line; Google Earth's gx:Track too) or GeoJSON (the longest line)
function parseTrack(text) {
  const ok = (lng, lat) => (Number.isFinite(lng) && Number.isFinite(lat) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? [lng, lat] : null);
  const longest = lines => lines.filter(l => l.length > 1).sort((a, b) => b.length - a.length)[0] || [];
  if (/^\s*[{[]/.test(text)) {
    let j; try { j = JSON.parse(text); } catch { return []; }
    const lines = [], walk = g => {
      if (!g || typeof g !== 'object') return;
      if (g.type === 'FeatureCollection') (g.features || []).forEach(walk);
      else if (g.type === 'Feature') walk(g.geometry);
      else if (g.type === 'GeometryCollection') (g.geometries || []).forEach(walk);
      else if (g.type === 'LineString') lines.push(g.coordinates);
      else if (g.type === 'MultiLineString') lines.push(...g.coordinates);
    };
    walk(j);
    return longest(lines.map(l => (l || []).map(c => ok(+c[0], +c[1])).filter(Boolean)));
  }
  const doc = new DOMParser().parseFromString(text, 'application/xml');
  if (doc.querySelector('parsererror')) return [];
  for (const tag of ['trkpt', 'rtept', 'wpt']) {
    const pts = [...doc.getElementsByTagNameNS('*', tag)].map(e => ok(+e.getAttribute('lon'), +e.getAttribute('lat'))).filter(Boolean);
    if (pts.length > 1) return pts;
  }
  const lines = [...doc.getElementsByTagNameNS('*', 'coordinates')].map(n => n.textContent.trim().split(/\s+/)
    .map(t => { const [a, b] = t.split(',').map(Number); return ok(a, b); }).filter(Boolean));
  lines.push([...doc.getElementsByTagNameNS('*', 'coord')].map(n => { const [a, b] = n.textContent.trim().split(/\s+/).map(Number); return ok(a, b); }).filter(Boolean));
  return longest(lines);
}
function simplify(pts, tolM = 2) {   // drop points within ~2 m of the line through their neighbours (Douglas-Peucker)
  if (pts.length <= 2) return pts;
  const keep = new Uint8Array(pts.length), stack = [[0, pts.length - 1]];
  keep[0] = keep[pts.length - 1] = 1;
  const off = (p, a, b) => {   // metres from p to segment ab (flat approximation, fine at this scale)
    const k = Math.cos(rad(p[1])) * 111320, m = 110540;
    const ax = (a[0] - p[0]) * k, ay = (a[1] - p[1]) * m, bx = (b[0] - p[0]) * k, by = (b[1] - p[1]) * m;
    const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy, t = l2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / l2)) : 0;
    return Math.hypot(ax + t * dx, ay + t * dy);
  };
  while (stack.length) {
    const [i, j] = stack.pop();
    let best = -1, at = -1;
    for (let k = i + 1; k < j; k++) { const d = off(pts[k], pts[i], pts[j]); if (d > best) { best = d; at = k; } }
    if (best > tolM) { keep[at] = 1; stack.push([i, at], [at, j]); }
  }
  return pts.filter((_, i) => keep[i]);
}
function gpxOf(pts, hs, name) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Everyplace Maps" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>${esc(name)}</name><trkseg>
${pts.map((c, i) => `<trkpt lat="${c[1].toFixed(6)}" lon="${c[0].toFixed(6)}">${Number.isFinite(hs?.[i]) ? `<ele>${hs[i].toFixed(1)}</ele>` : ''}</trkpt>`).join('\n')}
</trkseg></trk></gpx>`;
}
function kmlLine(pts, name) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>${esc(name)}</name>
<Style id="r"><LineStyle><color>ff0e4092</color><width>4</width></LineStyle></Style>
<Placemark><name>${esc(name)}</name><styleUrl>#r</styleUrl><LineString><tessellate>1</tessellate><coordinates>${pts.map(c => `${c[0]},${c[1]}`).join(' ')}</coordinates></LineString></Placemark>
</Document></kml>`;
}
function exportRoute(fmt) {
  if (!route) return;
  if (fmt === 'kml') return saveBlob(new Blob([kmlLine(route.pts, route.name)], { type: 'application/vnd.google-earth.kml+xml' }), `${fileSafe(route.name)}.kml`);
  saveBlob(new Blob([gpxOf(route.pts, route.ptHs, route.name)], { type: 'application/gpx+xml' }), `${fileSafe(route.name)}.gpx`);
}
const ALONG = { country: 'Countries', state: 'States / provinces', district: 'Districts', town: 'Towns', taluk: 'Taluks / tehsils', panchayat: 'Gram panchayats', village: 'Villages' };
async function routeSheet(pts, name = 'Your route') {
  if (pts.length < 2) return toast('Add at least two points, or open a GPX or KML file');
  const my = ++sheetSeq, fmt = m => Math.round(m).toLocaleString(NUM);
  closePanel(); select(null);
  const { samples, total } = sampleRoute(pts, 2000, 25);   // every 25 to 50 m (more on longer routes): climb and heights
  route = { my, pts: pts.slice(), name, samples, total, hs: [], x: null, y: null, at: null, ptHs: null };
  openSheet(`<h2 class="sh-title">${esc(name)}</h2><div class="sh-sub">${fmtDist(total)}</div><div class="loading" id="routeStatus">Working out heights along the route…</div>`);
  const hs = route.hs;
  for (let i = 0; i < samples.length; i++) {   // in order along the route, so each elevation tile is read once
    hs.push(await heightAt(samples[i].c[0], samples[i].c[1], true).catch(() => null));
    if (my !== sheetSeq) return;
    if (i % 100 === 99) { const st = $('#routeStatus'); if (st) st.textContent = `Working out heights along the route… ${Math.round(100 * i / samples.length)}%`; }
  }
  const known = hs.filter(Number.isFinite), { up, down } = climbOf(hs), prof = profileSVG(samples, hs);
  if (prof) { route.x = prof.x; route.y = prof.y; }
  openSheet(`${dir.on ? '<button class="back" data-act="dir-back">‹ Back to directions</button>' : ''}<h2 class="sh-title">${esc(name)}</h2>
    <div class="sh-sub">${fmtDist(total)}${known.length ? ` · ↑ ${fmt(up)} m climb · ↓ ${fmt(down)} m descent` : ''}</div>
    ${prof ? `${prof.svg}<div class="prof-at" id="profAt" aria-live="polite">Tap or drag on the profile to see that point on the map.</div>` : ''}
    <div class="rows">${known.length ? plainRow('#92400e', 'Highest point', `${fmt(Math.max(...known))} m`) + plainRow('#92400e', 'Lowest point', `${fmt(Math.min(...known))} m`) : ''}
      ${dir.on && dir.by !== 'foot' ? '' : plainRow('#0f766e', 'Walking time', `About ${walkTime(total, up)}`, 'Naismith’s rule: 5 km an hour, plus an hour for every 600 m climbed. Allow for breaks, terrain and weather.')}</div>
    ${known.length ? '' : '<div class="note">Heights are not available for this route.</div>'}
    <h3 class="sh-h">Along the way</h3><div class="rows" id="alongRows"><div class="loading">Finding the places this route passes through…</div></div>
    <div class="actions"><button data-act="route-gpx">${ICON.down}GPX</button><button data-act="route-kml">${ICON.down}KML (Google Earth)</button></div>
    <div class="note">Heights from 30 m elevation data. Check trail conditions, permits and the weather with local authorities before you go.</div>`);
  // heights at the route's own points, for the GPX file (in the background; a long track gets none)
  if (route.pts.length <= 3000) (async () => {
    const out = [];
    for (const c of route.pts) { out.push(await heightAt(c[0], c[1], true).catch(() => null)); if (route?.my !== my || sheetSeq !== my) return; }
    route.ptHs = out;
  })();
  const borders = sampleRoute(pts, 600, 100);   // borders every 100 m (further apart on routes over 60 km)
  const [hits, env] = await Promise.all([lookupMany(borders.samples.map(s => s.c)).catch(() => null), alongRoute(samples).catch(() => null)]);
  if (my !== sheetSeq) return;
  const rows = [];
  if (hits) {
    for (const id of [...LEVELS].reverse()) {
      const names = [];
      for (const h of hits) { const n = h[id]?.props.name; if (n && names[names.length - 1] !== n) names.push(n); }
      const list = [...new Set(names)];
      if (list.length) rows.push(plainRow(BY[id]?.color || '#334155', ALONG[id], list.slice(0, 12).join(' → ') + (list.length > 12 ? ` → … (${list.length} in all)` : '')));
    }
  }
  if (env?.parks.length) rows.push(plainRow('#16a34a', 'Protected areas', env.parks.map(p => `${p.name || parkKind(p.cls)} (at ${fmtDist(p.d)})`).join(', '),
    'Entry may need a permit: check with the park or forest authority before you go'));
  if (env?.hazards.length) rows.push(plainRow('#dc2626', 'Road warnings near the route', env.hazards.slice(0, 8).map(w => `${HAZARDS[w.kind][0]} at ${fmtDist(w.d)}`).join(' · '),
    'From OpenStreetMap: check on the ground'));
  if (env?.partial) rows.push('<div class="note">This is a long route: protected areas and road warnings were checked at points spread along it.</div>');
  const gap = borders.samples[1]?.d || 0;
  if (hits && gap > 300) rows.push(`<div class="note">Borders were checked every ${fmtDist(gap)} along this long route, so very small villages may be missing.</div>`);
  const box = $('#alongRows');
  if (box) box.innerHTML = rows.join('') || '<div class="note">No mapped borders along this route.</div>';
}
let mRoute = false, mName = null;   // the measure points came from a file: draw them as a route (no area), keep its name
async function openTrackFile(file) {
  if (!file) return;
  if (file.size > 30e6) return toast('That file is too large (over 30 MB)');
  let pts = parseTrack(await file.text());
  if (pts.length < 2) return toast('No route found in that file. GPX tracks or routes, KML lines and GeoJSON lines work.');
  pts = simplify(pts);
  if (pts.length > 5000) { const k = (pts.length - 1) / 4999; pts = Array.from({ length: 5000 }, (_, i) => pts[Math.round(i * k)]); }
  if (!measuring) setMeasure(true);
  mPts = pts; mRoute = true; mName = file.name.replace(/\.(gpx|kml|geojson|json)$/i, '') || 'Route';
  drawMeasure();
  if (map) { const b = bboxOf({ coordinates: mPts }); map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: fitPad(), maxZoom: 15, duration: 900 }); }
  routeSheet(mPts, mName);
}

/* ------------------------------------------------------------------ offline areas */
// Save the map of the area on screen for use without a connection. sw.js answers from these caches ("bm-area-<id>"):
// OpenStreetMap tiles (OpenFreeMap: at most 3,000 tiles and 50 MB a download, 4 requests at a time, as its terms ask),
// the byte ranges of our border files that the map and "what's here" read for the area, elevation tiles (heights,
// terrain), the search shards for the area's place names, and the style, fonts, icons, libraries and app data.
// An area belongs to one data build (?v= in the border file URLs), so after a new build it needs updating.
const AREA_LIMIT = { tiles: 3000, mb: 50 };
const LIBS = [lib('maplibre-gl-4.7.1.js'), lib('maplibre-gl-4.7.1.css'), lib('pmtiles-3.2.1.js'), CONTOURS_JS, RTL_JS];
// label fonts: Latin, Greek, Cyrillic, Arabic, the Indian scripts, Thai and punctuation (256 characters a file)
const GLYPH_RANGES = ['0-255', '256-511', '512-767', '768-1023', '1024-1279', '1536-1791', '2304-2559', '2560-2815', '2816-3071', '3072-3327', '3328-3583', '3584-3839', '8192-8447'];
const rangeKey = (url, a, b) => `${url}${url.includes('?') ? '&' : '?'}bm-range=${a}-${b}`;     // as in sw.js
const omtKey = (z, x, y) => `https://tiles.openfreemap.org/bm-offline/${z}/${x}/${y}.pbf`;     // any tile version; as in sw.js
const fmtMB = b => `${(b / 1e6).toFixed(b < 1e7 ? 1 : 0)} MB`;
function tileRange(b, z) {   // [x0, x1, y0, y1]: the tiles covering bbox b = [w, s, e, n] at zoom z
  const a = MVT.tileAt(b[0], b[3], z), c = MVT.tileAt(b[2], b[1], z), n = 2 ** z - 1;
  return [Math.max(0, a.x), Math.min(n, c.x), Math.max(0, a.y), Math.min(n, c.y)];
}
function countTiles(b, z0, z1) {
  let n = 0;
  for (let z = z0; z <= z1; z++) { const [x0, x1, y0, y1] = tileRange(b, z); n += (x1 - x0 + 1) * (y1 - y0 + 1); }
  return n;
}
function tilesIn(b, z0, z1) {
  const out = [];
  for (let z = z0; z <= z1; z++) { const [x0, x1, y0, y1] = tileRange(b, z); for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) out.push([z, x, y]); }
  return out;
}
class KeepSource {   // a PMTiles source that keeps every byte range it reads: the map reads the same ranges later
  constructor(url, cache, count) { this.src = new pmtiles.FetchSource(url); this.url = url; this.cache = cache; this.count = count; }
  getKey() { return this.url; }
  async getBytes(offset, length, signal, etag) {
    const r = await this.src.getBytes(offset, length, signal, etag);
    this.count(r.data.byteLength);
    await this.cache.put(rangeKey(this.url, offset, offset + length - 1), new Response(r.data.slice(0), { headers: { 'Content-Type': 'application/octet-stream' } }));
    return r;
  }
}
async function areaPlan(b) {   // b = [w, s, e, n]: the saved box (Update) or the map on screen
  if (!b) {
    const g = map.getBounds();
    b = [Math.max(-180, g.getWest()), Math.max(-85, g.getSouth()), Math.min(180, g.getEast()), Math.min(85, g.getNorth())];
  }
  if (b[0] >= b[2]) return { err: 'Move the map away from the date line to save this area.' };
  const omt = countTiles(b, 0, 14), borders = [];
  for (const L of [...LAYERS, ...PLACES]) for (const key of L.keys) {
    const h = await head(key).catch(() => null);
    if (h && b[2] >= h.minLon && b[0] <= h.maxLon && b[3] >= h.minLat && b[1] <= h.maxLat) borders.push({ key, id: L.id, z0: h.minZoom, z1: h.maxZoom });
  }
  const nb = borders.reduce((s, x) => s + countTiles(b, x.z0, x.z1), 0), dem = countTiles(b, 6, DEM.maxzoom);
  const omtMB = countTiles(b, 0, 12) * 0.03 + countTiles(b, 13, 14) * 0.06;   // typical tile sizes (a city's are bigger:
  const mb = omtMB + nb * 0.006 + dem * 0.15 + 8;                             // the download stops at 50 MB of map tiles)
  if (omt > AREA_LIMIT.tiles || omtMB > AREA_LIMIT.mb) return { err: `This area needs ${omt.toLocaleString(NUM)} map tiles; one download can have at most ${AREA_LIMIT.tiles.toLocaleString(NUM)} (OpenFreeMap’s limit). Zoom in and try again.` };
  return { b, omt, borders, nb, dem, mb };
}
let saving = null, areaPlanNow = null;   // the download in progress ({ctl, done, total, bytes, failed}); the plan waiting for a yes
async function saveArea(plan, old) {
  if (saving) return;
  const ctl = new AbortController(), sig = ctl.signal, id = Date.now().toString(36), cacheName = 'bm-area-' + id;
  saving = { ctl, name: old?.name || 'this area', done: 0, total: plan.omt + plan.nb + plan.dem + 60, bytes: 0, omtBytes: 0, failed: 0 };   // set before any await: one save at a time
  renderAreas();
  try {
    if (!old) saving.name = await areaName(plan.b);
    const cache = await caches.open(cacheName);
    const persisted = await navigator.storage?.persist?.().catch(() => false);
    const tick = (n = 1) => { saving.done += n; renderAreas(true); };
    // fetch url and keep it under key. Not there (404) is fine; a network error, 429 or 5xx is tried once more, then counted
    const keep = async (url, key = url, type, omt) => {
      for (let attempt = 0; attempt < 2; attempt++) {
        const r = await fetch(url, { signal: sig }).catch(e => { if (sig.aborted) throw e; return null; });
        if (r && (r.ok || (r.status >= 400 && r.status < 500 && r.status !== 429))) {
          if (!r.ok || r.status === 204) return null;
          const buf = await r.arrayBuffer();
          saving.bytes += buf.byteLength;
          if (omt && (saving.omtBytes += buf.byteLength) > AREA_LIMIT.mb * 1e6) throw new Error('too big');
          await cache.put(key, new Response(buf, { headers: { 'Content-Type': type || r.headers.get('Content-Type') || 'application/octet-stream' } }));
          return buf;
        }
        if (attempt === 0) await new Promise(ok => setTimeout(ok, 1500));
      }
      saving.failed++;
      return null;
    };
    // the libraries (kept where sw.js keeps them), app data, the base map style, its icons and fonts
    caches.open('bm-lib-v2').then(c => Promise.all(LIBS.map(u => c.match(u).then(hit => hit || c.add(u)).catch(() => {}))));
    for (const u of ['build.json', 'layers.json', 'emergency.json', STREETS, OMT.url]) await keep(new URL(u, location.href).href);
    const st = await getJSON(STREETS).catch(() => null), fonts = new Set(['Noto Sans Regular']);
    for (const l of st?.layers || []) { const f = l.layout?.['text-font']; if (Array.isArray(f) && f.every(x => typeof x === 'string')) fonts.add(f.join(',')); }
    const extra = [];
    if (typeof st?.sprite === 'string') for (const x of ['.json', '.png', '@2x.json', '@2x.png']) extra.push(st.sprite + x);
    for (const tpl of new Set([st?.glyphs, GLYPHS].filter(Boolean))) for (const f of fonts) for (const r of GLYPH_RANGES) extra.push(tpl.replace('{fontstack}', f).replace('{range}', r));
    await pool(extra, 4, u => keep(new URL(u, location.href).href));
    tick(60);
    // OpenStreetMap tiles, zoom 0 to 14 (at most 50 MB: a city's tiles are big)
    await pool(tilesIn(plan.b, 0, 14), 4, async ([z, x, y]) => { if (!sig.aborted) { await keep(await omtURL(z, x, y), omtKey(z, x, y), 'application/x-protobuf', true); tick(); } });
    // every border file's header, also of those outside the area: without it the map can't finish starting offline
    const near = new Set(plan.borders.map(B => B.key));
    await pool([...LAYERS, ...PLACES].flatMap(L => L.keys).filter(k => !near.has(k) && !BUILD.bounds?.[k]), 6, k =>   // the map asks for the others' headers only if it doesn't know where they reach
     
      new pmtiles.PMTiles(new KeepSource(PM[k].source.getKey(), cache, n => { saving.bytes += n; })).getHeader().catch(() => { saving.failed++; }));
    // borders: the byte ranges the map reads, and the place names in the area (for search)
    const names = new Set();
    for (const B of plan.borders) {
      const pm = new pmtiles.PMTiles(new KeepSource(PM[B.key].source.getKey(), cache, n => { saving.bytes += n; }));
      await pool(tilesIn(plan.b, B.z0, B.z1), 6, async ([z, x, y]) => {
        if (sig.aborted) return;
        let r = null;
        for (let attempt = 0; attempt < 2 && r === null; attempt++) r = await pm.getZxy(z, x, y, sig).then(t => t || undefined, () => null);
        if (r === null) saving.failed++;
        if (r?.data && z === B.z1 && BY[B.id]?.kind !== 'place') for (const f of MVT.decode(r.data, B.id, 3).feats) for (const n of [f.props.name, f.props.local, f.props.alt]) if (n) names.add(String(n));   // also as searched in the local script
        tick();
      });
    }
    // heights and terrain
    const demURL = ([z, x, y]) => DEM.tiles[0].replace('{z}', z).replace('{x}', x).replace('{y}', y);
    await pool(tilesIn(plan.b, 6, DEM.maxzoom), 4, async t => { if (!sig.aborted) { await keep(demURL(t), demURL(t), 'image/webp'); tick(); } });
    await pool(tilesIn(plan.b, 7, 7), 2, ([z, x, y]) => keep(BATHY.replace('{z}', z).replace('{x}', x).replace('{y}', y), undefined, 'image/png'));
    // search: the shards that hold the area's place names as typed, up to 10 MB (a shard holds every name in the
    // country that starts with the same three letters, so common ones are big)
    let spent = 0;
    await pool([...new Set([...names].map(n => shardKey(norm(n))).filter(k => [...k].length >= 2))], 6, async k => {
      if (spent < 10e6 && !sig.aborted) spent += (await keep(new URL(`search/${encodeURIComponent(k)}.json?v=${SV}`, location.href).href))?.byteLength || 0;
    });
    if (sig.aborted) throw new DOMException('stopped', 'AbortError');
    const list = store.get('areas', []).filter(a => a.id !== old?.id);
    list.push({ id, name: saving.name, bbox: plan.b, built: SV, saved: Date.now(), bytes: saving.bytes, missing: saving.failed });
    store.set('areas', list);
    if (old) await caches.delete('bm-area-' + old.id);
    toast(saving.failed ? `Saved ${saving.name}, but ${saving.failed} parts couldn’t be downloaded: try Update later`
      : `Saved ${saving.name} for offline use (${fmtMB(saving.bytes)})`);
    if (persisted === false && IOS && !STANDALONE) areaPlanNow = { err: 'On iPhone and iPad, add this app to your Home Screen (Share, then Add to Home Screen): Safari may otherwise remove saved areas after 7 days without use.' };
  } catch (e) {
    await caches.delete(cacheName);
    if (e?.message === 'too big') areaPlanNow = { err: 'This area has too much map detail for one download (over 50 MB of map tiles). Zoom in and save a smaller area.' };
    else if (e?.name !== 'AbortError') { console.warn(e); toast('Saving the area failed: check the connection and try again'); }
  } finally {
    saving = null;
    renderAreas();
  }
}
const IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const STANDALONE = navigator.standalone === true || matchMedia?.('(display-mode: standalone)').matches;
async function cleanAreas() {   // caches of saves that never finished (a closed tab), or of deleted areas; and areas the browser removed
  if (!('caches' in window)) return;
  const list = store.get('areas', []), keep = new Set(list.map(a => 'bm-area-' + a.id)), names = await caches.keys().catch(() => []);
  for (const n of names) if (n.startsWith('bm-area-') && !keep.has(n) && Date.now() - parseInt(n.slice(8), 36) > 6 * 3600e3) await caches.delete(n);   // a save may still run in another tab
  const have = new Set(names), gone = list.filter(a => !have.has('bm-area-' + a.id));
  if (gone.length) store.set('areas', list.map(a => (gone.includes(a) ? { ...a, gone: true } : a)));
}
async function areaName(b) {   // the taluk (abroad: the town), district, state or country in the middle of the area
  const h = await lookup((b[0] + b[2]) / 2, (b[1] + b[3]) / 2).catch(() => ({}));
  const n = ['taluk', 'town', 'district', 'state', 'country'].map(id => h[id]?.props.name).find(Boolean);
  return n || `Area at ${((b[1] + b[3]) / 2).toFixed(3)}, ${((b[0] + b[2]) / 2).toFixed(3)}`;
}
function areasHTML() {
  if (!map || !('caches' in window)) return '';
  const list = store.get('areas', []);
  const why = a => (a.gone ? 'the browser removed it: save it again'
    : a.built !== SV ? 'the map data has been updated since: update it to use it offline'
      : a.missing ? `${a.missing} parts are missing: update it` : '');
  let status;
  if (saving) status = `<div class="area-progress"><progress max="${saving.total}" value="${saving.done}"></progress>
    <span>Saving ${esc(saving.name)}… ${Math.min(99, Math.round(100 * saving.done / saving.total))}% · ${fmtMB(saving.bytes)}</span><button data-area="stop">Stop</button></div>`;
  else if (areaPlanNow?.err) status = `<p class="hint">${esc(areaPlanNow.err)}</p><button data-area="plan">Save this area</button>`;
  else if (areaPlanNow) status = `<p class="hint">About ${fmtMB(areaPlanNow.mb * 1e6)}: ${areaPlanNow.omt.toLocaleString(NUM)} map tiles, the borders, heights and search for the places in it.</p>
    <button class="primary" data-area="save">Save</button> <button data-area="cancel">Cancel</button>`;
  else status = '<button data-area="plan">Save this area</button>';
  return `<h3>Offline</h3><p class="hint">Save the area on screen to use without a connection: borders and “what’s here”, heights, roads, and search for its places.${IOS && !STANDALONE ? ' On iPhone and iPad, add the app to your Home Screen first, so Safari keeps saved areas.' : ''}</p>
    <div id="areaStatus">${status}</div>
    ${list.length ? `<ul class="areas">${list.map(a => `<li><b>${esc(a.name)}</b><small>${fmtMB(a.bytes)} · saved ${new Date(a.saved).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}${why(a) ? ` · ${why(a)}` : ''}</small>
      <span class="acts"><button data-area-show="${esc(a.id)}">Show</button>${why(a) ? `<button data-area-update="${esc(a.id)}">${a.gone ? 'Save again' : 'Update'}</button>` : ''}<button data-area-del="${esc(a.id)}">Delete</button></span></li>`).join('')}</ul>` : ''}`;
}
function renderAreas(progressOnly) {   // the Offline part of the Layers panel, if it is open
  const box = $('#areaBox');
  if (!box) return;
  const bar = progressOnly && box.querySelector('.area-progress');
  if (bar && saving) {
    bar.querySelector('progress').value = saving.done;
    bar.querySelector('span').textContent = `Saving ${saving.name}… ${Math.min(99, Math.round(100 * saving.done / saving.total))}% · ${fmtMB(saving.bytes)}`;
  } else box.innerHTML = areasHTML();
}
let areaBusy = false;   // a button's work is under way: a second tap waits
async function areaAction(el) {
  if (areaBusy) return;
  areaBusy = true;
  try {
    const list = store.get('areas', []), find = id => list.find(a => a.id === id);
    if (el.dataset.area === 'plan') { areaPlanNow = await areaPlan(); return renderAreas(); }
    if (el.dataset.area === 'cancel') { areaPlanNow = null; return renderAreas(); }
    if (el.dataset.area === 'stop') return saving?.ctl.abort();
    const save = el.dataset.area === 'save' && areaPlanNow && !areaPlanNow.err ? areaPlanNow : null;
    const upd = find(el.dataset.areaUpdate), show = find(el.dataset.areaShow), del = find(el.dataset.areaDel);
    if ((save || upd) && !saving) {
      const plan = save || await areaPlan(upd.bbox);
      areaPlanNow = null;
      if (plan.err) { areaPlanNow = plan; return renderAreas(); }
      const est = await navigator.storage?.estimate?.().catch(() => null);
      if (est && est.quota - est.usage < plan.mb * 1.3e6) { areaPlanNow = { err: 'There isn’t enough free storage for this area on this device. Zoom in to save a smaller area.' }; return renderAreas(); }
      saveArea(plan, upd);   // runs on; its progress shows here
    }
    if (show) { const b = show.bbox; map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 20, duration: 900 }); closePanel(); }
    if (del) { await caches.delete('bm-area-' + del.id); store.set('areas', list.filter(a => a !== del)); renderAreas(); }
  } finally { areaBusy = false; }
}

/* ------------------------------------------------------------------ borders in the past (OpenHistoricalMap) */
// OpenHistoricalMap gives each border a start and end as decimal years (start_decdate, end_decdate; missing = open).
// "Borders in 1956" shows those that existed on 31 December 1956.
function yearFilter(y) {
  const at = y + 0.999;
  return ['all', ['<=', ['to-number', ['coalesce', ['get', 'start_decdate'], -1e6]], at], ['>', ['to-number', ['coalesce', ['get', 'end_decdate'], 1e6]], at]];
}
const HIST_LEVEL = ['to-number', ['coalesce', ['get', 'admin_level'], 99]];
const HIST_NAMES = [[0, 0, 2], [4, 3, 4], [7, 5, 8]];   // label layers: [from zoom, admin levels from, to]
function histFilter(id) {
  if (id === 'v_hist_line') return ['all', yearFilter(year), ['<=', HIST_LEVEL, 8]];
  const [, a, b] = HIST_NAMES[+id.slice(-1)];
  return ['all', yearFilter(year), ['>=', HIST_LEVEL, a], ['<=', HIST_LEVEL, b]];
}
function historyLayers(sat) {
  const meta = { 'bm:view': 'history' }, lvl = HIST_LEVEL;
  return [
    { id: 'v_hist_line', type: 'line', source: 'ohm', 'source-layer': 'land_ohm_lines', metadata: meta, filter: histFilter('v_hist_line'),
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: { 'line-color': sat ? '#e9d5ff' : '#7c3aed', 'line-opacity': 0.9,
        'line-width': ['interpolate', ['linear'], ['zoom'], 3, ['case', ['<=', lvl, 2], 1.6, ['<=', lvl, 4], 1, 0.5], 10, ['case', ['<=', lvl, 2], 3.2, ['<=', lvl, 4], 2.2, 1.2]] } },
    ...HIST_NAMES.map(([z], i) => ({ id: 'v_hist_name' + i, type: 'symbol', source: 'ohm', 'source-layer': 'land_ohm_centroids', minzoom: z, metadata: meta,
      filter: histFilter('v_hist_name' + i),
      layout: { 'text-field': ['coalesce', ['get', 'name_en'], ['get', 'name']], 'text-font': FONT, 'text-size': [14, 12.5, 11][i], 'text-max-width': 8, 'text-padding': 4 },
      paint: { 'text-color': sat ? '#f5f3ff' : '#5b21b6', 'text-halo-color': sat ? 'rgba(0,0,0,.8)' : 'rgba(255,255,255,.95)', 'text-halo-width': 1.6 } })),
  ];
}
function yearBar(on) {
  setTimeout(syncUI);   // after the view is switched
  $('#yearBar').hidden = !on;
  if (on) { syncYear(); setHash({ y: year }); } else setHash({ y: null });
}
function syncYear() { $('#yearIn').max = $('#yearRange').max = THIS_YEAR; $('#yearIn').value = year; $('#yearRange').value = year; }
let yearTimer = null;
function setYear(y) {
  y = Math.round(+y);
  if (!Number.isFinite(y) || y < 1) return syncYear();
  year = Math.min(THIS_YEAR, y);
  syncYear();
  if (map) for (const l of map.getStyle()?.layers || []) if (l.metadata?.['bm:view'] === 'history') map.setFilter(l.id, histFilter(l.id));
  if ($('#histBox')) refreshHist(250);   // the sheet follows (after a pause, while the slider moves)
  clearTimeout(yearTimer);   // the link and the stored year once the slider rests: Safari allows only so many history updates
  yearTimer = setTimeout(() => { store.set('year', year); if (views.has('history')) setHash({ y: year }); }, 400);
}
let ohmAdmin = null;   // Promise<tile URL template> of OpenHistoricalMap's boundary areas
async function histAt(ll, y) {   // the areas containing the spot on 31 December of year y, biggest first
  ohmAdmin ||= getJSON(OHM_ADMIN).then(j => j.tiles[0]).catch(e => { ohmAdmin = null; throw e; });
  const t = MVT.tileAt(ll.lng, ll.lat, 10), r = await fetch((await ohmAdmin).replace('{z}', 10).replace('{x}', t.x).replace('{y}', t.y));
  if (r.status === 404 || r.status === 204) return [];
  if (!r.ok) throw new Error(r.status);
  const b = await gunzip(new Uint8Array(await r.arrayBuffer()));
  const at = y + 0.999, seen = new Set();
  return MVT.hitsIn(MVT.decode(b, 'boundaries', 3), t).map(h => h.props)
    .filter(p => p.name && (p.start_decdate ?? -1e6) <= at && at < (p.end_decdate ?? 1e6))
    .sort((a, c) => (a.admin_level ?? 99) - (c.admin_level ?? 99))
    .filter(p => { const k = `${p.admin_level}|${p.name}`; if (seen.has(k)) return false; seen.add(k); return true; });
}
const LEVEL_WORDS = { 1: 'Empire or union', 2: 'Country', 3: 'Region', 4: 'State or province', 5: 'Division', 6: 'District', 7: 'Subdistrict', 8: 'Town or local area' };
function histHTML() {
  if (!views.has('history') || !here) return '';
  const h = here.hist, head = `<h3 class="sh-h">In ${year} <span>on 31 December · OpenHistoricalMap</span></h3>`;
  if (h === undefined) return `${head}<div class="loading">Looking up the borders of ${year}…</div>`;
  if (h === null) return `${head}<div class="note">OpenHistoricalMap couldn’t be reached. Try again later.</div>`;
  if (!h.length) return `${head}<div class="note">OpenHistoricalMap has no borders mapped here for ${year} yet.</div>`;
  const yr = d => (d == null ? '' : String(Math.floor(d)));
  return `${head}<div class="rows">${h.map(p => plainRow('#7c3aed', LEVEL_WORDS[p.admin_level] || 'Area',
    p.name_en && !String(p.name).toLowerCase().includes(String(p.name_en).toLowerCase()) ? `${p.name} (${p.name_en})` : p.name,   // "भारत / India" needs no "(India)"
    p.start_decdate != null || p.end_decdate != null ? `${yr(p.start_decdate) || 'before'} to ${yr(p.end_decdate) || 'now'}` : '')).join('')}</div>
    <div class="note">Borders of the past as mapped by OpenHistoricalMap volunteers: often incomplete. Today’s answer is below.</div>`;
}
let histSeq = 0, histTimer = null;
function refreshHist(delay = 0) {
  if (!here) return;
  const my = ++histSeq, ll = here.ll, y = year;
  here.hist = undefined;
  const box = $('#histBox');
  if (box) box.innerHTML = histHTML();
  clearTimeout(histTimer);
  histTimer = setTimeout(() => histAt(ll, y).catch(e => { console.warn('history', e); return null; }).then(h => {
    if (my !== histSeq || here?.ll !== ll) return;
    here.hist = h;
    const b = $('#histBox');
    if (b) b.innerHTML = histHTML();
  }), delay);
}

/* ------------------------------------------------------------------ panels */
function openPanel(html) { $('#results').hidden = true; $('#panelBody').innerHTML = html; $('#panel').classList.remove('half'); $('#panel').hidden = false; syncUI(); }   // results sit above panels
function closePanel() { $('#panel').hidden = true; syncUI(); }
function openSheet(html) { setRouteAt(null); const s = $('#sheet'); if (s.hidden) sizeSheet(''); $('#sheetBody').innerHTML = html; s.hidden = false; }
function closeSheet() { setRouteAt(null); $('#sheet').hidden = true; setPin(null); }

/* the card on phones: drag its handle (or press it) for a small, half or full card; drag it down to close it */
function sizeSheet(size) { const s = $('#sheet'); s.style.height = ''; s.classList.toggle('tall', size === 'tall'); s.classList.toggle('peek', size === 'peek'); }
function setupSheet() {
  const s = $('#sheet'), g = $('#grip');
  let y0 = 0, h0 = 0, moved = false, on = false;
  g.addEventListener('pointerdown', e => { on = true; moved = false; y0 = e.clientY; h0 = s.offsetHeight; g.setPointerCapture(e.pointerId); });
  g.addEventListener('pointermove', e => {
    if (!on) return;
    if (Math.abs(e.clientY - y0) > 6) moved = true;
    if (moved) { s.classList.remove('peek'); s.classList.add('tall'); s.style.height = `${Math.max(60, h0 + y0 - e.clientY)}px`; }
  });
  const end = () => {
    if (!on) return;
    on = false;
    if (!moved) return;
    const h = s.offsetHeight, vh = innerHeight;
    if (h < 100 && !dir.on) $('#sheetClose').click(); else sizeSheet(h < vh * 0.28 ? 'peek' : h > vh * 0.6 ? 'tall' : '');
  };
  g.addEventListener('pointerup', end); g.addEventListener('pointercancel', end);
  g.addEventListener('click', () => { if (!moved) sizeSheet(s.classList.contains('tall') ? '' : s.classList.contains('peek') ? '' : 'tall'); moved = false; });
}

/* tabs: always on screen. The current one follows what is open, however it was opened. */
function syncUI() {
  const title = $('#panel').hidden ? '' : $('#panel h2')?.textContent || '';
  const cur = title === 'Layers' ? 'layersBtn' : title === 'Saved places' ? 'savedBtn' : title === 'Nearby' ? 'nearBtn' : dir.on ? 'dirBtn' : 'exploreBtn';
  for (const t of document.querySelectorAll('.tab')) t.id === cur ? t.setAttribute('aria-current', 'page') : t.removeAttribute('aria-current');
  document.body.classList.toggle('dir', dir.on);
  document.body.classList.toggle('busy', dir.on || measuring || views.has('history'));   // a bar at the top replaces the place chip
}
// If the page itself is zoomed (pinched, or a browser that forces zoom on), the tabs and SOS stay at the edges of what is
// in view and keep their size. Pinching a card or bar doesn't zoom the page (touch-action in style.css): the map does that.
function pinTabs() {
  const v = window.visualViewport, tabs = $('#tabs'), fabs = $('#fabs');
  if (!v) return;
  if (v.scale < 1.02) { tabs.style.transform = fabs.style.transform = ''; return; }
  const k = 1 / v.scale, below = !isWide();
  tabs.style.transformOrigin = '0 0';
  tabs.style.transform = `translate(${v.offsetLeft}px,${below ? v.offsetTop + v.height - tabs.offsetHeight * k - tabs.offsetTop : v.offsetTop}px) scale(${k})`;
  fabs.style.transformOrigin = '100% 0';
  fabs.style.transform = `translate(${v.offsetLeft + v.width - 10 * k - (fabs.offsetLeft + fabs.offsetWidth)}px,${v.offsetTop + 10 * k - fabs.offsetTop}px) scale(${k})`;
}
function setupScreen() {
  // "Desktop site" on a phone lays the page out about 980 px wide and shrinks it: draw the controls bigger to make up for it
  const small = Math.min(screen.width, screen.height);
  const shrunk = () => document.documentElement.classList.toggle('shrunk', matchMedia('(pointer: coarse)').matches && small < 600 && innerWidth > (innerWidth < innerHeight ? small : Math.max(screen.width, screen.height)) * 1.5);
  shrunk(); addEventListener('resize', shrunk); addEventListener('orientationchange', shrunk);
  document.body.classList.toggle('big', !!store.get('big', false));
  if (window.visualViewport) { visualViewport.addEventListener('resize', pinTabs); visualViewport.addEventListener('scroll', pinTabs); }
  document.addEventListener('gesturestart', e => { if (!e.target.closest?.('#map')) e.preventDefault(); });   // Safari
  const tall = () => {   // cards stay below the bar at the top
    const bar = [...document.querySelectorAll('#dirBar,#measureBar,#yearBar')].find(b => !b.hidden);
    document.documentElement.style.setProperty('--bar', `${bar ? Math.round(bar.getBoundingClientRect().bottom) : 0}px`);
  };
  const cards = new MutationObserver(() => {   // a tall card on a phone reaches up to the 3D button, and its close button is there
    const p = $('#panel'), c = $('#sheet');
    document.body.classList.toggle('tallcard', (!p.hidden && !p.classList.contains('half')) || (!c.hidden && c.classList.contains('tall')));
  });
  for (const q of ['#panel', '#sheet']) cards.observe($(q), { attributes: true, attributeFilter: ['hidden', 'class'] });
  const ro = new ResizeObserver(tall);
  document.querySelectorAll('#dirBar,#measureBar,#yearBar').forEach(b => ro.observe(b));
}

/* ------------------------------------------------------------------ live location */
// A press shows a blue dot that moves with you and keeps the map on it; dragging the map stops the following, a press
// brings it back, and a press while it follows switches it off. The position stays on this device.
const me = { on: false, follow: false, ll: null, acc: 0, head: null, watch: null, mark: null, low: false, fly: false };
function locate() {
  if (!navigator.geolocation) return toast('This browser can’t give your location');
  if (me.on && !me.ll) return toast('Still finding you… Move near a window or outdoors if it takes long');
  if (me.on && !me.follow) { me.follow = true; showMe(); goMe(600, 14); return; }
  if (me.on) { stopMe(); return toast('Live location is off'); }
  me.on = me.follow = true; me.low = false; showMe();
  toast('Finding your location…');
  watchMe();
  navigator.geolocation.getCurrentPosition(p => { if (me.on && !me.ll) onFix(p); }, () => {}, { enableHighAccuracy: false, timeout: 10000, maximumAge: 120000 });   // a quick rough fix first; GPS refines it
}
function goMe(duration, zoom = 0) {   // your dot in the middle of the part of the map that no card covers
  if (!map || !me.ll) return;
  const a = freeArea(), box = map.getContainer().getBoundingClientRect(), tall = a.bottom - a.top > 60;
  map.easeTo({ center: me.ll, zoom: Math.max(map.getZoom(), me.acc > 2000 ? Math.min(zoom, 11) : zoom), duration, offset: tall ? [(a.left + a.right) / 2 - box.width / 2, (a.top + a.bottom) / 2 - box.height / 2] : [0, 0], ...leaning });
}
function letGo() { if (me.follow) { me.follow = false; showMe(); } }
function watchMe() {
  if (me.watch != null) navigator.geolocation.clearWatch(me.watch);
  me.watch = navigator.geolocation.watchPosition(onFix, onFixError, { enableHighAccuracy: !me.low, timeout: me.low ? 60000 : 20000, maximumAge: 5000 });
}
function stopMe() {
  if (me.watch != null) navigator.geolocation.clearWatch(me.watch);
  Object.assign(me, { on: false, follow: false, ll: null, head: null, watch: null }); showMe();
}
function onFix(p) {
  if (!me.on) return;
  const first = !me.ll, c = p.coords;
  me.ll = { lng: c.longitude, lat: c.latitude }; me.acc = c.accuracy || 0;
  if (Number.isFinite(c.heading) && c.speed > 0.7) me.head = c.heading;
  showMe();
  if (first && me.low) setTimeout(() => { if (me.on && me.low) { me.low = false; watchMe(); } }, 45000);   // found by Wi-Fi: try GPS again, you may be outdoors by now
  if (me.follow && !first && !me.fly && !leaning) goMe(700);   // while the map is tilting, the next position will do
  if (!first) return;
  const quiet = dir.on || measuring || (help && help.my === sheetSeq);   // a route, a measurement or SOS stays open: only the map moves
  if (!quiet) showHere(me.ll, { mine: true, keepView: true });
  if (map) { me.fly = true; goMe(1000, 14); setTimeout(() => { me.fly = false; if (me.follow) goMe(400, 14); }, 1300); }   // newer positions wait until the first flight has landed
  if (me.acc > 1000) toast(`This is a rough position, within about ${fmtDist(me.acc)}. Turn on precise location for a better one.`);
}
function onFixError(e) {
  if (!me.on) return;
  if (e.code === 1) {
    stopMe();
    return notice('Location is blocked for this site. Tap the lock or settings icon beside the web address → Permissions → Location → Allow, and check that location is on in your phone’s settings. Then press the location button again.');
  }
  if (me.ll) return;   // a gap: the watch goes on
  if (!me.low) { me.low = true; return watchMe(); }   // no GPS (indoors, a laptop): Wi-Fi and mobile towers instead
  stopMe(); toast('Couldn’t find your location. Turn on location in your phone’s settings, or go outdoors, and try again.');
}
function showMe() {
  const b = $('#locateBtn');
  b.classList.toggle('on', me.on); b.classList.toggle('follow', me.follow); b.setAttribute('aria-pressed', me.on);
  if (!map) return;
  const src = map.getSource('me'), k = Math.cos((me.ll?.lat || 0) * Math.PI / 180);
  src?.setData({ type: 'FeatureCollection', features: me.ll && me.acc > 15 ? [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon',
    coordinates: [Array.from({ length: 49 }, (_, i) => [me.ll.lng + me.acc / 111320 / k * Math.cos(i * Math.PI / 24), me.ll.lat + me.acc / 111320 * Math.sin(i * Math.PI / 24)])] } }] : [] });
  if (!me.ll) { me.mark?.remove(); me.mark = null; return; }
  if (!me.mark) me.mark = new maplibregl.Marker({ element: Object.assign(document.createElement('div'), { className: 'me', title: 'You are here' }), rotationAlignment: 'map' }).setLngLat(me.ll).addTo(map);
  me.mark.setLngLat(me.ll);
  if (me.head != null) { me.mark.setRotation(me.head); me.mark.getElement().classList.add('moving'); }
}

/* ------------------------------------------------------------------ nearby: hotels, food, bus stops … (OpenStreetMap) */
// Read from the street map's zoom-14 tiles around you (when live location is on) or the middle of the map, ring by ring.
const CATS = [
  ['famous', 'Famous places', [], '#9a3412'], ['hotel', 'Hotels', ['lodging'], '#7c3aed'], ['food', 'Food', ['restaurant', 'fast_food', 'cafe', 'ice_cream', 'bakery', 'food_court'], '#c2410c'], ['bus', 'Bus stops', ['bus', 'bus_stop', 'bus_station'], '#1d4ed8'],
  ['train', 'Train, metro', ['railway', 'station', 'halt', 'subway'], '#1f2937'], ['hospital', 'Hospitals', ['hospital', 'clinic', 'doctors', 'dentist'], '#dc2626'], ['pharmacy', 'Medicines', ['pharmacy', 'chemist'], '#e11d48'],
  ['fuel', 'Petrol, charging', ['fuel', 'charging_station'], '#0f766e'], ['atm', 'ATM, bank', ['atm', 'bank'], '#047857'], ['toilets', 'Toilets', ['toilets'], '#0369a1'], ['police', 'Police', ['police'], '#1e3a8a'],
  ['shop', 'Shops', ['shop', 'grocery', 'supermarket', 'clothing_store', 'marketplace', 'mall', 'convenience', 'alcohol_shop'], '#a16207'], ['worship', 'Temples, worship', ['place_of_worship'], '#c2410c'],
  ['sights', 'Sights (map)', ['attraction', 'museum', 'castle', 'monument', 'art_gallery', 'viewpoint', 'zoo', 'theme_park', 'historic'], '#9a3412'], ['park', 'Parks', ['park', 'garden', 'playground'], '#15803d'],
  ['school', 'Schools', ['school', 'college', 'university', 'kindergarten'], '#6d28d9'], ['post', 'Post offices', ['post', 'post_office'], '#b91c1c'], ['parking', 'Parking', ['parking'], '#475569'],
];
const near_ = { cat: null, list: [], river: [], seq: 0, from: null };   // from: {ll, who}, a spot picked on its card
const nearAt = () => near_.from || (me.ll ? { ll: me.ll, who: 'you' } : { ll: viewCenter(), who: 'the middle of the map' });
const poiTiles = new Map();   // 'x/y' -> Promise<points>, zoom 14
function poiTile(x, y) {
  const k = `${x}/${y}`;
  if (!poiTiles.has(k)) {
    poiTiles.set(k, omtTile(14, x, y).then(b => (b?.length ? MVT.points(b, 'poi', { z: 14, x, y }) : [])).catch(() => { poiTiles.delete(k); return null; }));
    if (poiTiles.size > 120) poiTiles.delete(poiTiles.keys().next().value);
  }
  return poiTiles.get(k);
}
const osmName = p => p['name:en'] || p.name_en || p.name || '';
function osmKind(p) {
  if (p.class === 'diplomatic' || p.subclass === 'diplomatic') return KIND.embassy[0];
  const w = String((p.class === 'shop' || p.class === 'office' || !p.class ? p.subclass : ['lodging', 'railway', 'bus'].includes(p.class) && p.subclass !== p.class ? p.subclass : p.class) || p.subclass || 'place').replace(/_/g, ' ');
  return w.charAt(0).toUpperCase() + w.slice(1);
}
const toPoi = p => ({ layer: 'osm', fid: 0, props: { ...p.props, name: osmName(p.props) }, ll: { lng: p.lng, lat: p.lat } });
function setNear(list, river = []) { near_.list = list; near_.river = river; drawNear(); }
function drawNear() {
  map?.getSource('near')?.setData({ type: 'FeatureCollection', features: [
    ...near_.river.map(c => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: c } })),
    ...near_.list.map((x, i) => ({ type: 'Feature', properties: { ni: i, name: x.poi.props.name, color: x.color }, geometry: { type: 'Point', coordinates: [x.poi.ll.lng, x.poi.ll.lat] } }))] });
}
function nearPanel(body = near_.from ? `<p>Pick what you need around <b>${esc(near_.from.who)}</b>.</p>` : '<p>Pick what you need. The list starts at your live location when it is on, otherwise at the middle of the map.</p>') {
  openPanel(`<h2>Nearby</h2><div class="chips" role="group" aria-label="What to look for">${CATS.filter(c => c[0] !== 'famous' || lookUp()).map(([id, t, , c]) => `<button data-cat="${id}" aria-pressed="${near_.cat === id}" style="--c:${c}">${esc(t)}</button>`).join('')}</div><div id="nearList" aria-live="polite">${body}</div>`);
  if (near_.cat) { $('#panel').classList.add('half'); $('#panel .chips [aria-pressed=true]')?.scrollIntoView({ block: 'nearest', inline: 'center' }); }   // leaves the map in view
}
async function findNear(id) {
  const my = ++near_.seq, [, title, want, color] = CATS.find(c => c[0] === id), at = nearAt(), from = at.ll;
  near_.cat = id; setNear([]);
  nearPanel(`<div class="loading">Looking for ${esc(title.toLowerCase())}…</div>`);
  if (!near_.from && !me.ll && map && map.getZoom() < 9) return nearPanel('<p>Zoom in to a town first, or press the location button to look around you.</p>');
  if (id === 'famous') return findFamous(at);
  const t = MVT.tileAt(from.lng, from.lat, 14), found = new Map();
  let failed = 0, read = 0, ring = 0;
  for (; ring <= 3; ring++) {   // 1, 9, 25, 49 tiles: about 2.4 km each near the equator
    const tiles = [];
    for (let dx = -ring; dx <= ring; dx++) for (let dy = -ring; dy <= ring; dy++) if (Math.max(Math.abs(dx), Math.abs(dy)) === ring) tiles.push([dx, dy]);
    await pool(tiles, 4, async ([dx, dy]) => {
      if (my !== near_.seq) return;
      const pts = await poiTile(t.x + dx, t.y + dy); read++;
      if (!pts) return void failed++;
      for (const p of pts) if (want.includes(p.props.class) || want.includes(p.props.subclass)) {
        const d = distKm(from, p) * 1000, k = `${osmName(p.props)}|${p.lng.toFixed(3)}|${p.lat.toFixed(3)}`;
        if (!found.has(k)) found.set(k, { poi: toPoi(p), d, color });
      }
    });
    if (my !== near_.seq) return;
    if (ring >= 1 && found.size >= 12) break;
  }
  if ($('#panel').hidden || $('#panel h2')?.textContent !== 'Nearby') return;
  const list = [...found.values()].sort((a, b) => a.d - b.d).slice(0, 40);
  setNear(list);
  const where = esc(at.who);
  if (failed === read) return nearPanel('<div class="warn"><b>Couldn’t load the places</b><small>Check your connection and try again.</small></div>');
  nearPanel(list.length ? `<p>Around ${where}, nearest first. They are marked on the map too.</p><ul class="near">${list.map((x, i) => `<li><button data-near="${i}"><i style="background:${color}"></i><span>${esc(x.poi.props.name || osmKind(x.poi.props))}<small>${esc(osmKind(x.poi.props))}</small></span><b>${fmtDist(x.d)}</b></button></li>`).join('')}</ul>
    <p class="note">From OpenStreetMap, which volunteers keep up to date. Opening hours, prices and reviews are not in it: call or check before you go.</p>`
    : `<p>No ${esc(title.toLowerCase())} mapped within about 8 km of ${where}. Volunteers may not have added them here yet.</p>`);
  nearFit(from, list);
}
function nearFit(from, list) {   // the map shows the nearest dozen
  if (!map || !list.length) return;
  const b = bboxOf({ coordinates: [[from.lng, from.lat], ...list.slice(0, 12).map(x => [x.poi.ll.lng, x.poi.ll.lat])] });
  map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: fitPad(), maxZoom: 16, duration: 700 });
}
async function nearNamed(nq) {   // search: shops, hotels, bus stops … with that name around the middle of the map
  const c = viewCenter(), t = MVT.tileAt(c.lng, c.lat, 14), out = [];
  await pool([-1, 0, 1].flatMap(x => [-1, 0, 1].map(y => [x, y])), 4, async ([dx, dy]) => {
    for (const p of await poiTile(t.x + dx, t.y + dy) || []) if (norm(osmName(p.props)).includes(nq)) out.push({ d_: distKm(c, p), p });
  });
  return out.sort((a, b) => a.d_ - b.d_).slice(0, 8).map(({ d_, p }) => ({ l: '_osm', n: osmName(p.props), p: `${fmtDist(d_ * 1000)} from the middle of the map`, c: [p.lng, p.lat], poi: toPoi(p) }));
}

/* ------------------------------------------------------------------ rivers, and how to reach a place */
function riverAt(pt) {   // the name of a river under a tap, while the rivers view is on
  if (!views.has('water') || !map.getLayer('v_river')) return null;
  const f = map.queryRenderedFeatures([[pt.x - 8, pt.y - 8], [pt.x + 8, pt.y + 8]], { layers: ['v_river'] }).find(f => f.properties.name);
  return f ? f.properties['name:en'] || f.properties.name_en || f.properties.name : null;
}
function onRiver(name) {   // its line on screen, and the waterfalls, dams and boating places within 1.5 km of it
  const lines = map.querySourceFeatures('openmaptiles', { sourceLayer: 'waterway' }).filter(f => [f.properties['name:en'], f.properties.name_en, f.properties.name].includes(name))
    .flatMap(f => (f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : [f.geometry.coordinates]));
  const seen = new Set(), spots = !BY.spot ? [] : map.querySourceFeatures('s_' + BY.spot.keys[0], { sourceLayer: 'spot' }).filter(f => KIND[f.properties.k]?.[1] === 'water' && f.properties.k !== 'river');
  const off = c => {   // km from a point to the line
    const k = Math.cos(c[1] * Math.PI / 180) * 111.32; let best = 1e9;
    for (const l of lines) for (let i = 1; i < l.length; i++) {
      const ax = (l[i - 1][0] - c[0]) * k, ay = (l[i - 1][1] - c[1]) * 111.32, bx = (l[i][0] - c[0]) * k, by = (l[i][1] - c[1]) * 111.32, dx = bx - ax, dy = by - ay;
      const u = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
      best = Math.min(best, Math.hypot(ax + u * dx, ay + u * dy));
    }
    return best;
  };
  return { lines, list: spots.filter(f => { const id = f.id ?? f.properties.fid; if (seen.has(id) || off(f.geometry.coordinates) > 1.5) return false; seen.add(id); return true; })
    .map(f => ({ layer: 'spot', fid: f.id ?? f.properties.fid, props: f.properties, ll: { lng: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] } })) };
}
// the nearest point of a point layer, by its tiles at zoom z: neighbours are read only when their edge is nearer than the best so far
async function nearestIn(L, z, ll, keep, max, count = 1) {
  const t = MVT.tileAt(ll.lng, ll.lat, z), w = 40075 * Math.cos(ll.lat * Math.PI / 180) / 2 ** z, got = new Map();
  const list = () => [...got.values()].sort((a, b) => a.d - b.d);
  const scan = async (dx, dy) => { for (const p of await tilePoints(L, z, t.x + dx, t.y + dy)) if (keep(p.props)) { const d = distKm(ll, p); if (d <= max) got.set(p.id, { ...p, d }); } };
  await scan(0, 0);
  const ex = [t.fx * w, (1 - t.fx) * w], ey = [t.fy * w, (1 - t.fy) * w];
  for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {
    if (Math.hypot(dx ? ex[dx > 0 ? 1 : 0] : 0, dy ? ey[dy > 0 ? 1 : 0] : 0) < (list()[count - 1]?.d ?? max)) await scan(dx, dy);
  }
  return list().slice(0, count);
}
let planList = [];   // the places listed in the sheet, for its buttons
const spotRow = (x, i) => `<li><button data-spot="${i}"><i style="background:${KIND[x.props.k]?.[3]}"></i><span>${esc(x.props.en || x.props.name)}<small>${esc(KIND[x.props.k]?.[0] || '')}</small></span>${x.d != null ? `<b>${fmtDist(x.d * 1000)}</b>` : ''}</button></li>`;
async function fillPlan(my) {   // below the borders: what lies on the river, or how to get to a hill, waterfall, temple or park
  const box = $('#planBox'), h = here;
  if (!box || !h) return;
  if (h.river && map) {
    const r = onRiver(h.river);
    planList = r.list; setNear([], r.lines);
    box.innerHTML = `<h3 class="sh-h">On this river</h3>${r.list.length ? `<ul class="near">${r.list.slice(0, 15).map(spotRow).join('')}</ul>` : '<p class="note">No waterfall, dam or boating place is mapped along the part on screen.</p>'}<p class="note">Only the part of the river on screen is searched: zoom out for more. Keep away from the water below a dam: it can rise suddenly when gates open.</p>`;
    return;
  }
  if (near_.river.length) setNear(near_.list);
  const k = h.poi?.layer === 'spot' ? h.poi.props.k : h.poi?.layer === 'osm' && /peak|volcano/.test(h.poi.props.class || '') ? 'peak' : null, group = k ? KIND[k]?.[1] : null;
  if (!group && !gated(h).length) return;
  if (!group) { box.innerHTML = permitHTML(h, 'park'); return; }
  const say = (stations, airport, spots) => {
    planList = spots;
    box.innerHTML = `<h3 class="sh-h">How to get there</h3><div class="rows">
      ${stations?.[0] ? htmlRow('#1f2937', 'Nearest station', esc(stations[0].props.name || 'Station'), `About ${fmtDist(stations[0].d * 1000)} in a straight line`) : ''}
      ${airport?.[0] ? htmlRow('#0369a1', 'Nearest airport', esc(airport[0].props.name || 'Airport'), `About ${fmtDist(airport[0].d * 1000)} in a straight line`) : ''}
      ${htmlRow('#1d4ed8', 'By road', 'Press Directions above', group === 'hike' ? 'The route ends where the road does; the rest is on foot' : 'For the distance, time and turns')}</div>
      ${permitHTML(h, k)}
      ${spots.length ? `<h3 class="sh-h">Also near here</h3><ul class="near">${spots.map(spotRow).join('')}</ul>` : ''}`;
  };
  say(null, null, []);
  const [st, ap, sp] = await Promise.all([
    BY.rail ? nearestIn(BY.rail, 9, h.ll, p => p.kind !== 'metro', 150).catch(() => []) : [],
    BY.airport ? nearestIn(BY.airport, 7, h.ll, p => ['international', 'scheduled'].includes(p.kind), 400).catch(() => []) : [],
    BY.spot ? nearestIn(BY.spot, 10, h.ll, p => KIND[p.k]?.[1] === group && p.fid !== h.poi.fid, 25, 9).catch(() => []) : []]);
  if (my === sheetSeq && here === h && $('#planBox')) say(st, ap, sp.filter(p => p.d > 0.05).slice(0, 8).map(p => ({ layer: 'spot', fid: p.id, props: p.props, ll: { lng: p.lng, lat: p.lat }, d: p.d })));
}
function permitHTML(h, k) {   // is a permit needed, and where to get it (web/guides.js)
  const G = window.GUIDE, state = norm(h.hits.state?.props.name || ''), india = isIndia(h.hits), park = gated(h)[0], hills = ['hike'].includes(KIND[k]?.[1]) || k === 'falls' || (k === 'park' && (!!park || !inTown(h.env)));   // not for a city park
  if (!G) return '';
  const link = (u, t) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`, out = [];
  const near = ([x, y, km]) => Math.hypot((x - h.ll.lng) * Math.cos(y * Math.PI / 180), y - h.ll.lat) * 111.3 <= km, abroad = (G.world || []).find(x => x.name.test(h.title) && near(x.at));   // the same name elsewhere is another place
  if (abroad) out.push(`${esc(abroad.text)} ${link(abroad.url, abroad.site)}`);
  const sp = G.special.find(x => x.name.test(h.title)), tr = india && hills ? Object.entries(G.trek).find(([n]) => state.includes(n))?.[1] : null, en = india ? Object.entries(G.entry).find(([n]) => state.includes(n))?.[1] : null;
  if (sp) out.push(`${esc(sp.text)} ${link(sp.url, sp.site)}`);
  if (en) out.push(`Indian citizens from other states need an Inner Line Permit to enter this state. ${link(en[0], en[1])}. Foreign visitors have their own rules: check before you travel.`);
  if (tr) out.push(`${esc(tr.text)}${tr.url ? ` ${link(tr.url, tr.site)}` : ''}`);
  if (!tr && !abroad && hills) out.push(park ? `This spot is inside a protected area${park.name ? ` (${esc(park.name)})` : ''}. ${india ? 'Entry usually needs a ticket or permit: ask the park or forest office first.' : 'Some ask for a ticket or a permit: check the official site before you go.'}`
    : india ? 'If the way goes through a reserve forest, ask the local forest range office for permission first.' : 'Parks and reserves may need a ticket or permit: check the official site of the park or region.');
  if (hills) out.push('Before you set out: carry ID, water and a torch, start early, tell someone your plan, and save this area for offline use (Layers → Offline). SOS shows the local emergency numbers.');
  return out.length ? `<h3 class="sh-h">Permission and safety</h3><ul class="tips">${out.map(t => `<li>${t}</li>`).join('')}</ul><p class="note">Rules, seasons and fees change, and trails close in ${india ? 'the monsoon' : 'bad weather'} or fire season. Checked ${esc(G.checked)}: the official site has the last word.</p>` : '';
}

/* ------------------------------------------------------------------ about a place: Wikipedia, Wikidata, weather (about.js asks, this draws) */
const lookUp = () => !!window.ABOUT && store.get('about', true);   // the switch in the menu
const myLang = () => { const l = store.get('lang', null) || (navigator.language || 'en').split('-')[0]; return ABOUT.LANGS[l] ? l : 'en'; };
const out = (url, text) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>`;
const PLAIN = /^(address|street|house|residential|shop|grocery|supermarket|clothing_store|convenience|alcohol_shop|bakery|butcher|restaurant|fast_food|cafe|bar|beer|ice_cream|food_court|bus|bus_stop|atm|bank|fuel|charging_station|pharmacy|chemist|doctors|dentist|clinic|parking|toilets|building|playground|pitch|post|post_office|laundry|hairdresser|car|bicycle|waste_basket|drinking_water|gate|entrance)$/;
const factRow = r => htmlRow('#64748b', r.k, /^https?:/.test(r.url) ? out(r.url, r.v) : r.url ? `<a href="${esc(r.url)}">${esc(r.v)}</a>` : esc(r.v), r.small);   // a web page opens beside the app, a phone number or e-mail address in its own app
const unescaped = s => { try { return decodeURIComponent(s); } catch { return s; } };   // a stray % in a link that someone typed
function subjects(h) {   // what an article can be about: the place itself, then the areas around it. q = Wikidata number, if known
  const list = [], p = h.poi?.props || {};
  const add = (name, kind, x) => { if (name && !list.some(o => (o.q && o.q === ABOUT.qid(x.q)) || (norm(o.name) === norm(name) && o.kind === kind))) list.push({ name, kind, ...x, q: ABOUT.qid(x.q) }); };
  if (h.poi) {
    const wiki = /^https?:\/\/([a-z-]+)\.(?:m\.)?wikipedia\.org\/wiki\/([^?#]+)/.exec(p.wiki || ''), title = wiki && unescaped(wiki[2]).replace(/_/g, ' ');
    if (!(h.poi.layer === 'osm' && (!p.name || PLAIN.test(p.class || '') || PLAIN.test(p.subclass || '')))) add(p.name, poiKind(h.poi), { q: p.q || p.wd, title: title || p.title, lang: wiki?.[1] || p.lang, place: true });
  } else if (h.river) add(h.river, 'River', { place: true });
  const top = topOf(h.hits), area = id => { for (const { props: a } of id === 'town' ? townsOf(h.hits) : h.hits[id] ? [h.hits[id]] : []) add(a.name, rowName(id, a), { q: a.wd, id }); };
  if (top && top !== 'country') area(top);
  if (ABOUT.qid(h.hits.hood?.props.wd)) area('hood');
  ['town', 'taluk', twice(h) ? '' : 'district', 'state'].forEach(area);
  if (!list.length && h.hits.country) add(h.hits.country.props.name, 'Country', { q: h.hits.country.props.wd, brief: true });   // the Vatican, Gibraltar: the country is all there is
  return list;
}
async function aboutOf(s, ll, lang) {   // everything about one of them, or null
  const hit = s.q ? null : s.title ? { lang: ABOUT.LANGS[s.lang] ? s.lang : 'en', title: s.title } : await ABOUT.seek(s.name, ll, lang);   // no number: by its title, or an article near the spot with its name
  let first = hit && !hit.q ? await ABOUT.page(hit.lang, hit.title) : null;
  s.q ||= ABOUT.qid(hit?.q || first?.q);
  const e = s.q && await ABOUT.entity(s.q, lang, s.brief);
  if (!e) { first ||= hit && await ABOUT.page(hit.lang, hit.title); return first ? { page: first, rows: [], langs: [first.lang] } : null; }
  const art = ABOUT.article(e, lang);
  const [page, rows] = await Promise.all([art ? ABOUT.page(art.lang, art.title) : null, s.brief ? [] : ABOUT.facts(e, lang)]);   // brief: a country, whose card has its own facts
  return page || rows.length ? { page: page || first, rows, langs: ABOUT.readable(e), q: s.q, say: ABOUT.word(e.descriptions, lang), guide: ABOUT.guide(e, lang), gallery: s.brief ? '' : ABOUT.gallery(e) } : null;
}
function aboutHTML(h, i, a) {
  const s = h.subjects[i], p = a?.page, rows = s.brief ? [] : a?.rows, chips = h.subjects.length > 1 || (h.hits.country && !s.brief) ? `<div class="chips see about" role="group" aria-label="About which place">${h.subjects.map((x, j) => `<button data-about="${j}" aria-pressed="${j === i}"><span>${esc(x.name)}<small>${esc(x.kind)}</small></span></button>`).join('')}${h.hits.country ? `<button data-about="country" aria-pressed="false"><span>${esc(h.hits.country.props.name)}<small>Country</small></span></button>` : ''}</div>` : '';
  const body = a === undefined ? '<div class="hold">Looking it up on Wikipedia…</div>'
    : !a ? `<p class="note">${navigator.onLine === false ? 'This needs a connection.' : `No article found about ${esc(s.name)}.`} ${navigator.onLine === false ? '' : out(`https://${myLang()}.wikipedia.org/wiki/Special:Search?search=${encodeURIComponent(s.name)}`, 'Search Wikipedia')}</p>`
    : `<div class="wiki">${p?.pic ? `<a class="pic" href="${esc(p.pic.page)}" target="_blank" rel="noopener" aria-label="Picture: author and licence on Wikimedia Commons"><img src="${esc(p.pic.src)}" alt="" width="${+p.pic.w}" height="${+p.pic.h}"></a>` : ''}
      ${p?.text || a.say ? `<p${p?.text ? ` lang="${esc(p.lang)}" dir="auto"` : ''}>${esc(p?.text || a.say)}</p>` : ''}</div>
      <div class="read">${p ? out(p.url, 'Read more on Wikipedia') : ''}${p && a.langs.length > 1 ? `<label>in <select data-lang aria-label="Language of the article">${a.langs.map(l => `<option value="${l}"${l === p.lang ? ' selected' : ''}>${esc(ABOUT.LANGS[l])}</option>`).join('')}</select></label>` : ''}${a.guide ? out(a.guide, 'Travel guide (Wikivoyage)') : ''}${a.gallery ? out(a.gallery, 'More photos') : ''}</div>
      ${rows.length ? `<div class="rows facts">${rows.map(factRow).join('')}</div>` : ''}
      <p class="note">${p ? 'Text: Wikipedia (CC BY-SA 4.0). ' : ''}${a.q && rows.length ? `Facts: ${out(`https://www.wikidata.org/wiki/${a.q}`, 'Wikidata')}. ` : ''}${p?.pic ? `Picture: ${out(p.pic.page, 'author and licence')}. ` : ''}Written by volunteers.</p>`;
  return `<h3 class="sh-h">About ${esc(s.name)}</h3>${chips}${body}`;
}
async function fillAbout(my, pick = null) {   // pick: a chosen one; otherwise the first that has an article
  const h = here, box = () => (my === sheetSeq && here === h ? $('#aboutBox') : null);
  if (!h || !box()) return;
  h.subjects ||= subjects(h);
  if (!h.subjects.length) return void (box().innerHTML = '');
  const turn = h.aboutTurn = (h.aboutTurn || 0) + 1, lang = myLang();
  const show = (i, a) => { h.about = aboutHTML(h, i, a); const b = box(); if (b) b.innerHTML = h.about; };
  show(pick ?? 0);
  for (let i = pick ?? 0; i < h.subjects.length; i++) {
    const a = await aboutOf(h.subjects[i], h.ll, lang).catch(e => { console.warn('about', e); return null; });
    if (!box() || turn !== h.aboutTurn) return;
    if (a || pick != null) return show(i, a);
  }
  show(0, null);
}
let aboutSeen = null;
function watchAbout(my) {   // asked only when it is about to come into view: most taps are for the borders
  aboutSeen?.disconnect();
  const box = $('#aboutBox'), h = here;
  if (!box || !lookUp()) return;
  if (h.about) return watchShots(my);
  const go = () => setTimeout(() => { if (my === sheetSeq && here === h && lookUp()) { fillAbout(my).finally(() => watchShots(my)); if ($('#quakeRow')) fillQuakes(my); } }, 250);   // not for a tap that is followed by another
  if (h.poi || !('IntersectionObserver' in window)) return go();
  aboutSeen = new IntersectionObserver(l => { if (l.some(x => x.isIntersecting)) { aboutSeen.disconnect(); go(); } }, { root: $('#sheetBody'), rootMargin: '0px 0px 160px 0px' });
  aboutSeen.observe(box);
}
let shotsSeen = null;
function watchShots(my) {   // the photos come when someone reads on below the article
  shotsSeen?.disconnect();
  const box = $('#shotBox'), h = here;
  if (my !== sheetSeq || !box || !lookUp() || h.shots !== undefined) return;
  if (!('IntersectionObserver' in window)) return void fillShots(my);
  shotsSeen = new IntersectionObserver(l => { if (l.some(x => x.isIntersecting)) { shotsSeen.disconnect(); fillShots(my); } }, { root: $('#sheetBody'), rootMargin: '0px 0px 120px 0px' });
  shotsSeen.observe(box);
}
async function fillShots(my) {
  if (!lookUp()) return;
  const h = here, list = await ABOUT.photos(h.ll).catch(() => null), box = my === sheetSeq && here === h && $('#shotBox');
  if (!box || !list) return;
  box.innerHTML = h.shots = list.length ? `<h3 class="sh-h">Photos around here</h3><ul class="shots">${list.map(x => `<li style="width:${Math.round(Math.max(90, Math.min(230, 132 * x.w / x.h || 132)))}px"><a href="${esc(x.page)}" target="_blank" rel="noopener"><img src="${esc(x.src)}" alt="${esc(x.text)}" loading="lazy"></a><small>${esc([x.by, x.licence].filter(Boolean).join(', '))} · ${fmtDist(x.d * 1000)}</small></li>`).join('')}</ul>
    <p class="note">From Wikimedia Commons, nearest first. Press a photo for its story, author and licence.</p>` : '';
}
/* The usual weather of each month: two small charts with one scale each, every number written out. Asked when the button is pressed. */
const MONTH = i => new Date(Date.UTC(2024, i, 15)).toLocaleDateString('en-GB', { month: 'long', timeZone: 'UTC' });
function climateHTML(c, elev, us) {
  const shift = elev > 0 && Number.isFinite(c.ele) && Math.abs(c.ele - elev) > 100 ? (c.ele - elev) * 0.0065 : 0;   // 6.5 °C colder for every kilometre up
  const m = c.months.map((x, i) => ({ i, hi: x.t + shift + x.range / 2, lo: x.t + shift - x.range / 2, rain: Math.max(0, x.rain), sun: x.sun })), by = k => [...m].sort((a, b) => b[k] - a[k]);
  const deg = v => Math.round(us ? v * 1.8 + 32 : v), wet = v => (us ? (v / 25.4).toFixed(1) : Math.round(v)), t = us ? '°F' : '°C', len = us ? 'inches' : 'mm';
  const [hot, mild] = [by('hi')[0], by('hi')[11]], [warm, cold] = [by('lo')[0], by('lo')[11]], [most, least] = [by('rain')[0], by('rain')[11]], now = new Date().getMonth();
  const y = v => 15 + (hot.hi - v) / Math.max(10, hot.hi - cold.lo) * 70, up = v => v / Math.max(50, most.rain) * 42, mid = i => i * 28 + 14;
  const word = (i, at, s, cls = '') => `<text x="${mid(i)}" y="${at.toFixed(1)}"${cls && ` class="${cls}"`}>${s}</text>`, names = at => m.map(({ i }) => word(i, at, MONTH(i)[0], i === now ? 'now' : 'mo')).join('');
  const bar = (i, from, to, cls) => `<rect class="${cls}" x="${mid(i) - 4}" y="${from.toFixed(1)}" width="8" height="${Math.max(0, to - from).toFixed(1)}" rx="3"/>`;
  const draw = (high, label, body) => `<svg viewBox="0 0 336 ${high}" role="img" aria-label="${esc(label)}">${body}</svg>`;
  const words = [hot.hi - mild.hi < 3 && warm.lo - cold.lo < 3 ? `Much the same all year: about ${deg((hot.hi + mild.hi) / 2)} ${t} by day and ${deg((warm.lo + cold.lo) / 2)} ${t} at night.` : `Hottest in ${MONTH(hot.i)}: ${deg(hot.hi)} ${t} by day, ${deg(hot.lo)} ${t} at night. Coldest in ${MONTH(cold.i)}: ${deg(cold.hi)} ${t} by day, ${deg(cold.lo)} ${t} at night.`,
    `About ${wet(m.reduce((s, x) => s + x.rain, 0))} ${len} of rain and snow a year, most in ${MONTH(most.i)}, least in ${MONTH(least.i)}.`,
    c.sun ? `Sun for solar panels: ${c.sun.toFixed(1)} kWh per m² a day on average, most in ${MONTH(by('sun')[0].i)}.` : ''].filter(Boolean);
  return `<div class="clim"><b>Usual day and night, ${t}</b>${draw(118, `Day and night in ${t}: ${m.map(x => `${MONTH(x.i)} ${deg(x.hi)} and ${deg(x.lo)}`).join(', ')}`, m.map(x => bar(x.i, y(x.hi), Math.max(y(x.lo), y(x.hi) + 4), 't') + word(x.i, y(x.hi) - 4, deg(x.hi)) + word(x.i, Math.max(y(x.lo), y(x.hi) + 4) + 11, deg(x.lo))).join('') + names(114))}
    <b>Rain and snow in a month, ${len}</b>${draw(76, `Rain and snow in ${len}: ${m.map(x => `${MONTH(x.i)} ${wet(x.rain)}`).join(', ')}`, m.map(x => bar(x.i, 58 - up(x.rain), 58, 'r') + word(x.i, 54 - up(x.rain), wet(x.rain))).join('') + names(73))}
    <p>${words.join(' ')}</p><p class="note">Averages${c.from && c.to ? ` of ${esc(c.from)} to ${esc(c.to)}` : ''} for an area about 50 km wide${shift ? ', corrected for the height of this spot' : ''}. Source: ${out('https://power.larc.nasa.gov/', 'NASA POWER')}.</p></div>`;
}
const CLIMATE = '<button class="press" data-act="climate">Climate through the year</button>';
async function fillClimate(my) {
  const h = here, box = () => (my === sheetSeq && here === h ? $('#climBox') : null);
  if (!h || !box() || !lookUp()) return;
  box().innerHTML = '<div class="hold">Looking up the usual weather…</div>';
  const [c, elev] = await Promise.all([ABOUT.climate(h.ll).catch(() => null), h.elev ?? heightAt(h.ll.lng, h.ll.lat, !!h.land).catch(() => null)]);
  if (c) h.clim = climateHTML(c, elev, h.us || h.hits.country?.props.iso2 === 'US');
  const b = box();
  if (b) b.innerHTML = h.clim || `<p class="note">The climate service does not answer. Try again in a minute.</p>${CLIMATE}`;
}
const degrees = (c, us) => `${c} °C${us ? ` (${Math.round(c * 1.8 + 32)} °F)` : ''}`;
function nowText(w, us, diff = true) {   // [main line, small line]; diff: with the time difference
  const t = ABOUT.clock(w.zone), fast = v => (us ? `${Math.round(v * 0.6214)} mph` : `${Math.round(v)} km/h`);
  const wind = w.wind && (w.wave || w.wind.v >= 25 || w.wind.gust >= 50) ? `wind ${fast(w.wind.v)} from the ${w.wind.from}${w.wind.gust >= w.wind.v + 10 ? `, gusts ${fast(w.wind.gust)}` : ''}` : '';   // on land only a strong one
  const waves = w.wave ? [`waves about ${w.wave.h.toFixed(1)} m${w.wave.every ? `, one every ${Math.round(w.wave.every)} s` : ''}`, wind, w.wave.water != null ? `water ${Math.round(w.wave.water)} °C` : '', 'not for navigation'] : [wind];
  return [[t?.text, `${degrees(w.temp, us)}${w.sky ? `, ${w.sky}` : ''}`].filter(Boolean).join(' · '),
    [...waves, diff && t?.diff && `${t.diff} (UTC${w.shift ? `${w.shift < 0 ? '−' : '+'}${Math.floor(Math.abs(w.shift) / 3600)}${w.shift % 3600 ? `:${String(Math.abs(w.shift) % 3600 / 60).padStart(2, '0')}` : ''}` : ''})`, `today ${w.lo} to ${degrees(w.hi, us)}`, w.rain != null ? `chance of rain ${w.rain}%` : '', w.rise && w.set && w.rise !== w.set ? `sun ${w.rise} to ${w.set}` : '', w.uv >= 6 ? `strong sun: UV index ${w.uv}${w.uv >= 11 ? ', extreme' : w.uv >= 8 ? ', very high' : ''}` : '', w.aqi != null ? `air quality ${w.aqi}, ${w.air} (US scale)` : ''].filter(Boolean).join(' · ').replace(/^./, c => c.toUpperCase())];
}
function nowHTML() {
  if (!lookUp() || here?.now === null) return '';
  if (!here?.now) return '<div class="hold">Local time and weather…</div>';
  const us = here.hits.country?.props.iso2 === 'US';
  return `${plainRow('#0284c7', 'Now', ...nowText(here.now, us))}${weekHTML(here.now, us)}<div id="climBox">${here.clim || CLIMATE}</div>${tideHTML(here.coast || here.now, !!here.coast, us)}`;
}
function tideHTML({ tide: t, wave: w }, land, us) {
  if (!t || (!t.next.length && t.range >= 0.3)) return '';
  const len = m => `${m < 0 ? '−' : '+'}${Math.abs(us ? m * 3.2808 : m).toFixed(1)} ${us ? 'ft' : 'm'}`, waves = land && w ? `Waves about ${w.h.toFixed(1)} m${w.water != null ? `, water ${Math.round(w.water)} °C` : ''} · ` : '';
  if (t.range < 0.3) return plainRow('#0369a1', 'Tide', 'Hardly any', `${waves}The sea rises and falls by less than ${us ? 'a foot' : '30 cm'} here`);
  return htmlRow('#0369a1', 'Tide', t.next.map(x => `${x.high ? 'High' : 'Low'} water ${x.day ? `${x.day} ` : ''}${x.time}, ${len(x.m)}`).join('<br>'),
    `${waves}Heights from the average level of these days. From a model of the oceans: in harbours and river mouths the times can differ by an hour. Not for navigation`);
}
function weekHTML(w, us) {   // the next six days; degrees as people there count them
  const deg = c => (us ? Math.round(c * 1.8 + 32) : c), name = (d, style) => new Date(`${d}T12:00Z`).toLocaleDateString('en-GB', { weekday: style, timeZone: 'UTC' });
  return w.days?.length ? `<ul class="week" aria-label="The next days">${w.days.map(x => `<li><b>${name(x.day, 'short')}</b><i role="img" aria-label="${esc(x.sky)}">${x.icon}</i><span>${deg(x.hi)}°<small> ${deg(x.lo)}°</small></span><small>${x.rain == null ? '' : `${esc(x.rain)}%`}</small></li>`).join('')}</ul>` : '';
}
async function fillQuakes(my) {
  const h = here, q = await ABOUT.quakes(h.ll).catch(() => null), box = my === sheetSeq && here === h && $('#quakeRow');
  if (!box || !q) return;
  const date = new Date(`${q.day}T12:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  box.innerHTML = h.quake = htmlRow('#b45309', 'Earthquakes', out(q.url || 'https://earthquake.usgs.gov/', `Magnitude ${q.mag.toFixed(1)} on ${date}`), `${q.place} · ${q.n === 1 ? 'the only one' : `the strongest of ${q.more ? `${q.n} or more` : q.n}`} of magnitude 4 and above within 100 km in twelve months (US Geological Survey)`);
}
function fillNow(my) {
  const h = here;
  if (!lookUp() || h.now !== undefined) return;
  setTimeout(async () => {
    if (my !== sheetSeq || here !== h) return;
    const show = () => { const row = my === sheetSeq && here === h && $('#nowRow'); if (row) row.innerHTML = nowHTML(); };
    h.now = await ABOUT.weather(h.ll, !h.land).catch(() => null);
    show();
    if (!h.now || !h.land || !(await h.envP)?.coast || my !== sheetSeq) return;
    h.coast = await ABOUT.marine(h.ll, h.now.shift).catch(() => null);   // on land beside the sea
    if (h.coast) show();
  }, 250);
}
async function findFamous(at) {   // Nearby: places with a Wikipedia article
  const my = near_.seq, color = CATS[0][3];
  const list = await ABOUT.around(at.ll, myLang(), 10000, 50).catch(() => null);
  if (my !== near_.seq || $('#panel').hidden || $('#panel h2')?.textContent !== 'Nearby') return;
  if (!list) return nearPanel('<div class="warn"><b>Couldn’t load the places</b><small>Check your connection and try again in a minute.</small></div>');
  setNear(list.map(x => ({ poi: { layer: 'wiki', fid: 0, props: { name: x.title, title: x.title, lang: x.lang, q: x.q, about: x.about }, ll: x.ll }, d: x.d * 1000, color })));
  nearPanel(list.length ? `<p>Around ${esc(at.who)}, nearest first. They are marked on the map too.</p><ul class="near famous">${list.map((x, i) => `<li><button data-near="${i}">${x.pic ? `<img src="${esc(x.pic)}" alt="" loading="lazy">` : '<i class="nopic"></i>'}<span>${esc(x.title)}<small>${esc(x.about)}</small></span><b>${fmtDist(x.d * 1000)}</b></button></li>`).join('')}</ul>
    <p class="note">Places with an article in the ${esc(ABOUT.LANGS[myLang()])} Wikipedia within 10 km. Pictures: Wikimedia Commons (author and licence on each article).</p>`
    : `<p>No article about a place within 10 km of ${esc(at.who)} in the ${esc(ABOUT.LANGS[myLang()])} Wikipedia.</p>`);
  nearFit(at.ll, near_.list);
}

/* ------------------------------------------------------------------ countries of the world: facts and a quiz */
let ctry = null;
const countries = () => (ctry ||= getJSON('countries.json').catch(e => { ctry = null; throw e; }));
const flag = c => (/Windows/.test(navigator.userAgent) ? '' : String.fromCodePoint(...[...c].map(x => 0x1f1a5 + x.charCodeAt(0))));   // Windows draws letters instead of flags
async function countryOf(name) { const n = norm(name); return !n ? null : (await countries().catch(() => [])).find(c => [c.m, c.n, c.o].some(x => norm(x) === n)) || null; }
function countryHTML(c) {
  const row = (k, v, small = '') => (v ? htmlRow('#334155', k, v, small) : ''), num = n => Number(n).toLocaleString(NUM);
  const pop = c.pop ? (c.pop >= 1e7 ? `${(c.pop / 1e6).toFixed(0)} million` : c.pop >= 1e6 ? `${(c.pop / 1e6).toFixed(1)} million` : num(c.pop)) : '';
  return `<div class="rows">${row('Capital', esc(c.cap))}${row('Population', pop, c.py ? `Estimate for ${c.py}` : '')}${row('Area', c.area ? `${num(c.area)} km²` : '')}${row('Region', esc([c.s, c.r].filter((x, i, a) => x && a.indexOf(x) === i).join(', ')))}
    ${row('Languages', esc(c.lang.join(', ')))}${row('Currency', esc(c.cur.join(', ')))}${row('Calling code', esc(c.tel))}${row('Country codes', `${esc(c.c)}, ${esc(c.a)}`, 'ISO 3166, as forms ask for them')}${row('Official name', esc(c.o))}
    ${row('Neighbours', c.nb.length ? `<span class="nbs">${c.nb.map(a => `<button data-country="${esc(a)}">${esc(ctryName(a))}</button>`).join('')}</span>` : c.sea ? 'None by land' : '')}</div>
    ${lookUp() ? '<div id="aboutBox"><div class="hold"></div></div>' : ''}<div id="sightBox"></div><div id="inBox"></div><div id="factBox"></div>
    <div class="actions"><button data-act="countries">${ICON.flag}All countries and quiz</button></div>`;
}
let ctryFacts = null;
const dayFiles = {};   // power.json, holidays.json, rates.json: made when the site is published (pipeline/spots.py, today.py); the card does without one that is missing
const daily = name => (dayFiles[name] ||= getJSON(`${name}.json`).catch(() => { dayFiles[name] = null; return null; }));
const shortDate = d => new Date(`${d}T12:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
function nextHolidays(list, zone) {   // the next four, a line each
  let today;
  try { today = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()); } catch { today = new Date().toISOString().slice(0, 10); }
  const next = (list || []).filter(([d]) => d >= today).slice(0, 4);
  return next.length ? next.map(([d, n]) => `${d === today ? 'Today' : shortDate(d)}: ${n}`) : null;
}
/* The person's own country, for money, visas and embassies: by the time zone of the first visit, since a traveller's phone soon shows the time of the
   country visited. Else a guess from the language's region (en-GB), which is not kept and never used for SOS. The menu can change it. */
let home = store.get('home', undefined);
const firstZone = store.get('zone', '') || ZONE;
store.set('zone', firstZone);
function homeCode(all, sure) {   // all: the facts of every country ({} if they did not arrive). sure: '' rather than a guess
  if (home) return home;
  const same = z => { try { return new Intl.DateTimeFormat('en', { timeZone: z }).resolvedOptions().timeZone; } catch { return z; } }, codes = Object.keys(all);   // Asia/Calcutta is Asia/Kolkata
  const zones = c => [all[c].tz, ...(all[c].zs || [])].filter(Boolean), mine = codes.length && same(firstZone), speaks = re => (navigator.languages || []).some(l => re.test(l));
  let code = codes.find(c => zones(c).includes(firstZone)) || codes.find(c => zones(c).some(z => same(z) === mine)), certain = !!code;
  if (code === 'RS') { if (speaks(/^sq\b|-XK$/i)) code = 'XK'; else certain = speaks(/^sr\b|-RS$/i); }   // phones in Kosovo have Serbia's time zone
  if (code === 'IS') certain = speaks(/^is\b|-IS$/i);   // Firefox gives Iceland's when it hides where it is
  if (certain) { home = code; store.set('home', code); return code; }
  return sure ? '' : code || (navigator.languages || []).map(l => /-([A-Z]{2})$/.exec(l)?.[1]).find(Boolean) || 'US';
}
/* Embassies and consulates (OpenStreetMap, by way of pipeline/spots.py). missions/IN.json = {"JP": [[name, kind, lng, lat, phone, website, city], …]}:
   where India is represented, embassies first; kind e embassy, c consulate, h honorary consulate */
const missionFiles = {}, demonym = code => { const c = ctryList.find(x => x.c === code); return c?.dm || c?.n || ''; };
const missionsOf = code => (/^[A-Z]{2}$/.test(code || '') ? missionFiles[code] ||= getJSON(`missions/${code}.json?v=${SV}`).catch(() => { missionFiles[code] = null; return null; }) : Promise.resolve(null));
let missionList = [];   // those on the card, for its buttons
const digits = tel => tel.replace(/^(\+.*)\(0\)/, '$1').replace(/[^\d+]/g, '');   // +49 (0)30 …: the 0 is not dialled from abroad
const dialled = tel => `<a href="tel:${esc(digits(tel))}">${esc(tel)}</a>`;
function missionRow(label, list, small) {
  if (!list?.length) return '';
  const at = missionList.push(...list) - list.length, li = ([name, , , , tel, url, town], i) => `<li${i > 2 ? ' hidden' : ''}><button data-mission="${at + i}">${esc(name)}</button>${[town && !norm(name).includes(norm(town)) ? esc(town) : '', tel ? dialled(tel) : '', /^https?:\/\//.test(url) ? out(url, 'Website') : ''].filter(Boolean).map(x => `<span>${x}</span>`).join('')}</li>`;
  return htmlRow('#334155', label, `<ul class="missions">${list.map(li).join('')}</ul>${list.length > 3 ? `<button class="press" data-act="missions">Show all ${list.length}</button>` : ''}`, small);
}
function openMission([name, , lng, lat, tel, url]) {
  const ll = { lng, lat }, rows = `${tel ? htmlRow('#64748b', 'Phone', dialled(tel)) : ''}${/^https?:\/\//.test(url) ? htmlRow('#64748b', 'Website', out(url, url.replace(/^https?:\/\/(www\.)?|\/$/g, '').slice(0, 48))) : ''}`;
  map?.flyTo({ center: ll, zoom: Math.max(map.getZoom(), 15) });
  showHere(ll, { poi: { layer: 'osm', fid: 0, props: { name, class: 'diplomatic', subclass: 'diplomatic' }, ll }, keepView: true, more: rows && `<div class="rows facts">${rows}</div>${MORE_BTN}` });
}
async function nearestMission(hits, ll) {   // for SOS: the nearest office of the person's own country in the country where they are, if it has a phone number
  const cc = hits.country?.props.iso2;
  if (!cc || (!home && firstZone === ZONE)) return null;   // never abroad as far as we know
  await countries();   // for the word "Indian"
  const mine = homeCode(await countryFacts(), true), own = mine && mine !== cc ? (await missionsOf(mine))?.[cc] : null;
  const m = (own || []).filter(x => x[4] && x[1] !== 'h' && x[1] !== 'm').sort((a, b) => distKm(ll, { lng: a[2], lat: a[3] }) - distKm(ll, { lng: b[2], lat: b[3] }))[0];
  return m ? { of: mine, name: m[0], tel: m[4], town: m[6], km: distKm(ll, { lng: m[2], lat: m[3] }) } : null;
}
function rateText(c, money, all) {   // ["100 JPY = 57.5 INR", "1 INR = 1.74 JPY · 1 Jan"]
  const usd = money?.usd || {}, a = c.cu?.find(x => usd[x]), b = [ctryList.find(x => x.c === homeCode(all))?.cu?.[0], 'USD', 'EUR'].find(x => x && x !== a && usd[x]);
  if (!usd[a] || !b) return null;
  const r = usd[b] / usd[a], fig = x => Number(x.toPrecision(3)).toLocaleString(NUM, { maximumSignificantDigits: 3 });
  const line = (x, from, to) => { const n = x >= 1 ? 1 : 10 ** Math.ceil(-Math.log10(x)); return `${n.toLocaleString(NUM)} ${from} = ${fig(n * x)} ${to}`; };
  return [line(r, a, b), `${line(1 / r, b, a)} · mid-market rate of ${shortDate(money.date)}`];
}
/* the best-known places of a country, a state, or a district of India (sights/*.json from pipeline/spots.py) */
const areaKey = s => norm(String(s || '').replace(/\band\b|&/gi, ' '));   // as file_key() in spots.py
async function fillSights(my, file, part, who) {
  const list = ((await getJSON(`sights/${file}.json?v=${SV}`).catch(() => null))?.[part] || []).map(([name, k, lng, lat, fid, q, i, z]) => ({ layer: 'spot', fid, ll: { lng, lat }, props: { name, k, q, i, z } }));
  const box = my === sheetSeq && $('#sightBox');
  if (!box || !list.length) return;
  planList = list;
  box.innerHTML = `<h3 class="sh-h">Famous places in ${esc(who)}</h3><div class="chips see about" role="group" aria-label="Famous places in ${esc(who)}">${list.map((x, i) => `<button data-spot="${i}"><span>${esc(x.props.name)}<small>${esc(KIND[x.props.k]?.[0] || 'Place')}</small></span></button>`).join('')}</div>`;
}
const PLUG = { A: 'two flat pins', B: 'two flat pins and a round one', C: 'two thin round pins', D: 'three round pins', E: 'two round pins and a hole', F: 'two round pins, clips at the sides', G: 'three flat pins, British', H: 'three pins, Israeli', I: 'slanted flat pins',
  J: 'three round pins, Swiss', K: 'three pins, Danish', L: 'three round pins in a row', M: 'three big round pins', N: 'three round pins, Brazilian' };
const countryFacts = () => (ctryFacts ||= getJSON('country_facts.json').catch(() => { ctryFacts = null; return {}; }));
function factsHTML(c, f, live) {   // live: {now, lead} as they arrive
  const row = (k, v, small = '', color = '#334155') => (v ? htmlRow(color, k, esc(v), small) : ''), fig = (k, v, unit = '') => (v ? row(k, `${v[0]}${unit}`, v[1] ? `In ${v[1]}` : '') : '');
  const part = (title, rows) => (rows.some(Boolean) ? `<h3 class="sh-h">${title}</h3><div class="rows facts">${rows.join('')}</div>` : '');
  const t = f.tz ? window.ABOUT?.clock(f.tz) : null, turn = f.tz ? window.ABOUT?.shift(f.tz) : null, w = live.now, us = c.c === 'US', big = n => (n >= 1e6 ? `${(n / 1e6).toFixed(1)} million` : Number(n).toLocaleString(NUM));
  return part(`In ${esc(c.cap || c.n)} now`, [row('Local time', t?.text, [t?.diff, f.tzn ? `the country has ${f.tzn} time zones` : ''].filter(Boolean).join(' · ').replace(/^./, x => x.toUpperCase()), '#0284c7'), turn ? row('Clocks change', turn.day, `They go ${turn.by > 0 ? 'forward' : 'back'} by ${Math.abs(turn.by) % 60 ? `${Math.abs(turn.by)} min` : `${Math.abs(turn.by) / 60} h`}`, '#0284c7') : '', w ? row('Weather', `${degrees(w.temp, us)}${w.sky ? `, ${w.sky}` : ''}`, nowText(w, us, false)[1], '#0284c7') + weekHTML(w, us) + `<div id="climBox">${here?.clim || CLIMATE}</div>` : ''])
    + part('Good to know', [row('Traffic', f.side ? `Drives on the ${f.side}` : ''), row('Emergency', live.sos), row('Electricity', live.power?.[1] ? `${live.power[1]} volts` : '', live.power?.[0] ? `Plug type${live.power[0].length > 1 ? 's' : ''} ${[...live.power[0]].map(t => `${t} (${PLUG[t]})`).join(', ')}` : ''), live.free ? htmlRow('#334155', 'Public holidays', live.free.map(esc).join('<br>'), 'For the whole country; regions may have more') : '', row('Exchange rate', ...(live.rate || [''])), live.visa || '', live.there || '', live.here || '', live.advice || '', row('National day', f.hol), row('Internet', f.tld, f.net ? `${f.net[0]} of the people are online (${f.net[1]})` : ''), row('World Heritage', f.whs ? `${f.whs} site${f.whs === 1 ? '' : 's'}` : '')])
    + part('Government', [row('Head of state', live.lead?.head), row('Head of government', live.lead?.gov), live.lead?.site ? htmlRow('#334155', 'Official website', out(live.lead.site, live.lead.site.replace(/^https?:\/\/(www\.)?|\/$/g, '').slice(0, 48))) : '', row('System', f.gov), row('Parliament', f.leg), row('Divided into', f.adm), row('Voting', f.vote), row('Independence', f.ind)])
    + part('Land and climate', [row('Climate', f.cli), row('Land', f.ter), row('Highest point', f.hi), row('Lowest point', f.lo), row('Coast', f.coast), fig('Forest', f.forest, ' of the land'), row('Natural hazards', f.haz)])
    + part('People', [row('Largest cities', f.cities?.map(([n, x]) => `${n} ${big(x)}`).join(', '), f.cities ? 'With their suburbs, 2023' : ''), fig('Live in cities', f.urb), fig('Life expectancy', f.life, ' years'), fig('Median age', f.med, ' years'), fig('Can read and write', f.lit), row('Religions', f.rel)])
    + part('Economy', [fig('GDP per person', f.gdp, ' a year'), fig('Whole economy (GDP)', f.gdpt), fig('Inflation', f.infl), fig('Unemployment', f.job), row('Industries', f.work), row('Farming', f.farm), row('Exports', f.exp, f.buy ? `Mostly to ${f.buy}` : '')])
    + part('More', [row('Name', f.ety), row('Anthem', f.song), row('Symbols', f.sym)])
    + `<p class="note">Facts: CIA World Factbook, last edition (January 2026)${live.lead ? `; heads of state and government: ${out(`https://www.wikidata.org/wiki/Q${f.q}`, 'Wikidata')}` : ''}${w ? `; weather: ${out('https://open-meteo.com/', 'Open-Meteo.com')}` : ''}. GDP per person is in US dollars, adjusted for local prices.</p>`;
}
async function fillFacts(c, my) {
  const [all, em, volts, free, money, trips] = await Promise.all([countryFacts(), emergencyNumbers().catch(() => null), ...['power', 'holidays', 'rates', 'advice'].map(daily)]), f = all[c.c];
  if (my !== sheetSeq || !$('#factBox')) return;
  if (!f) return void $('#aboutBox')?.remove();
  const nums = em?.numbers?.[c.c], live = { power: volts?.[c.c], free: nextHolidays(free?.[c.c], f.tz), rate: rateText(c, money, all), sos: [...new Set(nums || [])].slice(0, 4).map(n => `${n}${em.labels?.[c.c]?.[n] ? ` ${em.labels[c.c][n].toLowerCase()}` : ''}`).join(', ') };
  const mine = homeCode(all), own = ctryList.find(x => x.c === mine), who = mine !== c.c && own?.dm, [slug, day] = trips?.[c.c] || [];
  if (who) live.visa = htmlRow('#334155', 'Visa', out(`https://en.wikipedia.org/wiki/Special:Search?go=Go&search=${encodeURIComponent(`Visa requirements for ${who} citizens`)}`, `Rules for ${who} citizens`), 'A list on Wikipedia: ask the embassy before you book');
  if (who) {   // both ways: who helps you there, and where to ask for a visa before you go
    missionList = [];
    Promise.all([missionsOf(mine), missionsOf(c.c)]).then(([ours, theirs]) => {
      live.there = missionRow(`${who} embassy`, ours?.[c.c], `In ${c.n}, from OpenStreetMap: call before you go`);
      live.here = missionRow(`${c.dm || c.n} embassy`, theirs?.[mine], `In ${own?.n || mine}, for visas and papers`);
      if (live.there || live.here) draw();
    }).catch(() => {});
  }
  if (slug) live.advice = htmlRow('#334155', 'Travel advice', out(`https://www.gov.uk/foreign-travel-advice/${encodeURIComponent(slug)}`, 'Safety, papers and local laws'), `From the British government${day ? `, last changed on ${shortDate(day)} ${day.slice(0, 4)}` : ''}`);
  const draw = () => { const b = my === sheetSeq && $('#factBox'); if (b) b.innerHTML = factsHTML(c, f, live); };
  draw();
  fillSights(my, c.c, '', c.n); fillInside(my, 'country', c.m || c.n);
  if (!lookUp()) return;
  here = { ll: { lng: (f.at || c.ll || [0, 0])[0], lat: (f.at || c.ll || [0, 0])[1] }, hits: {}, title: c.n, land: true, us: c.c === 'US', subjects: [{ name: c.n, kind: 'Country', q: f.q, brief: true }] };
  watchAbout(my);
  if (f.q) ABOUT.leaders(f.q, myLang()).then(x => { live.lead = x; draw(); }).catch(() => {});
  const at = f.at || c.ll;
  if (at) ABOUT.weather({ lng: at[0], lat: at[1] }).then(x => { live.now = x; draw(); }).catch(() => {});
}
let ctryList = [];
const ctryName = a => ctryList.find(c => c.a === a)?.n || a;
countries().then(l => { ctryList = l; }).catch(() => {});
async function openCountry(code, mapName) {   // by code, or by its name on the map
  const list = await countries().catch(() => null);
  if (!list) return toast('Country facts could not be loaded');
  ctryList = list;
  const c = list.find(x => x.c === code || x.a === code) || await countryOf(mapName);
  if (!c) return toast('No facts for this one yet');
  closePanel();
  const row = c.m ? (await shard(shardKey(norm(c.m))).catch(() => [])).find(r => r.l === 'country' && r.n === c.m) : null;
  if (row) return openFeature('country', row.f, { ...row, ...(c.b ? { b: c.b } : {}) });
  sheetSeq++; select(null); setPin(null);   // a territory the map does not draw as a country of its own
  if (map && c.ll) map.flyTo({ center: c.ll, zoom: 6 });
  openSheet(`<h2 class="sh-title">${esc(c.n)} ${flag(c.c)}</h2>${countryHTML(c)}`);
  fillFacts(c, sheetSeq);
}
async function countriesPanel(q = '') {
  const list = await countries().catch(() => null);
  if (!list) return toast('Country facts could not be loaded');
  ctryList = list;
  openPanel(`<h2>Countries of the world</h2><div class="actions"><button class="primary" data-quiz="capital">Quiz: capitals</button>${flag('IN') ? '<button data-quiz="flag">Quiz: flags</button>' : ''}<button data-quiz="region">Quiz: where is it?</button></div>
    <input id="cFind" type="search" placeholder="Find a country or capital" aria-label="Find a country or capital" value="${esc(q)}"><div id="cList"></div>
    <p class="note">${list.filter(c => c.un).length} members of the United Nations, and other countries and territories as listed by ISO. The list takes no position on disputed places.</p>`);
  const draw = () => {
    const n = norm($('#cFind').value), hit = list.filter(c => !n || norm(`${c.n} ${c.cap} ${c.o}`).includes(n));
    $('#cList').innerHTML = ['Africa', 'Americas', 'Asia', 'Europe', 'Oceania', ''].map(r => { const l = hit.filter(c => (c.r || '') === r || (r === '' && !['Africa', 'Americas', 'Asia', 'Europe', 'Oceania'].includes(c.r)));
      return l.length ? `<h3>${r || 'Other'} (${l.length})</h3><ul class="near">${l.map(c => `<li><button data-country="${c.c}"><em>${flag(c.c)}</em><span>${esc(c.n)}<small>${esc(c.cap || 'No capital')}</small></span></button></li>`).join('')}</ul>` : ''; }).join('') || '<p>No match.</p>';
  };
  $('#cFind').addEventListener('input', draw); draw();
}
const quiz = { kind: '', n: 0, score: 0, ask: null, pool: [] };
function quizStep(el) {
  const { quiz: kind, ans } = el.dataset;
  if (kind === 'list') return countriesPanel();
  if (kind && kind !== 'next') Object.assign(quiz, { kind, n: 0, score: 0, pool: ctryList.filter(c => c.un && c.cap && c.r).sort(() => Math.random() - 0.5) });
  if (ans != null) {
    if (quiz.done) return;
    quiz.done = true;
    const right = quiz.answer, ok = ans === right; quiz.score += ok;
    for (const b of document.querySelectorAll('[data-ans]')) { b.disabled = true; if (b.dataset.ans === right) b.classList.add('right'); else if (b === el) b.classList.add('wrong'); }
    const c = quiz.ask;
    $('#qNote').innerHTML = `<p><b>${ok ? 'Correct!' : 'Not this time.'}</b> ${esc(c.n)} ${flag(c.c)} · capital ${esc(c.cap)} · ${esc(c.s || c.r)}</p><div class="actions"><button class="primary" data-quiz="${quiz.n < 10 ? 'next' : 'end'}">${quiz.n < 10 ? 'Next' : 'See your score'}</button><button data-country="${c.c}">Show on the map</button></div>`;
    return;
  }
  if (kind === 'end') return openPanel(`<h2>Quiz</h2><p class="score"><b>${quiz.score}</b> out of 10</p><div class="actions"><button class="primary" data-quiz="${quiz.kind}">Play again</button><button data-quiz="list">All countries</button></div>`);
  const c = quiz.ask = quiz.pool[quiz.n++], text = { capital: x => x.cap, flag: x => x.n, region: x => x.s || x.r }[quiz.kind];
  quiz.done = false; quiz.answer = text(c);
  const near = quiz.pool.filter(x => x !== c && (quiz.kind === 'region' || x.r === c.r)), wrong = [...new Set([...near, ...quiz.pool].map(text))].filter(t => t !== quiz.answer);
  const picks = [quiz.answer, ...wrong.sort(() => Math.random() - 0.5).slice(0, 3)].sort(() => Math.random() - 0.5);
  openPanel(`<h2>Question ${quiz.n} of 10</h2><p class="ask">${{ capital: `What is the capital of <b>${esc(c.n)}</b>?`, flag: `Whose flag is this? <span class="flag">${flag(c.c)}</span>`, region: `Where in the world is <b>${esc(c.n)}</b>?` }[quiz.kind]}</p>
    <div class="answers">${picks.map(t => `<button data-ans="${esc(t)}">${esc(t)}</button>`).join('')}</div><div id="qNote" aria-live="polite"></div>`);
}

/* ------------------------------------------------------------------ directions: from A to B by road */
// Routes come from FOSSGIS's public OSRM server (OpenStreetMap roads). Its rules: at most one request a second, no heavy
// use, credit with a "fix the map" link. So a route is asked for only when both ends are set, and answers are kept.
const ROUTER = 'https://routing.openstreetmap.de';
const BY_NAME = { car: 'Drive', bike: 'Cycle', foot: 'Walk' };
const dir = { on: false, by: 'car', from: null, to: null, routes: null, pick: 0, seq: 0, field: 'from', choose: null, marks: [], req: { from: 0, to: 0 } };   // an end: {name, ll, mine?, about?}
const dirCache = new Map();
let dirLast = 0;
const endInput = k => $(k === 'from' ? '#dFrom' : '#dTo');

function setDir(on, ends = {}) {
  if (on && measuring) setMeasure(false);
  if (on && views.has('history')) setView('history', false);
  const was = dir.on;
  dir.on = on; dir.choose = null; dir.req.from++; dir.req.to++;   // answers still on their way (GPS, searches) are for the old ends
  $('#dirBar').hidden = !on; $('#top').hidden = on; $('#dList').hidden = true;
  if (on) {
    closePanel(); $('#results').hidden = $('#notice').hidden = true;   // a notice would cover the To box
    setNear([]);
    if (!was) { sheetSeq++; closeSheet(); select(null); setHash({ at: null, sel: null, n: null, poi: null }); }
    Object.assign(dir, ends);
    dirChanged();
  } else {
    dir.seq++; Object.assign(dir, { from: null, to: null, routes: null });
    sheetSeq++; closeSheet(); drawDir();
    setHash({ from: null, to: null, fn: null, tn: null, by: null });
  }
  syncUI();
}
function showEnds() {   // names in the boxes, but never over what someone is typing
  for (const k of ['from', 'to']) if (document.activeElement !== endInput(k)) endInput(k).value = dir[k]?.name || '';
}
function dirHash() {
  const at = e => (e ? `${e.ll.lat.toFixed(5)},${e.ll.lng.toFixed(5)}` : null), nm = e => (e ? (e.mine ? 'Shared location' : e.name) : null);
  setHash({ from: at(dir.from), to: at(dir.to), fn: nm(dir.from), tn: nm(dir.to), by: dir.from || dir.to ? dir.by : null });
}
function dirChanged(move = true) {   // an end or the way of travel changed
  showEnds();
  for (const b of document.querySelectorAll('[data-by]')) b.setAttribute('aria-pressed', b.dataset.by === dir.by);
  dir.routes = null; dir.pick = 0;
  dirHash();
  drawDir();
  if (dir.from && dir.to) return findRoute();
  dir.seq++; sheetSeq++; closeSheet();
  const only = dir.from || dir.to;
  if (only && map && move) map.easeTo({ center: only.ll, zoom: Math.max(map.getZoom(), 9), duration: 600 });
}
function setEnd(k, end) {
  const other = k === 'from' ? 'to' : 'from', busy = document.activeElement === endInput(other);   // the other box is being filled in: leave it alone
  if (!end) return toast('That area is too large to travel to. Pick a town in it, or choose the spot on the map.');
  dir.req[k]++; dir[k] = end; dir.choose = null;
  endInput(k).blur();
  if (!busy) $('#dList').hidden = true;
  dirChanged(!busy);
  if (!dir[other] && !busy && matchMedia('(pointer: fine)').matches) endInput(other).focus();
}

// The point to travel to for a search result. A district or taluk is a large area: its main town (the place of the same
// name inside it) is meant, or, failing that, its middle, and then the sheet says so.
async function endFor(r) {
  if (r.spot) return { name: r.n, ll: { lng: r.spot.lng, lat: r.spot.lat } };
  if (r.poi) return { name: r.n, ll: r.poi.ll };
  const parent = String(r.p || '').split(',')[0].trim(), short = r.d || r.n;
  const name = parent && parent !== short ? `${short}, ${parent}` : short;
  const b = r.b, mid = r.c || [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
  if (Math.abs(mid[0]) > 180 || Math.abs(mid[1]) > 90 || (b && b[2] - b[0] > 180)) return null;   // also a country on both sides of 180°: its "middle" is elsewhere
  if (r.c && !(r.b && ['state', 'district', 'taluk'].includes(r.l))) return { name, ll: { lng: r.c[0], lat: r.c[1] } };
  if (['district', 'taluk'].includes(r.l) && !(r.l === 'district' && r.i)) {   // i: 1 = districts outside India
    const bare = n => norm(String(n).replace(/\(.*?\)|\*/g, '')), wants = [short, ...(r.o || [])].map(bare);   // o: older names (Mysore), which village lists still use
    const rows = (await Promise.all([...new Set(wants.map(shardKey))].map(k => shard(k).catch(() => [])))).flat();
    const inside = c => c && c[0] >= b[0] && c[0] <= b[2] && c[1] >= b[1] && c[1] <= b[3], off = c => (c[0] - mid[0]) ** 2 + (c[1] - mid[1]) ** 2;
    const rank = t => {   // a municipality of that name; one whose name starts with it (Gadag-Betigeri); else a plain village at its seat (Belagavi in Belagavi taluk, Belagavi district)
      const n = bare(t.n), same = wants.includes(n), town = /\((M Corp|M|MC|CMC|TMC|NPP|NP|TP|NN|NAC|CB|MB|CT)\b/i.test(t.n);
      return town && same ? 0 : town && wants.some(w => n.startsWith(w)) ? 1 : same && !/rural/i.test(t.n) && t.p.split(', ').slice(0, r.l === 'taluk' ? 1 : 2).every(x => wants.includes(bare(x))) ? 2 : 9;
    };
    const town = rows.filter(t => t.l === 'village' && inside(t.c) && rank(t) < 9).sort((x, y) => rank(x) - rank(y) || !!x.d - !!y.d || off(x.c) - off(y.c))[0]
      || rows.filter(t => t.l === 'rail' && inside(t.c) && wants.some(w => norm(t.n).startsWith(w))).sort((x, y) => (x.i ?? 9) - (y.i ?? 9) || off(x.c) - off(y.c))[0];
    if (town) return { name, ll: { lng: town.c[0], lat: town.c[1] } };
  }
  if (['state', 'district'].includes(r.l)) {   // outside India: the town of that name inside it
    const t = (await shard(shardKey(norm(short))).catch(() => [])).filter(t => (t.l === 'town' || t.k === 'city') && norm(t.n) === norm(short)).map(t => ({ i: t.i ?? 9, c: t.c || [(t.b[0] + t.b[2]) / 2, (t.b[1] + t.b[3]) / 2] }))
      .filter(t => t.c[0] >= b[0] && t.c[0] <= b[2] && t.c[1] >= b[1] && t.c[1] <= b[3]).sort((x, y) => x.i - y.i)[0];
    if (t) return { name, ll: { lng: t.c[0], lat: t.c[1] } };
  }
  return { name, ll: { lng: mid[0], lat: mid[1] }, about: called(r.l, r.v).toLowerCase().split(' / ')[0].replace(/ \(.*/, '') || 'area' };
}
function setupDir() {
  const ul = $('#dList');
  let list = [], cur = -1, timer, seq = 0;
  const other = () => (dir.field === 'from' ? 'to' : 'from');
  const start = () => [...(dir[other()]?.mine ? [] : [{ go: 'mine', n: 'My location', p: 'Uses GPS' }]), ...(map ? [{ go: 'map', n: 'Choose on the map', p: 'Tap the exact spot' }] : []),
    ...store.get('saved', []).slice(0, 4).map(s => ({ n: s.name, p: `Saved · ${s.sub || ''}`, end: { name: s.name, ll: { lng: s.lng, lat: s.lat } } }))];
  const render = () => {
    ul.innerHTML = list.length ? list.map((r, i) => `<li role="option" id="dOpt${i}" data-i="${i}" aria-selected="${i === cur}"${r.go === 'addr' ? ' class="more"' : ''}>${r.go ? ICON[{ mine: 'pin', map: 'flag', addr: 'near' }[r.go]] : ''}<span>${esc(nameIn(r, endInput(dir.field)?.value))}${r.l ? `<span class="tag" style="background:${tagOf(r).color}">${esc(tagOf(r).label)}</span>` : ''}<small>${esc(r.p || '')}</small></span></li>`).join('') + (list.some(r => r.addr) ? ADDR_FROM : '')
      : '<li class="empty">No matches. Try another spelling, or choose the spot on the map.</li>';
    ul.hidden = false;
    const box = endInput(dir.field);
    box.setAttribute('aria-expanded', 'true');
    cur < 0 ? box.removeAttribute('aria-activedescendant') : box.setAttribute('aria-activedescendant', `dOpt${cur}`);
    ul.children[cur]?.scrollIntoView({ block: 'nearest' });
  };
  const pick = async (r, k = dir.field) => {   // k: the box the result was searched for, which may no longer be the focused one
    const my = ++dir.req[k];
    clearTimeout(timer);
    if (r.go === 'mine') return dirMine(k);
    if (r.go === 'addr') return streets(r.text, k);
    if (r.go === 'map') { dir.choose = k; ul.hidden = true; endInput(k).blur(); if (isPhone()) sizeSheet('peek'); return toast(`Tap the map where you want to ${k === 'from' ? 'start' : 'go'}`); }
    if (dir.field === k) { seq++; ul.hidden = true; }
    const end = r.end || await endFor(r);
    if (my === dir.req[k] && dir.on) setEnd(k, end);
  };
  const find = async (text, k, best) => {   // best: Enter was pressed, so take the first match even if the other box has the focus by now
    const my = ++seq, asked = dir.req[k], res = await search(text).catch(() => []);
    if (!dir.on || (best ? asked !== dir.req[k] : my !== seq)) return;
    if (best && my !== seq && !res?.length) return;
    if (res === null) { list = start(); cur = -1; return render(); }
    // things that can be a destination: not a constituency, police limit or sea zone; one row per place name and area
    const seen = new Set();
    const found = res.filter(r => !['sea', 'ac', 'pc', 'police', 'school', 'panchayat'].includes(r.l) && (r.spot || r.b || r.c) && !seen.has(`${r.n}|${r.p}|${r.l}`) && seen.add(`${r.n}|${r.p}|${r.l}`)).slice(0, 12);
    if (best && found.length) return pick(found[0], k);
    if (best && text.trim().length >= 3) return streets(text, k);
    list = text.trim().length >= 3 && navigator.onLine !== false ? [...found, addrRow(text)] : found; cur = -1;
    render();
  };
  const streets = async (text, k) => {   // ask the address services; the person picks one
    const my = ++seq, asked = dir.req[k];
    list = []; cur = -1; ul.innerHTML = '<li class="empty">Searching streets and addresses…</li>'; ul.hidden = false;
    const res = await findAddress(text);
    if (!dir.on || my !== seq || asked !== dir.req[k]) return;   // a spot on the map was chosen meanwhile, or the ends were swapped
    dir.field = k; list = res || [];
    if (list.length) render(); else ul.innerHTML = addrNone(res);
  };
  for (const k of ['from', 'to']) {
    const input = endInput(k);
    input.addEventListener('focus', () => { clearTimeout(timer); seq++; dir.field = k; input.select(); list = start(); cur = -1; render(); });
    input.addEventListener('input', () => {
      dir.field = k; clearTimeout(timer); seq++; dir.req[k]++;
      if (!input.value) { dir[k] = null; dirChanged(false); list = start(); cur = -1; return render(); }
      timer = setTimeout(() => find(input.value, k), 180);
    });
    input.addEventListener('blur', () => setTimeout(() => {   // a pressed row is handled first
      if (document.activeElement === input) return;
      input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant');
      if (dir[k] && dir.on) input.value = dir[k].name;   // half-typed text never stands for a place it isn't
      if (document.activeElement !== $('#dFrom') && document.activeElement !== $('#dTo')) ul.hidden = true;
    }, 200));
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (!ul.hidden && list.length) { cur = Math.max(0, Math.min(list.length - 1, cur + (e.key === 'ArrowDown' ? 1 : -1))); render(); } e.preventDefault(); }
      else if (e.key === 'Enter') { e.preventDefault(); clearTimeout(timer); if (!ul.hidden && cur >= 0 && list[cur]) pick(list[cur]); else if (input.value && input.value !== dir[k]?.name) find(input.value, k, true); }
      else if (e.key === 'Escape') { clearTimeout(timer); seq++; ul.hidden = true; e.stopPropagation(); }
    });
  }
  ul.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse') e.preventDefault(); });   // keep the box focused until the press is handled
  ul.addEventListener('click', e => { const li = e.target.closest('li[data-i]'); if (li) pick(list[+li.dataset.i]); });
  $('#dSwap').onclick = () => { document.activeElement?.blur(); dir.req.from++; dir.req.to++; [dir.from, dir.to] = [dir.to, dir.from]; ul.hidden = true; dirChanged(); };
  $('#dClose').onclick = () => setDir(false);
  $('#dirBar').addEventListener('click', e => { const b = e.target.closest('[data-by]'); if (b && dir.by !== b.dataset.by) { dir.by = b.dataset.by; dirChanged(); } });
}
const isPhone = () => !isWide();
function dirMine(k) {
  $('#dList').hidden = true; endInput(k).blur();
  if (!navigator.geolocation) return toast('This browser can’t give your location');
  toast('Finding your location…');
  const my = ++dir.req[k];   // typing or picking something else meanwhile wins
  navigator.geolocation.getCurrentPosition(p => { if (dir.on && my === dir.req[k]) setEnd(k, { name: 'My location', mine: true, ll: { lng: p.coords.longitude, lat: p.coords.latitude } }); },
    () => toast('Couldn’t get your location. Type a place, or choose it on the map.'), { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 });
}
// a tapped or dragged-to point: used at once, and named after the village or area it is in when that is known
async function setSpot(k, ll) {
  ll = { lng: ((ll.lng + 540) % 360) - 180, lat: ll.lat };
  const end = { name: `${ll.lat.toFixed(5)}, ${ll.lng.toFixed(5)}`, ll };
  setEnd(k, end);
  const hits = await lookup(ll.lng, ll.lat).catch(() => ({})), top = ['village', 'hood', 'taluk', 'district', 'state'].find(id => hits[id]);
  if (!top || !dir.on || (dir.from !== end && dir.to !== end)) return;
  end.name = `Point in ${hits[top].props.name}`;
  showEnds(); dirHash();
  if (dir.routes && $('.d-sum')) renderDir();
}
function dirTap(e) {
  if (!dir.on) return;
  const k = dir.choose || (!dir.from ? 'from' : !dir.to ? 'to' : null);
  if (k) return setSpot(k, e.lngLat);
  // both ends are set: a tap on a grey line picks that route
  const i = map.queryRenderedFeatures([[e.point.x - 8, e.point.y - 8], [e.point.x + 8, e.point.y + 8]], { layers: ['dir_alt'] })[0]?.properties.i;
  if (i != null) return pickRoute(i);
  toast('Drag A or B to move it, or close Directions to look up a spot');
}

function polyline(str) {   // Google's encoded polyline format, 5 decimals: [[lng, lat], …]
  const out = []; let i = 0, lat = 0, lng = 0;
  const next = () => { let b, shift = 0, v = 0; do { b = str.charCodeAt(i++) - 63; v |= (b & 31) << shift; shift += 5; } while (b >= 32); return v & 1 ? ~(v >> 1) : v >> 1; };
  while (i < str.length) { lat += next(); lng += next(); out.push([lng / 1e5, lat / 1e5]); }
  return out;
}
async function findRoute() {
  const my = ++dir.seq, { from, to, by } = dir;
  const straight = dist([from.ll.lng, from.ll.lat], [to.ll.lng, to.ll.lat]);
  const head = `<h2 class="sh-title">${esc(from.name)} → ${esc(to.name)}</h2>`;
  const say = (what, more) => openSheet(`${head}<div class="warn"><b>${what}</b><small>${more}</small></div><div class="sh-sub">${fmtDist(straight)} in a straight line</div>
    <div class="actions main"><button data-act="dir-again">Try again</button></div>`);
  sheetSeq++;
  openSheet(`${head}<div class="loading">Finding the way by road…</div>`);
  if (straight < 15) return say('Both ends are the same place', 'Choose another start or destination.');
  const long = straight > 400e3, at = e => `${e.ll.lng.toFixed(5)},${e.ll.lat.toFixed(5)}`;   // turn lists of very long routes are huge
  const url = `${ROUTER}/routed-${by}/route/v1/driving/${at(from)};${at(to)}?geometries=polyline&overview=${long ? 'simplified' : 'full'}&steps=${!long}&alternatives=${!long}`;
  let j = dirCache.get(url);
  try {
    if (!j) {
      const wait = dirLast + 1100 - Date.now();
      if (wait > 0) await new Promise(r => setTimeout(r, wait));
      if (my !== dir.seq) return;
      dirLast = Date.now();
      const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 25000);
      const r = await fetch(url, { signal: stop.signal }).finally(() => clearTimeout(timer));
      j = await r.json().catch(() => null);
      if (!j || (!r.ok && j.code !== 'NoRoute' && j.code !== 'NoSegment')) throw new Error(`route ${r.status}`);
      if (dirCache.size > 20) dirCache.delete(dirCache.keys().next().value);
      dirCache.set(url, j);
    }
  } catch (e) {
    console.warn('route', e);
    if (my === dir.seq) say('Couldn’t get the route', navigator.onLine === false ? 'You are offline. Directions need a connection.' : 'The free route service didn’t answer. Wait a moment, then try again.');
    return;
  }
  if (my !== dir.seq) return;
  if (j.code !== 'Ok' || !j.routes?.length) return say('No road route found', 'There may be water, a closed border or an unmapped road between these two places.');
  dir.routes = j.routes.map(r => ({ km: r.distance, sec: r.duration, line: polyline(r.geometry), via: r.legs.map(l => l.summary).filter(Boolean).join(', '), steps: r.legs.flatMap(l => l.steps || []) }));
  dir.snap = j.waypoints.map(w => w.distance); dir.pick = 0; dir.straight = straight;
  renderDir(); drawDir(); fitRoute();
  if (dir.routes[0].km <= 60e3) checkRoute(dir.routes[0]);
}
function pickRoute(i) { if (!dir.routes?.[i]) return; dir.pick = i; renderDir(); drawDir(); if (dir.routes[i].km <= 60e3) checkRoute(dir.routes[i]); }
function fitRoute() {
  if (!map) return;
  const b = bboxOf({ coordinates: dir.routes.flatMap(r => r.line) }), a = freeArea();
  const pad = { top: a.top + 30, left: a.left + 14, right: innerWidth - a.right + 10, bottom: innerHeight - a.bottom + 14 };
  if (pad.top + pad.bottom > innerHeight - 60 || pad.left + pad.right > innerWidth - 60) Object.assign(pad, { top: 20, left: 20, right: 20, bottom: 20 });
  map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: pad, maxZoom: 16, duration: 800 });
}
function drawDir() {   // the lines, and A and B, which can be dragged
  const src = map?.getSource('dir');
  if (src) src.setData({ type: 'FeatureCollection', features: (dir.routes || []).map((r, i) => ({ type: 'Feature', properties: { i, on: i === dir.pick }, geometry: { type: 'LineString', coordinates: r.line } })) });
  dir.marks.forEach(m => m.remove()); dir.marks = [];
  if (!map || !dir.on) return;
  for (const [k, t] of [['from', 'A'], ['to', 'B']]) if (dir[k]) {
    const el = Object.assign(document.createElement('div'), { className: `mark ${t.toLowerCase()}`, textContent: t, title: 'Drag to move' });
    const m = new maplibregl.Marker({ element: el, draggable: true }).setLngLat(dir[k].ll).addTo(map);
    el.addEventListener('click', e => e.stopPropagation());
    m.on('dragend', () => setSpot(k, m.getLngLat()));
    dir.marks.push(m);
  }
}
function fmtTime(sec) {
  const m = Math.max(1, Math.round(sec / 60)), h = Math.floor(m / 60);
  return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ''}` : `${m} min`;
}
const COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const TURN = { left: 'Turn left', right: 'Turn right', 'slight left': 'Bear left', 'slight right': 'Bear right', 'sharp left': 'Turn sharp left', 'sharp right': 'Turn sharp right', straight: 'Go straight', uturn: 'Make a U-turn' };
const ARROW = { left: '↰', right: '↱', 'slight left': '↖', 'slight right': '↗', 'sharp left': '↙', 'sharp right': '↘', straight: '↑', uturn: '↶' };
function stepsOf(steps, to) {   // OSRM's manoeuvres in words; ones that need no action are joined to the step before
  const out = [];
  for (const s of steps) {
    const { type, modifier: mod, exit, bearing_after: brg, location } = s.maneuver;
    const name = s.name === s.ref ? '' : s.name, road = [name, s.ref && (name ? `(${s.ref})` : s.ref)].filter(Boolean).join(' '), onto = road ? ` onto ${road}` : '';
    const last = out[out.length - 1];
    const boat = s.mode === 'ferry' && last?.mode !== 'ferry';
    const quiet = last && !boat && last.mode === s.mode && (type === 'exit roundabout' || type === 'exit rotary' || type === 'notification' || (['new name', 'continue'].includes(type) && (!mod || mod === 'straight') && (!road || road === last.road)));
    if (quiet) { last.m += s.distance; if (/^exit/.test(type) && road && !last.text.includes(' onto ')) last.text += onto; continue; }
    let text, arrow = ARROW[mod] || '↑';
    if (type === 'depart') { text = `Head ${COMPASS[Math.round(brg / 45) % 8]}${road ? ` on ${road}` : ''}`; arrow = '●'; }
    else if (boat) { text = `Take the ferry${road ? `: ${road}` : ''}`; arrow = '⛴'; }
    else if (type === 'arrive') { text = `Arrive at ${to}${mod === 'left' || mod === 'right' ? `, on the ${mod}` : ''}`; arrow = '◉'; }
    else if (/roundabout|rotary/.test(type) && exit) { text = `At the roundabout, take exit ${exit}${onto}`; arrow = '⟳'; }
    else if (type === 'merge') text = `Merge${/left|right/.test(mod) ? ` ${mod.replace(/^(slight|sharp) /, '')}` : ''}${onto}`;
    else if (type === 'fork') text = `At the fork, keep ${/left/.test(mod) ? 'left' : /right/.test(mod) ? 'right' : 'straight'}${onto}`;
    else if (type === 'on ramp') text = `Take the ramp${/left|right/.test(mod) ? ` on the ${/left/.test(mod) ? 'left' : 'right'}` : ''}${onto}`;
    else if (type === 'off ramp') text = `Take the exit${/left|right/.test(mod) ? ` on the ${/left/.test(mod) ? 'left' : 'right'}` : ''}${onto}`;
    else if (type === 'end of road') text = `At the end of the road, ${(TURN[mod] || 'Go on').toLowerCase()}${onto}`;
    else if (type === 'new name' || (type === 'continue' && mod === 'straight')) text = `Go on${road ? ` along ${road}` : ''}`;
    else text = `${TURN[mod] || 'Go on'}${onto}`;
    out.push({ text, arrow, m: s.distance, at: location, road, mode: s.mode });
  }
  return out;
}
function renderDir() {
  if (!dir.routes || !dir.from || !dir.to) return;
  const r = dir.routes[dir.pick], { from, to, by } = dir, steps = stepsOf(r.steps, to.name);
  const notes = [];
  [from, to].forEach((e, i) => {
    if (e.about) notes.push(`${esc(e.name)} is a ${esc(e.about)}: the route ${i ? 'ends' : 'starts'} near its middle. Drag ${i ? 'B' : 'A'} to the exact place.`);
    else if (dir.snap[i] > 300) notes.push(`The nearest mapped road is ${fmtDist(dir.snap[i])} from ${esc(e.name)}. The route ${i ? 'ends' : 'starts'} there.`);
  });
  const g = e => `${e.ll.lat.toFixed(6)},${e.ll.lng.toFixed(6)}`;
  openSheet(`<div class="d-sum"><b>${fmtTime(r.sec)}</b><span>${fmtDist(r.km)}</span></div>
    <div class="sh-sub">${BY_NAME[by]} from ${esc(from.name)} to ${esc(to.name)}${r.via ? ` via ${esc(r.via)}` : ''} · ${fmtDist(dir.straight)} in a straight line</div>
    ${notes.map(n => `<div class="warn">${n}</div>`).join('')}
    ${dir.routes.length > 1 ? `<div class="d-alts" role="group" aria-label="Routes">${dir.routes.map((x, i) => `<button data-route="${i}" aria-pressed="${i === dir.pick}"><b>${fmtTime(x.sec)}</b> ${fmtDist(x.km)}<small>${esc(x.via ? `via ${x.via}` : `Route ${i + 1}`)}</small></button>`).join('')}</div>` : ''}
    <div id="riskBox">${riskHTML(r)}</div>
    <div class="actions main"><a class="primary" href="https://www.google.com/maps/dir/?api=1&origin=${g(from)}&destination=${g(to)}&travelmode=${{ car: 'driving', bike: 'bicycling', foot: 'walking' }[by]}" target="_blank" rel="noopener">${ICON.go}Navigate in Google Maps</a>
      <button data-act="dir-along">${ICON.doc}Places on the way</button><button data-act="share-dir">${ICON.share}Share</button></div>
    ${steps.length ? `<h3 class="sh-h">Turn by turn</h3><ol class="steps">${steps.map(s => `<li><button data-at="${s.at.join(',')}"><i aria-hidden="true">${s.arrow}</i><span>${esc(s.text)}</span>${s.m > 0 ? `<small>${fmtDist(s.m)}</small>` : ''}</button></li>`).join('')}</ol>`
      : '<div class="note">Turn-by-turn steps are shown for places up to 400 km apart.</div>'}
    <div class="note">${by === 'car' ? 'Time without traffic; Indian roads often take longer. ' : ''}Check for closed roads before you go. Routes: OSRM server by FOSSGIS, © OpenStreetMap contributors · <a href="https://www.openstreetmap.org/fixthemap" target="_blank" rel="noopener">Fix the map</a></div>`);
}

// Before you drive: unfinished bridges and roads, fords and unpaved stretches on the route, from OpenStreetMap.
// It costs up to 40 map tiles, so only routes up to 60 km are checked without being asked.
function riskHTML(r) {
  if (dir.by === 'foot') return '';
  const c = r.check;
  if (!c) return r.km <= 60e3 ? '<div class="note">Checking the road for unfinished bridges and rough stretches…</div>' : `<div class="actions"><button data-act="dir-check">${ICON.flag}Check the road for unfinished bridges</button></div>`;
  if (c.unread) return `<div class="warn"><b>This road was not checked</b><small>The map data for the check could not be loaded, so unfinished bridges are not shown. Look out for signs on the way.</small></div><div class="actions"><button data-act="dir-check">${ICON.flag}Try the check again</button></div>`;
  const say = { bridge: 'unfinished bridge', build: 'road under construction', ford: 'ford (the road crosses water)' };
  const list = c.hazards.filter(h => say[h.kind]), rough = c.rough * r.km;
  const out = list.slice(0, 5).map(h => `<div class="warn"><b>⚠ ${esc(say[h.kind][0].toUpperCase() + say[h.kind].slice(1))}</b> <span class="dist">about ${fmtDist(h.d)} from the start</span><small>${h.kind === 'ford' ? 'Don’t cross flowing or flood water.' : 'On or right beside this route. Don’t go past barriers, and ask locally before you rely on it.'}</small></div>`);
  if (rough > 300) out.push(`<div class="warn"><b>About ${fmtDist(rough)} of this route is unpaved</b><small>It can be impassable after rain. Another route may be easier.</small></div>`);
  return out.join('') || `<div class="note">✓ No unfinished bridges, fords or unpaved stretches are mapped on ${c.partial ? 'the parts checked' : 'this route'}. New works may not be mapped yet.</div>`;
}
async function checkRoute(r) {
  if ((r.check && !r.check.unread) || r.checking || dir.by === 'foot') return;
  r.checking = true;
  r.check = await alongRoute(sampleRoute(r.line, 20000, 30).samples, 20).catch(() => ({ unread: true }));   // close samples: a short bridge must not fall between two
  r.checking = false;
  if (dir.routes?.[dir.pick] === r && $('#riskBox')) $('#riskBox').innerHTML = riskHTML(r);
}

function setVisible(id, on) {
  on ? visible.add(id) : visible.delete(id);
  store.set('visible', [...visible]);
  if (map) for (const l of map.getStyle()?.layers || []) {   // in the past, only the outline of a picked border shows
    if (BY[id].keys.includes(l.metadata?.['bm:key'])) map.setLayoutProperty(l.id, 'visibility', on && (l.id.startsWith('h_') || !views.has('history')) ? 'visible' : 'none');
  }
  hint();
}
const WHERE = [['all', 'Worldwide'], ['in', 'India'], ['some', 'India and other countries']];   // overlays by the countries they cover
function layersPanel() {
  const item = L => `<label><input type="checkbox" data-layer="${L.id}" ${visible.has(L.id) ? 'checked' : ''}>
    <span class="sw ${L.dash ? 'dash' : ''}" style="border-color:${L.color}"></span>${esc(L.label)}<span class="mz">from zoom ${Math.ceil(L.minzoom)}</span></label>`;
  const radio = (v, t) => `<label><input type="radio" name="base" value="${v}" ${base === v ? 'checked' : ''}>${t}</label>`;
  openPanel(`<h2>Layers</h2>
    <h3>Borders</h3>${LAYERS.filter(l => l.kind === 'level').map(item).join('')}
    ${WHERE.map(([w, t]) => { const list = LAYERS.filter(l => l.kind === 'overlay' && (l.where || 'in') === w); return list.length ? `<h3>Overlays: ${t}</h3>${list.map(item).join('')}` : ''; }).join('') || '<h3>Overlays</h3><p>None built yet.</p>'}
    <h3>Roads</h3>${[['none', 'Hidden'], ['plain', 'Shown'], ['big', 'Bold, with highway numbers and warnings']].map(([v, t]) => `<label><input type="radio" name="roads" value="${v}" ${roads === v ? 'checked' : ''}>${t}</label>`).join('')}
    <h3>Map views</h3>${VIEWS.map(v => `<label><input type="checkbox" data-view="${v.id}" ${views.has(v.id) ? 'checked' : ''}>${esc(v.label)}</label>`).join('')}
    <div class="links"><button data-tool="heights">${ICON.doc}Heights: settings and places to see in 3D</button></div>
    <h3>Base map</h3>${radio('streets', 'Streets (OpenStreetMap)')}${radio('satellite', 'Satellite (Sentinel-2, 2016)')}${radio('none', 'Borders only')}
    <div id="areaBox">${areasHTML()}</div>`);
  cleanAreas().then(() => renderAreas()).catch(() => {});
}
function aboutPanel() {
  const src = [...new Set([...LAYERS, ...PLACES].map(l => l.attribution))].map(a => `<li>${esc(a)}</li>`).join('');
  const counts = BUILD.counts || {};
  const n = id => (counts[id] ? Number(counts[id]).toLocaleString(NUM) : null);
  openPanel(`<h2>Everyplace Maps</h2>
    <div class="links"><button data-tool="countries">${ICON.flag}Countries of the world: facts and quiz</button>${map ? `<button data-tool="measure" id="measureBtn">${ICON.doc}Measure distance or area, plan a trek</button>` : ''}</div>
    <label><input type="checkbox" data-big ${store.get('big', false) ? 'checked' : ''}>Larger text</label>
    ${window.ABOUT ? `<label><input type="checkbox" data-look ${lookUp() ? 'checked' : ''}>Articles, photos, facts and weather for the places you tap</label>
    <label class="pick">Language of the articles <select data-lang aria-label="Language of the articles">${Object.entries(ABOUT.LANGS).map(([l, n]) => `<option value="${l}"${l === myLang() ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label>` : ''}
    <label class="pick" id="homePick"></label>
    <p>Borders that change as you zoom: country, state, district, then taluk, gram panchayat and village in India, and towns and municipalities in other countries. Overlays add parliament constituencies of 14 countries, state assembly constituencies in India, the USA and Australia, PIN, ZIP and postcode areas, police station limits, wards of 23 Indian cities, the UK and South Africa, neighbourhoods and sea borders. Tap anywhere, on land or at sea, to see every jurisdiction for that spot, its height above sea level, the local time, the weather and the climate through the year, what Wikipedia and Wikidata know about the place, and photos taken around it. A country lists its states, a state its districts, and a district in India its taluks.</p>
    <p>Layers can hide the roads or show them boldly with highway numbers. Map views add railways and stations worldwide, airports worldwide, rivers with their waterfalls and dams, mountains with trails and camps, temples and forts, and land coloured by its height with contour lines. The <b>3D</b> button tilts the map, raises the hills and stands the buildings up in the colour of their height: tap one to see how tall it is. Tap a station or airport for its details, and a shop, hotel or museum for its opening hours, phone and website. Outside India, the sheet shows the nearest postal code.</p>
    <p>Anywhere in the world, the sheet warns about roads and bridges under construction, fords and closed roads nearby, says when a spot is inside a national park or other protected area, and gives the spot's Plus Code, UTM and MGRS grid references (and DIGIPIN in India). Search accepts any of these, or coordinates, and copes with other spellings and old names (Tumkur, Bangalore, Belgaum). <b>Trek planner</b>: with Measure (at the top of this menu), tap out a route or open a GPX, KML or GeoJSON file, then Profile shows its climb, an elevation profile, walking time, the villages, taluks and districts it passes through, protected areas and road warnings along it, and saves it as GPX or KML. <b>Borders in the past</b> (Layers): pick a year to see the borders of the time from OpenHistoricalMap, and tap to see what a spot belonged to then. <b>Offline</b> (Layers): save the area on screen to use its borders, roads, heights and search without a connection. <b>SOS</b> finds you by GPS and shows the local emergency numbers, with a message about where you are to send by SMS or WhatsApp.</p>
    <p><b>Nearby</b> lists hotels, food, bus stops, hospitals, fuel, toilets and more around you. <b>Famous places</b> in it lists everything nearby that has a Wikipedia article. <b>Search</b> also finds towns and cities worldwide, landmarks, museums, universities, bridges, stadiums, temples, hills, waterfalls, dams, forts, beaches, seas and deserts. For a street or a house number, press “Search streets and addresses” under the results.</p>
    <p><b>Directions</b>: type a start and a destination (or choose them on the map) for the distance by road, the time and each turn, by car, cycle or on foot.</p>
    <p>Roads, railways and places come from OpenStreetMap, which volunteers keep up to date. If a road is missing, use “Add a missing road or place” in the sheet: it leaves a note on OpenStreetMap at that spot for volunteer mappers. Once someone maps it, it appears here after the next map update.</p>
    <p>${[['village', 'villages'], ['town', 'towns and municipalities'], ['taluk', 'taluks / tehsils'], ['district', 'districts'], ['ac', 'assembly constituencies'], ['pin', 'PIN code areas']].filter(([id]) => n(id)).map(([id, t]) => `<b>${n(id)}</b> ${t}`).join(' · ')}</p>
    <h3>Data sources</h3><ul>${src}<li>Base map, roads, railways and water © OpenStreetMap contributors, OpenFreeMap</li>
      <li>Heights and terrain: Mapterhorn (Copernicus GLO-30 DEM © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA); contour lines drawn with maplibre-contour</li>
      <li>Sea depth: Mapzen terrain tiles on AWS Open Data (ETOPO1, NOAA)</li>
      <li>Road warnings, protected areas and building heights: OpenStreetMap contributors, via OpenFreeMap</li>
      <li>Directions: OSRM route server run by FOSSGIS e.V., © OpenStreetMap contributors</li>
      <li>Streets and addresses: Photon (komoot) and Nominatim, © OpenStreetMap contributors</li>
      <li>Articles and pictures: Wikipedia (CC BY-SA 4.0) and Wikimedia Commons; facts about places: Wikidata (CC0)</li>
      <li>Weather, air quality, local time, waves and tides: <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo.com</a> (CC BY 4.0); climate: NASA POWER, earthquakes: US Geological Survey (both public domain)</li>
      <li>Country facts: mledoze/countries (ODbL); CIA World Factbook, last edition of January 2026 (public domain); plugs and voltage: Wikidata (CC0); travel advice pages: GOV.UK (OGL v3.0); public holidays: the Python package “holidays” (MIT); exchange rates: fawazahmed0/exchange-api (CC0)</li>
      <li>Embassies and consulates: OpenStreetMap contributors (ODbL)</li>
      <li>Emergency numbers: Google libphonenumber (Apache 2.0)</li>
      <li>Borders in the past: OpenHistoricalMap contributors (public domain, CC0)</li>
      <li>Location codes: Plus Codes (Open Location Code, Apache 2.0); DIGIPIN, India Post (Apache 2.0)</li></ul>
    <p>India's outline follows the Survey of India. Borders are indicative and must not be used for legal purposes. Data updated ${esc((BUILD.built || '').slice(0, 10) || '—')}.</p>
    <h3>Help improve it</h3>
    <p><a href="https://github.com/${REPO}" target="_blank" rel="noopener">Source code and data pipeline on GitHub</a> · <a href="https://github.com/${REPO}/issues/new" target="_blank" rel="noopener">Report a problem</a> · <a href="privacy.html">Privacy</a></p>`);
  Promise.all([countryFacts(), countries()]).then(([all, list]) => {
    const box = $('#homePick'), mine = homeCode(all);
    if (box) box.innerHTML = `Your country, for money, visas and embassies <select data-home aria-label="Your country">${[...list].sort((a, b) => a.n.localeCompare(b.n)).map(c => `<option value="${c.c}"${c.c === mine ? ' selected' : ''}>${esc(c.n)}</option>`).join('')}</select>`;
  }).catch(() => {});
}
function savedPanel() {
  const list = store.get('saved', []);
  openPanel(`<h2>Saved places</h2>${list.length ? list.map((s, i) => `<label style="justify-content:space-between"><a href="#" data-go="${i}">${esc(s.name)}<br><small style="color:var(--muted)">${esc(s.sub || '')}</small></a><button class="icon" data-del="${i}" aria-label="Remove ${esc(s.name)}"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></label>`).join('')
    : '<p>Nothing saved yet. Tap a spot on the map, then <b>Save</b>.</p>'}<div class="actions">${list.length ? `<button data-saved="export">${ICON.down}Save to a file</button>` : ''}<button data-saved="import">${ICON.doc}Add from a file</button></div>
    <p class="note">Saved on this device only. To move them to another phone or computer, save them to a file here and add that file there.</p>`);
}
function exportSaved() {   // GeoJSON, so other map apps can read it too
  const features = store.get('saved', []).map(s => ({ type: 'Feature', properties: { name: s.name, sub: s.sub || '', t: s.t }, geometry: { type: 'Point', coordinates: [s.lng, s.lat] } }));
  saveBlob(new Blob([JSON.stringify({ type: 'FeatureCollection', features })], { type: 'application/geo+json' }), 'everyplace-maps-saved-places.geojson');
}
async function importSaved(file) {
  if (!file) return;
  let fs = [];
  try { fs = JSON.parse(await file.text()).features || []; } catch { /* not JSON */ }
  const list = store.get('saved', []), before = list.length;
  for (const f of Array.isArray(fs) ? fs : []) {
    const [lng, lat] = f?.geometry?.type === 'Point' ? f.geometry.coordinates : [];
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) continue;
    if (list.some(s => Math.abs(s.lat - lat) < 1e-5 && Math.abs(s.lng - lng) < 1e-5)) continue;
    list.push({ name: String(f.properties?.name || 'Saved place').slice(0, 120), sub: String(f.properties?.sub || '').slice(0, 200), lat, lng, t: +f.properties?.t || Date.now() });
  }
  store.set('saved', list.slice(0, 200));
  const n = Math.min(list.length, 200) - before;
  toast(n > 0 ? `Added ${n} place${n === 1 ? '' : 's'}` : fs.length ? 'Those places are saved already' : 'No places found in that file');
  savedPanel();
}
const isSaved = ll => store.get('saved', []).some(s => Math.abs(s.lat - ll.lat) < 1e-5 && Math.abs(s.lng - ll.lng) < 1e-5);
function toggleSave() {
  const list = store.get('saved', []), { ll, hits } = here;
  const i = list.findIndex(s => Math.abs(s.lat - ll.lat) < 1e-5 && Math.abs(s.lng - ll.lng) < 1e-5);
  if (i >= 0) { list.splice(i, 1); toast('Removed from saved'); }
  else {
    const top = topOf(hits);
    list.unshift({ name: here.title, sub: top ? chainText(top, hits[top].props) : '', lat: ll.lat, lng: ll.lng, t: Date.now() });
    toast('Saved on this device');
  }
  store.set('saved', list.slice(0, 200));
  renderHere();
}

/* ------------------------------------------------------------------ share, hash, report */
function hashParams() { return Object.fromEntries(new URLSearchParams(location.hash.slice(1))); }
function viewCenter() {   // the middle of the map, also without WebGL (from the link), else India
  if (map) { const c = map.getCenter().wrap(); return { lng: c.lng, lat: c.lat }; }
  const [, lat, lng] = (hashParams().map || '').split('/').map(Number);
  return Number.isFinite(lat) && Number.isFinite(lng) ? { lng, lat } : { lng: 78.9, lat: 21.1 };
}
function setHash(upd) {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const [k, v] of Object.entries(upd)) (v == null ? p.delete(k) : p.set(k, v));
  history.replaceState(history.state, '', '#' + p.toString().replace(/%2F/gi, '/').replace(/%2C/gi, ',').replace(/%3A/gi, ':'));
}
async function share(title) {
  const url = location.href;
  try { if (navigator.share) { await navigator.share({ title, url }); return; } } catch (e) { if (e.name === 'AbortError') return; }
  try { await navigator.clipboard.writeText(url); toast('Link copied'); } catch { toast(url); }
}
function issueURL() {
  const { ll, hits } = here;
  const lines = shownRows(here).map(id => `- ${rowName(id, hits[id].props)}: ${hits[id].props.name}`).join('\n');
  const body = `**Where:** ${ll.lat.toFixed(5)}, ${ll.lng.toFixed(5)}\n**Link:** ${location.href}\n\n**What the map shows here:**\n${lines}\n\n**What is wrong, and what should it be?**\n\n`;
  return `https://github.com/${REPO}/issues/new?title=${encodeURIComponent(`Wrong border near ${here.title}`)}&body=${encodeURIComponent(body)}`;
}

/* ------------------------------------------------------------------ misc UI */
let toastTimer;
function toast(msg, ms = 2600) { const t = $('#toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, ms); }
function notice(msg) { const n = $('#notice'); n.textContent = msg; n.hidden = false; n.title = 'Tap to dismiss'; n.onclick = () => { n.hidden = true; }; }

// a shared link opened in a tab that already shows the app only changes the hash: follow it
// (the app's own hash updates use history.replaceState, which doesn't fire hashchange)
function openFromHash(q, jump = false) {
  if (q.from || q.to) {   // a shared route
    const end = (v, n) => { const [lat, lng] = (v || '').split(',').map(Number); return v && Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? { name: n || `${lat.toFixed(5)}, ${lng.toFixed(5)}`, ll: { lng, lat } } : null; };
    dir.by = BY_NAME[q.by] ? q.by : 'car';
    return setDir(true, { from: end(q.from, q.fn), to: end(q.to, q.tn) });
  }
  if (dir.on) setDir(false);
  if (q.at) {
    const [lat, lng] = q.at.split(',').map(Number);
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;
    const mz = (q.map || '').split('/');
    if (jump && map && mz.length >= 3) map.jumpTo({ zoom: +mz[0], center: [+mz[2], +mz[1]] });
    const [pl, pf, pk] = (q.poi || '').split(':');
    if (BY[pl]?.kind === 'place' && +pf) openPlace(pl, +pf, { lng, lat }, { keepView: true, row: q.n && KIND[pk] ? { n: q.n, k: pk } : null });
    else showHere({ lng, lat }, { keepView: true });
  } else if (q.sel) {
    const [key, fid] = q.sel.split(':'), id = key.split('--')[0];
    if (BY[id] && +fid) openFeature(id, +fid, q.n ? { n: q.n } : null, { keepView: !jump, key });
  }
}
function followHash() {
  const q = hashParams(), y = Math.round(+q.y);
  if (y >= 1 && y <= THIS_YEAR) { if (!views.has('history')) setView('history', true); if (y !== year) setYear(y); }
  else if (views.has('history')) setView('history', false);
  const [zoom, lat, lng, bearing, pitch] = (q.map || '').split('/').map(Number);
  if (map && pitch > 0) (views.has('3d') ? Promise.resolve() : setView('3d', true)).then(() => setTimeout(() => { leaning = null; map.easeTo({ center: [lng, lat], zoom, bearing, pitch, duration: 600 }); }));   // after the library's own jump
  openFromHash(q, true);
}
addEventListener('hashchange', followHash);

function bindEarly() {
  $('#helpBtn').onclick = () => helpSheet();
  $('#sheetClose').onclick = () => { if (dir.on) return setDir(false); if (near_.river.length) setNear(near_.list); sheetSeq++; stopHelp(); closeSheet(); select(null); setHash({ at: null, sel: null, n: null }); };
  setupScreen(); setupSheet();
  $('#sheet').addEventListener('click', e => {
    const show = e.target.closest('[data-show]'), dl = e.target.closest('[data-dl]'), act = e.target.closest('[data-act]'), cp = e.target.closest('[data-copy]');
    if (cp) return copyText(cp.dataset.copy);
    const sp = e.target.closest('[data-spot]'), ct = e.target.closest('[data-country]'), ab = e.target.closest('[data-about]')?.dataset.about;
    if (ab) return ab === 'country' ? openCountry(here?.hits.country?.props.iso2, here?.hits.country?.props.name) : fillAbout(sheetSeq, +ab);
    if (sp) { const x = planList[+sp.dataset.spot]; if (x) { map?.flyTo({ center: x.ll, zoom: Math.max(map.getZoom(), nearZoom(x.props)) }); showHere(x.ll, { poi: x, keepView: true }); } return; }
    if (ct) return openCountry(ct.dataset.country);
    const ms = e.target.closest('[data-mission]');
    if (ms) return missionList[+ms.dataset.mission] && openMission(missionList[+ms.dataset.mission]);
    const into = e.target.closest('[data-in]');
    if (into) return openInside(+into.dataset.in);
    const rt = e.target.closest('[data-route]'), at = e.target.closest('[data-at]');
    if (rt) return pickRoute(+rt.dataset.route);
    if (at && map) { const c = at.dataset.at.split(',').map(Number); if (isPhone()) sizeSheet(''); setRouteAt(c); map.easeTo({ center: c, zoom: Math.max(map.getZoom(), 15), duration: 600 }); setTimeout(() => revealSpot({ lng: c[0], lat: c[1] }), 650); return; }
    if (show) {
      const [key, fid] = show.dataset.show.split(':'), id = key.split('--')[0];
      if (id === 'country') return openCountry(null, here?.hits.country?.props.name);
      select(key, +fid);
      if (!map) return;
      const go = () => { if (here) map.easeTo({ center: here.ll, zoom: Math.max(map.getZoom(), Math.min(BY[id].minzoom + 2.5, 14)) }); };
      if (BY[id].export && !here?.hits[id]?.props.country) getJSON(`shapes/${id}/${fid}.json?v=${V}`).then(f => { const b = bboxOf(f.geometry); map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: fitPad(), maxZoom: 13 }); }).catch(go);
      else if (id === 'postal' && here?.hits.postal) map.easeTo({ center: [here.hits.postal.lng ?? here.ll.lng, here.hits.postal.lat ?? here.ll.lat], zoom: Math.max(map.getZoom(), 13) });
      else go();
      if (!visible.has(id)) setVisible(id, true);
    }
    if (dl) { const [key, fid, fmt] = dl.dataset.dl.split(':'); download(key, +fid, fmt); }
    if (act) {
      const a = act.dataset.act;
      if (a === 'share') share(here?.title || 'Everyplace Maps');
      if (a === 'share-sel') share($('#sheet .sh-title')?.textContent || 'Everyplace Maps');
      if (a === 'save') toggleSave();
      if (a === 'help-share') shareText(helpText);
      if (a === 'help-copy') copyText(helpText, 'Copied your location');
      if (a === 'near') { near_.cat = null; near_.from = { ll: here.ll, who: here.title }; nearPanel(); }
      if (a === 'dir') setDir(true, { to: { name: here.title, ll: here.ll }, from: null });
      if (a === 'dir-sel' && lastRow) endFor(lastRow).then(to => setDir(true, { to, from: null }));
      if (a === 'dir-again' && dir.from && dir.to) findRoute();
      if (a === 'dir-back') renderDir();
      if (a === 'dir-check' && dir.routes) { act.disabled = true; act.textContent = 'Checking…'; checkRoute(dir.routes[dir.pick]); }
      if (a === 'countries') countriesPanel();
      if (a === 'climate') fillClimate(sheetSeq);
      if (a === 'more') fillMore(sheetSeq);
      if (a === 'inside-all') drawInside(true);
      if (a === 'missions') { act.closest('.v').querySelectorAll('li[hidden]').forEach(li => { li.hidden = false; }); act.remove(); }
      if (a === 'dir-along' && dir.routes) { const r = dir.routes[dir.pick]; routeSheet(simplify(r.line, 5), `${dir.from.name} to ${dir.to.name}`); }
      if (a === 'share-dir') share(`${dir.from.name} to ${dir.to.name}`);
      if (a === 'route-gpx') exportRoute('gpx');
      if (a === 'route-kml') exportRoute('kml');
    }
  });
  $('#sheet').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('[data-show]')) e.target.click(); });
  $('#sheet').addEventListener('change', e => { if ('lang' in e.target.dataset) { store.set('lang', e.target.value); fillAbout(sheetSeq, +$('#aboutBox [data-about][aria-pressed=true]')?.dataset.about || 0); } });   // remembered for the next places
}
function bindUI() {
  setupSearch(); setupDir();
  $('#exploreBtn').onclick = () => {   // back to the plain map; pressed there, it closes the card
    const plain = $('#panel').hidden && !dir.on && !measuring;
    closePanel();
    if (measuring) setMeasure(false);
    if (dir.on) setDir(false);
    setNear([]);
    if (plain) $('#sheetClose').click();
  };
  $('#dirBtn').onclick = () => {
    if (dir.on && $('#panel').hidden) return setDir(false);
    if (dir.on) return closePanel();
    const picked = !$('#sheet').hidden && $('#sheetBody [data-act="dir-sel"]');   // a place from search
    if (picked) return picked.click();
    setDir(true, { from: null, to: here && !$('#sheet').hidden && $('#sheetBody [data-act="dir"]') ? { name: here.title, ll: here.ll } : null });
    endInput('from').focus();
  };
  $('#zoomIn').onclick = () => map?.zoomIn(); $('#zoomOut').onclick = () => map?.zoomOut();
  $('#hint').onclick = () => { if (map) showHere(viewCenter(), { keepView: true }); };
  $('#menuBtn').onclick = () => ($('#panel').hidden || !$('#panel h2')?.textContent.includes('Everyplace') ? aboutPanel() : closePanel());
  $('#layersBtn').onclick = () => ($('#panel').hidden || !$('#panel h2')?.textContent.includes('Layers') ? layersPanel() : closePanel());
  $('#savedBtn').onclick = () => ($('#panel').hidden || !$('#panel h2')?.textContent.includes('Saved') ? savedPanel() : closePanel());
  $('#locateBtn').onclick = () => {
    if (dir.on && !dir.from) return dirMine('from');
    locate();
  };
  $('#tiltBtn').onclick = () => { fingers = 0; setView('3d', !views.has('3d')); };   // the finger is on the button now
  $('#legend').onclick = heightsPanel;
  $('#nearBtn').onclick = () => ($('#panel').hidden || !$('#panel h2')?.textContent.includes('Nearby') ? (near_.cat = near_.from = null, nearPanel()) : closePanel());
  $('#mUndo').onclick = () => { mPts.pop(); drawMeasure(); };
  $('#mClear').onclick = () => { mPts = []; mRoute = false; mName = null; drawMeasure(); };
  $('#mProfile').onclick = () => routeSheet(mPts.slice(), mRoute ? mName : 'Your route');
  $('#sFile').onchange = e => { const f = e.target.files[0]; e.target.value = ''; importSaved(f); };
  $('#mOpen').onclick = () => $('#mFile').click();
  $('#mFile').onchange = e => { const f = e.target.files[0]; e.target.value = ''; openTrackFile(f).catch(err => { console.warn(err); toast('Could not read that file'); }); };
  $('#sheet').addEventListener('pointerdown', scrubProfile);
  $('#sheet').addEventListener('pointermove', e => { if (e.pointerType === 'mouse' || e.buttons) scrubProfile(e); });
  $('#sheet').addEventListener('keydown', e => {
    if (!e.target.matches?.('svg.profile') || !route?.x || !/^Arrow(Left|Right)$/.test(e.key)) return;
    e.preventDefault();
    const n = route.samples.length, step = Math.max(1, Math.round(n / 40));
    routeCursor(Math.max(0, Math.min(n - 1, (route.at ?? -1) + (e.key === 'ArrowRight' ? step : -step))));
  });
  $('#mDone').onclick = () => setMeasure(false);
  $('#yearIn').onchange = e => setYear(e.target.value);
  $('#yearRange').oninput = e => setYear(e.target.value);
  $('#yearPrev').onclick = () => setYear(year - 1);
  $('#yearNext').onclick = () => setYear(year + 1);
  $('#yearDone').onclick = async () => { await setView('history', false); if ($('#panel h2')?.textContent.includes('Layers') && !$('#panel').hidden) layersPanel(); };
  $('#panel').addEventListener('click', e => {
    if (e.target.closest('[data-close]')) return closePanel();
    const tool = e.target.closest('[data-tool]')?.dataset.tool, cat = e.target.closest('[data-cat]'), nr = e.target.closest('[data-near]'), ct = e.target.closest('[data-country]'), qz = e.target.closest('[data-quiz],[data-ans]');
    if (tool === 'measure') return setMeasure(true);
    if (tool === 'countries') return countriesPanel();
    if (tool === 'heights') return heightsPanel();
    const st = e.target.closest('[data-stretch]')?.dataset.stretch, see = e.target.closest('[data-see]');
    if (st) { heights.stretch = st === 'auto' ? st : +st; raise(); drawLegend(); return heightsPanel(); }
    if (see) return seeIn3d(+see.dataset.see);
    if (cat) return findNear(cat.dataset.cat);
    if (nr) { const x = near_.list[+nr.dataset.near]; if (x) { map?.flyTo({ center: x.poi.ll, zoom: Math.max(map.getZoom(), 16) }); showHere(x.poi.ll, { poi: x.poi, keepView: true }); } return; }
    if (ct) return openCountry(ct.dataset.country);
    if (qz) return quizStep(qz);
    const area = e.target.closest('[data-area],[data-area-show],[data-area-update],[data-area-del]');
    if (area) return areaAction(area).catch(err => { console.warn(err); toast('That didn’t work: try again'); });
    const sv = e.target.closest('[data-saved]')?.dataset.saved;
    if (sv === 'export') return exportSaved();
    if (sv === 'import') return $('#sFile').click();
    const go = e.target.closest('[data-go]'), del = e.target.closest('[data-del]');
    if (go) { e.preventDefault(); const s = store.get('saved', [])[+go.dataset.go]; closePanel(); map?.flyTo({ center: [s.lng, s.lat], zoom: Math.max(map.getZoom(), 13) }); showHere({ lng: s.lng, lat: s.lat }, { keepView: true }); }
    if (del) { const list = store.get('saved', []); list.splice(+del.dataset.del, 1); store.set('saved', list); savedPanel(); }
  });
  $('#panel').addEventListener('change', async e => {
    const t = e.target;
    if ('look' in t.dataset) { store.set('about', t.checked); if (here && !$('#sheet').hidden && $('#elevRow')) renderHere(); else if (!t.checked) for (const id of ['aboutBox', 'shotBox', 'nowRow']) $(`#${id}`)?.replaceChildren(); }
    if ('lang' in t.dataset) { store.set('lang', t.value); if (here) here.about = null; }
    if ('home' in t.dataset) { home = t.value; store.set('home', home); }
    if ('big' in t.dataset) { store.set('big', t.checked); document.body.classList.toggle('big', t.checked); }
    if (t.dataset.layer) setVisible(t.dataset.layer, t.checked);
    if (t.dataset.view) { await setView(t.dataset.view, t.checked); if (t.dataset.view === '3d' && !$('#panel').hidden) $('#panel h2').textContent === 'Heights' ? heightsPanel() : layersPanel(); }
    if ('tint' in t.dataset) { heights.tint = t.checked; store.set('tint', t.checked); if (map.getLayer('land')) map.setPaintProperty('land', 'raster-opacity', t.checked && base !== 'satellite' ? LAND_ALPHA : 0); drawLegend(); }
    if (t.name === 'roads') await setRoads(t.value);
    if (t.name === 'base' && map) { base = t.value; store.set('base', base); await restyle(); }
  });
  document.addEventListener('click', e => { if (e.target.closest('[data-about=""]')) { e.preventDefault(); aboutPanel(); } });   // with a value: a button of the card's About box
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { closePanel(); if (measuring) setMeasure(false); } });
}

init().then(() => { try { sessionStorage.removeItem('bm.again'); } catch { /* no storage */ } }).catch(e => {
  console.error(e);
  const say = () => notice('Something went wrong while loading the map. Please reload.'), free = () => $('#sheet').hidden;   // not free: someone is using SOS already
  try {   // a file that did not arrive: one more try by itself, and no other before a start that went well
    if (navigator.onLine !== false && free() && !sessionStorage.getItem('bm.again')) {
      sessionStorage.setItem('bm.again', '1');
      return setTimeout(() => (free() ? location.reload() : say()), 1200);
    }
  } catch { /* no storage: no second try */ }
  say();
});
})();
