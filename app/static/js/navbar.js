/**
 * Momentum Crew - the top bar.
 * Part 1: the full-screen menu on the public pages (includes/alpine_nav.html, css/chrome.css).
 * Part 2: the older floating bar on the pages that still use it.
 * Plain ASCII only.
 */

// PART 1: THE FULL-SCREEN MENU
// It is a <details>, so it opens with scripts off. This adds: Escape, a soft close, the page behind held still,
// the keyboard kept inside the menu, and the button saying what it will do.
(function () {
    var menu = document.querySelector('.alpine-menu');
    if (!menu) return;
    var nav = menu.closest('nav');
    var button = menu.querySelector('summary');
    var panel = menu.querySelector('.alpine-menu-panel');
    if (!nav || !button || !panel) return;
    var still = window.matchMedia('(prefers-reduced-motion: reduce)');
    var closing = 0;
    var held = [];

    // Everything that is not the bar is switched off for the keyboard and screen readers while the menu is open.
    function holdPage(on) {
        if (on) {
            held = Array.prototype.filter.call(document.body.children, function (el) {
                return el !== nav && !el.inert && el.tagName !== 'SCRIPT' && el.tagName !== 'DIALOG';
            });
            held.forEach(function (el) { el.inert = true; });
        } else {
            held.forEach(function (el) { el.inert = false; });
            held = [];
        }
    }

    function sync() {
        var open = menu.open;
        document.documentElement.classList.toggle('menu-open', open);
        button.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
        holdPage(open);
        if (open) panel.scrollTop = 0;
    }

    function close(focusButton) {
        if (!menu.open || closing) return;
        var done = function () {
            closing = 0;
            menu.classList.remove('is-closing');
            menu.open = false;
            if (focusButton) button.focus();
        };
        if (still.matches) { done(); return; }
        menu.classList.add('is-closing');
        closing = window.setTimeout(done, 260);
    }

    menu.addEventListener('toggle', sync);

    // A click on the button while open: close softly instead of snapping shut.
    button.addEventListener('click', function (event) {
        if (menu.open) { event.preventDefault(); close(false); }
    });

    document.addEventListener('keydown', function (event) {
        if (!menu.open) return;
        if (event.key === 'Escape') { event.preventDefault(); close(true); return; }
        if (event.key !== 'Tab') return;
        var stops = Array.prototype.filter.call(nav.querySelectorAll('a[href], summary'), function (el) {
            return el.offsetParent !== null && window.getComputedStyle(el).visibility !== 'hidden';
        });
        if (!stops.length) return;
        var first = stops[0], last = stops[stops.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    });

    // A link to a place on this same page (the home page's "Ride with us") has to close the menu to show it.
    nav.addEventListener('click', function (event) {
        var link = event.target.closest ? event.target.closest('a[href]') : null;
        if (link && menu.open) { menu.classList.remove('is-closing'); window.clearTimeout(closing); closing = 0; menu.open = false; }
    });

    // The page behind does not scroll under the menu. If the menu itself is taller than the screen it scrolls.
    function hold(event) {
        if (!menu.open) return;
        if (panel.scrollHeight <= panel.clientHeight + 1) event.preventDefault();
        event.stopPropagation();
    }
    panel.addEventListener('wheel', hold, { passive: false });
    panel.addEventListener('touchmove', hold, { passive: false });

    // Back from another page with the menu left open (the browser's page cache): start shut.
    window.addEventListener('pageshow', function (event) { if (event.persisted && menu.open) { menu.open = false; sync(); } });
    sync();
})();

// PART 2: THE OLDER FLOATING BAR (hides on the way down, shows on the way up)
(function () {
    if (!document.querySelector('.navbar-island')) return;
    var lastScrollY = window.scrollY;
    var ticking = false;

    function updateNavbar() {
        var nav = document.getElementById('mainNav');
        if (!nav) return;
        var currentScrollY = window.scrollY;
        // Only hide/show after scrolling past 100px
        if (currentScrollY > 100) {
            if (currentScrollY > lastScrollY) {
                nav.classList.add('nav-hidden');
                nav.classList.remove('nav-visible');
            } else {
                nav.classList.remove('nav-hidden');
                nav.classList.add('nav-visible');
            }
        } else {
            nav.classList.remove('nav-hidden');
            nav.classList.remove('nav-visible');
        }
        lastScrollY = currentScrollY;
        ticking = false;
    }

    window.addEventListener('scroll', function () {
        if (!ticking) {
            requestAnimationFrame(updateNavbar);
            ticking = true;
        }
    });

    document.addEventListener('DOMContentLoaded', function () {
        var mobileMenuButton = document.getElementById('mobile-menu-button');
        var mobileMenu = document.getElementById('mobile-menu');
        if (mobileMenuButton && mobileMenu) {
            mobileMenuButton.addEventListener('click', function () {
                mobileMenu.classList.toggle('hidden');
            });
        }

        document.querySelectorAll('[data-dismiss-flash]').forEach(function (button) {
            button.addEventListener('click', function () {
                var card = button.closest('#flash-messages > div');
                if (card) card.remove();
            });
        });
        // Auto-hide flash messages
        setTimeout(function () {
            var flashMessages = document.getElementById('flash-messages');
            if (flashMessages) {
                flashMessages.style.transition = 'opacity 0.5s';
                flashMessages.style.opacity = '0';
                setTimeout(function () { flashMessages.remove(); }, 500);
            }
        }, 5000);

        // Button hover scale effects
        document.querySelectorAll('.btn-primary, .btn-secondary, .package-card, .glass-card').forEach(function (el) {
            el.addEventListener('mouseenter', function () {
                this.style.transform = 'scale(1.05) translateY(-5px)';
            });
            el.addEventListener('mouseleave', function () {
                this.style.transform = '';
            });
        });
    });
})();
