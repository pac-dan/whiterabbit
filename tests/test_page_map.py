"""The frame round the map (Dan, 12 Dec 2026): the map is the first thing on the page, what it does as rows,
and the shared close. The map's own parts (built in another chat) must all still be there."""
import re

import pytest

from app.experience.content import EXPERIENCE
from tests.page_words import check_lines, check_words, main_html, titles, words

WORDS = EXPERIENCE['map_page']
# Every control the map's own code looks for on a visitor's page. The three adding parts (map-clip-open,
# map-clip-box, map-claim) are staff only since 13 Dec 2026: tests/test_admin_only_dec13.py covers both sides.
MAP_IDS = ['mountain-map', 'map-locate', 'map-crew-open', 'map-share', 'map-crew', 'map-snow-open', 'map-snow',
           'map-where', 'map-stage', 'map-badges', 'map-in', 'map-out', 'map-left', 'map-right', 'map-tilt',
           'map-reset', 'map-full', 'map-pan-up', 'map-pan-left', 'map-pan-right', 'map-pan-down', 'map-caption', 'map-fallback', 'map-panel', 'mountain-map-data']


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


def test_arrow_buttons_move_the_map_four_ways(main):
    # Dan, 13 Dec 2026: arrows to move left, right, up and down. Each carries its direction and a spoken name.
    pad = re.search(r'<div class="map-pan" role="group" aria-label="Move the map">(.*?)</div>', main, re.S).group(1)
    buttons = re.findall(r'<button type="button" id="(map-pan-\w+)" data-pan="([^"]+)" aria-label="([^"]+)">', pad)
    assert buttons == [('map-pan-up', '0,1', 'Move the map up'), ('map-pan-left', '1,0', 'Move the map left'),
                       ('map-pan-right', '-1,0', 'Move the map right'), ('map-pan-down', '0,-1', 'Move the map down')]
    assert main.index('class="map-pan"') > main.index('id="map-stage"') and main.index('class="map-pan"') < main.index('id="map-panel"')


def test_the_map_is_the_first_thing_on_the_page(main):
    # Dan, 12 Dec 2026 (PR 34): no heading or intro above the map. The page keeps one h1 for search, out of sight.
    head = main[:main.index('id="mountain-map"')]
    assert titles(head) == ['Bansko mountain map'] and '<h1 class="map-h1">' in head
    assert 'look-label' not in head and 'pg-map-head' not in main
    assert 'ap-intro' not in main and 'plain English' not in main


def test_what_it_does_is_two_rows_that_go_back_to_the_map(main):
    does = re.search(r'<section\b[^>]*id="map-does"[^>]*>(.*?)</section>', main, re.S).group(1)
    assert re.findall(r'<a class="pg-row" href="([^"]+)"><strong>([^<]+)</strong>', does) == [
        ('#mountain-map', 'Where am I'), ('#mountain-map', 'Crew pings')]
    assert main.index('id="map-does"') > main.index('class="map-note"')


def test_headings_in_order(main):
    assert titles(main) == ['Bansko mountain map', 'All runs', WORDS['does']['title'], EXPERIENCE['finale']['headline']]


def test_words_follow_the_method_and_claim_only_what_the_map_does(main):
    frame = main[:main.index('id="mountain-map"')] + main[main.index('id="map-does"'):]
    check_words(words(frame))
    check_lines([WORDS['does']['line'], *[r['line'] for r in WORDS['does']['rows']]])
    assert WORDS['does']['title'].startswith('Meet')
    # The safety note and the 30 minutes are the map's own words; the frame must not contradict them.
    assert 'It is not for navigation or safety.' in main and 'for 30 minutes' in words(main)
