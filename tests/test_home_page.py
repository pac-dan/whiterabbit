"""The homepage on its own (Dan, 11 and 12 Dec 2026): one screen over the real film, five
big words, the facts in their own band, then a piece of every page: films, map, places,
the two of us, and the way in."""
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
    assert text(heading) == 'Join the crew.' == EXPERIENCE['hero']['headline']
    assert len(re.findall(r'<span class="home-line">', heading)) == 1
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
    assert [s['title'] for s in stops] == ['Crew', 'Ride', 'Film', 'Meet up', 'Music']
    cards = re.findall(r'<div class="stop-card">\s*<p class="stop-when">([^<]+)</p>\s*<h2 id="stop-([^"]+)-title">([^<]+)</h2>\s*<p class="stop-line">([^<]+)</p>\s*</div>', html)
    assert [(c[1], c[2]) for c in cards] == [(s['id'], s['title']) for s in stops]
    assert [c[0] for c in cards] == ['Who we are', 'What we do', 'Day', 'Evening', 'Night']
    for stop in stops:
        assert len(stop['title'].split()) <= 2 and len(stop['lines']) == 1


def test_day_words_match_the_crew_list(html):
    # The five stops are the same five parts of the day the About page lists.
    assert [(s['title'], s['lines'][0]) for s in EXPERIENCE['journey']['stops']] == \
           [(i['name'], i['line']) for i in EXPERIENCE['crew']['items']]


def test_facts_band_is_gone_and_the_films_follow_the_film_scroll(html):
    # Dan, 12 Dec 2026: the four facts said nothing, and the white band jarred against the navy.
    assert 'id="proof"' not in html and 'home-proof' not in html and 'look-proof' not in html
    gap = between(html, 'id="stop-music"', 'id="ring"')
    assert '<section id=' not in gap


def test_opening_has_a_scroll_cue_and_the_headline_stays_in_the_page(html):
    hero = between(html, 'id="summit"', 'id="journey-map"')
    assert '<p class="home-cue" aria-hidden="true">Scroll</p>' in hero
    assert '<h1 id="summit-title">' in hero and 'id="hero-book"' in hero


def test_places_are_tipsy_bar_and_sky_bansko_as_giant_rows(html):
    # Round 4: the section talks to riders (where we meet); businesses get one line at its foot.
    places = between(html, 'id="locals"', 'id="note"')
    assert '<p class="look-label">Where we meet</p>' in places
    rows = between(html, 'class="locals-rows"', 'id="note"')
    assert re.findall(r'<li><strong>([^<]+)</strong><span class="home-mono">(?:<em>[^<]+</em>)+</span></li>', rows) == ['Tipsy Bar', 'Sky Bansko']
    assert 'class="locals-biz home-mono"' in places and EXPERIENCE['locals']['title'] in places


def test_films_headline_sits_either_side_of_a_film_window(html):
    head = between(html, 'id="ring"', 'id="floating-gallery"')
    assert head.count('class="home-side"') == 2
    assert text(head[head.index('<h2'):head.index('</h2>')]) == 'Watch a day with us.'
    window = head[head.index('id="film-window"'):head.index('</button>')]
    assert '<video muted loop playsinline preload="none"' in window and 'data-src="' in window
    assert 'class="flow-section-head home-split" data-look-rise' in head


def test_map_is_a_full_screen_picture_with_the_words_at_its_edges(html):
    mountain = between(html, 'id="mountain"', 'id="locals"')
    assert 'home-wide' in mountain and 'home-wide-pic' in mountain
    title = mountain[mountain.index('<h2'):mountain.index('</h2>')]
    assert title.count('class="home-side"') == 2 and text(title) == 'Find us up there.'
    assert EXPERIENCE['hero']['coordinates'] in mountain


def test_stepped_edges_lead_into_the_films_and_the_places(html):
    for start, end in (('id="ring"', 'id="floating-gallery"'), ('id="locals"', 'class="locals-copy"')):
        steps = between(html, start, end)
        assert 'class="home-steps" aria-hidden="true"' in steps and steps.count('<i style="--h:') == 12


def test_reach_us_is_a_giant_list_and_the_page_ends_on_the_name(html):
    ways = html[html.index('class="join-ways"'):]
    ways = ways[:ways.index('</ul>')]
    assert re.findall(r'<strong>([^<]+)</strong>', ways) == ['WhatsApp', 'Call', 'Email']
    tail = html[html.index('id="ride"'):]
    assert '<p class="home-wordmark" aria-hidden="true">Momentum Crew</p>' in tail


def test_home_stylesheet_loads_last(html):
    sheets = re.findall(r'<link rel="stylesheet" href="/static/experience/css/([a-z]+)\.css', html)
    assert sheets[-1] == 'home'


def test_coffee_is_said_once_at_most(html):
    # Dan, 12 Dec 2026: this is a snowboard crew, not a coffee page.
    page = text(between(html, 'id="summit"', '<nav class="flow-progress"'))
    assert len(re.findall(r'coffee', page, re.I)) <= 1, re.findall(r'.{30}coffee.{30}', page, re.I)
    head = between(html, '<head', '</head>')
    assert 'coffee' not in head.lower()


def test_section_order_is_one_piece_of_every_page(html):
    ids = ['id="summit"', 'id="journey"', 'id="ring"', 'id="mountain"', 'id="locals"', 'id="note"', 'id="bansko"', 'id="ride"']
    places = [html.index(i) for i in ids]
    assert places == sorted(places), list(zip(ids, places))
    assert html.count('id="ride"') == 1 and '<section id="ride"' not in html


def test_each_section_opens_its_own_page(html):
    # The films section links to the films page only once a film exists (15 Dec 2026): see test_launch_pass.py.
    pairs = [('id="mountain"', 'id="locals"', '/map'),
             ('id="locals"', 'id="note"', '/partners'), ('id="note"', 'id="bansko"', '/about'),
             ('id="bansko"', '<nav class="flow-progress"', '/contact')]
    for start, end, link in pairs:
        assert f'href="{link}"' in between(html, start, end), (start, link)


def test_join_has_the_name_form_and_three_ways_to_talk(html):
    join = between(html, 'id="bansko"', '<nav class="flow-progress"')
    assert 'action="/ride-with-us"' in join
    for field in ('name="name"', 'name="email"', 'name="phone"', 'name="riders"', 'name="when"'):
        assert field in join, field
    phone = EXPERIENCE['contact']['phone']
    assert f'id="join-whatsapp" href="https://wa.me/{phone[1:]}"' in join
    assert f'id="join-call" href="tel:{phone}"' in join
    assert re.search(r'id="join-email" href="mailto:[^"@]+@[^"]+"', join)


def test_film_cards_have_no_arrow(html):
    films = between(html, 'id="film-stage"', 'class="film-navigation"')
    assert 'film-play-icon' not in html
    assert 'ui-arrow' not in films and '<svg' not in films


def test_loader_is_the_box_not_a_count(html):
    cover = between(html, 'id="look-loader"', 'id="exp-track"')
    assert '<canvas id="look-box"' in cover and 'Bansko' in cover
    assert 'look-count' not in html and '%</span>' not in cover


def test_loading_box_draws_cheaply():
    """The box shows while the page loads: no canvas blur, no wall rings, drawn from a worker where it can be."""
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / 'app/static/experience/js/look-boot.js').read_text(encoding='utf-8')
    assert 'shadowBlur' not in src and 'rings on the wall' not in src
    assert 'transferControlToOffscreen' in src and 'new Worker(src)' in src
