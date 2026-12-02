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
