"""A rider's message reaches the team's inbox (Dan, 13 Dec 2026: he sent the form and saw nothing arrive).

The contact form and the home page Ride with us form each email the team address the moment the message
is saved. Reply goes to the rider. A sender that is not set, or a send that fails, never breaks the form.
"""
from app.models.inquiry import Inquiry
from app.services import enquiry_emails
from app.services.email_service import mail

NOTE = {'name': 'Sam Rider', 'email': 'sam@example.com', 'subject': 'Riding next week',
        'message': 'Four of us are in Bansko from Monday. Where do we meet you?'}


def test_contact_form_emails_the_team_with_the_rider_as_reply_to(client, app):
    with mail.record_messages() as outbox:
        r = client.post('/contact', data=NOTE)
    assert r.status_code == 302
    assert len(outbox) == 1
    sent = outbox[0]
    assert sent.recipients == [app.config['SUPPORT_EMAIL']] == ['social@momentumclips.com']
    assert sent.reply_to == 'sam@example.com'
    assert sent.subject == 'New message from Sam Rider: Riding next week'
    with app.app_context():
        row = Inquiry.query.one()
    for part in ('Sam Rider', 'sam@example.com', 'Riding next week', NOTE['message'], f'ENQ-{row.id}', '/admin/inquiries'):
        assert part in sent.body


def test_ride_with_us_form_emails_the_team(client):
    with mail.record_messages() as outbox:
        client.post('/ride-with-us', data={'name': 'Ana', 'email': 'Ana@Example.com', 'when': '12 to 19 January',
                                           'phone': '+359 88 000 0000', 'riders': '3'})
    assert len(outbox) == 1
    sent = outbox[0]
    assert sent.reply_to == 'ana@example.com' and sent.subject == 'New message from Ana: Ride with us'
    for part in ('12 to 19 January', '+359 88 000 0000', 'How many: 3'):
        assert part in sent.body


def test_a_message_that_is_refused_emails_nobody(client):
    with mail.record_messages() as outbox:
        assert client.post('/contact', data={**NOTE, 'email': 'not-an-email'}).status_code == 400
        client.post('/ride-with-us', data={'name': 'Sam', 'email': 'not-an-email'})
    assert outbox == []


def test_a_failed_send_still_saves_the_message_and_tells_the_rider(client, app, monkeypatch):
    def broken(message):
        raise OSError('mail server did not answer')
    monkeypatch.setattr(mail, 'send', broken)
    r = client.post('/contact', data=NOTE, follow_redirects=True)
    assert r.status_code == 200 and 'Your message is saved with the team. Reference ENQ-' in r.get_data(as_text=True)
    assert client.post('/ride-with-us', data={'name': 'Ana', 'email': 'ana@example.com'}).headers['Location'].endswith('/?sent=yes#ride')
    with app.app_context():
        assert Inquiry.query.count() == 2


def test_no_sender_set_means_no_send_and_no_error(client, app, monkeypatch):
    called = []
    monkeypatch.setattr(mail, 'send', lambda message: called.append(message))
    monkeypatch.setitem(app.config, 'MAIL_SUPPRESS_SEND', False)
    monkeypatch.setitem(app.config, 'MAIL_USERNAME', None)
    monkeypatch.setitem(app.config, 'MAIL_PASSWORD', None)
    assert client.post('/contact', data=NOTE).status_code == 302
    assert called == []
    with app.app_context():
        assert Inquiry.query.count() == 1


def test_line_breaks_typed_into_a_name_or_subject_cannot_break_the_email(client):
    with mail.record_messages() as outbox:
        client.post('/contact', data={**NOTE, 'name': 'Sam\r\nBcc: someone@example.com', 'subject': 'Hello\nthere'})
    assert len(outbox) == 1
    assert '\n' not in outbox[0].subject and '\r' not in outbox[0].subject
    assert outbox[0].subject == 'New message from Sam Bcc: someone@example.com: Hello there'


def test_the_send_gives_up_after_a_few_seconds():
    assert 3 <= enquiry_emails.SEND_TIMEOUT <= 10
