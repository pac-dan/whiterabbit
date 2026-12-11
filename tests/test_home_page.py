"""The homepage on its own (Dan, 11 Dec 2026): one screen over the real film, the
day as five big words, the facts in their own band, and the places in large rows."""
import re
from html import unescape

import pytest

from app.experience.content import EXPERIENCE


@pytest.fixture
def html(client):
    response = client.get('/')
    assert response.status_code == 200
    return unescape(response.get_data(as_text=True))


def between(html, start, end):
    return html[html.index(start):html.index(end)]


def text(fragment):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment)).strip()


def test_hero_is_one_headline_over_the_film(html):
    hero = between(html, 'id="summit"', 'id="journey-map"')
    assert 'class="flow-section flow-hero home-hero"' in html
    heading = re.search(r'<h1 id="summit-title">(.*?)</h1>', hero, re.S).group(1)
    assert text(heading) == 'Coffee first. Then the mountain.' == EXPERIENCE['hero']['headline']
    assert re.findall(r'<span class="home-line">', heading) and len(re.findall(r'<span class="home-line">', heading)) == 2
    assert ' '.join(EXPERIENCE['hero']['headline_lines']) == EXPERIENCE['hero']['headline']
    assert html.count('<h1') == 1


def test_hero_has_one_button_and_no_drawn_sky(html):
    hero = between(html, 'id="summit"', 'id="journey-map"')
    assert re.findall(r'<a [^>]*class="exp-button[^"]*"[^>]*>([^<]*)</a>', hero) == ['Ride with us']
    assert 'href="#ride"' in hero and 'href="#journey"' in hero
    for gone in ('day-scene', 'day-sky', 'day-sun', 'day-moon', 'day-ridge', 'day-clock', 'day-boot.js'):
        assert gone not in html, gone
    # The film stage is the picture behind the hero.
    assert html.index('id="journey-video"') < html.index('id="summit"')


def test_day_is_five_words_each_with_one_line(html):
    stops = EXPERIENCE['journey']['stops']
    assert [s['title'] for s in stops] == ['Coffee', 'Ride', 'Film', 'Meet up', 'Music']
    cards = re.findall(r'<div class="stop-card">\s*<p class="stop-when">([^<]+)</p>\s*<h2 id="stop-([^"]+)-title">([^<]+)</h2>\s*<p class="stop-line">([^<]+)</p>\s*</div>', html)
    assert [(c[1], c[2]) for c in cards] == [(s['id'], s['title']) for s in stops]
    assert [c[0] for c in cards] == ['Morning', 'Day', 'Day', 'Evening', 'Night']
    for stop in stops:
        assert len(stop['title'].split()) <= 2 and len(stop['lines']) == 1


def test_day_words_match_the_crew_list(html):
    # The five stops are the same five parts of the day the About page lists.
    assert [(s['title'], s['lines'][0]) for s in EXPERIENCE['journey']['stops']] == \
           [(i['name'], i['line']) for i in EXPERIENCE['crew']['items']]


def test_proof_band_sits_between_the_film_and_the_form(html):
    band = between(html, '<section id="proof"', '<section id="ride"')
    assert 'class="home-proof"' in band
    assert len(re.findall(r'<li><strong>[^<]+</strong><span>[^<]+</span></li>', band)) == 4
    assert html.index('id="journey"') < html.index('id="proof"') < html.index('id="ride"')


def test_partners_are_tipsy_bar_and_sky_bansko_in_rows(html):
    rows = between(html, 'class="locals-rows"', 'id="note"')
    assert re.findall(r'<li><strong>([^<]+)</strong><span>[^<]+</span></li>', rows) == ['Tipsy Bar', 'Sky Bansko']
    assert '<p class="look-label">Where you will find us</p>' in rows


def test_home_stylesheet_loads_last(html):
    sheets = re.findall(r'<link rel="stylesheet" href="/static/experience/css/([a-z]+)\.css', html)
    assert sheets[-1] == 'home'
