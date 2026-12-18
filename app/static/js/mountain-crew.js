// Crew pings on the mountain map: sign in with Google, ping a place for half an hour,
// link up with another rider, and get the way over runs and lifts to meet them.
// Travel times are rough guesses. Not for navigation or safety.

const RIDE = 5, TRACK = 3, HOP = 2.5, WALK = 1.3;                  // metres a second
const LIFT = {Gondola: 6, Chairlift: 4.5, 'Drag lift': 3, 'Magic carpet': 1, 'Rope tow': 2}, WAIT = 240; // 4 minutes of queue per lift
const KIND = {riders: 'Looking for riders', here: 'On the mountain'};

export function start(api) {
  const {cfg, runs, runsData, dots, describe, heightM, metres, inBox, dense, esc, say, setClosed, panel, status, stage, $} = api;
  const view = () => api.view(), box = $('map-crew'), openBtn = $('map-crew-open');
  const token = document.querySelector('meta[name=csrf-token]')?.content || '';
  let state = {me: cfg.crew.me || null, out: 0, closed: cfg.closed || [], closedRuns: cfg.closedRuns || []}, shown = '', way = null, trouble = '', sentHere = 0, graph = null, graphFor = '';
  const heard = [], more = [];        // the members part listens for fresh state and adds its own pins
  const inApp = /Instagram|FBAN|FBAV|FB_IAB|TikTok|musical_ly|Snapchat/i.test(navigator.userAgent);
  let gis = null, gisReady = false;

  // ---- sign in with Google: the only way in once the site has a Google client id --------------
  const loadGoogle = () => gis || (gis = new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'https://accounts.google.com/gsi/client'; s.async = true; s.onload = ok; s.onerror = () => { gis = null; no(); }; document.head.append(s); }));
  // Inside Instagram, TikTok or Facebook the page runs in their own browser, where Google refuses to sign anyone in.
  // The way out: the same page in the phone's real browser. Android takes an intent link; iPhone takes x-safari-https.
  const outside = () => { const u = new URL(location.href); u.searchParams.set('crew', '1'); const rest = u.host + u.pathname + u.search; return /Android/i.test(navigator.userAgent) ? `intent://${rest}#Intent;scheme=https;S.browser_fallback_url=${encodeURIComponent(u.href)};end` : `x-safari-https://${rest}`; };
  const escape = () => inApp ? `<div class="map-crew-ask map-inapp"><p><strong>One step first.</strong> Google sign-in does not work inside Instagram, TikTok or Facebook. Open this page in your own browser and sign in there.</p><p><a class="exp-button" data-outside href="${esc(outside())}">Open in my browser</a> <button type="button" class="exp-button exp-button-quiet" data-copy>Copy the link</button></p><p class="map-crew-small">Nothing happened? Tap the three dots at the top and choose "Open in browser".</p></div>` : '';
  const signInHtml = why => `<div class="map-signin"><p>${esc(why)}</p>${escape()}<div class="map-google" data-google></div><p class="map-crew-small">One tap with your Google account. We keep your name and email, nothing else. <a href="${esc(cfg.crew.privacy || '/privacy')}">Privacy</a></p></div>`;
  function signIn(el, why) {      // put the sign-in block into el
    if (!cfg.crew.google) { el.innerHTML = `<p>${esc(why)}</p><p><button type="button" class="exp-button" data-join-open>Join the crew map</button></p>`; el.querySelector('[data-join-open]').addEventListener('click', openBox); return; }
    el.innerHTML = signInHtml(why);
    el.querySelector('[data-copy]')?.addEventListener('click', e => { navigator.clipboard?.writeText(location.href).then(() => { e.target.textContent = 'Copied. Paste it in Safari or Chrome'; }, () => { e.target.textContent = location.host + location.pathname; }); });
    const slot = el.querySelector('[data-google]');
    loadGoogle().then(() => {
      const g = window.google.accounts.id;
      if (!gisReady) { g.initialize({client_id: cfg.crew.google, callback: r => send('google', {credential: r.credential}), auto_select: true, itp_support: true, use_fedcm_for_prompt: true}); gisReady = true; }
      g.renderButton(slot, {theme: 'filled_black', size: 'large', shape: 'pill', text: 'continue_with', width: Math.min(320, Math.max(220, slot.clientWidth || 280))});
      g.prompt();
    }).catch(() => { slot.innerHTML = '<p class="map-crew-error">Google sign-in could not load. Check your signal, or open this page in Safari or Chrome.</p>'; });
  }
  function openBox() { box.hidden = false; openBtn?.setAttribute('aria-expanded', 'true'); draw(true); box.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }

  // ---- the mountain as a net of runs, tracks and lifts ---------------------
  function net(closed, shutRuns) {
    const nodes = [], edges = [], ways = [];
    const add = (p, w) => { nodes.push({p, w}); edges.push([]); return nodes.length - 1; };
    const join = (a, b, secs, how) => edges[a].push([b, secs, how]);
    const lay = (pts, info) => {
      const down = heightM(pts[0][0], pts[0][1]) >= heightM(pts.at(-1)[0], pts.at(-1)[1]) ? pts : pts.slice().reverse(), w = ways.push({...info, ids: []}) - 1;
      down.forEach((p, i) => {
        const id = add(p, w); ways[w].ids.push(id); if (!i) return;
        const secs = metres(down[i - 1], p) / (info.track ? TRACK : RIDE) * (info.shut ? 40 : 1); join(id - 1, id, secs, w); if (info.track) join(id, id - 1, secs, w); // tracks are near flat: both ways
      });
    };
    runs.forEach(run => run.parts.forEach(part => lay(part.pts, {run, shut: shutRuns.has(run.ref)})));   // a closed run is a last resort
    runsData.links.forEach(link => lay(dense(link.pts), {track: true}));
    const onSnow = nodes.length, cells = new Map(), cell = p => [Math.floor(p[0] / .0013), Math.floor(p[1] / .001)];
    nodes.forEach((n, i) => { const k = cell(n.p).join(); (cells.get(k) || cells.set(k, []).get(k)).push(i); });
    // The closest point of every other run or track within reach of a place.
    const around = (p, reach, skip = -1) => {
      const [a, b] = cell(p), span = Math.ceil(reach / 100), best = new Map();
      for (let i = -span; i <= span; i++) for (let j = -span; j <= span; j++) for (const id of cells.get(`${a + i},${b + j}`) || []) {
        const d = metres(nodes[id].p, p), w = nodes[id].w; if (d > reach || w === skip) continue;
        if (!best.has(w) || d < best.get(w)[1]) best.set(w, [id, d]);
      }
      return [...best.values()];
    };
    for (let i = 0; i < onSnow; i++) { // where runs meet or cross you can swap from one to the other
      const ids = ways[nodes[i].w].ids, end = i === ids[0] || i === ids.at(-1);
      for (const [id, d] of around(nodes[i].p, end ? 90 : 35, nodes[i].w)) join(i, id, d / HOP, -1);
    }
    const stations = [];
    for (const lift of runsData.lifts) {
      const w = ways.push({lift, ids: []}) - 1, bottom = add(lift.bottom, w), top = add(lift.top, w); ways[w].ids = [bottom, top];
      let length = 0; for (let i = 1; i < lift.pts.length; i++) length += metres(lift.pts[i - 1], lift.pts[i]);
      const secs = WAIT + length / (LIFT[lift.kind] || 3);
      if (!closed.has(lift.name)) { join(bottom, top, secs, w); if (lift.kind === 'Gondola') join(top, bottom, secs, w); }
      stations.push({id: bottom, lift, end: 'bottom', p: lift.bottom}, {id: top, lift, end: 'top', p: lift.top});
    }
    for (const s of stations) {
      for (const [id, d] of around(s.p, 160)) { join(id, s.id, d / HOP, -1); join(s.id, id, d / HOP, -1); }
      for (const t of stations) if (t !== s && t.lift !== s.lift) { const d = metres(s.p, t.p); if (d <= 250) join(s.id, t.id, d / WALK, -1); }
    }
    // Where someone standing at p can start from.
    const starts = p => {
      const out = around(p, 400).map(([id, d]) => [id, d / HOP]);
      for (const s of stations) { const d = metres(s.p, p); if (d <= 250) out.push([s.id, d / WALK]); }
      if (!out.length) { const s = stations.map(st => [st.id, metres(st.p, p)]).sort((a, b) => a[1] - b[1])[0]; out.push([s[0], s[1] / WALK]); }
      return out;
    };
    function spread(p) { // the quickest time from p to everywhere
      const n = nodes.length, time = new Float64Array(n).fill(Infinity), prev = new Int32Array(n).fill(-1), how = new Int32Array(n).fill(-1), done = new Uint8Array(n);
      for (const [id, secs] of starts(p)) if (secs < time[id]) time[id] = secs;
      for (;;) {
        let u = -1, best = Infinity; for (let i = 0; i < n; i++) if (!done[i] && time[i] < best) { best = time[i]; u = i; }
        if (u < 0) break; done[u] = 1;
        for (const [v, secs, h] of edges[u]) if (time[u] + secs < time[v]) { time[v] = time[u] + secs; prev[v] = u; how[v] = h; }
      }
      return {time, prev, how, p};
    }
    function path(s, to) { // the steps and the line on the map from a rider to a place
      const ids = []; for (let id = to; id >= 0; id = s.prev[id]) ids.unshift(id);
      const legs = [], steps = [];
      for (let i = 1; i < ids.length; i++) {
        const h = s.how[ids[i]], last = legs.at(-1);
        if (last && last.how === h && h >= 0) last.pts.push(nodes[ids[i]].p); else legs.push({how: h, pts: [nodes[ids[i - 1]].p, nodes[ids[i]].p], lift: h >= 0 && Boolean(ways[h].lift)});
      }
      for (const leg of legs) {
        const w = leg.how >= 0 ? ways[leg.how] : null; let text = '';
        if (w?.run) text = `Ride Run ${w.run.ref}, ${w.run.name}${w.shut ? ' (marked closed today, check the signs)' : ''}`;
        else if (w?.lift) {
          const up = metres(leg.pts[0], w.lift.bottom) < metres(leg.pts[0], w.lift.top), fromBottom = metres(w.lift.pts[0], w.lift.bottom) < metres(w.lift.pts[0], w.lift.top);
          leg.pts = up === fromBottom ? w.lift.pts : w.lift.pts.slice().reverse(); text = `Take the ${w.lift.name} ${w.lift.kind.toLowerCase()} ${up ? 'up' : 'down'}`;
        }
        else if (w?.track) text = 'Follow the track';
        if (text && steps.at(-1) !== text) steps.push(text);
      }
      if (legs[0] && metres(s.p, legs[0].pts[0]) > 20) legs.unshift({how: -1, pts: [s.p, legs[0].pts[0]], lift: false});
      return {steps, legs: legs.filter(l => l.how >= 0 || metres(l.pts[0], l.pts.at(-1)) > 20)};
    }
    return {stations, spread, around, nodes, path};
  }
  // The best place for these riders to meet: the one the slowest rider reaches soonest.
  function meet(riders) {
    const key = [...state.closed, '/', ...(state.closedRuns || [])].join('|');
    if (!graph || graphFor !== key) { graph = net(new Set(state.closed), new Set(state.closedRuns || [])); graphFor = key; }
    const g = graph, spreads = riders.map(r => g.spread(r.p));
    const places = g.stations.map(s => ({id: s.id, p: s.p, name: `the ${s.end} of the ${s.lift.name} ${s.lift.kind.toLowerCase()}`, stays: -1, extra: 0}));
    riders.forEach((r, k) => { // or everyone comes to one rider, if that rider is on a run
      const near = g.around(r.p, 120).sort((a, b) => a[1] - b[1])[0];
      if (near) places.push({id: near[0], p: g.nodes[near[0]].p, name: k ? `where ${r.name} is` : 'where you are', stays: k, extra: 180});
    });
    let best = null;
    for (const place of places) {
      const times = spreads.map((s, k) => place.stays === k ? 0 : s.time[place.id]);
      if (times.some(t => !Number.isFinite(t))) continue;
      const score = Math.max(...times) + place.extra + times.reduce((a, b) => a + b, 0) / 1000;
      if (!best || score < best.score) best = {place, times, score};
    }
    if (!best) return null;
    return {name: best.place.name, p: best.place.p, secs: Math.max(...best.times),
            riders: riders.map((r, k) => ({name: r.name, secs: best.times[k], ...(best.place.stays === k ? {steps: [], legs: []} : g.path(spreads[k], best.place.id))}))};
  }

  // ---- talking to the site ----------------------------------------------------
  function use(next) {
    const mark = s => JSON.stringify([s.closed || [], s.closedRuns || [], s.reports || {}]), before = mark(state);
    state = next;
    if (mark(state) !== before) { setClosed(state.closed || [], state.closedRuns || [], state); if (way) showWay(way.to, false); }
    draw(); pins(); heard.forEach(fn => fn(state));
    if (shown && state.pings && !state.pings.some(p => `p${p.id}` === shown) && !way) { shown = ''; }
  }
  async function send(what, body) {
    trouble = '';
    try {
      const r = await fetch(cfg.crew.do.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body || {})});
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.error || 'That did not work. Try again.');
      use(data); return true;
    } catch (error) { trouble = error.message || 'That did not work. Try again.'; draw(true); return false; }
  }
  async function refresh() {
    try { const r = await fetch(cfg.crew.state, {credentials: 'same-origin'}); if (r.ok) use(await r.json()); } catch { /* offline for a moment */ }
  }
  const mins = secs => `about ${Math.max(1, Math.round(secs / 60))} min`;
  const where = (lon, lat) => describe(lon, lat, 'me').text.replace(/^You are /, '');
  const mine = () => (state.pings || []).find(p => p.mine);

  // ---- the crew box above the map ---------------------------------------------
  function draw(force) {
    if (!box || box.hidden) return;
    if (!force && box.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return; // do not wipe what is being typed
    const oops = trouble ? `<p class="map-crew-error" role="alert">${esc(trouble)}</p>` : '';
    if (!state.me) {
      const lead = `Ping where you are so the crew can find you, and see who else is out. A ping lasts 30 minutes, then it is gone. Only signed-in members can see pings.`;
      const out = state.out ? ` <strong>${state.out} ${state.out === 1 ? 'rider is' : 'riders are'} out now.</strong>` : '';
      if (cfg.crew.google) { box.innerHTML = `<h2>Crew pings</h2><div data-signin></div>${oops}`; signIn(box.querySelector('[data-signin]'), ''); box.querySelector('.map-signin p').innerHTML = lead + out; return; }
      box.innerHTML = `<h2>Crew pings</h2><p>${lead}${out}</p>
       <form id="crew-join"><label>Your rider name<input name="name" required minlength="2" maxlength="24" autocomplete="nickname"></label><label>Your email<input name="email" type="email" required maxlength="120" autocomplete="email" inputmode="email"></label>${state.needsCode ? '<label>Crew code<input name="code" required maxlength="40" autocomplete="off"></label>' : ''}<button class="exp-button">Join the crew map</button></form>${oops}`;
      box.querySelector('form').addEventListener('submit', e => { e.preventDefault(); const f = new FormData(e.target); send('join', {name: f.get('name'), email: f.get('email'), code: f.get('code') || ''}); });
      return;
    }
    const ping = mine(), others = (state.pings || []).filter(p => !p.mine), party = state.party || [];
    const news = (state.me.google || state.me.email) && state.me.news === null ? '<p class="map-crew-ask">Want crew news by email? Meetups, nights out, new spots. <button type="button" class="exp-button" data-news="yes">Yes</button> <button type="button" class="exp-button exp-button-quiet" data-news="no">No thanks</button></p>' : '';
    box.innerHTML = `<h2>Crew pings</h2><p class="map-crew-me">You are on the crew map as <strong>${esc(state.me.name)}</strong>. <button type="button" class="map-link" data-rename>Change name</button>${state.me.google ? ' <button type="button" class="map-link" data-out>Sign out</button>' : ''}</p>
     ${state.whatsapp ? `<p class="map-crew-chat">The crew chat is on WhatsApp. <a class="exp-button exp-button-quiet" href="${esc(state.whatsapp)}" target="_blank" rel="noopener">Join the WhatsApp</a></p>` : ''}
     <form id="crew-name" hidden><label>Your rider name<input name="name" required minlength="2" maxlength="24" value="${esc(state.me.name)}" autocomplete="nickname"></label><button class="exp-button">Save name</button></form>${news}${oops}
     ${(state.asks || []).map(a => `<p class="map-crew-ask"><strong>${esc(a.name)}</strong> wants to link up. <button type="button" class="exp-button" data-yes="${a.id}">Link up</button> <button type="button" class="exp-button exp-button-quiet" data-no="${a.id}">Not now</button></p>`).join('')}
     ${party.length ? `<p class="map-crew-party">Your party: <strong>${party.map(m => esc(m.name)).join(', ')}</strong>. <button type="button" class="exp-button" data-meet>Best place to meet</button> <button type="button" class="exp-button exp-button-quiet" data-leave>Leave the party</button></p>` : ''}
     ${ping ? `<p class="map-crew-live">Your ping is live for ${ping.left} more ${ping.left === 1 ? 'minute' : 'minutes'}: ${esc(KIND[ping.kind])}. <button type="button" class="exp-button exp-button-quiet" data-stop>Stop my ping</button></p>` : ''}
     <form id="crew-ping"><fieldset><legend>${ping ? 'Send a new ping' : 'Send a ping'}</legend>
      <label class="map-crew-pick"><input type="radio" name="kind" value="riders" checked> Looking for riders</label><label class="map-crew-pick"><input type="radio" name="kind" value="here"> Just saying where I am</label>
      <label>Note (optional)<input name="note" maxlength="60" placeholder="Doing laps on Run 5"></label>
      <button type="button" class="exp-button" data-ping="gps">Ping where I am</button> <button type="button" class="exp-button exp-button-quiet" data-ping="tap">Ping a place I tap</button></fieldset></form>
     ${others.length ? `<h3>Out now</h3><ul class="map-crew-out">${others.map(p => `<li><button type="button" data-open="${p.id}"><strong>${esc(p.name)}</strong> · ${esc(KIND[p.kind])}${p.mate ? ' · in your party' : ''} · ${p.left} min left</button></li>`).join('')}</ul>` : '<p class="map-crew-none">Nobody else has a ping out right now.</p>'}`;
    box.querySelectorAll('[data-news]').forEach(b => b.addEventListener('click', () => send('news', {yes: b.dataset.news === 'yes'})));
    box.querySelector('[data-rename]')?.addEventListener('click', () => { const f = box.querySelector('#crew-name'); f.hidden = !f.hidden; if (!f.hidden) f.name.focus(); });
    box.querySelector('#crew-name')?.addEventListener('submit', e => { e.preventDefault(); send('name', {name: new FormData(e.target).get('name')}).then(ok => { if (ok) draw(true); }); });
    box.querySelector('[data-out]')?.addEventListener('click', () => { window.google?.accounts.id.disableAutoSelect(); send('out'); });
    box.querySelectorAll('[data-yes]').forEach(b => b.addEventListener('click', () => send('answer', {ask: Number(b.dataset.yes), yes: true})));
    box.querySelectorAll('[data-no]').forEach(b => b.addEventListener('click', () => send('answer', {ask: Number(b.dataset.no), yes: false})));
    box.querySelector('[data-stop]')?.addEventListener('click', () => send('stop'));
    box.querySelector('[data-leave]')?.addEventListener('click', () => { way = null; view()?.route(null); send('leave'); });
    box.querySelector('[data-meet]')?.addEventListener('click', () => showWay(null));
    box.querySelectorAll('[data-open]').forEach(b => b.addEventListener('click', () => { openPing(Number(b.dataset.open)); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); }));
    box.querySelectorAll('[data-ping]').forEach(b => b.addEventListener('click', () => {
      const f = new FormData(box.querySelector('#crew-ping')), body = {kind: f.get('kind'), note: f.get('note') || ''};
      const go = (lon, lat) => { if (!inBox(lon, lat)) { trouble = 'You are not on the mountain right now. Use "Ping a place I tap" instead.'; return draw(true); } send('ping', {...body, lat, lon}).then(ok => { if (ok) { tell(`Your ping is out: ${where(lon, lat)} It lasts 30 minutes.`); view()?.look(lon, lat); } }); };
      if (b.dataset.ping === 'tap') { if (!view()) { trouble = 'The 3D map is not running on this device, so use "Ping where I am".'; return draw(true); } tell('Tap the place on the map for your ping.'); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'}); return view().tapOnce(go); }
      if (dots.me) return go(dots.me.lon, dots.me.lat);
      if (!navigator.geolocation) { trouble = 'This phone or browser cannot share its location. Use "Ping a place I tap" instead.'; return draw(true); }
      tell('Finding you…');
      navigator.geolocation.getCurrentPosition(pos => go(pos.coords.longitude, pos.coords.latitude), () => { trouble = 'Could not get your location. Use "Ping a place I tap" instead.'; draw(true); }, {enableHighAccuracy: true, timeout: 15000});
    }));
  }
  const tell = text => { status.hidden = false; status.textContent = text; say(text); };

  // ---- pings as pins on the map --------------------------------------------------
  function pins() {
    const v = view(); if (!v) return;
    const list = (state.pings || []).map(p => ({id: `p${p.id}`, lon: p.lon, lat: p.lat, cls: `map-ping-${p.mine ? 'mine' : p.kind}`, text: p.mine ? 'Your ping' : p.kind === 'riders' ? `${p.name} · looking for riders` : p.name,
      label: `${p.mine ? 'Your ping' : `Ping from ${p.name}`}: ${KIND[p.kind]}`, click: () => openPing(p.id)}));
    const pinged = new Set((state.pings || []).filter(p => p.mate).map(p => p.rider));
    for (const m of state.party || []) if (m.lat !== null && !pinged.has(m.id)) list.push({id: `m${m.id}`, lon: m.lon, lat: m.lat, cls: 'map-ping-mate', text: `${m.name} · ${m.ago <= 1 ? 'now' : `${m.ago} min ago`}`, click: () => showWay({name: m.name, lon: m.lon, lat: m.lat})});
    for (const fn of more) list.push(...fn());
    if (way?.found) list.push({id: 'meet', lon: way.found.p[0], lat: way.found.p[1], cls: 'map-ping-meet', text: 'Meet here', click: () => panel.scrollIntoView({behavior: 'smooth', block: 'nearest'})});
    v.marks(list);
  }
  function openPing(id) {
    const p = (state.pings || []).find(x => x.id === id); if (!p) return;
    shown = `p${id}`; panel.hidden = false;
    const about = `${esc(KIND[p.kind])}.${p.note ? ` “${esc(p.note)}”` : ''} ${esc(where(p.lon, p.lat))} The ping fades in ${p.left} ${p.left === 1 ? 'minute' : 'minutes'}.`;
    let act = '';
    if (p.mine) act = '<button type="button" class="exp-button exp-button-quiet" data-act="stop">Stop my ping</button>';
    else {
      act = `<button type="button" class="exp-button" data-act="way">Show me the way to ${esc(p.name)}</button> `;
      act += p.mate ? '<span class="map-crew-linked">You two are linked up.</span>' : p.asked === 'asked' ? `<span class="map-crew-linked">Asked. Waiting for ${esc(p.name)} to say yes.</span>` : p.asked === 'no' ? `<span class="map-crew-linked">${esc(p.name)} said not now.</span>`
        : `<button type="button" class="exp-button exp-button-quiet" data-act="link">Link up with ${esc(p.name)}</button>`;
    }
    panel.innerHTML = `<p class="map-run-tag map-ping-tag">Ping</p><h2>${p.mine ? 'Your ping' : esc(p.name)}</h2><p class="map-spot-holder">${about}</p><p class="map-crew-acts">${act}</p>${p.mine || p.mate ? '' : '<p class="map-crew-small">Link up is like a friend request. If they say yes you are a party: you see each other on the map and can find the best place to meet.</p>'}`;
    panel.querySelector('[data-act=stop]')?.addEventListener('click', () => send('stop').then(() => { panel.hidden = true; }));
    panel.querySelector('[data-act=link]')?.addEventListener('click', () => send('link', {ping: p.id}).then(() => openPing(p.id)));
    panel.querySelector('[data-act=way]')?.addEventListener('click', () => showWay({name: p.name, lon: p.lon, lat: p.lat}));
    say(`${p.mine ? 'Your ping' : p.name}: ${KIND[p.kind]}.`);
    view()?.look(p.lon, p.lat);
  }

  // ---- the way to meet -------------------------------------------------------------
  // to = one rider {name, lon, lat}, or null for the whole party.
  function showWay(to, ask = true) {
    const me = dots.me && inBox(dots.me.lon, dots.me.lat) ? dots.me : mine() || way?.me;
    if (!me) {
      if (!ask || !view()) return tell('Tap "Where am I?" first, so the map knows where you are starting from.');
      tell('Tap where you are on the map, and the way will be worked out from there.'); stage.scrollIntoView({behavior: 'smooth', block: 'nearest'});
      return view().tapOnce((lon, lat) => { way = {to, me: {lon, lat}}; view().dot('me', lon, lat, true, false); showWay(to, false); });
    }
    const others = to ? [to] : (state.party || []).filter(m => m.lat !== null).map(m => { const p = (state.pings || []).find(x => x.mate && x.rider === m.id); return p ? {name: m.name, lon: p.lon, lat: p.lat} : m; });
    if (!others.length) return tell('Nobody in your party has shared where they are yet. Ask them to send a ping.');
    const found = meet([{name: 'You', p: [me.lon, me.lat]}, ...others.map(o => ({name: o.name, p: [o.lon, o.lat]}))]);
    way = {to, me: {lon: me.lon, lat: me.lat}, found};
    panel.hidden = false; shown = 'way';
    const shut = state.closed?.length ? `<p class="map-crew-small">Left out because they are closed right now: ${state.closed.map(esc).join(', ')}.</p>` : '';
    if (!found) {
      panel.innerHTML = `<p class="map-run-tag map-way-tag">Meet up</p><h2>No way found</h2><p class="map-spot-holder">With the lifts that are open right now, the map cannot find a way for everyone to reach the same place.</p>${shut}`;
      view()?.route(null); pins(); return tell('No way found with the lifts that are open right now.');
    }
    const at = new Date(Date.now() + found.secs * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
    const names = others.map(o => o.name).join(' and ');
    panel.innerHTML = `<p class="map-run-tag map-way-tag">Meet up</p><h2>Meet ${esc(names)} at ${esc(found.name)}</h2>
     <p class="map-spot-holder">If you all set off now you could be together in ${mins(found.secs)}, around <strong>${at}</strong>.</p>
     ${found.riders.map((r, k) => `<h3>${k ? esc(r.name) : 'Your way'} · ${r.steps.length ? mins(r.secs) : 'stays put'}</h3>${r.steps.length ? `<ol class="map-way">${r.steps.map(s => `<li>${esc(s)}</li>`).join('')}<li>Meet at ${esc(found.name)}</li></ol>` : `<p class="map-crew-small">${k ? `${esc(r.name)} waits` : 'You wait'} there.</p>`}`).join('')}
     <p class="map-crew-small">Times are rough guesses: steady riding and about 4 minutes of queue at each lift. Runs the resort marks closed are left out where there is another way. Follow the resort's signs.</p>${shut}
     <p class="map-crew-acts"><button type="button" class="exp-button exp-button-quiet" data-act="clear">Clear the route</button></p>`;
    panel.querySelector('[data-act=clear]').addEventListener('click', () => { way = null; view()?.route(null); pins(); panel.hidden = true; say(''); });
    view()?.route(found.riders[0].legs.length ? found.riders[0].legs : found.riders.flatMap(r => r.legs));
    pins(); tell(`Meet at ${found.name}, ${mins(found.secs)} from now. Your way is the gold line on the map, and the steps are under it.`);
  }

  // ---- start ---------------------------------------------------------------------------
  openBtn?.addEventListener('click', () => { box.hidden = !box.hidden; openBtn.setAttribute('aria-expanded', String(!box.hidden)); if (!box.hidden) { draw(true); refresh(); } });
  if (new URLSearchParams(location.search).has('crew')) { box.hidden = false; openBtn?.setAttribute('aria-expanded', 'true'); }
  refresh();
  setInterval(() => {
    if (document.hidden) return;
    if (state.me || !box.hidden) refresh();
    const me = dots.me;
    if (state.me && me && inBox(me.lon, me.lat) && (state.me.party || mine()) && Date.now() - sentHere > 45000) { sentHere = Date.now(); send('here', {lat: me.lat, lon: me.lon}); }
  }, 20000);
  setInterval(() => { if (!document.hidden && !state.me && box.hidden) refresh(); }, 300000); // closed lifts, for everyone

  return {meet, refresh, openPing, showWay, signIn, pins, use, tell, token, on: fn => heard.push(fn), marks: fn => more.push(fn), get state() { return state; }, get way() { return way?.found || null; }};
}
