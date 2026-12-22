// Forms that ask before they send (the admin pages use this).
document.querySelectorAll('form[data-confirm]').forEach(form => form.addEventListener('submit', event => {
  if (!window.confirm(form.dataset.confirm)) event.preventDefault();
}));

// The private pages (design sweep, 22 Dec 2026). Nothing here changes what a form sends.
// A sent form shows it is working, so nobody presses twice. The mark is dropped if the page is shown again (Back).
document.querySelectorAll('.pv-form').forEach(form => form.addEventListener('submit', event => {
  if (event.defaultPrevented) return;
  const button = form.querySelector('button[type=submit]');
  if (button) { button.classList.add('is-busy'); button.setAttribute('aria-busy', 'true'); }
}));
window.addEventListener('pageshow', () => document.querySelectorAll('.pv-form .is-busy').forEach(button => {
  button.classList.remove('is-busy'); button.removeAttribute('aria-busy');
}));

// A long page with numbered parts (the waiver, privacy): the list of parts marks the one being read, and on a
// phone a slim bar under the menu names it and fills as you read.
const parts = [...document.querySelectorAll('[data-waiver-part],[data-part]')];
if (parts.length) {
  const links = new Map([...document.querySelectorAll('.pv-toc a')].map(a => [a.getAttribute('href').slice(1), a]));
  const bar = document.querySelector('[data-waiver-progress]');
  const holder = parts[0].closest('[data-waiver-text],[data-parts]');
  let now = null, queued = false;
  const read = () => {
    queued = false;
    const line = Math.min(innerHeight * .4, 300);
    let at = parts[0];
    for (const part of parts) if (part.getBoundingClientRect().top <= line) at = part;
    if (at !== now) {
      now = at;
      links.forEach((a, id) => a.classList.toggle('is-here', id === at.id));
      if (bar) {
        bar.querySelector('b').textContent = (parts.indexOf(at) + 1) + ' / ' + parts.length;
        bar.querySelector('span').textContent = (at.querySelector('h3,h2') || at).textContent.replace(/^\d+\.\s*/, '');
      }
    }
    if (bar && holder) {
      const box = holder.getBoundingClientRect();
      const done = Math.max(0, Math.min(1, (line - box.top) / Math.max(1, box.height - innerHeight * .5)));
      bar.style.setProperty('--read', done.toFixed(3));
    }
  };
  if (bar) bar.hidden = false;
  addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(read); } }, { passive: true });
  addEventListener('resize', read);
  read();
}
