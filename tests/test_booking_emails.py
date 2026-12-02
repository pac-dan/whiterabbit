"""Booking emails (GAPS.md G-09). Sending is suppressed and captured; nothing leaves the machine."""
import re

from app import db
from app.models.public_booking import PublicBooking
from app.services.checkout_service import access_token
from app.services.email_service import mail
from tests.test_booking_date import paid_order, good_answers, package  # noqa: F401  (fixture)

BANNED = re.compile(r'\b(tours?|lessons?|coach|coaching|instructor|instruct|instruction|guides?|guided|guiding|'
                    r'teach|teaching|official|sky bansko)\b', re.I)
NO_PROMISE = re.compile(r'\b(refund|drone|within \d+|hours?|delivered in|meet(ing)? (at|point))\b', re.I)


def submit_date_page(client, app, package, **changes):
    order = paid_order(client, app, package)
    app.config['ADMIN_EMAIL'] = 'staff@example.test'
    app.config['SUPPORT_EMAIL'] = 'support@example.test'
    with mail.record_messages() as outbox:
        response = client.post(f'/payment/book-time/{package.id}',
                               data=dict(good_answers(**changes), token=access_token(order)))
    assert response.status_code == 302
    db.session.refresh(order)
    return order, outbox


def _both(msg):
    return msg.body + '\n' + msg.html


def test_date_page_sent_one_guest_and_one_staff_email_and_stores_when(client, app, package):
    order, outbox = submit_date_page(client, app, package)
    assert len(outbox) == 2
    guest = [m for m in outbox if m.recipients == ['rider@example.test']]
    staff = [m for m in outbox if m.recipients == ['staff@example.test']]
    assert len(guest) == 1 and len(staff) == 1
    assert order.status == 'date_requested'
    assert order.guest_email_sent_at is not None and order.staff_email_sent_at is not None


def test_guest_email_sent_with_the_g09_contents(client, app, package):
    order, outbox = submit_date_page(client, app, package)
    guest = next(m for m in outbox if m.recipients == ['rider@example.test'])
    assert guest.subject == 'Your booking with Momentum Clips'
    assert guest.body and guest.html
    first = order.first_choice_date.strftime('%a %d %b %Y')
    second = order.second_choice_date.strftime('%a %d %b %Y')
    for part in (guest.body, guest.html):
        assert order.package_name in part
        assert f'EUR {order.amount_cents / 100:.2f}' in part
        assert first in part and second in part
        assert 'We will confirm your day by email. Nothing is fixed until we do.' in part
        assert 'If the weather or the lifts stop us, we move your day.' in part
        assert '/booking-terms' in part
        assert 'support@example.test' in part
    assert not BANNED.search(_both(guest)) and not NO_PROMISE.search(_both(guest))


def test_staff_email_sent_with_the_g09_contents(client, app, package):
    order, outbox = submit_date_page(client, app, package)
    staff = next(m for m in outbox if m.recipients == ['staff@example.test'])
    assert staff.subject == f'New booking: {order.package_name}'
    assert staff.body and staff.html
    for part in (staff.body, staff.html):
        for fact in ('Test Rider', 'rider@example.test', '+359 88 123 4567',
                     order.first_choice_date.strftime('%a %d %b %Y'), order.second_choice_date.strftime('%a %d %b %Y'),
                     'Riders:', 'Comfortable on blue and red runs', 'Two of us, one on a splitboard.',
                     'May post:', f'/admin/bookings/{order.id}'):
            assert fact in part, fact
    assert 'May post: no' in staff.body
    assert not BANNED.search(_both(staff)) and not NO_PROMISE.search(_both(staff))


def test_staff_email_sent_without_phone_says_not_given(client, app, package):
    order, outbox = submit_date_page(client, app, package, phone='', notes='')
    staff = next(m for m in outbox if m.recipients == ['staff@example.test'])
    assert 'Phone: Not given' in staff.body and 'Note: Not given' in staff.body


def test_sent_only_once_when_the_date_page_is_sent_again(client, app, package):
    order, outbox = submit_date_page(client, app, package)
    first_times = (order.guest_email_sent_at, order.staff_email_sent_at)
    with mail.record_messages() as again:
        response = client.post(f'/payment/book-time/{package.id}',
                               data=dict(good_answers(), token=access_token(order)))
    assert response.status_code == 302 and again == []
    db.session.refresh(order)
    assert (order.guest_email_sent_at, order.staff_email_sent_at) == first_times
    assert PublicBooking.query.count() == 1
