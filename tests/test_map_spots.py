"""Spots on the mountain map: staff add a named place with a rider's clip, the newest
clip holds the spot, and anyone can send a clip to challenge for it."""
from app import db
from app.models.inquiry import Inquiry
from app.models.map_spot import MapSpot

PLACE = {'lat': '41.77900', 'lon': '23.43600'}
NEW = {'action': 'new', **PLACE, 'name': "Johnny's Kicker", 'rider': 'Johnny', 'trick': 'Backflip',
       'video': 'https://youtu.be/dQw4w9WgXcQ', 'sponsor_name': 'Tipsy Bar', 'sponsor_url': 'https://example.com'}


def staff(client, admin_user):
    from tests.test_functional_admin import login
    login(client, admin_user)


def test_spots_admin_is_for_staff_only(client):
    assert client.get('/admin/spots').status_code in (302, 401, 403)
    assert client.post('/admin/spots', data=NEW).status_code in (302, 401, 403)
    assert MapSpot.query.count() == 0


def test_staff_add_a_spot_and_it_shows_on_the_map(client, admin_user):
    staff(client, admin_user)
    assert 'Pick the place on the map' in client.get('/admin/spots').get_data(as_text=True)
    form = client.get('/admin/spots', query_string={**PLACE, 'near': 'on Run 9a, Tomba.'}).get_data(as_text=True)
    assert 'New spot.' in form and 'on Run 9a, Tomba.' in form
    client.post('/admin/spots', data=NEW)
    spot = MapSpot.query.one()
    assert spot.holder.rider == 'Johnny' and spot.holder.youtube_id == 'dQw4w9WgXcQ'
    html = client.get('/map').get_data(as_text=True)
    assert f'data-spot="{spot.id}"' in html and 'Johnny&#39;s Kicker' in html
    assert '"video": "dQw4w9WgXcQ"' in html and '"sponsor": "Tipsy Bar"' in html
    assert 'Think you own this spot?' in html


def test_a_spot_needs_a_youtube_link_a_name_and_a_place_on_the_map(client, admin_user):
    staff(client, admin_user)
    client.post('/admin/spots', data={**NEW, 'video': 'https://example.com/clip.mp4'})
    client.post('/admin/spots', data={**NEW, 'name': ''})
    client.post('/admin/spots', data={**NEW, 'lat': '48.85', 'lon': '2.35'})
    client.post('/admin/spots', data={**NEW, 'lat': 'north'})
    assert MapSpot.query.count() == 0


def test_a_new_clip_takes_the_spot_and_the_old_one_stays_as_history(client, admin_user):
    staff(client, admin_user)
    client.post('/admin/spots', data=NEW)
    spot = MapSpot.query.one()
    client.post(f'/admin/spots/{spot.id}', data={'action': 'clip', 'rider': 'Kev', 'trick': 'Double backflip',
                                                 'video': 'https://www.youtube.com/watch?v=aaaaaaaaaaa'})
    db.session.expire_all()
    spot = MapSpot.query.one()
    assert [c.rider for c in spot.clips] == ['Kev', 'Johnny'] and spot.holder.rider == 'Kev'
    public = spot.public()
    assert public['clips'][0]['video'] == 'aaaaaaaaaaa' and public['clips'][1]['rider'] == 'Johnny'


def test_staff_hide_rename_and_remove_a_spot(client, admin_user):
    staff(client, admin_user)
    client.post('/admin/spots', data=NEW)
    spot_id = MapSpot.query.one().id
    client.post(f'/admin/spots/{spot_id}', data={'action': 'save', 'name': 'The Drop', 'sponsor_url': 'javascript:alert(1)'})
    db.session.expire_all()
    spot = db.session.get(MapSpot, spot_id)
    assert spot.name == 'The Drop' and spot.sponsor_url is None and spot.is_live is False
    assert 'data-spot="' not in client.get('/map').get_data(as_text=True)
    client.post(f'/admin/spots/{spot_id}', data={'action': 'delete'})
    assert MapSpot.query.count() == 1
    client.post(f'/admin/spots/{spot_id}', data={'action': 'delete', 'sure': 'yes'})
    assert MapSpot.query.count() == 0


def test_a_rider_challenges_for_a_spot_and_staff_get_the_message(client, admin_user):
    staff(client, admin_user)
    client.post('/admin/spots', data=NEW)
    spot = MapSpot.query.one()
    client.get('/auth/logout')
    bad = client.post(f'/map/spots/{spot.id}/claim', data={'name': 'Mia', 'email': 'mia@example.com', 'clip': 'not a link'})
    assert 'sent=no' in bad.headers['Location'] and Inquiry.query.count() == 0
    good = client.post(f'/map/spots/{spot.id}/claim', data={'name': 'Mia', 'email': 'mia@example.com',
                                                           'clip': 'https://youtu.be/bbbbbbbbbbb'})
    assert f'spot={spot.id}' in good.headers['Location'] and 'sent=yes' in good.headers['Location']
    note = Inquiry.query.one()
    assert note.subject == "Spot challenge: Johnny's Kicker" and 'https://youtu.be/bbbbbbbbbbb' in note.message
    assert 'held by Johnny' in note.message
    assert client.post('/map/spots/99999/claim', data={}).status_code == 404


