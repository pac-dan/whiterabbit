"""Waiver 1.1 (GAPS.md G-07): new version, the two changed passages word for word,
no media release, and waivers signed before the change keep showing 1.0."""
from datetime import datetime
from app import db
from app.models import waiver as waiver_module
from app.models.waiver import Waiver, WAIVER_TEXT, CURRENT_WAIVER_VERSION
from app.models.public_booking_waiver import PublicBookingWaiver
from tests.test_booking_date import paid_order, _admin_login, package  # noqa: F401  (fixture)

SECTION_6 = ('7. FILM AND PHOTOS\n'
             'Momentum Crew films me in order to make my film. Momentum Crew will not post or publish '
             'footage that shows me unless I have ticked the separate permission box. I can withdraw that '
             'permission at any time by writing to Momentum Crew, and footage already posted will then '
             'be taken down.')
FILM_CREW = ('Momentum Crew is a film crew and a social group of riders. It does not guide, teach or supervise my riding, '
             'and I choose where and how I ride. Momentum Crew is not a ski school, a mountain guide or a tour operator.')


def test_version_is_1_2():
    assert CURRENT_WAIVER_VERSION == '1.2'


def test_text_carries_both_changed_passages_word_for_word():
    assert SECTION_6 in WAIVER_TEXT
    section_1 = WAIVER_TEXT.split('1. DESCRIPTION OF ACTIVITIES')[1].split('2. MY OWN RESPONSIBILITY')[0]
    assert 'riding on the mountain in the company of the crew' in section_1
    assert FILM_CREW in section_1
    assert WAIVER_TEXT.count(FILM_CREW) == 1


def test_media_release_is_gone():
    assert 'MEDIA RELEASE' not in WAIVER_TEXT
    assert 'for promotional, commercial, or any other lawful purpose' not in WAIVER_TEXT
    assert 'without compensation' not in WAIVER_TEXT


def test_waiver_1_2_sections():
    for heading in ('1. DESCRIPTION OF ACTIVITIES', '2. MY OWN RESPONSIBILITY', '3. ASSUMPTION OF RISK', '4. RELEASE AND WAIVER OF LIABILITY',
                    '5. INDEMNIFICATION', '6. MEDICAL ACKNOWLEDGMENT', '8. GOVERNING LAW',
                    '9. ACKNOWLEDGMENT OF UNDERSTANDING'):
        assert WAIVER_TEXT.count(heading) == 1
    assert 'cannot be limited or excluded by law' in WAIVER_TEXT and 'my own lift pass' in WAIVER_TEXT
    assert 'the laws of the Republic of Bulgaria' in WAIVER_TEXT


def test_walk_in_and_booking_waiver_pages_show_the_new_text(client, app, package):  # noqa: F811
    walk_in = client.get('/waiver/standalone').get_data(as_text=True)
    assert '7. FILM AND PHOTOS' in walk_in and 'MEDIA RELEASE' not in walk_in
    assert FILM_CREW in walk_in

    order = paid_order(client, app, package, signed=False)
    page = client.get(f'/payment/waiver/{package.id}').get_data(as_text=True)
    assert '7. FILM AND PHOTOS' in page and 'MEDIA RELEASE' not in page
    assert FILM_CREW in page
    assert 'draft' not in page.lower() and 'draft' not in walk_in.lower()

    client.post(f'/payment/waiver/{package.id}', data={
        'legal_name_typed': 'Test Rider', 'email': 'rider@example.test', 'agree_to_terms': 'on'})
    db.session.refresh(order)
    assert db.session.get(Waiver, order.latest_waiver_id).waiver_version == '1.2'


def test_new_walk_in_waiver_is_stored_as_1_2(client):
    response = client.post('/waiver/standalone', data={
        'client_name': 'Walk In', 'client_email': 'walkin@example.test', 'legal_name': 'Walk In Rider',
        'agreement': 'on'})
    assert response.status_code == 200
    assert Waiver.query.one().waiver_version == '1.2'
    assert 'version 1.2' in response.get_data(as_text=True)


def test_old_signed_waivers_still_show_1_0(client, app, package, admin_user):  # noqa: F811
    order = paid_order(client, app, package)
    old = Waiver(client_name='Old Rider', client_email='old@example.test', legal_name_signature='Old Rider',
                 ip_address='127.0.0.1', waiver_version='1.0', signed_at=datetime(2026, 1, 5, 10, 0))
    db.session.add(old)
    db.session.flush()
    db.session.add(PublicBookingWaiver(public_booking_id=order.id, waiver_id=old.id))
    db.session.commit()
    assert waiver_module.CURRENT_WAIVER_VERSION == '1.2'
    assert db.session.get(Waiver, old.id).waiver_version == '1.0'

    staff = app.test_client()
    _admin_login(staff, admin_user)
    text = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'Old Rider' in text and 'version 1.0' in text
    assert 'version 1.2' in text  # the waiver signed today, next to the old one
    history = staff.get('/admin/waivers/email/old@example.test')
    assert history.status_code == 200 and 'version 1.0' in history.get_data(as_text=True)
