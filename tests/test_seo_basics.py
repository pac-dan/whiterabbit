"""Being found on Google, first half (GAPS.md G-18).

Run with -k pages: every indexable public page has its own title (at most 60
characters), its own description (at most 160), a canonical address built from
SITE_URL (the request's own address when unset), link-preview tags and exactly
one h1.
"""
import html as html_lib
import re

import pytest

from app import db
from app.models.package import Package

SITE = 'https://example-site.test'


def _public_paths(package_id, video_id):
    return [
        '/', '/packages', f'/packages/{package_id}', '/gallery', f'/gallery/{video_id}',
        '/testimonials', '/about', '/contact', '/faq', '/is-this-a-snowboard-tour',
        '/booking-terms', '/privacy', '/partners', '/tips/what-to-wear-on-camera',
        '/tips/getting-the-best-snowboard-video', '/tips/your-bansko-snowboard-holiday-on-film',
    ]


# Indexable, but its title is G-18's word for word and over 60 characters (my call, B40),
# so it is checked in tests/test_seo_pages.py and only added here for the sitemap.
SERVICE_PATH = '/snowboard-filming-bansko'


def _meta(html, attr, name):
    found = re.findall(r'<meta\s+%s="%s"\s+content="([^"]*)"' % (attr, re.escape(name)), html)
    return [html_lib.unescape(v).strip() for v in found]


def _title(html):
    titles = re.findall(r'<title>(.*?)</title>', html, re.S)
    assert len(titles) == 1
    return html_lib.unescape(titles[0]).strip()


def _canonical(html):
    return re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', html)


@pytest.fixture
def seo_site(app, sample_package, sample_video, sample_testimonial):
    # one film and one story: both pages are kept out of search while empty (13 Dec 2026)
    app.config['SITE_URL'] = SITE + '/'
    return _public_paths(sample_package.id, sample_video.id)


def test_pages_each_have_own_title_description_canonical_preview_and_one_h1(client, seo_site):
    titles, descriptions = {}, {}
    for path in seo_site:
        r = client.get(path + '?utm_source=test')
        assert r.status_code == 200, path
        html = r.get_data(as_text=True)

        title = _title(html)
        assert 0 < len(title) <= 60, (path, title, len(title))
        descs = _meta(html, 'name', 'description')
        assert len(descs) == 1, path
        assert 0 < len(descs[0]) <= 160, (path, descs[0], len(descs[0]))
        titles[path], descriptions[path] = title, descs[0]

        assert _canonical(html) == [SITE + path], path
        assert _meta(html, 'property', 'og:url') == [SITE + path], path
        assert _meta(html, 'property', 'og:title') == [title], path
        assert _meta(html, 'property', 'og:description') == [descs[0]], path
        image = _meta(html, 'property', 'og:image')
        assert len(image) == 1 and image[0].startswith('http'), path
        assert client.get('/' + image[0].split('/', 3)[3]).status_code == 200, path
        assert _meta(html, 'name', 'twitter:card') == ['summary_large_image'], path
        assert _meta(html, 'name', 'twitter:title') == [title], path
        assert _meta(html, 'name', 'twitter:description') == [descs[0]], path
        assert _meta(html, 'name', 'twitter:image') == image, path

        assert 'noindex' not in ' '.join(_meta(html, 'name', 'robots')), path
        assert len(re.findall(r'<h1[\s>]', html)) == 1, path

    assert len(set(titles.values())) == len(titles), titles
    assert len(set(descriptions.values())) == len(descriptions), descriptions


def test_pages_homepage_and_packages_title_name_the_place_and_service(client, seo_site):
    title = _title(client.get('/packages').get_data(as_text=True))
    assert 'snowboard filming in bansko' in title.lower(), title
    # The homepage sells the crew (coffee, riding, films, music), not filming alone.
    home = _title(client.get('/').get_data(as_text=True)).lower()
    assert 'bansko' in home and 'snowboard' in home and 'crew' in home, home


