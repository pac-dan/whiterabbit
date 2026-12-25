"""Trick spots: a member lands a trick, posts the clip where it happened, and holds the spot.
Another member posts their clip at the same spot and a battle opens. Members vote; when the
battle ends the clip with more votes holds the spot (a tie keeps the holder).

Clips go up at once, nobody checks them first. Members report a bad clip; three reports hide
it until staff look; staff can pull any clip and take a member off the map."""
import math
import os
from datetime import timedelta

from app import db
from app.models.conditions import SnowReport
from app.models.map_spot import MapSpot, SpotClip
from app.models.members import SpotBattle, BattleVote, MemberReport, Meetup
from app.services import mountain_map
from app.services.guest_films import youtube_id
from app.utils.clock import utc_now

NEAR_M = 40            # a clip this close to a spot is a challenge for it, not a new spot
CLIPS_A_DAY = 6
HIDE_AT = 3            # reports from different members that hide a clip or a meetup until staff look
FLAGGED = {'clip': SpotClip, 'meetup': Meetup, 'snow': SnowReport}   # what a member can flag: the kind -> what it is kept as
NEED_LINK = 'That needs a YouTube link (youtube.com or youtu.be). Upload the clip to YouTube as Unlisted and paste its link.'


def battle_days():
    try:
        return max(0.01, float(os.environ.get('BATTLE_DAYS') or 7))
    except ValueError:
        return 7.0


def _text(value, size):
    return ' '.join(str(value or '').split())[:size]


def _metres(a_lat, a_lon, b_lat, b_lon):
    x = math.radians(b_lon - a_lon) * math.cos(math.radians((a_lat + b_lat) / 2))
    return math.hypot(x, math.radians(b_lat - a_lat)) * 6371000


def _too_many(rider):
    since = utc_now() - timedelta(days=1)
    return SpotClip.query.filter(SpotClip.rider_id == rider.id, SpotClip.created_at > since).count() >= CLIPS_A_DAY


def open_battle(spot_id):
    return SpotBattle.query.filter_by(spot_id=spot_id, status='open').first()


def _votes(battle):
    mine = sum(1 for v in battle.votes if v.clip_id == battle.challenger_clip_id)
    return len(battle.votes) - mine, mine          # holder, challenger


def _end(battle, challenger_wins):
    battle.status = 'challenger' if challenger_wins else 'holder'
    battle.challenger_clip.state = 'live' if challenger_wins else 'lost'


def settle():
    """End every battle whose time is up. More votes wins; a tie keeps the holder."""
    due = SpotBattle.query.filter(SpotBattle.status == 'open', SpotBattle.ends_at <= utc_now()).all()
    for battle in due:
        holder, challenger = _votes(battle)
        _end(battle, challenger > holder)
    if due:
        db.session.commit()
    return len(due)


def end_now(battle_id):
    """Staff end a battle early: it is counted as it stands."""
    battle = db.session.get(SpotBattle, battle_id)
    if not battle or battle.status != 'open':
        return False
    battle.ends_at = utc_now()
    db.session.commit()
    settle()
    return True


def claim(rider, place, link, trick, name=''):
    """A new spot from a member's clip. Returns (spot, '', None) or (None, why, near_spot_id)."""
    video, trick = youtube_id(_text(link, 300)), _text(trick, 120)
    if not place:
        return None, 'Pick the place on the map first.', None
    if not video:
        return None, NEED_LINK, None
    if len(trick) < 2:
        return None, 'Say what the trick is.', None
    lat, lon = place
    for spot in MapSpot.live():
        if _metres(lat, lon, spot.lat, spot.lon) <= NEAR_M:
            return None, f'There is already a spot here: {spot.name}. Open it and go for it instead.', spot.id
    if _too_many(rider):
        return None, 'That is a lot of clips for one day. Try again tomorrow.', None
    clip = SpotClip(rider=rider.name, trick=trick, youtube_id=video, rider_id=rider.id, state='live')
    spot = MapSpot(name=_text(name, 80) or f"{rider.name}'s {trick}"[:80], lat=lat, lon=lon, clips=[clip])
    db.session.add(spot)
    db.session.commit()
    return spot, '', None


def challenge(rider, spot_id, link, trick):
    """A member's clip against the holder's. Returns (battle, '') or (None, why)."""
    settle()
    spot = db.session.get(MapSpot, spot_id or 0)
    holder = spot.holder if spot and spot.is_live else None
    if not holder:
        return None, 'That spot has gone.'
    if holder.rider_id == rider.id:
        return None, 'You already hold this spot.'
    if open_battle(spot.id):
        return None, 'There is a battle on for this spot already. Vote in it, then have your go when it ends.'
    video, trick = youtube_id(_text(link, 300)), _text(trick, 120)
    if not video:
        return None, NEED_LINK
    if len(trick) < 2:
        return None, 'Say what the trick is.'
    if _too_many(rider):
        return None, 'That is a lot of clips for one day. Try again tomorrow.'
    clip = SpotClip(spot_id=spot.id, rider=rider.name, trick=trick, youtube_id=video, rider_id=rider.id, state='battle')
    db.session.add(clip)
    db.session.flush()
    now = utc_now()
    battle = SpotBattle(spot_id=spot.id, holder_clip_id=holder.id, challenger_clip_id=clip.id, created_at=now,
                        ends_at=now + timedelta(days=battle_days()))
    db.session.add(battle)
    db.session.commit()
    return battle, ''


