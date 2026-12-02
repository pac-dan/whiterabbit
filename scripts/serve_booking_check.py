"""Local-only server for the booking browser check (GAPS.md G-05, G-14).

Starts the app on a free port on 127.0.0.1 with an empty SQLite file database
in the folder it is given (a temp folder made by the check script). Never
imported by wsgi.py or app.py, and nothing under app/ or config/ imports it.

The payment provider's two calls, create a checkout and read a checkout back,
are replaced here, and only here, by local ones: the browser is sent to a
local page under /__stand-in/ whose Pay button returns to the app's own
success address, and reading that checkout back answers paid only after the
button was pressed. The app's own verify_payment() still checks order, amount
and currency. Email sending is suppressed and captured; nothing leaves this
computer.

Usage:
  python scripts/serve_booking_check.py --db-dir <empty folder> [--no-packages]

Prints one line `READY {json}` with the base address and the local staff
login once the server is listening.
"""
import argparse
import itertools
import json
import secrets
import socket
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db-dir', required=True, help='an empty folder for the database file')
    parser.add_argument('--no-packages', action='store_true',
                        help='make every starter package inactive (the coming-soon state)')
    args = parser.parse_args()
    db_dir = Path(args.db_dir).resolve()
    db_dir.mkdir(parents=True, exist_ok=True)
    db_file = db_dir / 'booking-check.db'
    if db_file.exists():
        raise SystemExit(f'{db_file} already exists; the check needs an empty database')

    import stripe
    from flask import abort, jsonify, redirect, request, render_template_string
    from flask_mail import email_dispatched

    # ---- the payment stand-in: replaces the provider's two calls ----------
    sessions = {}
    numbers = itertools.count(1)
    lock = threading.Lock()

    def stand_in_create(**params):
        with lock:
            number = next(numbers)
        session_id = f'cs_stand_in_{number}'
        item = params['line_items'][0]
        sessions[session_id] = dict(params=params, paid=False, number=number,
                                    amount=item['price_data']['unit_amount'] * item['quantity'],
                                    currency=item['price_data']['currency'],
                                    name=item['price_data']['product_data']['name'])
        return SimpleNamespace(id=session_id, url=request.host_url.rstrip('/') + f'/__stand-in/checkout/{session_id}')

    def stand_in_retrieve(session_id, *unused_args, **unused_kwargs):
        entry = sessions.get(session_id)
        if not entry:
            raise stripe.InvalidRequestError('No such checkout session', 'id')
        params = entry['params']
        return {'id': session_id, 'object': 'checkout.session', 'mode': params['mode'],
                'payment_status': 'paid' if entry['paid'] else 'unpaid',
                'client_reference_id': params['client_reference_id'], 'metadata': dict(params['metadata']),
                'amount_total': entry['amount'], 'currency': entry['currency'],
                'payment_intent': f'pi_stand_in_{entry["number"]}', 'customer_details': {}}

    stripe.checkout.Session.create = staticmethod(stand_in_create)
    stripe.checkout.Session.retrieve = staticmethod(stand_in_retrieve)

    from app import create_app, db
    from app.models.package import Package
    from app.models.public_booking import PublicBooking
    from app.models.user import User

    staff_email = 'staff@booking-check.test'
    staff_password = secrets.token_urlsafe(18)
    app = create_app('development', config_overrides={
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + db_file.as_posix(),
        'SQLALCHEMY_ENGINE_OPTIONS': {},
        'SECRET_KEY': secrets.token_hex(32),
        'STRIPE_SECRET_KEY': 'sk_test_local_stand_in_not_a_real_key',
        'STRIPE_WEBHOOK_SECRET': '',
        'MAIL_SUPPRESS_SEND': True,
        'MAIL_DEFAULT_SENDER': 'bookings@booking-check.test',
        'ADMIN_EMAIL': staff_email,
        'RATELIMIT_ENABLED': False,
        'SITE_URL': '',
    })

    outbox = []
    email_dispatched.connect(lambda message, app: outbox.append(
        {'subject': message.subject, 'to': list(message.recipients)}), weak=False)

    with app.app_context():
        user = User(name='Local check staff', email=staff_email, is_admin=True)
        user.set_password(staff_password)
        db.session.add(user)
        if args.no_packages:
            for package in Package.query.all():
                package.is_active = False
        db.session.commit()
        packages = [dict(id=p.id, name=p.name, price=float(p.price), active=p.is_active)
                    for p in Package.query.order_by(Package.display_order).all()]

    page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Payment stand-in</title>
<style>body{font:16px system-ui,sans-serif;margin:0;padding:24px;max-width:480px}
a{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;background:#222;color:#fff;
text-decoration:none;border-radius:6px}</style></head><body>
<h1>Payment stand-in</h1><p>Local browser check only. No card, no provider, no money.</p>
<p data-amount>{{ name }}: {{ currency|upper }} {{ '%.2f'|format(amount / 100) }}</p>
<p><a id="stand-in-pay" href="{{ pay }}">Pay</a></p></body></html>"""

    @app.route('/__stand-in/checkout/<session_id>')
    def stand_in_checkout(session_id):
        entry = sessions.get(session_id) or abort(404)
        return render_template_string(page, name=entry['name'], amount=entry['amount'], currency=entry['currency'],
                                      pay=f'/__stand-in/checkout/{session_id}/pay')

    @app.route('/__stand-in/checkout/<session_id>/pay')
    def stand_in_pay(session_id):
        entry = sessions.get(session_id) or abort(404)
        entry['paid'] = True
        return redirect(entry['params']['success_url'].replace('{CHECKOUT_SESSION_ID}', session_id), code=303)

    @app.route('/__stand-in/outbox')
    def stand_in_outbox():
        return jsonify(outbox)

    @app.route('/__stand-in/started')
    def stand_in_started():
        # How many checkouts the app asked the provider for, and how many
        # orders it wrote: both stay 0 when no address starts a payment.
        return jsonify(checkouts=len(sessions), orders=PublicBooking.query.count())

    @app.route('/__stand-in/booking/<int:booking_id>')
    def stand_in_booking(booking_id):
        order = db.session.get(PublicBooking, booking_id) or abort(404)
        day = lambda value: value.isoformat() if value else None
        stamp = lambda value: value.strftime('%Y-%m-%d %H:%M') if value else None
        return jsonify(id=order.id, status=order.status, package=order.package_name,
                       amount_cents=order.amount_cents, currency=order.currency, paid=bool(order.paid_at),
                       first_choice=day(order.first_choice_date), second_choice=day(order.second_choice_date),
                       riders=order.riders, riding=order.riding_level, may_post=order.may_post,
                       guest_email_sent_at=stamp(order.guest_email_sent_at),
                       staff_email_sent_at=stamp(order.staff_email_sent_at))

    port = free_port()
    print('READY ' + json.dumps({'base': f'http://127.0.0.1:{port}', 'staff_email': staff_email,
                                 'staff_password': staff_password, 'database': str(db_file),
                                 'packages': packages}), flush=True)
    # debug=False here would switch the app out of development mode and so
    # close payments on this temp-folder database (GAPS.md G-06); keep the
    # mode and turn off only the interactive debugger and the reloader.
    app.run(host='127.0.0.1', port=port, use_debugger=False, use_reloader=False, threaded=True)


if __name__ == '__main__':
    main()
