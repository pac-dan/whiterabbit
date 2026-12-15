from app import db
from app.utils.clock import utc_now


class RunTag(db.Model):
    """What a run is good for ('learning toe side', 'side hits'). Riders suggest; staff approve."""

    __tablename__ = 'run_tags'

    id = db.Column(db.Integer, primary_key=True)
    run_ref = db.Column(db.String(8), nullable=False, index=True)
    text = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(8), nullable=False, default='waiting', index=True)   # waiting, live, binned
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=True)   # None when staff added it
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    rider = db.relationship('CrewRider', lazy='joined')


class RunTagVote(db.Model):
    """One rider agreeing with one live tag."""

    __tablename__ = 'run_tag_votes'
    __table_args__ = (db.UniqueConstraint('tag_id', 'rider_id', name='uq_run_tag_vote'),)

    id = db.Column(db.Integer, primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey('run_tags.id', ondelete='CASCADE'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
