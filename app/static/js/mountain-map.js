// The mountain map: Bansko's runs and lifts on real terrain, with "Where am I?".
// Runs, lifts, land cover (c) OpenStreetMap contributors. Not for navigation or safety.
import * as T from '../vendor/three.module.min.js';

const root = document.getElementById('mountain-map');
const cfg = JSON.parse(document.getElementById('mountain-map-data').textContent);
const $ = id => document.getElementById(id);
const stage = $('map-stage'), panel = $('map-panel'), status = $('map-where'), badges = $('map-badges');
const HEX = {green: 0x1fa653, blue: 0x1f86ea, red: 0xe8343a, black: 0x14171d};
const WORD = {green: 'Green (easiest)', blue: 'Blue (easy)', red: 'Red (medium)', black: 'Black (hard)'};
const EXAG = 1.3, UNIT = 100; // 1 unit = 100 m
// Small screens get fewer trees; devices short on memory also get a smaller picture of the ground.
const small = innerWidth < 760, lite = (navigator.deviceMemory || 8) <= 4;
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// Conditions start here, before the terrain files, so the chip works while the map is still loading and without a sign-in.
const snow = cfg.conditions && $('map-snow-open') ? import(cfg.conditions.js).then(m => m.start({cfg, $})).catch(error => { $('map-snow-open').hidden = true; console.warn('Conditions unavailable', error); }) : null;
const [runsData, meta, bin, places] = await Promise.all([
  fetch(cfg.runs).then(r => r.json()), fetch(cfg.meta).then(r => r.json()),
  fetch(lite || !cfg.heightsBig ? cfg.heights : cfg.heightsBig).then(r => r.arrayBuffer()),
  cfg.places ? fetch(cfg.places).then(r => r.json()).catch(() => ({})) : {}]);
const grid = new Uint16Array(bin), N = Math.round(Math.sqrt(grid.length));
const [west, south, east, north] = meta.bbox;
const midLat = (south + north) / 2, KX = 111320 * Math.cos(midLat * Math.PI / 180), KY = 110540;
const W = (east - west) * KX / UNIT, H = (north - south) * KY / UNIT;
const inBox = (lon, lat) => lon >= west && lon <= east && lat >= south && lat <= north;
const metres = (a, b) => Math.hypot((a[0] - b[0]) * KX, (a[1] - b[1]) * KY);
function heightM(lon, lat) {
  const u = Math.min(Math.max((lon - west) / (east - west), 0), 1) * (N - 1), v = Math.min(Math.max((north - lat) / (north - south), 0), 1) * (N - 1);
  const a = Math.floor(u), b = Math.floor(v), c = Math.min(a + 1, N - 1), d = Math.min(b + 1, N - 1);
  const top = grid[b * N + a] * (1 - (u - a)) + grid[b * N + c] * (u - a), low = grid[d * N + a] * (1 - (u - a)) + grid[d * N + c] * (u - a);
  return top * (1 - (v - b)) + low * (v - b);
}
const lonOf = x => west + (x + W / 2) * UNIT / KX, latOf = z => north - (z + H / 2) * UNIT / KY;
const groundY = (x, z) => (heightM(lonOf(x), latOf(z)) - meta.minM) * EXAG / UNIT;
const world = (lon, lat, lift = 0) => new T.Vector3((lon - west) * KX / UNIT - W / 2, (heightM(lon, lat) - meta.minM) * EXAG / UNIT + lift, (north - lat) * KY / UNIT - H / 2);
// A point every 25 m or so, so "nearest run" is accurate.
function dense(pts) {
  const out = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const steps = Math.max(1, Math.ceil(metres(pts[i - 1], pts[i]) / 25));
    for (let s = 1; s <= steps; s++) out.push([pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * s / steps, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * s / steps]);
  }
  return out;
}
const runs = runsData.runs.map(run => ({...run, parts: run.parts.map(p => ({...p, raw: p.pts, pts: dense(p.pts)}))}));
runs.forEach(run => { const all = run.parts.flatMap(p => p.pts); run.mid = run.parts.slice().sort((a, b) => b.pts.length - a.pts.length)[0].pts; run.mid = run.mid[Math.floor(run.mid.length / 2)]; run.all = all; });
const byRef = Object.fromEntries(runs.map(r => [r.ref, r]));

// ---- what a place on the mountain is called -------------------------------
function nearest(lon, lat) {
  let best = null;
  for (const run of runs) for (const p of run.all) { const d = metres(p, [lon, lat]); if (!best || d < best.d) best = {run, d}; }
  return best;
}
function describe(lon, lat, who) {
  const you = who === 'friend' ? 'Your friend is' : 'You are';
  if (!inBox(lon, lat)) return {text: `${you} not on the mountain right now. The dot shows up inside the ski area.`, run: null};
  const near = nearest(lon, lat), alt = Math.round(heightM(lon, lat) / 10) * 10;
  if (near.d <= 60) return {text: `${you} on Run ${near.run.ref}, ${near.run.name}. ${WORD[near.run.colour]}. About ${alt} m up.`, run: near.run};
  if (near.d <= 400) return {text: `${you} ${Math.round(near.d / 10) * 10} m from Run ${near.run.ref}, ${near.run.name}. About ${alt} m up.`, run: near.run};
  return {text: `${you} away from the marked runs, about ${alt} m up.`, run: null};
}

