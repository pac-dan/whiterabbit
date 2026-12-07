"""The readiness lines (GAPS.md G-11).

One list of facts, used by the staff page /admin/readiness and by the
`flask service-readiness` command. Each line says Ready or Not ready and what
to do. No line ever carries a key, a password or a connection address: only
whether a setting is present, and for the payment key whether it is a test or
a live key.
"""
from urllib.parse import urlparse

from flask import current_app

from app.services.bookings_kept import bookings_are_kept

YES_WORDS = {'1', 'true', 'yes', 'y', 'on'}
NOT_MAIN_HOSTS = ('localhost', '127.0.0.1', '0.0.0.0')
NOT_MAIN_SUFFIXES = ('.vercel.app', '.onrender.com', '.herokuapp.com', '.local')


def _is_yes(value):
    return str(value or '').strip().lower() in YES_WORDS


def payment_key_kind(key):
    """'live', 'test', 'unknown' or None. Never returns any part of the key."""
    if not key:
        return None
    key = str(key)
    if key.startswith(('sk_live_', 'rk_live_')):
        return 'live'
    if key.startswith(('sk_test_', 'rk_test_')):
        return 'test'
    return 'unknown'


def site_address_is_main(site_url):
    """True when SITE_URL is an https address that is not a local or preview host."""
    if not site_url:
        return False
    parsed = urlparse(str(site_url).strip())
    host = (parsed.hostname or '').lower()
    if parsed.scheme != 'https' or not host:
        return False
    if host in NOT_MAIN_HOSTS or host.endswith(NOT_MAIN_SUFFIXES):
        return False
    return True


def _line(key, label, ready, todo, note=''):
    return {'key': key, 'label': label, 'ready': bool(ready),
            'status': 'Ready' if ready else 'Not ready',
            'note': note, 'todo': '' if ready else todo}


def readiness_lines(app=None):
    """The eight lines of GAPS.md G-11, in order. Needs an app context."""
    app = app or current_app
    from app.models.package import Package
    from app.models.user import User

    config = app.config
    lines = []

    lines.append(_line(
        'bookings_kept', 'Bookings are kept', bookings_are_kept(),
        'Set DATABASE_URL to the hosted database where the site runs, then redeploy. '
        'See step 1 of docs/go-live.md.'))

    kind = payment_key_kind(config.get('STRIPE_SECRET_KEY'))
    if kind == 'live':
        note = 'Live key: real cards are charged.'
    elif kind == 'test':
        note = 'Test key: Stripe test mode, no real money is taken.'
    elif kind == 'unknown':
        note = 'The key is not in the form Stripe uses for a secret key.'
    else:
        note = ''
    lines.append(_line(
        'payment_key', 'Payment key present', kind in ('live', 'test'),
        'Set STRIPE_SECRET_KEY where the site runs, then redeploy. See step 2 of docs/go-live.md.',
        note))

    lines.append(_line(
        'payment_webhook', 'Payment webhook secret present', config.get('STRIPE_WEBHOOK_SECRET'),
        'Add the webhook in the Stripe dashboard and set STRIPE_WEBHOOK_SECRET, then redeploy. '
        'See step 2 of docs/go-live.md.'))

    lines.append(_line(
        'email_sender', 'Email sender set',
        config.get('MAIL_USERNAME') and config.get('MAIL_PASSWORD'),
        'Set MAIL_USERNAME and MAIL_PASSWORD (and MAIL_SERVER if not Gmail), then redeploy. '
        'See step 3 of docs/go-live.md.'))

    staff = User.query.filter_by(is_admin=True, is_active=True).first() is not None
    lines.append(_line(
        'staff_account', 'A staff account exists', staff,
        'Run the create-admin command once against the hosted database. '
        'See step 4 of docs/go-live.md.'))

    priced = Package.query.filter(Package.is_active.is_(True), Package.price > 0).first() is not None
    lines.append(_line(
        'package_published', 'At least one package published with a price', priced,
        'In Admin, Packages: give a package a price and tick Active. '
        'See step 5 of docs/go-live.md.'))

    lines.append(_line(
        'legal_checked', 'Waiver and booking terms legally checked', _is_yes(config.get('LEGAL_CHECKED')),
        'Have a lawyer read docs/legal-check.md, make any changes, then set LEGAL_CHECKED to yes. '
        'See step 8 of docs/go-live.md.',
        '' if _is_yes(config.get('LEGAL_CHECKED')) else
        'The waiver (version 1.1), the permission to post and the booking terms are drafts.'))

    lines.append(_line(
        'main_address', 'The site address is the main address', site_address_is_main(config.get('SITE_URL')),
        'Point the main web address at the site and set SITE_URL to it (https). '
        'See step 6 of docs/go-live.md.'))

    return lines
