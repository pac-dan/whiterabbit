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


# --- A failed send (GAPS.md G-09): the booking stays complete, the time stays empty, staff can send again. ---

def _failing_send(monkeypatch):
    def broken(message):
        raise ConnectionError('mail server down')
    monkeypatch.setattr(mail, 'send', broken)


def _staff(app, admin_user):
    from tests.test_booking_date import _admin_login
    staff = app.test_client()
    _admin_login(staff, admin_user)
    return staff


def test_failure_to_send_leaves_the_booking_complete_and_unsent(client, app, package, monkeypatch):  # noqa: F811
    _failing_send(monkeypatch)
    order = paid_order(client, app, package)
    response = client.post(f'/payment/book-time/{package.id}',
                           data=dict(good_answers(), token=access_token(order)))
    assert response.status_code == 302 and '/payment/complete' in response.headers['Location']
    db.session.refresh(order)
    assert order.status == 'date_requested' and order.date_requested_at is not None
    assert order.guest_email_sent_at is None and order.staff_email_sent_at is None
    assert PublicBooking.query.count() == 1


def test_failure_shows_not_sent_and_the_send_again_button_on_the_admin_page(client, app, package,
                                                                            admin_user, monkeypatch):  # noqa: F811
    _failing_send(monkeypatch)
    order = paid_order(client, app, package)
    client.post(f'/payment/book-time/{package.id}', data=dict(good_answers(), token=access_token(order)))
    page = _staff(app, admin_user).get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'Email to the guest: not sent' in page and 'Email to staff: not sent' in page
    assert 'Send again' in page and f'/admin/bookings/{order.id}/send-emails-again' in page


def test_failure_then_send_again_button_sends_both_and_stores_when(client, app, package, admin_user, monkeypatch):  # noqa: F811
    _failing_send(monkeypatch)
    order = paid_order(client, app, package)
    client.post(f'/payment/book-time/{package.id}', data=dict(good_answers(), token=access_token(order)))
    monkeypatch.undo()
    app.config['ADMIN_EMAIL'] = 'staff@example.test'
    app.config['SUPPORT_EMAIL'] = 'support@example.test'
    staff = _staff(app, admin_user)
    with mail.record_messages() as outbox:
        response = staff.post(f'/admin/bookings/{order.id}/send-emails-again')
    assert response.status_code == 302
    assert sorted(m.recipients[0] for m in outbox) == ['rider@example.test', 'staff@example.test']
    db.session.refresh(order)
    assert order.guest_email_sent_at is not None and order.staff_email_sent_at is not None
    page = staff.get(f'/admin/bookings/{order.id}').get_data(as_text=True)
    assert 'Email to the guest: sent' in page and 'Email to staff: sent' in page
    assert f'/admin/bookings/{order.id}/send-emails-again' not in page


def test_failure_of_one_email_only_send_again_sends_just_the_missing_one(client, app, package,
                                                                         admin_user, monkeypatch):  # noqa: F811
    real_send = mail.send

    def staff_fails(message):
        if message.recipients == ['staff@example.test']:
            raise ConnectionError('mail server down')
        return real_send(message)
    order = paid_order(client, app, package)
    app.config['ADMIN_EMAIL'] = 'staff@example.test'
    monkeypatch.setattr(mail, 'send', staff_fails)
    client.post(f'/payment/book-time/{package.id}', data=dict(good_answers(), token=access_token(order)))
    db.session.refresh(order)
    assert order.guest_email_sent_at is not None and order.staff_email_sent_at is None
    guest_time = order.guest_email_sent_at
    monkeypatch.undo()
    with mail.record_messages() as outbox:
        _staff(app, admin_user).post(f'/admin/bookings/{order.id}/send-emails-again')
    assert [m.recipients for m in outbox] == [['staff@example.test']]
    db.session.refresh(order)
    assert order.staff_email_sent_at is not None and order.guest_email_sent_at == guest_time


def test_failure_send_again_button_is_closed_to_guests(client, app, package):  # noqa: F811
    order, _ = submit_date_page(client, app, package)
    with mail.record_messages() as outbox:
        app.test_client().post(f'/admin/bookings/{order.id}/send-emails-again')
    assert outbox == []
