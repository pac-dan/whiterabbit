"""The launch pass of 15 Dec 2026: nothing on the site points at an empty page or an empty account,
and a film added by YouTube link shows up as a film."""
import json
import re

from app import create_app, db
from app.models.video import Video
from app.services.admin_forms import validate_record, youtube_video_id

ID = 'dQw4w9WgXcQ'


def film_form(link):
    return {'title': 'First day of the season', 'youtube_id': link, 'display_order': '0', 'is_published': 'on'}


def test_films_link_is_off_the_home_page_until_a_film_exists(client):
    page = client.get('/').get_data(as_text=True)
    assert '<a class="flow-text-link" href="/gallery"' not in page and 'the gallery</a>' not in page


def test_films_link_is_on_the_home_page_once_a_film_exists(client, sample_video):
    page = client.get('/').get_data(as_text=True)
    assert '<a class="flow-text-link" href="/gallery">See all the films' in page


def test_films_page_with_no_film_shows_no_zero_count_and_no_filters(client):
    page = client.get('/gallery').get_data(as_text=True)
    assert 'Films in this collection' not in page and 'film-filters' not in page
    assert 'The next film' in page and 'Ride with us' in page


def test_films_page_with_a_film_counts_it_and_offers_its_filters(client, sample_video):
    page = client.get('/gallery').get_data(as_text=True)
    assert '<span class="ap-number">01</span>' in page and sample_video.title in page
    # Changed 22 Dec 2026 (design sweep): with one film there is nothing to choose between, so the filter
    # buttons wait for a second film that differs in a tag. A filtered page always shows them.
    assert 'film-filters' not in page
    assert 'film-filters' in client.get('/gallery?style=Test+Style').get_data(as_text=True)
    db.session.add(Video(title='Second film', youtube_id='jNQXAC9IVRw', style_tag='Other style'))
    db.session.commit()
    page = client.get('/gallery').get_data(as_text=True)
    assert '<span class="ap-number">02</span>' in page and 'film-filters' in page and '>Other style</a>' in page


def test_films_pasted_youtube_links_are_read_down_to_the_video_id():
    for link in (f'https://www.youtube.com/watch?v={ID}', f'https://youtu.be/{ID}?si=abc123', f'https://www.youtube.com/shorts/{ID}',
                 f'https://youtube.com/shorts/{ID}?feature=share', f'https://m.youtube.com/watch?app=desktop&v={ID}&t=12s',
                 f'https://www.youtube.com/live/{ID}', f'https://www.youtube.com/embed/{ID}', f'youtu.be/{ID}', ID):
        assert youtube_video_id(link) == ID, link
    values, errors = validate_record('video', film_form(f'https://www.youtube.com/shorts/{ID}'))
    assert not errors and values['youtube_id'] == ID


def test_films_a_link_that_is_not_a_youtube_video_is_refused():
    for link in ('https://vimeo.com/123456789', 'https://www.youtube.com/@momentumcrew', 'not a link', ''):
        assert validate_record('video', film_form(link))[1], link


def test_films_added_in_admin_by_link_show_on_the_films_page_and_play_from_youtube(client, admin_user):
    client.post('/auth/login', data={'email': admin_user.email, 'password': 'adminpass123'})
    form = client.get('/admin/videos/new').get_data(as_text=True)
    box = re.search(r'<input name="youtube_id"[^>]*>', form).group(0)
    assert 'maxlength="200"' in box and 'minlength' not in box   # a pasted link must fit; the box used to cut it at 11
    sent = client.post('/admin/videos/new', data=film_form(f'https://youtu.be/{ID}?si=abc'), follow_redirects=True)
    assert sent.status_code == 200
    film = Video.query.filter_by(youtube_id=ID).one()
    listing = client.get('/gallery').get_data(as_text=True)
    assert film.thumbnail_url == f'https://img.youtube.com/vi/{ID}/hqdefault.jpg' and film.is_published
    assert film.title in listing and f'src="https://img.youtube.com/vi/{ID}/hqdefault.jpg"' in listing
    detail = client.get(f'/gallery/{film.id}').get_data(as_text=True)
    assert f'data-embed="https://www.youtube-nocookie.com/embed/{ID}?rel=0"' in detail


def social_hrefs(page):
    return re.findall(r'href="(https://[^"]*(?:instagram|tiktok|youtube\.com/@|youtu\.be)[^"]*)"', page)


def test_social_links_show_the_three_accounts_dan_gave(client):
    for path in ('/', '/contact', '/about'):
        links = set(social_hrefs(client.get(path).get_data(as_text=True)))
        assert links == {'https://www.instagram.com/momentumclipsbansko/', 'https://www.tiktok.com/@momentumclipsbansko', 'https://www.youtube.com/@MomentumClipsBansko'}, (path, links)


def test_social_site_data_lists_the_same_accounts_the_pages_show(client):
    page = client.get('/').get_data(as_text=True)
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S)]
    same = [b['sameAs'] for b in blocks if isinstance(b, dict) and 'sameAs' in b]
    assert same == [['https://www.instagram.com/momentumclipsbansko/', 'https://www.tiktok.com/@momentumclipsbansko', 'https://www.youtube.com/@MomentumClipsBansko']]


def test_social_account_setting_replaces_the_address_and_an_empty_one_is_left_off(monkeypatch):
    from app.utils import seo
    monkeypatch.setitem(seo.SOCIAL_LINKS, 'SOCIAL_TIKTOK', '')
    app = create_app('testing', {'SOCIAL_YOUTUBE': 'https://www.youtube.com/@momentumcrew'})
    with app.app_context():
        db.create_all()
        page = app.test_client().get('/contact').get_data(as_text=True)
        db.drop_all()
    assert 'href="https://www.youtube.com/@momentumcrew"' in page and 'tiktok' not in page.lower()


def test_footer_phone_is_the_number_on_the_contact_page_and_can_be_pressed(client):
    page = client.get('/about').get_data(as_text=True)
    assert '<a href="tel:+353873684392"' in page and '+353 87 368 4392' in page and '+353 873 684 392' not in page


def test_counter_is_off_unless_the_host_has_it_switched_on(client):
    assert '/_vercel/insights/script.js' not in client.get('/').get_data(as_text=True)


def test_counter_is_on_every_public_page_when_switched_on():
    app = create_app('testing', {'VISITOR_COUNT': True})
    with app.app_context():
        db.create_all()
        client = app.test_client()
        for path in ('/', '/map', '/about', '/faq', '/contact', '/partners', '/packages', '/gallery'):
            assert '<script defer src="/_vercel/insights/script.js"' in client.get(path).get_data(as_text=True), path
        db.drop_all()


def test_films_get_youtubes_large_picture_when_youtube_has_one(monkeypatch):
    from app.services import admin_forms
    monkeypatch.setattr(admin_forms, 'picture_exists', lambda address: True)
    values, errors = validate_record('video', film_form(f'https://youtu.be/{ID}'))
    assert not errors and values['thumbnail_url'] == f'https://img.youtube.com/vi/{ID}/maxresdefault.jpg'


def test_films_keep_a_poster_the_crew_chose_themselves():
    form = dict(film_form(ID), thumbnail_url='https://example.com/our-poster.jpg')
    assert validate_record('video', form)[0]['thumbnail_url'] == 'https://example.com/our-poster.jpg'


def test_films_new_film_form_starts_ticked_for_the_home_page(client, admin_user):
    client.post('/auth/login', data={'email': admin_user.email, 'password': 'adminpass123'})
    form = client.get('/admin/videos/new').get_data(as_text=True)
    assert re.search(r'<input type="checkbox" name="is_featured" checked>', form)
