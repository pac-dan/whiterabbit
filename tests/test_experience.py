"""Homepage contracts: DB/manifest boundaries, empty content, CSP and caching."""
from copy import deepcopy
import json
import re
from pathlib import Path
from app import db
from app.experience.content import EXPERIENCE, VERSION, build_experience
from pathlib import Path

PUBLIC_MEDIA = Path(__file__).resolve().parents[1] / 'public' / 'media'


def manifest(response):
    return json.loads(re.search(rb'id="experience-data"[^>]*>(.*?)</script>', response.data, re.S)[1])


def media_path(src):
    """Films live in public/media (served at /media/...); everything else is under static."""
    return src if src.startswith('/') else '/static/' + src

def test_homepage_empty_database(client):
    response = client.get('/')
    assert response.status_code == 200
    data = manifest(response)
    assert len(data['ring']['cards']) == 12
    assert data['packages'] == []
    # The public homepage sells nothing (Dan, 10 Dec 2026): no package cards, even empty ones.
    assert response.data.count(b'<h3>Package coming soon</h3>') == 0
    # GAPS.md G-07: the old opening chapters became the one seven-stop journey section.
    assert response.data.count(b'data-chapter=') == 5
    assert response.data.count(b'data-stop=') == 5
    assert b'Ride with us' in response.data


def test_homepage_real_database_content(client, sample_package, sample_video, sample_testimonial):
    response = client.get('/')
    assert response.status_code == 200
    data = manifest(response)
    assert data['packages'][0]['name'] == sample_package.name
    assert data['packages'][0]['link'] == f'/packages/{sample_package.id}'
    assert data['ring']['cards'][0]['title'] == sample_video.title
    assert sample_video.youtube_id in data['ring']['cards'][0]['link']
    assert sample_testimonial.testimonial_text.encode() in response.data
    assert client.get(data['packages'][0]['link']).status_code == 200


def test_manifest_not_mutated_by_requests(client, sample_video):
    before = deepcopy(EXPERIENCE)
    client.get('/')
    assert EXPERIENCE == before


def test_manual_cards_and_index_overrides(app, monkeypatch):
    from app.experience import content
    custom = deepcopy(EXPERIENCE)
    custom['ring']['source'] = 'manual'
    custom['ring']['cards'][0]['media']['src'] = 'experience/media/first.mp4'
    custom['ring']['cards'][0]['title'] = 'Owner title'
    monkeypatch.setattr(content, 'EXPERIENCE', custom)
    data = build_experience([], [], '/gallery', lambda i: f'/packages/{i}')
    assert data['ring']['cards'][0]['media']['src'].endswith('first.mp4')
    assert data['ring']['cards'][0]['title'] == 'Owner title'
    assert data['ring']['cards'][0]['link'] == '/gallery'


def test_homepage_no_executable_inline_scripts_or_handlers(client):
    text = client.get('/').get_data(as_text=True)
    assert not re.search(r'\son\w+\s*=', text)
    for attributes, body in re.findall(r'<script([^>]*)>(.*?)</script>', text, re.S):
        assert 'src=' in attributes or 'application/json' in attributes or 'application/ld+json' in attributes
    assert 'cdn.tailwindcss.com' not in text
    assert f'?v={VERSION}' in text


def test_experience_cache_only(client):
    for path in ['/static/experience/js/main.js', '/static/vendor/lenis.mjs', '/static/experience/terrain/bansko-height.bin']:
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers['Cache-Control'] == 'public, max-age=31536000, s-maxage=31536000, immutable'
    assert 'immutable' not in client.get('/static/css/style.css').headers['Cache-Control']


def test_other_pages(client):
    for path in ['/packages', '/gallery', '/about', '/faq', '/contact', '/testimonials', '/auth/login']:
        response = client.get(path)
        assert response.status_code == 200, path
        assert b'experience/js/main.js' not in response.data
        assert b'cdn.tailwindcss.com' not in response.data
        assert b'alpine-page' in response.data
        if path == '/auth/login':
            assert b'css/workflows.css' in response.data


def test_terrain_binary_and_extrema():
    folder = Path(__file__).resolve().parents[1] / 'app/static/experience/terrain'
    metadata = json.loads((folder/'bansko-height.json').read_text())
    assert (folder/'bansko-height.bin').stat().st_size == 512*512*2
    assert (folder/'bansko-height-256.bin').stat().st_size == 256*256*2
    assert 750 < metadata['minM'] < 1250
    assert 2700 < metadata['maxM'] < 3100


def test_video_journey_manifest_and_poster(client):
    response = client.get('/')
    data = manifest(response)['journey']
    assert data['mode'] == 'video'
    assert data['cues'][0] == [0, 0]
    assert data['cues'][-1][1] == data['cues'][-2][1]
    assert [p[0] for p in data['cues']] == sorted(p[0] for p in data['cues'])
    assert b'id="journey-video"' in response.data
    for name in ['src', 'poster', 'town_poster']:
        assert not data[name].startswith(('C:', 'file:'))
        asset = client.get(media_path(data[name]))
        assert asset.status_code == 200
        if not data[name].startswith('/'):
            assert 'immutable' in asset.headers['Cache-Control']
    video = re.search(rb'<video[^>]*id="journey-video"[^>]*>', response.data)[0]
    assert b'autoplay' not in video and b'loop' not in video


