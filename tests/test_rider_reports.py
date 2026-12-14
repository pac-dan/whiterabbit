"""Riders correcting the resort: a report shows at once; colours and routes follow only when two agree."""
from datetime import timedelta

from flask import g

from app import db
from app.models.rider_report import RiderReport
from app.services import lift_status
from app.utils.clock import utc_now
from tests.test_crew_pings import rider, state


def say(phone, target, says):
    return phone.post('/map/reports/report', json={'target': target, 'says': says})


def vote(phone, report, still):
    return phone.post('/map/reports/vote', json={'report': report, 'still': still})


def test_a_visitor_who_has_not_joined_cannot_report(client):
    answer = say(client, 'run:3', 'closed')
    assert answer.status_code == 403 and answer.get_json()['join'] is True
    assert RiderReport.query.count() == 0


def test_one_report_shows_at_once_but_does_not_change_the_map(app, client):
    kev = rider(app, 'Kev')
    seen = say(kev, 'run:3', 'closed').get_json()
    word = seen['reports']['run:3']
    assert word['says'] == 'closed' and word['riders'] == 1 and word['mine'] is True and word['trusted'] is False
    assert '3' not in seen['closedRuns']
    looking = state(client)                            # someone who has not joined still sees the word
    assert looking['reports']['run:3']['says'] == 'closed' and '3' not in looking['closedRuns']


def test_two_riders_agreeing_close_a_run_for_the_map(app):
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    report_id = say(kev, 'run:3', 'closed').get_json()['reports']['run:3']['id']
    seen = vote(dan, report_id, True).get_json()
    assert seen['reports']['run:3']['riders'] == 2 and seen['reports']['run:3']['trusted'] is True
    assert '3' in seen['closedRuns'] and '3' not in seen['resort']['runs']


def test_two_riders_can_open_what_the_resort_says_is_closed(app):
    lift_status.save({'Plato': True, 'run:3': True})
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    say(kev, 'lift:Plato', 'open')
    seen = say(dan, 'lift:Plato', 'open').get_json()
    assert 'Plato' not in seen['closed'] and 'Plato' in seen['resort']['lifts']
    assert '3' in seen['closedRuns']                   # the run is still the resort's word


def test_staff_on_a_lift_beat_riders(app):
    lift_status.save({'Plato': False})
    lift_status.overrule('Plato', 'open')
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    say(kev, 'lift:Plato', 'closed')
    assert 'Plato' not in say(dan, 'lift:Plato', 'closed').get_json()['closed']


def test_two_not_any_more_take_a_report_down(app):
    kev, dan, mia = rider(app, 'Kev'), rider(app, 'Dan'), rider(app, 'Mia')
    report_id = say(kev, 'run:5', 'closed').get_json()['reports']['run:5']['id']
    assert vote(kev, report_id, False).status_code == 404       # not on your own
    assert 'run:5' in vote(dan, report_id, False).get_json()['reports']
    assert 'run:5' not in vote(mia, report_id, False).get_json()['reports']


def test_one_report_per_rider_and_a_rider_counts_once(app):
    kev = rider(app, 'Kev')
    say(kev, 'run:3', 'closed')
    seen = say(kev, 'run:3', 'open').get_json()['reports']['run:3']
    assert seen['says'] == 'open' and seen['riders'] == 1 and seen['against'] == 0
    say(kev, 'run:3', 'open')
    assert RiderReport.query.filter(RiderReport.expires_at > utc_now()).count() == 1


def test_more_riders_against_wins(app):
    kev, dan, mia = rider(app, 'Kev'), rider(app, 'Dan'), rider(app, 'Mia')
    say(kev, 'run:4', 'closed'); say(dan, 'run:4', 'closed')
    seen = say(mia, 'run:4', 'open').get_json()
    assert seen['reports']['run:4']['says'] == 'closed' and seen['reports']['run:4']['against'] == 1 and '4' in seen['closedRuns']


def test_reports_fade_after_three_hours(app):
    kev, dan = rider(app, 'Kev'), rider(app, 'Dan')
    say(kev, 'run:3', 'closed'); say(dan, 'run:3', 'closed')
    for row in RiderReport.query.all():
        assert timedelta(hours=2, minutes=59) < row.expires_at - row.created_at <= timedelta(hours=3)
        row.expires_at = utc_now() - timedelta(seconds=1)
    db.session.commit()
    seen = state(kev)
    assert seen['reports'] == {} and '3' not in seen['closedRuns']


def test_bad_reports_are_refused(app):
    kev = rider(app, 'Kev')
    assert say(kev, 'run:99', 'closed').status_code == 400
    assert say(kev, 'lift:Nope', 'closed').status_code == 400
    assert say(kev, '<b>', 'closed').status_code == 400
    assert say(kev, 'run:3', 'maybe').status_code == 400
    assert vote(kev, 'x', True).status_code == 404
    assert RiderReport.query.count() == 0


def test_staff_see_and_remove_reports(app, client, admin_user):
    from tests.test_functional_admin import login
    kev = rider(app, 'Kev')
    say(kev, 'run:3', 'closed')
    login(client, admin_user)
    page = client.get('/admin/crew-map').get_data(as_text=True)
    assert 'Rider reports' in page and 'Run 3' in page and 'Kev' in page
    client.post('/admin/crew-map', data={'action': 'end-report', 'report_id': RiderReport.query.one().id})
    g.pop('_login_user', None)
    assert state(kev)['reports'] == {}


def test_the_map_page_carries_reports_and_the_resorts_word(app, client):
    lift_status.save({'run:2': True})
    say(rider(app, 'Kev'), 'run:3', 'closed')
    page = client.get('/map').get_data(as_text=True)
    assert '"reportsUrl"' in page and '"resort"' in page and '"run:3"' in page
