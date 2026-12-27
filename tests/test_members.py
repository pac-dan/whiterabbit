"""Members only: the map is free to look at; doing anything on it needs a Google sign-in."""
import pytest

from app import db
from app.models.crew_ping import CrewRider, CrewPing
from app.services import crew
from tests.members_help import google_on, member, CLIENT, PLATO


# ---- signin ---------------------------------------------------------------------------------
def test_signin_with_google_makes_a_member_and_remembers_them(app, client, monkeypatch):
    google_on(monkeypatch)
    answer = client.post('/map/crew/google', json={'credential': 'Kev'})
    me = answer.get_json()['me']
    assert answer.status_code == 200 and me['name'] == 'Kev' and me['google'] is True and me['news'] is None
    assert 'mc_rider=' in answer.headers.get('Set-Cookie', '')
    row = CrewRider.query.one()
    assert row.email == 'kev@gmail.com' and row.google_sub == 'sub-Kev' and row.login_at is not None
    assert client.get('/map/crew.json').get_json()['me']['name'] == 'Kev'


def test_signin_twice_is_one_member(app, monkeypatch):
    google_on(monkeypatch)
    member(app, 'Kev'); member(app, 'Kev')
    assert CrewRider.query.count() == 1


def test_signin_is_refused_when_google_does_not_confirm(client, monkeypatch):
    google_on(monkeypatch)
    answer = client.post('/map/crew/google', json={'credential': 'bad-token'})
    assert answer.status_code == 400 and 'mc_rider' not in answer.headers.get('Set-Cookie', '')
    assert CrewRider.query.count() == 0


def test_signin_token_meant_for_another_site_or_unverified_email_is_refused(app, monkeypatch):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', CLIENT)
    good = {'aud': CLIENT, 'sub': '1', 'email': 'a@gmail.com', 'email_verified': 'true', 'iss': 'https://accounts.google.com'}

    class Reply:
        status_code = 200
        def __init__(self, claims): self.claims = claims
        def json(self): return self.claims
    import requests
    for change in [{'aud': 'someone-else'}, {'email_verified': 'false'}, {'iss': 'https://evil.example'}, {'sub': ''}]:
        monkeypatch.setattr(requests, 'get', lambda *a, **k: Reply({**good, **change}))
        assert crew.verify_google('token') is None, change
    monkeypatch.setattr(requests, 'get', lambda *a, **k: Reply(good))
    assert crew.verify_google('token')['sub'] == '1'


