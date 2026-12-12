"""The page for Bansko businesses (Dan, 12 Dec 2026): the homepage's system, written for an owner, selling nothing."""
import re

import pytest

from app.experience.content import EXPERIENCE
from tests.page_words import check_lines, check_words, main_html, titles, words

BIZ, LOCALS = EXPERIENCE['business'], EXPERIENCE['locals']


@pytest.fixture
def main(client):
    return main_html(client, '/partners')


def section(main, ident):
    return re.search(r'<section\b[^>]*id="%s"[^>]*>(.*?)</section>' % ident, main, re.S).group(1)


def test_page_uses_the_shared_system(client):
    assert '<div class="alpine-main pg-page pg-partners" id="page-content">' in client.get('/partners').get_data(as_text=True)


def test_headings_in_order(main):
    assert titles(main) == [LOCALS['title'], 'Be where we meet.', 'Join these two.', 'Start with a chat.',
                            'Tell us about it.', EXPERIENCE['finale']['headline']]
    assert re.findall(r'<p class="look-label">([^<]+)</p>', main) == [
        LOCALS['label'], 'What you get', 'Already with us', 'How it works', 'Talk to us', 'Join in']


def test_opening_is_the_owners_own_question_over_a_full_screen_picture(main):
    opening = main[main.index('class="pg-wide"'):main.index('id="biz-get"')]
    assert 'crew-stop-6.webp' in opening and opening.count('class="pg-side"') == 2
    assert LOCALS['line'] in opening and 'Our riders eat, drink and gear up' in LOCALS['line']
    assert re.findall(r'<span>([^<]+)</span>', opening[opening.index('pg-wide-facts'):]) == BIZ['facts']
    assert 'class="pg-steps" aria-hidden="true"' in main[main.index('id="biz-get"'):main.index('id="biz-in"')]


def test_what_a_place_gets_is_four_giant_rows(main):
    rows = re.findall(r'<strong>([^<]+)</strong><span><em>([^<]+)</em>([^<]+)</span>', section(main, 'biz-get'))
    assert [r[0] for r in rows] == ['Riders', 'The film', 'The map', 'Clips']
    assert all(len(r[0].split()) <= 2 for r in rows)


def test_the_two_places_already_in_are_named_and_no_others(main):
    assert re.findall(r'<strong>([^<]+)</strong>', section(main, 'biz-in')) == ['Tipsy Bar', 'Sky Bansko']


def test_talk_to_us_is_the_giant_list_with_real_links(main):
    talk = section(main, 'biz-talk')
    links = re.findall(r'<a class="pg-row" id="biz-(\w+)" href="([^"]+)"[^>]*><strong>([^<]+)</strong>', talk)
    assert [(l[0], l[2]) for l in links] == [('whatsapp', 'WhatsApp'), ('call', 'Call'), ('email', 'Email')]
    phone = EXPERIENCE['contact']['phone']
    assert links[0][1] == 'https://wa.me/' + phone.lstrip('+') and links[1][1] == 'tel:' + phone
    assert links[2][1].startswith('mailto:') and '@' in links[2][1]


def test_words_follow_the_method_and_sell_nothing(main):
    text = words(main)
    check_words(text)
    for gone in ('books a session', 'hosted weekend', 'fridge magnet', 'add-on', 'commission'):
        assert gone not in text, gone
    check_lines([LOCALS['line'], BIZ['gets']['line'], BIZ['how']['line'], BIZ['how']['more'], BIZ['talk']['line'],
                 *[r['line'] for r in BIZ['gets']['rows']]])
    for head, verb in ((BIZ['gets']['title'], 'Be'), (BIZ['already']['title'], 'Join'), (BIZ['how']['title'], 'Start'),
                       (BIZ['talk']['title'], 'Tell')):
        assert head.startswith(verb) and len(head.split()) <= 4, head
    assert 'It costs you nothing.' in text and 'There is no contract.' in text
