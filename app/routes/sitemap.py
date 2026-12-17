"""
Sitemap and robots.txt (GAPS.md G-18).

The sitemap lists every indexable public page and nothing else. robots.txt
allows everything except the addresses in app.utils.seo.ROBOTS_DISALLOW and
names the sitemap. Both build addresses from SITE_URL (the request's own
address when it is unset), the same way the canonical tags do.
"""
from flask import Blueprint, render_template, make_response, url_for

from app.models.package import Package
from app.models.video import Video
from app.utils.clock import utc_now
from app.models.testimonial import Testimonial
from app.utils.seo import GOOGLE_OWNERSHIP_FILES, INDEXNOW_KEY, ROBOTS_DISALLOW, site_root

seo_bp = Blueprint('seo', __name__)

# Indexable public pages with a fixed address: (endpoint, priority, changefreq).
STATIC_PAGES = (
    ('main.index', '1.0', 'weekly'),
    ('main.mountain_map', '0.8', 'weekly'),
    ('main.packages', '0.9', 'weekly'),
    ('main.gallery', '0.9', 'weekly'),
    ('main.testimonials', '0.7', 'monthly'),
    ('main.about', '0.8', 'monthly'),
    ('main.contact', '0.8', 'monthly'),
    ('main.faq', '0.7', 'monthly'),
    ('main.tour_question', '0.7', 'monthly'),
    ('main.service_page', '0.9', 'monthly'),
    ('main.tips_what_to_wear', '0.6', 'yearly'),
    ('main.tips_best_video', '0.6', 'yearly'),
    ('main.tips_holiday_on_film', '0.6', 'yearly'),
    ('main.partners', '0.6', 'monthly'),
    ('main.booking_terms', '0.4', 'yearly'),
    ('main.privacy', '0.3', 'yearly'),
)


def _day(value):
    return (value or utc_now()).strftime('%Y-%m-%d')


def indexable_urls():
    """Every indexable public page as (path, lastmod, priority, changefreq)."""
    # A date is given only where one is known (a package's or a film's last change). A fixed page that
    # claimed today's date every day would teach Google to ignore every date in the list.
    # The films and stories pages say "Nothing here yet" until there is something to show. An empty page
    # in the list teaches a search engine the site is thin, so each joins the list with its first entry.
    empty = set()
    if not Video.get_recent_videos(limit=1):
        empty.add('main.gallery')
    if not Testimonial.get_recent_testimonials(limit=1):
        empty.add('main.testimonials')
    pages = [(url_for(endpoint), None, priority, freq) for endpoint, priority, freq in STATIC_PAGES
             if endpoint not in empty]
    for package in Package.get_active_packages():
        pages.append((url_for('main.package_detail', package_id=package.id),
                      _day(package.updated_at), '0.8', 'weekly'))
    for video in Video.query.order_by(Video.created_at.desc()).all():
        pages.append((url_for('main.video_detail', video_id=video.id),
                      _day(video.updated_at), '0.6', 'monthly'))
    return pages


@seo_bp.route('/sitemap.xml')
def sitemap():
    root = site_root()
    pages = [{'loc': root + path, 'lastmod': lastmod, 'priority': priority, 'changefreq': freq}
             for path, lastmod, priority, freq in indexable_urls()]
    response = make_response(render_template('sitemap.xml', pages=pages))
    response.headers['Content-Type'] = 'application/xml'
    return response


@seo_bp.route(f'/{INDEXNOW_KEY}.txt')
def indexnow_key():
    """The IndexNow key file: the key and nothing else."""
    response = make_response(INDEXNOW_KEY)
    response.headers['Content-Type'] = 'text/plain'
    return response


def _google_ownership_file(name):
    def answer():
        response = make_response(f'google-site-verification: {name}')
        response.headers['Content-Type'] = 'text/html; charset=utf-8'
        return response
    return answer


for _name in GOOGLE_OWNERSHIP_FILES:
    seo_bp.add_url_rule(f'/{_name}', f'google_ownership_{_name.split(".")[0]}', _google_ownership_file(_name))


@seo_bp.route('/robots.txt')
def robots():
    lines = ['User-agent: *', 'Allow: /']
    lines += [f'Disallow: {path}' for path in ROBOTS_DISALLOW]
    lines += ['', f'Sitemap: {site_root()}/sitemap.xml', '']
    response = make_response('\n'.join(lines))
    response.headers['Content-Type'] = 'text/plain'
    return response
