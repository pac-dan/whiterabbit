"""The booking terms page (GAPS.md G-10): /booking-terms answers 200 with the
fixed wording, word for word, and is linked from the footer, the package page
and the waiver page."""
import re
from html import unescape

from tests.test_booking_date import paid_order, package  # noqa: F401  (fixture)

BODY = (
    'You pay half when you book. This deposit holds your day and is not refundable.',
    'You pay the other half after your session. We send your film, clips and photos once the full price is paid.',
    'Your day is fixed only when we confirm it by email.',
    'Need a different day? Tell us at least 48 hours before and we move it once at no cost. With less than 48 hours of notice the day cannot be moved.',
    'If the weather, closed lifts, illness or injury stop the session, we move it to another day of your stay. If no other day works, write to us and we will sort it out together.',
    'If we cancel and cannot offer you another day, we refund your deposit.',
    'You need your own lift pass, your own kit and your own insurance that covers winter sports and mountain rescue.',
    'Riding with the crew is social. You already know how to ride, you pick your own route and speed, and you ride at your own risk.',
    'Everyone signs our waiver before the first run. Under 18s need a parent or guardian to sign.',
    'We are a film crew. We do not guide, teach or supervise your riding.',
    'We post clips that show you only if you have said we may.',
)


def _text(html):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', html))).strip()


def _links_to_terms(html):
    return re.findall(r'<a\b[^>]*href="(?:https?://[^"/]+)?/booking-terms"[^>]*>', html)


def test_booking_terms_page_answers_with_the_g10_wording(client, app):
    response = client.get('/booking-terms')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert re.search(r'<title>\s*Booking Terms \| Momentum Crew\s*</title>', html)
    assert re.search(r'<h1>\s*Booking terms\s*</h1>', html)
    section = re.search(r'<section\b[^>]*data-booking-terms[^>]*>(.*?)</section>', html, re.S).group(1)
    paragraphs = [_text(p) for p in re.findall(r'<p>(.*?)</p>', section, re.S)]
    support = app.config['SUPPORT_EMAIL']
    assert support
    assert paragraphs == list(BODY) + [f'Questions: {support}']


def test_footer_links_to_booking_terms(client):
    for route in ('/', '/packages', '/faq', '/booking-terms'):
        html = client.get(route).get_data(as_text=True)
        footer = re.findall(r'<footer\b.*?</footer>', html, re.S)
        assert len(footer) == 1, route
        assert _links_to_terms(footer[0]), f'no booking terms link in the footer of {route}'


def test_package_page_links_to_booking_terms(client, package):  # noqa: F811
    html = client.get(f'/packages/{package.id}').get_data(as_text=True)
    main = html.split('<footer', 1)[0]
    assert _links_to_terms(main), 'no booking terms link on the package page itself'


def test_waiver_page_links_to_booking_terms(client, app, package):  # noqa: F811
    paid_order(client, app, package, signed=False)
    response = client.get(f'/payment/waiver/{package.id}')
    assert response.status_code == 200
    main = response.get_data(as_text=True).split('<footer', 1)[0]
    assert _links_to_terms(main), 'no booking terms link on the waiver page itself'


def test_walk_in_waiver_page_links_to_booking_terms(client):
    response = client.get('/waiver/standalone')
    assert response.status_code == 200
    main = response.get_data(as_text=True).split('<footer', 1)[0]
    assert _links_to_terms(main), 'no booking terms link on the walk-in waiver page'
