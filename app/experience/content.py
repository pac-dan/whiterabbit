"""The owner's single content manifest. Paths are relative to Flask static/.

Drop files in static/experience/media/, then replace the relevant src=None.
Database package/video/testimonial copy stays managed by the existing admin.
"""
from copy import deepcopy

VERSION = 'crew-1'

# Where every printed sticker link (/s/<code>) sends people. Change it here only.
STICKER_TARGET = '/'
# The scroll film lives in public/media so the CDN serves it (it is too big for the app).
FILM = '/media/crew-journey-720-v1.mp4'
FILM_MOBILE = '/media/crew-journey-540-v1.mp4'
FILM_HD = '/media/crew-journey-1080-v1.mp4'

EXPERIENCE = {
    'journey': {
        'mode': 'video',  # 'procedural' restores the previous terrain/rider engine.
        'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
        'poster': 'experience/media/crew-stop-1.webp',
        'town_poster': 'experience/media/crew-stop-6.webp',
        'fps': 30,
        # Progress spans hero top to town arrival, independently of later content.
        'cues': [[0, 0], [.25, 0], [.42, .15], [.80, .72], [1, .995], [1.1, .995]],
        # object-position X percentages keep the rider in frame on narrow screens.
        'framing': [[0, 62], [.16, 62], [.17, 34], [.24, 34], [.25, 55], [.34, 55], [.35, 50],
                    [.52, 50], [.53, 50], [.72, 50], [.73, 50], [.81, 50], [.82, 72], [1, 72]],
        # The seven stops. Each is one shot of the owners' Bansko film, cut by
        # scripts/build_crew_journey.py, which prints these start and end times.
        'stops': [
            {'id': 'arriving', 'title': 'Ride with the crew.',
             'lines': ['Coffee first. Then we head up together.'], 'map_label': 'Arriving',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-1.webp',
                      'start': 0.04, 'end': 3.44, 'standin': False}},
            {'id': 'gear', 'title': 'Strap in.',
             'lines': ['Bring your board. We bring the cameras.'], 'map_label': 'Gear',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-2.webp',
                      'start': 3.54, 'end': 5.19, 'standin': False}},
            {'id': 'ride-up', 'title': 'Nobody rides alone.',
             'lines': ['Meet whoever else is riding that day.'], 'map_label': 'The ride up',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-3.webp',
                      'start': 5.29, 'end': 7.19, 'standin': False}},
            {'id': 'top', 'title': 'The whole mountain opens up.',
             'lines': ['Pick your line. We follow.'], 'map_label': 'The top',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-4.webp',
                      'start': 7.29, 'end': 11.09, 'standin': False}},
            {'id': 'run', 'title': 'This is the part we film.',
             'lines': ['Follow-cam right behind you.'], 'map_label': 'The run',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-5.webp',
                      'start': 11.19, 'end': 15.19, 'standin': False}},
            {'id': 'back-in-town', 'title': 'Last run of the day.',
             'lines': ['Then food, live music and an open mic in town.'], 'map_label': 'Back in town',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-6.webp',
                      'start': 15.29, 'end': 17.19, 'standin': False}},
            {'id': 'book', 'title': 'Want the cameras on you?',
             'lines': ['Pick a film day.'], 'map_label': 'Book',
             'button': 'See packages', 'packages': True,
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-stop-7.webp',
                      'start': 17.29, 'end': 21.09, 'standin': False}},
        ],
    },
    'hero': {
        'headline': 'Coffee first. Then the mountain.',
        'subline': 'A crew in Bansko. Ride, film, eat and hear live music with us.',
        'button': 'Come for coffee', 'button_href': '#coffee',
        'message_button': 'Message us',
        'background_video': {'type': 'video', 'src': None, 'poster': None},
    },
    # The free morning meetup: the way in to everything else. 'status' is shown under
    # the line; clear it ('') once the meetup runs every day.
    'coffee': {'title': 'Free coffee. Every morning.', 'place': 'Sky Bansko',
               'line': 'Meet the crew, find someone to ride with and hear what is on tonight.',
               'status': 'Starting this season. Message us and we will tell you the first morning.',
               'button': 'Tell us you are coming', 'subject': 'Morning coffee',
               'image': 'experience/media/crew-stop-3.webp'},
    'rider': {'type': 'model', 'src': None, 'scale': 1.0, 'animation': None,
              'height': 2.5, 'board_node': 'Snowboard', 'poses': None},
    'beats': [
        {'label': '4K follow-cam', 'media': {'type': 'video', 'src': None}},
        {'label': 'Wide shots', 'media': {'type': 'video', 'src': None}},
        {'label': 'Edited for you', 'media': {'type': 'image', 'src': None}},
    ],
    'ring': {
        'title': 'Recent edits', 'source': 'videos', 'count': 12,
        'cards': [{'title': f'Your next great run / {i:02}',
                   'tags': 'Bansko / Snowboard films',
                   'media': {'type': 'video', 'src': None}, 'link': None}
                  for i in range(1, 13)],
    },
    'gates': {'title': 'Find your line.', 'media': [
        {'type': 'image', 'src': f'experience/media/moments/moment-{i}.webp'} for i in (1, 3, 5)]},
    'portal': {'title': 'A run worth reliving.', 'media': {'type': 'image', 'src': None}},
    'finale': {'headline': 'See you at coffee.', 'button': 'Come for coffee',
               'subline': 'Free, every morning at Sky Bansko.'},
    'arrival': {'headline': 'Back in Bansko.', 'subline': 'The run ends. The feeling stays.'},
    # One day with the crew, morning to night. DRAFT wording: the owners approve every line.
    'crew': {'title': 'One day with the crew.',
             'subline': 'Come for one part, or stay for all of it.',
             'button': 'Ask what is on this week', 'subject': 'What is on this week',
             'items': [
                 {'when': 'Morning', 'name': 'Coffee', 'line': 'Free at Sky Bansko. Meet the crew and whoever is riding.'},
                 {'when': 'Day', 'name': 'Ride', 'line': 'Head up together. Skiers and snowboarders welcome.'},
                 {'when': 'Day', 'name': 'Film', 'line': 'Follow-cam on your runs. A film to keep.'},
                 {'when': 'Evening', 'name': 'Eat', 'line': 'Back in town for food with the crew.'},
                 {'when': 'Night', 'name': 'Music', 'line': 'Live music and an open mic at Sky Bansko and Tipsy Bar.'},
             ]},
    # Bansko businesses. Add {'name': ..., 'kind': ...} only once a business has agreed to be named.
    'locals': {'title': 'Run a place in Bansko?',
               'line': 'Our guests eat, drink and gear up somewhere every day. We would rather send them to you.',
               'button': 'Work with us',
               'partners': [{'name': 'Sky Bansko', 'kind': 'Coffee, food and live music'},
                            {'name': 'Tipsy Bar', 'kind': 'Live music'}]},
    'films': {'title': 'Feel every turn.', 'subline': 'Real days on the mountain in Bansko.',
              'note': 'Moments from our own crew film. Client films join the collection as they are made.',
              'concept': {'title': 'A day with the crew', 'label': 'Momentum Crew film',
                          'poster': 'experience/media/crew-stop-1.webp',
                          'src': FILM},
              'moments': [
                  {'title': 'Right behind you', 'start': 0.3, 'poster': 'experience/media/moments/crew-moment-1.webp'},
                  {'title': 'Strap in', 'start': 3.6, 'poster': 'experience/media/moments/crew-moment-2.webp'},
                  {'title': 'Top of the lift', 'start': 5.4, 'poster': 'experience/media/moments/crew-moment-3.webp'},
                  {'title': 'Follow-cam', 'start': 12.2, 'poster': 'experience/media/moments/crew-moment-4.webp'},
                  {'title': 'Last run', 'start': 18.4, 'poster': 'experience/media/moments/crew-moment-5.webp'},
              ],
              'missing_poster_label': 'Film preview unavailable'},
    'labels': {'location': 'Bansko, Bulgaria', 'range': 'Pirin mountains',
               'scroll': 'Scroll to drop in', 'drop': 'Leave a little more than tracks.',
               'loading': 'Finding your line', 'placeholder': 'Footage slot',
               'empty_package': 'Package coming soon', 'empty_package_note': 'Something worth waiting for.',
               'empty_review': 'Your story starts on the mountain.',
               'collection_caption': 'A few seconds. A whole feeling.'},
    'chapters': ['The opening', 'The day', 'The films', 'Packages', 'Come for coffee'],
}


