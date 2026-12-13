"""Starter packages (GAPS.md G-03): the three stand-in packages and the rules
that keep an unpriced package from being sold."""
from decimal import Decimal

import pytest

from app import create_app, db
from app.models.package import Package
from app.services.starter_packages import add_starter_packages


EXPECTED = [
    # name, price, duration hours, max riders, videos, order
    ('Plateau Session', Decimal('220.00'), 2, 4, 2, 1),
    ('Two Days and a Night', Decimal('650.00'), 6, 4, 3, 2),
    ('Hosted Weekend', Decimal('1390.00'), 11, 4, 4, 3),
]


def _rows():
    return Package.query.order_by(Package.display_order).all()


def test_starter_adds_three_packages_on_empty_catalogue(app):
    assert Package.query.count() == 0
    assert add_starter_packages() == 3
    rows = _rows()
    assert [(p.name, Decimal(p.price), p.duration, p.max_riders,
             p.video_count, p.display_order) for p in rows] == EXPECTED
    for p in rows:
        assert p.is_active is True
        assert p.includes_drone is False
        assert p.description.strip()


def test_starter_package_wording_and_features(app):
    add_starter_packages()
    plateau, two_days, weekend = _rows()
    assert plateau.description == (
        'Meet us at the gondola. Two hours of filming from the moment we '
        'reach Banderishka Polyana.')
    assert plateau.features.split('\n') == [
        'A 60 to 90 second edited film', 'One vertical cut for your phone',
        '10 photos', 'On your private film page within 3 days']
    # One feature per line, so a feature with a comma stays whole.
    assert two_days.features.split('\n')[3] == (
        'A teaser the next morning, everything within 5 days')
    assert len(two_days.features.split('\n')) == 5
    assert len(weekend.features.split('\n')) == 6
    assert weekend.description.startswith('Three days. We meet you the morning you arrive')


def test_starter_adds_nothing_when_a_package_exists(app):
    owner = Package(name='Owner package', description='Set by the owner',
                    price=Decimal('99.00'), duration=1, is_active=False)
    db.session.add(owner)
    db.session.commit()
    assert add_starter_packages() == 0
    assert Package.query.count() == 1


def test_starter_never_puts_a_changed_price_back(app):
    add_starter_packages()
    plateau = Package.query.filter_by(name='Plateau Session').one()
    plateau.price = Decimal('250.00')
    db.session.commit()
    assert add_starter_packages() == 0
    assert Package.query.count() == 3
    db.session.expire_all()
    assert Decimal(Package.query.filter_by(name='Plateau Session').one().price) == Decimal('250.00')


def test_starter_not_run_at_startup_in_testing_mode(app):
    # The `app` fixture is a testing-mode app: startup added nothing.
    assert Package.query.count() == 0


def test_starter_runs_once_at_startup_outside_testing(tmp_path, monkeypatch):
    from config import config_dict, TestingConfig

    db_file = tmp_path / 'starter.db'

    class StartupConfig(TestingConfig):
        TESTING = False
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + db_file.as_posix()

    monkeypatch.setitem(config_dict, 'starter-startup', StartupConfig)

    first = create_app('starter-startup')
    with first.app_context():
        assert [p.name for p in _rows()] == [row[0] for row in EXPECTED]
        changed = Package.query.filter_by(name='Hosted Weekend').one()
        changed.price = Decimal('1500.00')
        db.session.commit()
        db.session.remove()
        db.engine.dispose()

    second = create_app('starter-startup')
    with second.app_context():
        assert Package.query.count() == 3
        assert Decimal(Package.query.filter_by(name='Hosted Weekend').one().price) == Decimal('1500.00')
        db.session.remove()
        db.engine.dispose()


def _admin_client(app):
    from app.models.user import User
    admin = User(email='owner@example.com', name='Owner', is_admin=True)
    admin.set_password('ownerpass123')
    db.session.add(admin)
    db.session.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    return client


def _package_form(**changes):
    data = dict(name='Unpriced Session', description='Not priced yet', price='0',
                duration='2', max_riders='4', video_count='2', display_order='0',
                features='', calendly_url='', is_active='on')
    return data | changes


def test_unpriced_package_cannot_be_made_active_in_admin(app):
    client = _admin_client(app)
    response = client.post('/admin/packages/new', data=_package_form())
    assert response.status_code == 200
    assert b'Set a price before publishing' in response.data
    assert Package.query.count() == 0
    # Saved as a draft (not active) it is fine.
    draft = _package_form()
    draft.pop('is_active')
    assert client.post('/admin/packages/new', data=draft).status_code == 302
    package = Package.query.one()
    assert package.is_active is False and Decimal(package.price) == 0
    # Publishing it while still at 0 is refused and leaves it inactive.
    response = client.post(f'/admin/packages/{package.id}/edit', data=_package_form())
    assert b'Set a price before publishing' in response.data
    db.session.expire_all()
    assert Package.query.one().is_active is False


def test_unpriced_package_cannot_be_bought(app):
    package = Package(name='Zero', description='Zero priced', price=Decimal('0'),
                      duration=2, is_active=True)
    db.session.add(package)
    db.session.commit()
    client = app.test_client()
    assert client.get(f'/payment/checkout/{package.id}').status_code == 404
    package.is_active = False
    package.price = Decimal('220.00')
    db.session.commit()
    assert client.get(f'/payment/checkout/{package.id}').status_code == 404


