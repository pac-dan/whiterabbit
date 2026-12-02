"""The date page of the booking steps (GAPS.md G-04). Payment provider calls are mocked."""
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from app import db
from app.models.public_booking import PublicBooking
from app.services.checkout_service import access_token


def _payload(order):
    return dict(id=order.stripe_checkout_session_id, mode='payment', payment_status='paid',
                client_reference_id=str(order.id), metadata={'order_id': str(order.id), 'package': order.package_key},
                amount_total=order.amount_cents, currency='eur', payment_intent='pi_test',
                customer_details={'email': 'rider@example.test', 'name': 'Test Rider'})


def paid_order(client, app, package, signed=True):
    """Walk checkout -> verified payment -> (waiver) with the provider mocked."""
    app.config['STRIPE_SECRET_KEY'] = 'sk_test_isolated'
    with patch('stripe.checkout.Session.create',
               return_value=SimpleNamespace(id='cs_test_date', url='https://checkout.stripe.com/test')):
        assert client.get(f'/payment/checkout/{package.id}').status_code == 303
    order = PublicBooking.query.one()
    with patch('stripe.checkout.Session.retrieve', return_value=_payload(order)):
        client.get(f'/payment/success/{package.id}?session_id=cs_test_date')
    assert order.paid_at
    if signed:
        client.post(f'/payment/waiver/{package.id}', data={
            'legal_name_typed': 'Test Rider', 'email': 'rider@example.test', 'agree_to_terms': 'on'})
        assert order.latest_waiver_id
    return order


@pytest.fixture
def package(sample_package):
    sample_package.max_riders = 3
    db.session.commit()
    return sample_package


def good_answers(**changes):
    answers = {'first_choice': (date.today() + timedelta(days=10)).isoformat(),
               'second_choice': (date.today() + timedelta(days=11)).isoformat(),
               'riders': '2', 'riding_level': 'Comfortable on blue and red runs',
               'phone': '+359 88 123 4567', 'notes': 'Two of us, one on a splitboard.'}
    answers.update(changes)
    return answers


def test_date_form_stores_answers_and_reads_date_requested(client, app, package):
    order = paid_order(client, app, package)
    token = access_token(order)
    page = client.get(f'/payment/book-time/{package.id}?token={token}')
    text = page.get_data(as_text=True)
    assert page.status_code == 200
    for label in ('First choice of day', 'Second choice', 'How many riders', 'How do you ride?',
                  'First week on a board', 'Comfortable on blue and red runs', 'Anywhere on the mountain',
                  'Phone or WhatsApp, so we can find you on the day', 'Anything we should know?'):
        assert label in text
    assert 'noindex' in text and 'confirmed' not in text.lower()

    response = client.post(f'/payment/book-time/{package.id}', data=dict(good_answers(), token=token))
    assert response.status_code == 302 and f'/payment/complete/{package.id}' in response.location
    db.session.refresh(order)
    assert order.status == 'date_requested'
    assert order.first_choice_date == date.today() + timedelta(days=10)
    assert order.second_choice_date == date.today() + timedelta(days=11)
    assert order.riders == 2
    assert order.riding_level == 'Comfortable on blue and red runs'
    assert order.contact_phone == '+359 88 123 4567'
    assert order.rider_notes == 'Two of us, one on a splitboard.'
    assert order.date_requested_at is not None


def test_date_form_stores_without_optional_answers(client, app, package):
    order = paid_order(client, app, package)
    response = client.post(f'/payment/book-time/{package.id}', data=dict(
        good_answers(second_choice='', phone='', notes='', riders='1', riding_level='First week on a board'),
        token=access_token(order)))
    assert response.status_code == 302
    db.session.refresh(order)
    assert order.status == 'date_requested' and order.riders == 1
    assert order.second_choice_date is None and order.contact_phone is None and order.rider_notes is None


@pytest.mark.parametrize('changes, message', [
    ({'first_choice': (date.today() - timedelta(days=1)).isoformat()}, 'has already passed'),
    ({'first_choice': (date.today() + timedelta(days=181)).isoformat()}, 'within 180 days'),
    ({'second_choice': (date.today() - timedelta(days=2)).isoformat()}, 'has already passed'),
    ({'second_choice': (date.today() + timedelta(days=200)).isoformat()}, 'within 180 days'),
    ({'riders': '4'}, 'This package is for 1 to 3 riders.'),
    ({'riders': '0'}, 'This package is for 1 to 3 riders.'),
    ({'first_choice': ''}, 'Choose your first choice of day.'),
    ({'riders': ''}, 'Tell us how many riders.'),
    ({'riding_level': ''}, 'Tell us how you ride.'),
    ({'riding_level': 'Expert'}, 'Tell us how you ride.'),
    ({'phone': '1' * 31}, 'Keep the phone number to 30 characters.'),
    ({'notes': 'x' * 1001}, 'Keep your note to 1000 characters.'),
])
def test_date_form_refuses_bad_answers_and_stores_nothing(client, app, package, changes, message):
    order = paid_order(client, app, package)
    response = client.post(f'/payment/book-time/{package.id}',
                           data=dict(good_answers(**changes), token=access_token(order)))
    text = response.get_data(as_text=True)
    assert response.status_code == 400
    assert 'Please check your answers' in text and message in text
    db.session.expire_all()
    order = db.session.get(PublicBooking, order.id)
    assert order.status == 'waiver_signed'
    assert order.date_requested_at is None and order.first_choice_date is None
    assert order.second_choice_date is None and order.riders is None and order.riding_level is None
    assert order.contact_phone is None and order.rider_notes is None


def test_date_form_refuses_today_plus_181_but_keeps_today_and_day_180(client, app, package):
    order = paid_order(client, app, package)
    token = access_token(order)
    assert client.post(f'/payment/book-time/{package.id}', data=dict(
        good_answers(first_choice=(date.today() + timedelta(days=181)).isoformat()), token=token)).status_code == 400
    response = client.post(f'/payment/book-time/{package.id}', data=dict(
        good_answers(first_choice=date.today().isoformat(),
                     second_choice=(date.today() + timedelta(days=180)).isoformat()), token=token))
    assert response.status_code == 302
    db.session.refresh(order)
    assert order.status == 'date_requested' and order.first_choice_date == date.today()
