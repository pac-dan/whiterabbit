"""Being found on Google (GAPS.md G-18): which addresses stay out of search.

Every payment step, the admin, the login pages, /showcase, the sticker links
and error pages carry noindex. robots.txt blocks exactly ROBOTS_DISALLOW.
"""

# robots.txt: allow everything except these (GAPS.md G-18, word for word).
ROBOTS_DISALLOW = ('/admin', '/auth', '/payment', '/s/', '/api')

# Never indexed. The signed waiver links and the feedback form are personal
# follow-ups, not pages to be found, so they are kept out too (my call).
NOINDEX_PREFIXES = ('/admin', '/auth', '/payment', '/s/', '/showcase', '/waiver', '/feedback')

NOINDEX = 'noindex, nofollow'


def is_private_path(path):
    """True when the address must carry noindex."""
    path = path or '/'
    return any(path == p.rstrip('/') or path.startswith(p.rstrip('/') + '/') for p in NOINDEX_PREFIXES)


def robots_header(response, path):
    """Add X-Robots-Tag to private addresses and every error response."""
    if is_private_path(path) or response.status_code >= 400:
        response.headers['X-Robots-Tag'] = NOINDEX
    return response


# ---- Data search engines read (GAPS.md G-18): JSON-LD from real values only ----
# No street address, phone, rating, review, opening hours or map point is
# given here: the business has none it can stand behind on the page.

BUSINESS_NAME = 'Momentum Crew'
# The same words as the home page description, so the business reads the same in both places.
BUSINESS_DESCRIPTION = ('A snowboard crew in Bansko. Ride with us for free, watch our films, find your way on '
                        'the 3D map and join us for live music at night.')
# The web address and the social accounts still say Momentum Clips, so searches for that name must land here.
ALSO_KNOWN_AS = ['Momentum Clips', 'Momentum Clips Bansko']
# The picture link previews show (app/static/images), with its real size.
PREVIEW_IMAGE = 'images/share-crew.jpg'
PREVIEW_IMAGE_SIZE = (1200, 630)
PREVIEW_IMAGE_ALT = 'Kevin and Dan of Momentum Crew on their snowboards in Bansko, with the crew logo between them'
LOGO_IMAGE = 'images/logo.png'
# IndexNow (Bing, Yandex, Seznam, Naver): the key file proves the address list comes from the site.
# It is public by design. scripts/indexnow.py sends the list.
INDEXNOW_KEY = 'd6af899864d3288dfd31ead069c0a052'
AREA_SERVED = {'@type': 'Place', 'name': 'Bansko, Bulgaria',
               'address': {'@type': 'PostalAddress', 'addressLocality': 'Bansko',
                           'addressCountry': 'BG'}}


# Google Search Console, HTML file method: the file names Google gave the owners. Google reads each one
# back to confirm who owns the site, and again later, so a name is never removed once it is in use.
GOOGLE_OWNERSHIP_FILES = ('google89ba96dd2aa727a6.html',)

# The crew's accounts, as linked from the pages. A setting of the same name replaces one, and an account with no
# address is left off every page. TikTok and YouTube were off from 15 Dec 2026 (old logins lost); Dan gave the new
# accounts on 22 Dec 2026.
SOCIAL_LINKS = {
    'SOCIAL_INSTAGRAM': 'https://www.instagram.com/momentumclipsbansko/',
    'SOCIAL_TIKTOK': 'https://www.tiktok.com/@momentumclipsbansko',
    'SOCIAL_YOUTUBE': 'https://www.youtube.com/@MomentumClipsBansko',
}


def social_link(config, key):
    """The address of one social account: the setting when present, else the crew's own account."""
    return config.get(key) or SOCIAL_LINKS[key]


def site_root():
    """The site address: SITE_URL, or the request's own address when it is unset."""
    from flask import current_app, request
    return ((current_app.config.get('SITE_URL') or '') or request.url_root).rstrip('/')


def business_data():
    """The business on the homepage: name, site address and the area served."""
    from flask import current_app, url_for
    site = site_root()
    data = {
        '@context': 'https://schema.org',
        '@type': 'LocalBusiness',
        '@id': site + '/#business',
        'name': BUSINESS_NAME,
        'alternateName': ALSO_KNOWN_AS,
        'url': site + '/',
        'logo': site + url_for('static', filename=LOGO_IMAGE),
        'image': site + url_for('static', filename=PREVIEW_IMAGE),
        'description': BUSINESS_DESCRIPTION,
        'areaServed': AREA_SERVED,
    }
    links = [social_link(current_app.config, key) for key in SOCIAL_LINKS]  # the same links the pages show
    links = [link for link in links if link and link.startswith('https://')]
    if links:
        data['sameAs'] = links
    return data


