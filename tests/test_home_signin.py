"""The home page since 17 Dec 2026 (Dan): the film plays by itself, a box asks visitors to sign in
to see who is on the mountain, and "Free. No account." is gone."""
from pathlib import Path

from app.experience.content import EXPERIENCE
from tests.members_help import google_on, CLIENT

JS = Path(__file__).resolve().parents[1] / 'app' / 'static' / 'experience' / 'js'


def test_free_no_account_is_gone(client):
    html = client.get('/').get_data(as_text=True)
    assert 'no account' not in html.lower()
    assert 'free' not in EXPERIENCE['mountain']


def test_the_box_says_dans_line_and_takes_a_name_while_google_is_off(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    html = client.get('/').get_data(as_text=True)
    assert 'id="home-signin"' in html and 'Sign in to see who is on the mountain.' in html
    assert 'id="home-signin-join"' in html and 'id="home-signin-google"' not in html
    assert 'data-google=""' in html and 'experience/js/signin.js' in html


def test_the_box_holds_googles_button_once_google_is_on(client, monkeypatch):
    google_on(monkeypatch)
    html = client.get('/').get_data(as_text=True)
    assert f'data-google="{CLIENT}"' in html
    assert 'id="home-signin-google"' in html and 'id="home-signin-join"' not in html


def test_the_showcase_page_has_no_box(client):
    assert 'home-signin' not in client.get('/showcase').get_data(as_text=True)


def test_a_name_from_the_box_makes_a_member(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    monkeypatch.delenv('CREW_CODE', raising=False)
    assert client.get('/map/crew.json').get_json()['me'] is None
    answer = client.post('/map/crew/join', json={'name': 'Aoife', 'email': 'aoife@example.com', 'code': ''})
    assert answer.status_code == 200 and answer.get_json()['me']['name'] == 'Aoife'
    assert client.get('/map/crew.json').get_json()['me']['name'] == 'Aoife'      # the cookie holds


def test_a_bad_name_is_refused_with_a_reason(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    answer = client.post('/map/crew/join', json={'name': '!', 'email': 'x@example.com', 'code': ''})
    assert answer.status_code == 400 and answer.get_json()['error']
    assert client.get('/map/crew.json').get_json()['me'] is None


def test_google_sign_in_from_the_box_makes_a_member_and_a_name_alone_no_longer_does(client, monkeypatch):
    google_on(monkeypatch)
    assert client.post('/map/crew/join', json={'name': 'Aoife', 'email': 'aoife@example.com'}).status_code == 400
    assert client.post('/map/crew/google', json={'credential': 'bad-token'}).status_code == 400
    answer = client.post('/map/crew/google', json={'credential': 'Kevin'})
    assert answer.status_code == 200 and answer.get_json()['me']['google'] is True
    assert client.get('/map/crew.json').get_json()['me']['name'] == 'Kevin'


def test_signing_out_ends_it(client, monkeypatch):
    google_on(monkeypatch)
    client.post('/map/crew/google', json={'credential': 'Kevin'})
    client.post('/map/crew/out', json={})
    assert client.get('/map/crew.json').get_json()['me'] is None


def test_a_visitor_is_told_how_many_riders_are_out(client):
    state = client.get('/map/crew.json').get_json()
    assert state['out'] == 0 and 'meetupCount' in state        # the box prints these only when they are above zero


def test_the_film_plays_by_itself_and_scrolling_no_longer_seeks_it():
    journey = (JS / 'video-journey.js').read_text(encoding='utf-8')
    assert 'createFilmPlayer' in journey and 'clock.seek(' not in journey and 'createVideoClock' not in journey
    player = (JS / 'video-clock.js').read_text(encoding='utf-8')
    assert 'video.loop=true' in player and 'video.play()' in player


# ---- 18 Dec 2026 (Dan): the same box opens by itself on the map page, where the Instagram link lands ----
def test_the_map_page_holds_the_same_box_for_a_visitor(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    html = client.get('/map').get_data(as_text=True)
    assert 'id="home-signin"' in html and 'Sign in to see who is on the mountain.' in html
    assert 'id="home-signin-join"' in html and 'experience/js/signin.js' in html and 'css/signin-box.css' in html


def test_the_map_box_holds_googles_button_once_google_is_on(client, monkeypatch):
    google_on(monkeypatch)
    html = client.get('/map').get_data(as_text=True)
    assert f'data-google="{CLIENT}"' in html and 'id="home-signin-google"' in html and 'id="home-signin-join"' not in html


def test_a_member_gets_no_box_on_the_map(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    monkeypatch.delenv('CREW_CODE', raising=False)
    client.post('/map/crew/join', json={'name': 'Aoife', 'email': 'aoife@example.com', 'code': ''})
    html = client.get('/map').get_data(as_text=True)
    assert 'id="home-signin"' not in html and 'experience/js/signin.js' not in html


def test_the_box_opens_by_itself_once_a_visit_and_never_for_a_member():
    js = (JS / 'signin.js').read_text(encoding='utf-8')
    assert 'if (state.me)' in js and 'if (!said()) open()' in js and 'box.showModal()' in js


def test_the_home_page_still_gets_the_box_styles(client):
    assert 'css/signin-box.css' in client.get('/').get_data(as_text=True)
    css = (JS.parents[1] / 'css' / 'signin-box.css').read_text(encoding='utf-8')
    assert '.home-signin{' in css and '.home-signin::backdrop' in css


# ---- 18 Dec 2026 (Dan): a name alone is not enough, the email is needed too ----
def _off(monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    monkeypatch.delenv('CREW_CODE', raising=False)


def test_a_name_without_an_email_is_refused(client, monkeypatch):
    _off(monkeypatch)
    for email in (None, '', 'aoife', 'aoife@', 'aoife@example', 'a b@example.com', 'x' * 120 + '@example.com'):
        answer = client.post('/map/crew/join', json={'name': 'Aoife', 'email': email})
        assert answer.status_code == 400 and 'email' in answer.get_json()['error'].lower(), email
    assert client.get('/map/crew.json').get_json()['me'] is None


def test_the_email_is_kept_in_small_letters_and_shows_in_the_members_list(app, client, monkeypatch):
    _off(monkeypatch)
    assert client.post('/map/crew/join', json={'name': 'Aoife', 'email': ' Aoife@Example.COM '}).status_code == 200
    from app.models.crew_ping import CrewRider
    with app.app_context():
        assert [r.email for r in CrewRider.query.all()] == ['aoife@example.com']


def test_the_same_email_on_another_phone_is_the_same_member(app, monkeypatch):
    _off(monkeypatch)
    one, two = app.test_client(), app.test_client()
    a = one.post('/map/crew/join', json={'name': 'Aoife', 'email': 'aoife@example.com'}).get_json()['me']
    b = two.post('/map/crew/join', json={'name': 'Aoife', 'email': 'aoife@example.com'}).get_json()['me']
    assert a['id'] == b['id']


def test_typing_a_google_members_email_does_not_get_in_as_them(app, client, monkeypatch):
    google_on(monkeypatch)
    kevin = app.test_client()
    assert kevin.post('/map/crew/google', json={'credential': 'Kevin'}).status_code == 200
    from app.models.crew_ping import CrewRider
    with app.app_context():
        email = CrewRider.query.one().email
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    assert client.post('/map/crew/join', json={'name': 'Kevin', 'email': email}).status_code == 400


def test_both_forms_ask_for_the_email(client, monkeypatch):
    _off(monkeypatch)
    for page in ('/', '/map'):
        html = client.get(page).get_data(as_text=True)
        assert 'id="home-signin-email"' in html and 'type="email" required' in html, page
    crew_js = (JS.parents[1] / 'js' / 'mountain-crew.js').read_text(encoding='utf-8')
    assert 'name="email" type="email" required' in crew_js and "email: f.get('email')" in crew_js
    assert "email: f.get('email')" in (JS / 'signin.js').read_text(encoding='utf-8')


def test_the_privacy_page_says_the_email_is_kept(client):
    assert 'rider name and email address you type' in client.get('/privacy').get_data(as_text=True)