def test_pick_mode_is_only_a_link_into_admin(client):
    html = client.get('/map?pick=1').get_data(as_text=True)
    assert '"pick": "/admin/spots"' in html
    assert '"pick"' not in client.get('/map').get_data(as_text=True)


# ---- clips riders send in, with the place they happened ----
SENT = {'lat': 41.7700, 'lon': 23.4440, 'found': 'mark', 'video': 'https://youtube.com/shorts/aqz-KE-bpKQ',
        'rider': 'Kev', 'trick': 'Backflip', 'spot': '', 'email': 'kev@example.com'}


def test_a_rider_sends_a_clip_and_nothing_shows_until_staff_say_yes(client, admin_user):
    from app.models.map_spot import SpotOffer
    assert client.post('/map/clips', json=SENT).get_json() == {'ok': True}
    offer = SpotOffer.query.one()
    assert offer.status == 'new' and offer.youtube_id == 'aqz-KE-bpKQ' and offer.found_by == 'mark' and offer.title() == "Kev's backflip"
    assert MapSpot.query.count() == 0 and 'data-spot=' not in client.get('/map').get_data(as_text=True)
    assert client.post('/admin/spots', data={'action': 'offer-new', 'offer_id': offer.id}).status_code in (302, 401, 403)
    assert MapSpot.query.count() == 0                                   # only staff can put it on the map
    staff(client, admin_user)
    page = client.get('/admin/spots').get_data(as_text=True)
    assert 'Clips riders sent in.' in page and 'Kev&#39;s backflip' in page and 'youtu.be/aqz-KE-bpKQ' in page
    client.post('/admin/spots', data={'action': 'offer-new', 'offer_id': offer.id, 'name': 'The Kev Gap'})
    spot = MapSpot.query.one()
    assert spot.name == 'The Kev Gap' and spot.holder.rider == 'Kev' and spot.lat == 41.77 and SpotOffer.query.one().status == 'live'
    assert 'The Kev Gap' in client.get('/map').get_data(as_text=True)
    assert 'Clips riders sent in.' not in client.get('/admin/spots').get_data(as_text=True)


def test_staff_can_give_a_sent_clip_to_a_spot_nearby_or_say_no(client, admin_user):
    from app.models.map_spot import SpotOffer
    staff(client, admin_user)
    client.post('/admin/spots', data={**NEW, 'lat': '41.7702', 'lon': '23.4441'})
    spot = MapSpot.query.one()
    client.post('/map/clips', json=SENT)
    client.post('/map/clips', json={**SENT, 'rider': 'Mia'})
    first, second = SpotOffer.query.order_by(SpotOffer.id).all()
    assert 'give them that spot' in client.get('/admin/spots').get_data(as_text=True)
    client.post('/admin/spots', data={'action': 'offer-add', 'offer_id': first.id, 'to_spot': spot.id})
    client.post('/admin/spots', data={'action': 'offer-no', 'offer_id': second.id})
    assert MapSpot.query.count() == 1 and MapSpot.query.one().holder.rider == 'Kev'
    assert [o.status for o in SpotOffer.query.order_by(SpotOffer.id)] == ['live', 'no']
    client.post('/admin/spots', data={'action': 'offer-new', 'offer_id': second.id})      # already answered: nothing happens
    assert MapSpot.query.count() == 1


def test_a_sent_clip_needs_a_place_on_the_map_a_youtube_link_a_name_and_an_email(client):
    from app.models.map_spot import SpotOffer
    for bad in [{'lat': 53.35, 'lon': -6.26}, {'lat': None}, {'video': 'https://example.com/clip.mp4'}, {'rider': ''}, {'email': 'nope'}]:
        assert client.post('/map/clips', json={**SENT, **bad}).status_code == 400
    assert SpotOffer.query.count() == 0


def test_the_map_is_first_in_the_menu_and_on_the_home_page(client):
    home = client.get('/').get_data(as_text=True)
    # On the favourites-look homepage the map has its own full-screen section; the menu has no Packages link.
    assert 'Open the map' in home and home.count('href="/map"') >= 3
    assert home.index('>Mountain map</a>') < home.index('>About</a>')
    assert 'id="map-clip-open"' in client.get('/map').get_data(as_text=True)
