"""Banned-word check for the wording line (GAPS.md G-01 and G-02).

Renders every public route with the test app (empty in-memory database),
reads every public template and the content manifest (app/experience/content.py),
and exits 1 when a banned word appears as a whole word outside the two allowed
places: the page /is-this-a-snowboard-tour and the one FAQ entry that links to it.

What is read:
- rendered pages: visible text plus the text attributes a visitor or a search
  engine sees (alt, title, aria-label, placeholder, meta content, value), and
  JSON-LD scripts. Class names, ids and URLs are not prose and are not read.
- templates: the same, after Jinja tags are removed; string literals inside
  Jinja tags that contain a space (prose handed to macros) are read as text.
- content.py: every string literal.

"Whole word" means not touching another letter: "contour" is not "tour".
Allowed in the two allowed places (my call: the plurals are included, because
the G-02 page body itself says "guides or instructors" and "tours or lessons"):
tour, tours, guide, guides, instructor, instructors, lesson, lessons.
Also allowed, word for word only and only in their own place: the two exact
sentences in PLACE_SENTENCES (GAPS.md G-13): the waiver 1.1 sentence of G-07 on
the waiver pages, and the film-crew sentence of G-10 on /booking-terms.
One run name: the resort calls a Bansko run "Ulen". It is allowed as that run's name in the run list on /map
(the map shows the resort's own run names since PR 33) and nowhere else (my call, 13 Dec 2026).

Emails (GAPS.md G-13 covers every email): every template in app/templates/emails
(.html and .txt) is read, and the two booking emails of G-09 are rendered for a
sample booking with their subjects. Pages that need a booking or a package
(the package pages, the booking waiver page, the date page, the complete page)
are rendered by walking one booking through the steps with the payment
provider mocked; no call leaves the machine and no email is sent.

Usage: python scripts/check_wording.py   (runs from any working folder)
"""
import ast
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEMPLATES = ROOT / 'app' / 'templates'
MANIFEST = ROOT / 'app' / 'experience' / 'content.py'
TOUR_ROUTE = '/is-this-a-snowboard-tour'
TOUR_TEMPLATE = 'tour_question.html'

BANNED = [
    'tour', 'tours', 'lesson', 'lessons', 'coach', 'coaching', 'instructor',
    'instructors', 'instruct', 'instruction', 'guide', 'guides', 'guided',
    'guiding', 'teach', 'teaching', 'official', 'ulen',
]
ALLOWED_IN_PLACES = {'tour', 'tours', 'guide', 'guides', 'instructor',
                     'instructors', 'lesson', 'lessons'}

BANNED_RE = re.compile(
    r'(?<![A-Za-z])(' + '|'.join(w.replace(' ', r'\s+') for w in sorted(BANNED, key=len, reverse=True)) + r')(?![A-Za-z])',
    re.IGNORECASE,
)
ALLOWED_RE = re.compile(
    r'(?<![A-Za-z])(' + '|'.join(sorted(ALLOWED_IN_PLACES, key=len, reverse=True)) + r')(?![A-Za-z])',
    re.IGNORECASE,
)
MASK = '▢'

# The two exact sentences GAPS.md G-13 allows, each only in its own place
# (G-10: "told about these two places and nowhere else").
G07_SENTENCE = ('Momentum Crew is a film crew and a social group of riders. It does not guide, teach or supervise my riding, '
                'and I choose where and how I ride. Momentum Crew is not a ski school, a mountain guide or a tour operator.')
G10_SENTENCE = 'We are a film crew. We do not guide, teach or supervise your riding.'
WAIVER_PLACES = ('/waiver/', '/payment/waiver/', 'waiver.html', 'waiver_standalone.html',
                 'payment/waiver.html')
TERMS_PLACES = ('/booking-terms', 'booking_terms.html')
PLACE_SENTENCES = (
    (G07_SENTENCE, WAIVER_PLACES),   # G-07: section 1 of waiver 1.2, on the waiver pages
    (G10_SENTENCE, TERMS_PLACES),    # G-10: the booking terms page
)
EMAILS = TEMPLATES / 'emails'