// ---- the panel and the list work with or without 3D ------------------------
let selected = null, view = null, closed = new Set(cfg.closed || []), closedRuns = new Set(cfg.closedRuns || []);
const caption = $('map-caption'), say = text => { if (caption) { caption.textContent = text; caption.hidden = !text || (!status.hidden && status.textContent === text); } };
// The status line sits on the map (22 Dec 2026): a tap puts it away, a link inside it still works.
status.addEventListener('click', e => { if (!e.target.closest('a')) status.hidden = true; });
function select(ref, fly = true) {
  const run = byRef[ref]; if (!run) return;
  const typing = selected === run ? panel.querySelector('.map-tag-form:not([hidden]) input') : null;   // a redraw keeps a half-typed tag
  const kept = typing && {text: typing.value, focus: document.activeElement === typing}, said = selected === run ? panel.querySelector('.map-tag-msg')?.textContent : '';
  const told = selected === run ? panel.querySelector('.map-report-msg')?.textContent : '', picking = selected === run && panel.querySelector('.map-report-pick:not([hidden])');
  selected = run;
  panel.hidden = false;
  panel.innerHTML = `<p class="map-run-tag map-${run.colour}">Run ${run.ref}</p><h2>${run.name}</h2><dl>
   <div><dt>Level</dt><dd>${WORD[run.colour]}${run.hardest !== run.colour ? `, with a ${run.hardest} part` : ''}</dd></div>
   <div><dt>Length</dt><dd>${(run.lengthM / 1000).toFixed(1)} km</dd></div>
   <div><dt>Drop</dt><dd>${run.topM - run.bottomM} m (${run.topM} m down to ${run.bottomM} m)</dd></div>
   ${cfg.resortRead || reports[`run:${run.ref}`] ? `<div><dt>Today</dt><dd>${today(run)}</dd></div>` : ''}
   <div><dt>Lift to the top</dt><dd>${run.lift ? run.lift + (closed.has(run.lift) ? ' (closed right now)' : '') : 'Ride in from the run above'}</dd></div></dl>${reportBlock(run)}${tagBlock(run)}`;
  wireTags(run); wireReports(run);
  if (said) panel.querySelector('.map-tag-msg').textContent = said;
  if (told) panel.querySelector('.map-report-msg').textContent = told;
  if (picking) { panel.querySelector('.map-report-pick').hidden = false; panel.querySelector('.map-report-open').hidden = true; }
  if (kept) { const form = panel.querySelector('.map-tag-form'); form.hidden = false; panel.querySelector('.map-tag-add').hidden = true; form.text.value = kept.text; if (kept.focus) form.text.focus(); }
  say(`Run ${run.ref}, ${run.name}. ${WORD[run.colour]}.${closedRuns.has(run.ref) ? ' Closed right now.' : ''}`);
  document.querySelectorAll('[data-run]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.run === ref)));
  document.querySelectorAll('[data-spot]').forEach(b => b.setAttribute('aria-pressed', 'false'));
  view?.highlight(run, fly);
}
// ---- riders correcting the resort: a word shows at once; colours follow when two agree ----
const token = document.querySelector('meta[name=csrf-token]')?.content || '';
let reports = cfg.reports || {}, resort = cfg.resort || {lifts: [...closed], runs: [...closedRuns]};
const riders = n => n === 1 ? 'A rider says' : `${n} riders say`, ago = m => m < 1 ? 'just now' : m < 60 ? `${m} min ago` : `${Math.floor(m / 60)} h ${m % 60} min ago`;
function today(run) {
  const shut = closedRuns.has(run.ref), byResort = resort.runs.includes(run.ref) === shut;
  return `${shut ? 'Closed right now' : 'Open'}${cfg.resortRead && byResort ? ', says the resort' : byResort ? '' : ', say riders on it'}`;
}
function reportBlock(run) {
  const items = [[`run:${run.ref}`, `run ${run.ref}`], ...(run.lift ? [[`lift:${run.lift}`, `${run.lift} lift`]] : [])];
  const said = items.filter(([t]) => reports[t]).map(([t, what]) => { const r = reports[t];
    return `<li><span>${riders(r.riders)} ${esc(what)} is ${r.says}${r.against ? ` (${r.against} ${r.against === 1 ? 'says' : 'say'} not)` : ''}, ${ago(r.ago)}.</span>${r.mine ? '<em>Your word</em>' : `<button type="button" data-report="${r.id}" data-still="1" aria-pressed="${r.voted === 'still'}">Still true</button><button type="button" data-report="${r.id}" data-still="0" aria-pressed="${r.voted === 'gone'}">Not any more</button>`}</li>`; }).join('');
  return `<div class="map-report">${said ? `<ul>${said}</ul>` : ''}<button type="button" class="map-report-open">Resort wrong?</button>
   <div class="map-report-pick" hidden>${items.map(([t, what]) => `<p><span>${esc(what[0].toUpperCase() + what.slice(1))} is</span><button type="button" data-target="${esc(t)}" data-says="open">Open</button><button type="button" data-target="${esc(t)}" data-says="closed">Closed</button></p>`).join('')}</div>
   <p class="map-report-msg" role="status"></p></div>`;
}
function wireReports(run) {
  panel.querySelectorAll('[data-report]').forEach(b => b.addEventListener('click', () => sendReport('vote', {report: Number(b.dataset.report), still: b.dataset.still === '1'}, run)));
  panel.querySelectorAll('[data-target]').forEach(b => b.addEventListener('click', () => sendReport('report', {target: b.dataset.target, says: b.dataset.says}, run)));
  const open = panel.querySelector('.map-report-open'), pick = panel.querySelector('.map-report-pick');
  open?.addEventListener('click', () => { pick.hidden = false; open.hidden = true; });
}
async function sendReport(what, body, run) {
  let data;
  try {
    const r = await fetch(cfg.reportsUrl.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body)});
    data = await r.json();
  } catch { data = {error: 'That did not send. Try again in a moment.'}; }
  if (data.closed) { if (what === 'report') panel.querySelector('.map-report-pick')?.setAttribute('hidden', ''); setClosed(data.closed, data.closedRuns, data); }
  if (selected?.ref === run.ref && !data.closed) select(run.ref, false);
  const msg = panel.querySelector('.map-report-msg'); if (msg) msg.textContent = data.error || data.message || '';
  if (data.join) { const open = $('map-crew-open'); if (open && open.getAttribute('aria-expanded') !== 'true') open.click(); $('map-crew')?.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }
}
// ---- what each run is good for: riders suggest, Dan or Kevin approve, riders agree ----
let tags = cfg.tags || {}, tagWords = cfg.tagWords || [], only = '';
const tagBox = $('map-tags');
const words = document.createElement('datalist'); words.id = 'map-tag-words'; root.append(words);
function tagBlock(run) {
  const list = tags[run.ref] || [];
  return `<div class="map-tags-run"><h3>Good for</h3>${list.length ? `<ul>${list.map(t => `<li><button type="button" data-tag="${t.id}" aria-pressed="${t.mine}" aria-label="${esc(t.text)}, ${t.votes} agree. Tap if you agree.">${esc(t.text)}<span>${t.votes || ''}</span></button></li>`).join('')}</ul>` : '<p class="map-tags-none">Nothing yet.</p>'}
   <button type="button" class="map-tag-add">${cfg.staff ? 'Add a tag' : 'Suggest a tag'}</button>
   <form class="map-tag-form" hidden><input name="text" list="map-tag-words" maxlength="30" minlength="2" required autocomplete="off" placeholder="Side hits" aria-label="What is run ${run.ref} good for?"><button class="exp-button">Send</button></form>
   <p class="map-tag-msg" role="status"></p></div>`;
}
function wireTags(run) {
  panel.querySelectorAll('[data-tag]').forEach(b => b.addEventListener('click', () => sendTag('agree', {tag: Number(b.dataset.tag)}, run)));
  const form = panel.querySelector('.map-tag-form'), add = panel.querySelector('.map-tag-add');
  add?.addEventListener('click', () => { form.hidden = false; add.hidden = true; form.text.focus(); });
  form?.addEventListener('submit', e => { e.preventDefault(); sendTag('suggest', {run: run.ref, text: form.text.value}, run); });
}
async function sendTag(what, body, run) {
  let data;
  try {
    const r = await fetch(cfg.tagsUrl.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body)});
    data = await r.json();
  } catch { data = {error: 'That did not send. Try again in a moment.'}; }
  if (data.tags) { tags = data.tags; tagWords = data.suggestions || tagWords; drawTags(); if (what === 'suggest') panel.querySelector('.map-tag-form')?.setAttribute('hidden', ''); }
  if (selected?.ref === run.ref) select(run.ref, false);
  const msg = panel.querySelector('.map-tag-msg'); if (msg) msg.textContent = data.error || data.message || '';
  if (data.join) { const open = $('map-crew-open'); if (open && open.getAttribute('aria-expanded') !== 'true') open.click(); $('map-crew')?.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }
}
function filterRuns(key) {
  only = key; const refs = key ? new Set(Object.entries(tags).filter(([, list]) => list.some(t => t.text.toLowerCase() === key)).map(([ref]) => ref)) : null;
  view?.only(refs);
  document.querySelectorAll('.map-list [data-run]').forEach(b => { b.closest('li').hidden = Boolean(refs && !refs.has(b.dataset.run)); });
  tagBox?.querySelectorAll('[data-chip]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.chip === key)));
  if (key) say(`${refs.size} ${refs.size === 1 ? 'run' : 'runs'}: ${tagBox.querySelector(`[data-chip="${CSS.escape(key)}"]`)?.dataset.text || key}.`);
}
function drawTags() {
  const chips = {};
  for (const [ref, list] of Object.entries(tags)) for (const t of list) { const k = t.text.toLowerCase(); (chips[k] ||= {text: t.text, runs: new Set()}).runs.add(ref); }
  const order = Object.entries(chips).sort((a, b) => b[1].runs.size - a[1].runs.size || a[0].localeCompare(b[0]));
  if (tagBox) {
    tagBox.hidden = !order.length;
    tagBox.innerHTML = order.map(([k, c]) => `<button type="button" data-chip="${esc(k)}" data-text="${esc(c.text)}" aria-pressed="false">${esc(c.text)}<span>${c.runs.size}</span></button>`).join('');
    tagBox.querySelectorAll('[data-chip]').forEach(b => b.addEventListener('click', () => filterRuns(only === b.dataset.chip ? '' : b.dataset.chip)));
  }
  document.querySelectorAll('.map-list [data-run]').forEach(b => {
    let span = b.querySelector('.map-list-tags'); const top = (tags[b.dataset.run] || []).slice(0, 3).map(t => t.text).join(' · ');
    if (!span) { span = document.createElement('span'); span.className = 'map-list-tags'; b.querySelector('.map-list-name')?.append(span); }
    span.textContent = top; span.hidden = !top;
  });
  words.innerHTML = tagWords.map(w => `<option value="${esc(w)}">`).join('');
  filterRuns(chips[only] ? only : '');
}
// ---- spots: a named place with a rider's clip; the newest clip holds the spot ----
const esc = t => String(t).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const spots = cfg.spots || [], spotById = Object.fromEntries(spots.map(s => [String(s.id), s]));
let spotView = null;   // the members part draws the spot panel once it has loaded (clips, battles, votes, sign-in)
function openSpot(id, fly = true, note = '') {
  const s = spotById[id]; if (!s) return;
  selected = null; panel.hidden = false; say(`${s.name}. Held by ${s.holder}.`);
  if (spotView) spotView(s, note);
  else {
    const [now, ...old] = s.clips, by = s.sponsor ? ` Brought to you by ${s.sponsorUrl ? `<a href="${esc(s.sponsorUrl)}" target="_blank" rel="noopener sponsored">${esc(s.sponsor)}</a>` : esc(s.sponsor)}.` : '';
    panel.innerHTML = `<p class="map-run-tag map-spot-tag">Spot</p><h2>${esc(s.name)}</h2>${note ? `<p class="map-spot-note">${note}</p>` : ''}
     <p class="map-spot-holder">Held by <strong>${esc(s.holder)}</strong>${now?.trick ? `: ${esc(now.trick)}` : ''}.${by}</p>
     ${now ? `<div class="map-clip"><iframe src="https://www.youtube-nocookie.com/embed/${esc(now.video)}" title="${esc(now.rider)} at ${esc(s.name)}" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" allowfullscreen></iframe></div>` : '<p class="map-crew-small">Sign in to watch the clip.</p>'}
     ${old.length ? `<h3>Who held it before</h3><ul class="map-spot-past">${old.map(c => `<li><a href="https://youtu.be/${esc(c.video)}" target="_blank" rel="noopener">${esc(c.rider)}${c.trick ? `, ${esc(c.trick)}` : ''}</a></li>`).join('')}</ul>` : ''}`;
  }
  document.querySelectorAll('[data-run]').forEach(b => b.setAttribute('aria-pressed', 'false'));
  document.querySelectorAll('[data-spot]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.spot === String(id))));
  view?.showSpot(s, fly);
}
// Fresh spots from the site (after a sign-in, a vote, a new clip). True if one is new to this page, which needs a reload for its flag.
function freshSpots(list) {
  let added = false;
  for (const fresh of list || []) {
    const old = spotById[String(fresh.id)];
    if (!old) { added = true; continue; }
    delete old.locked; delete old.battle; Object.assign(old, fresh);
    const row = document.querySelector(`[data-spot="${fresh.id}"] .map-list-note`); if (row) row.textContent = fresh.holder + (fresh.battle ? ' · battle on' : '');
  }
  return added;
}
document.querySelectorAll('[data-spot]').forEach(b => b.addEventListener('click', () => { openSpot(b.dataset.spot); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }));
// Staff picking the place for a new spot (the link is in admin).
function picked(lon, lat) {
  const where = describe(lon, lat, 'me').text.replace(/^You are /, '');
  view?.dot('pick', lon, lat, true, false);
  status.hidden = false;
  status.innerHTML = `New spot here: ${esc(where)} <a class="map-pick-go" href="${cfg.pick}?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}&near=${encodeURIComponent(where)}">Add a spot here</a>`;
}
if (cfg.pick) { status.hidden = false; status.textContent = 'Tap the exact place on the map for the new spot.'; }

document.querySelectorAll('[data-run]').forEach(b => b.addEventListener('click', () => { select(b.dataset.run); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }));

const dots = {};
function place(who, lon, lat) {
  const info = describe(lon, lat, who);
  dots[who] = {lon, lat};
  status.hidden = false; status.textContent = info.text; status.dataset.who = who;
  view?.dot(who, lon, lat, inBox(lon, lat));
  if (info.run) select(info.run.ref);
  return info;
}

// ---- Where am I? ---------------------------------------------------------
const whereBtn = $('map-locate'), shareBtn = $('map-share');
let watch = null;
whereBtn.addEventListener('click', () => {
  if (!navigator.geolocation) { status.hidden = false; status.textContent = 'This phone or browser cannot share its location.'; return; }
  status.hidden = false; status.textContent = 'Finding you…';
  if (watch !== null) navigator.geolocation.clearWatch(watch);
  watch = navigator.geolocation.watchPosition(pos => {
    const info = place('me', pos.coords.longitude, pos.coords.latitude);
    status.textContent = `${info.text} GPS is good to about ${Math.max(5, Math.round(pos.coords.accuracy / 5) * 5)} m.`;
    shareBtn.hidden = !inBox(pos.coords.longitude, pos.coords.latitude);
  }, err => { status.textContent = err.code === 1 ? 'Location is switched off for this site. Allow it in your browser settings and tap again.' : 'Could not get your location. Try again outside, with a clear view of the sky.'; },
  {enableHighAccuracy: true, maximumAge: 5000, timeout: 20000});
});
shareBtn.addEventListener('click', async () => {
  const me = dots.me; if (!me) return;
  const url = `${location.origin}${location.pathname}?at=${me.lat.toFixed(5)},${me.lon.toFixed(5)}`, text = describe(me.lon, me.lat, 'me').text.replace('You are', 'I am');
  try { if (navigator.share) await navigator.share({title: 'Where I am in Bansko', text, url}); else { await navigator.clipboard.writeText(`${text} ${url}`); shareBtn.textContent = 'Link copied'; } } catch { /* closed the share sheet */ }
});

// ---- the 3D view -----------------------------------------------------------
function build() {
  T.ColorManagement.enabled = false; // colours go to the screen exactly as painted
  const renderer = new T.WebGLRenderer({antialias: true, alpha: true, powerPreference: 'high-performance'});
  renderer.outputColorSpace = T.LinearSRGBColorSpace;
  renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.75 : 2));
  stage.prepend(renderer.domElement);
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(40, 1, .2, 700);
  const [sunAz, sunEl] = (places.sun || [62, 34]).map(d => d * Math.PI / 180);
  const sunDir = new T.Vector3(Math.sin(sunAz) * Math.cos(sunEl), Math.sin(sunEl), -Math.cos(sunAz) * Math.cos(sunEl));
  scene.add(new T.HemisphereLight(0xeaf2ff, 0x6a7896, 2.1));
  const sun = new T.DirectionalLight(0xfff0d8, 2.4); sun.position.copy(sunDir).multiplyScalar(100); scene.add(sun);
  const time = {value: 0}, HAZE = new T.Color(0xc4dcf0);
  const count = {trees: 0, buildings: 0, cabins: 0, towers: 0, labels: 0};

  // The ground: real heights, wearing the painted surface (snow, rock, forest, town, shadows).
  const seg = N - 1, geo = new T.PlaneGeometry(W, H, seg, seg); geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setY(i, groundY(pos.getX(i), pos.getZ(i)));
  geo.computeBoundingSphere();
  const ground = new T.ShaderMaterial({
    transparent: true,
    uniforms: {map: {value: null}, ready: {value: 0}, haze: {value: HAZE}},
    vertexShader: 'varying vec2 vUv; varying vec3 vAt; void main(){ vUv = uv; vAt = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform sampler2D map; uniform float ready; uniform vec3 haze; varying vec2 vUv; varying vec3 vAt;
      float grain(vec2 p){ return fract(sin(dot(floor(p), vec2(127.1, 311.7))) * 43758.5453); }
      void main(){
        vec3 c = mix(vec3(.86, .9, .95), texture2D(map, vUv).rgb, ready);
        float far = distance(vAt, cameraPosition);
        c += (grain(vAt.xz * 55.) - .5) * .05 * (1. - smoothstep(6., 30., far));   // snow grain up close
        c = mix(c, haze, smoothstep(45., 190., far) * .62);                        // air between you and far ridges
        float edge = min(min(vUv.x, 1. - vUv.x), min(vUv.y, 1. - vUv.y));
        gl_FragColor = vec4(c, smoothstep(0., .07, edge)); }`});
  scene.add(new T.Mesh(geo, ground));
  new T.TextureLoader().load(lite ? cfg.surfaceSmall : cfg.surface, tex => {
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy(); tex.generateMipmaps = true; tex.minFilter = T.LinearMipmapLinearFilter;
    ground.uniforms.map.value = tex; ground.uniforms.ready.value = 1; dirty = true; root.dataset.surface = 'true';
  });

  // How brightly the sun hits a spot (trees and houses match the painted ground).
  function sunlight(x, z) {
    const e = .3, gx = (groundY(x + e, z) - groundY(x - e, z)) / (2 * e), gz = (groundY(x, z + e) - groundY(x, z - e)) / (2 * e);
    return Math.max(0, (-gx * sunDir.x + sunDir.y - gz * sunDir.z) / Math.hypot(gx, 1, gz));
  }

  // ---- runs: bands lying on the snow, arrows drifting downhill ---------------
  // The line of a run from the top down, a point every 10 m, with which way it heads and how hard it bends at each point.
  function spine(lonlat) {
    const pts = lonlat.map(p => world(p[0], p[1]));
    if (pts[0].y < pts.at(-1).y) pts.reverse();
    const curve = new T.CatmullRomCurve3(pts.map(p => new T.Vector3(p.x, 0, p.z)), false, 'centripetal');
    const n = Math.max(2, Math.ceil(curve.getLength() / .1)), line = curve.getSpacedPoints(n), tan = [], bend = [];
    for (let i = 0; i <= n; i++) { const a = line[Math.max(i - 1, 0)], b = line[Math.min(i + 1, n)], len = Math.hypot(b.x - a.x, b.z - a.z) || 1; tan.push([(b.x - a.x) / len, (b.z - a.z) / len]); }
    for (let i = 0; i <= n; i++) { const a = tan[Math.max(i - 1, 0)], b = tan[Math.min(i + 1, n)], d = line[Math.min(i + 1, n)].distanceTo(line[Math.max(i - 1, 0)]) || 1; bend.push(Math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]) / d); }
    return {line, tan, bend, n};
  }
  // A strip along that line with round ends. On the inside of a tight bend the edge is held back to the middle of the bend:
  // pushed out the full width it crossed over itself, which showed as torn, doubled pieces at hairpins.
  function ribbon(lonlat, half, lift, across = 4) {
    const {line, tan, bend, n} = spine(lonlat), reach = Math.ceil(half / .1), at = [], uv = [], index = [];
    const put = (x, z, u, s) => { at.push(x, groundY(x, z) + lift, z); uv.push(u, s); return at.length / 3 - 1; };
    let along = 0;
    for (let i = 0; i <= n; i++) {
      let left = half, right = half;   // how far each edge may go here: the tighter and nearer a bend, the less
      for (let k = Math.max(0, i - reach); k <= Math.min(n, i + reach); k++) { const far = Math.abs(i - k) * .1; if (bend[k] > 0) left = Math.min(left, .85 / bend[k] + far); else if (bend[k] < 0) right = Math.min(right, -.85 / bend[k] + far); }
      if (i) along += line[i].distanceTo(line[i - 1]);
      for (let j = 0; j <= across; j++) {
        const s = j / across * 2 - 1, d = s > 0 ? Math.min(half * s, left) : Math.max(half * s, -right);
        put(line[i].x - tan[i][1] * d, line[i].z + tan[i][0] * d, along, s);
      }
      if (i < n) for (let j = 0; j < across; j++) { const p = i * (across + 1) + j, q = p + across + 1; index.push(p, q, p + 1, p + 1, q, q + 1); }
    }
    const rings = across / 2, arc = 10;
    for (const [i, way, u] of [[0, -1, 0], [n, 1, along]]) {   // a half circle on each end, so a run never stops in a square block
      const [tx, tz] = tan[i], mid = i * (across + 1) + rings; let inner = null;
      for (let r = 1; r <= rings; r++) {
        const ring = [];
        for (let k = 0; k <= arc; k++) { const turn = -Math.PI / 2 + Math.PI * k / arc, out = Math.cos(turn) * half * r / rings * way, side = Math.sin(turn) * half * r / rings; ring.push(put(line[i].x + tx * out - tz * side, line[i].z + tz * out + tx * side, u + out, r / rings)); }
        for (let k = 0; k < arc; k++) { if (inner) index.push(inner[k], ring[k], inner[k + 1], inner[k + 1], ring[k], ring[k + 1]); else index.push(mid, ring[k], ring[k + 1]); }
        inner = ring;
      }
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(at, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(index);
    return g;
  }
  const paint = (colour, flow) => new T.ShaderMaterial({
    transparent: true, side: T.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4,
    uniforms: {colour: {value: new T.Color(colour)}, alpha: {value: 1}, flow: {value: flow}, time},
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform vec3 colour; uniform float alpha, flow, time; varying vec2 vUv;
      void main(){
        float a = abs(vUv.y), soft = fwidth(a) * 1.3;                         // the edge stays one pixel soft at any zoom
        vec3 c = colour * (1.08 - .1 * a);
        float f = fract((vUv.x + a * .18) * 1.5 - time * .45);
        float arrow = smoothstep(0., .1, f) * (1. - smoothstep(.26, .38, f)) * (1. - smoothstep(.8, .98, a));
        arrow *= 1. - smoothstep(.12, .4, fwidth(vUv.x) * 1.5);                // too small to read from far off
        c = mix(c, vec3(1.), arrow * flow);                                    // arrows point down the run
        gl_FragColor = vec4(c, alpha * (1. - smoothstep(1. - soft, 1., a))); }`});
  // One band is three flat strips: a dark outline, a white band, then the colour. Every outline on the mountain is drawn first,
  // then every white band, then every colour. So where runs meet or cross they melt into one shape, and no outline cuts across a run.
  const INK = 0x0a1221, LAYERS = [[1, INK], [.8, 0xffffff], [.6, null]];
  function band(lonlat, half, lift, colour, flow, order = 1, across = 4) {
    const fill = paint(colour, flow), meshes = LAYERS.map(([k, c], n) => {
      const m = c === null ? fill : paint(c, 0); m.uniforms.alpha = fill.uniforms.alpha;   // one fade for all three
      const mesh = new T.Mesh(ribbon(lonlat, half * k, lift, across), m); mesh.renderOrder = order + n * .1; return mesh;
    });
    return {fill, meshes};
  }
  const hidden = new T.MeshBasicMaterial({visible: false}), pickable = [], thin = [], wide = [];
  runs.forEach((run, i) => {
    run.paint = []; run.ghosts = [];
    for (const part of run.parts) {
      const near = band(part.raw, .34, .05, HEX[part.colour], .28), far = band(part.raw, .8, .09, HEX[part.colour], .28, 1, 6), m = near.fill;
      far.meshes.forEach((mesh, n) => { mesh.material = near.meshes[n].material; mesh.visible = false; });   // the far-off band wears the same paint
      scene.add(...near.meshes, ...far.meshes); m.userData.hex = HEX[part.colour]; run.paint.push(m); thin.push(...near.meshes); wide.push(...far.meshes);
      // The run you picked shows faintly through trees and ridges, so you can follow its whole line from any side.
      const ghost = new T.Mesh(near.meshes[2].geometry, paint(HEX[part.colour], 0)); ghost.material.depthTest = false; ghost.material.uniforms.alpha.value = .3; ghost.renderOrder = .9; ghost.visible = false; scene.add(ghost); run.ghosts.push(ghost);
      const touch = new T.Mesh(ribbon(part.raw, .7, .08, 2), hidden); touch.userData.run = run; pickable.push(touch);
    }
  });
  for (const link of runsData.links) scene.add(...band(link.pts, .14, .04, HEX[link.colour], 0, 1, 2).meshes);

  // ---- lifts: a cable on towers, a hut at each end, cabins going round -------
  const steel = new T.MeshLambertMaterial({color: 0x39414f}), amber = new T.MeshLambertMaterial({color: 0xf0a52c}), shut = new T.MeshLambertMaterial({color: 0x8d94a0});
  const liftBits = {};
  const towers = [], cabins = [], cables = [], labels = [];
  const hutGeo = new T.BoxGeometry(1, 1, 1), huts = [];
  for (const lift of runsData.lifts) {
    const big = lift.kind === 'Gondola' || lift.kind === 'Chairlift', high = big ? .17 : .11;   // drag lifts ride clear of the run bands: at the same height they showed through as broken orange dashes
    const ends = dense(lift.pts.at(0)[1] === lift.bottom[1] && lift.pts.at(0)[0] === lift.bottom[0] ? lift.pts : lift.pts.slice().reverse());
    const path = [], gap = big ? 5 : 3; // a tower every 125 m or so
    for (let i = 0; i < ends.length; i += gap) path.push(world(ends[i][0], ends[i][1], high));
    const last = world(ends.at(-1)[0], ends.at(-1)[1], high); if (path.at(-1).distanceTo(last) > .3) path.push(last); else path[path.length - 1] = last;
    const lens = [0]; for (let i = 1; i < path.length; i++) lens.push(lens[i - 1] + path[i].distanceTo(path[i - 1]));
    const route = {path, lens, total: lens.at(-1), side: new T.Vector3(path.at(-1).z - path[0].z, 0, path[0].x - path.at(-1).x).normalize().multiplyScalar(.045), turn: Math.atan2(path.at(-1).x - path[0].x, path.at(-1).z - path[0].z)};
    const tube = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(path, false, 'catmullrom', 0), path.length * 2, big ? .032 : .022, 5), amber); scene.add(tube);
    const bits = liftBits[lift.name] = {tube, route, label: null, text: `${lift.name} ${lift.kind.toLowerCase()}`};
    for (const way of big ? [1, -1] : []) cables.push(...path.map(p => p.clone().addScaledVector(route.side, way)).flatMap((p, i, all) => i ? [all[i - 1], p] : []));
    if (big) for (const p of path.slice(1, -1)) towers.push(p);
    const size = lift.kind === 'Gondola' ? [.5, .26, .7] : big ? [.3, .2, .42] : [.1, .08, .14];
    for (const end of [path[0], path.at(-1)]) huts.push({at: end.clone().setY(end.y - high + size[1] / 2), size, turn: route.turn});
    if (big) {
      const space = lift.kind === 'Gondola' ? 1.1 : .8, n = Math.max(2, Math.floor(route.total / space));
      for (let i = 0; i < n; i++) for (const way of [1, -1]) cabins.push({route, way, start: i / n * route.total + (way < 0 ? space / 2 : 0), gondola: lift.kind === 'Gondola'});
      labels.push(bits.label = {text: bits.text, at: path[0].clone().setY(path[0].y + .35), rank: lift.kind === 'Gondola' ? 2 : 1, near: lift.kind === 'Gondola' ? 999 : 48, kind: 'lift'});
    }
  }
  scene.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(cables), new T.LineBasicMaterial({color: 0x2c3442})));
  const m4 = new T.Matrix4(), quat = new T.Quaternion(), up = new T.Vector3(0, 1, 0), vec = new T.Vector3(), one = new T.Vector3(1, 1, 1);
  const towerMesh = new T.InstancedMesh(new T.CylinderGeometry(.018, .028, 1, 5), steel, towers.length);
  towers.forEach((p, i) => { const h = p.y - groundY(p.x, p.z) + .03; towerMesh.setMatrixAt(i, m4.compose(vec.set(p.x, p.y - h / 2 + .015, p.z), quat.identity(), new T.Vector3(1, h, 1))); });
  const hutMesh = new T.InstancedMesh(hutGeo, new T.MeshLambertMaterial({color: 0x4a4f5c}), huts.length), roofMesh = new T.InstancedMesh(hutGeo, new T.MeshLambertMaterial({color: 0xf6f8fb}), huts.length);
  huts.forEach((h, i) => {
    quat.setFromAxisAngle(up, h.turn);
    hutMesh.setMatrixAt(i, m4.compose(h.at, quat, new T.Vector3(...h.size)));
    roofMesh.setMatrixAt(i, m4.compose(vec.copy(h.at).setY(h.at.y + h.size[1] / 2 + .012), quat, new T.Vector3(h.size[0] * 1.12, .03, h.size[2] * 1.12)));
  });
  const cabinMesh = new T.InstancedMesh(new T.BoxGeometry(.09, .09, .11), new T.MeshLambertMaterial({color: 0xffc04a}), cabins.length);
  scene.add(towerMesh, hutMesh, roofMesh, cabinMesh); count.towers = towers.length; count.cabins = cabins.length;
  const none = new T.Vector3(0, 0, 0), chair = new T.Vector3(1.3, .5, .55);
  function ride(t) {
    cabins.forEach((c, i) => {
      const r = c.route; let d = (c.start + t * .16 * c.way) % r.total; if (d < 0) d += r.total;
      let k = 1; while (k < r.lens.length - 1 && r.lens[k] < d) k++;
      vec.lerpVectors(r.path[k - 1], r.path[k], (d - r.lens[k - 1]) / (r.lens[k] - r.lens[k - 1] || 1)).addScaledVector(r.side, c.way); vec.y -= c.gondola ? .05 : .035;
      quat.setFromAxisAngle(up, r.turn);
      cabinMesh.setMatrixAt(i, m4.compose(vec, quat, r.off ? none : c.gondola ? one : chair));
    });
    cabinMesh.instanceMatrix.needsUpdate = true;
  }
  ride(0);
  function shutRuns(refs) {    // closed runs go grey, lose their arrows, and the name says so
    for (const run of runs) {
      const off = refs.has(run.ref); run.shut = off;
      for (const m of run.paint) { m.uniforms.colour.value.set(off ? 0x8d94a0 : m.userData.hex); m.uniforms.flow.value = off ? 0 : .28; }
      run.badge?.classList.toggle('is-shut', off); run.badge?.setAttribute('aria-label', `Run ${run.ref}, ${run.name}${off ? ', closed right now' : ''}`);
      if (run.label?.node) { run.label.node.textContent = off ? `${run.label.text} · closed` : run.label.text; run.label.node.classList.toggle('is-shut', off); run.label.wide = run.label.node.textContent.length * 6.4 + 18; }
    }
    dirty = true;
  }
  function shutLifts(names) {   // closed lifts go grey, their cabins stop showing, and the name says so
    for (const [name, bits] of Object.entries(liftBits)) {
      const off = names.has(name); bits.tube.material = off ? shut : amber; bits.route.off = off;
      if (bits.label?.node) { bits.label.node.textContent = off ? `${bits.text} · closed` : bits.text; bits.label.node.classList.toggle('is-shut', off); bits.label.wide = bits.label.node.textContent.length * 6.4 + 18; }
    }
    ride(time.value); dirty = true;
  }

  // ---- town and huts: every mapped building as a small snowy-roofed box -----
  const b = places.buildings || [];
  if (b.length) {
    const box = new T.BoxGeometry(1, 1, 1), tint = [];
    for (let i = 0; i < box.attributes.position.count; i++) { const top = box.attributes.normal.getY(i) > .5; tint.push(...(top ? [1, 1, 1] : [.78, .66, .56])); }
    box.setAttribute('color', new T.Float32BufferAttribute(tint, 3));
    const mesh = new T.InstancedMesh(box, new T.MeshLambertMaterial({vertexColors: true}), b.length / 6), c = new T.Color();
    for (let i = 0; i < b.length; i += 6) {
      const at = world(b[i], b[i + 1]), tall = b[i + 5] * EXAG * 1.5 / UNIT;
      quat.setFromAxisAngle(up, b[i + 4] * Math.PI / 180);
      mesh.setMatrixAt(i / 6, m4.compose(at.setY(at.y + tall / 2 - .01), quat, new T.Vector3(b[i + 2] / UNIT, tall, b[i + 3] / UNIT)));
      mesh.setColorAt(i / 6, c.setScalar(.82 + ((i * 37) % 23) / 100));
    }
    scene.add(mesh); count.buildings = b.length / 6;
  }

  // ---- forest: trees stand where the map says woods are, never on a run -----
  if (cfg.forest) {
    const img = new Image();
    img.onload = () => {
      const cv = document.createElement('canvas'); cv.width = cv.height = 512;
      const g = cv.getContext('2d', {willReadFrequently: true}); g.drawImage(img, 0, 0, 512, 512);
      const mask = g.getImageData(0, 0, 512, 512).data, want = lite ? 22000 : small ? 42000 : 85000;
      let seed = 20261211; const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
      // Most trees go around the ski area, where people zoom in; the painted ground carries the far forest.
      const us = runs.flatMap(r => r.all).map(p => [(p[0] - west) / (east - west), (north - p[1]) / (north - south)]);
      const box = [Math.min(...us.map(p => p[0])) - .07, Math.min(...us.map(p => p[1])) - .07, Math.max(...us.map(p => p[0])) + .07, Math.max(...us.map(p => p[1])) + .07];
      const cone = new T.ConeGeometry(.5, 1, 6, 1, true), shade = [];
      for (let i = 0; i < cone.attributes.position.count; i++) { const k = cone.attributes.position.getY(i) + .5; shade.push(.1 + .62 * k * k * k, .3 + .5 * k * k * k, .17 + .6 * k * k * k); } // snow on the tips
      cone.setAttribute('color', new T.Float32BufferAttribute(shade, 3));
      const mesh = new T.InstancedMesh(cone, new T.MeshLambertMaterial({vertexColors: true}), want), c = new T.Color();
      // Nothing grows on a run or under a lift, and the trees beside a run stay low: full-size trees at the edge hid
      // whole stretches of a narrow road through the forest, which read as a break in the run.
      const cells = new Map(), key = (i, j) => (i + 4096) * 8192 + j + 4096, mark = (pts, clear) => { for (const p of dense(pts)) { const at = world(p[0], p[1]), k = key(Math.floor(at.x * 2), Math.floor(at.z * 2)); (cells.get(k) || cells.set(k, []).get(k)).push([at.x, at.z, clear]); } };
      runs.forEach(r => r.parts.forEach(part => mark(part.raw, .5))); runsData.links.forEach(l => mark(l.pts, .24)); runsData.lifts.forEach(l => mark(l.pts, .16));
      const edge = (x, z) => {   // how far past the edge of the nearest run or lift: under 0 is on it
        let best = 9; const a = Math.floor(x * 2), b2 = Math.floor(z * 2);
        for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) for (const c2 of cells.get(key(a + i, b2 + j)) || []) { const d = Math.hypot(c2[0] - x, c2[1] - z) - c2[2]; if (d < 0) return d; if (d < best) best = d; }
        return best;
      };
      let made = 0;
      for (let tries = 0; made < want && tries < want * 14; tries++) {
        const local = rnd() < .72, u = local ? box[0] + rnd() * (box[2] - box[0]) : .05 + rnd() * .9, v = local ? box[1] + rnd() * (box[3] - box[1]) : .05 + rnd() * .9;
        if (u < .05 || u > .95 || v < .05 || v > .95) continue;
        const cover = mask[(Math.floor(v * 512) * 512 + Math.floor(u * 512)) * 4];
        if (rnd() * 255 > cover) continue;
        const x = u * W - W / 2, z = v * H - H / 2, gap = edge(x, z); if (gap < 0) continue;
        const bush = cover < 140, tall = (bush ? .05 + rnd() * .05 : .2 + rnd() * .17) * Math.min(1, .3 + .7 * gap / .9), wide = bush ? tall * 1.5 : tall * (.36 + rnd() * .14);
        mesh.setMatrixAt(made, m4.compose(vec.set(x, groundY(x, z) + tall / 2 - .01, z), quat.setFromAxisAngle(up, rnd() * 6.3), new T.Vector3(wide, tall, wide)));
        mesh.setColorAt(made++, c.setScalar((.55 + .6 * sunlight(x, z)) * (.82 + rnd() * .36)));
      }
      mesh.count = made; mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      mesh.frustumCulled = false; scene.add(mesh); count.trees = made; dirty = true; root.dataset.trees = String(made);
    };
    img.src = cfg.forest;
  }

  // ---- names: run numbers as real buttons, then peaks, lifts and the town ---
  for (const run of runs) {
    const btn = document.createElement('button'); btn.type = 'button'; btn.className = `map-badge map-${run.colour}`; btn.textContent = run.ref;
    btn.setAttribute('aria-label', `Run ${run.ref}, ${run.name}`); btn.addEventListener('click', () => select(run.ref)); badges.append(btn);
    run.badge = btn; run.anchor = world(run.mid[0], run.mid[1], .55);
    const long = run.parts.slice().sort((a, b2) => b2.pts.length - a.pts.length)[0].pts, p = long[Math.floor(long.length * .25)];
    labels.push(run.label = {text: `${run.ref} · ${run.name}`, at: world(p[0], p[1], .45), rank: 0, near: 38, kind: `run map-${run.colour}`});
  }
  for (const peak of (places.peaks || []).filter(p => (p.m >= 2000 || p.name === 'Shiligarnika') && !/ \d$/.test(p.name)))   // a peak's second top ("Kutelo 2") only stacked a second name beside the first
    labels.push({text: `${peak.name} · ${peak.m.toLocaleString('en')} m`, at: world(peak.at[0], peak.at[1], .5), rank: peak.m > 2700 ? 3 : 1, near: peak.m > 2700 ? 999 : 80, kind: 'peak'});
  for (const town of places.towns || []) labels.push({text: town.name, at: world(town.at[0], town.at[1], .9), rank: 4, near: 999, kind: 'town'});
  labels.sort((a, b2) => b2.rank - a.rank);
  for (const label of labels) { label.node = document.createElement('span'); label.node.className = `map-label map-label-${label.kind}`; label.node.textContent = label.text; label.wide = label.text.length * 6.4 + 18; badges.append(label.node); }
  count.labels = labels.length;
  // Spots: a pink flag on a pole, with the spot's name as a button.
  const flagpole = new T.MeshBasicMaterial({color: 0xff2f7a});
  for (const s of spots) {
    const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'map-pin'; btn.textContent = s.name;
    btn.setAttribute('aria-label', `Spot: ${s.name}, held by ${s.holder}`); btn.addEventListener('click', () => openSpot(String(s.id))); badges.append(btn);
    s.pin = btn; s.at = world(s.lon, s.lat, .8); s.wide = s.name.length * 7 + 40;
    const pole = new T.Mesh(new T.CylinderGeometry(.02, .02, .8, 5), flagpole); pole.position.copy(world(s.lon, s.lat, .4)); scene.add(pole);
  }
  count.spots = spots.length;

  // ---- camera ---------------------------------------------------------------
  const centre = new T.Vector3(); runs.forEach(r => centre.add(r.anchor)); centre.divideScalar(runs.length);
  const HOME = {az: -2.25, pol: 1.08, goalDist: 62 * Math.max(1, 1.12 * stage.clientHeight / stage.clientWidth)}; // tall screens stand further back, far enough that every run is on a phone's first view
  const soft = (x, z) => { let sum = groundY(x, z) * 2; for (let i = 0; i < 6; i++) sum += groundY(x + 2.2 * Math.cos(i * 1.0472), z + 2.2 * Math.sin(i * 1.0472)); return sum / 8; }; // the ground with the bumps ironed out
  const mid = {target: centre.clone(), az: HOME.az, pol: HOME.pol, dist: 0, floor: 0};   // a half-way step between where we are heading and what is on screen: two soft steps hide a shaky hand
  const cam = {...HOME, azNow: HOME.az, polNow: HOME.pol, dist: HOME.goalDist * 1.5, target: centre.clone(), goal: centre.clone()}; // az, pol, goal, goalDist are where we are heading; the rest eases there
  const dotMeshes = {}, glow = new T.Mesh(new T.RingGeometry(.6, .95, 28), new T.MeshBasicMaterial({color: 0xff9d1c, transparent: true, side: T.DoubleSide, depthTest: false}));
  glow.rotation.x = -Math.PI / 2; glow.visible = false; glow.renderOrder = 4; scene.add(glow);
  let spotRun = null, dirty = true, visible = true, last = 0;
  const near = d => Math.min(170, Math.max(3, d));

  let fixed = []; // where the buttons and the colour key sit, so names stay out from under them
  function size() {
    const w = stage.clientWidth, h = stage.clientHeight, s = stage.getBoundingClientRect(); renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true;
    fixed = [...stage.querySelectorAll('.map-tools,.map-key,.map-pan,.map-dock,.map-says>:not([hidden])')].map(n => n.getBoundingClientRect()).map(r => [r.left - s.left + r.width / 2, r.top - s.top + r.height / 2, r.width + 8, r.height + 8]);
  }
  new ResizeObserver(size).observe(stage); size();
  new IntersectionObserver(e => { visible = e[0].isIntersecting; }).observe(stage);

  // Where a tap lands on the ground (walk the ray down to the terrain).
  function groundAt(clientX, clientY) {
    const r = el.getBoundingClientRect(), ray = new T.Raycaster();
    ray.setFromCamera(new T.Vector2((clientX - r.left) / r.width * 2 - 1, -(clientY - r.top) / r.height * 2 + 1), camera);
    const p = ray.ray.origin.clone(), step = ray.ray.direction.clone().multiplyScalar(.25);
    for (let i = 0; i < 1400; i++) { p.add(step); if (Math.abs(p.x) < W / 2 && Math.abs(p.z) < H / 2 && p.y <= groundY(p.x, p.z)) return {point: p, ray}; }
    return {point: null, ray};
  }
  // The same moves as Google Maps, so nobody has to learn this map. One finger drags it. Two fingers: a pinch zooms, a twist turns,
  // and both sliding up or down together tilts. Two quick taps fly in, and a tap with two fingers flies out.
  // One thing is ours: a second tap (or click) held and dragged grabs the map and turns and tilts it, because riders asked for
  // a way to turn it with one hand. With a mouse: drag moves the map, and right-drag (or Ctrl or Shift and drag) turns it too.
  const pointers = new Map(); let moved = 0, tapped = 0, tapHook = null, speed = null, glide = null;
  const TURN = .0045, LEAN = .0045, FLAT = .2, STEEP = 1.3;   // how far a pixel of drag turns or tilts the map, and how far the tilt goes: nearly straight down to nearly side-on
  const tilt = by => { cam.pol = Math.min(STEEP, Math.max(FLAT, cam.pol + by)); dirty = true; };
  let grip = null, duo = 0, pair = null, turnDrag = false;     // what two fingers have done so far; a look at them waiting for the next picture; a tap with two fingers in the making; a second tap being held
  const el = renderer.domElement; el.style.touchAction = 'none';
  // A tip for anyone who has not found how to turn the map: after two plain drags or two taps on bare snow it says how,
  // in the words for a finger or a mouse. It goes the moment they turn the map, and a phone that has turned it once is not told again.
  const tip = $('map-tip'); let many = false, fumbles = 0, tips = 0, tipTimer = 0, knows = false;
  try { knows = localStorage.getItem('map-turned') === '1'; } catch { /* private mode */ }
  const hideTip = () => { clearTimeout(tipTimer); if (tip) tip.hidden = true; };
  function fumble(kind) {
    if (knows || !tip || ++fumbles < 2 || tips >= 2 || !tip.hidden) return;
    fumbles = 0; tips++;
    tip.textContent = kind === 'mouse' ? 'Double click and hold, then drag to turn the map.' : 'Tap twice and hold, then drag to turn the map. Or twist it with two fingers.';
    tip.hidden = false; tipTimer = setTimeout(hideTip, 9000);
  }
  function turned() { hideTip(); if (knows) return; knows = true; try { localStorage.setItem('map-turned', '1'); } catch { /* private mode */ } }
  function slide(dx, dy) {   // move the place we look at across the ground, by screen pixels
    const k = 2 * cam.dist * Math.tan(20 * Math.PI / 180) / stage.clientHeight, deep = k / Math.max(.4, Math.cos(cam.pol));
    cam.goal.x = Math.min(W / 2, Math.max(-W / 2, cam.goal.x - Math.cos(cam.az) * dx * k - Math.sin(cam.az) * dy * deep));
    cam.goal.z = Math.min(H / 2, Math.max(-H / 2, cam.goal.z + Math.sin(cam.az) * dx * k - Math.cos(cam.az) * dy * deep));
    cam.goal.y = groundY(cam.goal.x, cam.goal.z); dirty = true;
  }
  el.addEventListener('contextmenu', e => e.preventDefault());
  // A drag that starts on a run number, a name or a pin still moves the map; a plain tap on it still opens it.
  let held = null;
  badges.addEventListener('pointerdown', e => { held = {id: e.pointerId, x: e.clientX, y: e.clientY}; });
  document.addEventListener('pointermove', e => {   // on the page, not the badge: a quick drag leaves the badge before it can tell us
    if (held?.id !== e.pointerId || Math.hypot(e.clientX - held.x, e.clientY - held.y) < 8) return;
    pointers.set(e.pointerId, [held.x, held.y]); held = null; moved = 8; grip = null; speed = glide = null;
    try { el.setPointerCapture(e.pointerId); } catch { pointers.delete(e.pointerId); }
  }, true);
  for (const kind of ['pointerup', 'pointercancel']) document.addEventListener(kind, () => { held = null; }, true);
  el.addEventListener('pointerdown', e => {
    pointers.set(e.pointerId, [e.clientX, e.clientY]); grip = null; speed = glide = null;
    if (pointers.size === 1) { moved = 0; many = false; turnDrag = e.button !== 2 && e.timeStamp - tapped < 340; el.style.cursor = turnDrag ? 'grabbing' : ''; }
    else { turnDrag = false; many = true; moved = 99; pair = pointers.size === 2 ? {t: e.timeStamp, moved: 0} : null; }   // more than one finger is never a tap on a run
    el.setPointerCapture(e.pointerId);
  });
  el.addEventListener('pointermove', e => {
    const was = pointers.get(e.pointerId); if (!was) return;
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    const dx = e.clientX - was[0], dy = e.clientY - was[1];
    if (pointers.size === 1) {
      const spin = e.pointerType === 'mouse' && (e.buttons === 2 || e.ctrlKey || e.shiftKey), ms = Math.max(4, e.timeStamp - (speed?.t ?? e.timeStamp - 16));
      // Turning follows the hand the way Dan asked (21 Dec 2026): drag right and the view swings right. It was the other way round before.
      if (turnDrag) { if (moved >= 7) { cam.az += dx * TURN; tilt(dy * LEAN); turned(); } speed = null; }   // second tap held: the map is grabbed and turns with the drag
      else if (spin) { cam.az += dx * TURN; tilt(dy * LEAN); speed = null; turned(); }
      else { slide(dx, dy); speed = {x: (speed?.x || 0) * .7 + dx / ms * .3, y: (speed?.y || 0) * .7 + dy / ms * .3, t: e.timeStamp}; }
      moved += Math.abs(dx) + Math.abs(dy);
    } else {
      if (pair) pair.moved += Math.abs(dx) + Math.abs(dy);
      moved = 99; speed = null;
      if (!duo) duo = requestAnimationFrame(twoFingers);   // the two fingers report one after the other: wait until both have, then read them together
    }
    dirty = true;
  });
  function twoFingers() {
    duo = 0; if (pointers.size < 2) return;
    const [a, c] = [...pointers.values()], d = Math.hypot(a[0] - c[0], a[1] - c[1]), angle = Math.atan2(c[1] - a[1], c[0] - a[0]), mx = (a[0] + c[0]) / 2, my = (a[1] + c[1]) / 2;
    if (!grip) { grip = {d, turned: 0, mode: '', zoom: false, turn: false, a: a.slice(), c: c.slice(), last: {d, angle, mx, my}}; return; }
    let turn = angle - grip.last.angle; if (turn > Math.PI) turn -= 2 * Math.PI; if (turn < -Math.PI) turn += 2 * Math.PI;
    grip.turned += turn;
    const ax = a[0] - grip.a[0], ay = a[1] - grip.a[1], bx = c[0] - grip.c[0], by = c[1] - grip.c[1];   // how far each finger has come
    const spread = Math.abs(d / grip.d - 1), swung = Math.abs(grip.turned) * d / 2;
    if (!grip.mode) {
      // Tilt, as Google has it: two fingers side by side, both going up or both going down, neither spreading nor twisting.
      // Anything else is the usual drag, pinch and twist. The first few pixels decide, and the choice holds until the fingers lift.
      const together = ay * by > 0 && Math.min(Math.abs(ay), Math.abs(by)) > 9 && Math.abs(ax) < Math.abs(ay) * .6 && Math.abs(bx) < Math.abs(by) * .6;
      const level = Math.abs(Math.sin(angle)) < .74;
      if (together && level && spread < .08 && swung < 12) grip.mode = 'tilt';
      else if (spread > .06 || swung > 16 || Math.hypot(ax + bx, ay + by) / 2 > 14) grip.mode = 'move';
    }
    if (grip.mode === 'tilt') { tilt((my - grip.last.my) * LEAN * 1.4); turned(); }          // Google's way round: fingers down tips the map over to look across the mountain, fingers up brings back the view from above
    else if (grip.mode === 'move') {
      // They only zoom once they have clearly spread or closed, and only turn once they have clearly twisted,
      // so fingers that are just dragging do not make the map twitch.
      if (!grip.zoom && spread > .06) grip.zoom = true;
      if (grip.zoom) cam.goalDist = near(cam.goalDist * grip.last.d / d);
      if (!grip.turn && swung > 16) grip.turn = true;
      if (grip.turn) { cam.az -= turn; turned(); }
      slide(mx - grip.last.mx, my - grip.last.my);   // both fingers dragging the same way moves the map; a pinch cancels itself out
    }
    grip.last = {d, angle, mx, my}; dirty = true;
  }
  const lift = e => {
    const two = pointers.size === 2 && pointers.has(e.pointerId);
    pointers.delete(e.pointerId); grip = null;
    if (two) { if (pair && e.type === 'pointerup' && e.timeStamp - pair.t < 320 && pair.moved < 16) zoom(1.9); pair = null; }   // a tap with two fingers flies out
    const grabbed = turnDrag && moved >= 7;
    if (!pointers.size) { turnDrag = false; el.style.cursor = ''; }
    // Let go while moving and the map glides on a little, then settles.
    if (!still && !pointers.size && speed && moved >= 7 && e.timeStamp - speed.t < 110 && Math.hypot(speed.x, speed.y) > .3) glide = {x: Math.max(-.8, Math.min(.8, speed.x * .45)), y: Math.max(-.8, Math.min(.8, speed.y * .45))};
    speed = null;
    if (moved >= 7 && !many && !grabbed && !pointers.size && e.type === 'pointerup' && e.button !== 2 && !e.ctrlKey && !e.shiftKey) fumble(e.pointerType);   // a plain drag
    if (moved >= 7 || e.type !== 'pointerup' || e.button === 2) return;
    const {point, ray} = groundAt(e.clientX, e.clientY), hit = ray.intersectObjects(pickable)[0];
    const twice = e.timeStamp - tapped < 340; tapped = e.timeStamp;
    if (tapHook && point && !twice) { const use = tapHook; tapHook = null; return use(lonOf(point.x), latOf(point.z)); }
    if (cfg.pick && point && !twice) return picked(lonOf(point.x), latOf(point.z));
    if (twice && point) { cam.goal.copy(point); cam.goalDist = near(cam.goalDist * .5); dirty = true; }
    else if (hit && (!point || hit.distance < ray.ray.origin.distanceTo(point) + 1.5)) select(hit.object.userData.run.ref, false);
    else fumble(e.pointerType);   // a tap on bare snow
  };
  el.addEventListener('pointerup', lift); el.addEventListener('pointercancel', lift);
  const full = () => stage.classList.contains('is-full');
  stage.addEventListener('wheel', e => { if (!e.ctrlKey && !full() && document.activeElement !== stage) return; e.preventDefault(); cam.goalDist = near(cam.goalDist * (1 + e.deltaY * .0012)); dirty = true; }, {passive: false});
  const zoom = f => { cam.goalDist = near(cam.goalDist * f); dirty = true; };
  const turn = by => { cam.az += by; dirty = true; turned(); };
  $('map-in').addEventListener('click', () => zoom(.62)); $('map-out').addEventListener('click', () => zoom(1.6));
  $('map-left')?.addEventListener('click', () => turn(-.5)); $('map-right')?.addEventListener('click', () => turn(.5));
  $('map-tilt').addEventListener('click', () => { cam.pol = cam.pol > .7 ? .38 : HOME.pol; dirty = true; hideTip(); });
  $('map-reset').addEventListener('click', () => { glide = null; Object.assign(cam, HOME); cam.azNow = HOME.az + Math.atan2(Math.sin(cam.azNow - HOME.az), Math.cos(cam.azNow - HOME.az)); mid.az = cam.azNow; cam.goal.copy(centre); dirty = true; }); // turn back the short way
  // Arrow buttons: one press moves the view a step, holding one keeps it moving. Same directions as the arrow keys.
  let panning = null;
  const stopPan = () => { if (panning) { clearTimeout(panning.wait); clearInterval(panning.tick); panning = null; } };
  stage.querySelectorAll('[data-pan]').forEach(b => {
    const [px, py] = b.dataset.pan.split(',').map(Number), go = by => { glide = null; slide(px * by, py * by); };
    b.addEventListener('pointerdown', e => { if (e.button) return; stopPan(); go(90); const held = panning = {wait: setTimeout(() => { held.tick = setInterval(() => go(Math.max(8, stage.clientHeight * .022)), 40); }, 320)}; });   // held: about half a screen a second
    for (const kind of ['pointerup', 'pointercancel', 'pointerleave']) b.addEventListener(kind, stopPan);
    b.addEventListener('click', e => { if (e.detail === 0) go(90); });   // Enter or Space on the button: no pointer came first
    b.addEventListener('contextmenu', e => e.preventDefault());
  });
  addEventListener('blur', stopPan);
  const fullBtn = $('map-full');
  function setFull(on) { stage.classList.toggle('is-full', on); document.documentElement.classList.toggle('map-is-full', on); if (fullBtn) { fullBtn.textContent = on ? 'Close' : 'Full'; fullBtn.setAttribute('aria-pressed', String(on)); } size(); }
  fullBtn?.addEventListener('click', () => setFull(!full()));
  stage.addEventListener('keydown', e => {
    const step = {ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60]}[e.key];
    if (step) slide(...step); else if (e.key === '+' || e.key === '=') zoom(.62); else if (e.key === '-') zoom(1.6);
    else if (e.key === 'q' || e.key === 'Q') turn(-.3); else if (e.key === 'e' || e.key === 'E') turn(.3); else if (e.key === 'Escape' && full()) setFull(false); else return;
    e.preventDefault();
  });

  // ---- pings and the way to meet ----------------------------------------------
  const marks = new Map(), routeBits = new T.Group(); scene.add(routeBits);
  const gold = new T.MeshBasicMaterial({color: 0xffd21f});
  function setMarks(list) {   // [{id, lon, lat, text, cls, label, click}]
    const keep = new Set(list.map(m => String(m.id)));
    for (const [id, m] of marks) if (!keep.has(id)) { m.node.remove(); marks.delete(id); }
    for (const item of list) {
      let m = marks.get(String(item.id));
      if (!m) { const node = document.createElement('button'); node.type = 'button'; badges.append(node); m = {node}; marks.set(String(item.id), m); node.addEventListener('click', () => m.click?.()); }
      m.node.className = `map-ping ${item.cls || ''}`; m.node.textContent = item.text; m.node.setAttribute('aria-label', item.label || item.text);
      m.click = item.click; m.at = world(item.lon, item.lat, .7); m.wide = item.text.length * 7 + 30;
    }
    dirty = true;
  }
  function setRoute(legs) {   // [{pts: [[lon, lat]...], lift: true|false}] or null to clear
    for (const child of routeBits.children.slice()) { child.geometry.dispose(); routeBits.remove(child); }
    if (!legs?.length) { dirty = true; return; }
    const box = new T.Box3();
    for (const leg of legs) {
      if (leg.pts.length < 2) continue;
      let mesh;
      if (leg.lift) { const up2 = leg.pts.map(p => world(p[0], p[1], .3)); mesh = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(up2, false, 'catmullrom', 0), up2.length * 3, .06, 6), gold); }
      else mesh = band(leg.pts, .2, .16, 0xffd21f, .9, 3, 2).meshes;
      routeBits.add(...[mesh].flat()); leg.pts.forEach(p => box.expandByPoint(world(p[0], p[1])));
    }
    if (!box.isEmpty()) { box.getCenter(cam.goal); cam.goalDist = near(Math.max(14, box.getSize(vec).length() * 1.25)); }
    dirty = true;
  }

  const v = new T.Vector3(), start = performance.now(); let frames = 0, shownAz = 9;
  function frame(now) {
    requestAnimationFrame(frame);
    if (!visible) return;
    const moving = Boolean(glide) || Math.hypot(cam.target.x - cam.goal.x, cam.target.z - cam.goal.z) > .02 || Math.abs(cam.dist - cam.goalDist) > .05 || Math.abs(cam.az - cam.azNow) > .0015 || Math.abs(cam.pol - cam.polNow) > .0015 || Math.abs(soft(cam.target.x, cam.target.z) - cam.target.y) > .02;
    if (still && !dirty && !moving) return;
    if (!still && now - last < (moving || pointers.size ? 12 : 30)) return; // every picture while the map moves; about 30 a second at rest, easy on batteries
    const dt = Math.min(.06, Math.max(.001, (now - last) / 1000));
    last = now; dirty = false;
    time.value = still ? 0 : (now - start) / 1000;
    if (glide) { slide(glide.x * dt * 1000, glide.y * dt * 1000); const fade = Math.exp(-dt * 6.5); glide.x *= fade; glide.y *= fade; if (Math.hypot(glide.x, glide.y) < .02) glide = null; }
    const ease = still ? 1 : 1 - Math.exp(-dt * (pointers.size || glide ? 26 : 9));   // close under your finger, softer when it flies on its own
    if (!mid.dist) mid.dist = cam.dist;
    const high = cam.target.y;
    mid.target.lerp(cam.goal, ease); mid.dist += (cam.goalDist - mid.dist) * ease; mid.az += (cam.az - mid.az) * ease; mid.pol += (cam.pol - mid.pol) * ease;
    cam.target.lerp(mid.target, ease); cam.dist += (mid.dist - cam.dist) * ease; cam.azNow += (mid.az - cam.azNow) * ease; cam.polNow += (mid.pol - cam.polNow) * ease;
    cam.target.y = still ? soft(cam.target.x, cam.target.z) : high + (soft(cam.target.x, cam.target.z) - high) * (1 - Math.exp(-dt * 3.5));   // the height we look at follows the ground slowly, so ridges do not bounce the view
    camera.position.set(cam.target.x + cam.dist * Math.sin(cam.polNow) * Math.sin(cam.azNow), cam.target.y + cam.dist * Math.cos(cam.polNow), cam.target.z + cam.dist * Math.sin(cam.polNow) * Math.cos(cam.azNow));
    if (Math.abs(camera.position.x) < W / 2 && Math.abs(camera.position.z) < H / 2) {   // never under the snow: rise early and gently over what is around us, with a hard stop as the last resort
      const ex = camera.position.x, ez = camera.position.z; let top = groundY(ex, ez);
      for (let i = 0; i < 6; i++) top = Math.max(top, groundY(ex + 1.6 * Math.cos(i * 1.0472), ez + 1.6 * Math.sin(i * 1.0472)));
      const want = top + 1.1; mid.floor = still || !mid.floor ? want : mid.floor + (want - mid.floor) * (1 - Math.exp(-dt * (want > mid.floor ? 7 : 2.5)));
      const lowest = Math.max(mid.floor, groundY(ex, ez) + .35), under = lowest - camera.position.y;
      if (under > -1.5) camera.position.y += under > 0 ? under + .75 * .5 : Math.pow((under + 1.5) / 1.5, 2) * .375;   // blends in over the last stretch instead of a sudden push
    }
    camera.lookAt(cam.target);
    if (Math.abs(cam.azNow - shownAz) > .004) { shownAz = cam.azNow; stage.style.setProperty('--map-az', shownAz.toFixed(3) + 'rad'); }   // the compass on the whole-mountain button
    const far = cam.dist > 42; if (far !== wide[0]?.visible) { wide.forEach(m => { m.visible = far; }); thin.forEach(m => { m.visible = !far; }); }
    if (!still) ride(time.value);
    const beat = 1 + .35 * Math.sin(now / 320);
    if (glow.visible) { glow.scale.setScalar(beat * 1.6); glow.material.opacity = .9 - .4 * Math.sin(now / 320); }
    for (const m of Object.values(dotMeshes)) m.ring.scale.setScalar(beat);
    renderer.render(scene, camera); frames++;
    const w = stage.clientWidth, h = stage.clientHeight;
    const put = (node, at) => { v.copy(at).project(camera); const on = v.z < 1 && Math.abs(v.x) < 1.02 && Math.abs(v.y) < 1.02; node.style.display = on ? '' : 'none'; if (on) node.style.transform = `translate(${((v.x + 1) / 2 * w).toFixed(1)}px,${((1 - v.y) / 2 * h).toFixed(1)}px) translate(-50%,-50%)`; return on ? [(v.x + 1) / 2 * w, (1 - v.y) / 2 * h] : null; };
    const taken = fixed.slice();
    for (const run of runs) { const at = put(run.badge, run.anchor); if (at) taken.push([at[0], at[1], 34, 34]); }
    for (const s of spots) { const at = put(s.pin, s.at); if (at) taken.push([at[0], at[1], s.wide, 28]); }
    for (const m of marks.values()) { const at = put(m.node, m.at); if (at) taken.push([at[0], at[1], m.wide, 30]); }
    for (const label of labels) { // names give way to run numbers and to each other
      const at = cam.dist <= label.near ? put(label.node, label.at) : null;
      const clash = at && taken.some(t => Math.abs(t[0] - at[0]) < (t[2] + label.wide) / 2 && Math.abs(t[1] - at[1]) < (t[3] + 22) / 2);
      if (!at || clash || at[0] < label.wide / 2 || at[0] > w - label.wide / 2) label.node.style.display = 'none'; else taken.push([at[0], at[1], label.wide, 22]);
    }
    for (const m of Object.values(dotMeshes)) if (m.mesh.visible) put(m.label, m.mesh.position); else m.label.style.display = 'none';
  }
  requestAnimationFrame(frame);

  return {
    highlight(run, fly) {
      spots.forEach(s => s.pin.classList.remove('is-on'));
      for (const r of runs) { const on = r === run; r.paint.forEach(m => { m.uniforms.alpha.value = on ? 1 : r.dim ? .16 : .62; m.uniforms.flow.value = on ? .85 : 0; }); r.ghosts.forEach(g => { g.visible = on; }); r.badge.classList.toggle('is-on', on); }
      if (fly) { cam.goal.copy(run.anchor); cam.goalDist = Math.min(cam.goalDist, 34); }
      dirty = true;
    },
    showSpot(spot, fly) {
      for (const r of runs) { r.paint.forEach(m => { m.uniforms.alpha.value = r.dim ? .16 : 1; m.uniforms.flow.value = .28; }); r.ghosts.forEach(g => { g.visible = false; }); r.badge.classList.remove('is-on'); }
      spots.forEach(s => s.pin.classList.toggle('is-on', s === spot));
      if (fly) { cam.goal.copy(spot.at); cam.goalDist = Math.min(cam.goalDist, 20); }
      dirty = true;
    },
    only(refs) {   // a tag filter: runs without the tag fade back, their numbers and names too
      for (const r of runs) {
        const dim = Boolean(refs && !refs.has(r.ref)), on = selected?.ref === r.ref; r.dim = dim;
        r.paint.forEach(m => { m.uniforms.alpha.value = on ? 1 : dim ? .16 : selected ? .62 : 1; });
        r.badge.classList.toggle('is-dim', dim); r.label?.node?.classList.toggle('is-dim', dim);
      }
      dirty = true;
    },
    marks: setMarks, route: setRoute, closed: shutLifts, closedRuns: shutRuns, full: setFull,
    tapOnce(fn) { tapHook = fn; },
    look(lon, lat, dist = 26) { cam.goal.copy(world(lon, lat)); cam.goalDist = Math.min(cam.goalDist, dist); dirty = true; },
    dot(who, lon, lat, on, fly = true, name = '') {
      let m = dotMeshes[who];
      if (!m && !on) return;
      if (!m) {
        const colour = {me: 0xff9d1c, pick: 0xff2f7a}[who] || 0x12b5e8, mesh = new T.Mesh(new T.SphereGeometry(.3, 16, 12), new T.MeshBasicMaterial({color: colour, depthTest: false}));
        const ring = new T.Mesh(new T.RingGeometry(.45, .62, 24), new T.MeshBasicMaterial({color: colour, transparent: true, opacity: .75, side: T.DoubleSide, depthTest: false})); ring.rotation.x = -Math.PI / 2; mesh.add(ring);
        mesh.renderOrder = 5; ring.renderOrder = 5; scene.add(mesh);
        const label = document.createElement('span'); label.className = `map-dot-label map-dot-${who}`; label.textContent = name || {me: 'You', pick: 'New spot'}[who] || 'Friend'; badges.append(label);
        m = dotMeshes[who] = {mesh, ring, label};
      }
      m.mesh.visible = on; if (on) { m.mesh.position.copy(world(lon, lat, .5)); if (fly) { cam.goal.copy(m.mesh.position); cam.goalDist = Math.min(cam.goalDist, 26); } }
      dirty = true;
    },
    spot(run) { spotRun = run; glow.visible = true; glow.position.copy(run.anchor); glow.position.y -= .3; dirty = true; },
    get state() { return {az: cam.az, pol: cam.pol, at: [cam.goal.x, cam.goal.z], full: full(), marks: marks.size, route: routeBits.children.length, shut: Object.entries(liftBits).filter(b => b[1].route.off).map(b => b[0]), shutRuns: runs.filter(r => r.shut).map(r => r.ref), dim: runs.filter(r => r.dim).map(r => r.ref), gliding: Boolean(glide), eye: camera.position.toArray(), look: cam.target.toArray(), azNow: cam.azNow, frames, dist: cam.dist, goalDist: cam.goalDist, spot: spotRun?.ref || null, tip: tip && !tip.hidden ? tip.textContent : '', dots: Object.keys(dotMeshes), ...count, surface: ground.uniforms.ready.value === 1, small, lite}; },
  };
}

try { view = build(); root.classList.add('has-3d'); view.closed(closed); view.closedRuns(closedRuns); }
catch (error) { root.classList.add('no-3d'); $('map-fallback').hidden = false; console.warn('3D map unavailable', error); }
const listShut = () => document.querySelectorAll('[data-run]').forEach(b => { const tag = b.querySelector('.map-list-shut'); if (tag) tag.hidden = !closedRuns.has(b.dataset.run); });
drawTags();
const setClosed = (names, refs, extra) => { if (extra?.reports) reports = extra.reports; if (extra?.resort) resort = extra.resort; closed = new Set(names); view?.closed(closed); if (refs) { closedRuns = new Set(refs); view?.closedRuns(closedRuns); listShut(); } if (selected) select(selected.ref, false); };

if (cfg.spot && byRef[cfg.spot.ref]) { view?.spot(byRef[cfg.spot.ref]); select(cfg.spot.ref); }
const asked = new URLSearchParams(location.search);
if (spotById[asked.get('spot')]) openSpot(asked.get('spot'), true, {yes: 'Got it. We will watch your clip and get back to you.', no: 'That did not send. Check your name, email and the link, then try again.'}[asked.get('sent')] || '');
const at = asked.get('at')?.split(',').map(Number);
if (at?.length === 2 && at.every(Number.isFinite)) place('friend', at[1], at[0]);
if (cfg.clips) import(cfg.clips.js).then(m => { window.__map.clips = m.start({cfg, view: () => view, dots, describe, inBox, esc, say, status, stage, $}); }).catch(error => console.warn('Add a clip unavailable', error));
if (cfg.crew) import(cfg.crew.js).then(async m => {
  const api = {cfg, runs, runsData, view: () => view, dots, describe, heightM, metres, inBox, dense, esc, say, setClosed, panel, status, stage, $};
  const crew = window.__map.crew = m.start(api);
  if (cfg.crew.members) window.__map.members = (await import(cfg.crew.members)).start({...api, crew, spotById, openSpot, freshSpots, setSpotView: fn => { spotView = fn; }, shownSpot: () => document.querySelector('[data-spot][aria-pressed=true]')?.dataset.spot || ''});
  const s = await snow; if (s) { s.join({...api, crew}); window.__map.snow = s; }
}).catch(error => console.warn('Crew pings unavailable', error));
// The dock is on the map (22 Dec 2026), so it is there in full screen too. Its boxes open under the map, one at a time:
// opening one shuts the others, leaves full screen, and brings the page to it.
const boxes = ['map-crew', 'map-meet', 'map-trick', 'map-snow', 'map-clip-box'].map($).filter(Boolean);
const boxWatch = new MutationObserver(list => {
  const opened = list.map(m => m.target).find(b => !b.hidden); if (!opened) return;
  for (const b of boxes) if (b !== opened && !b.hidden) { b.hidden = true; root.querySelector(`[aria-controls="${b.id}"]`)?.setAttribute('aria-expanded', 'false'); }
  if (stage.classList.contains('is-full')) $('map-full')?.click();
  requestAnimationFrame(() => opened.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'}));
});
boxes.forEach(b => boxWatch.observe(b, {attributes: true, attributeFilter: ['hidden']}));
window.__map = {ready: true, edges: [W / 2, H / 2], liftNames: runsData.lifts.map(l => l.name), liftAt: (name, end) => runsData.lifts.find(l => l.name === name)[end], spots: spots.length, openSpot, runs: runs.length, lifts: runsData.lifts.length, has3d: Boolean(view), select, place, look: (lon, lat, dist) => view?.look(lon, lat, dist), describe, get selected() { return selected?.ref || null; }, get tags() { return tags; }, filterRuns, get view() { return view?.state; }};
root.dataset.ready = 'true';
