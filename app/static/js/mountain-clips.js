// Add a clip to the mountain map: find the place it happened (now, or later off the
// mountain), paste the YouTube link, and send it. Staff check every clip before it shows.

const MARKS = 'mc_marks';

// ---- where a video or photo file says it was taken (read on the phone, never uploaded) ----
function fromText(buf) { // phones write "+41.7605+023.4440" into a video's details
  const m = new TextDecoder('latin1').decode(buf).match(/([+-]\d{2}\.\d{3,})([+-]\d{3}\.\d{3,})/);
  return m ? {lat: Number(m[1]), lon: Number(m[2])} : null;
}
function fromPhoto(buf) { // a JPEG photo's GPS tags
  try {
    const v = new DataView(buf); if (v.getUint16(0) !== 0xFFD8) return null;
    for (let o = 2; o + 12 < v.byteLength;) {
      const mark = v.getUint16(o), size = v.getUint16(o + 2); if ((mark & 0xFF00) !== 0xFF00) return null;
      if (mark === 0xFFE1 && v.getUint32(o + 4) === 0x45786966) {
        const t = o + 10, le = v.getUint16(t) === 0x4949, u16 = p => v.getUint16(p, le), u32 = p => v.getUint32(p, le);
        const find = (dir, tag) => { for (let i = 0, n = u16(dir); i < n; i++) if (u16(dir + 2 + i * 12) === tag) return dir + 2 + i * 12; return 0; };
        const gps = find(t + u32(t + 4), 0x8825); if (!gps) return null;
        const g = t + u32(gps + 8), lat = find(g, 2), lon = find(g, 4); if (!lat || !lon) return null;
        const deg = e => { const p = t + u32(e + 8), part = i => u32(p + i * 8) / (u32(p + i * 8 + 4) || 1); return part(0) + part(1) / 60 + part(2) / 3600; };
        const ref = tag => { const e = find(g, tag); return e ? String.fromCharCode(v.getUint8(e + 8)) : ''; };
        return {lat: deg(lat) * (ref(1) === 'S' ? -1 : 1), lon: deg(lon) * (ref(3) === 'W' ? -1 : 1)};
      }
      o += 2 + size;
    }
  } catch { /* not a photo we can read */ }
  return null;
}
export async function readPlace(file) {
  const chunk = 6e6, parts = [await file.slice(0, chunk).arrayBuffer()];
  if (file.size > chunk) parts.push(await file.slice(Math.max(chunk, file.size - chunk)).arrayBuffer());
  const found = fromPhoto(parts[0]) || parts.map(fromText).find(Boolean) || null;
  return found && Number.isFinite(found.lat) && Number.isFinite(found.lon) ? found : null;
}

