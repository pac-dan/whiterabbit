"""New columns at startup (GAPS.md G-06).

A database made in the old shape (every table without its nullable columns)
gains every missing column when the app starts, and keeps its rows.
"""
from datetime import datetime

import sqlalchemy as sa

from app import create_app, db
import app.models  # noqa: F401 — every model table is in db.metadata
from app.models.inquiry import Inquiry  # noqa: F401
from app.models.feedback import Feedback  # noqa: F401
from app.models.package import Package
from app.services.schema_columns import add_missing_columns


def _old_shape(db_path):
    """Make every model table with only its key and not-null columns."""
    engine = sa.create_engine(f"sqlite:///{db_path.as_posix()}")
    old = sa.MetaData()
    dropped = {}
    for table in db.metadata.sorted_tables:
        keep = [c for c in table.columns if c.primary_key or not c.nullable]
        dropped[table.name] = {c.name for c in table.columns} - {c.name for c in keep}
        sa.Table(table.name, old, *[
            sa.Column(c.name, c.type, primary_key=c.primary_key, nullable=c.nullable)
            for c in keep
        ])
    old.create_all(engine)
    now = datetime(2026, 11, 1, 12, 0, 0)
    with engine.begin() as conn:
        conn.execute(old.tables['packages'].insert().values(
            id=7, name='Old package', description='Made before the new columns',
            price=220, duration=2, is_active=True, created_at=now, updated_at=now,
        ))
    engine.dispose()
    return dropped


def _columns(db_path):
    engine = sa.create_engine(f"sqlite:///{db_path.as_posix()}")
    inspector = sa.inspect(engine)
    found = {t: {c['name'] for c in inspector.get_columns(t)} for t in inspector.get_table_names()}
    engine.dispose()
    return found


def _file_app(db_path):
    return create_app('testing', config_overrides={
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{db_path.as_posix()}",
    })


def test_old_shape_gains_every_missing_column_and_keeps_rows(tmp_path):
    db_path = tmp_path / 'old_shape.db'
    dropped = _old_shape(db_path)
    assert 'duration_label' in dropped['packages']
    assert sum(len(v) for v in dropped.values()) > 0
    before = _columns(db_path)
    assert 'duration_label' not in before['packages']

    app = _file_app(db_path)

    after = _columns(db_path)
    for table in db.metadata.sorted_tables:
        model_columns = {c.name for c in table.columns}
        missing = model_columns - after[table.name]
        assert not missing, f"{table.name} still lacks {sorted(missing)}"

    with app.app_context():
        package = db.session.get(Package, 7)
        assert package is not None
        assert package.name == 'Old package'
        assert package.description == 'Made before the new columns'
        assert float(package.price) == 220.0
        assert package.duration_label is None
        assert Package.query.count() == 1
        package.duration_label = 'Half a day on the mountain'
        db.session.commit()
        assert db.session.get(Package, 7).duration_label == 'Half a day on the mountain'
        db.session.remove()
        db.engine.dispose()


def test_second_start_adds_nothing_and_fails_nothing(tmp_path):
    db_path = tmp_path / 'old_shape_twice.db'
    _old_shape(db_path)

    first = _file_app(db_path)
    with first.app_context():
        db.engine.dispose()

    second = _file_app(db_path)
    with second.app_context():
        assert add_missing_columns(db) == []
        assert db.session.get(Package, 7).name == 'Old package'
        db.session.remove()
        db.engine.dispose()


def test_column_added_by_another_instance_first_is_ignored(tmp_path, monkeypatch):
    """The ALTER fails because the column now exists: no error, nothing added."""
    db_path = tmp_path / 'race.db'
    _old_shape(db_path)
    app = _file_app(db_path)
    with app.app_context():
        engine = db.engine
        with engine.begin() as conn:
            conn.execute(sa.text('ALTER TABLE packages DROP COLUMN duration_label'))

        real_inspect = sa.inspect
        calls = {'n': 0}

        def stale_inspect(bind):
            # The first look at packages misses the column another instance is adding.
            inspector = real_inspect(bind)
            real_get = inspector.get_columns

            def get_columns(name, **kw):
                cols = real_get(name, **kw)
                if name == 'packages' and calls['n'] == 0:
                    calls['n'] += 1
                    with engine.begin() as conn:
                        conn.execute(sa.text('ALTER TABLE packages ADD COLUMN duration_label VARCHAR(120)'))
                return cols
            inspector.get_columns = get_columns
            return inspector

        monkeypatch.setattr('app.services.schema_columns.inspect', stale_inspect)
        assert add_missing_columns(db) == []
        assert 'duration_label' in {c['name'] for c in real_inspect(engine).get_columns('packages')}
        db.session.remove()
        db.engine.dispose()
