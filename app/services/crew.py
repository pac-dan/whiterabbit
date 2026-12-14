"""Crew pings on the mountain map.

A rider joins with a name (a signed cookie remembers them; no password). They
can ping a place for half an hour, ask to link up with another rider's ping,
and riders who linked up form a party who can see where each other last were.
Only riders who joined can see pings. Nobody's place is shared unless they ping.
"""
import os
import re
from datetime import timedelta
from itsdangerous import URLSafeTimedSerializer, BadSignature
from flask import current_app, request

from app import db
from app.models.crew_ping import CrewRider, CrewPing, CrewLink
from app.services import mountain_map, lift_status
from app.utils.clock import utc_now

COOKIE = 'mc_rider'
COOKIE_AGE = 120 * 86400
PING_MINUTES = 30
PARTY_HOURS = 12
SEEN_MINUTES = 45          # a party member's place is shown for this long after they last shared it
KINDS = {'riders': 'Looking for riders', 'here': 'On the mountain'}
_NAME = re.compile(r"[A-Za-z0-9À-ɏЀ-ӿ][A-Za-z0-9À-ɏЀ-ӿ '.\-]{1,23}")


def crew_code():
    """If CREW_CODE is set, joining needs it (hand it out on the day)."""
    return (os.environ.get('CREW_CODE') or '').strip()


def _signer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='crew-rider-cookie-v1')


def cookie_value(rider):
    return _signer().dumps(rider.id)


def current_rider():
    try:
        rider_id = _signer().loads(request.cookies.get(COOKIE, ''), max_age=COOKIE_AGE)
    except BadSignature:
        return None
    return db.session.get(CrewRider, rider_id)


def join(name, code=''):
    """A new rider, or None with the reason it was refused."""
    name = ' '.join((name or '').split())
    if not _NAME.fullmatch(name):
        return None, 'Use a name of 2 to 24 letters or numbers.'
    if crew_code() and (code or '').strip().lower() != crew_code().lower():
        return None, 'That crew code is not right. Ask the crew for today\'s code.'
    rider = CrewRider(name=name)
    db.session.add(rider)
    db.session.commit()
    return rider, ''


def place_from(data):
    """A (lat, lon) on the map from posted numbers, or None."""
    try:
        lat, lon = float(data.get('lat')), float(data.get('lon'))
    except (TypeError, ValueError):
        return None
    return (lat, lon) if mountain_map.on_the_map(lon, lat) else None


def live_pings():
    return CrewPing.query.filter(CrewPing.expires_at > utc_now()).order_by(CrewPing.id).all()


def my_ping(rider):
    return CrewPing.query.filter(CrewPing.rider_id == rider.id, CrewPing.expires_at > utc_now()).first()


def ping(rider, place, kind, note):
    """One live ping per rider: a new one replaces the old one."""
    now = utc_now()
    old = my_ping(rider)
    if old:
        old.expires_at = now
    row = CrewPing(rider_id=rider.id, kind=kind if kind in KINDS else 'here', note=' '.join((note or '').split())[:60] or None,
                   lat=place[0], lon=place[1], created_at=now, expires_at=now + timedelta(minutes=PING_MINUTES))
    rider.lat, rider.lon, rider.seen_at = place[0], place[1], now
    db.session.add(row)
    db.session.commit()
    return row


def stop_ping(rider):
    row = my_ping(rider)
    if row:
        row.expires_at = utc_now()
        db.session.commit()


def here(rider, place):
    rider.lat, rider.lon, rider.seen_at = place[0], place[1], utc_now()
    db.session.commit()


def in_party(rider):
    return bool(rider.party_id and rider.party_at and rider.party_at > utc_now() - timedelta(hours=PARTY_HOURS))


def party_of(rider):
    """The other riders in this rider's party."""
    if not in_party(rider):
        return []
    since = utc_now() - timedelta(hours=PARTY_HOURS)
    return CrewRider.query.filter(CrewRider.party_id == rider.party_id, CrewRider.party_at > since,
                                  CrewRider.id != rider.id).order_by(CrewRider.id).all()


def ask(rider, ping_id):
    """Ask to link up with a ping. Returns the ask, or None if that ping is gone or is theirs."""
    target = db.session.get(CrewPing, ping_id)
    if not target or target.expires_at <= utc_now() or target.rider_id == rider.id:
        return None
    link = CrewLink.query.filter_by(ping_id=target.id, rider_id=rider.id).first()
    if not link:
        link = CrewLink(ping_id=target.id, rider_id=rider.id)
        db.session.add(link)
        db.session.commit()
    return link


def answer(rider, link_id, yes):
    """The rider behind the ping says yes or no. Yes puts both in one party."""
    link = db.session.get(CrewLink, link_id)
    if not link or link.ping.rider_id != rider.id or link.status != 'asked':
        return None
    link.status = 'yes' if yes else 'no'
    if yes:
        now = utc_now()
        if not in_party(rider):
            rider.party_id = rider.id
        rider.party_at = now
        link.rider.party_id, link.rider.party_at = rider.party_id, now
    db.session.commit()
    return link


def leave(rider):
    rider.party_id = rider.party_at = None
    db.session.commit()


def state(rider):
    """Everything the map needs for this rider, as plain data."""
    from app.services import rider_reports
    lift_status.refresh_if_old()
    now_closed = rider_reports.closed_now(rider)    # the resort's word, riders' reports, staff
    pings = live_pings()
    if not rider:
        return {'me': None, 'out': len(pings), **now_closed, 'needsCode': bool(crew_code())}
    now = utc_now()
    party = party_of(rider)
    mates = {r.id for r in party}
    mine = {l.ping_id: l for l in CrewLink.query.filter_by(rider_id=rider.id).all()}
    my = next((p for p in pings if p.rider_id == rider.id), None)
    asks = CrewLink.query.filter_by(ping_id=my.id, status='asked').all() if my else []
    fresh = now - timedelta(minutes=SEEN_MINUTES)
    return {
        'me': {'id': rider.id, 'name': rider.name, 'party': in_party(rider) and bool(party)},
        'pings': [{'id': p.id, 'rider': p.rider_id, 'name': p.rider.name, 'kind': p.kind, 'note': p.note or '', 'lat': p.lat, 'lon': p.lon,
                   'left': max(1, round((p.expires_at - now).total_seconds() / 60)), 'mine': p.rider_id == rider.id,
                   'mate': p.rider_id in mates, 'asked': mine[p.id].status if p.id in mine else ''} for p in pings],
        'asks': [{'id': l.id, 'name': l.rider.name} for l in asks],
        'party': [{'id': r.id, 'name': r.name, 'lat': r.lat, 'lon': r.lon,
                   'ago': round((now - r.seen_at).total_seconds() / 60)} if r.seen_at and r.seen_at > fresh and r.lat is not None
                  else {'id': r.id, 'name': r.name, 'lat': None, 'lon': None, 'ago': None} for r in party],
        **now_closed, 'minutes': PING_MINUTES,
    }
