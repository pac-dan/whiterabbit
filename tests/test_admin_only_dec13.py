"""Admin only (Dan, 13 Dec 2026): visitors look at the map. Only a signed-in admin adds a clip, logs a
challenge for a spot, picks a new spot or starts a card payment. Every /admin address refuses everybody else."""
import re
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app import db
from app.models.inquiry import Inquiry
from app.models.map_spot import MapSpot, SpotOffer
from app.models.package import Package
from app.models.public_booking import PublicBooking

CLIP = {'lat': 41.7700, 'lon': 23.4440, 'found': 'mark', 'video': 'https://youtube.com/shorts/aqz-KE-bpKQ',
        'rider': 'Kev', 'trick': 'Backflip', 'spot': '', 'email': 'kev@example.com'}
SPOT = {'action': 'new', 'lat': '41.77900', 'lon': '23.43600', 'name': "Johnny's Kicker", 'rider': 'Johnny',
        'trick': 'Backflip', 'video': 'https://youtu.be/dQw4w9WgXcQ'}
CHALLENGE = {'name': 'Mia', 'email': 'mia@example.com', 'clip': 'https://youtu.be/bbbbbbbbbbb'}
ADDING_PARTS = ['id="map-clip-open"', 'id="map-clip-box"', 'id="map-claim"', '"clips"', '"claim"', '"pick"',
                'Add a clip', 'Think you own this spot?']


@pytest.fixture(autouse=True)
def who_is_asking_is_worked_out_on_every_request(app):
    """The suite keeps one app context open, so Flask-Login would remember the last person across browsers.
    A real server starts each request clean; this makes the tests do the same."""
    from flask import g

    def forget():
        g.pop('_login_user', None)
    app.before_request_funcs.setdefault(None, []).insert(0, forget)


def signed_in(app, user):
    """A fresh browser signed in as this user."""
    client = app.test_client()
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
    return client


@pytest.fixture
def visitors(app, sample_user):
    """Everybody who is not staff: a stranger, and a signed-in account that is not an admin."""
    return [app.test_client(), signed_in(app, sample_user)]


# ---- the map ----
def test_a_visitor_cannot_add_a_clip(app, visitors):
    for client in visitors:
        answer = client.post('/map/clips', json=CLIP)
        assert answer.status_code == 403 and 'error' in answer.get_json()
    assert SpotOffer.query.count() == 0


def test_an_admin_can_add_a_clip(app, admin_user):
    assert signed_in(app, admin_user).post('/map/clips', json=CLIP).get_json() == {'ok': True}
    assert SpotOffer.query.one().status == 'new'      # it still waits for a yes on the admin spots page


def test_a_visitor_cannot_send_a_challenge_for_a_spot(app, admin_user, visitors):
    signed_in(app, admin_user).post('/admin/spots', data=SPOT)
    spot = MapSpot.query.one()
    for client in visitors:
        assert client.post(f'/map/spots/{spot.id}/claim', data=CHALLENGE).status_code == 403
    assert Inquiry.query.count() == 0
    assert 'sent=yes' in signed_in(app, admin_user).post(f'/map/spots/{spot.id}/claim', data=CHALLENGE).headers['Location']
    assert Inquiry.query.count() == 1


def test_the_map_page_gives_a_visitor_nothing_to_add_with(app, visitors):
    for client in visitors:
        for path in ('/map', '/map?pick=1'):
            html = client.get(path).get_data(as_text=True)
            for part in ADDING_PARTS:
                assert part not in html, (path, part)
            # looking at the map still works: where am I, crew pings, the run list
            assert 'id="map-locate"' in html and 'id="map-crew-open"' in html and 'data-run=' in html


def test_the_map_page_gives_an_admin_the_adding_parts_and_is_not_kept_by_a_cache(app, admin_user):
    answer = signed_in(app, admin_user).get('/map?pick=1')
    html = answer.get_data(as_text=True)
    for part in ('id="map-clip-open"', 'id="map-clip-box"', 'id="map-claim"', '"clips"', '"claim"', '"pick": "/admin/spots"'):
        assert part in html, part
    assert 'no-store' in answer.headers['Cache-Control']


