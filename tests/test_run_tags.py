"""Run tags: riders suggest what a run is good for, staff approve, everyone sees approved ones and can agree."""
from flask import g

from app.models.run_tag import RunTag
from app.services import run_tags
from tests.test_crew_pings import rider


def suggest(phone, run, text):
    return phone.post('/map/tags/suggest', json={'run': run, 'text': text})


def test_a_visitor_who_has_not_joined_cannot_suggest_or_agree(client):
    answer = suggest(client, '1', 'Side hits')
    assert answer.status_code == 403 and answer.get_json()['join'] is True
    assert client.post('/map/tags/agree', json={'tag': 1}).status_code == 403
    assert RunTag.query.count() == 0


def test_a_rider_suggestion_waits_for_staff_and_does_not_show(app):
    kev = rider(app, 'Kev')
    answer = suggest(kev, '1', '  Side   hits ')
    assert answer.status_code == 200 and 'Dan or Kevin' in answer.get_json()['message']
    assert answer.get_json()['tags'] == {}
    tag = RunTag.query.one()
    assert tag.text == 'Side hits' and tag.status == 'waiting' and tag.rider.name == 'Kev'
    assert run_tags.live() == {}


def test_staff_approve_and_everyone_sees_it_then_riders_agree(app, client, admin_user):
    from tests.test_functional_admin import login
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    suggest(kev, '3', 'Learning toe side')
    login(client, admin_user)
    page = client.get('/admin/crew-map').get_data(as_text=True)
    assert 'Learning toe side' in page and 'Approve' in page
    client.post('/admin/crew-map', data={'action': 'tag-yes', 'tag_id': RunTag.query.one().id})
    assert 'Learning toe side' in client.get('/map').get_data(as_text=True)   # in the page's map data
    tag_id = run_tags.live()['3'][0]['id']
    seen = dan.post('/map/tags/agree', json={'tag': tag_id}).get_json()['tags']['3'][0]
    assert seen['votes'] == 1 and seen['mine'] is True
    seen = dan.post('/map/tags/agree', json={'tag': tag_id}).get_json()['tags']['3'][0]
    assert seen['votes'] == 0 and seen['mine'] is False


def test_staff_can_bin_a_suggestion_and_riders_cannot_bring_it_back(app, client, admin_user):
    from tests.test_functional_admin import login
    kev = rider(app, 'Kev')
    suggest(kev, '3', 'Rubbish')
    login(client, admin_user)
    client.post('/admin/crew-map', data={'action': 'tag-no', 'tag_id': RunTag.query.one().id})
    assert run_tags.live() == {} and run_tags.waiting() == []
    g.pop('_login_user', None)   # the test app shares one app context, so the admin login would leak to Kev's phone
    assert suggest(kev, '3', 'rubbish').status_code == 400


def test_staff_add_a_tag_straight_onto_the_map(app, client, admin_user):
    from tests.test_functional_admin import login
    login(client, admin_user)
    client.post('/admin/crew-map', data={'action': 'tag-add', 'run': '9', 'text': 'Rollers'})
    assert run_tags.live()['9'][0]['text'] == 'Rollers'
    answer = suggest(client, '9', 'Side hits')                     # from the map, signed in as staff
    assert answer.status_code == 200 and [t['text'] for t in answer.get_json()['tags']['9']] == ['Rollers', 'Side hits']


def test_the_same_tag_twice_is_stored_once_and_counts_as_agreeing(app, client, admin_user):
    from tests.test_functional_admin import login
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    suggest(kev, '5', 'Quiet')
    assert 'already waiting' in suggest(dan, '5', 'QUIET').get_json()['message']
    assert RunTag.query.count() == 1
    login(client, admin_user)
    client.post('/admin/crew-map', data={'action': 'tag-yes', 'tag_id': RunTag.query.one().id})
    assert suggest(dan, '5', 'quiet').get_json()['tags']['5'][0]['votes'] == 1
    assert RunTag.query.count() == 1


def test_bad_tags_and_unknown_runs_are_refused(app):
    kev = rider(app, 'Kev')
    for bad in ['', 'x', 'y' * 31, '<b>hi</b>', 'Side hits!!']:
        assert suggest(kev, '1', bad).status_code == 400
    assert suggest(kev, '99', 'Side hits').status_code == 400
    assert kev.post('/map/tags/agree', json={'tag': 12345}).status_code == 404
    assert kev.post('/map/tags/agree', json={'tag': 'x'}).status_code == 404
    assert RunTag.query.count() == 0


def test_a_rider_can_have_ten_waiting_at_most(app):
    kev = rider(app, 'Kev')
    for n in range(10):
        assert suggest(kev, '1', f'Tag {n}').status_code == 200
    assert suggest(kev, '1', 'Tag 10').status_code == 400


def test_the_typing_list_offers_live_tags_then_starters(app, client, admin_user):
    from tests.test_functional_admin import login
    login(client, admin_user)
    client.post('/admin/crew-map', data={'action': 'tag-add', 'run': '1', 'text': 'Butter zone'})
    words = run_tags.suggestions()
    assert words[0] == 'Butter zone' and 'Side hits' in words and len(words) == len({w.lower() for w in words})

