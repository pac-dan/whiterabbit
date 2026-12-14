from app import db
from app.utils.clock import utc_now


class RiderReport(db.Model):
    """A rider on the mountain saying a run or lift is really open or closed. Fades after a few hours."""

    __tablename__ = 'rider_reports'

    id = db.Column(db.Integer, primary_key=True)
    target = db.Column(db.String(90), nullable=False, index=True)    # 'run:3' or 'lift:Plato'
    says = db.Column(db.String(6), nullable=False)                    # 'open' or 'closed'
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

    rider = db.relationship('CrewRider', lazy='joined')


class ReportVote(db.Model):
    """Another rider saying a report is still true, or not any more."""

    __tablename__ = 'rider_report_votes'
    __table_args__ = (db.UniqueConstraint('report_id', 'rider_id', name='uq_rider_report_vote'),)

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('rider_reports.id', ondelete='CASCADE'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False)
    still = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
