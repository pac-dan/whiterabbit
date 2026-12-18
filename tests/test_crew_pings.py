"""Crew pings on the mountain map: join with a name, ping a place for half an hour,
link up (like a friend request), parties, closed lifts, and the staff page."""
from datetime import timedelta
from pathlib import Path

from app import db
from app.models.crew_ping import CrewPing, CrewRider, LiftState
from app.services import lift_status
from app.utils.clock import utc_now

PLATO = {'lat': 41.7605, 'lon': 23.4440}
BASE = {'lat': 41.7805, 'lon': 23.4390}


def rider(app, name):
    """A separate phone: its own cookies."""
    phone = app.test_client()
    answer = phone.post('/map/crew/join', json={'name': name, 'email': f'{name.lower().replace(" ", "")}@example.com'})
    assert answer.status_code == 200 and answer.get_json()['me']['name'] == name
    return phone


def state(phone):
    return phone.get('/map/crew.json').get_json()


def test_the_map_page_carries_the_crew_parts(client):
    html = client.get('/map').get_data(as_text=True)
    assert 'id="map-crew-open"' in html and 'id="map-crew"' in html and 'id="map-full"' in html
    assert 'mountain-crew.js' in html and '/map/crew.json' in html and '/map/crew/WHAT' in html


def test_someone_who_has_not_joined_sees_no_pings(app, client):
    rider(app, 'Kev').post('/map/crew/ping', json={**PLATO, 'kind': 'riders'})
    seen = state(client)
    assert seen['me'] is None and seen['out'] == 1 and 'pings' not in seen
    assert client.post('/map/crew/ping', json=PLATO).status_code == 403
    assert CrewPing.query.count() == 1


def test_a_name_is_needed_to_join(client):
    for bad in ['', 'K', 'x' * 25, '<b>Kev</b>']:
        assert client.post('/map/crew/join', json={'name': bad, 'email': 'bad@example.com'}).status_code == 400
    assert CrewRider.query.count() == 0


def test_a_crew_code_can_be_asked_for(app, client, monkeypatch):
    monkeypatch.setenv('CREW_CODE', 'powder')
    assert state(client)['needsCode'] is True
    assert client.post('/map/crew/join', json={'name': 'Kev', 'email': 'kev@example.com', 'code': 'wrong'}).status_code == 400
    assert client.post('/map/crew/join', json={'name': 'Kev', 'email': 'kev@example.com', 'code': 'Powder'}).status_code == 200


def test_a_ping_shows_to_other_riders_and_fades_after_half_an_hour(app):
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    sent = kev.post('/map/crew/ping', json={**PLATO, 'kind': 'riders', 'note': 'Laps on Plato'}).get_json()
    assert sent['pings'][0]['mine'] is True and sent['pings'][0]['left'] == 30
    ping = state(dan)['pings'][0]
    assert ping['name'] == 'Kev' and ping['kind'] == 'riders' and ping['note'] == 'Laps on Plato' and ping['mine'] is False
    row = CrewPing.query.one()
    row.expires_at = utc_now() - timedelta(seconds=1)
    db.session.commit()
    assert state(dan)['pings'] == []


def test_a_new_ping_replaces_the_old_one_and_a_ping_can_be_stopped(app):
    kev = rider(app, 'Kev')
    kev.post('/map/crew/ping', json={**PLATO, 'kind': 'riders'})
    after = kev.post('/map/crew/ping', json={**BASE, 'kind': 'here'}).get_json()
    assert len(after['pings']) == 1 and after['pings'][0]['kind'] == 'here' and after['pings'][0]['lat'] == BASE['lat']
    assert kev.post('/map/crew/stop').get_json()['pings'] == []


def test_a_ping_must_be_on_the_mountain(app):
    kev = rider(app, 'Kev')
    assert kev.post('/map/crew/ping', json={'lat': 53.35, 'lon': -6.26, 'kind': 'here'}).status_code == 400
    assert kev.post('/map/crew/ping', json={'lat': 'north', 'lon': 1}).status_code == 400
    assert CrewPing.query.count() == 0


def test_link_up_is_asked_then_accepted_and_makes_a_party(app):
    kev, dan, mia = rider(app, 'Kev'), rider(app, 'Dan'), rider(app, 'Mia')
    ping = kev.post('/map/crew/ping', json={**PLATO, 'kind': 'riders'}).get_json()['pings'][0]
    assert kev.post('/map/crew/link', json={'ping': ping['id']}).status_code == 404      # not your own ping
    asked = dan.post('/map/crew/link', json={'ping': ping['id']}).get_json()
    assert asked['pings'][0]['asked'] == 'asked' and asked['me']['party'] is False
    ask = state(kev)['asks']
    assert [a['name'] for a in ask] == ['Dan']
    assert dan.post('/map/crew/answer', json={'ask': ask[0]['id'], 'yes': True}).status_code == 404   # only Kev can say yes
    linked = kev.post('/map/crew/answer', json={'ask': ask[0]['id'], 'yes': True}).get_json()
    assert linked['me']['party'] is True and [m['name'] for m in linked['party']] == ['Dan'] and linked['asks'] == []
    mine = state(dan)
    assert mine['me']['party'] is True and mine['pings'][0]['mate'] is True
    assert [(m['name'], m['lat']) for m in mine['party']] == [('Kev', PLATO['lat'])]
    # Mia asks and is turned down: she is not in the party and sees nobody's place.
    mia.post('/map/crew/link', json={'ping': ping['id']})
    kev.post('/map/crew/answer', json={'ask': state(kev)['asks'][0]['id'], 'yes': False})
    hers = state(mia)
    assert hers['me']['party'] is False and hers['party'] == [] and hers['pings'][0]['asked'] == 'no'


