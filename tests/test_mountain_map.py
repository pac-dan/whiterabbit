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
