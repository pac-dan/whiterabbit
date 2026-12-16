"""Search polish of 16 Dec 2026: the map title fits in a result and the two bare titles name the crew, a film, a tips page and a package each tell a
search engine what they are, and a link that ends in a slash reaches the page."""
import json
import re

import pytest


def data_blocks(page):
    return [json.loads(block) for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S)]


def title_of(page):
    return re.search(r'<title>(.*?)</title>', page, re.S).group(1).replace('&amp;', '&').strip()


# The service page and the tour question page keep the titles GAPS.md gives them word for word (G-18, G-02).
@pytest.mark.parametrize('path', ['/', '/map', '/packages', '/about', '/contact', '/faq', '/tips/what-to-wear-on-camera',
                                  '/tips/getting-the-best-snowboard-video', '/tips/your-bansko-snowboard-holiday-on-film',
                                  '/partners', '/booking-terms', '/privacy'])
def test_search_title_fits_in_a_result_and_names_the_crew(client, path):
    title = title_of(client.get(path).get_data(as_text=True))
    assert 20 <= len(title) <= 60, (path, len(title), title)
    assert 'Momentum Crew' in title, (path, title)


def test_search_film_page_says_it_is_a_video(client, sample_video):
    page = client.get(f'/gallery/{sample_video.id}').get_data(as_text=True)
    films = [b for b in data_blocks(page) if b.get('@type') == 'VideoObject']
    assert len(films) == 1
    film = films[0]
    assert film['name'] == sample_video.title and film['description']
    assert film['thumbnailUrl'][0].startswith('https://')
    assert re.match(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$', film['uploadDate'])
    assert film['embedUrl'] == f'https://www.youtube-nocookie.com/embed/{sample_video.youtube_id}'
    assert film['url'].endswith(f'/gallery/{sample_video.id}')


def test_search_tips_page_says_it_is_an_article_by_the_crew(client):
    page = client.get('/tips/what-to-wear-on-camera').get_data(as_text=True)
    articles = [b for b in data_blocks(page) if b.get('@type') == 'Article']
    assert len(articles) == 1
    assert articles[0]['headline'] == 'What to wear on camera'
    assert articles[0]['url'].endswith('/tips/what-to-wear-on-camera')
    assert articles[0]['publisher']['name'] == 'Momentum Crew' and articles[0]['image'].endswith('.jpg')


def test_search_package_page_says_it_is_a_service_and_gives_no_price_when_prices_are_on_request(client, sample_package):
    client.application.config['PRICES_ON_REQUEST'] = True
    page = client.get(f'/packages/{sample_package.id}').get_data(as_text=True)
    services = [b for b in data_blocks(page) if b.get('@type') == 'Service']
    assert len(services) == 1
    assert services[0]['name'] == sample_package.name and 'offers' not in services[0]
    assert services[0]['url'].endswith(f'/packages/{sample_package.id}')


def test_search_business_reads_the_same_as_the_home_page_description(client):
    page = client.get('/').get_data(as_text=True)
    business = [b for b in data_blocks(page) if b.get('@type') == 'LocalBusiness'][0]
    described = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
    assert business['description'] == described


@pytest.mark.parametrize('path', ['/about/', '/contact/', '/map/', '/tips/what-to-wear-on-camera/', '/faq//'])
def test_search_link_ending_in_a_slash_goes_to_the_page(client, path):
    answer = client.get(path)
    assert answer.status_code == 301
    assert answer.headers['Location'].endswith(path.rstrip('/'))
    assert client.get(answer.headers['Location']).status_code == 200


def test_search_slash_link_keeps_what_follows_the_question_mark(client):
    answer = client.get('/contact/?utm_source=instagram')
    assert answer.status_code == 301 and answer.headers['Location'].endswith('/contact?utm_source=instagram')


@pytest.mark.parametrize('path', ['/no-such-page/', '//example.com/', '//example.com', '/about/extra/', '/no-such-page'])
def test_search_unknown_address_is_still_not_found_and_sends_nobody_elsewhere(client, path):
    # The address is handed over as the server receives it: the test client would read //example.com as a host.
    answer = client.get('/', environ_overrides={'PATH_INFO': path})
    assert answer.status_code == 404 and 'Location' not in answer.headers
