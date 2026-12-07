"""Whether bookings are kept (GAPS.md G-06).

"Kept" means the database is not SQLite in memory and not a SQLite file under
a temp folder (/tmp, %TEMP%). bookings_are_kept() is the one place that
decides it; payments_closed() applies it outside debug and testing mode.
"""
import os
import tempfile

from flask import current_app
from sqlalchemy.engine import make_url

NOT_KEPT_WARNING = 'Bookings are not being kept. Do not take payments.'


def _temp_folders():
    folders = {tempfile.gettempdir(), '/tmp'}
    for name in ('TEMP', 'TMP', 'TMPDIR'):
        if os.environ.get(name):
            folders.add(os.environ[name])
    return {os.path.normcase(os.path.realpath(f)) for f in folders}


def _is_under(path, folder):
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:  # different drives on Windows
        return False


def bookings_are_kept(uri=None):
    """True unless the database is SQLite in memory or a SQLite file in a temp folder."""
    if uri is None:
        from app import db
        url = db.engine.url  # Flask-SQLAlchemy has made relative SQLite paths absolute
    else:
        url = make_url(uri)
    if not url.drivername.startswith('sqlite'):
        return True
    database = url.database or ''
    if database in ('', ':memory:') or database.startswith('file::memory:') \
            or url.query.get('mode') == 'memory':
        return False
    if database.startswith('file:'):
        database = database[len('file:'):].split('?', 1)[0]
    path = os.path.normcase(os.path.realpath(os.path.abspath(database)))
    return not any(_is_under(path, folder) for folder in _temp_folders())


def payments_closed(app=None):
    """Outside debug and testing mode, payments are closed when bookings are not kept."""
    app = app or current_app
    if app.debug or app.testing:
        return False
    return not bookings_are_kept()
