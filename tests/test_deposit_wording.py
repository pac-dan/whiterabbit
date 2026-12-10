"""The deposit wording a visitor reads matches the amount the checkout charges
(owner decision, 10 Dec 2026: a flat EUR 50 deposit, the rest after the session)."""
from types import SimpleNamespace
from unittest.mock import patch

from app.utils.faq import FAQ_ENTRIES


def _figure(app):
    cents = app.config['DEPOSIT_CENTS']
    assert cents % 100 == 0
    return f'€{cents // 100}'


def test_package_pages_name_the_deposit_and_never_say_half(client, app, sample_package):
    figure = _figure(app)
    listing = client.get('/packages').get_data(as_text=True)
    assert f'pay {figure} to hold your day' in listing
    detail = client.get(f'/packages/{sample_package.id}').get_data(as_text=True)
    assert f'{figure} now to hold your day. The rest after your session.' in detail
    for html in (listing, detail):
        assert 'pay half' not in html and 'Half now' not in html and 'other half' not in html


def test_package_listing_names_no_figure_while_prices_are_on_request(client, app, sample_package):
    app.config['PRICES_ON_REQUEST'] = True
    listing = client.get('/packages').get_data(as_text=True)
    assert 'pay a deposit to hold your day' in listing and '€' not in listing


def test_questions_page_answers_name_the_deposit(app):
    figure = _figure(app)
    answers = ' '.join(item['answer'] for item in FAQ_ENTRIES)
    assert f'pay the {figure} deposit' in answers and f'A {figure} deposit when you book' in answers
    assert 'pay half' not in answers and 'other half' not in answers


def test_the_payment_page_line_says_deposit_not_half(client, app, sample_package):
    app.config['STRIPE_SECRET_KEY'] = 'sk_test_isolated'
    made = SimpleNamespace(id='cs_test_order', url='https://checkout.stripe.com/test')
    with patch('stripe.checkout.Session.create', return_value=made) as create:
        assert client.get(f'/payment/checkout/{sample_package.id}').status_code == 303
    name = create.call_args.kwargs['line_items'][0]['price_data']['product_data']['name']
    assert name == 'Test Package: deposit'
