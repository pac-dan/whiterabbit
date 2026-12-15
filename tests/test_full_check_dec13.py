"""Faults found by the full site check of 13 Dec 2026, each pinned so it stays fixed."""
import re
from unittest.mock import patch

from app.models.newsletter import Newsletter


def test_news_sign_up_returns_the_visitor_to_their_own_page(client):
    """It used to throw everyone to the top of the homepage, where the thank-you note was easy to miss."""
    with patch('app.services.email_service.EmailService.send_email', return_value=True):
        response = client.post('/newsletter/subscribe', data={'email': 'rider@example.test'},
                               headers={'Referer': 'http://localhost/about?x=1'})
    assert response.status_code == 302 and response.location == '/about'
    assert Newsletter.query.count() == 1


def test_news_sign_up_never_sends_the_visitor_to_another_site(client):
    for referer in ('https://evil.example/about', 'http://localhost//evil.example', ''):
        with patch('app.services.email_service.EmailService.send_email', return_value=True):
            response = client.post('/newsletter/subscribe', data={'email': 'rider@example.test'},
                                   headers={'Referer': referer} if referer else {})
        assert response.location == '/', referer


def test_welcome_email_links_to_this_site_and_does_not_ask_for_payment(client):
    with patch('app.services.email_service.EmailService.send_email', return_value=True) as send:
        client.post('/newsletter/subscribe', data={'email': 'rider@example.test'})
    assert 'vercel.app' not in send.call_args.kwargs['base_url']
    with open('app/templates/emails/onboarding_welcome.html', encoding='utf-8') as handle:
        assert 'pay securely' not in handle.read()


def test_error_words_on_the_feedback_form_can_be_read_on_the_dark_page(client):
    html = client.post('/feedback', data={'rating': '', 'text': ''}).get_data(as_text=True)
    alerts = re.findall(r'<p class="ap-form-note" role="alert" style="color:(#[0-9a-fA-F]{6})"', html)
    assert alerts and '#B91C1C' not in alerts, alerts


def test_the_not_found_page_has_no_coffee_line_and_no_broken_glyph(client):
    html = client.get('/no-such-page').get_data(as_text=True)
    assert 'coffee' not in html.lower() and 'Back home ?' not in html and '>Back home</a>' in html


def test_social_links_on_the_contact_page_open_in_a_new_tab(client):
    html = client.get('/contact').get_data(as_text=True)
    follow = re.search(r'<p class="pg-follow[^"]*">(.*?)</p>', html, re.S).group(1)
    links = re.findall(r'<a [^>]*>', follow)
    assert len(links) >= 1 and all('target="_blank"' in a and 'noopener' in a for a in links), links


def test_the_map_is_in_the_sitemap(client):
    assert re.search(r'<loc>[^<]*/map</loc>', client.get('/sitemap.xml').get_data(as_text=True))


def test_the_more_tips_block_is_not_squashed_by_the_site_wide_nav_rule():
    """style.css gives every <nav> a fixed height; the tips list is a <nav>, so its links sat on the next block."""
    with open('app/static/css/pages.css', encoding='utf-8') as handle:
        assert 'body.alpine-page .tips-article .tips-more{height:auto}' in handle.read()


def test_the_top_bar_has_a_rule_for_small_phones():
    """At 360px (most Android phones) the menu button hung off the right edge."""
    with open('app/static/css/public.css', encoding='utf-8') as handle:
        css = handle.read()
    assert '@media(max-width:380px){.exp-nav{' in css and '@media(max-width:340px){' in css


def test_the_homepage_styles_the_note_a_form_leaves():
    """On the homepage "Thanks for subscribing" had a clear background and pale words under the top bar."""
    with open('app/static/css/public.css', encoding='utf-8') as handle:
        css = handle.read()
    assert '.experience-page:not(.alpine-page) #flash-messages>div{' in css and 'background:#23122f' in css
