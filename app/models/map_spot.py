from app import db
from app.utils.clock import utc_now


class MapSpot(db.Model):
    """A named place on the mountain map with a clip. The newest clip that is 'live' holds it.
    A challenger's clip waits in a battle; if it wins it becomes live, and so the holder."""

    __tablename__ = 'map_spots'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    lat = db.Column(db.Float, nullable=False)
    lon = db.Column(db.Float, nullable=False)
    sponsor_name = db.Column(db.String(80), nullable=True)
    sponsor_url = db.Column(db.String(300), nullable=True)
    is_live = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    clips = db.relationship('SpotClip', backref='spot', cascade='all, delete-orphan',
                            order_by='SpotClip.id.desc()', lazy='selectin')

    @property
    def held(self):
        """Clips that hold or once held the spot, newest first (not pulled, not lost, not still in a battle)."""
        return [c for c in self.clips if (c.state or 'live') == 'live' and not c.hidden]

    @property
    def holder(self):
        """The newest live clip: its rider holds the spot."""
        held = self.held
        return held[0] if held else None

    def public(self):
        return {'id': self.id, 'name': self.name, 'lat': self.lat, 'lon': self.lon,
                'sponsor': self.sponsor_name or '', 'sponsorUrl': self.sponsor_url or '',
                'holder': self.holder.rider, 'clips': [c.public() for c in self.held]}

    def teaser(self):
        """What a visitor who has not signed in gets: the place and who holds it, no clips."""
        return {'id': self.id, 'name': self.name, 'lat': self.lat, 'lon': self.lon, 'sponsor': self.sponsor_name or '',
                'sponsorUrl': self.sponsor_url or '', 'locked': True, 'holder': self.holder.rider, 'clips': []}

    @staticmethod
    def live():
        return [s for s in MapSpot.query.filter_by(is_live=True).order_by(MapSpot.id).all() if s.holder]


class SpotClip(db.Model):
    """One rider's clip at a spot. Older clips stay as the spot's history."""

    __tablename__ = 'spot_clips'

    id = db.Column(db.Integer, primary_key=True)
    spot_id = db.Column(db.Integer, db.ForeignKey('map_spots.id'), nullable=False, index=True)
    rider = db.Column(db.String(80), nullable=False)
    trick = db.Column(db.String(120), nullable=True)
    youtube_id = db.Column(db.String(11), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=True, index=True)   # None when staff added it
    state = db.Column(db.String(10), nullable=True)   # None or 'live', 'battle' (challenging), 'lost'
    hidden = db.Column(db.String(8), nullable=True)   # why nobody sees it: 'reports', 'staff' or 'ban'

    def public(self):
        return {'id': self.id, 'rider': self.rider, 'trick': self.trick or '', 'video': self.youtube_id,
                'when': self.created_at.strftime('%d %b %Y') if self.created_at else ''}


class SpotOffer(db.Model):
    """A clip a rider sent in for the map, with the place it happened. Staff put it on the map or say no."""

    __tablename__ = 'spot_offers'

    id = db.Column(db.Integer, primary_key=True)
    rider = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    trick = db.Column(db.String(120), nullable=True)
    spot_name = db.Column(db.String(80), nullable=True)
    youtube_id = db.Column(db.String(11), nullable=False)
    lat = db.Column(db.Float, nullable=False)
    lon = db.Column(db.Float, nullable=False)
    found_by = db.Column(db.String(10), nullable=True)      # how the place was found: gps, tap, file or mark
    status = db.Column(db.String(6), nullable=False, default='new')   # new, live, no
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    def title(self):
        """The spot's name if the rider gave one, else 'Kev's backflip'."""
        return self.spot_name or f"{self.rider}'s {self.trick.lower() if self.trick else 'clip'}"
