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
