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
    assert 'id="ride"' in html and 'action="/ride-with-us"' in html and 'Riding with the crew is free.' in html
    assert 'class="day-scene"' in html and 'data-day-part="4"' in html and 'free coffee' not in html.lower()
    assert 'Sky Bansko' in html and 'Tipsy Bar' in html
    assert 'id="locals"' in html and '/partners' in html