def build_experience(videos, packages, gallery_url, package_url):
    """Copy before resolving DB content so requests never mutate the manifest."""
    data = deepcopy(EXPERIENCE)
    cards = data['ring']['cards']
    count = max(8, min(12, int(data['ring']['count'])))
    data['ring']['count'] = count
    resolved = []
    for i in range(count):
        card = deepcopy(cards[i] if i < len(cards) else cards[i % len(cards)])
        if data['ring']['source'] == 'videos' and videos:
            video = videos[i % len(videos)]
            card['title'] = video.title
            card['tags'] = ' / '.join(filter(None, [video.location_tag, video.style_tag, video.rider_level]))
            card['link'] = card.get('link') or (f'https://www.youtube.com/watch?v={video.youtube_id}' if video.youtube_id else gallery_url)
        card['link'] = card.get('link') or gallery_url
        card['placeholder'] = f'experience/placeholders/ring-{i+1:02}.webp'
        resolved.append(card)
    data['ring']['cards'] = resolved
    # A supplied concept film is labelled honestly; DB entries are never duplicated
    # to pad a carousel. Seeded YouTube artwork is not presented as client imagery.
    concept = data['films']['concept']
    films = [dict(title=m['title'], tags=concept['label'],
                  poster=m['poster'], src=concept['src'], start=m['start'], youtube_id=None,
                  link=gallery_url, concept=True, fallback=concept['poster'], missing=False)
             for m in data['films']['moments']]
    for i, video in enumerate(videos):
        override = cards[i % len(cards)].get('media', {})
        poster = override.get('poster') or (override.get('src') if override.get('type') == 'image' else None)
        custom = video.thumbnail_url
        if not poster and custom and 'img.youtube.com' not in custom:
            poster = custom
        # Keep unillustrated/seeded entries on the existing gallery page, rather
        # than dressing them with unrelated imagery and implying client work.
        if not poster and not override.get('src'):
            continue
        fallback = 'images/hero_2.jpg' if i % 2 else 'images/hero_1.jpg'
        films.append(dict(title=video.title, tags=' / '.join(filter(None,[video.location_tag,video.style_tag])),
                          poster=poster or fallback, fallback=fallback, missing=not bool(poster),
                          src=override.get('src') if override.get('type') == 'video' else None,
                          youtube_id=video.youtube_id, link=f'{gallery_url}/{video.id}', concept=False))
    data['films']['cards'] = films
    data['packages'] = [dict(name=p.name, price=float(p.price), duration=p.duration,
                            duration_text=p.duration_text, features=p.feature_list[:3], link=package_url(p.id)) for p in packages]
    return data
