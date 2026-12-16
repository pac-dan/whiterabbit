"""The privacy page (GAPS.md G-17): /privacy answers 200, says what the site
stores and why (taken from the models), names the support address, and is
linked from the footer, the waiver page and the date page."""
import re
from html import unescape

from app.models.feedback import Feedback
from app.models.inquiry import Inquiry
from app.models.newsletter import Newsletter
from app.models.public_booking import PublicBooking
from app.models.sticker_scan import StickerScan
from app.models.waiver import Waiver
from app.services.checkout_service import access_token
from tests.test_booking_date import paid_order, package  # noqa: F401  (fixture)


def _text(html):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', html))).strip()


def _links_to_privacy(html):
    return re.findall(r'<a\b[^>]*href="(?:https?://[^"/]+)?/privacy"[^>]*>', html)


def _privacy_items(client):
    html = client.get('/privacy').get_data(as_text=True)
    section = re.search(r'<section\b[^>]*data-privacy[^>]*>(.*?)</section>', html, re.S).group(1)
    return {key: _text(body) for key, body in
            re.findall(r'<p data-privacy-item="([a-z-]+)">(.*?)</p>', section, re.S)}


# Each G-17 item, the phrases the page must use for it, and the model columns
# that prove the site really stores it.
G17_ITEMS = {
    'booking': (('name', 'email'), (PublicBooking, ('customer_name', 'customer_email'))),
    'date-page': (('days you ask for', 'riders', 'how you ride', 'phone', 'note'),
                  (PublicBooking, ('first_choice_date', 'second_choice_date', 'riders', 'riding_level',
                                   'contact_phone', 'rider_notes'))),
    'waiver': (('signed waiver', 'time you signed', 'internet address', 'browser'),
               (Waiver, ('legal_name_signature', 'signed_at', 'ip_address', 'user_agent'))),
    'posting': (('may post clips',), (PublicBooking, ('may_post', 'may_post_at'))),
    'messages': (('contact page', 'feedback', 'message'),
                 (Inquiry, ('name', 'email', 'subject', 'message'))),
    'newsletter': (('email address',), (Newsletter, ('email', 'subscribed_at'))),
}


def test_privacy_page_answers_with_title_and_heading(client):
    response = client.get('/privacy')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert re.search(r'<title>\s*Privacy \| Momentum Crew\s*</title>', html)
    assert re.search(r'<h1>\s*Privacy\s*</h1>', html)


def test_privacy_page_covers_every_g17_item_and_the_models_store_it(client):
    items = _privacy_items(client)
    for key, (phrases, (model, columns)) in G17_ITEMS.items():
        assert key in items, f'no {key} item on the privacy page'
        for phrase in phrases:
            assert phrase in items[key].lower(), f'{key}: missing "{phrase}"'
        for column in columns:
            assert column in model.__table__.columns, f'{model.__name__}.{column} is not stored'
    assert {'rating', 'text', 'email', 'ip_address', 'user_agent'} <= set(Feedback.__table__.columns.keys())

    card = items['card'].lower()
    assert 'payment provider' in card and 'card details' in card and 'never reach this site' in card
    assert not {'card_number', 'card', 'cvc', 'pan'} & set(PublicBooking.__table__.columns.keys())

    sticker = items['sticker'].lower()
    assert 'count' in sticker and 'nothing about who scanned' in sticker
    assert set(StickerScan.__table__.columns.keys()) == {'id', 'code', 'day', 'count'}

    cookie = items['cookie'].lower()
    assert 'one cookie' in cookie and 'booking in progress' in cookie and 'no cookies for tracking' in cookie


def test_privacy_page_names_the_support_address(client, app):
    support = app.config['SUPPORT_EMAIL']
    assert support
    contact = _privacy_items(client)['contact']
    assert support in contact
    for word in ('see', 'correct', 'delete'):
        assert word in contact
    html = client.get('/privacy').get_data(as_text=True)
    assert f'href="mailto:{support}"' in html


def test_privacy_page_names_no_company_address_or_time_limit(client):
    text = ' '.join(_privacy_items(client).values()).lower()
    for absent in ('ltd', 'limited', 'eood', 'street', 'years', 'months', 'days after'):
        assert absent not in text, absent


def test_public_pages_load_nothing_from_another_company_unnamed(client):
    """G-17: a font or script from another company's server must be named."""
    for route in ('/', '/packages', '/faq', '/privacy', '/booking-terms', '/contact'):
        html = client.get(route).get_data(as_text=True)
        loads = re.findall(r'<(?:script|link|iframe|img)\b[^>]*(?:src|href)="(https?://[^"/]+)', html)
        loads = [host for host in loads if 'localhost' not in host]
        assert not loads, f'{route} loads from {loads}; name them on /privacy'
    assert 'YouTube' in _privacy_items(client)['outside']


def test_footer_links_to_privacy(client):
    for route in ('/', '/packages', '/faq', '/privacy'):
        html = client.get(route).get_data(as_text=True)
        footer = re.findall(r'<footer\b.*?</footer>', html, re.S)
        assert len(footer) == 1, route
        assert _links_to_privacy(footer[0]), f'no privacy link in the footer of {route}'


def test_waiver_page_links_to_privacy(client, app, package):  # noqa: F811
    paid_order(client, app, package, signed=False)
    response = client.get(f'/payment/waiver/{package.id}')
    assert response.status_code == 200
    main = response.get_data(as_text=True).split('<footer', 1)[0]
    assert _links_to_privacy(main), 'no privacy link on the waiver page itself'


def test_walk_in_waiver_page_links_to_privacy(client):
    response = client.get('/waiver/standalone')
    assert response.status_code == 200
    main = response.get_data(as_text=True).split('<footer', 1)[0]
    assert _links_to_privacy(main), 'no privacy link on the walk-in waiver page'


def test_date_page_links_to_privacy(client, app, package):  # noqa: F811
    order = paid_order(client, app, package)
    response = client.get(f'/payment/book-time/{package.id}?token={access_token(order)}')
    assert response.status_code == 200
    main = response.get_data(as_text=True).split('<footer', 1)[0]
    assert _links_to_privacy(main), 'no privacy link on the date page itself'
