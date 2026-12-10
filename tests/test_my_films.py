"""A guest's own films page: sign in by an emailed link (no password), see the
films staff delivered, and pay the rest from the same page."""
from unittest.mock import patch

from app import db
from app.services.guest_films import sign_in_token, youtube_id
from tests.test_deposit_balance import paid

EMAIL = 'rider@example.test'


def booked(client, app, package, links=None):
    order = paid(client, app, package)
    order.customer_email = 'Rider@Example.test'
    if links:
        from app.utils.clock import utc_now
        order.video_links, order.delivered_at, order.balance_paid_at = links, utc_now(), utc_now()
    db.session.commit()
    return order


def sign_in(client, email=EMAIL):
    return client.get(f'/my-films/in/{sign_in_token(email)}')


def test_youtube_links_are_recognised():
    for link in ('https://youtu.be/dQw4w9WgXcQ', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
                 'https://youtube.com/shorts/dQw4w9WgXcQ', 'https://www.youtube.com/watch?feature=x&v=dQw4w9WgXcQ'):
        assert youtube_id(link) == 'dQw4w9WgXcQ', link
    assert youtube_id('https://drive.google.com/drive/folders/abc') is None


def test_signed_out_page_asks_for_an_email(client):
    page = client.get('/my-films').get_data(as_text=True)
    assert 'Sign in with your email.' in page and 'There is no password.' in page


def test_asking_for_a_link_emails_only_a_real_guest_and_never_says_which(client, app, sample_package):
    booked(client, app, sample_package)
    with patch('app.services.email_service.EmailService.send_email', return_value=True) as send:
        known = client.post('/my-films', data={'email': EMAIL}).get_data(as_text=True)
        assert send.call_count == 1 and '/my-films/in/' in send.call_args.kwargs['body']
        unknown = client.post('/my-films', data={'email': 'nobody@example.test'}).get_data(as_text=True)
        assert send.call_count == 1
    assert 'Check your email.' in known and 'Check your email.' in unknown


def test_link_signs_in_and_shows_films_playing_on_the_page(client, app, sample_package):
    booked(client, app, sample_package, 'https://youtu.be/dQw4w9WgXcQ\nhttps://drive.google.com/drive/folders/abc')
    assert sign_in(client).status_code == 302
    page = client.get('/my-films').get_data(as_text=True)
    assert 'Signed in as rider@example.test.' in page
    assert 'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ' in page
    assert 'href="https://drive.google.com/drive/folders/abc"' in page


def test_unpaid_rest_shows_pay_button_and_no_films(client, app, sample_package):
    booked(client, app, sample_package)
    sign_in(client)
    page = client.get('/my-films').get_data(as_text=True)
    assert 'Still to pay' in page and '/payment/balance/' in page and 'youtube-nocookie' not in page


def test_a_guest_sees_only_their_own_bookings(client, app, sample_package):
    booked(client, app, sample_package, 'https://youtu.be/dQw4w9WgXcQ')
    sign_in(client, 'someone-else@example.test')
    page = client.get('/my-films').get_data(as_text=True)
    assert 'No bookings under this email yet.' in page and 'dQw4w9WgXcQ' not in page


def test_bad_link_and_sign_out(client, app, sample_package):
    assert client.get('/my-films/in/not-a-token').status_code == 302
    assert 'Sign in with your email.' in client.get('/my-films').get_data(as_text=True)
    booked(client, app, sample_package)
    sign_in(client)
    client.post('/my-films/out')
    assert 'Sign in with your email.' in client.get('/my-films').get_data(as_text=True)
