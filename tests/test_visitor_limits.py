"""A busy hour must not lock riders out.

Found on live on 15 Dec 2026: 90 views of one page in a row from one address, 41 refused. Reading a page was
counted towards a limit, and on Vercel the socket address cannot be relied on to tell visitors apart.
"""
import pytest

import app as site
from app import create_app, db


@pytest.fixture
def limited(monkeypatch):
    """The site with its limits switched on, as on live (the other tests run with them off)."""
    monkeypatch.setenv('VERCEL', '1')
    flask_app = create_app('testing', {'RATELIMIT_ENABLED': True})
    with flask_app.app_context():
        db.create_all()
        yield flask_app.test_client()
        db.session.remove()
        db.drop_all()


# The form's own limit is 30 an hour. In a full test run the forms are tied to the first copy of the site that was
# made, so a later copy falls back to the general limit of 50; these tests hold for both.
def rider(n):
    return {'X-Real-Ip': f'203.0.113.{n}', 'X-Forwarded-For': f'203.0.113.{n}'}


MESSAGE = {'name': 'Sam Rider', 'email': 'sam@example.com', 'subject': 'Riding next week',
           'message': 'Two of us are in Bansko from the 12th.'}


def test_reading_a_page_is_never_refused(limited):
    codes = {limited.get('/faq', headers=rider(1)).status_code for _ in range(120)}
    assert codes == {200}


def test_the_home_page_is_never_refused(limited):
    codes = {limited.get('/', headers=rider(1)).status_code for _ in range(70)}
    assert codes == {200}


def test_one_rider_filling_the_form_too_often_does_not_stop_the_next_rider(limited):
    first = [limited.post('/contact', data=MESSAGE, headers=rider(1)).status_code for _ in range(60)]
    assert first[:30] == [302] * 30 and first[-1] == 429
    assert limited.post('/contact', data=MESSAGE, headers=rider(2)).status_code == 302


def test_thirty_riders_on_one_wifi_can_all_put_their_name_down(limited):
    form = {'name': 'Sam Rider', 'email': 'sam@example.com', 'when': '12 to 19 January'}
    codes = [limited.post('/ride-with-us', data=form, headers=rider(7)).status_code for _ in range(30)]
    assert 429 not in codes


def test_the_visitor_address_comes_from_the_host_header_only_on_the_host(monkeypatch):
    flask_app = create_app('testing')
    with flask_app.test_request_context('/', headers={'X-Real-Ip': '203.0.113.9'}, environ_base={'REMOTE_ADDR': '10.0.0.1'}):
        monkeypatch.setenv('VERCEL', '1')
        assert site.visitor_address() == '203.0.113.9'
        monkeypatch.delenv('VERCEL')
        assert site.visitor_address() == '10.0.0.1'


def test_a_forwarded_list_gives_the_first_address(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    flask_app = create_app('testing')
    with flask_app.test_request_context('/', headers={'X-Forwarded-For': '203.0.113.4, 10.1.1.1'}):
        assert site.visitor_address() == '203.0.113.4'


def test_a_refused_rider_gets_a_page_with_a_way_to_reach_the_crew(limited):
    for _ in range(60):
        page = limited.post('/contact', data=MESSAGE, headers=rider(3))
    assert page.status_code == 429
    assert b'wa.me/353873684392' in page.data and b'Give it a minute' in page.data
