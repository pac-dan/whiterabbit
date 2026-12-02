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
        '/booking-terms', '/privacy',
    ]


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
def seo_site(app, sample_package, sample_video):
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
    for path in ['/', '/packages']:
        title = _title(client.get(path).get_data(as_text=True))
        assert 'snowboard filming in bansko' in title.lower(), (path, title)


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
    assert set(locs) == {SITE + path for path in seo_site}
    assert f'{SITE}/packages/{hidden.id}' not in locs
