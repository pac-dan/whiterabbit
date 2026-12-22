"""The owner's single content manifest. Paths are relative to Flask static/.

Drop files in static/experience/media/, then replace the relevant src=None.
Database package/video/testimonial copy stays managed by the existing admin.
"""
from copy import deepcopy

VERSION = 'crew-23'

# Where every printed sticker link (/s/<code>) sends people. Change it here only.
STICKER_TARGET = '/map'   # a scanned sticker opens the 3D map (17 Dec 2026)
# The home film lives in public/media so the CDN serves it (it is too big for the app).
FILM = '/media/crew-film-720-v1.mp4'
FILM_MOBILE = '/media/crew-film-540-v1.mp4'
FILM_HD = '/media/crew-film-1080-v1.mp4'

EXPERIENCE = {
    'journey': {
        'mode': 'video',  # 'procedural' restores the previous terrain/rider engine.
        'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
        'poster': 'experience/media/crew-film-stop-1.webp',
        'town_poster': 'experience/media/crew-stop-6.webp',
        'fps': 60,
        # Progress spans hero top to town arrival, independently of later content.
        'cues': [[0, 0], [.25, 0], [.42, .15], [.80, .72], [1, .995], [1.1, .995]],
        # The film is upright and shown whole, so it stays centred in its frame.
        'framing': [[0, 50], [1, 50]],
        # The day, in five stops over the owners' Bansko film. Each stop plays one or two
        # shots as the page scrolls; the times come from scripts/build_crew_journey.py.
        # 'title' is the one big word; 'when' is the small label over it.
        'stops': [
            {'id': 'crew', 'title': 'Crew', 'when': 'Who we are',
             'lines': ['A snowboard crew in Bansko. Anyone who rides is welcome.'], 'map_label': 'Crew',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-film-stop-1.webp',
                      'start': 0.04, 'end': 7.0, 'standin': False}},
            {'id': 'ride', 'title': 'Ride', 'when': 'What we do',
             'lines': ['We head up together. Free, with your own lift pass.'], 'map_label': 'Ride',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-film-stop-2.webp',
                      'start': 7.1, 'end': 11.6, 'standin': False}},
            {'id': 'film', 'title': 'Film', 'when': 'Day',
             'lines': ['On a film day we follow your runs with the camera.'], 'map_label': 'Film',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-film-stop-3.webp',
                      'start': 11.7, 'end': 18.72, 'standin': False}},
            {'id': 'meet-up', 'title': 'Meet up', 'when': 'Evening',
             'lines': ['Last run, then drinks with the crew at Tipsy Bar.'], 'map_label': 'Meet up',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-film-stop-4.webp',
                      'start': 18.82, 'end': 21.24, 'standin': False}},
            {'id': 'music', 'title': 'Music', 'when': 'Night',
             'lines': ['Live music and an open mic at Sky Bansko and Tipsy Bar.'], 'map_label': 'Music',
             'clip': {'src': FILM, 'mobile_src': FILM_MOBILE, 'hd_src': FILM_HD,
                      'poster': 'experience/media/crew-film-stop-5.webp',
                      'start': 21.34, 'end': 23.53, 'standin': False}},
        ],
    },
    'hero': {
        # DRAFT wording (Dan, 12 Dec 2026): layout first, the words get their own pass.
        'headline': 'Join the crew.',
        # The same headline as it is set on the page: one line each.
        'headline_lines': ['Join the crew.'],
        'scroll': 'See what we do', 'cue': 'Scroll',
        'subline': 'In Bansko with nobody to ride with? Ride with us.',
        'button': 'Ride with us', 'button_href': '#ride',
        'message_button': 'Message us',
        'background_video': {'type': 'video', 'src': None, 'poster': None},
        # Four facts under the headline. Each one is already said elsewhere on the page.
        # DRAFT: the owners swap in real numbers (mornings run, riders met) when they have them.
        'proof': [{'big': 'Free', 'small': 'to ride with us'},
                  {'big': 'Every morning', 'small': 'we meet at Sky Bansko'},
                  {'big': '5', 'small': 'parts to the day'},
                  {'big': '2', 'small': 'of us, Dan and Kevin'}],
        'coordinates': '41\u00b0 50\u2032 N, 23\u00b0 29\u2032 E',
    },
    # The morning meetup: the way in to everything else. 'status' is shown under
    # the line; clear it ('') once the meetup runs every day.
    'coffee': {'label': 'Put your name down', 'title': 'Ride with us.', 'place': 'Mornings at Sky Bansko. Tipsy Bar after.',
               'line': 'Meet us at Sky Bansko, then take the gondola up together. Riding with the crew is free; bring your own lift pass.',
               'talk_label': 'Or talk to us', 'talk_link': 'All the ways to reach us',
               'status': 'Leave your name and we will message you where and when the next meet is.',
               'button': 'Ride with us', 'subject': 'Ride with us',
               'news': 'Send me crew news: meetups, music nights and new films.',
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
    'gates': {'title': 'Pick your line.', 'media': [
        {'type': 'image', 'src': f'experience/media/moments/moment-{i}.webp'} for i in (1, 3, 5)]},
    'portal': {'title': 'A run worth reliving.', 'media': {'type': 'image', 'src': None}},
    'finale': {'label': 'Join in', 'headline': 'Come ride with us.', 'button': 'Ride with us',
               'subline': 'Tell us when you are in Bansko, so we know who is coming.'},
    # How people reach the crew. The number is the one on the Contact page; Dan to confirm it takes WhatsApp.
    'contact': {'phone': '+353873684392', 'phone_shown': '+353 87 368 4392'},
    'arrival': {'headline': 'Back in Bansko.', 'subline': 'The run ends. The feeling stays.'},
    # One day with the crew, morning to night. DRAFT wording: the owners approve every line.
    'crew': {'title': 'One day with the crew.',
             'subline': 'Come for one part, or stay for all of it.',
             'button': 'Ask what is on this week', 'subject': 'What is on this week',
             'items': [
                 {'when': 'Who we are', 'name': 'Crew', 'line': 'A snowboard crew in Bansko. Anyone who rides is welcome.'},
                 {'when': 'What we do', 'name': 'Ride', 'line': 'We head up together. Free, with your own lift pass.'},
                 {'when': 'Day', 'name': 'Film', 'line': 'On a film day we follow your runs with the camera.'},
                 {'when': 'Evening', 'name': 'Meet up', 'line': 'Last run, then drinks with the crew at Tipsy Bar.'},
                 {'when': 'Night', 'name': 'Music', 'line': 'Live music and an open mic at Sky Bansko and Tipsy Bar.'},
             ]},
    # Bansko businesses. Add {'name': ..., 'kind': ...} only once a business has agreed to be named.
    'locals': {'label': 'For Bansko businesses', 'title': 'Run a place in Bansko?',
               'line': 'Our riders eat, drink and gear up somewhere every day. We would rather send them to you.',
               'button': 'Work with us',
               'partners_label': 'Where you will find us',
               'partners': [{'name': 'Tipsy Bar', 'kind': 'Drinks after the last run, live music'},
                            {'name': 'Sky Bansko', 'kind': 'Morning coffee, food and live music'}]},
    'films': {'label': 'The films', 'title': 'Watch a day with us.', 'subline': 'Filmed on the mountain in Bansko.',
              # The headline as it is set: two words each side of the film window.
              'title_sides': [['Watch', 'a day'], ['with', 'us.']], 'window': 'Play the film', 'more': 'See all the films',
              'note': 'Clips from this winter in Bansko.',
              'concept': {'title': 'A day with the crew', 'label': 'Momentum Crew film',
                          'poster': 'experience/media/crew-stop-1.webp',
                          'src': FILM},
              # The carousel: short clips the crew shot this winter (cut by the run ledger's clips.sh, 17 Dec 2026).
              # Each plays on its own in the middle of the carousel. 'moments' is the name older code reads.
              'moments': [
                  {'title': title, 'start': 0, 'src': f'/media/clips/{name}-v1.mp4',
                   'poster': f'experience/media/clips/{name}.webp'}
                  for name, title in (('street-laps', 'Street laps'), ('storm-day', 'Storm day'),
                                      ('first-tracks', 'First tracks'), ('main-road', 'Down the main road'),
                                      ('town-snow', 'Town under snow'), ('tree-run', 'Tree run'),
                                      ('powder-line', 'Powder line'), ('no-strap', 'No-strap trick'),
                                      ('night-snow', 'Night snow'))],
              'missing_poster_label': 'Film preview unavailable'},
    # The moving strip of brand logos under the films (Dan, 22 Dec 2026). One line per brand: the file sits in
    # app/static/images/brands as a light logo on a clear background; w and h are its shape, not its size on the page.
    'brands': {'label': 'Riding with',
               'items': [
                   {'name': 'Now Coco', 'href': 'https://www.drinknowcoco.com/', 'logo': 'images/brands/now-coco.svg', 'w': 123, 'h': 40},
                   {'name': 'Sky Bansko', 'href': 'https://skybansko.com/', 'logo': 'images/brands/sky-bansko.svg', 'w': 98, 'h': 98},
                   {'name': 'ButterMasterr', 'href': 'https://buttermasterr.com/', 'logo': 'images/brands/buttermasterr.png', 'w': 227, 'h': 220},
                   {'name': 'K2 Snowboarding', 'href': 'https://k2snow.com/', 'logo': 'images/brands/k2.svg', 'w': 67, 'h': 40},
               ]},
    # The 3D map of the runs and lifts (the /map page), shown as a way in from the homepage.
    'mountain': {'label': 'The map', 'title': 'Find us up there.',
                 # The headline as it is set: pinned to the two edges of the picture.
                 'title_sides': [['Find', 'us'], ['up', 'there.']],
                 'line': 'Every run and lift in 3D. We pin where the crew is riding, and Where am I puts you on the map too.',
                 'button': 'Open the map', 'members': 'Sign in to see who is riding',
                 'limit': 'Our own drawing from open map data. It is for finding your friends, not for safety.',
                 'image': 'experience/media/bansko-map.webp'},
    # Where the crew meets, said to riders (Dan, 12 Dec 2026). 'locals' above stays the wording for businesses.
    'meet': {'label': 'Where we meet', 'title': 'Meet up after.',
             'line': 'Mostly at Tipsy Bar and Sky Bansko. Some days it is up on the mountain, so ask us where.',
             'link': 'Ask where today',
             'places': [{'name': 'Tipsy Bar', 'facts': ['Drinks after the last run', 'Live music']},
                        {'name': 'Sky Bansko', 'facts': ['Where the morning starts', 'Food and live music']}]},
    # The pop-up on opening the home page, and the same box from the map section (Dan, 17 Dec 2026).
    # With GOOGLE_CLIENT_ID set it holds Google's button; without it, a name is enough.
    'signin': {'title': 'Sign in to see who is on the mountain.',
               'line': 'Riders out now, meetups and trick spots are for members. It is free.',
               'google_note': 'One tap with your Google account. We keep your name and email, nothing else.',
               'name_label': 'Your name', 'email_label': 'Your email', 'code_label': "Today's crew code", 'join': 'Join the crew map',
               'later': 'Not now', 'privacy': 'Privacy'},
    'wordmark': 'Momentum Crew',
    # The page for Bansko businesses (/partners). DRAFT wording, rewritten 12 Dec 2026 from the claims the page
    # already made. It sells nothing: no figures, no terms. 'locals' above holds its label, title and first line.
    'business': {
        'title_sides': [['Run a place'], ['in Bansko?']],
        'facts': ['Bars and restaurants', 'Hotels and chalets', 'Rental shops'],
        'image': 'experience/media/crew-stop-6.webp',
        'image_alt': 'A rider above Bansko, with the town in the valley below',
        'gets': {'label': 'What you get', 'title': 'Be where we meet.',
                'line': 'Our meetups, our films and our mountain map all need places. Yours can be one of them.',
                'rows': [
                    {'name': 'Riders', 'when': 'Through your door', 'line': 'Our meetups happen at the places we work with.'},
                    {'name': 'The film', 'when': 'Named and tagged', 'line': 'Your place is in the crew films, named and tagged when they are posted.'},
                    {'name': 'The map', 'when': 'Your name on the mountain', 'line': 'A spot on our 3D mountain map can carry your name.'},
                    {'name': 'Clips', 'when': 'Yours to post', 'line': 'Short clips of your place to use on your own pages.'},
                ]},
        'already': {'label': 'Already with us', 'title': 'Join these two.'},
        'how': {'label': 'How it works', 'title': 'Start with a chat.',
                'line': 'We call in, show you the films and agree what suits your place. It costs you nothing.',
                'more': 'There is no contract. If it is not working for you, we stop.'},
        'talk': {'label': 'Talk to us', 'title': 'Tell us about it.',
                 'line': 'We are in Bansko all winter and can call in to you any day.'},
    },
    # The contact page (/contact). DRAFT wording. The form saves the note for the crew (routes/main.py),
    # so the line under its title says only that. The number and the places come from 'contact' and 'meet'.
    'contact_page': {
        'label': 'Talk to us', 'title': 'Say hello.',
        'line': 'In Bansko this week, or planning a trip? Tell us when you are here.',
        'note': {'label': 'Write to us', 'title': 'Leave a note.',
                 'line': 'Tell us your dates and how you ride. One of us answers by email.',
                 'name': 'Your name', 'email': 'Your email', 'subject': 'What is it about?',
                 'message': 'Your message', 'hint': 'Your dates, how you ride, your idea',
                 'button': 'Send your message'},
        'find': {'title': 'Find us in Bansko.'},
        'follow': 'Follow the crew',
    },
    # The FAQ page. The questions and answers themselves live in app/utils/faq.py. DRAFT wording.
    'faq_page': {
        'label': 'Before you come', 'title': 'Ask us anything.',
        'line': 'Short answers about riding with the crew, film days and paying.',
        'search_label': 'Find an answer', 'search_hint': 'Try lift pass or weather',
        'groups': [
            {'key': 'crew', 'label': 'The crew', 'title': 'Ride with us.'},
            {'key': 'film', 'label': 'Film days', 'title': 'Get filmed.'},
            {'key': 'money', 'label': 'Money and dates', 'title': 'Pay or move a day.'},
        ],
        'empty_title': 'No matching answers.', 'empty_line': 'Try a different word, or ask us.',
        'more_label': 'Not here?', 'more_line': 'Ask us and one of us will answer.', 'more_link': 'Ask us directly',
    },
    # The words round the map on /map. DRAFT wording. Each line says what the map already does (PRs 22 to 32).
    'map_page': {
        'runs_label': 'Run by run',
        'does': {'label': 'What it does', 'title': 'Meet up out there.',
                 'line': 'See where you are and find each other.',
                 'rows': [
                     {'name': 'Where am I', 'when': 'On the mountain', 'line': 'Tap it and the map shows where you are. You can send your spot to a friend.'},
                     {'name': 'Crew pings', 'when': 'Find each other', 'line': 'Ping your place. Riders on the crew map see it for 30 minutes and get the way to meet you.'},
                 ]},
    },
    # The About page. DRAFT wording (12 Dec 2026) built from what Dan said the crew is for; he and Kevin approve it.
    # The day parts repeat the homepage's five words (tests keep them the same). Bios and a photo of the two of
    # them are not here yet: nothing about them is invented.
    'about': {
        'label': 'Who we are', 'title': 'Meet the crew.', 'title_sides': [['Meet'], ['the crew.']],
        'line': 'A snowboard crew in Bansko. Anyone who rides is welcome.',
        'facts': ['Free to ride with us', 'Bring your own lift pass', 'Ride at your own pace'],
        'image': 'experience/media/crew-stop-4.webp',
        'image_alt': 'Riders at the top of the lift in Bansko, with the Pirin mountains behind them',
        'who': {'label': 'Who it is for', 'title': 'Nobody to ride with?',
                'line': 'That is who the crew is for. Come on your own or bring a group, whatever your level.'},
        'day': {'label': 'How a day goes', 'title': 'Come for one part.', 'line': 'Or stay for all of it.',
                'parts': [
                    {'name': 'Ride', 'when': 'Morning', 'line': 'We head up together. Free, with your own lift pass.'},
                    {'name': 'Film', 'when': 'Day', 'line': 'On a film day we follow your runs with the camera.'},
                    {'name': 'Meet up', 'when': 'Evening', 'line': 'Last run, then drinks with the crew at Tipsy Bar.'},
                    {'name': 'Music', 'when': 'Night', 'line': 'Live music and an open mic at Sky Bansko and Tipsy Bar.'},
                ]},
        'us': {'label': 'The two of us', 'title': 'Dan and Kevin', 'title_sides': [['Dan'], ['and', 'Kevin']],
               'poster': 'experience/media/moments/crew-moment-3.webp',
               'line': 'Most mornings we are at Sky Bansko before the first lift. Come and say hello.'},
        'where': {'title': 'Find us.',
                  'mountain': {'name': 'The mountain', 'facts': ['Ping the crew on the map', "Today's crew spot"]}},
    },
    # DRAFT wording, built from what Dan said the crew is for (12 Dec 2026). He and Kevin approve it before it goes live.
    'note': {'label': 'Who we are', 'title': 'From the two of us.',
             'lines': ['Some people get to Bansko with nobody to ride with. That is who the crew is for.',
                       'Most mornings we are at Sky Bansko before the first lift. Come and say hello.'],
             'signed': 'Dan and Kevin', 'more': 'More about us'},
    # The loading box and the snow button. Both are skipped for visitors who ask for less motion.
    'look': {'loader_word': 'Bansko', 'loader_hint': 'Drag to spin', 'snow_on': 'Make it snow', 'snow_off': 'Stop the snow'},
    'labels': {'location': 'Bansko, Bulgaria', 'range': 'Pirin mountains',
               'scroll': 'Scroll to drop in', 'drop': 'Leave a little more than tracks.',
               'loading': 'Finding your line', 'placeholder': 'Footage slot',
               'empty_package': 'Package coming soon', 'empty_package_note': 'Something worth waiting for.',
               'empty_review': 'Your story starts on the mountain.',
               'collection_caption': 'A few seconds. A whole feeling.'},
    'chapters': ['The opening', 'The day', 'The films', 'The mountain', 'Join'],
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
                  poster=m['poster'], src=m.get('src') or concept['src'], start=m['start'], youtube_id=None,
                  link=gallery_url, concept=True, fallback=concept['poster'], missing=False)
             for m in data['films']['moments']]
    for i, video in enumerate(videos):
        override = cards[i % len(cards)].get('media', {})
        poster = override.get('poster') or (override.get('src') if override.get('type') == 'image' else None)
        # The film's own poster first (the admin form stores YouTube's large picture there when it exists);
        # with none, the size of YouTube's picture that every video has.
        if not poster:
            poster = video.thumbnail_url or (f'https://img.youtube.com/vi/{video.youtube_id}/hqdefault.jpg' if video.youtube_id else None)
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