def test_party_members_see_the_last_place_shared_and_can_leave(app):
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    ping = kev.post('/map/crew/ping', json={**PLATO, 'kind': 'riders'}).get_json()['pings'][0]
    dan.post('/map/crew/link', json={'ping': ping['id']})
    kev.post('/map/crew/answer', json={'ask': state(kev)['asks'][0]['id'], 'yes': True})
    assert state(kev)['party'][0]['lat'] is None            # Dan has not shared a place yet
    dan.post('/map/crew/here', json=BASE)
    assert state(kev)['party'][0]['lat'] == BASE['lat']
    assert dan.post('/map/crew/leave').get_json()['me']['party'] is False
    assert state(kev)['party'] == []


def test_a_rider_outside_a_party_cannot_have_their_place_stored(app):
    kev = rider(app, 'Kev')
    kev.post('/map/crew/here', json=BASE)
    assert CrewRider.query.one().lat is None


def test_the_resort_page_is_read_into_open_and_closed_lifts(app):
    marks = lift_status.read(Path(__file__).with_name('fixtures').joinpath('banskoski-lifts.html').read_text(encoding='utf-8'))
    assert len(marks) == 15 and set(marks) <= set(lift_status.lift_names())
    assert marks['Kolarski'] is False and marks['Banderitsa 1'] is True and marks['Plato'] is True
    assert marks['Bansko to Chalin Valog'] is False and marks['Chalin Valog to Banderishka Polyana'] is False
    lift_status.save(marks)
    closed = lift_status.closed_names()
    assert 'Plato' in closed and 'Kolarski' not in closed
    assert lift_status.read('<html>nothing here</html>') == {}


def test_the_resort_page_is_read_into_open_and_closed_runs(app, client):
    from app.services import mountain_map
    html = Path(__file__).with_name('fixtures').joinpath('banskoski-lifts.html').read_text(encoding='utf-8')
    slopes = lift_status.read_runs(html)
    assert {name[4:] for name in slopes} == mountain_map.run_refs()        # every run on our map gets a mark
    assert slopes['run:1'] is False and slopes['run:4'] is True and slopes['run:4a'] is True and slopes['run:17'] is False
    assert lift_status.read(html)['Kolarski'] is False                     # the slope called Kolarski does not leak into the lifts
    lift_status.save({**lift_status.read(html), **slopes})
    closed = lift_status.closed_runs()
    assert '4' in closed and '18' in closed and '1' not in closed and '10' not in closed
    assert client.get('/map/crew.json').get_json()['closedRuns'] == closed
    page = client.get('/map').get_data(as_text=True)
    assert '"closedRuns": ["2", "3", "4"' in page and '"resortRead": true' in page
    assert lift_status.read_runs('<html>nothing here</html>') == {}


def test_runs_carry_the_resorts_own_names_once_each():
    from app.services import mountain_map
    names = {r['ref']: r['name'] for r in mountain_map.runs()}
    assert len(set(names.values())) == len(names) == 19
    assert names['1'] == 'Kolarski' and names['4'] == 'Balkaniada' and names['5'] == 'Shiligarnik 1' and names['6'] == 'Todorka'
    assert names['10'] == 'Shiligarnik 2' and names['17'] == 'Ski road 1' and names['18'] == 'Ski road 2'
    colours = {r['ref']: r['colour'] for r in mountain_map.runs()}
    assert colours['11'] == 'red' and colours['16'] == 'red' and colours['9'] == 'black' and colours['1'] == 'blue'
    lifts = lift_status.lift_names()
    assert len(set(lifts)) == len(lifts) == 20 and 'Banderitsa 1' in lifts and 'Stara kotva' in lifts


def test_staff_can_overrule_a_lift_and_riders_get_it(app, client, admin_user):
    from tests.test_functional_admin import login
    assert client.get('/admin/crew-map').status_code in (302, 401, 403)
    lift_status.save({'Plato': True, 'Kolarski': False})
    login(client, admin_user)
    page = client.get('/admin/crew-map').get_data(as_text=True)
    assert 'Plato' in page and 'Follow the resort' in page
    client.post('/admin/crew-map', data={'action': 'lift', 'name': 'Plato', 'staff': 'open'})
    client.post('/admin/crew-map', data={'action': 'lift', 'name': 'Kolarski', 'staff': 'closed'})
    client.post('/admin/crew-map', data={'action': 'lift', 'name': 'Not a lift', 'staff': 'closed'})
    assert lift_status.closed_names() == ['Kolarski'] and db.session.get(LiftState, 'Not a lift') is None
    assert state(app.test_client())['closed'] == ['Kolarski']
    assert '"closed": ["Kolarski"]' in client.get('/map').get_data(as_text=True)
    client.post('/admin/crew-map', data={'action': 'lift', 'name': 'Plato', 'staff': ''})
    assert set(lift_status.closed_names()) == {'Kolarski', 'Plato'}


def test_staff_can_remove_a_ping(app, client, admin_user):
    from tests.test_functional_admin import login
    kev = rider(app, 'Kev')
    kev.post('/map/crew/ping', json={**PLATO, 'kind': 'riders', 'note': 'Top of Plato'})
    login(client, admin_user)
    assert 'Top of Plato' in client.get('/admin/crew-map').get_data(as_text=True)
    client.post('/admin/crew-map', data={'action': 'end-ping', 'ping_id': CrewPing.query.one().id})
    assert state(kev)['pings'] == []
