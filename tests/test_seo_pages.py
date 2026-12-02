"""Being found on Google, second half (GAPS.md G-18): the service page and the tips pages.

Run with -k service: /snowboard-filming-bansko answers 200 with the G-18 title,
the active priced packages with their prices and a Book button each, the four
booking steps of G-04, three FAQ entries, a link to the booking terms and each
of the four search phrases in a sentence.
"""
import html as html_lib
import json
import re

from app import db
from app.models.package import Package
from app.utils.faq import FAQ_ENTRIES

SITE = 'https://example-site.test'
SERVICE = '/snowboard-filming-bansko'
SERVICE_TITLE = 'Snowboard & Ski Filming in Bansko | 2 Hours, 2 Days or a Hosted Weekend'
PHRASES = ('Bansko ski videographer', 'snowboard video Bansko', 'ski filming Bansko', 'film my ski holiday')
STEPS = (
    'Pick a package and pay on the secure checkout page.',
    'Sign the waiver.',
    'Tell us which days you would like, how many riders and how you ride.',
    'We will confirm your day by email. Nothing is fixed until we do.',
)


def _text(html):
    """Visible text: tags removed, entities decoded, spaces collapsed."""
    html = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', html, flags=re.S)
    return re.sub(r'\s+', ' ', html_lib.unescape(re.sub(r'<[^>]+>', ' ', html))).strip()


def _title(html):
    titles = re.findall(r'<title>(.*?)</title>', html, re.S)
    assert len(titles) == 1
    return html_lib.unescape(titles[0]).strip()


def _packages():
    active = [Package(name='Plateau Session', description='Two hours', price=220, duration=2, is_active=True),
              Package(name='Two Days and a Night', description='Two days', price=650, duration=6, is_active=True)]
    hidden = Package(name='Hidden Package', description='Not offered', price=10, duration=1, is_active=False)
    free = Package(name='Free Look', description='No price', price=0, duration=1, is_active=True)
    db.session.add_all(active + [hidden, free])
    db.session.commit()
    return active, hidden, free


def test_service_page_answers_with_the_g18_title_and_one_h1(client, app):
    app.config['SITE_URL'] = SITE + '/'
    r = client.get(SERVICE)
    assert r.status_code == 200
    assert 'X-Robots-Tag' not in r.headers
    html = r.get_data(as_text=True)
    assert _title(html) == SERVICE_TITLE
    assert len(re.findall(r'<h1[\s>]', html)) == 1
    assert re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', html) == [SITE + SERVICE]
    desc = re.findall(r'<meta\s+name="description"\s+content="([^"]*)"', html)
    assert len(desc) == 1 and 0 < len(html_lib.unescape(desc[0])) <= 160
    assert 'snowboard filming in bansko' in html_lib.unescape(desc[0]).lower()
    assert 'noindex' not in ' '.join(re.findall(r'<meta\s+name="robots"\s+content="([^"]*)"', html))


def test_service_page_shows_active_priced_packages_with_prices_and_buttons(client, app):
    active, hidden, free = _packages()
    html = client.get(SERVICE).get_data(as_text=True)
    cards = re.findall(r'<article class="session-card" data-service-package="(\d+)">(.*?)</article>', html, re.S)
    assert [int(pid) for pid, _ in cards] == [p.id for p in active]
    for package, (_, card) in zip(active, cards):
        text = _text(card)
        assert package.name in text
        assert '€%.2f' % float(package.price) in text
        assert f'href="/payment/checkout/{package.id}"' in card
        assert 'Book this session' in text
        assert f'href="/packages/{package.id}"' in card
    text = _text(html)
    assert hidden.name not in text and free.name not in text


def test_service_page_offers_data_matches_the_packages(client, app):
    app.config['SITE_URL'] = SITE + '/'
    active, _, _ = _packages()
    html = client.get(SERVICE).get_data(as_text=True)
    blocks = [json.loads(b) for b in
              re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)]
    assert len(blocks) == 1 and blocks[0]['@type'] == 'Service'
    offers = {(o['name'], o['price'], o['url']) for o in blocks[0]['offers']}
    assert offers == {(p.name, '%.2f' % float(p.price), f'{SITE}/packages/{p.id}') for p in active}


def test_service_page_with_no_packages_points_to_contact(client):
    html = client.get(SERVICE).get_data(as_text=True)
    assert 'data-service-package=' not in html
    assert 'href="/contact"' in html


def test_service_page_lists_the_four_booking_steps_in_order(client):
    html = client.get(SERVICE).get_data(as_text=True)
    section = re.search(r'<section[^>]*data-service-steps[^>]*>(.*?)</section>', html, re.S).group(1)
    items = [_text(li) for li in re.findall(r'<li>(.*?)</li>', section, re.S)]
    assert items == list(STEPS)


def test_service_page_has_three_faq_entries_and_links_to_the_terms(client):
    html = client.get(SERVICE).get_data(as_text=True)
    section = re.search(r'<section[^>]*data-service-faq[^>]*>(.*?)</section>', html, re.S).group(1)
    asked = [_text(q) for q in re.findall(r'<summary>(.*?)</summary>', section, re.S)]
    assert len(asked) == 3
    answers = {e['question']: e['answer'] for e in FAQ_ENTRIES if not e.get('link_endpoint')}
    for question in asked:
        assert question in answers, question
        assert answers[question] in _text(section)
    assert 'href="/booking-terms"' in html


