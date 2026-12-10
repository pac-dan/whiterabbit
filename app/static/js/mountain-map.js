// The mountain map: Bansko's runs and lifts on real terrain, with "Where am I?".
// Runs and lifts (c) OpenStreetMap contributors. Not for navigation or safety.
import * as T from '../vendor/three.module.min.js';

const root = document.getElementById('mountain-map');
const cfg = JSON.parse(document.getElementById('mountain-map-data').textContent);
const $ = id => document.getElementById(id);
const stage = $('map-stage'), panel = $('map-panel'), status = $('map-where'), badges = $('map-badges');
const HEX = {green: 0x35c46a, blue: 0x3aa0ff, red: 0xff4d4d, black: 0x1b1f27};
const WORD = {green: 'Green (easiest)', blue: 'Blue (easy)', red: 'Red (medium)', black: 'Black (hard)'};
const EXAG = 1.3, UNIT = 100; // 1 unit = 100 m

const [runsData, meta, bin] = await Promise.all([
  fetch(cfg.runs).then(r => r.json()), fetch(cfg.meta).then(r => r.json()), fetch(cfg.heights).then(r => r.arrayBuffer())]);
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
const world = (lon, lat, lift = 0) => new T.Vector3((lon - west) * KX / UNIT - W / 2, (heightM(lon, lat) - meta.minM) * EXAG / UNIT + lift, (north - lat) * KY / UNIT - H / 2);
// A point every 25 m or so, so lines hug the ground and "nearest run" is accurate.
function dense(pts) {
  const out = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const steps = Math.max(1, Math.ceil(metres(pts[i - 1], pts[i]) / 25));
    for (let s = 1; s <= steps; s++) out.push([pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * s / steps, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * s / steps]);
  }
  return out;
}
const runs = runsData.runs.map(run => ({...run, parts: run.parts.map(p => ({...p, pts: dense(p.pts)}))}));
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
let selected = null, view = null;
function select(ref, fly = true) {
  const run = byRef[ref]; if (!run) return;
  selected = run;
  panel.hidden = false;
  panel.innerHTML = `<p class="map-run-tag map-${run.colour}">Run ${run.ref}</p><h2>${run.name}</h2><dl>
   <div><dt>Level</dt><dd>${WORD[run.colour]}${run.hardest !== run.colour ? `, with a ${run.hardest} part` : ''}</dd></div>
   <div><dt>Length</dt><dd>${(run.lengthM / 1000).toFixed(1)} km</dd></div>
   <div><dt>Drop</dt><dd>${run.topM - run.bottomM} m (${run.topM} m down to ${run.bottomM} m)</dd></div>
   <div><dt>Lift to the top</dt><dd>${run.lift || 'Ride in from the run above'}</dd></div></dl>`;
  document.querySelectorAll('[data-run]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.run === ref)));
  view?.highlight(run, fly);
}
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
  const renderer = new T.WebGLRenderer({antialias: true, alpha: true, powerPreference: 'high-performance'});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  stage.prepend(renderer.domElement);
  const scene = new T.Scene(); scene.fog = new T.Fog(0x050816, 90, 260);
  const camera = new T.PerspectiveCamera(42, 1, .5, 600);
  scene.add(new T.HemisphereLight(0xdfeeff, 0x0a1224, 1.15));
  const sun = new T.DirectionalLight(0xfff1dd, 1.6); sun.position.set(60, 90, -40); scene.add(sun);

  // Terrain: real heights, snow up high, forest blue down low.
  const seg = Math.min(N - 1, 255), geo = new T.PlaneGeometry(W, H, seg, seg); geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position, colours = new Float32Array(pos.count * 3), low = new T.Color(0x14283f), mid = new T.Color(0x35557a), high = new T.Color(0xf2f7fb), c = new T.Color();
  for (let i = 0; i < pos.count; i++) {
    const lon = west + (pos.getX(i) + W / 2) * UNIT / KX, lat = north - (pos.getZ(i) + H / 2) * UNIT / KY, m = heightM(lon, lat);
    pos.setY(i, (m - meta.minM) * EXAG / UNIT);
    const t = Math.min(Math.max((m - 1000) / 1500, 0), 1);
    (t < .45 ? c.copy(low).lerp(mid, t / .45) : c.copy(mid).lerp(high, (t - .45) / .55)).toArray(colours, i * 3);
  }
  geo.setAttribute('color', new T.BufferAttribute(colours, 3)); geo.computeVertexNormals();
  scene.add(new T.Mesh(geo, new T.MeshLambertMaterial({vertexColors: true})));

  const tube = (pts, radius, material, lift) => new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(p => world(p[0], p[1], lift))), Math.max(8, pts.length * 2), radius, 6), material);
  const pickable = [];
  for (const run of runs) {
    run.meshes = [];
    for (const part of run.parts) {
      const line = tube(part.pts, .2, new T.MeshBasicMaterial({color: HEX[part.colour], transparent: true}), .22);
      const edge = tube(part.pts, .34, new T.MeshBasicMaterial({color: 0xffffff, side: T.BackSide, transparent: true, opacity: .9}), .22);
      edge.userData.run = line.userData.run = run; scene.add(edge, line); run.meshes.push(line, edge); pickable.push(edge);
    }
  }
  for (const link of runsData.links) scene.add(tube(dense(link.pts), .11, new T.MeshBasicMaterial({color: HEX[link.colour], transparent: true, opacity: .75}), .18));
  for (const lift of runsData.lifts) {
    const pts = lift.pts.map(p => world(p[0], p[1], .55));
    scene.add(new T.Line(new T.BufferGeometry().setFromPoints(pts), new T.LineBasicMaterial({color: 0xffd27a})));
    for (const end of [pts[0], pts.at(-1)]) { const s = new T.Mesh(new T.SphereGeometry(.22, 10, 8), new T.MeshBasicMaterial({color: 0xffd27a})); s.position.copy(end); scene.add(s); }
  }

  // Number badges ride on top as real buttons.
  for (const run of runs) {
    const b = document.createElement('button'); b.type = 'button'; b.className = `map-badge map-${run.colour}`; b.textContent = run.ref;
    b.setAttribute('aria-label', `Run ${run.ref}, ${run.name}`); b.addEventListener('click', () => select(run.ref)); badges.append(b);
    run.badge = b; run.anchor = world(run.mid[0], run.mid[1], .9);
  }

  // Camera: looking up the mountain from the town side.
  const centre = new T.Vector3(); runs.forEach(r => centre.add(r.anchor)); centre.divideScalar(runs.length);
  const cam = {az: -2.2, pol: 1.02, dist: 66, target: centre.clone(), goal: centre.clone(), goalDist: 66};
  const dotMeshes = {}, glow = new T.Mesh(new T.RingGeometry(.6, .95, 28), new T.MeshBasicMaterial({color: 0xffc46b, transparent: true, side: T.DoubleSide, depthTest: false}));
  glow.rotation.x = -Math.PI / 2; glow.visible = false; scene.add(glow);
  let spotRun = null, dirty = true, visible = true, last = 0;

  function size() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true; }
  new ResizeObserver(size).observe(stage); size();
  new IntersectionObserver(e => { visible = e[0].isIntersecting; }).observe(stage);

  // One finger sideways turns, pinch zooms; up and down still scrolls the page.
  const pointers = new Map(); let pinch = 0, moved = 0;
  const el = renderer.domElement; el.style.touchAction = 'pan-y';
  el.addEventListener('pointerdown', e => { pointers.set(e.pointerId, [e.clientX, e.clientY]); moved = 0; el.setPointerCapture(e.pointerId); });
  el.addEventListener('pointermove', e => {
    const was = pointers.get(e.pointerId); if (!was) return;
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    if (pointers.size === 1) { cam.az -= (e.clientX - was[0]) * .006; if (e.pointerType === 'mouse') cam.pol = Math.min(1.45, Math.max(.35, cam.pol - (e.clientY - was[1]) * .005)); moved += Math.abs(e.clientX - was[0]) + Math.abs(e.clientY - was[1]); }
    else { const [a, b] = [...pointers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) cam.goalDist = Math.min(150, Math.max(14, cam.goalDist * pinch / d)); pinch = d; moved = 99; }
    dirty = true;
  });
  const up = e => {
    pointers.delete(e.pointerId); pinch = 0;
    if (moved < 7 && e.type === 'pointerup') {
      const r = el.getBoundingClientRect(), ray = new T.Raycaster();
      ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1), camera);
      const hit = ray.intersectObjects(pickable)[0]; if (hit) select(hit.object.userData.run.ref, false);
    }
  };
  el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
  el.addEventListener('wheel', e => { if (!e.ctrlKey && document.activeElement !== stage) return; e.preventDefault(); cam.goalDist = Math.min(150, Math.max(14, cam.goalDist * (1 + e.deltaY * .0012))); dirty = true; }, {passive: false});
  const zoom = f => { cam.goalDist = Math.min(150, Math.max(14, cam.goalDist * f)); dirty = true; };
  $('map-in').addEventListener('click', () => zoom(.7)); $('map-out').addEventListener('click', () => zoom(1.4));
  $('map-tilt').addEventListener('click', () => { cam.pol = cam.pol > .7 ? .4 : 1.02; dirty = true; });
  $('map-reset').addEventListener('click', () => { Object.assign(cam, {az: -2.2, pol: 1.02, goalDist: 66}); cam.goal.copy(centre); dirty = true; });

  const v = new T.Vector3();
  function frame(now) {
    requestAnimationFrame(frame);
    if (!visible) return;
    const moving = cam.target.distanceTo(cam.goal) > .02 || Math.abs(cam.dist - cam.goalDist) > .05, pulsing = glow.visible || Object.keys(dotMeshes).length;
    if (!dirty && !moving && !(pulsing && now - last > 50)) return;
    last = now; dirty = false;
    cam.target.lerp(cam.goal, .12); cam.dist += (cam.goalDist - cam.dist) * .12;
    camera.position.set(cam.target.x + cam.dist * Math.sin(cam.pol) * Math.sin(cam.az), cam.target.y + cam.dist * Math.cos(cam.pol), cam.target.z + cam.dist * Math.sin(cam.pol) * Math.cos(cam.az));
    camera.lookAt(cam.target);
    const beat = 1 + .35 * Math.sin(now / 320);
    if (glow.visible) { glow.scale.setScalar(beat * 1.6); glow.material.opacity = .9 - .4 * Math.sin(now / 320); }
    for (const m of Object.values(dotMeshes)) m.ring.scale.setScalar(beat);
    renderer.render(scene, camera);
    const w = stage.clientWidth, h = stage.clientHeight;
    const put = (node, at) => { v.copy(at).project(camera); const on = v.z < 1 && Math.abs(v.x) < 1.02 && Math.abs(v.y) < 1.02; node.style.display = on ? '' : 'none'; if (on) node.style.transform = `translate(${((v.x + 1) / 2 * w).toFixed(1)}px,${((1 - v.y) / 2 * h).toFixed(1)}px) translate(-50%,-50%)`; };
    for (const run of runs) put(run.badge, run.anchor);
    for (const m of Object.values(dotMeshes)) if (m.mesh.visible) put(m.label, m.mesh.position); else m.label.style.display = 'none';
  }
  requestAnimationFrame(frame);

  return {
    highlight(run, fly) {
      for (const r of runs) { const on = r === run; r.meshes.forEach((m, i) => { m.material.opacity = on ? 1 : (i % 2 ? .25 : .4); m.scale.setScalar(1); }); r.badge.classList.toggle('is-on', on); }
      if (fly) { cam.goal.copy(run.anchor); cam.goalDist = Math.min(cam.goalDist, 42); }
      dirty = true;
    },
    dot(who, lon, lat, on) {
      let m = dotMeshes[who];
      if (!m) {
        const colour = who === 'me' ? 0xffc46b : 0x7be0ff, mesh = new T.Mesh(new T.SphereGeometry(.42, 16, 12), new T.MeshBasicMaterial({color: colour, depthTest: false}));
        const ring = new T.Mesh(new T.RingGeometry(.6, .8, 24), new T.MeshBasicMaterial({color: colour, transparent: true, opacity: .7, side: T.DoubleSide, depthTest: false})); ring.rotation.x = -Math.PI / 2; mesh.add(ring);
        mesh.renderOrder = 5; scene.add(mesh);
        const label = document.createElement('span'); label.className = `map-dot-label map-dot-${who}`; label.textContent = who === 'me' ? 'You' : 'Friend'; badges.append(label);
        m = dotMeshes[who] = {mesh, ring, label};
      }
      m.mesh.visible = on; if (on) { m.mesh.position.copy(world(lon, lat, .7)); cam.goal.copy(m.mesh.position); cam.goalDist = Math.min(cam.goalDist, 36); }
      dirty = true;
    },
    spot(run) { spotRun = run; glow.visible = true; glow.position.copy(run.anchor); glow.position.y += .1; dirty = true; },
    get state() { return {az: cam.az, dist: cam.dist, spot: spotRun?.ref || null, dots: Object.keys(dotMeshes)}; },
  };
}

try { view = build(); root.classList.add('has-3d'); }
catch (error) { root.classList.add('no-3d'); $('map-fallback').hidden = false; console.warn('3D map unavailable', error); }

if (cfg.spot && byRef[cfg.spot.ref]) { view?.spot(byRef[cfg.spot.ref]); select(cfg.spot.ref); }
const at = new URLSearchParams(location.search).get('at')?.split(',').map(Number);
if (at?.length === 2 && at.every(Number.isFinite)) place('friend', at[1], at[0]);
window.__map = {ready: true, runs: runs.length, lifts: runsData.lifts.length, has3d: Boolean(view), select, place, describe, get selected() { return selected?.ref || null; }, get view() { return view?.state; }};
root.dataset.ready = 'true';
