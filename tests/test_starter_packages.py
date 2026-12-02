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
