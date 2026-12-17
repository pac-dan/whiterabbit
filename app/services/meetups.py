"""Meetups: a member says 'be here at this time', on the mountain or in town. Other members
tap 'I'm in'. A meetup stays up until three hours after it starts. Times are Bansko time."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app import db
from app.models.members import Meetup, MeetupGoing, MemberReport
from app.utils.clock import utc_now

BANSKO = ZoneInfo('Europe/Sofia')
UTC = ZoneInfo('UTC')
STAYS_HOURS = 3
MAX_AHEAD_DAYS = 60
MAX_LIVE_EACH = 5


def _text(value, size):
    return ' '.join(str(value or '').split())[:size]


def to_utc(local):
    """'2026-12-20T09:30' in Bansko time, as naive UTC. None if it is not a time."""
    try:
        when = datetime.fromisoformat(str(local or '')[:16])
    except ValueError:
        return None
    return when.replace(tzinfo=BANSKO).astimezone(UTC).replace(tzinfo=None)


def _live():
    return Meetup.query.filter(Meetup.status == 'live', Meetup.starts_at > utc_now() - timedelta(hours=STAYS_HOURS))


def count():
    return _live().count()


def make(rider, data, place=None, staff=False):
    """A new meetup. Returns (meetup, '') or (None, why)."""
    title, where, starts = _text(data.get('title'), 60), _text(data.get('place'), 80), to_utc(data.get('when'))
    now = utc_now()
    if len(title) < 3:
        return None, 'Say what the meetup is.'
    if len(where) < 2:
        return None, 'Say where to meet.'
    if not starts:
        return None, 'Pick the day and time.'
    if starts < now - timedelta(minutes=10):
        return None, 'That time has already gone.'
    if starts > now + timedelta(days=MAX_AHEAD_DAYS):
        return None, 'That is too far ahead.'
    if _live().filter(Meetup.rider_id == rider.id).count() >= MAX_LIVE_EACH:
        return None, 'You have five meetups up already. Call one off first.'
    row = Meetup(rider_id=rider.id, title=title, place=where, starts_at=starts, note=_text(data.get('note'), 200) or None,
                 lat=place[0] if place else None, lon=place[1] if place else None, crew=bool(staff))
    row.going.append(MeetupGoing(rider_id=rider.id))
    db.session.add(row)
    db.session.commit()
    return row, ''


def going(rider, meetup_id, yes):
    row = _live().filter(Meetup.id == (meetup_id or 0)).first()
    if not row:
        return False
    mine = next((g for g in row.going if g.rider_id == rider.id), None)
    if yes and not mine:
        row.going.append(MeetupGoing(rider_id=rider.id))
    elif not yes and mine:
        row.going.remove(mine)
    db.session.commit()
    return True


def call_off(rider, meetup_id):
    row = _live().filter(Meetup.id == (meetup_id or 0), Meetup.rider_id == rider.id).first()
    if not row:
        return False
    row.status = 'off'
    db.session.commit()
    return True


def coming(rider):
    """Meetups a member sees, soonest first."""
    out = []
    for m in _live().order_by(Meetup.starts_at).all():
        local = m.starts_at.replace(tzinfo=UTC).astimezone(BANSKO)
        out.append({'id': m.id, 'title': m.title, 'place': m.place, 'note': m.note or '', 'lat': m.lat, 'lon': m.lon,
                    'by': m.rider.name, 'crew': m.crew, 'mine': m.rider_id == rider.id,
                    'when': local.strftime('%a %d %b, %H:%M'), 'day': local.strftime('%Y-%m-%d'), 'started': m.starts_at <= utc_now(),
                    'going': [g.rider.name for g in m.going], 'in': any(g.rider_id == rider.id for g in m.going)})
    return out


def on_ban(rider, banned):
    if banned:
        Meetup.query.filter_by(rider_id=rider.id, status='live').update({'status': 'banned'})
    else:
        Meetup.query.filter_by(rider_id=rider.id, status='banned').update({'status': 'live'})
    db.session.commit()


def staff_set(meetup_id, status):
    """Staff pull a meetup, or put a hidden one back."""
    row = db.session.get(Meetup, meetup_id or 0)
    if not row or status not in ('live', 'pulled'):
        return False
    row.status = status
    MemberReport.query.filter_by(kind='meetup', target_id=row.id, status='new').update(
        {'status': 'kept' if status == 'live' else 'pulled'})
    db.session.commit()
    return True
