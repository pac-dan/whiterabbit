"""The readiness page and production start-up (GAPS.md G-11).

`-k page` runs the staff page tests (B24); `-k config` runs the start-up and
service-readiness command tests (B25).
"""
import re
import shutil
from pathlib import Path

from app import create_app, db
from app.models.package import Package
from app.models.user import User

LINES = [
    'Bookings are kept',
    'Payment key present',
    'Payment webhook secret present',
    'Email sender set',
    'A staff account exists',
    'At least one package published with a price',
    'Waiver and booking terms legally checked',
    'The site address is the main address',
]

SECRET_KEY_VALUE = 'sk_live_' + 'A1b2C3d4E5f6G7h8'
WEBHOOK_VALUE = 'whsec_' + 'Z9y8X7w6V5u4'
MAIL_USER_VALUE = 'bookings-sender@example.test'
MAIL_PASSWORD_VALUE = 'mail-pass-' + 'Q1w2E3r4'
APP_SECRET_VALUE = 'flask-secret-' + 'P0o9I8u7'
SITE_VALUE = 'https://momentum-main.example.test'


def _login(client, user):
    from flask import g
    g.pop('_login_user', None)
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True


def _staff(email='staff@example.test', is_admin=True):
    user = User(email=email, name='Staff Person', is_admin=is_admin)
    user.set_password('a-long-password-123')
    db.session.add(user)
    db.session.commit()
    return user


def _rows(html):
    """{label: status} for each row of the readiness table."""
    rows = {}
    for row in re.findall(r'<tr data-check="[a-z_]+">(.*?)</tr>', html, re.S):
        cells = re.findall(r'<td>(.*?)</td>', row, re.S)
        label = re.sub(r'<br>.*', '', cells[0], flags=re.S).strip()
        status = re.sub(r'<[^>]+>', '', cells[1]).strip()
        rows[label] = status
    return rows


def test_readiness_page_refuses_visitors_and_non_staff(client, app):
    anon = client.get('/admin/readiness')
    assert anon.status_code == 302
    assert 'Ready' not in anon.get_data(as_text=True)

    guest = _staff('guest@example.test', is_admin=False)
    _login(client, guest)
    refused = client.get('/admin/readiness')
    assert refused.status_code == 302
    assert '/admin/readiness' not in refused.headers['Location']
    assert 'Not ready' not in refused.get_data(as_text=True)


def test_readiness_page_shows_every_line_not_ready_on_a_bare_setup(client, app):
    # A staff account is needed to see the page, so that one line is Ready.
    staff = _staff()
    app.config.update(STRIPE_SECRET_KEY=None, STRIPE_WEBHOOK_SECRET=None,
                      MAIL_USERNAME=None, MAIL_PASSWORD=None,
                      LEGAL_CHECKED='no', SITE_URL='')
    _login(client, staff)
    response = client.get('/admin/readiness')
    assert response.status_code == 200
    rows = _rows(response.get_data(as_text=True))
    assert list(rows) == LINES
    for label in LINES:
        expected = 'Ready' if label == 'A staff account exists' else 'Not ready'
        assert rows[label] == expected, label
    html = response.get_data(as_text=True)
    assert 'Set STRIPE_SECRET_KEY' in html and 'LEGAL_CHECKED' in html and 'SITE_URL' in html


def test_readiness_page_shows_every_line_ready_and_no_secret():
    # A file outside any temp folder, so bookings count as kept (G-06).
    folder = Path(__file__).resolve().parent / '_readiness_kept_db'
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    try:
        _check_all_ready(folder / 'kept.db')
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _check_all_ready(db_path):
    database_url = f"sqlite:///{db_path.as_posix()}"
    app = create_app('testing', config_overrides={
        'SQLALCHEMY_DATABASE_URI': database_url,
        'SECRET_KEY': APP_SECRET_VALUE,
        'STRIPE_SECRET_KEY': SECRET_KEY_VALUE,
        'STRIPE_WEBHOOK_SECRET': WEBHOOK_VALUE,
        'MAIL_USERNAME': MAIL_USER_VALUE,
        'MAIL_PASSWORD': MAIL_PASSWORD_VALUE,
        'LEGAL_CHECKED': 'yes',
        'SITE_URL': SITE_VALUE,
    })
    with app.app_context():
        db.create_all()
        staff = _staff()
        db.session.add(Package(name='Plateau Session', description='A day of filming',
                               price=220, duration=4, is_active=True))
        db.session.commit()
        client = app.test_client()
        _login(client, staff)
        response = client.get('/admin/readiness')
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        rows = _rows(html)
        assert list(rows) == LINES
        assert all(status == 'Ready' for status in rows.values()), rows
        assert 'Live key' in html
        for secret in (SECRET_KEY_VALUE, 'A1b2C3d4', WEBHOOK_VALUE, 'Z9y8X7w6', MAIL_PASSWORD_VALUE,
                       'Q1w2E3r4', APP_SECRET_VALUE, 'P0o9I8u7', database_url, db_path.name,
                       'sqlite:', 'postgresql:'):
            assert secret not in html, secret
        db.session.remove()
        db.engine.dispose()


def test_readiness_page_tells_a_test_key_from_a_live_key(client, app):
    staff = _staff()
    _login(client, staff)
    app.config['STRIPE_SECRET_KEY'] = 'sk_test_' + 'Abc123Def456'
    html = client.get('/admin/readiness').get_data(as_text=True)
    assert _rows(html)['Payment key present'] == 'Ready'
    assert 'Test key' in html and 'Live key' not in html
    assert 'Abc123Def456' not in html

    app.config['STRIPE_SECRET_KEY'] = 'not-a-stripe-key-' + 'Xyz789'
    html = client.get('/admin/readiness').get_data(as_text=True)
    assert _rows(html)['Payment key present'] == 'Not ready'
    assert 'Xyz789' not in html


def test_readiness_page_main_address_and_legal_check_default_to_no(client, app):
    staff = _staff()
    _login(client, staff)
    for site_url in ('', 'http://momentum-main.example.test', 'https://localhost:5000',
                     'https://momentum-preview.vercel.app'):
        app.config['SITE_URL'] = site_url
        html = client.get('/admin/readiness').get_data(as_text=True)
        assert _rows(html)['The site address is the main address'] == 'Not ready', site_url
    for legal in ('', 'no', 'false', '0'):
        app.config['LEGAL_CHECKED'] = legal
        html = client.get('/admin/readiness').get_data(as_text=True)
        assert _rows(html)['Waiver and booking terms legally checked'] == 'Not ready', legal


def test_readiness_page_is_linked_from_the_admin_menu(client, app):
    staff = _staff()
    _login(client, staff)
    html = client.get('/admin/').get_data(as_text=True)
    assert 'href="/admin/readiness"' in html
    assert '>Readiness</a>' in html
