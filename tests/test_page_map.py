"""The frame round the map (Dan, 12 Dec 2026): a short opening so the map is first, what it does as rows,
and the shared close. The map's own parts (built in another chat) must all still be there."""
import re

import pytest

from app.experience.content import EXPERIENCE
from tests.page_words import check_lines, check_words, main_html, titles, words

WORDS = EXPERIENCE['map_page']
# Every control the map's own code looks for.
MAP_IDS = ['mountain-map', 'map-locate', 'map-crew-open', 'map-clip-open', 'map-share', 'map-crew', 'map-clip-box',
           'map-where', 'map-stage', 'map-badges', 'map-in', 'map-out', 'map-left', 'map-right', 'map-tilt',
           'map-reset', 'map-full', 'map-caption', 'map-fallback', 'map-panel', 'map-claim', 'mountain-map-data']


@pytest.fixture
def main(client):
    return main_html(client, '/map')


def test_page_uses_the_shared_system(client):
    html = client.get('/map').get_data(as_text=True)
    assert '<div class="alpine-main pg-page pg-map" id="page-content">' in html
    assert html.index('css/pages.css') < html.index('css/mountain-map.css'), 'the map keeps the last word on its own parts'


def test_every_part_of_the_map_is_still_on_the_page(main):
    for ident in MAP_IDS:
        assert main.count(f'id="{ident}"') == 1, ident
    assert len(re.findall(r'<button type="button" data-run="[^"]+"', main)) >= 16


def test_the_opening_is_short_and_the_map_comes_straight_after(main):
    head = main[:main.index('id="mountain-map"')]
    assert titles(head) == [WORDS['title']] and '<p class="look-label">The map</p>' in head
    assert '<h1 class="pg-state">' in head, 'the title is statement size here so the map fits the first screen'
    assert 'ap-intro' not in main and 'plain English' not in main
    assert len(words(head).split()) <= 30


def test_what_it_does_is_three_rows_that_go_back_to_the_map(main):
    does = re.search(r'<section\b[^>]*id="map-does"[^>]*>(.*?)</section>', main, re.S).group(1)
    assert re.findall(r'<a class="pg-row" href="([^"]+)"><strong>([^<]+)</strong>', does) == [
        ('#mountain-map', 'Where am I'), ('#mountain-map', 'Crew pings'), ('#mountain-map', 'Add a clip')]
    assert main.index('id="map-does"') > main.index('class="map-note"')


def test_headings_in_order(main):
    assert titles(main) == [WORDS['title'], 'All runs', WORDS['does']['title'], EXPERIENCE['finale']['headline']]


def test_words_follow_the_method_and_claim_only_what_the_map_does(main):
    frame = main[:main.index('id="mountain-map"')] + main[main.index('id="map-does"'):]
    check_words(words(frame))
    check_lines([WORDS['does']['line'], *[r['line'] for r in WORDS['does']['rows']]])
    assert WORDS['title'].startswith('Find') and WORDS['does']['title'].startswith('Meet')
    # The safety note and the 30 minutes are the map's own words; the frame must not contradict them.
    assert 'It is not for navigation or safety.' in main and 'for 30 minutes' in words(main)