# ---- the checkout ----
@pytest.fixture
def shop_closed(app):
    """How the live site runs: prices on request."""
    app.config['PRICES_ON_REQUEST'] = True
    package = Package(name='Plateau Session', description='Two hours of filming.', price=220,
                      duration=2, features='A film', is_active=True)
    db.session.add(package)
    db.session.commit()
    yield package.id
    app.config['PRICES_ON_REQUEST'] = False


def test_a_visitor_never_reaches_the_checkout(app, shop_closed, visitors):
    for client in visitors:
        answer = client.get(f'/payment/checkout/{shop_closed}')
        assert answer.status_code == 302 and '/contact' in answer.headers['Location']
    assert PublicBooking.query.count() == 0


def test_an_admin_can_start_a_card_payment(app, shop_closed, admin_user):
    gateway = SimpleNamespace(create=lambda **kw: SimpleNamespace(id='cs_test_1', url='https://checkout.stripe.com/c/pay/cs_test_1'))
    with patch('app.routes.payment._stripe', return_value=gateway), patch('app.routes.payment.payments_closed', return_value=False):
        answer = signed_in(app, admin_user).get(f'/payment/checkout/{shop_closed}')
    assert answer.status_code == 303 and answer.headers['Location'].startswith('https://checkout.stripe.com/')
    assert PublicBooking.query.one().status == 'pending'


def test_the_steps_after_paying_need_a_real_order_even_for_an_admin(app, shop_closed, admin_user, visitors):
    for client in visitors + [signed_in(app, admin_user)]:
        for step in ('success', 'waiver', 'book-time', 'complete'):
            assert client.get(f'/payment/{step}/{shop_closed}').status_code == 403, step
        assert client.get('/payment/balance/not-a-real-link').status_code == 403


# ---- the admin side ----
def admin_addresses(app):
    """Every address under /admin with each way it can be called, with stand-in values for its parts."""
    calls = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith('admin.'):
            path = re.sub(r'<(?:int|float):[^>]+>', '1', rule.rule)
            path = re.sub(r'<[^>]+>', 'x', path)
            calls += [(method, path) for method in sorted(rule.methods - {'HEAD', 'OPTIONS'})]
    return calls


def test_the_admin_side_has_many_addresses_and_all_sit_under_admin(app):
    calls = admin_addresses(app)
    assert len(calls) >= 30, len(calls)
    assert all(path.startswith('/admin/') for _, path in calls)


def test_every_admin_address_refuses_a_stranger(app):
    client = app.test_client()
    for method, path in admin_addresses(app):
        answer = client.open(path, method=method)
        assert answer.status_code == 302 and '/auth/login' in answer.headers['Location'], (method, path, answer.status_code)


def test_every_admin_address_refuses_a_signed_in_account_that_is_not_an_admin(app, sample_user):
    client = signed_in(app, sample_user)
    for method, path in admin_addresses(app):
        answer = client.open(path, method=method)
        # sent home: never into the page, and not to the sign-in form (they are signed in already)
        assert answer.status_code == 302 and answer.headers['Location'] == '/', (method, path, answer.headers.get('Location'))


def test_every_admin_address_refuses_an_admin_who_was_switched_off(app, admin_user):
    client = signed_in(app, admin_user)
    admin_user.is_active = False
    db.session.commit()
    for method, path in admin_addresses(app):
        assert client.open(path, method=method).status_code in (302, 401, 403), (method, path)


# ---- signing in ----
def test_only_an_admin_with_the_right_password_gets_in(app, admin_user, sample_user):
    for email, password in [('admin@example.com', 'wrong-password'), ('test@example.com', 'testpassword123'),
                            ('nobody@example.com', 'adminpass123')]:
        client = app.test_client()
        client.post('/auth/login', data={'email': email, 'password': password})
        assert client.get('/admin/').status_code == 302, email
    client = app.test_client()
    client.post('/auth/login', data={'email': 'admin@example.com', 'password': 'adminpass123'})
    assert client.get('/admin/').status_code == 200