def vote(rider, battle_id, side):
    """One vote each, for 'holder' or 'challenger'. You can change it until the battle ends. Not in your own battle."""
    settle()
    battle = db.session.get(SpotBattle, battle_id or 0)
    if not battle or battle.status != 'open' or side not in ('holder', 'challenger'):
        return None, 'That battle is over.'
    if rider.id in (battle.holder_clip.rider_id, battle.challenger_clip.rider_id):
        return None, 'You cannot vote in your own battle.'
    clip_id = battle.challenger_clip_id if side == 'challenger' else battle.holder_clip_id
    row = BattleVote.query.filter_by(battle_id=battle.id, rider_id=rider.id).first()
    if row:
        row.clip_id = clip_id
    else:
        db.session.add(BattleVote(battle_id=battle.id, rider_id=rider.id, clip_id=clip_id))
    db.session.commit()
    return battle, ''


def hide_clip(clip, why):
    """Take a clip out of sight. A battle it was in ends: the other clip has the spot."""
    if clip.hidden:
        return
    clip.hidden = why
    for battle in SpotBattle.query.filter(SpotBattle.status == 'open', db.or_(
            SpotBattle.holder_clip_id == clip.id, SpotBattle.challenger_clip_id == clip.id)).all():
        if battle.challenger_clip_id == clip.id:
            battle.status, clip.state = 'off', 'lost'
        else:
            _end(battle, True)
    db.session.commit()


def show_clip(clip):
    clip.hidden = None
    MemberReport.query.filter_by(kind='clip', target_id=clip.id, status='new').update({'status': 'kept'})
    db.session.commit()


def report(rider, kind, target_id, why=''):
    """A member flags a clip, a meetup or a snow report. Three flags hide it until staff look."""
    target = db.session.get(FLAGGED[kind], target_id or 0) if kind in FLAGGED else None
    if not target or target.rider_id == rider.id:
        return False
    if not MemberReport.query.filter_by(kind=kind, target_id=target.id, rider_id=rider.id).first():
        db.session.add(MemberReport(kind=kind, target_id=target.id, rider_id=rider.id, why=_text(why, 120) or None))
        db.session.commit()
    if MemberReport.query.filter_by(kind=kind, target_id=target.id, status='new').count() >= HIDE_AT:
        if kind == 'clip':
            hide_clip(target, 'reports')
        elif target.status == 'live':
            target.status = 'hidden'
            db.session.commit()
    return True


def on_ban(rider, banned):
    """A banned member's clips go out of sight; they come back if the ban is lifted."""
    if banned:
        for clip in SpotClip.query.filter(SpotClip.rider_id == rider.id, SpotClip.hidden.is_(None)).all():
            hide_clip(clip, 'ban')
    else:
        SpotClip.query.filter_by(rider_id=rider.id, hidden='ban').update({'hidden': None})
        db.session.commit()


def _battle_public(battle, rider):
    holder, challenger = _votes(battle)
    mine = next((v for v in battle.votes if v.rider_id == rider.id), None)
    left = max(0, (battle.ends_at - utc_now()).total_seconds())
    return {'id': battle.id, 'challenger': battle.challenger_clip.public(), 'votes': {'holder': holder, 'challenger': challenger},
            'voted': '' if not mine else 'challenger' if mine.clip_id == battle.challenger_clip_id else 'holder',
            'own': rider.id in (battle.holder_clip.rider_id, battle.challenger_clip.rider_id),
            'hoursLeft': round(left / 3600, 1), 'ends': battle.ends_at.strftime('%d %b')}


def spot_public(spot, rider):
    out = spot.public()
    battle = open_battle(spot.id)
    out['battle'] = _battle_public(battle, rider) if battle else None
    out['mine'] = spot.holder.rider_id == rider.id
    out['holderClip'] = spot.holder.id
    return out


def spots(rider, staff=False):
    """Every spot for the map: the full thing for a member, the place and holder's name for a visitor.
    Signed-in staff who are not members on this phone still see the clips (they cannot vote)."""
    settle()
    live = MapSpot.live()
    if rider:
        return [spot_public(s, rider) for s in live]
    if staff:
        return [{**s.public(), 'battle': None, 'mine': False, 'holderClip': s.holder.id} for s in live]
    return [s.teaser() for s in live]


def waiting_reports():
    """For staff: what members have flagged and nobody has looked at yet."""
    out = {}
    for row in MemberReport.query.filter_by(status='new').order_by(MemberReport.id).all():
        target = db.session.get(FLAGGED[row.kind], row.target_id) if row.kind in FLAGGED else None
        if target:
            out.setdefault((row.kind, row.target_id), {'kind': row.kind, 'target': target, 'reports': []})['reports'].append(row)
    return list(out.values())