def test_pages_canonical_falls_back_to_the_request_address(client, app):
    app.config['SITE_URL'] = ''
    html = client.get('/faq?x=1', base_url='http://local.test').get_data(as_text=True)
    assert _canonical(html) == ['http://local.test/faq']


def test_pages_long_package_name_and_text_are_cut_to_the_limits(client, app):
    package = Package(name='A very long package name ' * 4, description='word ' * 80,
                      price=220, duration=2, is_active=True)
    db.session.add(package)
    db.session.commit()
    html = client.get(f'/packages/{package.id}').get_data(as_text=True)
    assert 0 < len(_title(html)) <= 60
    desc = _meta(html, 'name', 'description')
    assert len(desc) == 1 and 0 < len(desc[0]) <= 160


# ---- Run with -k private: noindex on private pages, robots.txt and the sitemap (G-18) ----

from unittest.mock import patch  # noqa: E402

from app.services.checkout_service import access_token  # noqa: E402
from tests.test_functional_admin import login  # noqa: E402
from tests.test_functional_commerce import payload, start  # noqa: E402

NOINDEX = 'noindex, nofollow'


def _private(response, path):
    assert response.headers.get('X-Robots-Tag') == NOINDEX, (path, response.status_code)
    if response.status_code == 200 and response.mimetype == 'text/html':
        html = response.get_data(as_text=True)
        assert _meta(html, 'name', 'robots') == [NOINDEX], path


def test_private_payment_steps_carry_noindex(client, app, sample_package):
    pid = sample_package.id
    order, _ = start(client, app, sample_package)
    with patch('stripe.checkout.Session.retrieve', return_value=payload(order)):
        _private(client.get(f'/payment/success/{pid}?session_id=cs_test_order'), 'success')
    waiver = client.get(f'/payment/waiver/{pid}')
    assert waiver.status_code == 200
    _private(waiver, 'waiver')
    client.post(f'/payment/waiver/{pid}', data={'legal_name_typed': 'Test Rider',
                                                'email': 'rider@example.test', 'agree_to_terms': 'on'})
    token = access_token(order)
    for path in [f'/payment/book-time/{pid}?token={token}', f'/payment/complete/{pid}?token={token}']:
        r = client.get(path)
        assert r.status_code == 200, path
        _private(r, path)
    for path in [f'/payment/checkout/{pid}', '/payment/cancelled', '/payment/complete/999?token=x']:
        _private(client.get(path), path)


def test_private_admin_login_showcase_and_sticker_carry_noindex(client, app, admin_user):
    for path in ['/auth/login', '/auth/forgot-password', '/auth/register', '/auth/reset-password/bad',
                 '/showcase', '/s/', '/s/abc']:
        _private(client.get(path), path)
    for path in ['/showcase', '/auth/login']:
        assert client.get(path).status_code == 200, path
    _private(client.get('/admin/'), 'admin before login')
    login(client, admin_user)
    for path in ['/admin/', '/admin/bookings', '/admin/packages', '/admin/readiness']:
        r = client.get(path)
        assert r.status_code == 200, path
        _private(r, path)


def test_private_error_pages_carry_noindex(client, app):
    def boom():
        raise RuntimeError('test')
    app.add_url_rule('/boom-for-test', 'boom_for_test', boom)
    app.config['PROPAGATE_EXCEPTIONS'] = False
    for path, code in [('/no-such-page', 404), ('/gallery/99999', 404), ('/boom-for-test', 500)]:
        r = client.get(path)
        assert r.status_code == code, path
        _private(r, path)
        assert _meta(r.get_data(as_text=True), 'name', 'robots') == [NOINDEX], path


def test_private_public_pages_carry_no_noindex_header(client, seo_site):
    for path in seo_site:
        r = client.get(path)
        assert r.status_code == 200 and 'X-Robots-Tag' not in r.headers, path