def test_signing_in_never_sends_you_to_another_site(app, admin_user):
    for away in ('https://evil.example/', '//evil.example/', '/\\evil.example', 'javascript:alert(1)'):
        answer = app.test_client().post('/auth/login', query_string={'next': away},
                                        data={'email': 'admin@example.com', 'password': 'adminpass123'})
        assert answer.status_code == 302 and answer.headers['Location'].endswith('/admin/'), away


def test_nobody_can_make_their_own_account(app):
    client = app.test_client()
    assert client.get('/auth/register').status_code == 404
    made = client.post('/auth/register', data={'name': 'Eve', 'email': 'eve@example.com', 'password': 'a-long-password-1',
                                               'confirm_password': 'a-long-password-1'})
    from app.models.user import User
    assert made.status_code == 404 and User.query.count() == 0


def test_the_live_settings_keep_the_sign_in_cookie_safe():
    from config.config import ProductionConfig as live
    assert live.SESSION_COOKIE_SECURE and live.SESSION_COOKIE_HTTPONLY and live.SESSION_COOKIE_SAMESITE == 'Lax'
    assert live.REMEMBER_COOKIE_SECURE and live.REMEMBER_COOKIE_HTTPONLY and live.WTF_CSRF_ENABLED


def test_health_never_says_why_the_database_failed(app):
    with patch('app.db.session.execute', side_effect=RuntimeError('could not connect to host=secret-db.internal user=boss')):
        answer = app.test_client().get('/health')
    text = answer.get_data(as_text=True)
    assert answer.status_code == 503 and 'secret-db' not in text and 'boss' not in text and 'python' not in text.lower()


# ---- the live site runs in production mode without anyone having to remember a setting ----
def test_the_live_deployment_picks_production_settings_by_itself(monkeypatch):
    from config import config
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.delenv('VERCEL_ENV', raising=False)
    assert config.current_env() == 'development'
    monkeypatch.setenv('VERCEL_ENV', 'preview')          # a preview build has no live secrets: it stays as it was
    assert config.current_env() == 'development'
    monkeypatch.setenv('VERCEL_ENV', 'production')
    monkeypatch.setenv('SECRET_KEY', 'k' * 64)
    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pw@db.example/site')
    assert config.current_env() == 'production' and config.get_config() is config.ProductionConfig
    monkeypatch.setenv('FLASK_ENV', 'development')       # an explicit setting still wins
    assert config.current_env() == 'development'


def test_the_live_deployment_refuses_to_start_with_a_placeholder_secret(monkeypatch):
    from config import config
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.setenv('VERCEL_ENV', 'production')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pw@db.example/site')
    monkeypatch.setenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    with pytest.raises(ValueError):
        config.get_config()


def test_production_mode_sends_the_security_headers_and_a_safe_cookie(monkeypatch, tmp_path):
    monkeypatch.setenv('VERCEL_ENV', 'production')
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.setenv('SECRET_KEY', 'k' * 64)
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///' + (tmp_path / 'live-mode.db').as_posix())
    import importlib
    from config import config
    importlib.reload(config)                             # the settings read the environment when the file loads
    try:
        from app import create_app
        live = create_app()
        assert live.config['DEBUG'] is False
        answer = live.test_client().get('/auth/login', base_url='https://www.momentumclips.com')
        cookie = answer.headers.get('Set-Cookie', '')
        assert answer.status_code == 200
        assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=Lax' in cookie
        assert answer.headers['X-Frame-Options'] == 'SAMEORIGIN' and answer.headers['X-Content-Type-Options'] == 'nosniff'
        assert "default-src 'self'" in answer.headers['Content-Security-Policy']
        assert 'max-age=' in answer.headers['Strict-Transport-Security']
        plain = live.test_client().get('/auth/login', base_url='http://www.momentumclips.com')
        assert plain.status_code in (301, 302) and plain.headers['Location'].startswith('https://')
    finally:
        monkeypatch.undo()
        importlib.reload(config)

