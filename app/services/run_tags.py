"""What each run is good for. Riders who joined the crew map suggest a tag for a run;
Dan or Kevin approve or bin it in admin; approved tags show on the map for everyone
and riders can agree with them. Staff add tags directly."""
import re

from app import db
from app.models.run_tag import RunTag, RunTagVote
from app.services import mountain_map
from app.utils.clock import utc_now

MAX_WAITING = 10
_TEXT = re.compile(r"[A-Za-z0-9À-ɏЀ-ӿ][A-Za-z0-9À-ɏЀ-ӿ '.&/\-]{1,29}")
STARTERS = ['Learning toe side', 'Learning heel side', 'First carves', 'Side hits', 'Rollers', 'Wide and quiet',
            'Trees nearby', 'Fast way down', 'Keep your speed', 'Busy at lunch', 'Icy by afternoon', 'Good for filming']


def clean(text):
    text = ' '.join(str(text or '').split())
    return text if _TEXT.fullmatch(text) else None


def _same(ref, text):
    return RunTag.query.filter(RunTag.run_ref == ref, db.func.lower(RunTag.text) == text.lower()).first()


def suggest(rider, ref, text, staff=False):
    """A new tag for a run: live at once from staff, waiting from a rider. Returns (tag, message) or (None, why)."""
    ref = str(ref or '')
    if ref not in mountain_map.run_refs():
        return None, 'That run is not on the map.'
    text = clean(text)
    if not text:
        return None, 'Use 2 to 30 letters or numbers.'
    old = _same(ref, text)
    if old:
        if staff and old.status != 'live':
            old.status, old.reviewed_at = 'live', utc_now()
            db.session.commit()
            return old, 'Added.'
        if old.status == 'live':
            if rider and not _vote(old.id, rider.id):
                db.session.add(RunTagVote(tag_id=old.id, rider_id=rider.id))
                db.session.commit()
            return old, 'That one is already on this run. Your vote is counted.'
        if old.status == 'waiting':
            return old, 'Thanks. That one is already waiting for Dan or Kevin to check.'
        return None, 'That one was turned down for this run.'
    if not staff:
        if not rider:
            return None, 'Join the crew map first.'
        if RunTag.query.filter_by(rider_id=rider.id, status='waiting').count() >= MAX_WAITING:
            return None, 'You have 10 waiting already. Give Dan and Kevin a moment to check them.'
    tag = RunTag(run_ref=ref, text=text, status='live' if staff else 'waiting',
                 rider_id=None if staff else rider.id, reviewed_at=utc_now() if staff else None)
    db.session.add(tag)
    db.session.commit()
    return tag, 'Added.' if staff else 'Thanks. Dan or Kevin will check it, then it shows on the map.'


def _vote(tag_id, rider_id):
    return RunTagVote.query.filter_by(tag_id=tag_id, rider_id=rider_id).first()


def agree(rider, tag_id):
    """Tap once to agree, again to take it back. False when the tag is not live."""
    tag = db.session.get(RunTag, tag_id) if isinstance(tag_id, int) else None
    if not tag or tag.status != 'live':
        return False
    vote = _vote(tag.id, rider.id)
    if vote:
        db.session.delete(vote)
    else:
        db.session.add(RunTagVote(tag_id=tag.id, rider_id=rider.id))
    db.session.commit()
    return True


def review(tag_id, ok):
    """Staff say yes (live) or no (binned)."""
    tag = db.session.get(RunTag, tag_id)
    if not tag:
        return None
    tag.status, tag.reviewed_at = ('live' if ok else 'binned'), utc_now()
    if not ok:
        RunTagVote.query.filter_by(tag_id=tag.id).delete()
    db.session.commit()
    return tag


def waiting():
    return RunTag.query.filter_by(status='waiting').order_by(RunTag.id).all()


def live_rows():
    return RunTag.query.filter_by(status='live').order_by(RunTag.run_ref, RunTag.text).all()


def live(rider=None):
    """{run ref: [{id, text, votes, mine}]}, most votes first."""
    tags = live_rows()
    counts = dict(db.session.query(RunTagVote.tag_id, db.func.count(RunTagVote.id)).group_by(RunTagVote.tag_id).all())
    mine = {v.tag_id for v in RunTagVote.query.filter_by(rider_id=rider.id).all()} if rider else set()
    out = {}
    for t in tags:
        out.setdefault(t.run_ref, []).append({'id': t.id, 'text': t.text, 'votes': counts.get(t.id, 0), 'mine': t.id in mine})
    for items in out.values():
        items.sort(key=lambda i: (-i['votes'], i['text'].lower()))
    return out


def suggestions():
    """Texts to offer when typing: every live text, then the starters, no repeats (case ignored)."""
    seen, out = set(), []
    for text in [t.text for t in live_rows()] + STARTERS:
        if text.lower() not in seen:
            seen.add(text.lower())
            out.append(text)
    return out
