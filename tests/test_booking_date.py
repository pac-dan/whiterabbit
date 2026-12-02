"""The date page of the booking steps (GAPS.md G-04). Payment provider calls are mocked."""
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from app import db
from app.models.public_booking import PublicBooking
from app.models.package import Package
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


def _nothing_stored(order_id):
    db.session.expire_all()
    order = db.session.get(PublicBooking, order_id)
    assert order.status != 'date_requested' and order.date_requested_at is None
    assert order.first_choice_date is None and order.riders is None and order.riding_level is None
    assert order.contact_phone is None and order.rider_notes is None


def _blocked(client, package_id, token, **query):
    params = dict(query, token=token) if token is not None else dict(query)
    assert client.get(f'/payment/book-time/{package_id}', query_string=params).status_code == 403
    assert client.post(f'/payment/book-time/{package_id}', query_string=query,
                       data=dict(good_answers(), **({'token': token} if token is not None else {}))).status_code == 403


def test_date_page_guards_unpaid_order(client, app, package):
    app.config['STRIPE_SECRET_KEY'] = 'sk_test_isolated'
    with patch('stripe.checkout.Session.create',
               return_value=SimpleNamespace(id='cs_test_unpaid', url='https://checkout.stripe.com/test')):
        assert client.get(f'/payment/checkout/{package.id}').status_code == 303
    order = PublicBooking.query.one()
    assert order.paid_at is None
    _blocked(client, package.id, access_token(order))
    _blocked(client, package.id, None)  # the checkout's session cookie alone is not enough either
    _nothing_stored(order.id)


def test_date_page_guards_unsigned_order(client, app, package):
    order = paid_order(client, app, package, signed=False)
    assert order.latest_waiver_id is None
    _blocked(client, package.id, access_token(order))
    _blocked(client, package.id, None)
    _nothing_stored(order.id)


def test_date_page_guards_another_orders_link(client, app, package):
    order = paid_order(client, app, package)
    other_package = Package(name='Other Package', description='Another package', price=199.0,
                            duration=2, features='One', is_active=True, max_riders=3)
    db.session.add(other_package)
    db.session.commit()
    other = PublicBooking(package_key=str(other_package.id), package_name=other_package.name,
                          amount_cents=19900, currency='eur', status='waiver_signed',
                          paid_at=order.paid_at, latest_waiver_id=order.latest_waiver_id,
                          stripe_checkout_session_id='cs_test_other')
    db.session.add(other)
    db.session.commit()
    good = access_token(order)

    _blocked(client, package.id, access_token(other))           # another order's link on this order's page
    _blocked(client, other_package.id, good)                     # this order's link on another order's page
    _blocked(client, package.id, good[:-4] + 'abcd')             # a tampered link
    _blocked(client, package.id, 'not-a-token')
    _blocked(client, package.id, good, booking_id=str(other.id))  # a link naming another booking
    _blocked(app.test_client(), package.id, None)                # no link at all
    _nothing_stored(order.id)
    _nothing_stored(other.id)

    # The order's own link still opens its own page.
    assert client.get(f'/payment/book-time/{package.id}', query_string={'token': good}).status_code == 200


def _admin_login(client, admin):
    from flask import g
    g.pop('_login_user', None)
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True


def _day_text(day):
    return day.strftime('%a %d %b %Y')


def test_admin_booking_page_shows_every_date_answer(client, app, package, admin_user):
    order = paid_order(client, app, package)
    answers = good_answers(notes='Two of us, one on a splitboard. <b>bold</b>')
    assert client.post(f'/payment/book-time/{package.id}',
                       data=dict(answers, token=access_token(order))).status_code == 302

    staff = app.test_client()
    _admin_login(staff, admin_user)
    page = staff.get(f'/admin/bookings/{order.id}')
    text = page.get_data(as_text=True)
    assert page.status_code == 200
    for label in ('Days asked for', 'First choice of day', 'Second choice', 'How many riders',
                  'How do you ride?', 'Phone or WhatsApp', 'Anything we should know?', 'Asked on'):
        assert label in text
    assert _day_text(date.today() + timedelta(days=10)) in text
    assert _day_text(date.today() + timedelta(days=11)) in text
    assert '>2<' in text
    assert 'Comfortable on blue and red runs' in text
    assert '+359 88 123 4567' in text
    assert 'Two of us, one on a splitboard. &lt;b&gt;bold&lt;/b&gt;' in text  # shown, never run as HTML
    assert 'date requested' in text
    assert '<option value="date_requested" selected>' in text  # the status the order really has


def test_admin_booking_page_marks_missing_optional_answers(client, app, package, admin_user):
    order = paid_order(client, app, package)
    assert client.post(f'/payment/book-time/{package.id}', data=dict(
        good_answers(second_choice='', phone='', notes='', riders='1'), token=access_token(order))).status_code == 302
    staff = app.test_client()
    _admin_login(staff, admin_user)
    text = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert _day_text(date.today() + timedelta(days=10)) in text
    assert text.count('Not given') == 3  # second choice, phone, note


def test_admin_booking_page_before_the_date_form(client, app, package, admin_user):
    order = paid_order(client, app, package)
    staff = app.test_client()
    _admin_login(staff, admin_user)
    text = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'No days asked for yet.' in text


def test_admin_saving_notes_keeps_date_requested(client, app, package, admin_user):
    order = paid_order(client, app, package)
    assert client.post(f'/payment/book-time/{package.id}',
                       data=dict(good_answers(), token=access_token(order))).status_code == 302
    staff = app.test_client()
    _admin_login(staff, admin_user)
    staff.post(f'/admin/bookings/{order.id}/update-status',
               data={'status': 'date_requested', 'admin_notes': 'Called them'})
    db.session.refresh(order)
    assert order.status == 'date_requested' and order.admin_notes == 'Called them'
    assert order.first_choice_date == date.today() + timedelta(days=10)
