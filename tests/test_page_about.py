"""The About page (Dan, 12 Dec 2026): the homepage's system and wording method, one page deep."""
import re

import pytest

from app.experience.content import EXPERIENCE
from tests.page_words import check_lines, check_words, main_html, titles, words

ABOUT = EXPERIENCE['about']


@pytest.fixture
def main(client):
    return main_html(client, '/about')


def test_page_uses_the_shared_system(client, main):
    html = client.get('/about').get_data(as_text=True)
    assert 'css/pages.css' in html and html.index('css/site-look.css') < html.index('css/pages.css')
    assert '<div class="alpine-main pg-page" id="page-content">' in html


def test_headings_in_order_are_orders_or_the_riders_sentence(main):
    assert titles(main) == ['Meet the crew.', 'Nobody to ride with?', 'Come for one part.', 'Dan and Kevin',
                            'Find us.', EXPERIENCE['finale']['headline']]
    labels = re.findall(r'<p class="look-label">([^<]+)</p>', main)
    assert labels == ['Who we are', 'Who it is for', 'How a day goes', 'The two of us', 'Where we meet', 'Join in']


def test_opening_is_a_full_screen_picture_with_the_words_at_its_edges(main):
    opening = main[main.index('class="pg-wide"'):main.index('id="about-for"')]
    assert 'class="pg-wide-pic"' in opening and 'crew-stop-4.webp' in opening and 'alt="Riders at the top of the lift' in opening
    title = opening[opening.index('<h1'):opening.index('</h1>')]
    assert title.count('class="pg-side"') == 2
    assert EXPERIENCE['hero']['coordinates'] in opening
    assert re.findall(r'<span>([^<]+)</span>', opening[opening.index('pg-wide-facts'):]) == ABOUT['facts']
    assert 'class="pg-steps" aria-hidden="true"' in main[main.index('id="about-for"'):main.index('id="about-day"')]


def test_the_day_is_four_giant_rows_with_the_homepage_lines(main):
    day = main[main.index('id="about-day"'):main.index('id="about-us"')]
    rows = re.findall(r'<strong>([^<]+)</strong><span><em>([^<]+)</em>([^<]+)</span>', day)
    assert [r[0] for r in rows] == ['Ride', 'Film', 'Meet up', 'Music']
    assert [r[1] for r in rows] == ['Morning', 'Day', 'Evening', 'Night']
    home = {i['name']: i['line'] for i in EXPERIENCE['crew']['items']}
    assert all(home[name] == line for name, _, line in rows)


def test_the_two_of_us_sit_either_side_of_the_film_and_nothing_is_made_up(main):
    us = re.search(r'<section[^>]*id="about-us"[^>]*>(.*?)</section>', main, re.S).group(1)
    assert us.count('class="pg-side"') == 2 and 'data-look-rise' in us
    assert re.search(r'<video muted loop playsinline preload="none" poster="[^"]+" data-loop-src="[^"]+\.mp4"', us)
    # The only sentence here is the one Dan called normal. No bios until he sends them.
    assert words(us) == 'The two of us Dan and Kevin Most mornings we are at Sky Bansko before the first lift. Come and say hello.'


def test_where_we_meet_is_the_two_places_and_the_map(main):
    where = main[main.index('id="about-where"'):main.index('data-look-closing')]
    assert re.findall(r'<strong>([^<]+)</strong>', where) == ['Tipsy Bar', 'Sky Bansko', 'The mountain']
    assert re.findall(r'<a class="pg-row" href="([^"]+)"', where) == ['/map']
    assert EXPERIENCE['meet']['line'] in where


def test_words_follow_the_method(main):
    text = words(main)
    check_words(text)
    assert 'coffee' not in text.lower()
    assert 'nobody to ride with' in text.lower()
    check_lines([ABOUT['line'], ABOUT['who']['line'], ABOUT['day']['line'], ABOUT['us']['line'],
                 *[p['line'] for p in ABOUT['day']['parts']]])
    for head in (ABOUT['title'], ABOUT['day']['title'], ABOUT['where']['title']):
        assert head.split()[0] in ('Meet', 'Come', 'Find') and len(head.split()) <= 4


def test_page_ends_on_the_shared_close_and_the_name(client):
    html = client.get('/about').get_data(as_text=True)
    tail = html[html.index('data-look-closing'):]
    assert '<p class="pg-wordmark" aria-hidden="true">Momentum Crew</p>' in tail
    assert tail.index('pg-wordmark') < tail.index('<footer')
