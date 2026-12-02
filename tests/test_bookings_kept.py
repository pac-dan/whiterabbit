"""Bookings are kept (GAPS.md G-06).

The hosted database is the owner's step; these tests prove the behaviour with
SQLite files in a temp folder.
"""
from datetime import datetime

from app import create_app, db
from app.models.public_booking import PublicBooking


def _file_app(db_path):
    """An app in testing mode whose database is the SQLite file at db_path."""
    return create_app('testing', config_overrides={
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{db_path.as_posix()}",
    })


def test_restart_booking_survives_second_app_on_same_file(tmp_path):
    db_path = tmp_path / 'bookings.db'

    first = _file_app(db_path)
    with first.app_context():
        booking = PublicBooking(
            package_key='1', package_name='Half day on the mountain',
            amount_cents=22000, currency='eur', status='paid',
            customer_email='rider@example.test', customer_name='Rider One',
            stripe_checkout_session_id='cs_test_restart_1',
            paid_at=datetime.utcnow(),
        )
        db.session.add(booking)
        db.session.commit()
        booking_id = booking.id
        db.session.remove()
        db.engine.dispose()

    assert db_path.exists() and db_path.stat().st_size > 0

    second = _file_app(db_path)
    with second.app_context():
        found = db.session.get(PublicBooking, booking_id)
        assert found is not None
        assert found.customer_email == 'rider@example.test'
        assert found.stripe_checkout_session_id == 'cs_test_restart_1'
        assert found.amount_cents == 22000
        assert found.status == 'paid'
        assert found.paid_at is not None
        assert PublicBooking.query.count() == 1
        db.session.remove()
        db.engine.dispose()


# --- Payments closed when bookings are not kept (B6) ---------------------

import stripe  # noqa: E402

from app.models.package import Package  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.bookings_kept import bookings_are_kept, payments_closed  # noqa: E402

NOT_KEPT_LINE = 'Bookings are not being kept. Do not take payments.'


def _live_app(db_uri):
    """Testing config with debug and testing switched off, as in production."""
    return create_app('testing', config_overrides={
        'TESTING': False, 'DEBUG': False,
        'SQLALCHEMY_DATABASE_URI': db_uri,
        'STRIPE_SECRET_KEY': 'sk_test_not_a_real_key',
    })


def _https_client(app):
    """Outside debug mode the app forces HTTPS, so the client speaks HTTPS."""
    return app.test_client()


HTTPS = 'https://localhost'


def _forbid_stripe(monkeypatch):
    calls = []

    def refuse(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError('checkout must not start a payment')
    monkeypatch.setattr(stripe.checkout.Session, 'create', refuse)
    return calls


def test_closed_kept_decision_by_database_kind(tmp_path):
    assert bookings_are_kept('sqlite://') is False
    assert bookings_are_kept('sqlite:///:memory:') is False
    assert bookings_are_kept(f"sqlite:///{(tmp_path / 'b.db').as_posix()}") is False
    assert bookings_are_kept('sqlite:////tmp/instance/snowboard_media.db') is False
    assert bookings_are_kept('postgresql://user:pw@db.example.test:5432/app') is True


def test_closed_checkout_starts_no_payment_and_sends_to_contact(tmp_path, monkeypatch):
    calls = _forbid_stripe(monkeypatch)
    app = _live_app(f"sqlite:///{(tmp_path / 'live.db').as_posix()}")
    assert not app.debug and not app.testing
    client = _https_client(app)
    with app.app_context():
        assert payments_closed() is True
        package = Package.query.filter(Package.is_active.is_(True), Package.price > 0).first()
        assert package is not None, 'starter packages give a priced package'
        package_id, package_name = package.id, package.name

    response = client.get(f'/payment/checkout/{package_id}', base_url=HTTPS)
    assert response.status_code in (302, 303)
    assert '/contact' in response.headers['Location']
    assert calls == []
    with app.app_context():
        assert PublicBooking.query.count() == 0

    page = client.get(response.headers['Location'], base_url=HTTPS)
    assert 'Online payment is unavailable' in page.get_data(as_text=True)
    assert 'subject=Book' in response.headers['Location']  # the contact link names the package
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_closed_health_reports_bookings_kept_false(tmp_path):
    app = _live_app('sqlite:///:memory:')
    response = _https_client(app).get('/health', base_url=HTTPS)
    data = response.get_json()
    assert data['bookings_kept'] is False


def _admin_dashboard_text(app):
    with app.app_context():
        admin = User(email='admin-kept@example.test', name='Admin', is_admin=True)
        admin.set_password('adminpass123')
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
    client = _https_client(app)
    with client.session_transaction(base_url=HTTPS) as session:
        session['_user_id'] = str(admin_id)
        session['_fresh'] = True
    response = client.get('/admin/', base_url=HTTPS)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_closed_admin_dashboard_shows_warning_line(tmp_path):
    app = _live_app(f"sqlite:///{(tmp_path / 'live.db').as_posix()}")
    assert NOT_KEPT_LINE in _admin_dashboard_text(app)
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_closed_not_in_testing_mode_payments_stay_open(tmp_path):
    """In testing (and debug) mode nothing is closed, so local work and tests still check out."""
    app = _file_app(tmp_path / 'test.db')
    with app.app_context():
        assert bookings_are_kept() is False
        assert payments_closed() is False
        db.session.remove()
        db.engine.dispose()
    assert NOT_KEPT_LINE not in _admin_dashboard_text(app)
