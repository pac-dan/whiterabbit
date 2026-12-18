// The home page's sign-in box: "Sign in to see who is on the mountain."
// It opens by itself a moment after the page does, once per visit, and never for a signed-in member.
// With a Google client id it holds Google's button; without one a name is enough (the map works the same way).
const box = document.getElementById('home-signin');
if (box) start();

function start() {
  const {state: stateUrl, do: doUrl, map: mapUrl, google, token} = box.dataset;
  const $ = id => document.getElementById(id);
  const error = $('home-signin-error'), now = $('home-signin-now'), openers = [...document.querySelectorAll('[data-signin-open]')];
  const LATER = 'mc-signin-later';
  const said = () => { try { return sessionStorage.getItem(LATER) === '1'; } catch { return false; } };
  const later = () => { try { sessionStorage.setItem(LATER, '1'); } catch { /* private mode: it just shows again next page */ } };
  const tell = text => { error.textContent = text || ''; error.hidden = !text; };
  let busy = false, googleReady = false;

  async function send(what, body) {
    if (busy) return; busy = true; tell('');
    try {
      const r = await fetch(doUrl.replace('WHAT', what), {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json', 'X-CSRFToken': token}, body: JSON.stringify(body)});
      const data = await r.json().catch(() => ({}));
      if (r.ok && data.me) { later(); location.assign(mapUrl); return; }
      tell(data.error || 'That did not work. Try again.');
    } catch { tell('No signal just now. Try again.'); } finally { busy = false; }
  }

  // Inside Instagram, TikTok or Facebook the page runs in their own browser, where Google refuses to sign anyone in.
  // The way out is the same page in the phone's real browser (the map page does the same).
  function wayOut() {
    const out = $('home-signin-out');
    if (!google || !/Instagram|FBAN|FBAV|FB_IAB|TikTok|musical_ly|Snapchat/i.test(navigator.userAgent)) return;
    const rest = location.host + mapUrl;
    const link = /Android/i.test(navigator.userAgent) ? `intent://${rest}#Intent;scheme=https;S.browser_fallback_url=${encodeURIComponent(location.origin + mapUrl)};end` : `x-safari-https://${rest}`;
    const p = document.createElement('p'), a = document.createElement('a');
    p.textContent = 'One step first. Google sign-in does not work inside Instagram, TikTok or Facebook. ';
    a.className = 'exp-button'; a.href = link; a.textContent = 'Open in my browser';
    out.replaceChildren(p, a); out.hidden = false;
  }

  function googleButton() {
    if (!google || googleReady) return; googleReady = true;
    const slot = $('home-signin-google'), s = document.createElement('script');
    s.src = 'https://accounts.google.com/gsi/client'; s.async = true;
    s.onload = () => {
      const g = window.google.accounts.id;
      g.initialize({client_id: google, callback: r => send('google', {credential: r.credential}), itp_support: true, use_fedcm_for_prompt: true});
      g.renderButton(slot, {theme: 'filled_black', size: 'large', shape: 'pill', text: 'continue_with', width: Math.min(320, Math.max(220, slot.clientWidth || 280))});
    };
    s.onerror = () => { googleReady = false; tell('Google sign-in could not load. Check your signal, or open this page in Safari or Chrome.'); };
    document.head.append(s);
  }

  function open() {
    if (box.open) return;
    wayOut(); googleButton(); box.showModal();
    if (!google) $('home-signin-name')?.focus({preventScroll: true});
  }

  box.querySelectorAll('[data-signin-later]').forEach(b => b.addEventListener('click', () => box.close()));
  box.addEventListener('close', later);
  box.addEventListener('click', e => { if (e.target === box) box.close(); });     // a tap on the dark part round the box
  $('home-signin-join')?.addEventListener('submit', e => { e.preventDefault(); const f = new FormData(e.target); send('join', {name: f.get('name'), email: f.get('email'), code: f.get('code') || ''}); });
  openers.forEach(b => b.addEventListener('click', open));

  // Who is looking? A member gets no box and no "sign in" buttons. A visitor gets today's real numbers.
  fetch(stateUrl, {credentials: 'same-origin'}).then(r => r.json()).then(state => {
    if (state.me) { document.documentElement.dataset.member = 'yes'; return; }
    openers.forEach(b => { b.hidden = false; });
    const out = state.out || 0, meets = state.meetupCount || 0, parts = [];
    if (out) parts.push(`${out} ${out === 1 ? 'rider is' : 'riders are'} out now`);
    if (meets) parts.push(`${meets} ${meets === 1 ? 'meetup is' : 'meetups are'} coming up`);
    if (parts.length) { now.textContent = parts.join('. ') + '.'; now.hidden = false; }
    if (state.needsCode) { const code = $('home-signin-code'); if (code) { code.hidden = false; code.querySelector('input').required = true; } }
    if (said()) return;
    // Wait for the loading box to go, then give the film a moment on its own first.
    const loader = $('look-loader'), began = performance.now();
    const wait = () => { if ((loader && !loader.hidden && performance.now() - began < 8000) || document.hidden) return setTimeout(wait, 300); setTimeout(() => { if (!said()) open(); }, 1600); };
    wait();
  }).catch(() => { openers.forEach(b => { b.hidden = false; }); });
}
