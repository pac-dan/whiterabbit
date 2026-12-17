"""The mountain map page: runs by number from the built data, the crew spot
staff pick in admin, and the data file itself."""
from app import db
from app.models.crew_spot import CrewSpot
from app.services import mountain_map


def test_data_file_has_numbered_runs_with_real_heights():
    data = mountain_map.map_data()
    assert len(data['runs']) >= 15 and len(data['lifts']) >= 10
    for run in data['runs']:
        assert run['ref'] and run['name'] and run['colour'] in ('green', 'blue', 'red', 'black')
        assert 900 < run['bottomM'] < run['topM'] < 2700 and run['lengthM'] > 100
        assert all(len(part['pts']) >= 2 for part in run['parts'])
    assert 'OpenStreetMap' in data['credit']


def test_map_page_lists_every_run_and_says_what_it_is_not(client):
    page = client.get('/map')
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert html.count('data-run="') == len(mountain_map.runs())
    assert 'id="map-locate"' in html and 'Where am I?' in html
    assert 'It is not for navigation or safety.' in html and 'OpenStreetMap' in html
    assert 'data-map-spot' not in html
    assert "geolocation 'self'" in page.headers.get('Feature-Policy', "geolocation 'self'")


def test_map_is_in_the_menu(client):
    assert 'href="/map"' in client.get('/faq').get_data(as_text=True)


def test_staff_set_and_clear_the_crew_spot(client, admin_user):
    from tests.test_functional_admin import login
    assert client.get('/admin/crew-spot').status_code in (302, 401, 403)
    login(client, admin_user)
    client.post('/admin/crew-spot', data={'run_ref': '5', 'note': 'Laps from 10:30.'})
    html = client.get('/map').get_data(as_text=True)
    assert 'Crew spot today: Run 5.' in html and 'Laps from 10:30.' in html and '"ref": "5"' in html
    client.post('/admin/crew-spot', data={'run_ref': 'not-a-run', 'note': 'x'})
    assert CrewSpot.current() is None
    assert 'data-map-spot' not in client.get('/map').get_data(as_text=True)


def test_the_painted_mountain_and_its_places_are_built(client):
    """The ground picture, the forest, the buildings and the peak names the 3D view loads."""
    import json
    terrain = mountain_map.DATA.parent
    for name in ('bansko-surface-2048.webp', 'bansko-surface-1024.webp', 'bansko-forest.png'):
        assert (terrain / name).stat().st_size > 20000, name
    places = json.loads((terrain / 'bansko-places.json').read_text(encoding='utf-8'))
    assert {'Vihren', 'Todorka'} <= {peak['name'] for peak in places['peaks']}
    assert len(places['buildings']) % 6 == 0 and len(places['buildings']) > 6000
    assert places['towns'][0]['name'] == 'Bansko' and 'OpenStreetMap' in places['credit']
    html = client.get('/map').get_data(as_text=True)
    for name in ('bansko-surface-2048.webp', 'bansko-forest.png', 'bansko-places.json', 'bansko-height.bin'):
        assert name in html
        assert client.get(f'/static/experience/terrain/{name}').status_code == 200


def _metres(a, b):
    import math
    kx = 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * 110540)


def test_the_ski_road_reaches_the_gondola_station_in_town():
    """Run 17 is ridden all the way to the gondola base (Dan, 17 Dec 2026); the map used to stop 2 km short."""
    from app.services.mountain_map import map_data
    data = map_data()
    base = next(lift for lift in data['lifts'] if lift['name'] == 'Bansko to Chalin Valog')['bottom']
    road = next(run for run in data['runs'] if run['ref'] == '17')
    assert min(_metres(p, base) for part in road['parts'] for p in part['pts']) < 40
    assert road['bottomM'] < 1000 and road['lengthM'] > 5500


def test_no_run_has_a_loose_end():
    """Every piece of a run ends on another piece, a neighbouring run, or a lift station (within 15 m)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
    from build_piste_map import off_line
    from app.services.mountain_map import map_data
    data = map_data()
    stations = [lift[end] for lift in data['lifts'] for end in ('bottom', 'top')]
    pieces = [(run['ref'], i, part['pts']) for run in data['runs'] for i, part in enumerate(run['parts'])]
    loose = []
    for ref, i, pts in pieces:
        for end in (pts[0], pts[-1]):
            near = min([off_line(end, other)[0] for r, j, other in pieces if (r, j) != (ref, i)] + [_metres(end, s) for s in stations])
            if near > 15:
                loose.append((ref, end, round(near)))
    assert not loose, loose
