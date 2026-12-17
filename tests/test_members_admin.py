"""Admin > Members: the count, the list, the CSV, bans, flags, battles and meetups."""
from app import db
from app.models.crew_ping import CrewRider
from app.models.map_spot import SpotClip
from app.models.members import SpotBattle, Meetup
from tests.members_help import google_on, member, PLATO, CLIP, CLIP2
from tests.test_meetups import make


def login(client, admin):
    from flask import g
    g.pop('_login_user', None)   # the test fixture keeps one app context open, so forget who the last request was
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id); session['_fresh'] = True


def test_the_page_is_for_staff_only(client):
    assert client.get('/admin/members').status_code in (302, 401, 403)


def test_the_count_the_list_and_the_csv(app, client, admin_user, monkeypatch):
    google_on(monkeypatch)
    member(app, 'Kev').post('/map/crew/news', json={'yes': True}); member(app, 'Dan')
    login(client, admin_user)
    html = client.get('/admin/members').get_data(as_text=True)
    assert '2 signed in with Google.' in html and 'kev@gmail.com' in html and '1 said yes to crew news' in html
    assert 'Google sign-in is off' not in html
    sheet = client.get('/admin/members?csv=1')
    rows = sheet.get_data(as_text=True).strip().splitlines()
    assert sheet.mimetype == 'text/csv' and rows[0].startswith('name,email') and len(rows) == 3
    assert any(r.startswith('Kev,kev@gmail.com') and ',yes,' in r for r in rows)


def test_says_so_when_google_is_off(client, admin_user, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    login(client, admin_user)
    assert 'Google sign-in is off' in client.get('/admin/members').get_data(as_text=True)


def test_ban_and_let_back(app, client, admin_user, monkeypatch):
    google_on(monkeypatch)
    kev = member(app, 'Kev')
    login(client, admin_user)
    client.post('/admin/members', data={'action': 'ban', 'id': 1})
    assert CrewRider.query.one().banned_at is not None and kev.get('/map/crew.json').get_json()['me'] is None
    client.post('/admin/members', data={'action': 'unban', 'id': 1})
    assert CrewRider.query.one().banned_at is None


def test_flags_show_and_staff_pull_or_keep(app, client, admin_user, monkeypatch):
    google_on(monkeypatch)
    kev, dan = member(app, 'Kev'), member(app, 'Dan')
    kev.post('/map/tricks/claim', json={**PLATO, 'video': CLIP, 'trick': 'Method'})
    dan.post('/map/tricks/report', json={'clip': 1, 'why': 'not him'})
    make(kev); dan.post('/map/meetups/report', json={'meetup': 1})
    login(client, admin_user)
    html = client.get('/admin/members').get_data(as_text=True)
    assert 'Clip: Method' in html and 'not him' in html and 'Meetup: Morning laps' in html
    client.post('/admin/members', data={'action': 'pull-clip', 'id': 1})
    assert db.session.get(SpotClip, 1).hidden == 'staff' and dan.get('/map/crew.json').get_json()['spots'] == []
    client.post('/admin/members', data={'action': 'keep-clip', 'id': 1})
    assert db.session.get(SpotClip, 1).hidden is None
    client.post('/admin/members', data={'action': 'pull-meetup', 'id': 1})
    assert db.session.get(Meetup, 1).status == 'pulled'
    assert 'Nothing flagged' in client.get('/admin/members').get_data(as_text=True)


def test_end_a_battle_now(app, client, admin_user, monkeypatch):
    google_on(monkeypatch)
    kev, dan, ana = member(app, 'Kev'), member(app, 'Dan'), member(app, 'Ana')
    kev.post('/map/tricks/claim', json={**PLATO, 'video': CLIP, 'trick': 'Method'})
    dan.post('/map/tricks/challenge', json={'spot': 1, 'video': CLIP2, 'trick': 'Bigger method'})
    ana.post('/map/tricks/vote', json={'battle': 1, 'side': 'challenger'})
    login(client, admin_user)
    assert 'End and count now' in client.get('/admin/members').get_data(as_text=True)
    client.post('/admin/members', data={'action': 'end-battle', 'id': 1})
    assert db.session.get(SpotBattle, 1).status == 'challenger'
    assert ana.get('/map/crew.json').get_json()['spots'][0]['holder'] == 'Dan'
