"""The three stand-in packages the catalogue starts with (GAPS.md G-03).

They are added once, when the packages table is empty, so a price or a word
the owner has changed in the admin is never put back. Every value can be
edited in the admin afterwards.
"""
from decimal import Decimal

from app import db
from app.models.package import Package


STARTER_PACKAGES = (
    {
        'name': 'Plateau Session',
        'price': Decimal('220.00'),
        'duration': 2,
        'max_riders': 4,
        'video_count': 2,
        'display_order': 1,
        'description': (
            'Meet us at the gondola. Two hours of filming from the moment we '
            'reach Banderishka Polyana.'
        ),
        'features': (
            'A 60 to 90 second edited film',
            'One vertical cut for your phone',
            '10 photos',
            'On your private film page within 3 days',
        ),
    },
    {
        'name': 'Two Days and a Night',
        'price': Decimal('650.00'),
        'duration': 6,
        'max_riders': 4,
        'video_count': 3,
        'display_order': 2,
        'description': (
            'About three hours of filming each day, and a night out in '
            'between: dinner at a mehana, then two bars, with one of us hosting.'
        ),
        'features': (
            'A 2 to 3 minute edited film',
            '2 vertical reels',
            '25 photos',
            'A teaser the next morning, everything within 5 days',
            'We pick the runs and lead you between spots',
        ),
    },
    {
        'name': 'Hosted Weekend',
        'price': Decimal('1390.00'),
        'duration': 11,
        'max_riders': 4,
        'video_count': 4,
        'display_order': 3,
        'description': (
            'Three days. We meet you the morning you arrive, show you the town, '
            'sort your rental and lift passes, ride and film with you every '
            'day, take you to dinner and on the pub crawl.'
        ),
        'features': (
            'A short highlight every evening',
            'A 3 to 5 minute trip film',
            '3 vertical reels',
            '40 photos',
            'Pub crawl tickets for your group',
            'Everything within 7 days of your last day',
        ),
    },
)


def add_starter_packages():
    """Add the three starter packages when the packages table is empty.

    Returns the number of packages added: 3 on an empty table, 0 when any
    package row already exists (active or not).
    """
    if db.session.query(Package.id).first() is not None:
        return 0
    for spec in STARTER_PACKAGES:
        values = dict(spec)
        # One feature per line: some features contain a comma.
        values['features'] = '\n'.join(spec['features'])
        db.session.add(Package(is_active=True, includes_drone=False, **values))
    db.session.commit()
    return len(STARTER_PACKAGES)