def website_data():
    """The site itself on the homepage: the name Google shows above results, and the older name."""
    site = site_root()
    return {
        '@context': 'https://schema.org',
        '@type': 'WebSite',
        '@id': site + '/#website',
        'name': BUSINESS_NAME,
        'alternateName': ALSO_KNOWN_AS,
        'url': site + '/',
        'publisher': {'@id': site + '/#business'},
    }


def priced_packages(packages):
    """Active packages with a price above zero, in the order given."""
    return [p for p in packages if p.is_active and p.price is not None and float(p.price) > 0]


def offers_data(packages):
    """Each active priced package as an offer of snowboard filming in Bansko."""
    from flask import url_for, current_app
    site = site_root()
    if current_app.config.get('PRICES_ON_REQUEST'):
        packages = []
    offers = [{
        '@type': 'Offer',
        'name': p.name,
        'price': '%.2f' % float(p.price),
        'priceCurrency': 'EUR',
        'url': site + url_for('main.package_detail', package_id=p.id),
        'availability': 'https://schema.org/InStock',
    } for p in priced_packages(packages)]
    return {
        '@context': 'https://schema.org',
        '@type': 'Service',
        'name': 'Snowboard filming in Bansko',
        'serviceType': 'Snowboard and ski filming',
        'provider': {'@type': 'LocalBusiness', '@id': site + '/#business', 'name': BUSINESS_NAME,
                     'url': site + '/'},
        'areaServed': AREA_SERVED,
        'offers': offers,
    }


def faq_data_entries(entries):
    """The FAQ entries that go into the JSON-LD.

    The one entry that links to the tour question page is left out (my call):
    its words are allowed only in that visible entry (GAPS.md G-13 and
    scripts/check_wording.py), and its full answer has its own page.
    """
    return [e for e in entries if not e.get('link_endpoint')]


def faq_data(entries):
    """The FAQ entries shown on the page, question and answer word for word."""
    entries = faq_data_entries(entries)
    return {
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        'mainEntity': [{
            '@type': 'Question',
            'name': e['question'],
            'acceptedAnswer': {'@type': 'Answer', 'text': e['answer']},
        } for e in entries],
    }


def _publisher():
    """The crew as the one behind a page, by reference to the business on the home page."""
    site = site_root()
    return {'@type': 'LocalBusiness', '@id': site + '/#business', 'name': BUSINESS_NAME, 'url': site + '/'}


def film_data(video):
    """One film as a video: the name, the picture, the day it went up and where it plays.

    Google asks for a name, a description, a picture and an upload date before it shows a video in results.
    """
    from flask import url_for
    site = site_root()
    data = {
        '@context': 'https://schema.org',
        '@type': 'VideoObject',
        'name': video.title,
        'description': (video.description or '').strip() or video.title + ': a film shot in Bansko by Momentum Crew.',
        'thumbnailUrl': [video.thumbnail_url or 'https://img.youtube.com/vi/%s/hqdefault.jpg' % video.youtube_id],
        'uploadDate': (video.created_at or video.updated_at).strftime('%Y-%m-%dT%H:%M:%S+00:00'),
        'embedUrl': 'https://www.youtube-nocookie.com/embed/%s' % video.youtube_id,
        'contentUrl': 'https://www.youtube.com/watch?v=%s' % video.youtube_id,
        'url': site + url_for('main.video_detail', video_id=video.id),
        'publisher': _publisher(),
    }
    if video.duration:
        minutes, seconds = divmod(int(video.duration), 60)
        data['duration'] = 'PT%dM%dS' % (minutes, seconds)
    return data


def article_data(headline, path):
    """A tips page as an article by the crew."""
    from flask import url_for
    site = site_root()
    return {
        '@context': 'https://schema.org',
        '@type': 'Article',
        'headline': headline,
        'url': site + path,
        'mainEntityOfPage': site + path,
        'image': site + url_for('static', filename=PREVIEW_IMAGE),
        'author': _publisher(),
        'publisher': _publisher(),
    }


def package_data(package):
    """One package as a service of the crew. A price is given only when prices are shown on the page."""
    from flask import url_for, current_app
    site = site_root()
    address = site + url_for('main.package_detail', package_id=package.id)
    data = {
        '@context': 'https://schema.org',
        '@type': 'Service',
        'name': package.name,
        'serviceType': 'Snowboard and ski filming',
        'url': address,
        'provider': _publisher(),
        'areaServed': AREA_SERVED,
    }
    if package.description:
        data['description'] = package.description
    if not current_app.config.get('PRICES_ON_REQUEST') and priced_packages([package]):
        data['offers'] = {'@type': 'Offer', 'price': '%.2f' % float(package.price), 'priceCurrency': 'EUR',
                          'url': address, 'availability': 'https://schema.org/InStock'}
    return data
