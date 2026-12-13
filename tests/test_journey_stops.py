"""The seven journey stops of GAPS.md G-03, in order, with every field."""
from app.experience.content import EXPERIENCE

EXPECTED = [
    ('crew', 'Crew'),
    ('ride', 'Ride'),
    ('film', 'Film'),
    ('meet-up', 'Meet up'),
    ('music', 'Music'),
]
# One word and one line per stop (Dan, 11 Dec 2026): the day, said over the film.
CARDS = [
    ('Crew', 'A snowboard crew in Bansko. Anyone who rides is welcome.'),
    ('Ride', 'We head up together. Free, with your own lift pass.'),
    ('Film', 'On a film day we follow your runs with the camera.'),
    ('Meet up', 'Last run, then drinks with the crew at Tipsy Bar.'),
    ('Music', 'Live music and an open mic at Sky Bansko and Tipsy Bar.'),
]
STOP_FIELDS = {'id', 'title', 'lines', 'map_label', 'clip'}
CLIP_FIELDS = {'src', 'mobile_src', 'poster', 'start', 'end', 'standin'}


def stops():
    return EXPERIENCE['journey']['stops']


def test_exactly_seven_stops_in_order():
    assert [(s['id'], s['map_label']) for s in stops()] == EXPECTED


def test_every_stop_has_every_field():
    for stop in stops():
        assert STOP_FIELDS <= set(stop), stop['id']
        assert isinstance(stop['title'], str) and stop['title'].strip(), stop['id']
        assert isinstance(stop['lines'], list) and stop['lines'], stop['id']
        assert all(isinstance(line, str) and line.strip() for line in stop['lines']), stop['id']
        assert CLIP_FIELDS <= set(stop['clip']), stop['id']
        clip = stop['clip']
        for key in ('src', 'mobile_src', 'poster'):
            assert isinstance(clip[key], str) and clip[key], (stop['id'], key)
        assert isinstance(clip['start'], (int, float)), stop['id']
        assert isinstance(clip['end'], (int, float)), stop['id']
        assert isinstance(clip['standin'], bool), stop['id']


def test_card_wording_matches_gaps_g04():
    assert [(s['title'], s['lines'][0]) for s in stops()] == CARDS
    # The public page sells nothing (Dan, 10 Dec 2026): no stop carries a button or a package list.
    assert all('button' not in s and not s.get('packages') for s in stops())


def test_stop_ids_are_unique():
    ids = [s['id'] for s in stops()]
    assert len(ids) == len(set(ids))


def test_clips_run_in_film_order_without_overlap():
    clips = [s['clip'] for s in stops()]
    assert all(c['start'] < c['end'] for c in clips)
    assert all(a['end'] < b['start'] for a, b in zip(clips, clips[1:]))
    # The whole 21 second film is used, start to finish.
    assert clips[0]['start'] < 0.1 and clips[-1]['end'] > 21
