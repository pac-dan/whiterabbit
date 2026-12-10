"""A flat EUR 50 deposit up front (booking terms, 10 Dec 2026): the checkout charges the deposit,
the rest is paid by card through a link or marked as cash by staff, and films
cannot be sent until the full price is paid."""
from types import SimpleNamespace
from unittest.mock import patch

from app import db
from app.models.public_booking import PublicBooking
from app.services.checkout_service import balance_token, deposit_of, verify_balance, verify_payment
from tests.test_functional_commerce import start, payload

import pytest


def paid(client, app, package):
    order, _ = start(client, app, package)
    with patch('stripe.checkout.Session.retrieve', return_value=payload(order)):
        client.get(f'/payment/success/{package.id}?session_id=cs_test_order')
    assert order.paid_at
    return order


def balance_payload(order, **change):
    data = dict(id='cs_test_balance', mode='payment', payment_status='paid', client_reference_id=str(order.id),
                metadata={'order_id': str(order.id), 'package': order.package_key, 'kind': 'balance'},
                amount_total=order.balance_cents, currency='eur')
    data.update(change)
    return data


def test_deposit_is_a_flat_fifty_euro(app):
    assert app.config['DEPOSIT_CENTS'] == 5000
    assert deposit_of(22000) == 5000 and deposit_of(29999) == 5000 and deposit_of(5000) == 5000
    # A package cheaper than the deposit is paid in full, never more than its price.
    assert deposit_of(4999) == 4999 and deposit_of(1) == 1


def test_balance_page_shows_what_is_owed_and_sends_to_the_provider(client, app, sample_package):
    order = paid(client, app, sample_package)
    token = balance_token(order)
    page = client.get(f'/payment/balance/{token}').get_data(as_text=True)
    assert 'Deposit paid: €50.00' in page and '€249.99' in page
    with patch('stripe.checkout.Session.create', return_value=SimpleNamespace(id='cs_test_balance', url='https://checkout.stripe.com/rest')) as create:
        response = client.get(f'/payment/balance/{token}?pay=1')
    assert response.status_code == 303
    sent = create.call_args.kwargs
    assert sent['line_items'][0]['price_data']['unit_amount'] == 24999
    assert sent['metadata']['kind'] == 'balance'


def test_card_payment_of_the_rest_is_verified_once(client, app, sample_package):
    order = paid(client, app, sample_package)
    token = balance_token(order)
    with patch('stripe.checkout.Session.retrieve', return_value=balance_payload(order)):
        response = client.get(f'/payment/balance/{token}/paid?session_id=cs_test_balance')
    assert response.status_code == 302
    assert order.balance_paid_at and order.balance_method == 'card' and not order.balance_due
    assert 'All paid.' in client.get(f'/payment/balance/{token}').get_data(as_text=True)


@pytest.mark.parametrize('change', [{'amount_total': 1}, {'currency': 'usd'}, {'payment_status': 'unpaid'},
                                    {'metadata': {'order_id': '1', 'package': '1'}}])
def test_wrong_balance_payment_is_refused(client, app, sample_package, change):
    order = paid(client, app, sample_package)
    with pytest.raises(ValueError):
        verify_balance(balance_payload(order, **change))
    assert order.balance_due


def test_a_balance_payment_can_never_pass_as_a_deposit(client, app, sample_package):
    order, _ = start(client, app, sample_package)
    data = payload(order)
    data['metadata']['kind'] = 'balance'
    with pytest.raises(ValueError):
        verify_payment(data)
    assert not order.paid_at


def test_bad_or_unpaid_balance_link_is_refused(client, app, sample_package):
    assert client.get('/payment/balance/not-a-token').status_code == 403
    order, _ = start(client, app, sample_package)  # deposit not paid yet
    assert client.get(f'/payment/balance/{balance_token(order)}').status_code == 403


def test_films_wait_for_the_rest_then_cash_unlocks_them(client, app, sample_package, admin_user):
    from tests.test_functional_admin import login
    order = paid(client, app, sample_package)
    order.customer_email = 'rider@example.test'
    db.session.commit()
    login(client, admin_user)
    detail = client.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'not paid' in detail and '/payment/balance/' in detail and 'They paid the rest in cash' in detail
    with patch('app.routes.admin.EmailService') as mail:
        client.post(f'/admin/bookings/{order.id}/deliver', data={'video_links': 'https://youtu.be/abc'})
        assert not mail.called and not order.delivered_at
        client.post(f'/admin/bookings/{order.id}/balance-paid')
        assert order.balance_method == 'cash' and not order.balance_due
        mail.return_value.send_email.return_value = True
        client.post(f'/admin/bookings/{order.id}/deliver', data={'video_links': 'https://youtu.be/abc'})
        assert order.delivered_at and order.status == 'completed'
