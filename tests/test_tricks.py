"""Trick spots: claim with a clip, go for someone's spot, vote, report. Clips go up at once."""
from datetime import timedelta

from app import db
from app.models.crew_ping import CrewRider
from app.models.map_spot import MapSpot, SpotClip
from app.models.members import SpotBattle
from app.services import crew, tricks
from app.utils.clock import utc_now
from tests.members_help import google_on, member, PLATO, BASE, CLIP, CLIP2


def claim(phone, place=PLATO, trick='Backside 180', video=CLIP):
    return phone.post('/map/tricks/claim', json={**place, 'video': video, 'trick': trick})


def crowd(app, monkeypatch, *names):
    google_on(monkeypatch)
    return [member(app, n) for n in names]


def end(battle_id=1):
    db.session.get(SpotBattle, battle_id).ends_at = utc_now() - timedelta(minutes=1)
    db.session.commit()


# ---- claim ----------------------------------------------------------------------------------
def test_claim_goes_live_at_once_and_the_member_holds_it(app, client, monkeypatch):
    kev, = crowd(app, monkeypatch, 'Kev')
    answer = claim(kev)
    body = answer.get_json()
    assert answer.status_code == 200 and body['spot'] == 1
    spot = body['spots'][0]
    assert spot['name'] == "Kev's Backside 180" and spot['holder'] == 'Kev' and spot['mine'] is True and spot['battle'] is None
    assert spot['clips'][0]['video'] == 'dQw4w9WgXcQ'
    assert MapSpot.query.one().holder.rider_id == CrewRider.query.one().id


def test_claim_needs_a_place_a_youtube_link_and_a_trick(app, monkeypatch):
    kev, = crowd(app, monkeypatch, 'Kev')
    assert kev.post('/map/tricks/claim', json={'video': CLIP, 'trick': 'Method'}).status_code == 400
    assert kev.post('/map/tricks/claim', json={'lat': 10, 'lon': 10, 'video': CLIP, 'trick': 'Method'}).status_code == 400
    assert claim(kev, video='https://vimeo.com/1').status_code == 400
    assert claim(kev, trick='').status_code == 400
    assert MapSpot.query.count() == 0


def test_claim_next_to_a_spot_points_at_that_spot(app, monkeypatch):
    kev, dan = crowd(app, monkeypatch, 'Kev', 'Dan')
    claim(kev)
    answer = claim(dan, place={'lat': PLATO['lat'] + .0001, 'lon': PLATO['lon']})
    assert answer.status_code == 400 and answer.get_json()['near'] == 1 and MapSpot.query.count() == 1
    assert claim(dan, place=BASE, video=CLIP2).status_code == 200


def test_claim_a_visitor_sees_the_place_and_holder_but_no_clip(app, client, monkeypatch):
    kev, = crowd(app, monkeypatch, 'Kev')
    claim(kev)
    assert client.post('/map/tricks/claim', json={**BASE, 'video': CLIP, 'trick': 'Method'}).status_code == 403
    seen = client.get('/map/crew.json').get_json()['spots'][0]
    assert seen['locked'] is True and seen['holder'] == 'Kev' and seen['clips'] == []
    html = client.get('/map').get_data(as_text=True)
    assert 'dQw4w9WgXcQ' not in html and 'Kev&#39;s Backside 180' in html
    assert 'dQw4w9WgXcQ' in kev.get('/map').get_data(as_text=True)


# ---- battle ---------------------------------------------------------------------------------
def test_battle_opens_when_another_member_goes_for_the_spot(app, monkeypatch):
    kev, dan = crowd(app, monkeypatch, 'Kev', 'Dan')
    claim(kev)
    assert kev.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Bigger'}).status_code == 400   # own spot
    answer = dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    spot = answer.get_json()['spots'][0]
    assert answer.status_code == 200 and spot['holder'] == 'Kev' and len(spot['clips']) == 1
    assert spot['battle']['challenger']['rider'] == 'Dan' and spot['battle']['own'] is True
    assert spot['battle']['votes'] == {'holder': 0, 'challenger': 0}
    again = dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP, 'trick': 'Another'})
    assert again.status_code == 400 and SpotBattle.query.count() == 1


