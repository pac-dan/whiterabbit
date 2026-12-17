from app import db
from app.utils.clock import utc_now


class SpotBattle(db.Model):
    """A challenger's clip against the holder's clip at one spot. Members vote until it ends."""
    __tablename__ = 'spot_battles'

    id = db.Column(db.Integer, primary_key=True)
    spot_id = db.Column(db.Integer, db.ForeignKey('map_spots.id', ondelete='CASCADE'), nullable=False, index=True)
    holder_clip_id = db.Column(db.Integer, db.ForeignKey('spot_clips.id', ondelete='CASCADE'), nullable=False)
    challenger_clip_id = db.Column(db.Integer, db.ForeignKey('spot_clips.id', ondelete='CASCADE'), nullable=False)
    status = db.Column(db.String(10), nullable=False, default='open', index=True)   # open, holder, challenger, off
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ends_at = db.Column(db.DateTime, nullable=False, index=True)

    spot = db.relationship('MapSpot', lazy='joined')
    holder_clip = db.relationship('SpotClip', foreign_keys=[holder_clip_id], lazy='joined')
    challenger_clip = db.relationship('SpotClip', foreign_keys=[challenger_clip_id], lazy='joined')
    votes = db.relationship('BattleVote', cascade='all, delete-orphan', lazy='selectin')


class BattleVote(db.Model):
    """One member's vote in one battle."""
    __tablename__ = 'spot_battle_votes'
    __table_args__ = (db.UniqueConstraint('battle_id', 'rider_id', name='uq_spot_battle_vote'),)

    id = db.Column(db.Integer, primary_key=True)
    battle_id = db.Column(db.Integer, db.ForeignKey('spot_battles.id', ondelete='CASCADE'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    clip_id = db.Column(db.Integer, db.ForeignKey('spot_clips.id', ondelete='CASCADE'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class MemberReport(db.Model):
    """A member flagging a clip or a meetup for staff to look at."""
    __tablename__ = 'member_reports'
    __table_args__ = (db.UniqueConstraint('kind', 'target_id', 'rider_id', name='uq_member_report'),)

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(8), nullable=False)                 # 'clip' or 'meetup'
    target_id = db.Column(db.Integer, nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    why = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(6), nullable=False, default='new')   # new, kept (staff said it is fine), pulled
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    rider = db.relationship('CrewRider', lazy='joined')


class Meetup(db.Model):
    """A member saying 'be here at this time'. On the mountain or in town."""
    __tablename__ = 'meetups'

    id = db.Column(db.Integer, primary_key=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    title = db.Column(db.String(60), nullable=False)
    place = db.Column(db.String(80), nullable=False)               # in words: 'Top of the gondola', 'Tipsy Bar'
    lat = db.Column(db.Float, nullable=True)                       # set when the place is marked on the map
    lon = db.Column(db.Float, nullable=True)
    starts_at = db.Column(db.DateTime, nullable=False, index=True) # UTC
    note = db.Column(db.String(200), nullable=True)
    crew = db.Column(db.Boolean, nullable=False, default=False)    # made by Dan or Kevin
    status = db.Column(db.String(8), nullable=False, default='live')   # live, off (maker called it off), pulled (staff)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    rider = db.relationship('CrewRider', lazy='joined')
    going = db.relationship('MeetupGoing', cascade='all, delete-orphan', lazy='selectin')


class MeetupGoing(db.Model):
    """One member saying they are in."""
    __tablename__ = 'meetup_going'
    __table_args__ = (db.UniqueConstraint('meetup_id', 'rider_id', name='uq_meetup_going'),)

    id = db.Column(db.Integer, primary_key=True)
    meetup_id = db.Column(db.Integer, db.ForeignKey('meetups.id', ondelete='CASCADE'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    rider = db.relationship('CrewRider', lazy='joined')
