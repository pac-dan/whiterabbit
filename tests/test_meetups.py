"""Meetups: a member says be here at this time; others say they are in. Times are Bansko time."""
from datetime import datetime, timedelta

from app import db
from app.models.crew_ping import CrewRider
from app.models.members import Meetup
from app.services import crew, meetups
from app.utils.clock import utc_now
from tests.members_help import google_on, member, PLATO


def soon(hours=20):
    local = datetime.now(meetups.BANSKO) + timedelta(hours=hours)
    return local.strftime('%Y-%m-%dT%H:%M')


def make(phone, **more):
    return phone.post('/map/meetups/make', json={'title': 'Morning laps', 'place': 'Top of the gondola', 'when': soon(), **more})


def test_a_member_makes_a_meetup_and_is_in_it(app, monkeypatch):
    google_on(monkeypatch)
    kev = member(app, 'Kev')
    answer = make(kev, note='Bring a board', **PLATO)
    m = answer.get_json()['meetups'][0]
    assert answer.status_code == 200 and m['title'] == 'Morning laps' and m['by'] == 'Kev' and m['mine'] and m['in']
    assert m['going'] == ['Kev'] and m['lat'] == PLATO['lat'] and m['note'] == 'Bring a board' and m['crew'] is False


def test_the_time_is_bansko_time(app):
    assert meetups.to_utc('2026-12-20T09:30') == datetime(2026, 12, 20, 7, 30)     # winter: two hours ahead of UTC
    assert meetups.to_utc('2026-07-01T09:30') == datetime(2026, 7, 1, 6, 30)       # summer: three
    assert meetups.to_utc('tomorrow') is None


def test_others_say_in_and_out(app, monkeypatch):
    google_on(monkeypatch)
    kev, dan = member(app, 'Kev'), member(app, 'Dan')
    make(kev)
    m = dan.post('/map/meetups/in', json={'meetup': 1}).get_json()['meetups'][0]
    assert m['going'] == ['Kev', 'Dan'] and m['in'] is True and m['mine'] is False
    assert dan.post('/map/meetups/in', json={'meetup': 1}).get_json()['meetups'][0]['going'] == ['Kev', 'Dan']
    assert dan.post('/map/meetups/out', json={'meetup': 1}).get_json()['meetups'][0]['going'] == ['Kev']
    assert dan.post('/map/meetups/in', json={'meetup': 99}).status_code == 404


def test_a_meetup_needs_a_title_a_place_and_a_time_ahead(app, monkeypatch):
    google_on(monkeypatch)
    kev = member(app, 'Kev')
    assert make(kev, title='').status_code == 400
    assert make(kev, place='').status_code == 400
    assert make(kev, when='').status_code == 400
    assert make(kev, when=soon(-5)).status_code == 400
    assert make(kev, when=soon(24 * 90)).status_code == 400
    assert Meetup.query.count() == 0


def test_only_the_maker_calls_it_off(app, monkeypatch):
    google_on(monkeypatch)
    kev, dan = member(app, 'Kev'), member(app, 'Dan')
    make(kev)
    assert dan.post('/map/meetups/off', json={'meetup': 1}).status_code == 404
    assert kev.post('/map/meetups/off', json={'meetup': 1}).get_json()['meetups'] == []


def test_a_meetup_goes_three_hours_after_it_starts(app, monkeypatch):
    google_on(monkeypatch)
    kev = member(app, 'Kev')
    make(kev)
    row = Meetup.query.one()
    row.starts_at = utc_now() - timedelta(hours=2); db.session.commit()
    seen = kev.get('/map/crew.json').get_json()['meetups']
    assert len(seen) == 1 and seen[0]['started'] is True
    row.starts_at = utc_now() - timedelta(hours=4); db.session.commit()
    assert kev.get('/map/crew.json').get_json()['meetups'] == []


def test_a_visitor_only_gets_a_count(app, client, monkeypatch):
    google_on(monkeypatch)
    make(member(app, 'Kev'))
    seen = client.get('/map/crew.json').get_json()
    assert seen['meetupCount'] == 1 and 'meetups' not in seen
    assert client.post('/map/meetups/in', json={'meetup': 1}).status_code == 403


def test_three_flags_hide_a_meetup_and_a_ban_hides_the_members_meetups(app, monkeypatch):
    google_on(monkeypatch)
    kev, dan, ana, bo = [member(app, n) for n in ('Kev', 'Dan', 'Ana', 'Bo')]
    make(kev); make(dan, title='Tipsy after')
    for phone in (dan, ana):
        phone.post('/map/meetups/report', json={'meetup': 1})
    assert len(bo.get('/map/crew.json').get_json()['meetups']) == 2
    assert [m['title'] for m in bo.post('/map/meetups/report', json={'meetup': 1}).get_json()['meetups']] == ['Tipsy after']
    assert meetups.staff_set(1, 'live') and len(bo.get('/map/crew.json').get_json()['meetups']) == 2
    crew.ban(CrewRider.query.filter_by(name='Dan').one())
    assert [m['title'] for m in bo.get('/map/crew.json').get_json()['meetups']] == ['Morning laps']
