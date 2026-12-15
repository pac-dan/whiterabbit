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
# The web address and the social accounts still say Momentum Clips, so searches for that name must land here.
ALSO_KNOWN_AS = ['Momentum Clips', 'Momentum Clips Bansko']
# The picture link previews show (app/static/images), with its real size.
PREVIEW_IMAGE = 'images/hero_2.jpg'
PREVIEW_IMAGE_SIZE = (1600, 896)
PREVIEW_IMAGE_ALT = 'A snowboarder in the air above the mountains at sunset'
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
# address is left off every page. TikTok and YouTube are off since 15 Dec 2026: the old accounts are empty and
# their logins are lost. Put the new address in a setting of that name (or here) to bring one back.
SOCIAL_LINKS = {
    'SOCIAL_INSTAGRAM': 'https://www.instagram.com/momentumclipsbansko/',
    'SOCIAL_TIKTOK': '',
    'SOCIAL_YOUTUBE': '',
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
        'description': 'Snowboard filming in Bansko: your own film crew for the day on the mountain.',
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
