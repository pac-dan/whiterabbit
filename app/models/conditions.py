from app import db


class WeatherRead(db.Model):
    """The last forecast read from outside, kept so the map never waits on it. One row, id 1."""
    __tablename__ = 'weather_reads'

    id = db.Column(db.Integer, primary_key=True)                    # always 1
    body = db.Column(db.Text, nullable=True)                        # the trimmed forecast, as JSON
    read_at = db.Column(db.DateTime, nullable=True)                 # last good read, UTC
    tried_at = db.Column(db.DateTime, nullable=True)                # last try, good or not (spaces the tries out)
    failed = db.Column(db.Boolean, nullable=False, default=False)   # the last try failed or did not finish


class SnowReport(db.Model):
    """A member saying what it is like up there: where they are, a few taps and one short line. Shows until Bansko midnight."""
    __tablename__ = 'snow_reports'

    id = db.Column(db.Integer, primary_key=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    place = db.Column(db.String(8), nullable=False)                 # base, low, mid, top
    snow = db.Column(db.String(8), nullable=True)                   # powder, groomed, icy, slush
    sight = db.Column(db.String(8), nullable=True)                  # clear, flat, cloud
    wind = db.Column(db.String(8), nullable=True)                   # calm, breezy, strong
    queue = db.Column(db.String(8), nullable=True)                  # none, q15, q30, q60
    note = db.Column(db.String(80), nullable=True)
    crew = db.Column(db.Boolean, nullable=False, default=False)     # posted by Dan or Kevin
    status = db.Column(db.String(8), nullable=False, default='live')   # live, off (taken down or replaced), hidden (flags), pulled (staff), banned
    created_at = db.Column(db.DateTime, nullable=False)             # UTC
    expires_at = db.Column(db.DateTime, nullable=False, index=True)    # the next Bansko midnight, UTC

    rider = db.relationship('CrewRider', lazy='joined')
    backs = db.relationship('SnowBack', cascade='all, delete-orphan', lazy='selectin')


class SnowBack(db.Model):
    """One member saying a report is still true."""
    __tablename__ = 'snow_backs'
    __table_args__ = (db.UniqueConstraint('report_id', 'rider_id', name='uq_snow_back'),)

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('snow_reports.id', ondelete='CASCADE'), nullable=False, index=True)
    rider_id = db.Column(db.Integer, db.ForeignKey('crew_riders.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False)             # UTC; moved forward when they tap again
