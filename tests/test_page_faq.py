"""The FAQ page (Dan, 12 Dec 2026): the crew's questions first, one big title per group, every question a
large row. The answers are the entries in app/utils/faq.py word for word."""
import re

import pytest

from app.experience.content import EXPERIENCE
from app.utils.faq import FAQ_ENTRIES
from tests.page_words import check_lines, check_words, main_html, titles, words

WORDS = EXPERIENCE['faq_page']


@pytest.fixture
def main(client):
    return main_html(client, '/faq')


def group(main, key):
    return re.search(r'<section\b[^>]*id="faq-%s"[^>]*>(.*?)</section>' % key, main, re.S).group(1)


def test_page_uses_the_shared_system(client):
    assert '<div class="alpine-main pg-page pg-faq" id="page-content">' in client.get('/faq').get_data(as_text=True)


def test_headings_in_order_are_orders(main):
    assert titles(main) == ['Ask us anything.', 'Ride with us.', 'Get filmed.', 'Pay or move a day.',
                            WORDS['empty_title'], EXPERIENCE['finale']['headline']]
    assert re.findall(r'<p class="look-label">([^<]+)</p>', main) == [
        'Before you come', 'The crew', 'Film days', 'Money and dates', 'Not here?', 'Join in']


def test_the_crews_questions_come_first_and_every_entry_is_in_its_group(main):
    for key, count in (('crew', 6), ('film', 10), ('money', 3)):
        asked = re.findall(r'<details data-faq[^>]*><summary>(.*?)</summary>', group(main, key), re.S)
        assert asked == [e['question'] for e in FAQ_ENTRIES if e['group'] == key] and len(asked) == count
    assert main.index('id="faq-crew"') < main.index('id="faq-film"') < main.index('id="faq-money"')
    assert [e['group'] for e in FAQ_ENTRIES] == ['crew'] * 6 + ['film'] * 10 + ['money'] * 3


def test_a_rider_on_their_own_gets_a_straight_answer(main):
    crew = words(group(main, 'crew'))
    assert 'I am in Bansko on my own. Can I come? Yes. That is who the crew is for.' in crew
    assert 'Where do you meet? Mostly at Tipsy Bar and Sky Bansko.' in crew
    assert 'tap Crew pings' in crew and 'for 30 minutes' in crew
    assert 'Yes, and it is free.' in crew


def test_new_answers_say_only_what_the_rest_of_the_site_says():
    by = {e['question']: e['answer'] for e in FAQ_ENTRIES}
    assert by['Where do you meet?'] == EXPERIENCE['meet']['line']
    assert EXPERIENCE['coffee']['status'].split('Leave your name and ')[1] in by['I am in Bansko on my own. Can I come?']
    check_lines([by[q] for q in ('I am in Bansko on my own. Can I come?', 'Where do you meet?',
                                 'How do I find the crew on the mountain?')], most=3)


def test_search_and_its_parts_are_still_there_for_the_script(main):
    for ident in ('faq-search', 'faq-results', 'faq-empty'):
        assert main.count(f'id="{ident}"') == 1
    assert '<div class="ap-empty" id="faq-empty" hidden>' in main
    assert main.count('<details data-faq') == len(FAQ_ENTRIES) == 19


def test_the_frame_words_follow_the_method(main):
    # The film-day and money answers name the checkout on purpose (GAPS.md), so only the frame and the crew group are checked for selling.
    frame = main[:main.index('id="faq-film"')] + main[main.index('class="pg-sec pg-faq-more"'):]
    frame = re.sub(r'<details[^>]*id="tour-question".*?</details>', ' ', frame, flags=re.S)
    check_words(words(frame))
    check_words(words(main), selling=False)
    check_lines([WORDS['line'], WORDS['more_line'], WORDS['empty_line']])
