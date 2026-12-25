// Conditions on the mountain map: the chip on the map, and the box it opens under the map.
// It starts before the 3D map and before any sign-in. Every word a rider reads comes from the server (cfg.conditions).

export function start({cfg, $}) {
  const c = cfg.conditions, words = c.words, chip = $('map-snow-open'), box = $('map-snow'), status = $('map-where');
  const esc = t => String(t).replace(/[&<>"']/g, ch => `&#${ch.charCodeAt(0)};`);
  const token = document.querySelector('meta[name=csrf-token]')?.content || '';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const short = matchMedia('(max-width:900px) and (max-height:672px)');   // a short phone, where the status line is held to two or three lines (mountain-map.css)
  const clock = () => Date.now() / 1000;
  const BASE = [23.477267, 41.827020];   // the bottom of the gondola
  let data = c.now, skew = data.now - clock(), offline = false, api = null, last = 0;
  let view = 'list', form = {}, msg = '', day = 0, old = false, lapsed = false, busy = false, asking = false, asked = '', seq = 0;
  const now = () => clock() + skew;   // the server's clock, so a wrong phone clock does not matter
  // How old a thing is: "just now", "12 min ago", and from an hour on the clock time the server gave.
  const age = (at, late) => { const n = Math.floor((now() - at) / 60); return n < 1 ? words.just_now : n < 60 ? words.min_ago.replace('{n}', n) : late; };
  const me = () => !lapsed && (api ? api.crew.state.me : cfg.crew?.me);   // the rider signed in here, if any
  const dot = '&nbsp;· ';   // between the parts of a line: a line never starts with the dot
  const typing = () => box.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName);

  async function post(what, body) {
    if (busy) return null; busy = true; box.setAttribute('aria-busy', 'true');
    try {
      const r = await fetch(c.do.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body || {}), signal: AbortSignal.timeout?.(15000)});
      const got = await r.json().catch(() => ({}));
      return r.ok ? got : {error: got.error || words.oops, join: got.join === true};
    } catch { return {error: words.no_signal}; } finally { busy = false; box.removeAttribute('aria-busy'); }
  }

  // The chip: a rider's word with its age while it is fresh, then back to what the forecast or the lifts say.
  function paint(force) {
    const k = data.chip, said = Boolean(k.said && !(k.until && now() >= k.until)), text = said || !k.said ? k.text : data.calm;
    chip.firstElementChild.textContent = text;
    chip.lastElementChild.textContent = said ? ` · ${age(k.at, data.said.find(r => r.at === k.at)?.clock || k.when)}` : '';
    chip.classList.toggle('is-said', said); chip.hidden = !text && box.hidden;
    draw(force); ask();
  }

  // One rider's report: who, where and how long ago, what they tapped, their own line, then what this viewer can do with it.
  // A report from the gondola queue leaves the place out: its sentence says it. One that has gone stale keeps only the text buttons.
  function row(r, stale) {
    const member = Boolean(me());
    const acts = [r.mine && ['off', words.down], member && !r.mine && !r.crew && ['flag', words.flag], cfg.staff && ['pull', words.pull]].filter(Boolean);
    return `<li${r.crew ? ' class="map-crew-ask"' : ''}><p><strong>${esc(r.who)}</strong>${r.crew ? ` <span class="map-meet-crew">${esc(words.crew)}</span>` : ''}${r.place === 'base' ? '' : `${dot}${esc(r.where)}`}${dot}${esc(age(r.at, r.clock))}</p>
     <p>${esc(r.words)}</p>${r.note ? `<p>"${esc(r.note)}"</p>` : ''}
     ${member && !r.mine && !stale ? `<div class="map-snow-pick"><button type="button" data-do="same" data-id="${esc(r.id)}" aria-pressed="${r.backed === true}">${esc(words.still)}</button><button type="button" data-snow-changed="${esc(r.place)}">${esc(words.changed)}</button></div>` : ''}
     ${acts.length ? `<div class="map-snow-flag">${acts.map(([what, text]) => `<button type="button" class="map-link" data-do="${what}" data-id="${esc(r.id)}">${esc(text)}</button>`).join('')}</div>` : ''}</li>`;
  }
  // The place the rider's own dot is in: the bottom of the gondola, or else by how high it is. Down in town it is left for them to say.
  function spot() {
    const d = api?.dots.me; if (!d || !api.inBox(d.lon, d.lat)) return '';
    if (api.metres([d.lon, d.lat], BASE) <= 200) return 'base';
    const high = api.heightM(d.lon, d.lat);
    return high < 1050 ? '' : high < 1550 ? 'low' : high < 2200 ? 'mid' : 'top';
  }
  // The report form: where, a row of taps for each thing, Send, then the opener for one typed line.
  // What is pressed and what is typed live in form, so any redraw keeps them. From the gondola queue only the queue is asked.
  function sheet() {
    const taps = (key, label, options) => `<div class="map-snow-pick" role="group" aria-label="${esc(label)}"><span aria-hidden="true">${esc(label)}</span>${options.map(([value, text]) => `<button type="button" data-snow-pick="${key}" data-value="${esc(value)}" aria-pressed="${form[key] === value}">${esc(text)}</button>`).join('')}</div>`;
    return `<div class="map-snow-form"><button type="button" class="map-link" data-snow-back>${esc(words.back)}</button>
     ${form.changed ? `<p>${esc(words.now_q)}</p>` : ''}
     ${taps('place', words.where, c.form.places)}
     ${form.dot && form.dot === form.place ? `<p class="map-crew-small">${esc(words.dot)}</p>` : ''}
     ${c.form.rows.filter(r => form.place !== 'base' || r.key === 'queue').map(r => taps(r.key, r.label, r.options)).join('')}
     ${me() ? `<p class="map-snow-say"><button class="exp-button" data-snow-send>${esc(words.send)}</button></p>` : '<div class="map-snow-say" data-signin></div>'}
     <p class="map-report-msg" role="status">${esc(msg)}</p>
     ${form.line ? `<input data-snow-note maxlength="${esc(c.form.note.max)}" placeholder="${esc(c.form.note.hint)}" aria-label="${esc(words.add_line)}" value="${esc(form.note || '')}" autocomplete="off" enterkeyhint="send">` : `<button type="button" class="map-tag-add" data-snow-line>${esc(words.add_line)}</button>`}</div>`;
  }
  function draw(force) {
    if (box.hidden || (!force && typing())) return;
    const t = now(), fresh = data.said.filter(r => r.stale > t), stale = data.said.filter(r => r.stale <= t);
    const read = data.read && data.days.length ? Math.floor((t - data.read.at) / 60) : -1;   // minutes since the forecast was read
    const foot = read < 0 || read >= 1440 ? words.no_forecast : read < 60 ? words.read_min.replace('{n}', Math.max(1, read)) : read < 120 ? words.read_hour : words.read_old.replace('{n}', Math.floor(read / 60));
    const kept = box.querySelector('[data-signin]'), press = () => [...box.querySelectorAll('button,a,input')], held = document.activeElement, at = press().indexOf(held);
    box.innerHTML = view === 'form' ? sheet() : `${offline ? `<p class="map-crew-small map-snow-off" role="status">${esc(words.offline.replace('{t}', data.clock))}</p>` : ''}
     <h2 class="map-snow-line">${esc(data.line)}</h2>
     ${data.hints.length || data.shut ? `<ul class="map-snow-hints">${[...data.hints, data.shut].filter(Boolean).map(text => `<li>${esc(text)}</li>`).join('')}</ul>` : ''}
     <p class="map-report-msg" role="status">${esc(msg)}</p>
     ${fresh.length ? `<ul class="map-snow-said">${fresh.map(r => row(r)).join('')}</ul>` : ''}
     ${data.said.length || [words.none, words.none_late].includes(data.line) ? '' : `<p class="map-crew-none map-snow-none">${esc(data.tomorrow ? words.none_late : words.none)}</p>`}
     ${stale.length ? `<button type="button" class="map-tag-add" data-snow-old aria-expanded="${old}">${esc(words.earlier)}</button>${old ? `<ul class="map-snow-said map-snow-old">${stale.map(r => row(r, true)).join('')}</ul>` : ''}` : ''}
     ${me() ? `<p class="map-snow-say"><button class="exp-button" data-snow-say>${esc(words.say)}</button></p>` : '<div class="map-snow-say" data-signin></div>'}
     ${data.days.length ? `<ul class="map-crew-out map-snow-days${data.tomorrow ? ' is-late' : ''}">${data.days.map((d, i) => `<li><button type="button" data-snow-day="${i}" aria-expanded="${i === day}"><strong>${esc(d.name)}</strong><span>${d.sum.split(' · ').map(part => esc(part).replaceAll(' ', '&nbsp;')).join(dot)}</span></button>
       ${i === day ? `<div class="map-snow-now">${d.rows.map(h => `<div><span>${esc(h.label)}</span><strong>${esc(h.temp)}</strong><p>${esc(h.words)}</p></div>`).join('')}</div>` : ''}</li>`).join('')}</ul>` : ''}
     <p class="map-crew-small map-snow-foot">${esc(foot)} ${esc(foot === words.no_forecast ? words.foot_bare : words.foot)}<br><a href="${esc(words.credit_url)}" rel="noopener">${esc(words.credit)}</a></p>`;
    // A visitor gets the sign-in block where the button would be. One that is already drawn is kept, so a redraw does not ask Google again.
    const slot = box.querySelector('[data-signin]');
    if (slot && kept?.firstChild && !kept.querySelector('.map-crew-error')) slot.replaceWith(kept); else if (slot && api) api.crew.signIn(slot, words.signin);
    // A redraw (a tap, or the minute going by) leaves the focus on the button that had it, when that button is still there.
    const again = press()[at]; if (again && again.textContent === held.textContent) { again.focus({preventScroll: true}); again.setSelectionRange?.(99, 99); }   // in the typed line, the end of it
  }
  // Still true, take it down, flag it, pull it. The answer is the whole fresh state, with a line to show.
  async function act(what, id) {
    if ((what === 'flag' && !confirm(words.flag_sure)) || (what === 'pull' && !confirm(words.pull_sure))) return;
    const got = await post(what, {report: id}); if (!got) return;
    msg = got.error || got.message || '';
    if (!got.error) return use(got, true);
    if (got.join) lapsed = true;   // the server says nobody is signed in: the sign-in block takes the button's place
    draw(true); if (!got.join) load();
  }
  // Open the form. From "Say how it is" and from the ask the place is the one the rider's dot is in; after "It has changed" it is that report's.
  function write(place) {
    const at = place || spot();
    form = {place: at, dot: place ? '' : at, changed: Boolean(place)}; view = 'form'; msg = '';
    if (box.hidden) open(); else draw(true);
    box.querySelector('button')?.focus({preventScroll: true});
    box.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
  }
  // Send it. A refusal says why and leaves the form as it was; a sent report goes back to the list, where it now shows.
  async function send() {
    const got = await post('post', {place: form.place || '', ...Object.fromEntries(c.form.rows.map(r => [r.key, ((form.place !== 'base' || r.key === 'queue') && form[r.key]) || ''])), note: (form.line && form.note) || ''});
    if (!got) return;
    if (got.error) { msg = got.error; if (got.join) lapsed = true; draw(true); return box.querySelector('.map-report-msg').scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'nearest'}); }
    view = 'list'; form = {}; msg = got.message || ''; asking = false; use(got, true);
    box.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
  }
  // ---- the ask: one question a day, as a link in the status line, for a member who is up there and has said nothing today ----
  // The map rewrites the status line on every GPS fix, so the link is put back each time while the ask is up (join() watches for that).
  function ask() {
    if (!api) return;
    const link = status.querySelector('[data-snow-ask]'), d = api.dots.me;
    const up = (d && api.inBox(d.lon, d.lat) && api.heightM(d.lon, d.lat) >= 1050) || (api.crew.state.pings || []).some(p => p.mine);
    let seen = asked; try { seen = localStorage.getItem('mc-snow-asked') || asked; } catch { /* no storage: it asks once a visit */ }
    if (!(me() && data.open && up && !status.hidden && !data.said.some(r => r.mine) && (asking || seen !== data.date))) return link?.remove();
    if (link || /…\s*$/.test(status.textContent)) return;
    asking = true; asked = data.date; try { localStorage.setItem('mc-snow-asked', asked); } catch { /* as above */ }
    const a = document.createElement('a'); a.href = '#map-snow'; a.dataset.snowAsk = ''; a.textContent = words.ask;
    if (short.matches) status.prepend(a, ' '); else status.append(' ', a);   // first on a short phone, where the end of the line is cut
  }
  function use(got, force) { seq++; data = got; skew = data.now - clock(); offline = false; last = clock(); paint(force); }
  async function load() {
    const mine = seq;
    try {
      const r = await fetch(c.url, {credentials: 'same-origin'}); if (!r.ok) throw r.status;
      const got = await r.json(); if (seq === mine) use(got);   // a tap's answer that came in meanwhile is newer
    } catch { offline = true; paint(); }   // what is on screen stays
  }
  function open(yes = true) {
    box.hidden = !yes; chip.setAttribute('aria-expanded', String(yes)); if (!yes) { view = 'list'; return; }
    msg = ''; draw(true); load();
    // Once the map is up it brings the page to an opened box itself. Before that, this does.
    if (!window.__map?.ready) box.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
  }
  chip.addEventListener('click', () => open(box.hidden));
  // Every tap inside the box lands here.
  box.addEventListener('click', e => {
    const b = e.target.closest('button'), d = b?.dataset; if (!b) return;
    if (d.do) act(d.do, Number(d.id));
    else if ('snowDay' in d) { day = day === Number(d.snowDay) ? -1 : Number(d.snowDay); draw(true); }
    else if ('snowOld' in d) { old = !old; draw(true); }
    else if ('snowSay' in d || 'snowChanged' in d) write(d.snowChanged);
    else if ('snowBack' in d) { view = 'list'; msg = ''; draw(true); box.querySelector('[data-snow-say]')?.focus({preventScroll: true}); }
    else if ('snowPick' in d) { form[d.snowPick] = form[d.snowPick] === d.value ? '' : d.value; msg = ''; draw(true); }   // a second tap lets go
    else if ('snowLine' in d) { form.line = true; draw(true); box.querySelector('[data-snow-note]').focus(); }
    else if ('snowSend' in d) send();
  });
  box.addEventListener('input', e => { if ('snowNote' in e.target.dataset) form.note = e.target.value; });
  box.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing && 'snowNote' in e.target.dataset) send(); });

  // A fresh read at the start (this is what has the server read the forecast), on opening the box, every ten minutes
  // while the page is being looked at, and on coming back to it after that long. A shared /map?snow link opens the box at once.
  paint(); if (new URLSearchParams(location.search).has('snow')) open(); else load();
  setInterval(paint, 60000); setInterval(() => { if (!document.hidden) load(); }, 600000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && clock() - last >= 600) load(); });
  addEventListener('online', load);
  return {
    // The crew part arrives later: it brings the sign-in block, the rider's dot for the form and the ask, and says when a rider signs in or out and when a lift changes.
    join(a) {
      api = a; let was = Boolean(a.crew.state.me), shut = JSON.stringify(cfg.closed || []);
      a.crew.on(state => { const signed = Boolean(state.me), closed = JSON.stringify(state.closed || []); lapsed = false; if (signed !== was || closed !== shut) { was = signed; shut = closed; load(); } ask(); });
      new MutationObserver(ask).observe(status, {childList: true, attributes: true, attributeFilter: ['hidden']});
      // A tap on the ask ends it and opens the form. The status line's own tap, which puts the line away, leaves links alone.
      status.addEventListener('click', e => {
        if (!e.target.closest('[data-snow-ask]')) return;
        e.preventDefault(); asking = false; ask();
        if ($('map-stage').classList.contains('is-full')) $('map-full')?.click();
        write();
      });
      draw(); ask();
    },
    load, open, get data() { return data; }};
}
