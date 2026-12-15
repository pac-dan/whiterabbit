"""The contact page (Dan, 12 Dec 2026): the three ways to reach us as the giant list, the note form, where we are."""
import re

import pytest

from app.experience.content import EXPERIENCE
from app.models.inquiry import Inquiry
from tests.page_words import check_lines, check_words, main_html, titles, words

PAGE, MEET = EXPERIENCE['contact_page'], EXPERIENCE['meet']


@pytest.fixture
def main(client):
    return main_html(client, '/contact')


def section(main, ident):
    return re.search(r'<section\b[^>]*id="%s"[^>]*>(.*?)</section>' % ident, main, re.S).group(1)


def test_page_uses_the_shared_system(client):
    assert '<div class="alpine-main pg-page pg-contact" id="page-content">' in client.get('/contact').get_data(as_text=True)


def test_headings_in_order(main):
    assert titles(main) == ['Say hello.', 'Leave a note.', 'Find us in Bansko.', EXPERIENCE['finale']['headline']]
    assert re.findall(r'<p class="look-label">([^<]+)</p>', main) == ['Talk to us', 'Write to us', MEET['label'], 'Join in']


def test_the_three_ways_are_the_first_thing_on_the_page(main):
    opening = main[:main.index('id="contact-note"')]
    links = re.findall(r'<a class="pg-row" id="reach-(\w+)" href="([^"]+)"[^>]*><strong>([^<]+)</strong>', opening)
    assert [(l[0], l[2]) for l in links] == [('whatsapp', 'WhatsApp'), ('call', 'Call'), ('email', 'Email')]
    phone = EXPERIENCE['contact']['phone']
    assert links[0][1] == 'https://wa.me/' + phone.lstrip('+') and links[1][1] == 'tel:' + phone
    assert links[2][1].startswith('mailto:') and '@' in links[2][1]
    assert EXPERIENCE['contact']['phone_shown'] in opening


def test_the_form_has_four_labelled_fields_and_matches_what_the_route_accepts(main):
    form = section(main, 'contact-note')
    assert 'id="contact-message-form" action="/contact" method="post"' in form and 'name="csrf_token"' in form
    labels = re.findall(r'<label class="pg-mono" for="(contact-\w+)">([^<]+)</label>', form)
    assert labels == [('contact-name', 'Your name'), ('contact-email', 'Your email'),
                      ('contact-subject', 'What is it about?'), ('contact-message', 'Your message')]
    fields = dict(re.findall(r'<(?:input|textarea) id="contact-\w+" name="(\w+)"([^>]*)>', form))
    assert list(fields) == ['name', 'email', 'subject', 'message'] and all('required' in f for f in fields.values())
    assert 'maxlength="100"' in fields['name'] and 'maxlength="200"' in fields['email']
    assert 'maxlength="200"' in fields['subject'] and 'minlength="10"' in fields['message'] and 'maxlength="3000"' in fields['message']
    assert re.search(r'<button class="exp-button" type="submit">Send your message</button>', form)


def test_the_form_says_only_what_really_happens(main):
    text = words(main)
    for gone in ('email draft', 'Open your email app', 'review and send'):
        assert gone not in text, gone
    assert PAGE['note']['line'].endswith('One of us answers by email.') and PAGE['note']['line'] in text


def test_a_note_is_saved_and_the_rider_is_told(client, app):
    data = {'name': 'A Rider', 'email': 'rider@example.test', 'subject': 'In Bansko in January',
            'message': 'Two of us, there from the 12th to the 19th.'}
    response = client.post('/contact', data=data)
    assert response.status_code == 302 and response.headers['Location'].endswith('/contact')
    with app.app_context():
        saved = Inquiry.query.filter_by(email='rider@example.test').one()
        assert saved.subject == 'In Bansko in January'
    after = client.get('/contact').get_data(as_text=True)
    assert 'Your message is saved with the team. Reference ENQ-%d.' % saved.id in after


def test_a_subject_in_the_address_fills_the_field_safely(client):
    html = client.get('/contact?subject=Price%20%22%3E%3Cscript%3Ebad%3C/script%3E').get_data(as_text=True)
    assert '<script>bad</script>' not in html
    assert 'name="subject" value="Price &#34;&gt;&lt;script&gt;bad&lt;/script&gt;"' in html


def test_where_we_are_names_the_two_places_and_the_map(main):
    find = section(main, 'contact-find')
    assert re.findall(r'<strong>([^<]+)</strong>', find) == ['Tipsy Bar', 'Sky Bansko', 'The mountain']
    assert '<a class="pg-row" href="/map">' in find and EXPERIENCE['coffee']['place'] in find
    follow = re.findall(r'<a href="(https://[^"]+)" target="_blank" rel="noopener noreferrer">(\w+)</a>', find)
    assert [name for _, name in follow] == ['Instagram']   # TikTok and YouTube are off until the new accounts exist


def test_words_follow_the_method_and_sell_nothing(main, client):
    text = words(main)
    check_words(text)
    check_lines([PAGE['line'], PAGE['note']['line'], EXPERIENCE['coffee']['place']])
    for head, verb in ((PAGE['title'], 'Say'), (PAGE['note']['title'], 'Leave'), (PAGE['find']['title'], 'Find')):
        assert head.startswith(verb) and len(head.split()) <= 4, head
    for gone in ('CALL THE TEAM', 'In our element', 'package'):
        assert gone not in text, gone
    head = client.get('/contact').get_data(as_text=True)
    assert 'package' not in re.search(r'<meta name="description" content="([^"]*)"', head).group(1)


def test_no_id_is_used_twice(main):
    ids = re.findall(r'\bid="([^"]+)"', main)
    assert len(ids) == len(set(ids)), sorted(i for i in set(ids) if ids.count(i) > 1)
