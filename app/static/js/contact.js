// The contact page's note form (Design sweep, 22 Dec 2026).
// 1. Mistakes are shown under the field they belong to, in the page's own look, as the rider leaves
//    the field and again on send. The server checks the same rules (routes/main.py).
// 2. After a note is saved the server sends the rider back here with one line ("Your message is saved
//    with the team. Reference ENQ-12."). That line takes the form's place, so the answer is where the
//    rider was looking, not in a corner of the screen.
// Without this script the form still works: the browser's own checks and the server's note do the job.
const form = document.getElementById('contact-message-form');
// DRAFT wording for the four mistakes: Dan and Kevin approve it.
const SAY = {
  name: 'Add your name.',
  email: 'Add an email address we can answer.',
  subject: 'Say what it is about.',
  message: 'Write a little more, at least 10 characters.',
};
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function wrong(field) {
  const value = field.value.trim();
  if (field.name === 'email') return !EMAIL.test(value);
  return value.length < Number(field.getAttribute('minlength') || 1);
}

function mark(field, bad) {
  const box = field.parentElement;
  let note = box.querySelector('.pg-field-error');
  if (bad && !note) {
    note = document.createElement('p');
    note.className = 'pg-field-error';
    note.id = field.id + '-error';
    note.textContent = SAY[field.name];
    box.append(note);
  }
  if (note) note.hidden = !bad;
  box.classList.toggle('is-wrong', bad);
  field.toggleAttribute('aria-invalid', bad);
  if (bad) field.setAttribute('aria-describedby', field.id + '-error'); else field.removeAttribute('aria-describedby');
  return bad;
}

if (form) {
  const fields = [...form.querySelectorAll('input:not([type=hidden]),textarea')];
  form.noValidate = true;
  fields.forEach(field => {
    field.addEventListener('blur', () => { if (field.value.trim() || field.hasAttribute('aria-invalid')) mark(field, wrong(field)); });
    field.addEventListener('input', () => { if (field.hasAttribute('aria-invalid')) mark(field, wrong(field)); });
  });
  // The server turned the note down (it re-checks the same rules): show which field, the words are kept.
  if (document.querySelector('#flash-messages > div.border-red-500')) fields.forEach(field => mark(field, wrong(field)));
  form.addEventListener('submit', event => {
    const bad = fields.filter(field => mark(field, wrong(field)));
    if (bad.length) { event.preventDefault(); bad[0].focus(); return; }
    const button = form.querySelector('button[type=submit]');
    button.classList.add('is-busy');
    button.setAttribute('aria-busy', 'true');
    // A second press while the first is on its way would save the note twice.
    form.addEventListener('submit', again => again.preventDefault());
  });

  // The saved note: the server's own line, set where the form was.
  const flash = document.querySelector('#flash-messages > div.border-green-500');
  const line = flash?.querySelector('p')?.textContent.trim();
  if (line) {
    const sent = document.createElement('div');
    sent.className = 'pg-sent';
    sent.setAttribute('role', 'status');
    sent.tabIndex = -1;
    sent.innerHTML = '<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30"/><path d="M19 33l9 9 17-19"/></svg><p></p>';
    sent.querySelector('p').textContent = line;
    form.replaceWith(sent);
    flash.remove();
    document.getElementById('contact-note')?.classList.add('is-sent');
    requestAnimationFrame(() => { sent.scrollIntoView({ block: 'center' }); sent.focus({ preventScroll: true }); });
  }
}