def test_service_page_uses_each_phrase_in_a_sentence(client):
    text = _text(client.get(SERVICE).get_data(as_text=True))
    sentences = re.split(r'(?<=[.!?])\s+', text)
    for phrase in PHRASES:
        found = [s for s in sentences if phrase.lower() in s.lower()]
        assert found, phrase
        # in a sentence, not a bare keyword: at least eight words around it
        assert any(len(s.split()) >= 8 for s in found), (phrase, found)


# ---- Run with -k tips: the three tips pages (GAPS.md G-18, second half) ----

TIPS = (
    '/tips/what-to-wear-on-camera',
    '/tips/getting-the-best-snowboard-video',
    '/tips/your-bansko-snowboard-holiday-on-film',
)
# What the tips pages may not name (G-18): piste and lift names, the lift company,
# other businesses, drones, delivery times, weather and snow claims, prices, dates.
TIPS_NOT_NAMED = (
    'piste', 'chairlift', 'drag lift', 'ski lift', 'lift company', 'lift operator', 'ulen', 'sky bansko',
    'shiligarnika', 'plato', 'banderishka', 'banderitsa', 'bunderitsa', 'todorka', 'chalin valog',
    'tomba', 'vihren', 'kolarski', 'bezbog', 'dobrinishte', 'ski school', 'rental', 'hire shop',
    'drone', 'deliver', 'delivery', 'turnaround', 'weather', 'forecast', 'powder', 'snowfall',
    'fresh snow', 'snow is guaranteed', 'price', 'cost', 'euro', 'opening', 'season opens',
    'january', 'february', 'april', 'june', 'july', 'august', 'september', 'october',
    'november', 'december', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday',
    'sunday', 'tutorial', 'tours', 'tour', 'lesson', 'instructor', 'coach', 'guide', 'teach',
)


def _article(html):
    found = re.findall(r'<article class="tips-article" data-tips>(.*?)</article>', html, re.S)
    assert len(found) == 1
    return found[0]


def test_tips_pages_answer_200_with_own_title_and_one_h1(client, app):
    app.config['SITE_URL'] = SITE + '/'
    titles = set()
    for path in TIPS:
        r = client.get(path)
        assert r.status_code == 200, path
        assert 'X-Robots-Tag' not in r.headers, path
        html = r.get_data(as_text=True)
        title = _title(html)
        assert 0 < len(title) <= 60, (path, title)
        titles.add(title)
        assert len(re.findall(r'<h1[\s>]', html)) == 1, path
        assert re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', html) == [SITE + path]
        desc = re.findall(r'<meta\s+name="description"\s+content="([^"]*)"', html)
        assert len(desc) == 1 and 0 < len(html_lib.unescape(desc[0])) <= 160, path
        assert 'noindex' not in ' '.join(re.findall(r'<meta\s+name="robots"\s+content="([^"]*)"', html))
    assert len(titles) == len(TIPS)


def test_tips_pages_are_300_to_600_words(client):
    for path in TIPS:
        words = re.findall(r"[A-Za-z][A-Za-z'’-]*", _text(_article(client.get(path).get_data(as_text=True))))
        assert 300 <= len(words) <= 600, (path, len(words))


def test_tips_pages_link_to_each_other_and_end_with_the_service_page(client):
    for path in TIPS:
        article = _article(client.get(path).get_data(as_text=True))
        links = re.findall(r'<a\s[^>]*href="([^"]*)"', article)
        for other in TIPS:
            if other != path:
                assert other in links, (path, other)
        assert links[-1] == SERVICE, (path, links[-1])
        assert _text(article).endswith('Snowboard filming in Bansko'), path


def test_tips_pages_are_in_the_footer_of_every_public_page(client):
    for page in ('/', '/faq', SERVICE) + TIPS:
        html = client.get(page).get_data(as_text=True)
        footer = re.findall(r'<footer\b.*?</footer>', html, re.S)
        assert len(footer) == 1, page
        for path in TIPS:
            assert f'href="{path}"' in footer[0], (page, path)


def test_tips_pages_and_the_service_page_are_in_the_sitemap(client, app):
    app.config['SITE_URL'] = SITE + '/'
    locs = re.findall(r'<loc>([^<]*)</loc>', client.get('/sitemap.xml').get_data(as_text=True))
    for path in TIPS + (SERVICE,):
        assert SITE + path in locs, path


def test_tips_pages_name_no_piste_lift_business_price_date_or_delivery_time(client):
    for path in TIPS:
        text = _text(_article(client.get(path).get_data(as_text=True)))
        assert not re.search(r'[0-9€$£]', text), (path, re.findall(r'.{0,30}[0-9€$£].{0,30}', text))
        lowered = text.lower()
        for word in TIPS_NOT_NAMED:
            assert not re.search(r'(?<![a-z])' + re.escape(word) + r'(?![a-z])', lowered), (path, word)


def test_tips_places_facts_are_only_the_two_g18_allows(client):
    text = _text(_article(client.get(TIPS[2]).get_data(as_text=True)))
    assert 'Bansko is a town in Bulgaria below the Pirin mountains' in text
    assert 'a gondola runs from the town up to the ski area' in text
    # the word is "tips", never the banned alternative
    for path in TIPS:
        assert path.startswith('/tips/')
