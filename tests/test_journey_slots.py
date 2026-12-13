"""Every journey stop plays one shot of the owners' own Bansko film."""
import struct
from pathlib import Path

from app.experience.content import EXPERIENCE

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'app' / 'static'
PUBLIC = ROOT / 'public'
FILMS = {
    '/media/crew-journey-1080-v3.mp4',
    '/media/crew-journey-720-v3.mp4',
    '/media/crew-journey-540-v3.mp4',
}
# The app answers at most about 4.5 MB per request on Vercel; bigger films must be on the CDN.
APP_LIMIT = 4_000_000


def stops():
    return EXPERIENCE['journey']['stops']


def media_file(rel):
    base = PUBLIC if rel.startswith('/') else STATIC
    path = (base / rel.lstrip('/')).resolve()
    assert base.resolve() in path.parents, rel
    return path


def mp4_seconds(path):
    """Duration from the MP4 movie header (mvhd), stdlib only."""
    data = path.read_bytes()
    at = data.find(b'mvhd')
    assert at > 0, path
    version = data[at + 4]
    if version == 1:
        scale, length = struct.unpack('>IQ', data[at + 24:at + 36])
    else:
        scale, length = struct.unpack('>II', data[at + 16:at + 24])
    return length / scale


def test_every_slot_file_exists():
    for stop in stops():
        clip = stop['clip']
        for key in ('src', 'mobile_src', 'hd_src', 'poster'):
            assert media_file(clip[key]).is_file(), (stop['id'], key, clip[key])


def test_no_slot_is_a_stand_in():
    assert all(stop['clip']['standin'] is False for stop in stops())


def test_slots_use_only_the_crew_film():
    for stop in stops():
        clip = stop['clip']
        for key in ('src', 'mobile_src', 'hd_src'):
            assert clip[key] in FILMS, (stop['id'], key)
        assert clip['poster'].endswith('.webp'), stop['id']


def test_start_is_below_end_and_inside_the_film():
    for stop in stops():
        clip = stop['clip']
        assert 0 <= clip['start'] < clip['end'], stop['id']
        for key in ('src', 'mobile_src', 'hd_src'):
            length = mp4_seconds(media_file(clip[key]))
            assert clip['end'] <= length, (stop['id'], key, clip['end'], length)


def test_stops_follow_each_other_without_overlap():
    ends = 0
    for stop in stops():
        assert stop['clip']['start'] >= ends, stop['id']
        ends = stop['clip']['end']


def test_nothing_too_big_for_the_app_is_under_static():
    big = [p.name for p in STATIC.rglob('*') if p.is_file() and p.stat().st_size > APP_LIMIT]
    assert big == []


def test_public_media_holds_exactly_the_crew_films():
    films = {'/media/' + p.name for p in (PUBLIC / 'media').iterdir()}
    assert films == FILMS


def framing_at(share):
    points = EXPERIENCE['journey']['framing']
    for (a, b), (c, d) in zip(points, points[1:]):
        if share <= c:
            return b + (d - b) * (share - a) / (c - a)
    return points[-1][1]


def test_the_film_length_on_record_is_the_real_one():
    journey = EXPERIENCE['journey']
    for film in sorted(FILMS):
        assert abs(mp4_seconds(media_file(film)) - journey['duration']) < .05, film


def test_the_picture_does_not_slide_sideways_inside_a_shot():
    """Framing is set per shot: it must hold still from a stop's first frame to its last."""
    journey = EXPERIENCE['journey']
    for stop in stops():
        clip = stop['clip']
        first, last = (framing_at(clip[key] / journey['duration']) for key in ('start', 'end'))
        assert first == last, (stop['id'], first, last)


def test_the_feel_settings_are_in_range():
    journey = EXPERIENCE['journey']
    assert 0 <= journey['box_dip'] <= .9
    assert 0 <= journey['box_peak'] <= 1
    assert 0 <= journey['glide'] <= 1