def test_private_robots_txt_matches_g18(client, app):
    app.config['SITE_URL'] = SITE + '/'
    r = client.get('/robots.txt')
    assert r.status_code == 200 and r.mimetype == 'text/plain'
    lines = [line.strip() for line in r.get_data(as_text=True).splitlines() if line.strip()]
    assert lines[:2] == ['User-agent: *', 'Allow: /']
    assert [line for line in lines if line.startswith('Disallow:')] == [
        'Disallow: /admin', 'Disallow: /auth', 'Disallow: /payment', 'Disallow: /s/', 'Disallow: /api']
    assert lines[-1] == f'Sitemap: {SITE}/sitemap.xml'
    assert len(lines) == 8


def test_private_sitemap_lists_every_indexable_page_and_nothing_else(client, app, seo_site):
    from app import db as _db
    from app.models.package import Package as _Package
    hidden = _Package(name='Hidden', description='Not offered', price=10, duration=1, is_active=False)
    _db.session.add(hidden)
    _db.session.commit()
    r = client.get('/sitemap.xml')
    assert r.status_code == 200 and r.mimetype == 'application/xml'
    locs = re.findall(r'<loc>([^<]*)</loc>', r.get_data(as_text=True))
    assert len(locs) == len(set(locs))
    assert set(locs) == {SITE + path for path in seo_site + [SERVICE_PATH, '/map']}  # the map is a menu page (13 Dec 2026)
    assert f'{SITE}/packages/{hidden.id}' not in locs


def test_private_sitemap_dates_only_where_a_real_change_date_exists(client, app, seo_site):
    """A fixed page carries no date; a package carries the day it last changed."""
    from datetime import datetime
    from app import db as _db
    from app.models.package import Package as _Package
    package = _Package.query.filter_by(is_active=True).first()
    package.updated_at = datetime(2026, 3, 3, 12, 0, 0)
    _db.session.commit()
    body = client.get('/sitemap.xml').get_data(as_text=True)
    entries = dict(re.findall(r'<url>\s*<loc>([^<]*)</loc>(.*?)</url>', body, re.S))
    assert '<lastmod>' not in entries[SITE + '/about']
    assert '<lastmod>' not in entries[SITE + '/']
    assert '<lastmod>2026-03-03</lastmod>' in entries[f'{SITE}/packages/{package.id}']


# ---- Run with -k data: the JSON-LD blocks (G-18), real values only ----

import json  # noqa: E402

from app.utils.faq import FAQ_ENTRIES  # noqa: E402
from app.utils.seo import faq_data_entries  # noqa: E402

INVENTED_KEYS = {'telephone', 'streetAddress', 'aggregateRating', 'review', 'geo', 'openingHours',
                 'priceRange', 'postalCode', 'email'}


def _ld_blocks(html):
    blocks = re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    return [json.loads(b) for b in blocks]


def _keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


def _no_invented_values(block):
    assert not INVENTED_KEYS & set(_keys(block)), block
    text = json.dumps(block)
    assert '{{' not in text and '{%' not in text and 'None' not in text, text


def test_data_homepage_names_the_business_and_bansko(client, app, sample_package):
    app.config['SITE_URL'] = SITE + '/'
    blocks = _ld_blocks(client.get('/').get_data(as_text=True))
    assert [b['@type'] for b in blocks] == ['WebSite', 'LocalBusiness']  # the site block joined on 13 Dec 2026
    for block in blocks:
        _no_invented_values(block)
    business = blocks[1]
    _no_invented_values(business)
    assert business['@context'] == 'https://schema.org'
    assert business['@type'] == 'LocalBusiness'
    assert business['name'] == 'Momentum Crew'
    assert business['url'] == SITE + '/'
    assert business['areaServed']['name'] == 'Bansko, Bulgaria'
    assert business['areaServed']['address'] == {
        '@type': 'PostalAddress', 'addressLocality': 'Bansko', 'addressCountry': 'BG'}
    for link in business.get('sameAs', []):
        assert link.startswith('https://'), link


