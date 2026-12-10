"""A guest's own film page. The guest's email is the account: no password.

A signed link (sent by email, or copied by staff from the booking) signs the
guest in; a signed cookie keeps them in for 90 days. Films are the links staff
delivered on each booking; YouTube links play on the page (they must be
Unlisted, not Private, to play outside YouTube).
"""
import re
from itsdangerous import URLSafeTimedSerializer, BadSignature
from flask import current_app, request

from app import db
from app.models.public_booking import PublicBooking

COOKIE = 'mc_guest'
COOKIE_AGE = 90 * 86400
LINK_AGE = 30 * 86400
_YOUTUBE = re.compile(r'^https://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})')


def _signer(salt):
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=salt)


def sign_in_token(email):
    return _signer('guest-films-link-v1').dumps(email.strip().lower())


def email_from_token(token):
    try:
        return _signer('guest-films-link-v1').loads(token or '', max_age=LINK_AGE)
    except BadSignature:
        return None


def cookie_value(email):
    return _signer('guest-films-cookie-v1').dumps(email)


def signed_in_email():
    try:
        return _signer('guest-films-cookie-v1').loads(request.cookies.get(COOKIE, ''), max_age=COOKIE_AGE)
    except BadSignature:
        return None


def youtube_id(link):
    match = _YOUTUBE.match(link or '')
    return match.group(1) if match else None


def films_for(email):
    """Every paid booking under this email, newest first, with its films."""
    orders = (PublicBooking.query.filter(db.func.lower(PublicBooking.customer_email) == email, PublicBooking.paid_at.isnot(None))
              .order_by(PublicBooking.created_at.desc()).all())
    out = []
    for order in orders:
        links = [l.strip() for l in (order.video_links or '').splitlines() if l.strip()] if order.delivered_at else []
        out.append({'booking': order,
                    'videos': [youtube_id(l) for l in links if youtube_id(l)],
                    'files': [l for l in links if not youtube_id(l)]})
    return out
