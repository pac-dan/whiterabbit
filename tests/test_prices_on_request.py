"""Prices on request (owner decision, 8 Dec 2026): with PRICES_ON_REQUEST on, no
public page shows a price, every package button leads to the contact page, and
the checkout address sends the visitor there too."""
import pytest

from app import db
from app.models.package import Package


@pytest.fixture
def on_request(app):
    app.config['PRICES_ON_REQUEST'] = True
    with app.app_context():
        package = Package(name='Plateau Session', description='Two hours of filming.', price=220,
                          duration=2, features='A film\nA vertical cut', is_active=True)
        db.session.add(package)
        db.session.commit()
        package_id = package.id
    yield package_id
    app.config['PRICES_ON_REQUEST'] = False


def test_no_public_page_shows_a_price(client, on_request):
    for path in ('/', '/packages', f'/packages/{on_request}', '/snowboard-filming-bansko'):
        html = client.get(path).get_data(as_text=True)
        assert '€' not in html and '220.00' not in html, path


def test_package_pages_ask_for_the_price(client, on_request):
    for path in ('/packages', f'/packages/{on_request}'):
        html = client.get(path).get_data(as_text=True)
        assert 'Price on request' in html, path
        assert 'Ask for the price' in html, path
        assert '/contact?subject=Price' in html, path
        assert '/payment/checkout/' not in html, path


def test_checkout_address_sends_the_visitor_to_contact(client, on_request):
    response = client.get(f'/payment/checkout/{on_request}')
    assert response.status_code == 302
    assert '/contact' in response.headers['Location']


def test_home_shows_what_the_crew_runs_and_the_business_section(client, on_request):
    html = client.get('/').get_data(as_text=True)
    assert 'id="ride"' in html and 'action="/ride-with-us"' in html and 'Free, with your own lift pass' in html
    assert 'id="stop-crew"' in html and 'id="stop-music"' in html and 'free coffee' not in html.lower()
    assert 'Sky Bansko' in html and 'Tipsy Bar' in html
    assert 'id="locals"' in html and '/partners' in html


def test_no_page_tells_a_visitor_to_pay_on_the_site(client, on_request):
    """With the checkout closed, the steps and answers say to ask us; none points at a checkout that is not there."""
    for path in ('/faq', '/packages', f'/packages/{on_request}', '/snowboard-filming-bansko'):
        html = client.get(path).get_data(as_text=True)
        for gone in ('secure checkout', 'checkout page', 'pay half', 'Pay the other half', 'Stripe'):
            assert gone not in html, (path, gone)
    faq = client.get('/faq').get_data(as_text=True)
    assert 'We come back with a day and a price.' in faq and 'You do not pay anything on this site.' in faq
    assert 'Is my payment information secure?' not in faq and faq.count('<details data-faq') == 18
    assert 'Tell us your dates and which session you want. We come back with a price.' in client.get('/packages').get_data(as_text=True)
    assert 'Ask us for the price of the session you want.' in client.get('/snowboard-filming-bansko').get_data(as_text=True)


def test_the_faq_data_for_search_engines_matches_the_page_when_prices_are_on_request(client, on_request):
    import json
    import re
    html = client.get('/faq').get_data(as_text=True)
    data = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)]
    answers = [q['acceptedAnswer']['text'] for d in data if d.get('@type') == 'FAQPage' for q in d['mainEntity']]
    assert answers and not any('checkout' in a or 'Stripe' in a for a in answers)


def test_the_data_address_gives_no_price(client, on_request):
    """Full check, 13 Dec 2026: /api/packages gave the real price to anyone while the pages hid it."""
    rows = client.get('/api/packages').get_json()['packages']
    assert rows and all(row['price'] is None for row in rows), rows
    # No field of any row carries the amount (a bare '220' search trips on timestamps such as 14:02:26.022071).
    assert all(value not in (220, 220.0, '220', '220.0', '220.00') for row in rows for value in row.values()), rows


def test_the_terms_and_privacy_pages_do_not_ask_for_money_on_the_site(client, on_request):
    """The fixed wording (deposit, card provider) is for the day prices come back; on request it steps aside."""
    terms = client.get('/booking-terms').get_data(as_text=True)
    assert 'You pay nothing on this site.' in terms and 'we refund anything you have paid' in terms
    assert 'You pay half when you book' not in terms and 'deposit' not in terms.lower()
    privacy = client.get('/privacy').get_data(as_text=True)
    assert 'Stripe' not in privacy and '<h2>Payments</h2>' not in privacy
    assert 'data-privacy-item="hosts"' in privacy and 'kept by Neon, in London. These companies' in privacy
    faq = client.get('/faq').get_data(as_text=True)
    assert 'deposit' not in faq.lower()