def test_data_packages_offers_match_the_active_priced_packages(client, app, sample_package):
    app.config['SITE_URL'] = SITE + '/'
    second = Package(name='Hosted Weekend', description='Two days', price=880, duration=16, is_active=True)
    hidden = Package(name='Hidden', description='Not offered', price=10, duration=1, is_active=False)
    free = Package(name='Free look', description='No price', price=0, duration=1, is_active=True)
    db.session.add_all([second, hidden, free])
    db.session.commit()

    blocks = _ld_blocks(client.get('/packages').get_data(as_text=True))
    assert len(blocks) == 1
    service = blocks[0]
    _no_invented_values(service)
    assert service['@type'] == 'Service'
    assert service['areaServed']['name'] == 'Bansko, Bulgaria'
    assert service['provider']['url'] == SITE + '/'

    expected = {(p.name, '%.2f' % float(p.price), f'{SITE}/packages/{p.id}')
                for p in Package.query.filter_by(is_active=True).all() if float(p.price) > 0}
    offers = {(o['name'], o['price'], o['url']) for o in service['offers']}
    assert offers == expected
    assert len(service['offers']) == len(expected) == 2
    for offer in service['offers']:
        assert offer['@type'] == 'Offer' and offer['priceCurrency'] == 'EUR'
    names = [o['name'] for o in service['offers']]
    assert 'Hidden' not in names and 'Free look' not in names


def test_data_packages_with_none_active_has_no_offers(client, app):
    blocks = _ld_blocks(client.get('/packages').get_data(as_text=True))
    assert len(blocks) == 1 and blocks[0]['offers'] == []


def test_data_faq_entries_match_the_page_word_for_word(client):
    html = client.get('/faq').get_data(as_text=True)
    blocks = _ld_blocks(html)
    assert len(blocks) == 1
    faq = blocks[0]
    _no_invented_values(faq)
    assert faq['@type'] == 'FAQPage'
    shown = [html_lib.unescape(q).strip() for q in re.findall(r'<details data-faq[^>]*><summary>(.*?)</summary>', html, re.S)]
    assert shown == [e['question'] for e in FAQ_ENTRIES]
    in_data = faq_data_entries(FAQ_ENTRIES)
    # Every entry except the one that links to the tour question page (G-13 wording).
    assert [e['question'] for e in FAQ_ENTRIES if e not in in_data] == ['Is this a Bansko snowboard tour?']
    asked = [entry['name'] for entry in faq['mainEntity']]
    assert asked == [e['question'] for e in in_data] and len(asked) == len(shown) - 1
    assert not re.search(r'(?<![A-Za-z])tours?(?![A-Za-z])', json.dumps(faq), re.I)
    for entry, source in zip(faq['mainEntity'], in_data):
        assert entry['@type'] == 'Question'
        assert entry['acceptedAnswer'] == {'@type': 'Answer', 'text': source['answer']}
        assert html_lib.escape(source['answer'], quote=False) in html.replace('&#34;', '"').replace('&#39;', "'")


def test_data_json_ld_cannot_be_broken_by_package_text(client, app):
    package = Package(name='</script><b>x</b> "quoted"', description='d', price=50, duration=1, is_active=True)
    db.session.add(package)
    db.session.commit()
    html = client.get('/packages').get_data(as_text=True)
    offers = _ld_blocks(html)[0]['offers']
    assert [o['name'] for o in offers] == ['</script><b>x</b> "quoted"']


def test_data_only_on_the_pages_g18_names_and_never_on_the_showcase(client, sample_package):
    # 16 Dec 2026: a package page now says it is a service (tests/test_search_polish.py), so it left this list.
    for path in ['/about', '/contact', '/gallery', '/testimonials', '/booking-terms', '/privacy', '/showcase']:
        html = client.get(path).get_data(as_text=True)
        assert _ld_blocks(html) == [], path
