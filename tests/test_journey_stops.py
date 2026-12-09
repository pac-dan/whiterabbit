"""The seven journey stops of GAPS.md G-03, in order, with every field."""
from app.experience.content import EXPERIENCE

EXPECTED = [
    ('arriving', 'Meet'),
    ('top', 'The top'),
    ('run', 'The run'),
    ('book', 'Film day'),
]
CARDS = [
    ('Ride with the crew.', 'Meet at Sky Bansko. Head up together.'),
    ('The whole mountain opens up.', 'Pick your own line. Ride at your own pace.'),
    ('Want it on film?', 'We ride behind you with the camera.'),
    ('Take the day home.', 'Book a film day.'),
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
    assert stops()[-1]['button'] == 'See packages'


def test_stop_ids_are_unique():
    ids = [s['id'] for s in stops()]
    assert len(ids) == len(set(ids))


def test_run_stop_has_the_longest_clip():
    lengths = {s['id']: s['clip']['end'] - s['clip']['start'] for s in stops()}
    assert max(lengths, key=lengths.get) == 'run'
