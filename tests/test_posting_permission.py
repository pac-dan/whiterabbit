"""Permission to post (GAPS.md G-08): a separate tick box on the waiver, never
ticked by default and never required; the booking stores yes or no, and when."""
import re
from datetime import datetime, timedelta

from app import db
from app.models.public_booking import PublicBooking
from tests.test_booking_date import paid_order, package  # noqa: F401  (fixture)

BOX_TEXT = ("You may post clips that show me on Momentum Clips' pages. "
            "(Optional. You can change your mind at any time.)")
SIGNED = {'legal_name_typed': 'Test Rider', 'email': 'rider@example.test', 'agree_to_terms': 'on'}


def _box(page):
    found = re.findall(r'<input[^>]*name="may_post"[^>]*>', page)
    assert len(found) == 1, found
    return found[0]


def test_guest_waiver_page_shows_the_box_unticked_and_not_required(client, app, package):  # noqa: F811
    paid_order(client, app, package, signed=False)
    page = client.get(f'/payment/waiver/{package.id}').get_data(as_text=True)
    assert BOX_TEXT in page
    box = _box(page)
    assert 'type="checkbox"' in box
    assert 'checked' not in box and 'required' not in box
    # It is a separate box: the waiver agreement box is still its own, required one.
    agree = re.findall(r'<input[^>]*name="agree_to_terms"[^>]*>', page)
    assert len(agree) == 1 and 'required' in agree[0]


def test_guest_who_leaves_the_box_unticked_signs_and_stores_no_with_the_time(client, app, package):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    before = datetime.utcnow() - timedelta(seconds=1)
    response = client.post(f'/payment/waiver/{package.id}', data=SIGNED)
    assert response.status_code == 302 and '/payment/book-time/' in response.headers['Location']
    db.session.refresh(order)
    assert order.latest_waiver_id and order.status == 'waiver_signed'
    assert order.may_post is False
    assert order.may_post_at is not None and before <= order.may_post_at <= datetime.utcnow()


def test_guest_who_ticks_the_box_stores_yes_with_the_time(client, app, package):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    before = datetime.utcnow() - timedelta(seconds=1)
    response = client.post(f'/payment/waiver/{package.id}', data=dict(SIGNED, may_post='on'))
    assert response.status_code == 302
    db.session.refresh(order)
    assert order.may_post is True
    assert order.may_post_at is not None and before <= order.may_post_at <= datetime.utcnow()


def test_guest_refused_waiver_stores_no_answer_and_keeps_the_choice_on_the_page(client, app, package):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    response = client.post(f'/payment/waiver/{package.id}', data={
        'legal_name_typed': 'Test Rider', 'email': 'rider@example.test', 'may_post': 'on'})
    assert response.status_code == 200
    db.session.refresh(order)
    assert order.latest_waiver_id is None
    assert order.may_post is None and order.may_post_at is None
    assert 'checked' in _box(response.get_data(as_text=True))


def test_guest_booking_before_the_waiver_has_no_posting_answer(client, app, package):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    stored = db.session.get(PublicBooking, order.id)
    assert stored.may_post is None and stored.may_post_at is None


# --- Staff side (GAPS.md G-08): staff can set posting to no, never to yes. ---

def _staff(app, admin_user):
    from tests.test_booking_date import _admin_login
    staff = app.test_client()
    _admin_login(staff, admin_user)
    return staff


def _signed_with_yes(client, app, package):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    assert client.post(f'/payment/waiver/{package.id}', data=dict(SIGNED, may_post='on')).status_code == 302
    db.session.refresh(order)
    assert order.may_post is True
    return order


def test_staff_booking_page_shows_may_post_yes_and_a_button_to_set_it_to_no(client, app, package, admin_user):  # noqa: F811
    order = _signed_with_yes(client, app, package)
    page = _staff(app, admin_user).get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'May post: yes' in page
    assert f'/admin/bookings/{order.id}/may-post-no' in page


def test_staff_can_set_posting_to_no_with_the_time(client, app, package, admin_user):  # noqa: F811
    order = _signed_with_yes(client, app, package)
    staff = _staff(app, admin_user)
    before = datetime.utcnow() - timedelta(seconds=1)
    response = staff.post(f'/admin/bookings/{order.id}/may-post-no')
    assert response.status_code == 302
    db.session.refresh(order)
    assert order.may_post is False
    assert before <= order.may_post_at <= datetime.utcnow()
    page = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'May post: no' in page and 'May post: yes' not in page
    assert f'/admin/bookings/{order.id}/may-post-no' not in page


def test_staff_cannot_set_posting_to_yes(client, app, package, admin_user):  # noqa: F811
    order = paid_order(client, app, package, signed=False)
    assert client.post(f'/payment/waiver/{package.id}', data=SIGNED).status_code == 302
    db.session.refresh(order)
    assert order.may_post is False
    staff = _staff(app, admin_user)
    # The no-button ignores anything that asks for yes.
    staff.post(f'/admin/bookings/{order.id}/may-post-no', data={'may_post': 'on'})
    db.session.refresh(order)
    assert order.may_post is False
    # Saving the session details cannot set it either.
    staff.post(f'/admin/bookings/{order.id}/update-status',
               data={'status': order.status, 'admin_notes': 'x', 'may_post': 'on'})
    db.session.refresh(order)
    assert order.may_post is False
    page = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'May post: no' in page
    assert 'Set to yes' not in page and 'value="yes"' not in page


def test_staff_button_is_closed_to_guests(client, app, package):  # noqa: F811
    order = _signed_with_yes(client, app, package)
    response = app.test_client().post(f'/admin/bookings/{order.id}/may-post-no')
    assert response.status_code in (302, 401, 403)
    db.session.refresh(order)
    assert order.may_post is True


WALK_IN = {'client_name': 'Walk In', 'client_email': 'walkin@example.test',
           'legal_name': 'Walk In Rider', 'agreement': 'on'}


def test_staff_walk_in_waiver_has_the_same_box_unticked_and_not_required(client):
    page = client.get('/waiver/standalone').get_data(as_text=True)
    assert BOX_TEXT in page
    box = _box(page)
    assert 'type="checkbox"' in box
    assert 'checked' not in box and 'required' not in box
    agree = re.findall(r'<input[^>]*name="agreement"[^>]*>', page)
    assert len(agree) == 1 and 'required' in agree[0]


def test_staff_walk_in_waiver_stores_yes_or_no_with_the_time_on_the_waiver(client, app):
    from app.models.waiver import Waiver
    before = datetime.utcnow() - timedelta(seconds=1)
    assert client.post('/waiver/standalone', data=WALK_IN).status_code == 200
    assert client.post('/waiver/standalone', data=dict(WALK_IN, client_email='yes@example.test',
                                                         may_post='on')).status_code == 200
    no = Waiver.query.filter_by(client_email='walkin@example.test').one()
    yes = Waiver.query.filter_by(client_email='yes@example.test').one()
    assert no.may_post is False and yes.may_post is True
    for waiver in (no, yes):
        assert waiver.may_post_at is not None and before <= waiver.may_post_at <= datetime.utcnow()
