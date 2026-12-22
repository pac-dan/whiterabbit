/* The films pages (design sweep, 22 Dec 2026): /gallery and /my-films.
   - On the films page a film plays without leaving the page: pressing a picture opens the player over the
     page, with the next and the last film one press away. With no script each picture is a plain link to
     the film's own page, so nothing here is needed to watch a film.
   - A YouTube picture that fails drops its size list, so the stand-in picture can show.
   - On My films a large box asks YouTube for its large picture and uses it when there is one.
   Nothing loads from YouTube's player until a picture is pressed. Plain ASCII, no imports. */
(function () {
  'use strict';
  var page = document.querySelector('.fm-page');
  if (!page) return;

  page.querySelectorAll('img[srcset][data-fallback]').forEach(function (img) {
    img.addEventListener('error', function () {
      img.removeAttribute('srcset');
      img.removeAttribute('sizes');
      if (img.dataset.fallback) img.src = img.dataset.fallback;
    }, { once: true });
  });

  /* My films: the only picture YouTube promises is 480 wide. Ask for the large one when the box needs it. */
  var wanted = [].slice.call(page.querySelectorAll('img[data-large]'));
  if (wanted.length && 'IntersectionObserver' in window) {
    var near = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var img = entry.target;
        near.unobserve(img);
        if (img.getBoundingClientRect().width * (window.devicePixelRatio || 1) < 520) return;
        var large = new Image();
        /* When a video has no large picture YouTube answers with a 120 wide grey one. */
        large.onload = function () {
          if (large.naturalWidth < 640 || !img.isConnected) return;
          img.removeAttribute('srcset');
          img.removeAttribute('sizes');
          img.src = large.src;
        };
        large.src = img.dataset.large;
      });
    }, { rootMargin: '300px 0px' });
    wanted.forEach(function (img) { near.observe(img); });
  }

  /* A row of filter buttons wider than a phone: start with the chosen one in view. */
  page.querySelectorAll('.fm-chips').forEach(function (rail) {
    var on = rail.querySelector('[aria-current]');
    if (on && rail.scrollWidth > rail.clientWidth) rail.scrollLeft = on.offsetLeft - (rail.clientWidth - on.offsetWidth) / 2;
  });

  /* The player over the page. */
  if (page.matches('.fm-film, .fm-mine') || !window.HTMLDialogElement) return;
  var links = [].slice.call(page.querySelectorAll('a[data-film]'));
  if (!links.length) return;

  var ICONS = {
    last: '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M14.5 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    next: '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M9.5 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    shut: '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>'
  };
  var box = null, screenBox, titleLink, facts, count, at = -1, byBack = false;

  function make(tag, name, parent) {
    var node = document.createElement(tag);
    if (name) node.className = name;
    if (parent) parent.append(node);
    return node;
  }
  function control(parent, name, label, icon, action) {
    var button = make('button', name, parent);
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.innerHTML = icon;
    button.addEventListener('click', action);
    return button;
  }
  function lock(on) {
    var root = document.documentElement;
    if (on) {
      var bar = window.innerWidth - root.clientWidth;
      root.style.overflow = 'hidden';
      if (bar > 0) root.style.paddingRight = bar + 'px';
    } else {
      root.style.overflow = '';
      root.style.paddingRight = '';
    }
  }
  function build() {
    box = make('dialog', 'fm-box');
    box.setAttribute('aria-label', page.querySelector('h1') ? page.querySelector('h1').textContent.trim() : 'Film');
    var inner = make('div', 'fm-box-in', box);
    screenBox = make('div', 'fm-box-screen', inner);
    var bar = make('div', 'fm-box-bar', inner);
    var words = make('div', 'fm-box-words', bar);
    facts = make('p', 'pg-mono', words);
    titleLink = make('a', 'fm-box-title', words);
    var nav = make('div', 'fm-box-nav', bar);
    if (links.length > 1) {
      control(nav, 'fm-box-step', 'Previous film', ICONS.last, function () { show(at - 1); });
      count = make('span', 'pg-mono', nav);
      control(nav, 'fm-box-step', 'Next film', ICONS.next, function () { show(at + 1); });
    }
    control(nav, 'fm-box-shut', 'Close', ICONS.shut, function () { box.close(); });
    box.addEventListener('click', function (event) { if (event.target === box) box.close(); });
    box.addEventListener('keydown', function (event) {
      if (links.length < 2) return;
      if (event.key === 'ArrowRight') show(at + 1);
      if (event.key === 'ArrowLeft') show(at - 1);
    });
    box.addEventListener('close', function () {
      screenBox.textContent = '';
      lock(false);
      if (!byBack && history.state && history.state.fmFilm) history.back();
      byBack = false;
      if (links[at]) links[at].focus({ preventScroll: true });
    });
    page.append(box);
  }
  function show(index) {
    at = (index + links.length) % links.length;
    var link = links[at];
    var frame = document.createElement('iframe');
    frame.src = link.dataset.embedSrc + '&autoplay=1';
    frame.title = link.dataset.filmTitle;
    frame.allow = 'accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture; fullscreen';
    frame.allowFullscreen = true;
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    screenBox.textContent = '';
    screenBox.append(frame);
    titleLink.textContent = link.dataset.filmTitle;
    titleLink.href = link.href;
    facts.textContent = link.dataset.filmFacts || '';
    if (count) count.textContent = (at + 1) + ' / ' + links.length;
  }
  function open(index) {
    if (!box) build();
    show(index);
    if (box.open) return;
    box.showModal();
    lock(true);
    history.pushState({ fmFilm: true }, '');
  }

  page.addEventListener('click', function (event) {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var pressed = event.target.closest('a');
    var holder = pressed && pressed.closest('.fm-card, .fm-lead');
    if (!holder) return;
    var index = links.indexOf(holder.querySelector('a[data-film]'));
    if (index < 0) return;
    event.preventDefault();
    open(index);
  });
  /* The phone's back button shuts the player and stays on the films page. */
  window.addEventListener('popstate', function () {
    if (box && box.open) { byBack = true; box.close(); }
  });
})();
