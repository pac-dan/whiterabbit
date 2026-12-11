"""The favourites look on every page (Dan, 11 Dec 2026): the public site sells
nothing outside the package pages, every inner page ends on the closing question,
and the main pages speak crew-first with a label over the heading."""
import re

import pytest

from app import db
from app.experience.content import EXPERIENCE
from app.models.package import Package

# The pages that still sell on purpose. Everything else must not link to them.
SELLING = ('/packages', '/snowboard-filming-bansko')
PUBLIC = ['/', '/about', '/map', '/faq', '/partners', '/contact', '/gallery', '/testimonials', '/my-films',
          '/is-this-a-snowboard-tour', '/tips/what-to-wear-on-camera', '/booking-terms', '/privacy',
          '/feedback', '/waiver/standalone', '/nope-404']
CLOSING = ['/about', '/map', '/faq', '/partners', '/contact', '/gallery', '/testimonials', '/is-this-a-snowboard-tour']


@pytest.fixture
def page(client, app):
    with app.app_context():
        db.session.add(Package(name='Half day film', description='A film day', price=150, duration=3, features=None))
        db.session.commit()
    return lambda path: client.get(path).get_data(as_text=True)


@pytest.mark.parametrize('path', PUBLIC)
def test_no_packages_links(page, path):
    hrefs = re.findall(r'<a\b[^>]*\bhref="([^"]*)"', page(path))
    assert hrefs, path
    assert [h for h in hrefs if re.match(r'^(https?://[^/]+)?/packages(/|$|\?|#)', h)] == []


@pytest.mark.parametrize('path', CLOSING)
def test_closing_question_and_one_button(page, path):
    html = page(path)
    blocks = re.findall(r'<section class="ap-closing" data-look-closing>(.*?)</section>', html, re.S)
    assert len(blocks) == 1, path
    finale = EXPERIENCE['finale']
    assert f'<p class="look-label">{finale["label"]}</p>' in blocks[0]
    assert f'<h2>{finale["headline"]}</h2>' in blocks[0]
    assert re.findall(r'<a\b[^>]*href="([^"]*)"[^>]*>([^<]*)</a>', blocks[0]) == [('/#ride', finale['button'])]
    # The closing is the last thing in the page body, straight before the footer.
    assert html.index('data-look-closing') > html.rindex('</h1>')


def test_closing_is_not_on_tips_pages(page):
    # Tips pages end on their own link to the service page (GAPS G-18).
    assert 'data-look-closing' not in page('/tips/what-to-wear-on-camera')


@pytest.mark.parametrize('path, label, heading', [
    ('/about', 'Who we are', 'Two riders.<br>One crew.'),
    ('/contact', 'Talk to us', 'Say hello.'),
    ('/gallery', EXPERIENCE['films']['label'], 'Watch a day<br>with us.'),
    ('/partners', EXPERIENCE['locals']['label'], EXPERIENCE['locals']['title']),
    ('/nope-404', 'Page not found', 'Off the trail.'),
])
def test_crew_wording_label_over_heading(page, path, label, heading):
    html = page(path)
    assert re.search(r'<p class="look-label">%s</p>\s*<h1>%s' % (re.escape(label), re.escape(heading)), html), path


@pytest.mark.parametrize('path', ['/about', '/contact', '/gallery', '/partners', '/nope-404'])
def test_crew_wording_sells_nothing(page, path):
    main = re.search(r'<main\b.*?</main>', page(path), re.S).group(0)
    text = re.sub(r'<[^>]+>', ' ', main).lower()
    for word in ('book now', 'buy', 'price', 'package', 'deal', '€'):
        assert word not in text, (path, word)


def test_crew_wording_footer_sells_nothing(page):
    foot = re.search(r'<footer\b.*?</footer>', page('/about'), re.S).group(0)
    assert 'Book anytime' not in foot and 'deals' not in foot
    assert 'New films and news from the crew' in foot