def test_journey_media_range_request(client):
    # The film is in public/media: the CDN serves it live, this route serves it locally.
    path = media_path(EXPERIENCE['journey']['src'])
    assert path.startswith('/media/')
    response = client.get(path, headers={'Range': 'bytes=0-1023'})
    assert response.status_code == 206
    assert len(response.data) == 1024
    assert response.headers['Content-Type'].startswith('video/mp4')


def test_refinement_order_and_empty_film_collection(client):
    response = client.get('/')
    text = response.get_data(as_text=True)
    sections = re.findall(r'<section id="([^"]+)"[^>]*data-chapter=', text)
    assert sections == ['summit', 'mountain', 'journey', 'ring', 'bansko']   # the map moved up under the hero, 22 Dec 2026
    data = manifest(response)
    assert len(data['films']['cards']) == len(EXPERIENCE['films']['moments']) == 9
    assert data['films']['cards'][0]['concept'] is True
    assert 'Generated concept film' not in text
    assert 'id="hero-book"' in text
    assert text.count('<canvas') == 2  # the loading box and the Make it snow button; the drawn day scene is gone


def test_refinement_database_films_are_not_padded(client, sample_video):
    sample_video.thumbnail_url = '/static/images/hero_1.jpg'
    db.session.commit()
    cards = manifest(client.get('/'))['films']['cards']
    assert len(cards) == 10
    assert cards[-1]['title'] == sample_video.title
    assert cards[-1]['link'] == f'/gallery/{sample_video.id}'


def test_a_film_with_no_poster_of_its_own_shows_youtubes_picture_of_it(client, sample_video):
    # Changed 15 Dec 2026: the crew adds films by YouTube link, and each one arrives with YouTube's own picture.
    cards = manifest(client.get('/'))['films']['cards']
    assert len(cards) == 10 and all(c['concept'] for c in cards[:9])
    assert cards[-1]['poster'] == f'https://img.youtube.com/vi/{sample_video.youtube_id}/hqdefault.jpg'
    assert cards[-1]['youtube_id'] == sample_video.youtube_id and not cards[-1]['missing']
    assert client.get(f'/gallery/{sample_video.id}').status_code == 200


def test_concept_moments_have_real_posters_and_valid_start_times(client):
    cards = manifest(client.get('/'))['films']['cards']
    # Since 17 Dec 2026 each card is its own short clip (nine of them), not a moment inside the one film.
    assert len({c['poster'] for c in cards}) == len({c['src'] for c in cards}) == 9
    assert [c['start'] for c in cards] == sorted(c['start'] for c in cards)
    for card in cards:
        assert (PUBLIC_MEDIA / card['src'].removeprefix('/media/')).is_file(), card['src']
        assert 0 <= card['start'] < 21
        assert client.get('/static/' + card['poster']).status_code == 200
        assert card['missing'] is False


def test_refinement_responsive_media(client):
    journey = manifest(client.get('/'))['journey']
    assert journey['src'] != journey['mobile_src']
    assert len({journey['src'], journey['mobile_src'], journey['hd_src']}) == 3
    response = client.get(media_path(journey['mobile_src']), headers={'Range': 'bytes=0-1023'})
    assert response.status_code == 206
    assert len(response.data) == 1024


def test_homepage_renders_seven_stops_in_order_with_cards_and_posters(client):
    """GAPS.md G-03/G-04/G-07: index.html is the seven-stop journey, each stop on its own slot."""
    response = client.get('/')
    text = response.get_data(as_text=True)
    stops = EXPERIENCE['journey']['stops']
    articles = re.findall(r'<article id="stop-([^"]+)" class="journey-stop" data-stop="([^"]+)" data-stop-index="(\d+)" data-start="([^"]+)" data-end="([^"]+)"', text)
    assert [a[1] for a in articles] == ['crew', 'ride', 'film', 'meet-up', 'music']
    assert [a[0] for a in articles] == [a[1] for a in articles]
    assert [int(a[2]) for a in articles] == list(range(5))
    for (_, stop_id, _, start, end), stop in zip(articles, stops):
        assert stop_id == stop['id']
        assert float(start) == stop['clip']['start'] and float(end) == stop['clip']['end']
        assert 0 <= float(start) < float(end)
        assert f'>{stop["title"]}</h2>' in text
        for line in stop['lines']:
            assert f'<p class="stop-line">{line}</p>' in text
    posters = re.findall(r'<img class="stop-poster" data-src="([^"]+)"', text)
    assert len(posters) == 5
    for src in posters:
        assert client.get(src).status_code == 200, src
    # The last stop is the last run, not a shop: no packages and no button on it.
    book = text.split('id="stop-music"', 1)[1].split('</article>', 1)[0]
    assert 'href="/packages"' not in book and 'See packages' not in book and 'exp-button' not in book
    assert 'aria-label="Your day in Bansko, in 5 stops"' in text