export function start(api) {
  const {cfg, dots, describe, inBox, esc, status, stage, $} = api;
  const view = () => api.view(), box = $('map-clip-box'), openBtn = $('map-clip-open');
  const token = document.querySelector('meta[name=csrf-token]')?.content || '';
  let place = null, trouble = '';
  const marks = () => { try { return JSON.parse(localStorage.getItem(MARKS)) || []; } catch { return []; } };
  const where = (lon, lat) => describe(lon, lat, 'me').text.replace(/^You are /, '');
  const when = t => new Date(t).toLocaleString([], {weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'});
  const tell = text => { status.hidden = false; status.textContent = text; api.say(text); };
  const gps = (then, fail) => {
    if (dots.me) return then(dots.me.lon, dots.me.lat);
    if (!navigator.geolocation) return fail('This phone or browser cannot share its location.');
    navigator.geolocation.getCurrentPosition(p => then(p.coords.longitude, p.coords.latitude), () => fail('Could not get your location. Try again outside, with a clear view of the sky.'), {enableHighAccuracy: true, timeout: 15000});
  };
  function setPlace(lon, lat, found) {
    if (!inBox(lon, lat)) { trouble = found === 'file' ? 'That file says it was taken somewhere off the mountain. Tap the place on the map instead.' : 'That is not on the mountain. Tap the place on the map instead.'; return drawPlace(); }
    trouble = ''; place = {lon, lat, found}; view()?.dot('pick', lon, lat, true, found !== 'tap', 'Clip here'); drawPlace();
  }
  const tapIt = () => {
    if (!view()) { trouble = 'The 3D map is not running on this device. Use one of the other ways.'; return drawPlace(); }
    tell('Tap the exact place on the map. Zoom in first if you need to: the map still moves while you look.'); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'});
    view().tapOnce((lon, lat) => { setPlace(lon, lat, 'tap'); tell(`Clip place: ${where(lon, lat)} Not quite right? Press "Move it" and tap again.`); });
  };

  // ---- step 1: the place --------------------------------------------------------
  function drawPlace() {
    const at = $('clip-place'); if (!at) return;
    const oops = trouble ? `<p class="map-crew-error" role="alert">${esc(trouble)}</p>` : '', saved = marks();
    if (place) {
      at.innerHTML = `<p class="map-crew-live"><strong>Place:</strong> ${esc(where(place.lon, place.lat))} <button type="button" class="exp-button exp-button-quiet" data-way="tap">Move it</button> <button type="button" class="exp-button exp-button-quiet" data-way="clear">Start again</button></p>${oops}`;
    } else {
      at.innerHTML = `${oops}<p class="map-clip-ways"><button type="button" class="exp-button" data-way="tap">Tap the place on the map</button> <button type="button" class="exp-button exp-button-quiet" data-way="gps">I am standing there now</button> <button type="button" class="exp-button exp-button-quiet" data-way="file">Read it from my video or photo</button></p>
       <p class="map-crew-small">"Read it from my video or photo" looks inside the file for the place your phone saved. The file stays on your phone. Action cameras often save no place, so then tap the map.</p>
       ${saved.length ? `<h3>Places you marked</h3><ul class="map-crew-out">${saved.map((m, i) => `<li><button type="button" data-mark="${i}"><strong>${esc(when(m.t))}</strong> · ${esc(where(m.lon, m.lat))}</button></li>`).join('')}</ul>` : ''}`;
    }
    at.querySelectorAll('[data-way]').forEach(b => b.addEventListener('click', () => {
      const way = b.dataset.way; trouble = '';
      if (way === 'tap') return tapIt();
      if (way === 'clear') { place = null; view()?.dot('pick', 0, 0, false); return drawPlace(); }
      if (way === 'gps') { tell('Finding you…'); return gps((lon, lat) => setPlace(lon, lat, 'gps'), why => { trouble = why; drawPlace(); }); }
      $('clip-file').click();
    }));
    at.querySelectorAll('[data-mark]').forEach(b => b.addEventListener('click', () => { const m = marks()[Number(b.dataset.mark)]; if (m) setPlace(m.lon, m.lat, 'mark'); }));
  }

  // ---- the box -------------------------------------------------------------------
  function draw() {
    box.innerHTML = `<h2>Add a clip to the map</h2>
     <p>Landed something? Put the clip on the map at the place it happened. Do it now, or later when you are off the mountain. We watch every clip before it shows.</p>
     <p class="map-crew-ask"><strong>On the mountain now, video later?</strong> <button type="button" class="exp-button" id="clip-mark">Mark this place</button><br><span class="map-crew-small">It is saved on this phone with the time. Pick it from the list below when you have the clip.</span></p>
     <h3>1. Where did it happen?</h3><div id="clip-place"></div><input type="file" id="clip-file" accept="video/*,image/*" hidden>
     <h3>2. The clip</h3>
     <form id="clip-form"><label>YouTube link<input name="video" type="url" required maxlength="300" placeholder="https://youtu.be/..."></label>
      <p class="map-crew-small">Upload the clip to YouTube as Unlisted, then paste its link here.</p>
      <label>Rider's name<input name="rider" required minlength="2" maxlength="80" autocomplete="name"></label>
      <label>The trick<input name="trick" maxlength="120" placeholder="Backflip"></label>
      <label>Name this spot (optional)<input name="spot" maxlength="80" placeholder="Johnny's Kicker"></label>
      <label>Your email (in case we need to ask you about it)<input name="email" type="email" required maxlength="120" autocomplete="email"></label>
      <button class="exp-button">Send my clip</button></form><p id="clip-note" role="status"></p>`;
    drawPlace();
    $('clip-mark').addEventListener('click', () => { tell('Finding you…'); gps((lon, lat) => {
      if (!inBox(lon, lat)) return tell('You are not on the mountain right now, so there is nothing to mark. Later, use "Tap the place on the map".');
      localStorage.setItem(MARKS, JSON.stringify([{lon, lat, t: Date.now()}, ...marks()].slice(0, 30))); tell(`Marked: ${where(lon, lat)} Saved on this phone.`); drawPlace();
    }, tell); });
    $('clip-file').addEventListener('change', async e => {
      const file = e.target.files[0]; if (!file) return;
      const found = await readPlace(file).catch(() => null); e.target.value = '';
      if (found) return setPlace(found.lon, found.lat, 'file');
      trouble = 'That file has no place saved in it. Tap the place on the map instead.'; drawPlace();
    });
    $('clip-form').addEventListener('submit', async e => {
      e.preventDefault(); const note = $('clip-note'), f = new FormData(e.target);
      if (!place) { note.className = 'map-crew-error'; note.textContent = 'First pick where it happened (step 1).'; return; }
      note.className = ''; note.textContent = 'Sending…';
      try {
        const r = await fetch(cfg.clips.send, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token},
          body: JSON.stringify({lat: place.lat, lon: place.lon, found: place.found, video: f.get('video'), rider: f.get('rider'), trick: f.get('trick'), spot: f.get('spot'), email: f.get('email')})});
        const data = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(data.error || 'That did not send. Try again.');
        place = null; view()?.dot('pick', 0, 0, false);
        box.innerHTML = '<h2>Got it.</h2><p class="map-crew-live">We will watch your clip and put it on the map at that place.</p><p><button type="button" class="exp-button exp-button-quiet" id="clip-again">Add another clip</button></p>';
        $('clip-again').addEventListener('click', draw); box.dataset.sent = 'yes';
      } catch (error) { note.className = 'map-crew-error'; note.textContent = error.message; }
    });
  }
  const show = on => { box.hidden = !on; openBtn?.setAttribute('aria-expanded', String(on)); if (on) draw(); };
  openBtn?.addEventListener('click', () => show(box.hidden));
  if (new URLSearchParams(location.search).has('clip')) show(true);
  return {readPlace, marks, get place() { return place; }};
}
