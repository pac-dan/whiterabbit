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
