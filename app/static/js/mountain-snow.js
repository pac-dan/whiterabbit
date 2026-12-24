// Conditions on the mountain map: the chip on the map, and the box it opens under the map.
// It starts before the 3D map and before any sign-in. Every word a rider reads comes from the server (cfg.conditions).

export function start({cfg, $}) {
  const c = cfg.conditions, words = c.words, chip = $('map-snow-open'), box = $('map-snow');
  const esc = t => String(t).replace(/[&<>"']/g, ch => `&#${ch.charCodeAt(0)};`);
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clock = () => Date.now() / 1000;
  let data = c.now, skew = data.now - clock(), offline = false, api = null;
  const now = () => clock() + skew;   // the server's clock, so a wrong phone clock does not matter
  // How old a thing is: "just now", "12 min ago", and from an hour on the clock time the server gave.
  const age = (at, late) => { const n = Math.floor((now() - at) / 60); return n < 1 ? words.just_now : n < 60 ? words.min_ago.replace('{n}', n) : late; };

  // The chip: a rider's word with its age while it is fresh, then back to what the forecast or the lifts say.
  function paint() {
    const k = data.chip, said = Boolean(k.said && !(k.until && now() >= k.until)), text = said || !k.said ? k.text : data.calm;
    chip.firstElementChild.textContent = text;
    chip.lastElementChild.textContent = said ? ` · ${age(k.at, data.said.find(r => r.at === k.at)?.clock || k.when)}` : '';
    chip.classList.toggle('is-said', said); chip.hidden = !text;
    draw();
  }
  function draw() {
    if (box.hidden) return;
    box.innerHTML = `<h2 class="map-snow-line">${esc(data.line)}</h2>${[...data.hints, data.shut].filter(Boolean).map(t => `<p>${esc(t)}</p>`).join('')}`;
  }
  async function load() {
    try {
      const r = await fetch(c.url, {credentials: 'same-origin'}); if (!r.ok) throw r.status;
      data = await r.json(); skew = data.now - clock(); offline = false;
    } catch { offline = true; }   // what is on screen stays
    paint();
  }
  function open(yes = true) {
    box.hidden = !yes; chip.setAttribute('aria-expanded', String(yes)); if (!yes) return;
    draw(); load();
    // Once the map is up it brings the page to an opened box itself. Before that, this does.
    if (!window.__map?.ready) box.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
  }
  chip.addEventListener('click', () => open(box.hidden));

  paint(); load(); setInterval(paint, 60000);
  return {join(a) { api = a; }, load, open, get data() { return data; }};
}
