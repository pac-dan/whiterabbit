"""The Ride with us form on the homepage: saves an enquiry, and adds the email
to the news list only when the box is ticked."""
from app.models.inquiry import Inquiry
from app.models.newsletter import Newsletter


def test_form_saves_an_enquiry_and_no_news_without_the_tick(client, app):
    r = client.post('/ride-with-us', data={'name': 'Sam Rider', 'email': 'Sam@Example.com', 'when': '12 to 19 January'})
    assert r.status_code == 302 and r.headers['Location'].endswith('/?sent=yes#ride')
    assert 'Got it. We will message you' in client.get('/?sent=yes').get_data(as_text=True)
    with app.app_context():
        row = Inquiry.query.one()
        assert (row.name, row.email, row.subject) == ('Sam Rider', 'sam@example.com', 'Ride with us')
        assert '12 to 19 January' in row.message
        assert Newsletter.query.count() == 0


def test_tick_adds_the_email_to_the_news_list_once(client, app):
    for _ in range(2):
        client.post('/ride-with-us', data={'name': 'Sam Rider', 'email': 'sam@example.com', 'news': 'yes'})
    with app.app_context():
        assert Newsletter.query.filter_by(email='sam@example.com', is_active=True).count() == 1
        assert Inquiry.query.count() == 2


def test_bad_email_saves_nothing(client, app):
    r = client.post('/ride-with-us', data={'name': 'Sam', 'email': 'not-an-email', 'news': 'yes'})
    assert r.status_code == 302 and 'sent=no' in r.headers['Location']
    with app.app_context():
        assert Inquiry.query.count() == 0 and Newsletter.query.count() == 0


def test_main_button_is_ride_with_us_everywhere(client):
    home = client.get('/').get_data(as_text=True)
    assert 'id="hero-book" class="exp-button" href="#ride">Ride with us' in home
    assert home.count('Ride with us') >= 4 and 'Come for coffee' not in home
    assert '#ride">Ride with us' in client.get('/packages').get_data(as_text=True)


def test_form_keeps_the_phone_and_how_many(client, app):
    client.post('/ride-with-us', data={'name': 'Sam Rider', 'email': 'sam@example.com', 'when': '12 to 19 January',
                                       'phone': '+353 87 000 0000', 'riders': '4'})
    with app.app_context():
        message = Inquiry.query.one().message
        assert '+353 87 000 0000' in message and 'How many: 4' in message


def test_form_refuses_a_silly_group_size(client, app):
    r = client.post('/ride-with-us', data={'name': 'Sam Rider', 'email': 'sam@example.com', 'riders': '400'})
    assert 'sent=no' in r.headers['Location']
    with app.app_context():
        assert Inquiry.query.count() == 0
