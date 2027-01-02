/* What OpenStreetMap's tags say about a shop, hotel or museum, in words (window.TAGS): opening hours, contact, food, tickets …
   TAGS.rows(tags, address, zone) → [{k, v, small, url}], plain text that the caller escapes. Tags: https://wiki.openstreetmap.org/wiki/Key:opening_hours */
window.TAGS = (() => {
'use strict';
const DAY = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'], WORD = { Mo: 'Mon', Tu: 'Tue', We: 'Wed', Th: 'Thu', Fr: 'Fri', Sa: 'Sat', Su: 'Sun', PH: 'public holidays', SH: 'school holidays', off: 'closed' };
function hours(v) {   // "Mo-Fr 09:00-18:00; Su off" → ["Mon–Fri 09:00–18:00", "Sun closed"]
  if (v.trim() === '24/7') return ['Day and night, every day'];
  return v.split(/;|\|\|/).map(s => s.trim()).filter(Boolean).map(s => s.replace(/\s*,\s*/g, ', ').replace(/([a-z\d])\s*-\s*(?=[a-z\d])/gi, '$1–').replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH|SH|off)\b/g, w => WORD[w]));
}
/* Open now? {open, till} or {open: false, from}; null when the hours are written in a way that this small reader doesn't know: better no
   answer than a wrong one. Public holidays (PH) are the caller's business: on such a day it must not ask. */
