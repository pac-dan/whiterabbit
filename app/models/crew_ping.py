from app import db
from app.utils.clock import utc_now


class CrewRider(db.Model):
    """A crew member on the map. Signed in with Google (google_sub set), kept by a signed cookie.
    Rows without google_sub are riders who joined by name before Google sign-in was switched on."""

    __tablename__ = 'crew_riders'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(24), nullable=False)
    party_id = db.Column(db.Integer, nullable=True, index=True)   # riders who linked up share a number
    party_at = db.Column(db.DateTime, nullable=True)
    lat = db.Column(db.Float, nullable=True)                      # last place they shared
    lon = db.Column(db.Float, nullable=True)
    seen_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    google_sub = db.Column(db.String(40), nullable=True, index=True)   # Google's id for the account
    email = db.Column(db.String(120), nullable=True)
    picture = db.Column(db.String(300), nullable=True)
    news_ok = db.Column(db.Boolean, nullable=True)                # said yes to crew news by email
    news_at = db.Column(db.DateTime, nullable=True)
    banned_at = db.Column(db.DateTime, nullable=True)
    login_at = db.Column(db.DateTime, nullable=True)


class CrewPing(db.Model):
    """'I am here' on the mountain map. It fades by itself after half an hour."""

    __tablename__ = 'crew_pings'

    id = db.Column(db.Integer, primary_key=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)               # 'riders' (looking for riders) or 'here'
    note = db.Column(db.String(60), nullable=True)
    lat = db.Column(db.Float, nullable=False)
    lon = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

    rider = db.relationship('CrewRider', lazy='joined')


class CrewLink(db.Model):
    """One rider asking to link up with the rider behind a ping."""

    __tablename__ = 'crew_links'

    id = db.Column(db.Integer, primary_key=True)
    ping_id = db.Column(db.Integer, db.ForeignKey('crew_pings.id'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    status = db.Column(db.String(6), nullable=False, default='asked')   # asked, yes, no
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    rider = db.relationship('CrewRider', lazy='joined')
    ping = db.relationship('CrewPing', lazy='joined')


class LiftState(db.Model):
    """Whether a lift is closed: what the resort's site says, and what staff say (staff win)."""

    __tablename__ = 'lift_states'

    name = db.Column(db.String(80), primary_key=True)
    closed = db.Column(db.Boolean, nullable=False, default=False)   # from the resort's site
    staff = db.Column(db.String(6), nullable=True)                  # 'open' or 'closed' when staff overrule it
    updated_at = db.Column(db.DateTime, nullable=True, default=utc_now, onupdate=utc_now)
