"""Which lifts and runs are closed right now.

Read from the resort's own website (the open/closed marks on banskoski.com) at
most once every ten minutes, and kept in the database. Staff can overrule any
lift in admin. Runs are kept in the same table under "run:<number>". Set LIFT_FEED=off to stop reading the resort's site.
"""
import os
import re
from datetime import timedelta

from flask import current_app

from app import db
from app.models.crew_ping import LiftState
from app.services import mountain_map
from app.utils.clock import utc_now

PAGE = 'https://banskoski.com/en/page/lifts-and-ski-slopes'
EVERY = timedelta(minutes=10)
CHECKED = '_checked'
# The resort's name for a lift -> our names for it.
NAMES = {'Cabin': ['Bansko to Chalin Valog', 'Chalin Valog to Banderishka Polyana'], 'Mosta': ['Mosta'], 'Kolarski': ['Kolarski'],
         'Banderitsa 1': ['Banderitsa 1'], 'Banderitsa 2': ['Banderitsa 2'], 'Shiligarnik': ['Shiligarnik'],
         'Chalin Valog': ['Chalin Valog'], 'Todorka': ['Todorka'], 'Plato': ['Plato'], 'Stara kotva': ['Stara kotva'],
         'Detska kotva': ['Detska kotva'], 'Panitsa B': ['Panitsa B'], 'Vlek Chalin': ['Vlek Chalin'], 'Tsarna Mogila': ['Tsarna Mogila']}
# The resort's name for a slope -> our run numbers (a link run follows the run it joins).
SLOPES = {'Kolarski': ['1'], 'Banderitsa': ['2'], 'Plato 1': ['3'], 'Balkaniada': ['4', '4a'], 'Shiligarnik 1': ['5', '5a'],
          'Todorka': ['6'], 'Stara pista': ['7'], 'Ulen': ['8'], 'Tomba': ['9', '9a'], 'Shiligarnik 2': ['10'],
          'Plato 2': ['11'], 'Strazhite': ['12'], 'Chalin Valog 2': ['15'], 'Chalin Valog 1': ['16'],
          'Ski road 1': ['17'], 'Ski road 2': ['18']}
RUN = 'run:'
SPLIT = re.compile(r'<h3>\s*Ski slopes\s*</h3>')
_ROW = re.compile(r'<span class="title">\s*([^<]+?)\s*</span>\s*<span class="status">\s*<img[^>]*src="[^"]*/(open|close)\.png"')


def lift_names():
    return [lift['name'] for lift in mountain_map.map_data()['lifts']]


def read(html):
    """{our lift name: closed?} from the resort's page: the rows above its "Ski slopes" heading."""
    out = {}
    for title, mark in _ROW.findall(SPLIT.split(html or '', maxsplit=1)[0]):
        for name in NAMES.get(title, []):
            out.setdefault(name, mark == 'close')
    return out


def read_runs(html):
    """{'run:<number>': closed?} from the rows under the page's "Ski slopes" heading."""
    halves = SPLIT.split(html or '', maxsplit=1)
    out = {}
    for title, mark in _ROW.findall(halves[1] if len(halves) > 1 else ''):
        for ref in SLOPES.get(title, []):
            out.setdefault(RUN + ref, mark == 'close')
    return out


def save(marks):
    for name, closed in marks.items():
        row = db.session.get(LiftState, name) or LiftState(name=name)
        row.closed = closed
        db.session.add(row)
    stamp = db.session.get(LiftState, CHECKED) or LiftState(name=CHECKED)
    stamp.closed, stamp.updated_at = not marks, utc_now()    # closed=True here means the last read failed
    db.session.add(stamp)
    db.session.commit()


def refresh_if_old():
    """Read the resort's page if the last read is over ten minutes old. Never raises."""
    if current_app.config.get('TESTING') or os.environ.get('LIFT_FEED', '').lower() == 'off':
        return
    try:
        stamp = db.session.get(LiftState, CHECKED)
        if stamp and stamp.updated_at and stamp.updated_at > utc_now() - EVERY:
            return
        import requests
        try:
            page = requests.get(PAGE, timeout=4, headers={'User-Agent': 'Mozilla/5.0 (compatible; mountain-map)'})
            marks = read(page.text) if page.status_code == 200 else {}
            slopes = read_runs(page.text) if page.status_code == 200 else {}
        except requests.RequestException:
            marks, slopes = {}, {}
        if len(marks) < 8:      # the page changed or did not load: keep what we had
            marks = {}
        elif len(slopes) >= 10:
            marks.update(slopes)
        save(marks)
    except Exception:           # the map must still load if this goes wrong
        db.session.rollback()
        current_app.logger.warning('Lift status read failed', exc_info=True)


def closed_names():
    rows = {r.name: r for r in LiftState.query.all()}
    out = []
    for name in lift_names():
        row = rows.get(name)
        if row and (row.staff == 'closed' or (row.staff != 'open' and row.closed)):
            out.append(name)
    return out


def closed_runs():
    """Run numbers the resort marks closed."""
    refs = mountain_map.run_refs()
    rows = LiftState.query.filter(LiftState.name.like(RUN + '%'), LiftState.closed.is_(True)).all()
    return sorted((r.name[len(RUN):] for r in rows if r.name[len(RUN):] in refs), key=lambda ref: (int(''.join(c for c in ref if c.isdigit()) or 0), ref))


def checked_at():
    """When the resort's page was last read well, or None."""
    stamp = db.session.get(LiftState, CHECKED)
    return stamp.updated_at if stamp and not stamp.closed else None


def board():
    """Every lift for the admin page: what the resort says, and what staff say."""
    rows = {r.name: r for r in LiftState.query.all()}
    stamp = rows.get(CHECKED)
    lifts = [{'name': name, 'resort': None if name not in rows else ('closed' if rows[name].closed else 'open'),
              'staff': rows[name].staff if name in rows else None} for name in lift_names()]
    return {'lifts': lifts, 'checked': stamp.updated_at if stamp else None, 'failed': bool(stamp and stamp.closed)}


def overrule(name, staff):
    if name not in lift_names():
        return False
    row = db.session.get(LiftState, name) or LiftState(name=name, closed=False)
    row.staff = staff if staff in ('open', 'closed') else None
    db.session.add(row)
    db.session.commit()
    return True
