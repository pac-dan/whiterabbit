// Conditions on the mountain map: the chip on the map, and the box it opens under the map.
// It starts before the 3D map and before any sign-in. Every word a rider reads comes from the server (cfg.conditions).

export function start({cfg, $}) {
  const c = cfg.conditions, words = c.words, chip = $('map-snow-open'), box = $('map-snow');
  const esc = t => String(t).replace(/[&<>"']/g, ch => `&#${ch.charCodeAt(0)};`);
  const token = document.querySelector('meta[name=csrf-token]')?.content || '';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clock = () => Date.now() / 1000;
  let data = c.now, skew = data.now - clock(), offline = false, api = null;
  let view = 'list', form = {}, msg = '', day = 0, old = false, lapsed = false, busy = false;
  const now = () => clock() + skew;   // the server's clock, so a wrong phone clock does not matter
  // How old a thing is: "just now", "12 min ago", and from an hour on the clock time the server gave.
  const age = (at, late) => { const n = Math.floor((now() - at) / 60); return n < 1 ? words.just_now : n < 60 ? words.min_ago.replace('{n}', n) : late; };
  const me = () => !lapsed && (api ? api.crew.state.me : cfg.crew?.me);   // the rider signed in here, if any
  const dot = '&nbsp;· ';   // between the parts of a line: a line never starts with the dot
  const typing = () => box.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName);

  async function post(what, body) {
    if (busy) return null; busy = true;
    try {
      const r = await fetch(c.do.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body || {})});
      const got = await r.json().catch(() => ({}));
      return r.ok ? got : {error: got.error || words.oops, join: got.join === true};
    } catch { return {error: words.no_signal}; } finally { busy = false; }
  }

  // The chip: a rider's word with its age while it is fresh, then back to what the forecast or the lifts say.
  function paint(force) {
    const k = data.chip, said = Boolean(k.said && !(k.until && now() >= k.until)), text = said || !k.said ? k.text : data.calm;
    chip.firstElementChild.textContent = text;
    chip.lastElementChild.textContent = said ? ` · ${age(k.at, data.said.find(r => r.at === k.at)?.clock || k.when)}` : '';
    chip.classList.toggle('is-said', said); chip.hidden = !text;
    draw(force);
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
  function draw(force) {
    if (box.hidden || (!force && typing())) return;
    // The report form. So far only the way back; the taps, the line and Send come with the form itself.
    if (view === 'form') { box.innerHTML = `<button type="button" class="map-link" data-snow-back>${esc(words.back)}</button>${form.changed ? `<p>${esc(words.now_q)}</p>` : ''}`; return; }
    const t = now(), fresh = data.said.filter(r => r.stale > t), stale = data.said.filter(r => r.stale <= t);
    const read = data.read && data.days.length ? Math.floor((t - data.read.at) / 60) : -1;   // minutes since the forecast was read
    const foot = read < 0 || read >= 1440 ? words.no_forecast : read < 60 ? words.read_min.replace('{n}', Math.max(1, read)) : read < 120 ? words.read_hour : words.read_old.replace('{n}', Math.floor(read / 60));
    const kept = box.querySelector('[data-signin]'), press = () => [...box.querySelectorAll('button,a')], held = document.activeElement, at = press().indexOf(held);
    box.innerHTML = `${offline ? `<p class="map-crew-small map-snow-off" role="status">${esc(words.offline.replace('{t}', data.clock))}</p>` : ''}
     <h2 class="map-snow-line">${esc(data.line)}</h2>
     ${data.hints.length || data.shut ? `<ul class="map-snow-hints">${[...data.hints, data.shut].filter(Boolean).map(text => `<li>${esc(text)}</li>`).join('')}</ul>` : ''}
     <p class="map-report-msg" role="status">${esc(msg)}</p>
     ${fresh.length ? `<ul class="map-snow-said">${fresh.map(r => row(r)).join('')}</ul>` : ''}
     ${data.said.length || [words.none, words.none_late].includes(data.line) ? '' : `<p class="map-crew-none map-snow-none">${esc(data.tomorrow ? words.none_late : words.none)}</p>`}
     ${stale.length ? `<button type="button" class="map-tag-add" data-snow-old aria-expanded="${old}">${esc(words.earlier)}</button>${old ? `<ul class="map-snow-said map-snow-old">${stale.map(r => row(r, true)).join('')}</ul>` : ''}` : ''}
     ${me() ? `<p class="map-snow-say"><button class="exp-button" data-snow-say>${esc(words.say)}</button></p>` : '<div class="map-snow-say" data-signin></div>'}
     ${data.days.length ? `<ul class="map-crew-out map-snow-days${data.tomorrow ? ' is-late' : ''}">${data.days.map((d, i) => `<li><button type="button" data-snow-day="${i}" aria-expanded="${i === day}"><strong>${esc(d.name)}</strong><span>${esc(d.sum).replaceAll(' · ', dot)}</span></button>
       ${i === day ? `<div class="map-snow-now">${d.rows.map(h => `<div><span>${esc(h.label)}</span><strong>${esc(h.temp)}</strong><p>${esc(h.words)}</p></div>`).join('')}</div>` : ''}</li>`).join('')}</ul>` : ''}
     <p class="map-crew-small map-snow-foot">${esc(foot)} ${esc(words.foot)}<br><a href="${esc(words.credit_url)}" rel="noopener">${esc(words.credit)}</a></p>`;
    // A visitor gets the sign-in block where the button would be. One that is already drawn is kept, so a redraw does not ask Google again.
    const slot = box.querySelector('[data-signin]');
    if (slot && kept?.firstChild) slot.replaceWith(kept); else if (slot && api) api.crew.signIn(slot, words.signin);
    // A redraw (a tap, or the minute going by) leaves the focus on the button that had it, when that button is still there.
    const again = press()[at]; if (again && again.textContent === held.textContent) again.focus({preventScroll: true});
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
  function use(got, force) { data = got; skew = data.now - clock(); offline = false; paint(force); }
  async function load() {
    try {
      const r = await fetch(c.url, {credentials: 'same-origin'}); if (!r.ok) throw r.status;
      use(await r.json());
    } catch { offline = true; paint(); }   // what is on screen stays
  }
  function open(yes = true) {
    box.hidden = !yes; chip.setAttribute('aria-expanded', String(yes)); if (!yes) return;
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
    else if ('snowSay' in d || 'snowChanged' in d) { form = {place: d.snowChanged || '', changed: 'snowChanged' in d}; view = 'form'; msg = ''; draw(true); box.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'}); }
    else if ('snowBack' in d) { view = 'list'; draw(true); }
  });

  paint(); load(); setInterval(paint, 60000);
  return {
    // The crew part arrives later: it brings the sign-in block, and says when a rider signs in or out and when a lift changes.
    join(a) {
      api = a; let was = Boolean(a.crew.state.me), shut = null;
      a.crew.on(state => { const signed = Boolean(state.me), closed = JSON.stringify(state.closed || []); lapsed = false; if (signed !== was || closed !== shut) { was = signed; shut = closed; load(); } });
      draw();
    },
    load, open, get data() { return data; }};
}
