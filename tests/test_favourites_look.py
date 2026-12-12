"""The favourites look (Dan, 11 Dec 2026): few words said big, a label over every
headline, proof under the hero, the map as a way in, a note from the owners, a
closing question, and a public homepage that sells nothing."""
import re
from html import unescape
from html.parser import HTMLParser

import pytest

from app import db
from app.experience.content import EXPERIENCE
from app.models.package import Package


class _Page(HTMLParser):
    """Collects the text of headings, and of each element marked data-look-section."""
    VOID = {'img', 'input', 'br', 'hr', 'meta', 'link', 'source', 'path', 'circle', 'polyline'}

    def __init__(self):
        super().__init__()
        self.stack, self.headings, self.sections, self.links = [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'a':
            self.links.append((a.get('href', ''), a.get('class', '')))
        if tag in self.VOID:
            return
        node = {'tag': tag, 'attrs': a, 'text': []}
        if 'data-look-section' in a:
            node['section'] = {'id': a.get('id'), 'label': None, 'heading': None, 'lines': []}
            self.sections.append(node['section'])
        self.stack.append(node)

    def handle_endtag(self, tag):
        # A self-closed <path/> or a stray end tag must not unwind the open elements.
        if tag in self.VOID or not any(n['tag'] == tag for n in self.stack):
            return
        while self.stack:
            node = self.stack.pop()
            if node['tag'] != tag:
                continue
            text = re.sub(r'\s+', ' ', ''.join(node['text'])).strip()
            section = next((n['section'] for n in reversed(self.stack) if 'section' in n), None)
            classes = node['attrs'].get('class', '').split()
            if tag in ('h1', 'h2'):
                self.headings.append((node['attrs'].get('id'), text))
                if section and section['heading'] is None:
                    section['heading'] = text
            if section and 'look-label' in classes:
                section['label'] = text
            if section and tag == 'p' and {'coffee-line', 'look-line', 'exp-subline'} & set(classes):
                section['lines'].append(text)
            if section and tag == 'p' and section['id'] in ('locals', 'note') and not classes:
                section['lines'].append(text)
            if section and tag == 'p' and section['id'] == 'ring' and not classes and len(self.stack) >= 1                     and 'flow-section-head' in self.stack[-1]['attrs'].get('class', ''):
                section['lines'].append(text)
            if self.stack:
                self.stack[-1]['text'].append(' ' + text + ' ')
            break

    def handle_data(self, data):
        if self.stack and self.stack[-1]['tag'] not in ('script', 'style'):
            self.stack[-1]['text'].append(data)


@pytest.fixture
def home(client, app):
    """The homepage with three packages for sale in the database: the worst case for 'sells nothing'."""
    for i, (name, price) in enumerate([('Half day film', 149), ('Full day film', 249), ('Group day film', 399)]):
        db.session.add(Package(name=name, description='Check data.', price=price, duration=3,
                               features='Follow-cam, Edited film', is_active=True, display_order=i))
    db.session.commit()
    response = client.get('/')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    page = _Page()
    page.feed(html)
    visible = unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style)\b.*?</\1>', ' ', html)))
    return {'html': html, 'page': page, 'visible': re.sub(r'\s+', ' ', visible)}


def test_sells_nothing_on_the_homepage(home):
    visible = home['visible']
    for banned in ('See packages', 'Book a film day', 'Half day film', 'Full day film', 'Group day film',
                   'Price on request', 'Three ways to get a film'):
        assert banned not in visible, banned
    assert not re.search(r'€\s?\d', visible), 'a price is on the homepage'
    assert 'id="sessions"' not in home['html']
    assert 'stop-packages' not in home['html']


def test_sells_nothing_in_the_nav_or_footer(home):
    packages = [href for href, _ in home['page'].links if href.rstrip('/').endswith('/packages') or '/packages/' in href]
    assert packages == [], packages


def test_headings_are_six_words_or_fewer(home):
    headings = [text for _, text in home['page'].headings if text]
    assert len(headings) >= 10
    for text in headings:
        assert len(text.split()) <= 6, text


def test_closing_heading_is_the_invitation(home):
    # Dan, 12 Dec 2026: the page ends on the way in, not on a question about coffee.
    closing = dict(home['page'].headings)['finale-title']
    assert closing == EXPERIENCE['finale']['headline'] and 'coffee' not in closing.lower(), closing


def test_proof_row_has_four_facts_and_the_coordinates(home):
    html = home['html']
    block = html[html.index('id="look-proof"'):html.index('id="ring"')]
    facts = re.findall(r'<li><strong>([^<]+)</strong><span>([^<]+)</span></li>', block)
    assert len(facts) == 4, facts
    assert all(big.strip() and small.strip() for big, small in facts)
    # The coordinates are the small label over the hero headline.
    hero = html[html.index('id="summit"'):html.index('id="journey"')]
    assert re.search(r'41\S* 50\S* N, 23\S* 29\S* E', unescape(hero)), hero
    # The facts have their own band, straight after the film and before the films.
    assert html.index('id="journey"') < html.index('id="look-proof"') < html.index('id="ring"')


def test_section_pattern_label_headline_two_sentences(home):
    sections = {s['id']: s for s in home['page'].sections}
    assert list(sections) == ['ring', 'mountain', 'locals', 'note', 'bansko']
    for name, section in sections.items():
        assert section['label'], f'{name} has no label'
        assert section['heading'], f'{name} has no headline'
        assert section['lines'], f'{name} has no line of text'
        sentences = [s for s in re.split(r'(?<=[.?!])\s+', ' '.join(section['lines'])) if s.strip()]
        limit = 4 if name == 'note' else 2
        assert len(sentences) <= limit, (name, sentences)


def test_note_from_the_two_of_us_is_signed(home):
    html = home['html']
    note = html[html.index('id="note"'):html.index('id="bansko"')]
    text = unescape(re.sub(r'<[^>]+>', ' ', note))
    assert 'From the two of us.' in text
    assert re.search(r'class="look-signed">\s*Dan and Kevin\s*<', note)
    assert 'Dan and Kevin' in text and 'Sky Bansko' in text


def test_map_section_links_to_the_map_then_businesses_follow(home):
    html = home['html']
    start, locals_at = html.index('id="mountain"'), html.index('id="locals"')
    assert html.index('id="ring"') < start < locals_at < html.index('id="note"')
    mountain = html[start:locals_at]
    assert mountain.count('href="/map"') == 2, 'the button and the picture both open the map'
    assert 'bansko-map.webp' in mountain
    assert 'For Bansko businesses' in html[locals_at:html.index('id="note"')]


def test_map_page_still_opens(client):
    assert client.get('/map').status_code == 200


def test_showcase_has_no_loader_snow_or_note(client):
    html = client.get('/showcase').get_data(as_text=True)
    for part in ('look-loader', 'look-snow-toggle', 'id="note"', 'id="mountain"', 'look.js'):
        assert part not in html, part
