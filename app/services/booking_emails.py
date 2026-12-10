"""Booking emails (GAPS.md G-09): one to the guest, one to the staff address.

Sent once the date page is submitted. Each email is sent on its own and the
time it went is stored on the booking (guest_email_sent_at,
staff_email_sent_at). A failed send leaves that time empty and never breaks
the booking; staff can send again from the admin booking page.
"""
from datetime import datetime
from app.utils.clock import utc_now

from flask import current_app, render_template, url_for
from flask_mail import Message

from app import db
from app.services.email_service import mail

GUEST_SUBJECT = 'Your booking with Momentum Crew'
STAFF_SUBJECT = 'New booking: {package}'


def _mail_ready():
    """Sending is possible when it is suppressed and captured (tests) or mail is configured."""
    config = current_app.config
    if config.get('MAIL_SUPPRESS_SEND', current_app.testing):
        return True
    return bool(config.get('MAIL_USERNAME') and config.get('MAIL_PASSWORD'))


def _site_url(path):
    return url_for('main.index', _external=True).rstrip('/') + path


def _day(value):
    return value.strftime('%a %d %b %Y') if value else 'Not given'


def email_facts(order):
    """Everything the two templates show, in one place."""
    return {
        'booking': order,
        'package_name': order.package_name,
        'amount_paid': f'EUR {order.amount_cents / 100:.2f}' + (
            f' (deposit). Still to pay after your session: EUR {order.balance_cents / 100:.2f}' if order.balance_due else ''),
        'first_choice': _day(order.first_choice_date),
        'second_choice': _day(order.second_choice_date),
        'riders': order.riders,
        'riding_level': order.riding_level or 'Not given',
        'phone': order.contact_phone or 'Not given',
        'notes': order.rider_notes or 'Not given',
        'may_post': 'yes' if order.may_post else 'no',
        'terms_url': _site_url('/booking-terms'),
        'admin_url': url_for('admin.view_booking', booking_id=order.id, _external=True),
        'support_email': current_app.config.get('SUPPORT_EMAIL', ''),
    }


def _send(to, subject, template, facts):
    if not to or not _mail_ready():
        current_app.logger.warning('Booking email %s not sent: mail is not configured', template)
        return False
    try:
        msg = Message(subject=subject, recipients=[to],
                      sender=current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('SUPPORT_EMAIL'))
        msg.body = render_template(f'emails/{template}.txt', **facts)
        msg.html = render_template(f'emails/{template}.html', **facts)
        mail.send(msg)
        return True
    except Exception as exc:  # a failed send must never break the booking
        current_app.logger.error('Booking email %s not sent: %s', template, exc)
        return False


def send_booking_emails(order):
    """Send whichever of the two emails has not gone yet; store when each went.

    Returns {'guest': bool, 'staff': bool}: True when that email is sent (now or before).
    """
    facts = email_facts(order)
    if not order.guest_email_sent_at and _send(order.customer_email, GUEST_SUBJECT, 'booking_guest', facts):
        order.guest_email_sent_at = utc_now()
    if not order.staff_email_sent_at and _send(current_app.config.get('ADMIN_EMAIL'),
                                               STAFF_SUBJECT.format(package=order.package_name),
                                               'booking_staff', facts):
        order.staff_email_sent_at = utc_now()
    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error('Booking email times not stored: %s', exc)
    return {'guest': bool(order.guest_email_sent_at), 'staff': bool(order.staff_email_sent_at)}
