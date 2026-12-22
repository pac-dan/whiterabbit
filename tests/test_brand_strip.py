"""The moving strip of brand logos on the home page and the floating social buttons (Dan, 22 Dec 2026)."""
import os
import re
from html import unescape

import pytest

from app.experience.content import EXPERIENCE

STATIC = os.path.join(os.path.dirname(__file__), '..', 'app', 'static')


@pytest.fixture
def home(client):
    response = client.get('/')
    assert response.status_code == 200
    return unescape(response.get_data(as_text=True))


def strip(home):
    return home[home.index('id="brands"'):home.index('id="mountain"')]


def test_strip_sits_between_the_films_and_the_map(home):
    assert home.index('id="ring"') < home.index('id="brands"') < home.index('id="mountain"')


def test_every_brand_is_named_and_links_to_its_own_site(home):
    part = strip(home)
    for brand in EXPERIENCE['brands']['items']:
        link = re.search(r'<a href="%s" target="_blank" rel="noopener" aria-label="%s">' % (
            re.escape(brand['href']), re.escape(brand['name'])), part)
        assert link, brand['name']
        assert 'alt="%s"' % brand['name'] in part


def test_sky_bansko_buttermasterr_and_k2_are_on_the_strip():
    names = [brand['name'] for brand in EXPERIENCE['brands']['items']]
    for wanted in ('Sky Bansko', 'ButterMasterr', 'K2 Snowboarding'):
        assert wanted in names


def test_every_logo_file_is_in_the_site():
    for brand in EXPERIENCE['brands']['items']:
        path = os.path.join(STATIC, brand['logo'])
        assert os.path.getsize(path) > 300, brand['logo']


def test_only_the_first_copy_of_the_row_is_read_out_or_tabbed_to(home):
    part = strip(home)
    count = len(EXPERIENCE['brands']['items'])
    assert len(re.findall(r'<li>', part)) == count
    assert len(re.findall(r'<li aria-hidden="true">', part)) == count * 7
    assert len(re.findall(r'tabindex="-1"', part)) == count * 7


def test_strip_stops_for_visitors_who_ask_for_less_motion():
    css = open(os.path.join(STATIC, 'experience', 'css', 'home.css'), encoding='utf8').read()
    assert '@keyframes brand-slide' in css
    assert re.search(r'prefers-reduced-motion:reduce\)\{\.flow-site \.brand-track\{animation:none', css)
    assert css.isascii()


@pytest.mark.parametrize('path', ['/', '/map', '/about', '/faq', '/contact', '/partners'])
def test_social_buttons_float_on_every_public_page(client, path):
    page = unescape(client.get(path).get_data(as_text=True))
    dock = re.search(r'<aside class="social-dock"[^>]*>(.*?)</aside>', page, re.S)
    assert dock, path
    assert 'href="https://www.instagram.com/momentumclipsbansko/"' in dock.group(1)
    assert 'href="https://wa.me/353873684392"' in dock.group(1)
    assert 'tiktok' not in dock.group(1) and 'youtube' not in dock.group(1)


def test_menu_holds_the_same_buttons(home):
    row = re.search(r'<div class="social-row"[^>]*>(.*?)</div>', home, re.S)
    assert row and row.group(1).count('class="social-btn') == 2


def test_social_buttons_are_big_enough_to_tap():
    css = open(os.path.join(STATIC, 'experience', 'css', 'look.css'), encoding='utf8').read()
    sizes = [int(n) for n in re.findall(r'\.social-btn\{[^}]*?width:(\d+)px', css)] + \
            [int(n) for n in re.findall(r'\.social-dock \.social-btn\{width:(\d+)px', css)]
    assert sizes and min(sizes) >= 48
