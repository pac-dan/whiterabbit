"""Found on Google and in feeds (Dan, 13 Dec 2026).

The site was live for a year without one search result. Nothing on the pages stopped a search engine;
nobody had told one the site existed. These cover the parts the site itself controls:

  -k data       the home page names the site, and the older name people still search for
  -k preview    link previews carry the picture's real size and a description
  -k empty      the films and stories pages stay out of search while they say "Nothing here yet"
  -k address    on the live host every address is the main one, with no setting needed
  -k ownership  the Google and Bing ownership tags show only when their setting is present
  -k indexnow   the key file that lets the site send its address list to Bing and others
"""
import html as html_lib
import importlib
import json
import re

from PIL import Image

from app.utils import seo

SITE = 'https://example-site.test'


def _head(client, path='/'):
    answer = client.get(path)
    assert answer.status_code == 200, path
    return answer.get_data(as_text=True).split('</head>')[0]


def _meta(head, attr, name):
    found = re.findall(r'<meta\s+%s="%s"\s+content="([^"]*)"' % (attr, re.escape(name)), head)
    return [html_lib.unescape(value) for value in found]


def _blocks(client, path='/'):
    page = client.get(path).get_data(as_text=True)
    return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S)]


def _sitemap(client):
    return re.findall(r'<loc>([^<]*)</loc>', client.get('/sitemap.xml').get_data(as_text=True))


# ---- data ----

def test_data_home_page_names_the_site_and_the_older_name(client, app):
    app.config['SITE_URL'] = SITE + '/'
    blocks = {b['@type']: b for b in _blocks(client)}
    assert set(blocks) == {'WebSite', 'LocalBusiness'}
    for block in blocks.values():
        assert block['name'] == 'Momentum Crew'
        assert 'Momentum Clips' in block['alternateName']
        assert block['url'] == SITE + '/'
    assert blocks['WebSite']['publisher'] == {'@id': blocks['LocalBusiness']['@id']}


def test_data_logo_and_picture_are_real_files_on_the_site(client, app):
    app.config['SITE_URL'] = SITE + '/'
    business = [b for b in _blocks(client) if b['@type'] == 'LocalBusiness'][0]
    for key in ('logo', 'image'):
        assert business[key].startswith(SITE + '/static/'), business[key]
        assert client.get(business[key][len(SITE):]).status_code == 200, key


def test_data_business_lists_the_same_social_accounts_the_pages_link(client, app):
    business = [b for b in _blocks(client) if b['@type'] == 'LocalBusiness'][0]
    # An account with no address is left off the data and the pages. All three have one since 22 Dec 2026.
    switched_on = [link for link in seo.SOCIAL_LINKS.values() if link]
    assert business['sameAs'] == switched_on and switched_on == ['https://www.instagram.com/momentumclipsbansko/', 'https://www.tiktok.com/@momentumclipsbansko', 'https://www.youtube.com/@MomentumClipsBansko']
    contact = client.get('/contact').get_data(as_text=True)
    for link in business['sameAs']:
        assert 'href="%s"' % link in contact, link


def test_data_social_account_setting_replaces_the_link_in_both_places(client, app):
    app.config['SOCIAL_YOUTUBE'] = 'https://youtube.com/@another'
    business = [b for b in _blocks(client) if b['@type'] == 'LocalBusiness'][0]
    assert 'https://youtube.com/@another' in business['sameAs']
    assert 'href="https://youtube.com/@another"' in client.get('/contact').get_data(as_text=True)


def test_data_no_other_page_gains_the_site_block(client, sample_package):
    for path in ('/about', '/contact', '/map', '/faq', '/packages'):
        assert 'WebSite' not in [b['@type'] for b in _blocks(client, path)], path


# ---- preview ----

def test_preview_picture_size_matches_the_real_file(client, app):
    with Image.open(app.static_folder + '/' + seo.PREVIEW_IMAGE) as picture:
        real = picture.size
    assert real == seo.PREVIEW_IMAGE_SIZE
    assert real[0] >= 1200 and real[1] >= 630            # the large-card size the feeds ask for
    for path in ('/', '/map', '/contact', '/about'):
        head = _head(client, path)
        assert _meta(head, 'property', 'og:image:width') == [str(real[0])], path
        assert _meta(head, 'property', 'og:image:height') == [str(real[1])], path
        assert _meta(head, 'property', 'og:image:type') == ['image/jpeg'], path


def test_preview_picture_has_a_description_and_the_page_a_language(client):
    head = _head(client)
    assert _meta(head, 'property', 'og:image:alt') == [seo.PREVIEW_IMAGE_ALT]
    assert _meta(head, 'name', 'twitter:image:alt') == [seo.PREVIEW_IMAGE_ALT]
    assert _meta(head, 'property', 'og:locale') == ['en_GB']


def test_preview_picture_address_follows_the_site_address(client, app):
    app.config['SITE_URL'] = SITE + '/'
    head = _head(client, '/contact')
    picture = _meta(head, 'property', 'og:image')
    assert picture == [SITE + '/static/' + seo.PREVIEW_IMAGE]
    assert _meta(head, 'name', 'twitter:image') == picture


# ---- empty ----

def test_empty_films_page_is_kept_out_of_search_and_the_sitemap(client, app):
    app.config['SITE_URL'] = SITE + '/'
    assert _meta(_head(client, '/gallery'), 'name', 'robots') == ['noindex, follow']
    assert SITE + '/gallery' not in _sitemap(client)


