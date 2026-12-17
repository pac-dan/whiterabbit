"""Shared by the members tests: switch Google sign-in on and sign a rider in without calling Google."""
from app.services import crew

CLIENT = 'test-client-id.apps.googleusercontent.com'
PLATO = {'lat': 41.7605, 'lon': 23.4440}
BASE = {'lat': 41.7805, 'lon': 23.4390}
CLIP = 'https://youtu.be/dQw4w9WgXcQ'
CLIP2 = 'https://www.youtube.com/watch?v=9bZkp7q19f0'


def google_on(monkeypatch):
    """The credential is 'name' and Google 'confirms' it: sub and email are made from the name."""
    monkeypatch.setenv('GOOGLE_CLIENT_ID', CLIENT)

    def fake(credential):
        if not credential or credential.startswith('bad'):
            return None
        return {'aud': CLIENT, 'sub': f'sub-{credential}', 'email': f'{credential.lower()}@gmail.com',
                'email_verified': 'true', 'given_name': credential, 'iss': 'https://accounts.google.com'}
    monkeypatch.setattr(crew, 'verify_google', fake)


def member(app, name):
    """A separate phone, signed in with Google as this name."""
    phone = app.test_client()
    answer = phone.post('/map/crew/google', json={'credential': name})
    assert answer.status_code == 200 and answer.get_json()['me']['name'] == name, answer.get_json()
    return phone
