"""A rider's message is emailed to the team the moment it is saved.

The contact form and the home page Ride with us form both save an Inquiry row first, then call
notify_team(). The email goes to SUPPORT_EMAIL with the rider as reply-to, so pressing Reply in the
inbox answers the rider. A sender that is not set, or a send that fails, is logged and never breaks
the form: the message is already saved and shows on the admin Inquiries page.
"""
import re
import socket

from flask import current_app, url_for
from flask_mail import Message

from app.services.email_service import mail

# The send runs inside the rider's request, so it gives up well before the host's time limit.
SEND_TIMEOUT = 8


def _mail_ready():
    """Sending is possible when it is suppressed and captured (tests) or mail is configured."""
    config = current_app.config
    if config.get('MAIL_SUPPRESS_SEND', current_app.testing):
        return True
    return bool(config.get('MAIL_USERNAME') and config.get('MAIL_PASSWORD'))


def _one_line(value):
    """Typed line breaks are folded to spaces so they can never start a new email header."""
    return re.sub(r'\s+', ' ', value or '').strip()


def notify_team(enquiry):
    """Email one saved enquiry to the team address. True when it was sent. Never raises."""
    config = current_app.config
    to = config.get('SUPPORT_EMAIL') or config.get('ADMIN_EMAIL')
    if not to or not _mail_ready():
        current_app.logger.warning('Enquiry ENQ-%s not emailed: mail is not configured', enquiry.id)
        return False
    try:
        name = _one_line(enquiry.name)
        message = Message(
            subject=f'New message from {name}: {_one_line(enquiry.subject)}'[:180],
            recipients=[to],
            sender=config.get('MAIL_DEFAULT_SENDER') or to,
            reply_to=_one_line(enquiry.email))
        message.body = (
            f'{name} wrote to the crew through the website.\n\n'
            f'Name: {name}\n'
            f'Email: {_one_line(enquiry.email)}\n'
            f'About: {_one_line(enquiry.subject)}\n\n'
            f'{enquiry.message}\n\n'
            f'Press Reply to answer {name} directly.\n'
            f'Every message: {url_for("admin.inquiries", _external=True)}\n'
            f'Reference ENQ-{enquiry.id}\n')
        before = socket.getdefaulttimeout()
        socket.setdefaulttimeout(SEND_TIMEOUT)
        try:
            mail.send(message)
        finally:
            socket.setdefaulttimeout(before)
        return True
    except Exception as exc:  # a failed send must never break the form
        current_app.logger.error('Enquiry ENQ-%s not emailed: %s', enquiry.id, exc)
        return False