def test_unpriced_packages_page_shows_coming_soon_with_none_active(app):
    add_starter_packages()
    for package in Package.query.all():
        package.is_active = False
    db.session.commit()
    page = app.test_client().get('/packages')
    assert page.status_code == 200
    text = page.get_data(as_text=True)
    assert 'Session details are coming soon' in text
    assert 'Talk to us' in text
    assert 'Plateau Session' not in text


# --- B4: the duration label, and no drone or delivery-time promise ---------

import re

PUBLIC_PAGES = ('/', '/about', '/gallery', '/packages', '/testimonials',
                '/contact', '/faq', '/is-this-a-snowboard-tour', '/feedback')
# The one FAQ answer that mentions a drone says there is none.
NO_DRONE_FAQ = 'Do you film with a drone? Not at the moment. We film from the snow, riding with you.'
DELIVERY_TIME = re.compile(
    r'within\s+\d|\d+\s*(?:-|–|to)\s*\d+\s*(?:hours?|hrs?|days?)\b|\b\d+\s*(?:hr|hour|day)s?\s+delivery'
    r'|same[- ]day|delivered (?:within|in)\s+\d|\bfast delivery|edited the same day|immediately after your session',
    re.I)


def _visible_text(html):
    html = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', html, flags=re.S | re.I)
    html = re.sub(r'<[^>]+>', ' ', html)
    from html import unescape
    return re.sub(r'\s+', ' ', unescape(html))


def _plain_packages(label_first=True):
    """Packages whose own feature lines promise nothing, so only the site's
    wording is under test."""
    first = Package(name='Label Session', description='A morning on the plateau',
                    price=Decimal('220.00'), duration=6, max_riders=4, video_count=2,
                    display_order=1, is_active=True, includes_drone=False,
                    features='An edited film\nOne vertical cut, for your phone',
                    duration_label='Two days, about 3 hours each' if label_first else None)
    second = Package(name='Hours Session', description='An afternoon',
                     price=Decimal('300.00'), duration=3, max_riders=2, video_count=1,
                     display_order=2, is_active=True, includes_drone=False,
                     features='An edited film')
    db.session.add_all([first, second])
    db.session.commit()
    return first, second


def test_label_replaces_hours_on_public_pages(app):
    first, second = _plain_packages()
    client = app.test_client()
    packages = _visible_text(client.get('/packages').get_data(as_text=True))
    assert 'Two days, about 3 hours each' in packages
    assert '6 hours on the mountain' not in packages.lower()
    assert '3 hours on the mountain' in packages.lower()
    detail = _visible_text(client.get(f'/packages/{first.id}').get_data(as_text=True))
    assert 'Two days, about 3 hours each' in detail
    assert '6 HOURS' not in detail.upper().replace('ABOUT 3 HOURS', '')
    assert '3 hours' in _visible_text(client.get(f'/packages/{second.id}').get_data(as_text=True))
    # The homepage sells nothing (Dan, 10 Dec 2026), so no package or its hours appear there.
    home = _visible_text(client.get('/').get_data(as_text=True))
    assert 'Two days, about 3 hours each' not in home
    assert '/ 6 hours' not in home
    # A feature with a comma stays one feature.
    assert 'One vertical cut, for your phone' in packages


def test_label_is_editable_in_admin_and_in_the_api(app):
    client = _admin_client(app)
    form = _package_form(name='Labelled Session', price='220',
                         duration_label='Two days, about 3 hours each')
    assert client.post('/admin/packages/new', data=form).status_code == 302
    package = Package.query.filter_by(name='Labelled Session').one()
    assert package.duration_label == 'Two days, about 3 hours each'
    page = client.get(f'/admin/packages/{package.id}/edit').get_data(as_text=True)
    assert 'name="duration_label"' in page and 'Two days, about 3 hours each' in page
    api = client.get('/api/packages').get_json()
    rows = api if isinstance(api, list) else api.get('packages', api)
    assert any(row.get('duration_label') == 'Two days, about 3 hours each' for row in rows)


def test_label_public_pages_promise_no_drone_and_no_delivery_time(app):
    first, second = _plain_packages()
    client = app.test_client()
    pages = list(PUBLIC_PAGES) + [f'/packages/{first.id}', f'/packages/{second.id}']
    for url in pages:
        response = client.get(url)
        assert response.status_code == 200, url
        text = _visible_text(response.get_data(as_text=True))
        assert 'drone' not in text.replace(NO_DRONE_FAQ, '').lower(), url
        match = DELIVERY_TIME.search(text)
        assert match is None, (url, match and text[max(0, match.start() - 60):match.end() + 40])
    raw = client.get('/packages').get_data(as_text=True)
    assert 'Follow-cam &amp; drone' not in raw and 'Follow-cam & drone' not in raw


def test_label_drone_shown_only_when_the_package_includes_it(app):
    first, _ = _plain_packages()
    client = app.test_client()
    assert 'Drone' not in _visible_text(client.get(f'/packages/{first.id}').get_data(as_text=True))
    first.includes_drone = True
    db.session.commit()
    assert 'Drone footage included' in _visible_text(
        client.get(f'/packages/{first.id}').get_data(as_text=True))