# Templates a visitor never sees: staff pages, signed-in booking and profile
# pages, and the legacy homepages kept for plan 4 (G-07). Emails are not pages;
# they are read on their own (check_email_templates, check_booking_steps).
PRIVATE_TEMPLATE_PARTS = ('admin/', 'emails/', 'booking/')
PRIVATE_TEMPLATES = {'auth/profile.html', 'auth/edit_profile.html',
                     'index_legacy.html', 'index_video_legacy.html'}

# Route prefixes that are not public pages.
PRIVATE_PREFIXES = ('/admin', '/api', '/booking/', '/static', '/s/', '/auth/profile',
                    '/auth/logout', '/health', '/favicon.ico', '/sitemap.xml',
                    '/robots.txt', '/payment/webhook', '/newsletter')

TEXT_ATTRS = {'alt', 'title', 'aria-label', 'placeholder', 'content', 'value', 'aria-description'}


class TextExtractor(HTMLParser):
    """Collects visible text and text attributes; skips scripts and styles except JSON-LD."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for name, value in attrs.items():
            if name in TEXT_ATTRS and value:
                if tag == 'meta' and name == 'content' and attrs.get('name') in ('csrf-token', 'viewport', 'robots'):
                    continue
                if tag == 'input' and name == 'value' and attrs.get('type') == 'hidden':
                    continue
                self.parts.append(value)
        if tag in ('script', 'style') and not (tag == 'script' and attrs.get('type') == 'application/ld+json'):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data)


def faq_entry_spans(source, link_markers):
    """Spans of <details data-faq ...>...</details> that link to the tour question page."""
    spans = []
    for m in re.finditer(r'<details\b[^>]*\bdata-faq\b.*?</details>', source, re.S):
        if any(marker in m.group(0) for marker in link_markers):
            spans.append((m.start(), m.end()))
    return spans


def in_place(place, places):
    """A route matches exactly, or by prefix for a place ending in '/'; a template by its name."""
    if place.startswith('/'):
        return any(place == p or (p.endswith('/') and place.startswith(p))
                   for p in places if p.startswith('/'))
    return place in places


def mask_sentences(source, place):
    """Mask the banned words inside the exact sentences G-13 allows, only in their own place."""
    for sentence, places in PLACE_SENTENCES:
        if in_place(place, places):
            source = source.replace(sentence, BANNED_RE.sub(lambda m: MASK * len(m.group(0)), sentence))
    return source


MAP_ROUTE = '/map'
RUN_NAME_RE = re.compile(r'(<span class="map-list-name">)(Ulen)(</span>)')


def mask_run_names(source):
    """A run's own name, as the resort gives it, in the map's run list."""
    return RUN_NAME_RE.sub(lambda m: m.group(1) + MASK * len(m.group(2)) + m.group(3), source)


def mask_allowed(source, spans):
    """Replace allowed words inside the allowed spans so they are not counted."""
    out, last = [], 0
    for start, end in spans:
        out.append(source[last:start])
        out.append(ALLOWED_RE.sub(lambda m: MASK * len(m.group(0)), source[start:end]))
        last = end
    out.append(source[last:])
    return ''.join(out)


def html_text(source):
    parser = TextExtractor()
    parser.feed(source)
    parser.close()
    return '\n'.join(parser.parts)


def strip_jinja(source):
    """Drop Jinja tags; keep string literals with a space in them (prose passed to macros)."""
    def keep_prose(m):
        literals = re.findall(r"'([^']*)'|\"([^\"]*)\"", m.group(0))
        prose = [a or b for a, b in literals if ' ' in (a or b)]
        return ' ' + ' '.join(prose) + ' '
    source = re.sub(r'\{#.*?#\}', ' ', source, flags=re.S)
    return re.sub(r'\{\{.*?\}\}|\{%.*?%\}', keep_prose, source, flags=re.S)


def find_banned(text):
    return sorted({m.group(1).lower() for m in BANNED_RE.finditer(text)})


def snippets(text, limit=3):
    out = []
    for m in BANNED_RE.finditer(text):
        s = text[max(0, m.start() - 40):m.end() + 40].replace('\n', ' ')
        out.append(f'...{s.strip()}...')
        if len(out) >= limit:
            break
    return out


def public_templates():
    for path in sorted(TEMPLATES.rglob('*.html')):
        rel = path.relative_to(TEMPLATES).as_posix()
        if rel in PRIVATE_TEMPLATES or rel.startswith(PRIVATE_TEMPLATE_PARTS):
            continue
        yield rel, path


def public_routes(app):
    routes = []
    for rule in app.url_map.iter_rules():
        if 'GET' not in rule.methods or rule.arguments:
            continue
        if rule.rule.startswith(PRIVATE_PREFIXES):
            continue
        routes.append(rule.rule)
    return sorted(set(routes))


def check_routes(failures):
    os.environ.setdefault('FLASK_ENV', 'testing')
    from app import create_app, db
    app = create_app('testing')
    checked = 0
    with app.app_context():
        db.create_all()
        client = app.test_client()
        for route in public_routes(app):
            response = client.get(route)
            ctype = response.headers.get('Content-Type', '')
            if response.status_code != 200 or 'text/html' not in ctype:
                print(f'skip route {route}: {response.status_code} (no page to read)')
                continue
            checked += 1
            source = response.get_data(as_text=True)
            if route == TOUR_ROUTE:
                source = mask_allowed(source, [(0, len(source))])
            else:
                source = mask_allowed(source, faq_entry_spans(source, [TOUR_ROUTE]))
            if route == MAP_ROUTE:
                source = mask_run_names(source)
            check_page(failures, route, source)
        checked += check_booking_steps(app, client, failures)
        db.session.remove()
        db.drop_all()
    return checked


def check_templates(failures):
    checked = 0
    for rel, path in public_templates():
        checked += 1
        source = path.read_text(encoding='utf-8')
        if rel == TOUR_TEMPLATE:
            source = mask_allowed(source, [(0, len(source))])
        else:
            source = mask_allowed(source, faq_entry_spans(source, [TOUR_ROUTE, 'main.tour_question']))
        text = html_text(mask_sentences(strip_jinja(source), rel))
        words = find_banned(text)
        if words:
            failures.append((f'template {rel}', words, snippets(text)))
    return checked


def check_page(failures, route, source):
    """Read one rendered page with the sentence allowances of its own place."""
    text = html_text(mask_sentences(source, route))
    check_text(failures, f'route {route}', text)


def check_text(failures, label, text):
    words = find_banned(text)
    if words:
        failures.append((label, words, snippets(text)))


def _read(client, failures, route, query=''):
    response = client.get(route + query)
    if response.status_code != 200:
        failures.append((f'route {route}', [f'answered {response.status_code}, page not read'], []))
        return 0
    check_page(failures, route, response.get_data(as_text=True))
    return 1


def check_booking_steps(app, client, failures):
    """Render the pages that need a package or a booking, and the two booking emails.

    The starter packages (G-03) are added, each package page is read, and one
    booking is walked through checkout, payment, waiver and date page with the
    payment provider mocked (unittest.mock: nothing leaves the machine) and
    sending suppressed and captured (Flask-Mail record_messages).
    Returns the number of pages read.
    """
    from datetime import date, timedelta
    from types import SimpleNamespace
    from unittest.mock import patch
    from app import db
    from app.models.package import Package
    from app.models.public_booking import PublicBooking
    from app.services.checkout_service import access_token
    from app.services.email_service import mail
    from app.services.starter_packages import add_starter_packages

    app.config.update(MAIL_SUPPRESS_SEND=True, STRIPE_SECRET_KEY='sk_test_wording_check',
                      ADMIN_EMAIL=app.config.get('ADMIN_EMAIL') or 'staff@example.test',
                      SUPPORT_EMAIL=app.config.get('SUPPORT_EMAIL') or 'support@example.test')
    add_starter_packages()
    packages = Package.query.filter_by(is_active=True).order_by(Package.display_order).all()
    if not packages:
        failures.append(('booking steps', ['no starter package to book'], []))
        return 0
    checked = sum(_read(client, failures, f'/packages/{p.id}') for p in packages)

    package = packages[0]
    with patch('stripe.checkout.Session.create',
               return_value=SimpleNamespace(id='cs_test_wording', url='https://checkout.stripe.com/test')):
        client.get(f'/payment/checkout/{package.id}')
    order = PublicBooking.query.order_by(PublicBooking.id.desc()).first()
    if order is None:
        failures.append(('booking steps', ['checkout made no booking'], []))
        return checked
    payload = dict(id=order.stripe_checkout_session_id, mode='payment', payment_status='paid',
                   client_reference_id=str(order.id),
                   metadata={'order_id': str(order.id), 'package': order.package_key},
                   amount_total=order.amount_cents, currency='eur', payment_intent='pi_test_wording',
                   customer_details={'email': 'rider@example.test', 'name': 'Test Rider'})
    with patch('stripe.checkout.Session.retrieve', return_value=payload):
        client.get(f'/payment/success/{package.id}?session_id=cs_test_wording')

    checked += _read(client, failures, f'/payment/waiver/{package.id}')
    client.post(f'/payment/waiver/{package.id}', data={
        'legal_name_typed': 'Test Rider', 'email': 'rider@example.test', 'agree_to_terms': 'on'})
    db.session.refresh(order)
    token = access_token(order)
    date_page = f'/payment/book-time/{package.id}'
    checked += _read(client, failures, date_page, f'?token={token}')
    answers = {'first_choice': (date.today() + timedelta(days=10)).isoformat(),
               'second_choice': (date.today() + timedelta(days=11)).isoformat(),
               'riders': '1', 'riding_level': 'Comfortable on blue and red runs',
               'phone': '+359 88 123 4567', 'notes': 'Wording check.', 'token': token}
    with mail.record_messages() as outbox:
        client.post(date_page, data=answers)
    checked += _read(client, failures, f'/payment/complete/{package.id}', f'?token={token}')

    if len(outbox) != 2:
        failures.append(('booking emails', [f'{len(outbox)} sent, 2 expected'], []))
    for msg in outbox:
        label = f'email "{msg.subject}" to {", ".join(msg.recipients)}'
        check_text(failures, label, '\n'.join([msg.subject, msg.body or '', html_text(msg.html or '')]))
    print(f'read {len(outbox)} booking emails as sent (subject, text and html)')
    return checked


def check_email_templates(failures):
    """Every email template, as written (GAPS.md G-13: every email). No allowed places."""
    checked = 0
    for path in sorted(list(EMAILS.rglob('*.html')) + list(EMAILS.rglob('*.txt'))):
        checked += 1
        rel = path.relative_to(TEMPLATES).as_posix()
        text = strip_jinja(path.read_text(encoding='utf-8'))
        if path.suffix == '.html':
            text = html_text(text)
        check_text(failures, f'email template {rel}', text)
    return checked


def check_manifest(failures):
    tree = ast.parse(MANIFEST.read_text(encoding='utf-8'))
    strings = [node.value for node in ast.walk(tree)
               if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    text = '\n'.join(strings)
    words = find_banned(text)
    if words:
        failures.append(('manifest app/experience/content.py', words, snippets(text)))
    return 1


def main():
    failures = []
    routes = check_routes(failures)
    templates = check_templates(failures)
    manifests = check_manifest(failures)
    emails = check_email_templates(failures)
    for where, words, examples in failures:
        print(f'FAIL {where}: {", ".join(words)}')
        for example in examples:
            print(f'    {example}')
    total = sum(len(words) for _, words, _ in failures)
    print(f'checked {routes} pages, {templates} templates, {emails} email templates, '
          f'{manifests} manifest: {total} banned words')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
