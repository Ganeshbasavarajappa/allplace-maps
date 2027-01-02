/* What is known about a place: an article and a picture from Wikipedia, facts from Wikidata, photos from Wikimedia Commons, weather and
   local time from Open-Meteo, the climate from NASA, earthquakes from the US Geological Survey. This file only asks and reads; app.js
   draws. Every function gives null when there is nothing, no connection, or the service asks for a pause. Terms: Wikipedia text CC BY-SA
   4.0 and Wikidata CC0 (at most 3 requests at a time, and a pause when they say so), photos with their author and licence; Open-Meteo
   CC BY 4.0, free for non-commercial use; NASA and USGS public domain. */
window.ABOUT = (() => {
'use strict';
// languages offered for the articles: code -> its own name
const LANGS = { en: 'English', hi: 'हिन्दी', kn: 'ಕನ್ನಡ', ta: 'தமிழ்', te: 'తెలుగు', ml: 'മലയാളം', mr: 'मराठी', bn: 'বাংলা', gu: 'ગુજરાતી', pa: 'ਪੰਜਾਬੀ', or: 'ଓଡ଼ିଆ', as: 'অসমীয়া', ur: 'اردو', ne: 'नेपाली', si: 'සිංහල',
  ar: 'العربية', cs: 'Čeština', da: 'Dansk', de: 'Deutsch', el: 'Ελληνικά', es: 'Español', fa: 'فارسی', fi: 'Suomi', fr: 'Français', he: 'עברית', hu: 'Magyar', id: 'Bahasa Indonesia', it: 'Italiano', ja: '日本語', ko: '한국어', ms: 'Bahasa Melayu',
  nl: 'Nederlands', no: 'Norsk', pl: 'Polski', pt: 'Português', ro: 'Română', ru: 'Русский', sr: 'Српски', sv: 'Svenska', sw: 'Kiswahili', th: 'ไทย', tr: 'Türkçe', uk: 'Українська', vi: 'Tiếng Việt', zh: '中文' };
const AGENT = { 'Api-User-Agent': 'EveryplaceMaps/1.10 (https://github.com/Ganeshbasavarajappa/allplace-maps)' };
const VOYAGE = new Set('en de fr it es nl pl pt ru sv vi zh he hi fa fi el ro uk bn ja tr'.split(' '));   // languages of Wikivoyage, the travel guide
const qid = v => (v && /^Q?[1-9]\d*$/.test(String(v)) ? 'Q' + String(v).replace('Q', '') : null);

/* ---- asking: at most three at a time; the last answers are kept; a pause when the service wants one */
const kept = new Map(), waiting = [];
let busy = 0, pauseUntil = 0;
async function slot() { if (busy >= 3) await new Promise(r => waiting.push(r)); busy++; }
function free() { busy--; waiting.shift()?.(); }
function wiki(host, params) {
  const url = `https://${host}/w/api.php?${new URLSearchParams({ format: 'json', formatversion: '2', origin: '*', ...params })}`;
  if (!kept.has(url)) {
    kept.set(url, (async () => {
      if (Date.now() < pauseUntil) return null;
      await slot();
      try {
        const r = await fetch(url, { headers: AGENT }).catch(() => fetch(url));
        if (r.status === 429 || r.status === 503) { pauseUntil = Date.now() + 1000 * Math.max(5, +r.headers.get('retry-after') || 30); return null; }
        return r.ok ? await r.json() : null;
      } catch { return null; } finally { free(); }
    })().then(v => { if (!v) kept.delete(url); return v; }));
    if (kept.size > 80) kept.delete(kept.keys().next().value);
  }
  return kept.get(url);
}
const rest = {};   // host -> until when it is left alone
async function plain(url) {   // Open-Meteo: 10,000 requests a day for one address on the internet, which many phones of a network may share
  const host = new URL(url).host.split('.').slice(-2).join('.');
  if (Date.now() < rest[host]) return null;
  if (!kept.has(url)) {
    kept.set(url, fetch(url).then(r => { if (r.status === 429) rest[host] = Date.now() + 18e5; return r.ok ? r.json() : null; }).catch(() => null).then(v => { if (!v) kept.delete(url); else setTimeout(() => kept.delete(url), 6e5); return v; }));   // ten minutes
  }
  return kept.get(url);
}

/* ---- Wikidata: names, the articles there are, and statements */
async function entity(q, lang, brief) {   // brief: without the statements, which are long for a country
  q = qid(q);
  if (!q) return null;
  const d = await wiki('www.wikidata.org', { action: 'wbgetentities', ids: q, props: brief ? 'descriptions|sitelinks' : 'labels|descriptions|claims|sitelinks', languages: [...new Set([lang, 'en', 'mul'])].join('|'), sitefilter: [...Object.keys(LANGS).map(l => `${l}wiki`), ...new Set([VOYAGE.has(lang) ? `${lang}wikivoyage` : 'enwikivoyage', 'enwikivoyage'])].join('|') });
  const e = d?.entities?.[q] || Object.values(d?.entities || {})[0];   // a merged item answers under its new number
  return e && !('missing' in e) ? e : null;
}
const word = (o, lang) => (o?.[lang] || o?.en || o?.mul || Object.values(o || {})[0])?.value || '';
async function names(ids, lang) {   // labels of up to 50 items
  const list = [...new Set(ids)].slice(0, 50);
  if (!list.length) return {};
  const d = await wiki('www.wikidata.org', { action: 'wbgetentities', ids: list.join('|'), props: 'labels', languages: [...new Set([lang, 'en', 'mul'])].join('|') });
  return Object.fromEntries(Object.entries(d?.entities || {}).map(([q, e]) => [q, word(e.labels, lang)]));
}
const year = t => { const m = /^([+-])0*(\d+)/.exec(t?.time || ''); return m && t.precision >= 9 ? `${m[2]}${m[1] === '-' ? ' BC' : ''}` : null; };
const valueOf = s => (s.mainsnak?.snaktype === 'value' ? s.mainsnak.datavalue.value : null);
const qualifier = (s, p) => s.qualifiers?.[p]?.[0]?.datavalue?.value;
function best(e, p) {   // the statements that count: preferred ones, else normal ones that have not ended
  const all = (e.claims?.[p] || []).filter(s => s.rank !== 'deprecated' && valueOf(s) != null), top = all.filter(s => s.rank === 'preferred');
  return top.length ? top : all.filter(s => !s.qualifiers?.P582);
}
const INDIAN = /-(IN|PK|BD|NP)$/i.test(navigator.language || '') || /^Asia\/(Kolkata|Calcutta|Karachi|Dhaka|Kath?mandu)$/.test(Intl.DateTimeFormat().resolvedOptions().timeZone || '');   // as NUM in app.js
const num = (n, d = 0) => Number(n).toLocaleString(INDIAN ? 'en-IN' : 'en-US', { maximumFractionDigits: d });
const UNIT = { Q712226: 1, Q35852: 0.01, Q25343: 1e-6, Q232291: 2.589988, Q81292: 0.00404686 };   // to km²: km², hectare, m², square mile, acre
const METRE = { Q11573: 1, Q828224: 1000, Q3710: 0.3048, Q253276: 1609.344 };
const scaled = (s, units) => { const v = valueOf(s), k = units[(v.unit || '').split('/').pop()]; return k ? Math.abs(+v.amount) * k : null; };
// what to show, in this order: [label, property, how to read it]
const ITEMS = { P6: 'Head of government', P36: 'Seat or capital', P1435: 'Protected as', P84: 'Architect', P112: 'Founded by', P138: 'Named after', P149: 'Style', P825: 'Dedicated to', P140: 'Religion', P466: 'Used by', P177: 'Crosses', P4552: 'Mountain range', P201: 'Flows into or out of' };
async function facts(e, lang) {   // [{k, v, small, url}] : plain text, escaped by the caller
  const rows = [], put = (k, v, small = '', url = '') => { if (v) rows.push({ k, v, small, url }); };
  const pop = best(e, 'P1082').map(s => ({ n: +valueOf(s).amount, y: +year(qualifier(s, 'P585')) || 0 })).sort((a, b) => b.y - a.y)[0];
  if (pop?.n > 0) put('Population', num(pop.n), pop.y ? `In ${pop.y}` : '');
  const area = best(e, 'P2046').map(s => scaled(s, UNIT)).find(x => x > 0);
  if (area && !(pop == null && area < 0.0001)) put('Area', area >= 1 ? `${num(area, area < 100 ? 1 : 0)} km²` : `${num(area * 100, 1)} hectares`);
  const wants = Object.keys(ITEMS).map(p => [p, best(e, p).slice(0, p === 'P1435' ? 2 : 3).map(s => valueOf(s).id).filter(Boolean)]).filter(([, ids]) => ids.length);
  const label = await names(wants.flatMap(([, ids]) => ids), lang);
  const named = p => (wants.find(w => w[0] === p)?.[1] || []).map(q => label[q]).filter(Boolean).join(', ');
  put(ITEMS.P6, named('P6'));
  put(ITEMS.P36, named('P36'));
  const from = year(valueOf(best(e, 'P571')[0] || {})), open = year(valueOf(best(e, 'P1619')[0] || {}));
  put('Founded or built', from);
  if (open !== from) put('Opened', open);
  for (const [k, p] of [['Height', 'P2048'], ['Length', 'P2043'], ['Drop', 'P2661']]) { const m = best(e, p).map(s => scaled(s, METRE)).find(x => x > 0); put(k, m >= 3000 ? `${num(m / 1000, 1)} km` : m ? `${num(m, m < 20 ? 1 : 0)} m` : ''); }
  const seats = best(e, 'P1083')[0]; if (seats) put('Room for', `${num(valueOf(seats).amount)} people`);
  const guests = best(e, 'P1174').map(s => ({ n: +valueOf(s).amount, y: +year(qualifier(s, 'P585')) || 0 })).sort((a, b) => b.y - a.y)[0];
  if (guests?.n > 0) put('Visitors a year', num(guests.n), guests.y ? `In ${guests.y}` : '');
  for (const p of ['P1435', 'P84', 'P149', 'P140', 'P825', 'P112', 'P138', 'P466', 'P177', 'P4552', 'P201']) put(ITEMS[p], named(p));
  const text = p => [...new Set(best(e, p).map(valueOf).filter(x => typeof x === 'string'))];
  const post = text('P281'), dial = text('P473'), plate = text('P395');
  if (post.length && post.length <= 4) put('Postal code', post.join(', '));
  if (dial.length && dial.length <= 3) put('Area code', dial.join(', '));
  if (plate.length && plate.length <= 3) put('Number plates', plate.join(', '));
  const street = best(e, 'P6375').map(valueOf).filter(t => typeof t?.text === 'string'), at = street.find(t => t.language === lang) || street.find(t => t.language === 'en') || street[0];
  if (at) put('Address', at.text.slice(0, 160));
  const phone = text('P1329').find(t => /^\+?[\d ()./-]{5,28}$/.test(t)), mail = text('P968').map(t => t.replace(/^mailto:/i, '')).find(t => /^[\w.+-]{1,64}@[\w-]+(\.[\w-]+)+$/.test(t));
  if (phone) put('Phone', phone, '', `tel:${phone.replace(/^(\+.*)\(0\)/, '$1').replace(/[^\d+]/g, '')}`);
  if (mail) put('E-mail', mail, '', `mailto:${mail}`);
  const site = text('P856').find(u => /^https?:\/\//.test(u));
  if (site) put('Official website', site.replace(/^https?:\/\/(www\.)?|\/$/g, '').slice(0, 48), '', site);
  return rows;
}
async function leaders(q, lang) {   // of a country, now: {head, gov}, and its official website
  const [a, b, c] = await Promise.all(['P35', 'P6', 'P856'].map(p => wiki('www.wikidata.org', { action: 'wbgetclaims', entity: qid(q), property: p, props: '' })));
  const ids = [best(a || {}, 'P35'), best(b || {}, 'P6')].map(l => l.slice(0, 2).map(s => valueOf(s).id).filter(Boolean)), label = await names(ids.flat(), lang);
  const [head, gov] = ids.map(l => l.map(i => label[i]).filter(Boolean).join(' and '));
  const site = best(c || {}, 'P856').map(valueOf).find(u => /^https?:\/\//.test(u)) || '';
  return head || gov || site ? { head, gov: gov === head ? '' : gov, site } : null;
}
const article = (e, lang) => { for (const l of [lang, 'en', ...Object.keys(LANGS)]) { const t = e?.sitelinks?.[`${l}wiki`]?.title; if (t) return { lang: l, title: t }; } return null; };
const under = t => encodeURIComponent(t.replace(/ /g, '_'));
const guide = (e, lang) => { for (const l of [lang, 'en']) { const t = e?.sitelinks?.[`${l}wikivoyage`]?.title; if (t) return `https://${l}.wikivoyage.org/wiki/${under(t)}`; } return ''; };
const gallery = e => { const c = valueOf(best(e, 'P373')[0] || {}); return typeof c === 'string' ? `https://commons.wikimedia.org/wiki/Category:${under(c)}` : ''; };   // its photos on Wikimedia Commons
const readable = e => Object.keys(LANGS).filter(l => e?.sitelinks?.[`${l}wiki`]);

const picture = u => /^https:\/\/(upload|thumb)\.wikimedia\.org\//.test(u || '');   // small versions come from thumb. since the end of 2026
/* ---- Wikipedia: the beginning of an article with its picture */
const PAGE = { prop: 'extracts|pageimages|info|pageprops|description', ppprop: 'wikibase_item|disambiguation', exintro: '1', explaintext: '1', exchars: '700', piprop: 'thumbnail|name', pithumbsize: '480', pilicense: 'free', inprop: 'url', redirects: '1' };
function shorten(t, n = 420) {   // whole sentences
  t = String(t || '').replace(/\s*\([^()]*(?:\([^()]*\)[^()]*)*\)/, m => (m.length > 60 ? '' : m)).replace(/\s*\([\s;,/]*\)/g, '').replace(/\s+/g, ' ').replace(/(\.\.\.|…)$/, '').trim();   // a long first bracket holds only names in other scripts; "( )" held a sound
  if (t.length <= n) return t;
  let at = 0;
  for (const m of t.slice(0, n).matchAll(/[.!?](?=\s)|[।。]/g)) if (!/(?:^|[\s(])(?:St|Mt|Dr|No|Nos|c|ca|approx|lit|[A-Z])$/.test(t.slice(0, m.index))) at = m.index + 1;   // not after "St." or an initial
  return at > 80 ? t.slice(0, at) : `${t.slice(0, n).replace(/\s+\S*$/, '')}…`;
}
function pageOf(p, lang) {
  if (!p || p.missing || p.pageprops?.disambiguation !== undefined) return null;
  return { lang, title: p.title, text: shorten(p.extract), about: p.description || '', url: p.fullurl || `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(p.title)}`, q: p.pageprops?.wikibase_item || null,
    pic: picture(p.thumbnail?.source) ? { src: p.thumbnail.source, w: p.thumbnail.width, h: p.thumbnail.height, page: `https://commons.wikimedia.org/wiki/File:${encodeURIComponent(p.pageimage || '')}` } : null };
}
async function page(lang, title) {
  const d = await wiki(`${lang}.wikipedia.org`, { action: 'query', titles: title, ...PAGE });
  return pageOf(d?.query?.pages?.[0], lang);
}
const fold = s => String(s || '').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]/gu, '');
function km(a, b) { const r = Math.PI / 180, x = (b.lng - a.lng) * r * Math.cos((a.lat + b.lat) / 2 * r), y = (b.lat - a.lat) * r; return 6371 * Math.hypot(x, y); }
// articles about places around a point, nearest first
async function around(ll, lang, radius = 5000, count = 30) {
  const d = await wiki(`${lang}.wikipedia.org`, { action: 'query', generator: 'geosearch', ggscoord: `${ll.lat.toFixed(4)}|${ll.lng.toFixed(4)}`, ggsradius: String(Math.min(10000, radius)), ggslimit: String(count), prop: 'description|coordinates|pageprops|pageimages', colimit: '50', pilimit: '50', piprop: 'thumbnail', pithumbsize: '120', pilicense: 'free', ppprop: 'wikibase_item' });
  if (!d) return null;
  return (d.query?.pages || []).filter(p => p.coordinates?.[0]).map(p => ({ title: p.title, about: p.description || '', q: p.pageprops?.wikibase_item || null, lang, ll: { lat: p.coordinates[0].lat, lng: p.coordinates[0].lon }, d: km(ll, { lat: p.coordinates[0].lat, lng: p.coordinates[0].lon }), pic: picture(p.thumbnail?.source) ? p.thumbnail.source : '' })).sort((a, b) => a.d - b.d);
}
// a place whose Wikidata number is not known: the article near it whose title is its name ("Hebbal", "Hebbal, Bengaluru")
async function seek(name, ll, lang) {
  const n = fold(name);
  if (n.length < 3) return null;
  for (const l of [...new Set([lang, 'en'])]) {
    const list = await around(ll, l, 10000, 50);
    const hit = (list || []).find(p => fold(p.title) === n || fold(p.title.split(/[,(]/)[0]) === n);
    if (hit) return hit;
    const d = await wiki(`${l}.wikipedia.org`, { action: 'query', titles: name, prop: 'coordinates|pageprops', ppprop: 'wikibase_item|disambiguation', redirects: '1' });   // its article's point may lie further off
    const p = d?.query?.pages?.[0], c = p?.coordinates?.[0];
    if (c && p.pageprops?.disambiguation === undefined && km(ll, { lat: c.lat, lng: c.lon }) < 40) return { title: p.title, q: p.pageprops?.wikibase_item || null, lang: l, ll: { lat: c.lat, lng: c.lon } };
  }
  return null;
}

/* ---- Wikimedia Commons: photos taken around a point, nearest first, one for each spot, with their authors and licences */
const plainText = h => new DOMParser().parseFromString(String(h || ''), 'text/html').body.textContent.replace(/\s+/g, ' ').trim();
const ADULT = /\b(nud(e|es|ity|ist|ists)|naked|topless|porn\w*|erotic\w*|penis|vulva)\b/i;   // children use maps too
const clip = (t, n) => (t.length > n ? `${t.slice(0, n - 1).trim()}…` : t);
async function photos(ll) {   // [{src, w, h, page, text, by, licence, d}]; the spot is rounded to about 100 m
  for (const radius of [1000, 10000]) {   // further off only where there are few
    const d = await wiki('commons.wikimedia.org', { action: 'query', generator: 'geosearch', ggscoord: `${ll.lat.toFixed(3)}|${ll.lng.toFixed(3)}`, ggsradius: String(radius), ggslimit: '50', ggsnamespace: '6',
      prop: 'imageinfo|coordinates', colimit: '50', iiprop: 'url|mime|extmetadata', iiurlwidth: '320', iiextmetadatafilter: 'Artist|LicenseShortName|ImageDescription' });
    if (!d) return null;
    const had = new Set(), list = (d.query?.pages || []).map(p => {
      const i = p.imageinfo?.[0], m = i?.extmetadata || {}, c = p.coordinates?.[0], title = String(p.title || '').replace(/^File:|\.\w+$/g, '');
      return i && c ? { src: i.thumburl || '', w: i.thumbwidth, h: i.thumbheight, page: i.descriptionurl || '', text: clip(plainText(m.ImageDescription?.value) || title, 140), title, by: clip(plainText(m.Artist?.value), 50), licence: plainText(m.LicenseShortName?.value), mime: i.mime, d: km(ll, { lat: c.lat, lng: c.lon }), at: `${c.lat.toFixed(4)},${c.lon.toFixed(4)}` } : null;
    }).filter(x => x && x.mime === 'image/jpeg' && x.licence && picture(x.src) && x.page.startsWith('https://commons.wikimedia.org/') && !ADULT.test(`${x.title} ${x.text}`))
      .sort((a, b) => a.d - b.d).filter(x => !had.has(x.at) && had.add(x.at)).slice(0, 12);
    if (list.length >= 4 || radius > 1000) return list;
  }
}

/* ---- NASA POWER: the usual weather of each month, averages over 25 years for an area about 50 km wide */
async function climate(ll) {   // {months: [{t: mean, range: day minus night, rain: mm, sun: kWh per m² a day}], sun: of the year, ele: height of that area, from, to}; the spot is rounded to about 10 km
  const d = await plain(`https://power.larc.nasa.gov/api/temporal/climatology/point?parameters=T2M,T2M_RANGE,PRECTOTCORR_SUM,ALLSKY_SFC_SW_DWN&community=RE&longitude=${ll.lng.toFixed(1)}&latitude=${ll.lat.toFixed(1)}&format=JSON`);
  const get = (k, m) => { const v = d?.properties?.parameter?.[k]?.[m]; return Number.isFinite(v) && v > -900 ? v : null; };   // -999: not known
  const months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(' ').map(m => ({ t: get('T2M', m), range: get('T2M_RANGE', m), rain: get('PRECTOTCORR_SUM', m), sun: get('ALLSKY_SFC_SW_DWN', m) }));
  if (months.some(m => m.t === null || m.range === null || m.rain === null)) return null;
  const years = String(d.header?.range || '').match(/\b(?:19|20)\d\d\b/g) || [];
  return { months, sun: months.every(m => m.sun !== null) ? get('ALLSKY_SFC_SW_DWN', 'ANN') : null, ele: d.geometry?.coordinates?.[2], from: years[0] || '', to: years[1] || '' };
}

/* ---- Open-Meteo: weather, air and local time */
const SKY = { 0: 'clear sky', 1: 'mostly clear', 2: 'partly cloudy', 3: 'cloudy', 45: 'fog', 48: 'freezing fog', 51: 'light drizzle', 53: 'drizzle', 55: 'heavy drizzle', 56: 'freezing drizzle', 57: 'freezing drizzle', 61: 'light rain', 63: 'rain', 65: 'heavy rain', 66: 'freezing rain', 67: 'freezing rain',
  71: 'light snow', 73: 'snow', 75: 'heavy snow', 77: 'snow grains', 80: 'light showers', 81: 'showers', 82: 'violent showers', 85: 'snow showers', 86: 'heavy snow showers', 95: 'thunderstorm', 96: 'thunderstorm with hail', 99: 'thunderstorm with hail' };
const AIR = [[50, 'good'], [100, 'moderate'], [150, 'unhealthy for sensitive people'], [200, 'unhealthy'], [300, 'very unhealthy'], [1e9, 'hazardous']];
const ICONS = [[0, '☀️'], [2, '🌤️'], [3, '☁️'], [48, '🌫️'], [57, '🌦️'], [67, '🌧️'], [77, '🌨️'], [82, '🌧️'], [86, '🌨️'], [99, '⛈️']];   // up to this weather code
const FROM = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
/* Waves, and the tides of a model of the oceans: its sea level for every hour; the turns are read between the hours. Null away from the sea.
   Asked for in GMT: with the time zone of a place half an hour apart, as India's, the service labels the values of 5:30 with 5:00. */
async function marine(ll, shift) {   // shift: seconds ahead of GMT there, or a promise of it
  const d = await plain(`https://marine-api.open-meteo.com/v1/marine?latitude=${ll.lat.toFixed(2)}&longitude=${ll.lng.toFixed(2)}&timezone=GMT&current=wave_height,wave_period,sea_surface_temperature&hourly=sea_level_height_msl&past_days=1&forecast_days=3`), c = d?.current;
  return d && { wave: c?.wave_height == null ? null : { h: c.wave_height, every: c.wave_period, water: c.sea_surface_temperature }, tide: tides(d.hourly, await shift) };
}
function tides(hourly, shift = 0, now = Date.now()) {   // {next: [{high, m, time, day}], range}; times of the place, `day` if it is not today there
  const all = hourly?.sea_level_height_msl || [], first = all.findIndex(x => x != null), rest = first < 0 ? [] : all.slice(first), end = rest.findIndex(x => x == null), v = end < 0 ? rest : rest.slice(0, end);
  const from = Date.parse(`${hourly?.time?.[first]}Z`), at = Math.max(0, Math.floor((now - from) / 36e5)), day = v.slice(at, at + 25);
  if (!(from > 0) || day.length < 25) return null;
  const turns = [], mean = v.reduce((a, x) => a + x, 0) / v.length;   // the model's zero can lie half a metre beside the water of these days
  for (let i = 1, j; i < v.length - 1; i = j + 1) {
    for (j = i; v[j + 1] === v[i];) j++;   // hours with the same level: the turn is in the middle of them, if it is one
    const [a, b, c] = [v[i - 1], v[i], v[j + 1]], high = b > a && b > c;
    if (c == null || (!high && !(b < a && b < c))) continue;
    const x = j > i ? (j - i) / 2 : (a - c) / (2 * (a - 2 * b + c));   // else the top of the parabola through the three
    turns.push({ high, at: from + (i + x) * 36e5, m: (j > i ? b : b - (a - c) * x / 4) - mean });
  }
  for (let i = 1; i < turns.length;) if (Math.abs(turns[i].m - turns[i - 1].m) < 0.05) { turns.splice(i - 1, 2); i = Math.max(1, i - 1); } else i++;   // a ripple, not a tide
  const say = t => new Date(Math.round(t / 3e5) * 3e5 + shift * 1000).toISOString(), today = new Date(now + shift * 1000).toISOString().slice(0, 10);
  return { range: Math.max(...day) - Math.min(...day), next: turns.filter(t => t.at > now).slice(0, 4).map(t => {
    const [date, time] = say(t.at).split('T');
    return { high: t.high, m: t.m, time: time.slice(0, 5), day: date === today ? '' : new Date(`${date}T12:00Z`).toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' }) };
  }) };
}
async function weather(ll, sea = false) {   // the spot is rounded to about 1 km before it is sent; at sea with the waves and tides
  const at = `latitude=${ll.lat.toFixed(2)}&longitude=${ll.lng.toFixed(2)}&timezone=auto`;
  const airP = plain(`https://air-quality-api.open-meteo.com/v1/air-quality?${at}&current=us_aqi`);
  const wP = plain(`https://api.open-meteo.com/v1/forecast?${at}&current=temperature_2m,weather_code,wind_speed_10m,wind_gusts_10m,wind_direction_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,uv_index_max&forecast_days=7`), seaP = sea ? marine(ll, wP.then(x => x?.utc_offset_seconds || 0)) : null, w = await wP;
  if (!w?.current) return null;
  const aqi = (await airP)?.current?.us_aqi, water = await seaP, c = w.current, d = w.daily || {}, n = Math.round;
  return { zone: w.timezone, shift: w.utc_offset_seconds, temp: n(w.current.temperature_2m), sky: SKY[w.current.weather_code] || '', hi: n(d.temperature_2m_max?.[0]), lo: n(d.temperature_2m_min?.[0]), rain: d.precipitation_probability_max?.[0], uv: d.uv_index_max?.[0] == null ? null : n(d.uv_index_max[0]),
    days: (d.time || []).map((day, i) => d.temperature_2m_max?.[i] != null && ({ day, icon: ICONS.find(([x]) => d.weather_code?.[i] <= x)?.[1] || '', sky: SKY[d.weather_code?.[i]] || '', hi: n(d.temperature_2m_max?.[i]), lo: n(d.temperature_2m_min?.[i]), rain: d.precipitation_probability_max?.[i] })).slice(1).filter(Boolean),
    rise: d.sunrise?.[0]?.slice(11, 16), set: d.sunset?.[0]?.slice(11, 16), wind: c.wind_speed_10m == null ? null : { v: c.wind_speed_10m, gust: c.wind_gusts_10m, from: FROM[n((c.wind_direction_10m || 0) / 45) % 8] },
    wave: water?.wave || null, tide: water?.tide || null, aqi: aqi == null ? null : n(aqi), air: aqi == null ? '' : AIR.find(([x]) => aqi <= x)[1] };
}
/* ---- US Geological Survey (public domain): the earthquakes of the last twelve months within 100 km, of magnitude 4 and more */
async function quakes(ll) {   // the spot is rounded to about 10 km before it is sent
  const since = new Date(Date.now() - 365 * 864e5).toISOString().slice(0, 10), MOST = 50;
  const d = await plain(`https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&latitude=${ll.lat.toFixed(1)}&longitude=${ll.lng.toFixed(1)}&maxradiuskm=100&minmagnitude=4&starttime=${since}&orderby=magnitude&limit=${MOST}`);
  const list = (d?.features || []).filter(f => f.properties?.type === 'earthquake' && f.properties.mag >= 4), top = list[0]?.properties;
  return top ? { n: list.length, more: list.length >= MOST, mag: top.mag, place: String(top.place || ''), day: new Date(top.time).toISOString().slice(0, 10), url: /^https:\/\/earthquake\.usgs\.gov\//.test(top.url || '') ? top.url : '' } : null;
}
function clock(zone) {   // the time there now, and how far it is from here
  try {
    const now = new Date(), text = new Intl.DateTimeFormat('en-IN', { timeZone: zone, weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(now);
    const off = z => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: z, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' }).formatToParts(now).map(x => [x.type, +x.value])); return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) / 6e4; };
    const min = off(zone) - off(Intl.DateTimeFormat().resolvedOptions().timeZone), h = Math.floor(Math.abs(min) / 60), m = Math.abs(min) % 60;
    return { text, diff: min ? `${h ? `${h} h` : ''}${h && m ? ' ' : ''}${m ? `${m} min` : ''} ${min > 0 ? 'ahead of' : 'behind'} you` : '' };
  } catch { return null; }
}
function shift(zone) {   // when the clocks there change next, within a year, and by how many minutes: { day: '28 Mar 2027', by: 60 }
  try {
    const f = new Intl.DateTimeFormat('en-US', { timeZone: zone, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' }), WEEK = 7 * 864e5;
    const off = t => { const p = Object.fromEntries(f.formatToParts(t).map(x => [x.type, +x.value])); return Math.round(Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) / 6e4) - Math.floor(t / 6e4); };
    const now = Date.now(), was = off(now);
    for (let t = now + WEEK; t < now + 54 * WEEK; t += WEEK) if (off(t) !== was) {
      let lo = t - WEEK, hi = t;
      while (hi - lo > 6e4) { const mid = (lo + hi) / 2; if (off(mid) === was) lo = mid; else hi = mid; }
      return { day: new Intl.DateTimeFormat('en-GB', { timeZone: zone, day: 'numeric', month: 'short', year: 'numeric' }).format(hi), by: off(hi) - was };
    }
  } catch { /* a zone that this browser doesn't know */ }
  return null;
}
return { LANGS, qid, entity, names, facts, leaders, article, guide, gallery, readable, page, around, seek, photos, climate, weather, marine, tides, quakes, clock, shift, word, shorten };
})();
