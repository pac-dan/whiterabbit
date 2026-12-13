"""The homepage words (Dan, 12 Dec 2026). The method, copied from getslopes.com: a small label,
a headline that is an order or the rider's own sentence, then one or two plain sentences saying
exactly what you get. Nothing about us that a rider would not ask."""
import re
from html import unescape

import pytest

from app.experience.content import EXPERIENCE


@pytest.fixture
def page(client):
    html = unescape(client.get('/').get_data(as_text=True))
    body = html[html.index('id="summit"'):html.index('class="home-wordmark"')]
    body = re.sub(r'<(script|style|svg)\b.*?</\1>', ' ', body, flags=re.S)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', body))


def test_the_line_dan_called_out_is_gone(page):
    for bad in ('No office', 'sales team', 'is the two of us'):
        assert bad.lower() not in page.lower(), bad


def test_the_line_dan_liked_is_kept(page):
    assert 'Most mornings we are at Sky Bansko before the first lift. Come and say hello.' in page


def test_the_rider_with_nobody_to_ride_with_is_spoken_to_first_and_again_by_dan_and_kevin(page):
    assert EXPERIENCE['hero']['subline'] == 'In Bansko with nobody to ride with? Ride with us.'
    assert page.count('nobody to ride with') == 2


def test_no_machine_patterns(page):
    patterns = {
        'a list of things we are not': r'\bNo [a-z]+(?: [a-z]+)?(?:,| and) no\b',
        'not X but Y': r"\b(?:not just|not only|isn't just|is not just|more than just)\b",
        'a question we answer ourselves': r'\b(?:The result|The best part|The catch)\?',
        'a long dash': '[\u2014\u2013]',
        'filler words': r'\b(?:seamless|unlock|elevate|unforgettable|passionate|curated|vibrant|nestled|experience the)\b',
        'an exclamation mark': '!',
    }
    for name, pattern in patterns.items():
        found = re.findall(pattern, page, flags=re.I)
        assert not found, (name, found)


def test_every_section_headline_is_an_order_or_the_riders_sentence():
    e = EXPERIENCE
    heads = [e['hero']['headline'], e['films']['title'], e['mountain']['title'], e['meet']['title'], e['finale']['headline']]
    verbs = ('Join', 'Watch', 'Find', 'Meet', 'Come')
    for head, verb in zip(heads, verbs):
        assert head.startswith(verb) and len(head.split()) <= 5, head


def test_section_lines_are_short_and_plain():
    e = EXPERIENCE
    lines = [e['hero']['subline'], e['films']['subline'], e['mountain']['line'], e['meet']['line'],
             e['finale']['subline'], e['coffee']['status'], *e['note']['lines']]
    for line in lines:
        sentences = [s for s in re.split(r'(?<=[.?])\s+', line) if s]
        assert len(sentences) <= 2, line
        assert all(len(s.split()) <= 20 for s in sentences), line
