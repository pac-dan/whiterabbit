from app import db
from app.utils.clock import utc_now


class CrewSpot(db.Model):
    """Where the crew is today: one run lit up on the mountain map, with a short note."""

    __tablename__ = 'crew_spots'

    id = db.Column(db.Integer, primary_key=True)
    run_ref = db.Column(db.String(10), nullable=True)
    note = db.Column(db.String(200), nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True, default=utc_now, onupdate=utc_now)

    @staticmethod
    def current():
        row = db.session.get(CrewSpot, 1)
        return row if row and row.run_ref else None