def test_battle_one_vote_each_and_not_in_your_own(app, monkeypatch):
    kev, dan, ana, bo = crowd(app, monkeypatch, 'Kev', 'Dan', 'Ana', 'Bo')
    claim(kev)
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    assert kev.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'}).status_code == 400
    assert dan.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'}).status_code == 400
    ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'})
    body = ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'}).get_json()   # changed her mind
    assert body['spots'][0]['battle']['votes'] == {'holder': 0, 'challenger': 1} and body['spots'][0]['battle']['voted'] == 'challenger'
    assert bo.post('/map/tricks/vote', json={'battle': 1, 'side': 'nobody'}).status_code == 400


def test_battle_the_challenger_with_more_votes_takes_the_spot(app, monkeypatch):
    kev, dan, ana, bo, cy = crowd(app, monkeypatch, 'Kev', 'Dan', 'Ana', 'Bo', 'Cy')
    claim(kev)
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'})
    bo.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'})
    cy.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'})
    end()
    spot = dan.get('/map/crew.json').get_json()['spots'][0]
    assert spot['holder'] == 'Dan' and spot['mine'] is True and spot['battle'] is None
    assert [c['rider'] for c in spot['clips']] == ['Dan', 'Kev']          # Kev held it before
    assert ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'}).status_code == 400


def test_battle_a_tie_keeps_the_holder_and_the_spot_is_open_again(app, monkeypatch):
    kev, dan, ana, bo = crowd(app, monkeypatch, 'Kev', 'Dan', 'Ana', 'Bo')
    claim(kev)
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'})
    bo.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'})
    end()
    spot = kev.get('/map/crew.json').get_json()['spots'][0]
    assert spot['holder'] == 'Kev' and spot['battle'] is None and [c['rider'] for c in spot['clips']] == ['Kev']
    assert ana.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Method'}).status_code == 200


def test_battle_length_comes_from_the_setting(app, monkeypatch):
    kev, dan = crowd(app, monkeypatch, 'Kev', 'Dan')
    monkeypatch.setenv('BATTLE_DAYS', '2')
    claim(kev)
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    battle = SpotBattle.query.one()
    assert timedelta(days=1.9) < battle.ends_at - battle.created_at < timedelta(days=2.1)


# ---- report and ban -------------------------------------------------------------------------
def test_report_three_flags_hide_a_clip_and_the_spot_goes_with_it(app, monkeypatch):
    kev, dan, ana, bo = crowd(app, monkeypatch, 'Kev', 'Dan', 'Ana', 'Bo')
    claim(kev)
    assert kev.post('/map/tricks/report', json={'clip': 1}).status_code == 404        # not your own
    dan.post('/map/tricks/report', json={'clip': 1, 'why': 'not a trick'}); dan.post('/map/tricks/report', json={'clip': 1})
    ana.post('/map/tricks/report', json={'clip': 1})
    assert len(ana.get('/map/crew.json').get_json()['spots']) == 1                     # two members, still up
    assert bo.post('/map/tricks/report', json={'clip': 1}).get_json()['spots'] == []
    assert db.session.get(SpotClip, 1).hidden == 'reports' and len(tricks.waiting_reports()[0]['reports']) == 3
    tricks.show_clip(db.session.get(SpotClip, 1))                                      # staff say it is fine
    assert len(bo.get('/map/crew.json').get_json()['spots']) == 1 and tricks.waiting_reports() == []


def test_report_pulling_the_holder_in_a_battle_gives_the_challenger_the_spot(app, monkeypatch):
    kev, dan = crowd(app, monkeypatch, 'Kev', 'Dan')
    claim(kev)
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Backside 360'})
    tricks.hide_clip(db.session.get(SpotClip, 1), 'staff')
    spot = dan.get('/map/crew.json').get_json()['spots'][0]
    assert spot['holder'] == 'Dan' and spot['battle'] is None and len(spot['clips']) == 1


def test_ban_hides_a_members_clips_and_lifting_it_brings_them_back(app, monkeypatch):
    kev, dan = crowd(app, monkeypatch, 'Kev', 'Dan')
    claim(kev)
    rider = CrewRider.query.filter_by(name='Kev').one()
    crew.ban(rider)
    assert dan.get('/map/crew.json').get_json()['spots'] == []
    crew.ban(rider, False)
    assert dan.get('/map/crew.json').get_json()['spots'][0]['holder'] == 'Kev'