def test_signin_off_until_the_setting_exists(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    assert client.post('/map/crew/google', json={'credential': 'Kev'}).status_code == 400
    assert client.post('/map/crew/join', json={'name': 'Kev', 'email': 'kev@example.com'}).status_code == 200   # the old way still works


def test_signin_then_sign_out_name_and_news(app, monkeypatch):
    google_on(monkeypatch)
    phone = member(app, 'Kev')
    assert phone.post('/map/crew/name', json={'name': 'Kev the Goat'}).get_json()['me']['name'] == 'Kev the Goat'
    assert phone.post('/map/crew/name', json={'name': '<b>'}).status_code == 400
    assert phone.post('/map/crew/news', json={'yes': True}).get_json()['me']['news'] is True
    assert CrewRider.query.one().news_ok is True
    assert phone.post('/map/crew/out').get_json()['me'] is None
    assert phone.get('/map/crew.json').get_json()['me'] is None


# ---- gate -----------------------------------------------------------------------------------
def test_gate_a_name_only_rider_stops_counting_once_google_is_on(app, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    old = app.test_client()
    assert old.post('/map/crew/join', json={'name': 'Old', 'email': 'old@example.com'}).status_code == 200
    assert old.post('/map/crew/ping', json=PLATO).status_code == 200
    google_on(monkeypatch)
    assert old.get('/map/crew.json').get_json()['me'] is None
    assert old.post('/map/crew/ping', json=PLATO).status_code == 403
    assert old.post('/map/crew/join', json={'name': 'Again', 'email': 'again@example.com'}).status_code == 400
    assert old.post('/map/tags/suggest', json={'run': '1', 'text': 'Side hits'}).status_code == 403
    assert old.post('/map/reports/report', json={'target': 'run:1', 'says': 'closed'}).status_code == 403
    assert old.post('/map/tricks/vote', json={'battle': 1, 'side': 'holder'}).status_code == 403
    assert old.post('/map/meetups/make', json={'title': 'Coffee'}).status_code == 403
    assert old.post('/map/conditions/post', json={'place': 'top', 'snow': 'icy'}).status_code == 403


def test_gate_a_visitor_sees_counts_and_no_details(app, client, monkeypatch):
    google_on(monkeypatch)
    member(app, 'Kev').post('/map/crew/ping', json={**PLATO, 'kind': 'riders'})
    seen = client.get('/map/crew.json').get_json()
    assert seen['me'] is None and seen['out'] == 1 and 'pings' not in seen and 'meetups' not in seen
    assert seen['meetupCount'] == 0


def test_gate_a_banned_member_is_out_and_cannot_sign_back_in(app, monkeypatch):
    google_on(monkeypatch)
    phone = member(app, 'Kev')
    phone.post('/map/crew/ping', json=PLATO)
    crew.ban(CrewRider.query.one())
    assert phone.get('/map/crew.json').get_json()['me'] is None
    assert phone.post('/map/crew/ping', json=PLATO).status_code == 403
    assert crew.live_pings() == []
    assert phone.post('/map/crew/google', json={'credential': 'Kev'}).status_code == 400
    crew.ban(CrewRider.query.one(), False)
    assert phone.post('/map/crew/google', json={'credential': 'Kev'}).status_code == 200


# ---- page -----------------------------------------------------------------------------------
def test_page_gives_the_map_the_google_client_id(client, monkeypatch):
    google_on(monkeypatch)
    html = client.get('/map').get_data(as_text=True)
    assert CLIENT in html and 'mountain-members.js' in html and '/map/tricks/WHAT' in html and '/map/meetups/WHAT' in html
    assert 'id="map-meet-open"' in html and 'id="map-trick-open"' in html


def test_page_for_a_member_is_never_kept_by_a_shared_cache(app, client, monkeypatch):
    google_on(monkeypatch)
    assert 'no-store' not in client.get('/map').headers.get('Cache-Control', '')
    assert 'no-store' in member(app, 'Kev').get('/map').headers['Cache-Control']


def test_page_content_policy_lets_google_sign_in_run(monkeypatch, tmp_path):
    monkeypatch.setenv('VERCEL_ENV', 'production')
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.setenv('SECRET_KEY', 'k' * 64)
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///' + (tmp_path / 'live-mode.db').as_posix())
    monkeypatch.setenv('LIFT_FEED', 'off')
    import importlib
    from config import config
    importlib.reload(config)
    try:
        from app import create_app
        live = create_app()
        policy = live.test_client().get('/map', base_url='https://www.momentumclips.com').headers['Content-Security-Policy']
        parts = {p.split()[0]: p for p in policy.split('; ')}
        assert 'https://accounts.google.com/gsi/client' in parts['script-src']
        assert 'https://accounts.google.com/gsi/' in parts['frame-src'] and 'https://accounts.google.com/gsi/' in parts['connect-src']
        assert 'https://accounts.google.com/gsi/style' in parts['style-src']
    finally:
        monkeypatch.undo()
        importlib.reload(config)


# ---- launch day: WhatsApp link, stickers, the way out of Instagram's browser ------------------
def test_page_members_get_the_whatsapp_link_and_visitors_do_not(app, client, monkeypatch):
    google_on(monkeypatch)
    monkeypatch.setenv('WHATSAPP_LINK', 'https://chat.whatsapp.com/AbCdEf123456')
    assert member(app, 'Kev').get('/map/crew.json').get_json()['whatsapp'] == 'https://chat.whatsapp.com/AbCdEf123456'
    assert 'whatsapp' not in client.get('/map/crew.json').get_json()
    monkeypatch.setenv('WHATSAPP_LINK', 'javascript:alert(1)')
    assert member(app, 'Dan').get('/map/crew.json').get_json()['whatsapp'] == ''


def test_page_a_scanned_sticker_opens_the_map(client):
    answer = client.get('/s/tipsy-01')
    assert answer.status_code == 302 and answer.headers['Location'].endswith('/map')


def test_page_script_offers_the_way_out_of_an_in_app_browser():
    from pathlib import Path
    js = Path('app/static/js/mountain-crew.js').read_text(encoding='utf-8')
    assert 'x-safari-https://' in js and 'intent://' in js and 'Open in my browser' in js and 'Instagram' in js
