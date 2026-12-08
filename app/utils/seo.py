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
AREA_SERVED = {'@type': 'Place', 'name': 'Bansko, Bulgaria',
               'address': {'@type': 'PostalAddress', 'addressLocality': 'Bansko',
                           'addressCountry': 'BG'}}


def site_root():
    """The site address: SITE_URL, or the request's own address when it is unset."""
    from flask import current_app, request
    return ((current_app.config.get('SITE_URL') or '') or request.url_root).rstrip('/')


def business_data():
    """The business on the homepage: name, site address and the area served."""
    from flask import current_app
    site = site_root()
    data = {
        '@context': 'https://schema.org',
        '@type': 'LocalBusiness',
        '@id': site + '/#business',
        'name': BUSINESS_NAME,
        'url': site + '/',
        'description': 'Snowboard filming in Bansko: your own film crew for the day on the mountain.',
        'areaServed': AREA_SERVED,
    }
    links = [current_app.config.get(key) for key in ('SOCIAL_INSTAGRAM', 'SOCIAL_TIKTOK', 'SOCIAL_YOUTUBE')]
    links = [link for link in links if link and link.startswith('https://')]
    if links:
        data['sameAs'] = links
    return data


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
