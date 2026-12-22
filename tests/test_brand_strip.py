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


def test_strip_then_the_map_sit_straight_under_the_hero(home):
    # Dan, 22 Dec 2026: the brands just beneath the hero and the map higher, both ahead of the day and the films.
    places = [home.index(i) for i in ('id="summit"', 'id="brands"', 'id="mountain"', 'id="journey"', 'id="ring"')]
    assert places == sorted(places), places
    assert home[places[0]:places[2]].count('<section') == 2   # only the strip and the map open between the hero and the day


def test_every_brand_is_named_and_links_to_its_own_site(home):
    part = strip(home)
    for brand in EXPERIENCE['brands']['items']:
        link = re.search(r'<a href="%s" target="_blank" rel="noopener" aria-label="%s">' % (
            re.escape(brand['href']), re.escape(brand['name'])), part)
        assert link, brand['name']
        assert 'alt="%s"' % brand['name'] in part


def test_now_coco_sky_bansko_buttermasterr_and_k2_are_on_the_strip():
    names = [brand['name'] for brand in EXPERIENCE['brands']['items']]
    for wanted in ('Now Coco', 'Sky Bansko', 'ButterMasterr', 'K2 Snowboarding'):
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
    assert 'href="https://www.youtube.com/@MomentumClipsBansko"' in dock.group(1)
    assert 'href="https://www.tiktok.com/@momentumclipsbansko"' in dock.group(1)
    assert re.findall(r'social-btn is-(\w+)', dock.group(1)) == ['instagram', 'whatsapp', 'youtube', 'tiktok']


def test_menu_holds_no_social_buttons(home):
    menu = re.search(r'<div class="alpine-menu-panel">(.*?)</details>', home, re.S)
    assert menu and 'social-btn' not in menu.group(1) and 'social-row' not in home


def test_an_account_with_no_address_is_left_off(app, client, monkeypatch):
    from app.utils import seo
    monkeypatch.setitem(seo.SOCIAL_LINKS, 'SOCIAL_TIKTOK', '')
    page = unescape(client.get('/about').get_data(as_text=True))
    dock = re.search(r'<aside class="social-dock"[^>]*>(.*?)</aside>', page, re.S).group(1)
    assert re.findall(r'social-btn is-(\w+)', dock) == ['instagram', 'whatsapp', 'youtube']


def test_side_box_is_one_panel_on_the_edge():
    css = open(os.path.join(STATIC, 'experience', 'css', 'look.css'), encoding='utf8').read()
    box = re.search(r'\.social-dock\{([^}]*)\}', css).group(1)
    assert 'position:fixed' in box and 'flex-direction:column' in box and 'background:' in box and 'top:50%' in box and 'right:0' in box
    assert css.isascii()


def test_social_buttons_are_big_enough_to_tap():
    css = open(os.path.join(STATIC, 'experience', 'css', 'look.css'), encoding='utf8').read()
    sizes = [int(n) for n in re.findall(r'\.social-btn\{[^}]*?width:(\d+)px', css)] + \
            [int(n) for n in re.findall(r'\.social-dock \.social-btn\{width:(\d+)px', css)]
    assert sizes and min(sizes) >= 48