def test_empty_stories_page_is_kept_out_of_search_and_the_sitemap(client, app):
    app.config['SITE_URL'] = SITE + '/'
    assert _meta(_head(client, '/testimonials'), 'name', 'robots') == ['noindex, follow']
    assert SITE + '/testimonials' not in _sitemap(client)


def test_empty_pages_come_back_with_their_first_film_and_story(client, app, sample_video, sample_testimonial):
    app.config['SITE_URL'] = SITE + '/'
    locs = _sitemap(client)
    for path in ('/gallery', '/testimonials'):
        assert _meta(_head(client, path), 'name', 'robots') == ['index, follow'], path
        assert SITE + path in locs, path


def test_empty_pages_do_not_change_the_rest_of_the_sitemap(client, app):
    app.config['SITE_URL'] = SITE + '/'
    locs = _sitemap(client)
    for path in ('/', '/map', '/about', '/contact', '/faq', '/partners'):
        assert SITE + path in locs, path


# ---- address ----

def _settings(monkeypatch, **env):
    from config import config
    for name in ('SITE_URL', 'VERCEL_ENV'):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    try:
        return importlib.reload(config).Config.SITE_URL
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_address_on_the_live_host_is_the_main_one_without_a_setting(monkeypatch):
    assert _settings(monkeypatch, VERCEL_ENV='production') == 'https://www.momentumclips.com'


def test_address_setting_still_wins_on_the_live_host(monkeypatch):
    assert _settings(monkeypatch, VERCEL_ENV='production', SITE_URL='https://other.example') == 'https://other.example'


def test_address_is_left_to_the_request_on_a_laptop_and_on_previews(monkeypatch):
    assert _settings(monkeypatch) == ''
    assert _settings(monkeypatch, VERCEL_ENV='preview') == ''


def test_address_from_another_host_name_still_points_at_the_main_one(client, app):
    app.config['SITE_URL'] = 'https://www.momentumclips.com'
    answer = client.get('/about', base_url='https://white-rabbit.vercel.app')
    head = answer.get_data(as_text=True).split('</head>')[0]
    assert '<link rel="canonical" href="https://www.momentumclips.com/about">' in head
    assert _meta(head, 'property', 'og:url') == ['https://www.momentumclips.com/about']
    assert _meta(head, 'property', 'og:image')[0].startswith('https://www.momentumclips.com/static/')
    listed = re.findall(r'<loc>([^<]*)</loc>',
                        client.get('/sitemap.xml', base_url='https://white-rabbit.vercel.app').get_data(as_text=True))
    assert listed and all(loc.startswith('https://www.momentumclips.com/') for loc in listed)


# ---- ownership ----

def test_ownership_tags_are_absent_until_their_setting_is_present(client, app):
    app.config['GOOGLE_SITE_VERIFICATION'] = ''
    app.config['BING_SITE_VERIFICATION'] = ''
    head = _head(client)
    assert 'google-site-verification' not in head and 'msvalidate.01' not in head


def test_ownership_tag_for_google_shows_on_the_home_page(client, app):
    app.config['GOOGLE_SITE_VERIFICATION'] = 'abc-DEF_123'
    assert _meta(_head(client), 'name', 'google-site-verification') == ['abc-DEF_123']


def test_ownership_tag_for_bing_shows_on_the_home_page(client, app):
    app.config['BING_SITE_VERIFICATION'] = '0123456789ABCDEF'
    assert _meta(_head(client), 'name', 'msvalidate.01') == ['0123456789ABCDEF']


def test_ownership_tag_cannot_carry_markup(client, app):
    app.config['GOOGLE_SITE_VERIFICATION'] = '"><script>alert(1)</script>'
    head = _head(client)
    assert '<script>alert(1)</script>' not in head


def test_ownership_file_for_google_holds_the_line_google_expects(client):
    assert seo.GOOGLE_OWNERSHIP_FILES == ('google89ba96dd2aa727a6.html',)
    for name in seo.GOOGLE_OWNERSHIP_FILES:
        answer = client.get('/' + name)
        assert answer.status_code == 200 and answer.mimetype == 'text/html'
        assert answer.get_data(as_text=True) == 'google-site-verification: ' + name
        assert 'X-Robots-Tag' not in answer.headers


def test_ownership_file_is_not_a_page_in_the_sitemap_and_other_names_are_not_served(client):
    assert not [loc for loc in _sitemap(client) if 'google89ba96dd2aa727a6' in loc]
    assert client.get('/google0000000000000000.html').status_code == 404


# ---- indexnow ----

def test_indexnow_key_file_holds_the_key_and_nothing_else(client):
    assert re.fullmatch(r'[0-9a-f]{32}', seo.INDEXNOW_KEY)
    answer = client.get(f'/{seo.INDEXNOW_KEY}.txt')
    assert answer.status_code == 200 and answer.mimetype == 'text/plain'
    assert answer.get_data(as_text=True) == seo.INDEXNOW_KEY


def test_indexnow_other_text_files_are_not_served(client):
    assert client.get('/' + '0' * 32 + '.txt').status_code == 404


def test_indexnow_key_file_is_not_a_page_in_the_sitemap(client):
    assert not [loc for loc in _sitemap(client) if seo.INDEXNOW_KEY in loc]
