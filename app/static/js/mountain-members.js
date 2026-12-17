// Members' parts of the mountain map: meetups, claiming a trick spot with a clip,
// going for someone's spot, and voting in the battle. All of it needs a sign-in.

const PLACES = ['Sky Bansko', 'Tipsy Bar', 'Bottom of the gondola', 'Top of the gondola', 'Banderishka Polyana', 'Shiligarnika', 'Plato'];

export function start(api) {
  const {cfg, crew, dots, describe, inBox, esc, panel, stage, $, spotById, openSpot, freshSpots, setSpotView, shownSpot} = api;
  const view = () => api.view(), token = crew.token, tell = crew.tell;
  const meetBox = $('map-meet'), meetBtn = $('map-meet-open'), trickBox = $('map-trick'), trickBtn = $('map-trick-open');
  const where = (lon, lat) => describe(lon, lat, 'me').text.replace(/^You are /, '');
  const me = () => crew.state.me;
  let meetPlace = null, trickPlace = null, trouble = {meet: '', trick: '', spot: ''}, said = '', busy = false;

  async function post(url, what, body) {
    if (busy) return null; busy = true;
    try {
      const r = await fetch(url.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body || {})});
      const data = await r.json().catch(() => ({}));
      return r.ok ? data : {error: data.error || 'That did not work. Try again.', near: data.near};
    } catch { return {error: 'No signal just now. Try again.'}; } finally { busy = false; }
  }
  const typing = box => box.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName);
  const oops = text => text ? `<p class="map-crew-error" role="alert">${esc(text)}</p>` : '';
  const pickPlace = (then, fail) => {
    if (dots.me) return then(dots.me.lon, dots.me.lat);
    if (!navigator.geolocation) return fail('This phone or browser cannot share its location. Tap the place on the map instead.');
    tell('Finding you…');
    navigator.geolocation.getCurrentPosition(p => then(p.coords.longitude, p.coords.latitude), () => fail('Could not get your location. Tap the place on the map instead.'), {enableHighAccuracy: true, timeout: 15000});
  };
  const tapPlace = (then, fail) => {
    if (!view()) return fail('The 3D map is not running on this device.');
    tell('Tap the exact place on the map. Zoom in first if you need to.'); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'});
    view().tapOnce(then);
  };
  const toggle = (box, btn, draw) => btn?.addEventListener('click', () => { box.hidden = !box.hidden; btn.setAttribute('aria-expanded', String(!box.hidden)); if (!box.hidden) { draw(true); crew.refresh(); } });

  // ---- meetups ---------------------------------------------------------------------------------
  const banskoAt = ms => new Date(ms).toLocaleString('sv-SE', {timeZone: 'Europe/Sofia'}).slice(0, 16).replace(' ', 'T');
  const banskoNow = plus => banskoAt(Date.now() + plus);
  const nextSlot = () => banskoAt(Math.ceil((Date.now() + 3600e3) / 1800e3) * 1800e3);   // the next half hour, an hour from now
  function drawMeet(force) {
    if (!meetBox || meetBox.hidden || (!force && typing(meetBox))) return;
    const state = crew.state;
    if (!state.me) {
      const n = state.meetupCount || 0;
      meetBox.innerHTML = '<h2>Meetups</h2><div data-signin></div>';
      return crew.signIn(meetBox.querySelector('[data-signin]'), `${n ? `${n} ${n === 1 ? 'meetup is' : 'meetups are'} coming up. ` : ''}Sign in to see where the crew is meeting, say you are in, or put up your own.`);
    }
    const list = state.meetups || [];
    meetBox.innerHTML = `<h2>Meetups</h2>${oops(trouble.meet)}
     ${list.length ? `<ul class="map-meet-list">${list.map(m => `<li class="${m.in ? 'is-in' : ''}">
       <p class="map-meet-when">${esc(m.when)}${m.started ? ' · on now' : ''}${m.crew ? ' · <span class="map-meet-crew">Crew</span>' : ''}</p>
       <h3>${esc(m.title)}</h3><p>${esc(m.place)} · from ${esc(m.by)}${m.note ? `<br>“${esc(m.note)}”` : ''}</p>
       <p class="map-crew-small">${m.going.length} in: ${m.going.map(esc).join(', ')}</p>
       <p>${m.in ? `<button type="button" class="exp-button exp-button-quiet" data-out="${m.id}">I'm out</button>` : `<button type="button" class="exp-button" data-in="${m.id}">I'm in</button>`}
        ${m.lat !== null ? `<button type="button" class="exp-button exp-button-quiet" data-show="${m.id}">Show on the map</button>` : ''}
        ${m.mine ? `<button type="button" class="map-link" data-off="${m.id}">Call it off</button>` : `<button type="button" class="map-link" data-flag="${m.id}">Flag</button>`}</p></li>`).join('')}</ul>` : '<p class="map-crew-none">Nothing is up yet. Put the first one up.</p>'}
     <form id="meet-make"><fieldset><legend>Put up a meetup</legend>
      <label>What<input name="title" required minlength="3" maxlength="60" placeholder="Morning laps, all levels"></label>
      <label>Where<input name="place" required minlength="2" maxlength="80" list="meet-places" placeholder="Top of the gondola"></label><datalist id="meet-places">${PLACES.map(p => `<option value="${p}">`).join('')}</datalist>
      <label>When (Bansko time)<input name="when" type="datetime-local" required value="${nextSlot()}" min="${banskoNow(0)}"></label>
      <label>Note (optional)<input name="note" maxlength="200" placeholder="Meet by the big map"></label>
      <p class="map-crew-small">${meetPlace ? `Marked on the map: ${esc(where(meetPlace.lon, meetPlace.lat))}` : 'On the mountain? Mark the place so it shows as a pin.'} <button type="button" class="map-link" data-mark>${meetPlace ? 'Move it' : 'Mark it on the map'}</button>${meetPlace ? ' <button type="button" class="map-link" data-unmark>Remove</button>' : ''}</p>
      <button class="exp-button">Put it up</button></fieldset></form>`;
    const act = (attr, what) => meetBox.querySelectorAll(`[data-${attr}]`).forEach(b => b.addEventListener('click', async () => {
      if (what === 'off' && !confirm('Call this meetup off?')) return;
      const data = await post(cfg.crew.meetups, what, {meetup: Number(b.dataset[attr])}); if (!data) return;
      trouble.meet = data.error || ''; if (!data.error) { crew.use(data); if (what === 'report') tell('Thanks. Dan or Kevin will look at it.'); } drawMeet(true);
    }));
    act('in', 'in'); act('out', 'out'); act('off', 'off'); act('flag', 'report');
    meetBox.querySelectorAll('[data-show]').forEach(b => b.addEventListener('click', () => { const m = list.find(x => x.id === Number(b.dataset.show)); view()?.look(m.lon, m.lat); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); tell(`${m.title}: ${m.when}. ${where(m.lon, m.lat)}`); }));
    const form = meetBox.querySelector('#meet-make'), keep = () => Object.fromEntries(new FormData(form));
    const again = kept => { drawMeet(true); const f = meetBox.querySelector('#meet-make'); if (f) for (const [k, v] of Object.entries(kept)) if (f[k]) f[k].value = v; };
    meetBox.querySelector('[data-mark]').addEventListener('click', () => { const kept = keep(); tapPlace((lon, lat) => { if (!inBox(lon, lat)) { trouble.meet = 'That is not on the mountain map.'; return again(kept); } meetPlace = {lon, lat}; view()?.dot('pick', lon, lat, true, false, 'Meet here'); trouble.meet = ''; again(kept); meetBox.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }, text => { trouble.meet = text; again(kept); }); });
    meetBox.querySelector('[data-unmark]')?.addEventListener('click', () => { const kept = keep(); meetPlace = null; again(kept); });
    form.addEventListener('submit', async e => {
      e.preventDefault(); const kept = keep();
      const data = await post(cfg.crew.meetups, 'make', {...kept, ...(meetPlace ? {lat: meetPlace.lat, lon: meetPlace.lon} : {})}); if (!data) return;
      if (data.error) { trouble.meet = data.error; return again(kept); }
      trouble.meet = ''; meetPlace = null; crew.use(data); drawMeet(true); tell('Your meetup is up. You are in it.');
    });
  }
  crew.marks(() => (crew.state.meetups || []).filter(m => m.lat !== null).map(m => ({id: `u${m.id}`, lon: m.lon, lat: m.lat, cls: 'map-ping-meet', text: `${m.title} · ${m.when.split(', ')[1]}`, label: `Meetup: ${m.title}, ${m.when}`,
    click: () => { meetBox.hidden = false; meetBtn?.setAttribute('aria-expanded', 'true'); drawMeet(true); meetBox.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }})));

  // ---- claim a spot ---------------------------------------------------------------------------
  function drawTrick(force) {
    if (!trickBox || trickBox.hidden || (!force && typing(trickBox))) return;
    if (!me()) { trickBox.innerHTML = '<h2>Claim a spot</h2><div data-signin></div>'; return crew.signIn(trickBox.querySelector('[data-signin]'), 'Land a trick, post the clip where it happened, and the spot is yours until someone beats it. Sign in to claim one.'); }
    trickBox.innerHTML = `<h2>Claim a spot</h2><p>Land a trick, post the clip where it happened, and the spot is yours. Anyone can go for it with their own clip, and the crew votes.</p>${oops(trouble.trick)}
     <form id="trick-make"><fieldset><legend>1. Where did it happen?</legend>
       <p class="map-trick-place">${trickPlace ? `<strong>${esc(where(trickPlace.lon, trickPlace.lat))}</strong>` : 'Not picked yet.'}</p>
       <button type="button" class="exp-button${trickPlace ? ' exp-button-quiet' : ''}" data-place="gps">Where I am now</button> <button type="button" class="exp-button exp-button-quiet" data-place="tap">${trickPlace ? 'Move it' : 'Tap the place on the map'}</button></fieldset>
      <fieldset><legend>2. The trick</legend><label>What is it?<input name="trick" required minlength="2" maxlength="120" placeholder="Backside 180 off the roller"></label>
       <label>Name the spot (optional)<input name="name" maxlength="80" placeholder="The roller under the chair"></label></fieldset>
      <fieldset><legend>3. The clip</legend><label>YouTube link<input name="video" type="url" required maxlength="300" placeholder="https://youtu.be/…" inputmode="url"></label>
       <p class="map-crew-small">Upload the clip in the YouTube app (Unlisted is fine), tap Share, copy the link and paste it here.</p></fieldset>
      <button class="exp-button">Claim it</button></form>`;
    const form = trickBox.querySelector('#trick-make'), keep = () => Object.fromEntries(new FormData(form));
    const again = kept => { drawTrick(true); const f = trickBox.querySelector('#trick-make'); if (f) for (const [k, v] of Object.entries(kept)) if (f[k]) f[k].value = v; };
    const set = kept => (lon, lat) => { if (!inBox(lon, lat)) { trouble.trick = 'That is not on the mountain. Tap the place on the map instead.'; return again(kept); } trickPlace = {lon, lat}; trouble.trick = ''; view()?.dot('pick', lon, lat, true, false, 'Spot here'); view()?.look(lon, lat); again(kept); tell(`Spot: ${where(lon, lat)}`); };
    trickBox.querySelectorAll('[data-place]').forEach(b => b.addEventListener('click', () => { const kept = keep(), fail = text => { trouble.trick = text; again(kept); }; (b.dataset.place === 'gps' ? pickPlace : tapPlace)((lon, lat) => { set(kept)(lon, lat); if (b.dataset.place === 'tap') trickBox.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }, fail); }));
    form.addEventListener('submit', async e => {
      e.preventDefault(); const kept = keep();
      if (!trickPlace) { trouble.trick = 'Pick where it happened first.'; return again(kept); }
      const data = await post(cfg.crew.tricks, 'claim', {...kept, lat: trickPlace.lat, lon: trickPlace.lon}); if (!data) return;
      if (data.error) { trouble.trick = data.error; again(kept); if (data.near && spotById[String(data.near)]) { const p = document.createElement('p'); p.innerHTML = '<button type="button" class="exp-button">Open that spot</button>'; p.firstChild.addEventListener('click', () => { openSpot(String(data.near)); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }); trickBox.querySelector('.map-crew-error').after(p); } return; }
      location.href = `${location.pathname}?spot=${data.spot}&claimed=1#mountain-map`;   // the new flag needs a fresh map
    });
  }

  // ---- a spot's panel: the clip, the battle, the vote, go for it --------------------------------
  const clipFrame = (c, title) => `<div class="map-clip"><iframe src="https://www.youtube-nocookie.com/embed/${esc(c.video)}" title="${esc(title)}" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" allowfullscreen></iframe></div>`;
  const left = h => h >= 36 ? `${Math.round(h / 24)} days` : h >= 1 ? `${Math.round(h)} ${Math.round(h) === 1 ? 'hour' : 'hours'}` : 'under an hour';
  function spotPanel(s, note = '') {
    const by = s.sponsor ? ` Brought to you by ${s.sponsorUrl ? `<a href="${esc(s.sponsorUrl)}" target="_blank" rel="noopener sponsored">${esc(s.sponsor)}</a>` : esc(s.sponsor)}.` : '';
    const head = `<p class="map-run-tag map-spot-tag">Spot</p><h2>${esc(s.name)}</h2>${note ? `<p class="map-spot-note">${note}</p>` : ''}${said ? `<p class="map-spot-note">${esc(said)}</p>` : ''}${oops(trouble.spot)}`;
    said = ''; trouble.spot = '';
    const signed = Boolean(me());
    if (s.locked || (!signed && !cfg.staff)) {
      panel.innerHTML = `${head}<p class="map-spot-holder">Held by <strong>${esc(s.holder)}</strong>.${by}</p><div data-signin></div>`;
      return crew.signIn(panel.querySelector('[data-signin]'), 'Sign in to watch the clip, vote, and go for this spot yourself.');
    }
    const [now, ...old] = s.clips, b = s.battle;
    const mine = me()?.name || '';
    let body;
    if (b) {
      const side = (key, c, label) => `<div class="map-battle-side${b.voted === key ? ' is-voted' : ''}"><p class="map-battle-who"><span>${label}</span><strong>${esc(c.rider)}</strong>${c.trick ? `: ${esc(c.trick)}` : ''}</p>${clipFrame(c, `${c.rider} at ${s.name}`)}
        <p>${b.own ? `<span class="map-battle-count">${b.votes[key]} ${b.votes[key] === 1 ? 'vote' : 'votes'}</span>` : `<button type="button" class="exp-button${b.voted === key ? '' : ' exp-button-quiet'}" data-vote="${key}" aria-pressed="${b.voted === key}">${b.voted === key ? 'Your vote' : `Vote ${esc(c.rider)}`} · ${b.votes[key]}</button>`} ${!signed || c.rider === mine ? '' : `<button type="button" class="map-link" data-flag="${c.id}">Flag</button>`}</p></div>`;
      body = `<p class="map-spot-holder"><strong>Battle on.</strong> ${esc(b.challenger.rider)} is going for ${esc(s.holder)}'s spot. Voting ends in ${left(b.hoursLeft)} (${esc(b.ends)}). More votes takes it; a tie stays with ${esc(s.holder)}.${by}</p>
       ${b.own ? '<p class="map-crew-small">This is your battle, so you cannot vote in it. Send the link to the crew.</p>' : ''}
       <div class="map-battle">${side('holder', now, 'Holds it')}${side('challenger', b.challenger, 'Going for it')}</div>`;
    } else {
      body = `<p class="map-spot-holder">Held by <strong>${esc(s.holder)}</strong>${now.trick ? `: ${esc(now.trick)}` : ''}.${by}</p>${clipFrame(now, `${now.rider} at ${s.name}`)}
       ${s.mine ? '<p class="map-crew-small">You hold this spot. Anyone can go for it with their own clip.</p>' : !signed ? '' : `<details class="map-claim"><summary>Go for this spot</summary><form id="spot-go"><p>Do the same trick, or a bigger one, at this spot. Post your clip and the crew votes for ${Math.round(cfg.crew.battleDays || 7)} days.</p>
         <label>Your trick<input name="trick" required minlength="2" maxlength="120" placeholder="Same trick, but switch"></label><label>YouTube link<input name="video" type="url" required maxlength="300" placeholder="https://youtu.be/…" inputmode="url"></label><button class="exp-button">Go for it</button></form></details>
        <p><button type="button" class="map-link" data-flag="${now.id}">Flag this clip</button></p>`}`;
    }
    panel.innerHTML = `${head}${body}${old.length ? `<h3>Who held it before</h3><ul class="map-spot-past">${old.map(c => `<li><a href="https://youtu.be/${esc(c.video)}" target="_blank" rel="noopener">${esc(c.rider)}${c.trick ? `, ${esc(c.trick)}` : ''}</a></li>`).join('')}</ul>` : ''}`;
    const claim = cfg.claim && $('map-claim')?.content.cloneNode(true);   // staff: log a rider's challenge by hand
    if (claim) { claim.querySelector('form').action = cfg.claim.replace('/0/', `/${s.id}/`); panel.append(claim); }
    const done = data => {
      if (!data) return;
      if (data.error) trouble.spot = data.error;
      else { said = data.message || ''; if (freshSpots(data.spots)) return location.reload(); }
      if (data.spots && !data.spots.some(x => x.id === s.id)) { panel.innerHTML = `<p class="map-spot-note">${esc(said || 'That spot is out of sight for now.')}</p>`; said = ''; return; }
      spotPanel(spotById[String(s.id)]);
    };
    panel.querySelectorAll('[data-vote]').forEach(btn => btn.addEventListener('click', async () => done(await post(cfg.crew.tricks, 'vote', {battle: b.id, side: btn.dataset.vote}))));
    panel.querySelectorAll('[data-flag]').forEach(btn => btn.addEventListener('click', async () => { if (confirm('Flag this clip for Dan and Kevin to look at?')) done(await post(cfg.crew.tricks, 'report', {clip: Number(btn.dataset.flag)})); }));
    panel.querySelector('#spot-go')?.addEventListener('submit', async e => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.target)); const data = await post(cfg.crew.tricks, 'challenge', {spot: s.id, ...f}); done(data); if (data?.error) { const form = panel.querySelector('#spot-go'); if (form) { form.closest('details').open = true; form.trick.value = f.trick; form.video.value = f.video; } } });
  }
  setSpotView(spotPanel);

  // ---- keep everything in step with the site ---------------------------------------------------
  let wasMember = Boolean(me());
  crew.on(state => {
    if (state.spots) freshSpots(state.spots);     // a spot someone else just claimed gets its flag on the next visit
    const open = shownSpot(), signed = Boolean(state.me);
    if (signed !== wasMember) { wasMember = signed; if (open && spotById[open]) spotPanel(spotById[open]); drawTrick(true); drawMeet(true); }
    else { drawMeet(); if (open && spotById[open] && !typing(panel) && !panel.querySelector('iframe')) spotPanel(spotById[open]); }
  });
  toggle(meetBox, meetBtn, drawMeet); toggle(trickBox, trickBtn, drawTrick);
  const asked = new URLSearchParams(location.search);
  if (asked.has('meetups')) { meetBox.hidden = false; meetBtn?.setAttribute('aria-expanded', 'true'); drawMeet(true); }
  if (asked.has('claimed')) said = 'The spot is yours. Anyone can go for it now.';
  if (spotById[asked.get('spot')]) openSpot(asked.get('spot'));
  else { const open = shownSpot(); if (open && spotById[open]) spotPanel(spotById[open]); }

  return {spotPanel, drawMeet, drawTrick, get place() { return trickPlace; }, setPlace: (lon, lat) => { trickPlace = {lon, lat}; drawTrick(true); }};
}
