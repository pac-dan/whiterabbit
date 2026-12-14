"""Riders correcting the resort: "this run is actually open", "that lift is actually closed".

A report shows at once as a rider's word next to the resort's. It changes the map's
colours and the way-finder only when two riders agree (and more riders agree than
disagree), so one joker cannot close the mountain. Others tap "still true" or "not any
more"; two "not any more" take a report down. Reports fade after three hours. Staff
setting a lift in admin beats everything.
"""
from datetime import timedelta

from app import db
from app.models.crew_ping import LiftState
from app.models.rider_report import RiderReport, ReportVote
from app.services import lift_status, mountain_map
from app.utils.clock import utc_now

HOURS = 3
GONE = 2          # "not any more" taps that take a report down
TRUST = 2         # riders who must agree before the map's colours follow them
SAYS = ('open', 'closed')


def valid(target):
    kind, _, name = str(target or '').partition(':')
    return (kind == 'run' and name in mountain_map.run_refs()) or (kind == 'lift' and name in lift_status.lift_names())


def live_reports():
    return RiderReport.query.filter(RiderReport.expires_at > utc_now()).order_by(RiderReport.id).all()


def report(rider, target, says):
    """One live report per rider per run or lift: a new one replaces theirs."""
    if not valid(target):
        return None, 'That run or lift is not on the map.'
    if says not in SAYS:
        return None, 'Say open or closed.'
    now = utc_now()
    for old in RiderReport.query.filter(RiderReport.target == target, RiderReport.rider_id == rider.id, RiderReport.expires_at > now):
        old.expires_at = now
    row = RiderReport(target=target, says=says, rider_id=rider.id, created_at=now, expires_at=now + timedelta(hours=HOURS))
    db.session.add(row)
    db.session.commit()
    return row, 'Thanks. Riders can see it now.'


def vote(rider, report_id, still):
    """Still true, or not any more. Not on your own report."""
    row = db.session.get(RiderReport, report_id) if isinstance(report_id, int) else None
    if not row or row.expires_at <= utc_now() or row.rider_id == rider.id:
        return None
    mark = ReportVote.query.filter_by(report_id=row.id, rider_id=rider.id).first() or ReportVote(report_id=row.id, rider_id=rider.id, still=still)
    mark.still, mark.created_at = still, utc_now()
    db.session.add(mark)
    db.session.flush()
    if ReportVote.query.filter_by(report_id=row.id, still=False).count() >= GONE:
        row.expires_at = utc_now()
    db.session.commit()
    return row


def remove(report_id):
    row = db.session.get(RiderReport, report_id)
    if row:
        row.expires_at = utc_now()
        db.session.commit()
    return row


def summary(rider=None):
    """{target: {says, riders, ago, id, mine, voted, trusted}} for every run or lift riders are talking about.

    'says' is the side more riders back (the newer one on a tie); 'riders' how many back it."""
    now, reports = utc_now(), live_reports()
    if not reports:
        return {}
    votes = ReportVote.query.filter(ReportVote.report_id.in_([r.id for r in reports])).all()
    by_report = {}
    for v in votes:
        by_report.setdefault(v.report_id, []).append(v)
    out = {}
    for target in {r.target for r in reports}:
        mine = [r for r in reports if r.target == target]
        word = {}      # each rider counts once, for their newest word: a report, or a "still true" tap
        for when, who, side in sorted([(r.created_at, r.rider_id, r.says) for r in mine] +
                                      [(v.created_at, v.rider_id, r.says) for r in mine for v in by_report.get(r.id, []) if v.still]):
            word[who] = side
        backers = {side: {who for who, said in word.items() if said == side} for side in SAYS}
        newest = max(mine, key=lambda r: r.id)
        says = max(SAYS, key=lambda s: (len(backers[s]), newest.says == s))
        top = max((r for r in mine if r.says == says), key=lambda r: r.id)
        my_vote = next((v for v in by_report.get(top.id, []) if rider and v.rider_id == rider.id), None)
        out[target] = {'says': says, 'riders': len(backers[says]), 'against': len(backers['open' if says == 'closed' else 'closed']),
                       'ago': max(0, round((now - top.created_at).total_seconds() / 60)), 'id': top.id,
                       'mine': bool(rider and top.rider_id == rider.id), 'voted': '' if not my_vote else ('still' if my_vote.still else 'gone'),
                       'trusted': len(backers[says]) >= TRUST and len(backers[says]) > len(backers['open' if says == 'closed' else 'closed'])}
    return out


def closed_now(rider=None):
    """What the map should treat as closed: the resort's word, then riders where two agree, then staff on lifts."""
    lifts, runs = set(lift_status.closed_names()), set(lift_status.closed_runs())
    resort = {'lifts': sorted(lifts), 'runs': lift_status.closed_runs()}
    staff = {r.name for r in LiftState.query.filter(LiftState.staff.isnot(None)).all()}
    talk = summary(rider)
    for target, word in talk.items():
        if not word['trusted']:
            continue
        kind, _, name = target.partition(':')
        bag = runs if kind == 'run' else lifts
        if kind == 'lift' and name in staff:
            continue
        (bag.add if word['says'] == 'closed' else bag.discard)(name)
    order = {ref: i for i, ref in enumerate(r['ref'] for r in mountain_map.runs())}
    return {'closed': [n for n in lift_status.lift_names() if n in lifts], 'closedRuns': sorted(runs, key=lambda r: order.get(r, 99)),
            'resort': resort, 'reports': talk}
