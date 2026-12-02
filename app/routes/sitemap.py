"""
Sitemap and robots.txt (GAPS.md G-18).

The sitemap lists every indexable public page and nothing else. robots.txt
allows everything except the addresses in app.utils.seo.ROBOTS_DISALLOW and
names the sitemap. Both build addresses from SITE_URL (the request's own
address when it is unset), the same way the canonical tags do.
"""
from flask import Blueprint, render_template, make_response, url_for, current_app, request

from app.models.package import Package
from app.models.video import Video
from app.utils.clock import utc_now
from app.utils.seo import ROBOTS_DISALLOW

seo_bp = Blueprint('seo', __name__)

# Indexable public pages with a fixed address: (endpoint, priority, changefreq).
STATIC_PAGES = (
    ('main.index', '1.0', 'weekly'),
    ('main.packages', '0.9', 'weekly'),
    ('main.gallery', '0.9', 'weekly'),
    ('main.testimonials', '0.7', 'monthly'),
    ('main.about', '0.8', 'monthly'),
    ('main.contact', '0.8', 'monthly'),
    ('main.faq', '0.7', 'monthly'),
    ('main.tour_question', '0.7', 'monthly'),
    ('main.booking_terms', '0.4', 'yearly'),
    ('main.privacy', '0.3', 'yearly'),
)


def _site_root():
    site = current_app.config.get('SITE_URL') or ''
    return (site or request.url_root).rstrip('/')


def _day(value):
    return (value or utc_now()).strftime('%Y-%m-%d')


def indexable_urls():
    """Every indexable public page as (path, lastmod, priority, changefreq)."""
    today = _day(None)
    pages = [(url_for(endpoint), today, priority, freq) for endpoint, priority, freq in STATIC_PAGES]
    for package in Package.get_active_packages():
        pages.append((url_for('main.package_detail', package_id=package.id),
                      _day(package.updated_at), '0.8', 'weekly'))
    for video in Video.query.order_by(Video.created_at.desc()).all():
        pages.append((url_for('main.video_detail', video_id=video.id),
                      _day(video.updated_at), '0.6', 'monthly'))
    return pages


@seo_bp.route('/sitemap.xml')
def sitemap():
    root = _site_root()
    pages = [{'loc': root + path, 'lastmod': lastmod, 'priority': priority, 'changefreq': freq}
             for path, lastmod, priority, freq in indexable_urls()]
    response = make_response(render_template('sitemap.xml', pages=pages))
    response.headers['Content-Type'] = 'application/xml'
    return response


@seo_bp.route('/robots.txt')
def robots():
    lines = ['User-agent: *', 'Allow: /']
    lines += [f'Disallow: {path}' for path in ROBOTS_DISALLOW]
    lines += ['', f'Sitemap: {_site_root()}/sitemap.xml', '']
    response = make_response('\n'.join(lines))
    response.headers['Content-Type'] = 'text/plain'
    return response