const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], MON = MONTH.join('|');
const DAYS = '(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)', TIME = '\\d{1,2}:\\d{2}\\s*-\\s*\\d{1,2}:\\d{2}';
const RULE = new RegExp(`^(?:(${DAYS}(?:\\s*[-,]\\s*${DAYS})*)\\s*:?\\s*)?(off|closed|${TIME}(?:\\s*,\\s*${TIME})*)$`), SPAN = new RegExp(`^(${MON}) (\\d{1,2})(?:\\s*-\\s*(?:(${MON}) )?(\\d{1,2}))?$`);
function closures(rule) {   // "Dec 25, Nov 1-Mar 31 off" → [[1225, 1225], [1101, 331]] (month and day); null for anything else
  const m = /^(.*\S)\s+(?:off|closed)$/.exec(rule), at = (mon, day) => (MONTH.indexOf(mon) + 1) * 100 + +day;
  const list = (m ? m[1].replace(/:$/, '') : '').split(',').map(x => SPAN.exec(x.trim())).map(x => x && [at(x[1], x[2]), x[4] ? at(x[3] || x[1], x[4]) : at(x[1], x[2])]);
  return list.every(Boolean) ? list : null;
}
function open(v, zone, now = new Date()) {
  if (v.trim() === '24/7') return { open: true };
  const week = Array.from({ length: 7 }, () => []), shut = [];
  for (const rule of v.split(';').map(s => s.trim()).filter(Boolean)) {
    const m = RULE.exec(rule);
    if (!m) { const c = closures(rule); if (!c) return null; shut.push(...c); continue; }
    const days = new Set(), times = /off|closed/.test(m[2]) ? [] : m[2].split(',').map(t => { const [a, b] = t.split('-').map(x => { const [h, i] = x.split(':').map(Number); return h * 60 + i; }); return [a, b >= 1440 ? b - 1440 : b]; });
    for (const part of (m[1] || 'Mo-Su').split(',')) {
      const [a, b = a] = part.split('-').map(x => DAY.indexOf(x.trim()));
      if (a >= 0 && b >= 0) for (let d = a; ; d = (d + 1) % 7) { days.add(d); if (d === b) break; }
    }
    for (const d of days) week[d] = times;   // a later rule replaces an earlier one
  }
  let clock;
  try { clock = new Intl.DateTimeFormat('en-US', { timeZone: zone, weekday: 'short', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', hourCycle: 'h23' }); } catch { return null; }
  const at = shift => Object.fromEntries(clock.formatToParts(new Date(+now + shift * 864e5)).map(x => [x.type, x.value]));
  const on = shift => { const p = at(shift), md = +p.month * 100 + +p.day; return shut.some(([a, b]) => (a <= b ? md >= a && md <= b : md >= a || md <= b)) ? [] : week[DAY.indexOf(p.weekday.slice(0, 2))]; };
  const p = at(0), t = +p.hour * 60 + +p.minute, text = m => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
  const yes = (b, next) => (b === 0 && on(next).some(([a]) => a === 0) ? { open: true } : { open: true, till: text(b) });   // midnight is no end when the next day goes on
  for (const [a, b] of on(-1)) if (b <= a && t < b) return yes(b, 1);   // since yesterday evening
  for (const [a, b] of on(0)) if (t >= a && (b <= a || t < b)) return yes(b, 1);
  const next = on(0).map(x => x[0]).filter(a => a > t).sort((x, y) => x - y)[0];
  return { open: false, from: next === undefined ? '' : text(next) };
}
const words = v => String(v).split(';').map(s => s.trim().replace(/_/g, ' ')).filter(Boolean).join(', ');
const PEOPLE = /\b(indian|chinese|italian|japanese|thai|mexican|french|greek|turkish|korean|vietnamese|american|spanish|german|lebanese|arab|persian|pakistani|nepali|nepalese|bengali|punjabi|gujarati|rajasthani|goan|tibetan|indonesian|malaysian|filipino|portuguese|brazilian|peruvian|argentinian|ethiopian|moroccan|russian|ukrainian|polish|georgian|asian|mediterranean|african|european|british|irish|belgian|swiss|austrian|hungarian|syrian|israeli|egyptian|afghan|hawaiian|cantonese|sichuan)\b/g;
const PAY = { cards: 'cards', credit_cards: 'credit cards', debit_cards: 'debit cards', visa: 'Visa', mastercard: 'Mastercard', american_express: 'American Express', upi: 'UPI', cash: 'cash', contactless: 'contactless', apple_pay: 'Apple Pay', google_pay: 'Google Pay', alipay: 'Alipay', wechat: 'WeChat Pay', m_pesa: 'M-Pesa', pix: 'Pix' };
function web(v) { try { const u = new URL(/^https?:\/\//i.test(v) ? v : `https://${v}`); return /^https?:$/.test(u.protocol) && u.hostname.includes('.') ? u.href : ''; } catch { return ''; } }
const dial = v => {   // "+44 (0)20 7323 8299 ext. 14" → tel:+442073238299; '' for what a phone can't simply dial
  const s = v.replace(/\s*(?:ext|extn|extension|x)\.?\s*\d+\s*$/i, '').split('/')[0].replace(/^(\s*(?:\+|00)[\d\s-]*)\(0\)/, '$1'), n = s.replace(/[^\d+]/g, '');
  return /[a-z*#]/i.test(s) || !/^\+?\d{3,}$/.test(n) ? '' : `tel:${n}`;
};
function rows(t, address = '', zone = '', holiday) {   // holiday: the name of today's public holiday there, '' = none, undefined = not known
  const list = [], put = (k, v, small = '', url = '') => { if (v) list.push({ k, v, small, url }); }, get = (...keys) => { for (const k of keys) if (t[k]) return String(t[k]).trim(); return ''; };
  const yes = k => /^(yes|only|designated|limited)$/.test(t[k] || ''), when = get('opening_hours'), lines = when ? hours(when) : [], now = when && zone && (holiday === '' || (holiday === undefined && !/\bPH\b/.test(when))) ? open(when, zone) : null;
  if (holiday && when) lines.push(`today is a public holiday (${holiday}), hours may differ`);
  if (now) put('Opening hours', now.open ? `Open now${now.till ? `, until ${now.till}` : ''}` : `Closed now${now.from ? `, opens at ${now.from}` : ''}`, lines.join(' · ')); else put('Opening hours', lines.join(' · '));
  for (const v of get('phone', 'contact:phone', 'mobile', 'contact:mobile').split(/[;,]/).map(s => s.trim()).filter(s => (s.match(/\d/g) || []).length >= 3).slice(0, 2)) put('Phone', v, '', dial(v));
  const site = web(get('website', 'contact:website', 'url').split(';')[0]); if (site) put('Website', site.replace(/^https?:\/\/(www\.)?|\/$/gi, '').slice(0, 48), '', site);
  const mail = get('email', 'contact:email').split(';')[0].trim(); if (/^[^\s@<>"']+@[^\s@<>"']+$/.test(mail)) put('Email', mail, '', `mailto:${mail}`);
  put('Address', address, get('level') ? `Floor ${words(get('level'))}` : '');
  put('Food', [words(get('cuisine')).replace(PEOPLE, w => w[0].toUpperCase() + w.slice(1)), ...Object.entries({ vegetarian: 'vegetarian', vegan: 'vegan', halal: 'halal', kosher: 'kosher', jain: 'Jain', gluten_free: 'gluten-free' }).filter(([k]) => yes(`diet:${k}`)).map(([k, n]) => (t[`diet:${k}`] === 'only' ? `only ${n}` : `${n} dishes`))].filter(Boolean).join(', ').replace(/^./, c => c.toUpperCase()));
  put('Hotel class', /^[1-7](\.5)?S?$/.test(get('stars')) ? `${parseFloat(get('stars'))} stars${/S/.test(get('stars')) ? ' superior' : ''}` : '', get('rooms') ? `${get('rooms')} rooms` : '');
  put('Entry', get('charge') || (t.fee === 'no' ? 'Free' : t.fee === 'yes' ? 'With a ticket' : ''));
  put('Wheelchair', { yes: 'Step-free', limited: 'Partly step-free', no: 'Not step-free', designated: 'Step-free' }[t.wheelchair], yes('toilets:wheelchair') ? 'With a toilet for wheelchair users' : '');
  put('Wi-Fi', /wlan|wifi|yes/.test(get('internet_access')) ? (t['internet_access:fee'] === 'no' ? 'Free' : t['internet_access:fee'] === 'yes' ? 'For a fee' : 'Yes') : '');
  put('Pays with', Object.keys(PAY).filter(k => yes(`payment:${k}`)).map(k => PAY[k]).join(', ').replace(/^./, c => c.toUpperCase()));
  put('Also', Object.entries({ takeaway: 'takeaway', delivery: 'delivery', outdoor_seating: 'tables outside', drive_through: 'drive-through', air_conditioning: 'air conditioning', reservation: 'takes reservations' }).filter(([k]) => yes(k) || (k === 'reservation' && /^(required|recommended)$/.test(t[k] || ''))).map(([, n]) => n).join(', ').replace(/^./, c => c.toUpperCase()));
  put('Run by', words(get('operator')));
  return list;
}
return { hours, open, rows };
})();
