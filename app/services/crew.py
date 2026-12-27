"""Crew pings on the mountain map.

A rider signs in with Google (GOOGLE_CLIENT_ID set), and a signed cookie remembers
them. Until that setting exists on the host, the old way still works: join with
a name. Once it is set, only Google members count. They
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
_EMAIL = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")


def crew_code():
    """If CREW_CODE is set, joining needs it (hand it out on the day)."""
    return (os.environ.get('CREW_CODE') or '').strip()


def _signer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='crew-rider-cookie-v1')


def cookie_value(rider):
    return _signer().dumps(rider.id)


def whatsapp_link():
    """The crew's WhatsApp invite (setting WHATSAPP_LINK). Only members are shown it."""
    link = (os.environ.get('WHATSAPP_LINK') or '').strip()
    return link if re.fullmatch(r'https://(chat\.whatsapp\.com|whatsapp\.com|wa\.me)/[A-Za-z0-9/_\-?=&.%]{4,200}', link) else ''


def google_client_id():
    """Set GOOGLE_CLIENT_ID and the map is members only: sign in with Google, nothing else."""
    return (os.environ.get('GOOGLE_CLIENT_ID') or '').strip()


def current_rider():
    """The signed-in member, or None. Banned members and (once Google is on) name-only riders do not count."""
    try:
        rider_id = _signer().loads(request.cookies.get(COOKIE, ''), max_age=COOKIE_AGE)
    except BadSignature:
        return None
    rider = db.session.get(CrewRider, rider_id)
    if not rider or rider.banned_at or (google_client_id() and not rider.google_sub):
        return None
    return rider


def verify_google(credential):
    """Ask Google whether this sign-in token is real and meant for us. Returns its claims, or None."""
    import requests
    if not credential or len(credential) > 4096:
        return None
    try:
        reply = requests.get('https://oauth2.googleapis.com/tokeninfo', params={'id_token': credential}, timeout=6)
        claims = reply.json() if reply.status_code == 200 else None
    except Exception:
        return None
    if not isinstance(claims, dict) or claims.get('aud') != google_client_id():
        return None
    if claims.get('iss') not in ('accounts.google.com', 'https://accounts.google.com'):
        return None
    if str(claims.get('email_verified')).lower() != 'true' or not claims.get('sub') or not claims.get('email'):
        return None
    return claims


def sign_in(credential):
    """A member from a Google sign-in: (rider, '') or (None, why)."""
    if not google_client_id():
        return None, 'Google sign-in is not switched on yet.'
    claims = verify_google(credential)
    if not claims:
        return None, 'Google did not confirm that sign-in. Try again.'
    sub, now = str(claims['sub'])[:40], utc_now()
    rider = CrewRider.query.filter_by(google_sub=sub).first()
    if rider and rider.banned_at:
        return None, 'This account has been taken off the crew map.'
    if not rider:
        first = ' '.join(str(claims.get('given_name') or claims.get('name') or '').split())[:24]
        rider = CrewRider(name=first if _NAME.fullmatch(first) else 'Rider', google_sub=sub)
        db.session.add(rider)
    rider.email, rider.picture, rider.login_at = str(claims['email']).lower()[:120], (claims.get('picture') or '')[:300] or None, now
    db.session.commit()
    return rider, ''


def rename(rider, name):
    name = ' '.join((name or '').split())
    if not _NAME.fullmatch(name):
        return 'Use a name of 2 to 24 letters or numbers.'
    rider.name = name
    db.session.commit()
    return ''


def news(rider, yes):
    """Crew news by email: only if they say yes."""
    rider.news_ok, rider.news_at = bool(yes), utc_now()
    db.session.commit()


def ban(rider, yes=True):
    """Take a member off the map (or let them back). Their pings end now; clips, meetups and snow reports hide while banned."""
    rider.banned_at = utc_now() if yes else None
    if yes:
        stop_ping(rider)
        rider.party_id = rider.party_at = None
    db.session.commit()
    from app.services import conditions, meetups, tricks
    tricks.on_ban(rider, yes)
    meetups.on_ban(rider, yes)
    conditions.on_ban(rider, yes)


def join(name, code='', email=''):
    """A rider by name and email (only while Google sign-in is off), or None with the reason it was refused.
    The email is typed, not proven: nobody is sent a link. The same email on another phone is the same member."""
    if google_client_id():
        return None, 'Sign in with Google to join the crew map.'
    name = ' '.join((name or '').split())
    if not _NAME.fullmatch(name):
        return None, 'Use a name of 2 to 24 letters or numbers.'
    email = (email or '').strip().lower()
    if len(email) > 120 or not _EMAIL.fullmatch(email):
        return None, 'Type your email address to join.'
    if crew_code() and (code or '').strip().lower() != crew_code().lower():
        return None, 'That crew code is not right. Ask the crew for today\'s code.'
    rider = CrewRider.query.filter_by(email=email).first()
    if rider and rider.banned_at:
        return None, 'This account has been taken off the crew map.'
    if rider and rider.google_sub:      # a Google member's email cannot be borrowed by typing it
        return None, 'That email belongs to a Google sign-in. Use a different one.'
    if not rider:
        rider = CrewRider(name=name, email=email)
        db.session.add(rider)
    rider.name, rider.login_at = name, utc_now()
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


def state(rider, staff=False):
    """Everything the map needs for this rider, as plain data."""
    from app.services import rider_reports, meetups, tricks
    lift_status.refresh_if_old()
    now_closed = rider_reports.closed_now(rider)    # the resort's word, riders' reports, staff
    pings = live_pings()
    if not rider:
        return {'me': None, 'out': len(pings), **now_closed, 'needsCode': bool(crew_code()),
                'meetupCount': meetups.count(), 'spots': tricks.spots(None, staff)}
    now = utc_now()
    party = party_of(rider)
    mates = {r.id for r in party}
    mine = {l.ping_id: l for l in CrewLink.query.filter_by(rider_id=rider.id).all()}
    my = next((p for p in pings if p.rider_id == rider.id), None)
    asks = CrewLink.query.filter_by(ping_id=my.id, status='asked').all() if my else []
    fresh = now - timedelta(minutes=SEEN_MINUTES)
    return {
        'me': {'id': rider.id, 'name': rider.name, 'party': in_party(rider) and bool(party),
               'google': bool(rider.google_sub), 'email': bool(rider.email), 'news': rider.news_ok, 'picture': rider.picture or ''},
        'meetups': meetups.coming(rider), 'spots': tricks.spots(rider), 'whatsapp': whatsapp_link(),
        'pings': [{'id': p.id, 'rider': p.rider_id, 'name': p.rider.name, 'kind': p.kind, 'note': p.note or '', 'lat': p.lat, 'lon': p.lon,
                   'left': max(1, round((p.expires_at - now).total_seconds() / 60)), 'mine': p.rider_id == rider.id,
                   'mate': p.rider_id in mates, 'asked': mine[p.id].status if p.id in mine else ''} for p in pings],
        'asks': [{'id': l.id, 'name': l.rider.name} for l in asks],
        'party': [{'id': r.id, 'name': r.name, 'lat': r.lat, 'lon': r.lon,
                   'ago': round((now - r.seen_at).total_seconds() / 60)} if r.seen_at and r.seen_at > fresh and r.lat is not None
                  else {'id': r.id, 'name': r.name, 'lat': None, 'lon': None, 'ago': None} for r in party],
        **now_closed, 'minutes': PING_MINUTES,
    }
