// Builds navwarn.json: NAVAREA warnings in force for all 21 NAVAREAs (plus coastal regions when available).
// Source: SeaLagom free plain-text feeds (www.sealagom.com), which collect the NAVAREA coordinators' broadcasts.
import { writeFileSync, readFileSync, existsSync } from 'node:fs';
const ROMAN = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII', 'XIII', 'XIV', 'XV', 'XVI', 'XVII', 'XVIII', 'XIX', 'XX', 'XXI'];
const UA = 'PassagePlanner-navwarn/1.0 (+https://navigator-isle.github.io)';
const HEAD = /^(.+?\S)\s{2,}(\d{4}-\d\d-\d\d \d\d:\d\d) UTC\s*$/;
async function get(url, tries = 3) {
  for (let i = 0; i < tries; i++) {
    try { const r = await fetch(url, { headers: { 'User-Agent': UA }, signal: AbortSignal.timeout(45000) }); if (r.ok) return r; console.log(url, 'HTTP', r.status); }
    catch (e) { console.log(url, e.message); }
    await new Promise(r => setTimeout(r, 4000 * (i + 1)));
  }
  return null;
}
function parse(txt, area) {
  const out = []; let cur = null;
  for (const line of txt.replace(/\r/g, '').split('\n').slice(1)) {
    const m = line.match(HEAD);
    if (m && /\d/.test(m[1]) && m[1].length < 80) { if (cur) out.push(cur); cur = { id: m[1].replace(/\s+/g, ' '), a: area, d: m[2].replace(' ', 'T') + 'Z', t: [] }; continue; }
    if (cur) cur.t.push(line);
  }
  if (cur) out.push(cur);
  return out.map(w => ({ ...w, t: w.t.join('\n').trim() })).filter(w => w.t);
}
const res = { fetched: new Date().toISOString(), source: 'SeaLagom, www.sealagom.com – collected from the NAVAREA coordinators and coastal authorities', areas: {}, w: [] };
for (let n = 1; n <= 21; n++) {
  const area = 'NAVAREA ' + ROMAN[n];
  const r = await get(`https://www.sealagom.com/feeds/warnings.txt?navarea=${n}&limit=500`);
  if (!r) { res.areas[area] = { ok: false }; continue; }
  if (n === 11) console.log('CORS header:', r.headers.get('access-control-allow-origin'));
  const L = parse(await r.text(), area);
  res.areas[area] = { ok: true, n: L.length }; res.w.push(...L);
}
// coastal regions (if the public list is available without a key)
try {
  const r = await get('https://www.sealagom.com/api/v2/coastal/', 1);
  if (r) {
    let j = await r.json(); const regs = [...(j.results || [])];
    for (let k = 0; k < 20 && j.next; k++) { const rn = await get(j.next, 2); if (!rn) break; j = await rn.json(); regs.push(...(j.results || [])); }
    console.log('coastal regions:', regs.length, regs.map(g => g.title || g.name).join(', '));
    for (const g of regs) {
      const nm = 'Coastal ' + (g.country || g.title || g.name || g.id);
      const rr = await get(`https://www.sealagom.com/feeds/warnings.txt?coastal=${encodeURIComponent(g.id)}&limit=500`, 2);
      if (!rr) continue; const L = parse(await rr.text(), nm).map(w => ({ ...w, id: w.id.replace(/^(.+?) Coastal \1 /, '$1 ') })); if (L.length) { const o = res.areas[nm] || { ok: true, n: 0, c: g.country || '' }; o.n += L.length; res.areas[nm] = o; res.w.push(...L); }
    }
  }
} catch (e) { console.log('coastal:', e.message); }
// AUSCOAST (Australian coastal) warnings come inside NAVAREA X; US long-range HYDROPAC / HYDROLANT / HYDROARC inside the US coastal feed
for (const w of res.w) {
  let to = null, c = '';
  if (w.a === 'NAVAREA X' && /AUSCOAST/i.test(w.id)) { to = 'Coastal Australia'; c = 'Australia'; w.id = w.id.replace(/^NAVAREA X /, ''); }
  else if (w.a === 'Coastal US') { const m = w.id.match(/^(?:US\s+)?(?:Coastal\s+)?(HYDROPAC|HYDROLANT|HYDROARC)\b/); if (m) { to = m[1]; w.id = w.id.replace(/^(?:US\s+)?(?:Coastal\s+)?/, ''); } }
  if (to) { const o = res.areas[to] || (res.areas[to] = { ok: true, n: 0, c }); o.n++; if (res.areas[w.a]) res.areas[w.a].n--; w.a = to; }
  if (/^Coastal /.test(w.a)) { const c0 = w.a.replace(/^Coastal /, ''); w.id = w.id.split(c0 + ' Coastal ').join(''); }
}
for (const [k, v] of Object.entries(res.areas)) if (v.ok && v.n <= 0 && /^Coastal /.test(k)) delete res.areas[k];
const okAreas = Object.values(res.areas).filter(a => a.ok).length;
console.log('areas ok', okAreas, 'warnings', res.w.length);
if (okAreas < 10) { console.log('Too few areas – keeping the previous file'); process.exit(0); }
// ---- English translation of non-English warnings (Chinese, Japanese, Korean, Russian, Arabic …), cached between runs
import { createHash as _h } from 'node:crypto';
const NONLAT = /[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff]/;
let TR = {}; try { TR = JSON.parse(readFileSync('navwarn/tr-cache.json', 'utf8')); } catch { }
const TRN = {}; let trNew = 0, trFail = 0; const t0 = Date.now();
async function translate(text) {
  const parts = []; let cur = '';
  for (const line of text.split('\n')) { if ((cur + line).length > 1400 && cur) { parts.push(cur); cur = ''; } cur += line + '\n'; }
  if (cur) parts.push(cur);
  let out = '';
  for (const p of parts) {
    const u = 'https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q=' + encodeURIComponent(p);
    const r = await fetch(u, { headers: { 'User-Agent': 'Mozilla/5.0' }, signal: AbortSignal.timeout(20000) });
    if (r.status === 429) { await new Promise(r => setTimeout(r, 30000)); throw new Error('HTTP 429'); }
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json(); out += (j[0] || []).map(x => x[0]).join('');
    await new Promise(r => setTimeout(r, 150));
  }
  return out.trim();
}
for (const w of res.w) {
  if (!NONLAT.test(w.t)) continue;
  const k = _h('sha1').update(w.t).digest('hex').slice(0, 16);
  if (TR[k]) { w.e = TR[k]; TRN[k] = TR[k]; continue; }
  if (trFail > 6 || Date.now() - t0 > 9 * 60e3) continue;
  try { let e = await translate(w.t); if (e) { e = e.replace(/(?:Aviation|Navigation|Shipping) Police/g, 'Navigation Warning'); w.e = e; TRN[k] = e; trNew++; } } catch (e) { trFail++; console.log('translate', e.message); }
}
console.log('translated new', trNew, 'cached', Object.keys(TRN).length - trNew, 'failed', trFail);
// ---- write one small file per area plus an index with each area's extent, so the app downloads only what is near the route
import { mkdirSync, readdirSync, unlinkSync } from 'node:fs';
import { createHash } from 'node:crypto';
const POS = /(\d{1,2})[-°](\d{1,2}(?:\.\d+)?)(?:[-'′](\d{1,2}(?:\.\d+)?))?['′"″]*\s*([NS])[\s,，、.\/]*(\d{1,3})[-°](\d{1,2}(?:\.\d+)?)(?:[-'′](\d{1,2}(?:\.\d+)?))?['′"″]*\s*([EW])/g;
const slug = s => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
mkdirSync('navwarn', { recursive: true });
const index = { fetched: res.fetched, source: res.source, areas: [] }; const keep = new Set(['index.json', 'tc.json', 'tp.json']);
const seen = new Set();
for (const [area, info] of Object.entries(res.areas)) {
  if (!info.ok) { index.areas.push({ a: area, ok: false }); continue; }
  const L = res.w.filter(w => w.a === area && !seen.has(w.id) && seen.add(w.id)).map(({ id, d, t, e }) => (e ? { id, d, t, e } : { id, d, t }));
  let s = 90, n = -90, lons = [];
  for (const w of L) for (const m of w.t.matchAll(POS)) {
    let la = +m[1] + parseFloat(m[2]) / 60 + (m[3] ? parseFloat(m[3]) / 3600 : 0), lo = +m[5] + parseFloat(m[6]) / 60 + (m[7] ? parseFloat(m[7]) / 3600 : 0);
    if (m[4] === 'S') la = -la; if (m[8] === 'W') lo = -lo; if (Math.abs(la) > 90 || Math.abs(lo) > 180 || parseFloat(m[2]) >= 60 || parseFloat(m[6]) >= 60) continue;
    s = Math.min(s, la); n = Math.max(n, la); lons.push(lo);
  }
  // smallest longitude span (handles areas across 180°)
  let box = null;
  if (lons.length) { lons.sort((x, y) => x - y); let gap = -1, at = 0; for (let i = 0; i < lons.length; i++) { const nx = i + 1 < lons.length ? lons[i + 1] : lons[0] + 360; if (nx - lons[i] > gap) { gap = nx - lons[i]; at = i; } }
    const w0 = lons[(at + 1) % lons.length], e0 = lons[at]; box = [+s.toFixed(2), +w0.toFixed(2), +n.toFixed(2), +e0.toFixed(2)]; }
  const f = slug(area) + '.json', body = JSON.stringify({ a: area, w: L });
  writeFileSync('navwarn/' + f, body); keep.add(f);
  index.areas.push({ a: area, c: info.c || '', n: L.length, f, box, h: createHash('sha1').update(JSON.stringify(L)).digest('hex').slice(0, 10) });
}
writeFileSync('navwarn/tr-cache.json', JSON.stringify(TRN)); keep.add('tr-cache.json');
for (const f of readdirSync('navwarn')) if (!keep.has(f)) unlinkSync('navwarn/' + f);
writeFileSync('navwarn/index.json', JSON.stringify(index));
if (existsSync('navwarn.json')) unlinkSync('navwarn.json');
console.log('files', keep.size);
