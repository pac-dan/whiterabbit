# Momentum Clips

The website for Momentum Clips: snowboard filming in Bansko, your own film
crew for the day. Guests pick a package, pay for it on Stripe's hosted
checkout, sign the waiver, ask for their days, and get an email saying the
day is confirmed only when staff confirm it. Staff run everything from the
admin at `/admin/`.

It is a Flask app with Jinja templates and plain JavaScript. There is no
JavaScript build step and guests never make an account.

## What it does

- **Public pages:** the homepage film journey, packages and each package's
  page, the showcase and gallery, reviews, about, FAQ, contact, booking terms
  (`/booking-terms`), privacy (`/privacy`), feedback, and the sticker links
  under `/s/`.
- **Booking, one page per step:** a guest goes through four pages.
  1. The package page: `Book this session` goes to Stripe's hosted checkout.
     Card details never touch this app.
  2. Back from Stripe, the server reads the payment back from Stripe (or takes
     its signed webhook) before anything unlocks. Then the waiver page, with a
     separate, unticked box for permission to post clips.
  3. The date page: first and second choice of day, how many riders, how they
     ride, a phone number and a note. The booking is then `date requested`,
     never "confirmed".
  4. The confirmation page, and two emails: one to the guest, one to the staff
     address.
- **Walk-in waiver** at `/waiver/standalone`. It does not make a booking.
- **Admin** (staff only): bookings with every date-form answer, permission to
  post, the emails' sent times and `Send again`, film delivery; packages,
  films, reviews, waivers, enquiries, subscribers, stickers, and the
  readiness page at `/admin/readiness`.
- **Bookings kept:** when the database is SQLite in memory or under a temp
  folder, and the app is not in debug or testing mode, checkout takes no
  payment and the admin dashboard says so.

## Run it

On this PC there is no virtual environment in this folder; use the base
checkout's Python and install nothing.

```powershell
# Settings: copy env.example to .env and fill in what you have.
# Only SECRET_KEY and DATABASE_URL are needed to start; payment and email
# settings may be missing and those features then stay closed.
Copy-Item C:/Users/Dan/dan_file/white-rabbit-run-business/env.example C:/Users/Dan/dan_file/white-rabbit-run-business/.env

# Start the site on http://127.0.0.1:5000
C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m flask --app C:/Users/Dan/dan_file/white-rabbit-run-business/wsgi.py run --debug

# Make the first staff account (asks for the password privately)
C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m flask --app C:/Users/Dan/dan_file/white-rabbit-run-business/wsgi.py create-admin --email OWNER_EMAIL --name OWNER_NAME

# Print what is set up and what is missing, without any secret value
C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m flask --app C:/Users/Dan/dan_file/white-rabbit-run-business/wsgi.py service-readiness
```

On a fresh, empty database the three starter packages are added at startup.
In production the app runs under gunicorn (`gunicorn wsgi:app`, see
`Procfile`) or on Vercel (`vercel.json`, `api/`).

## Tests

```powershell
# The whole Python suite (payment calls are mocked; nothing goes online)
C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m pytest C:/Users/Dan/dan_file/white-rabbit-run-business/tests/ -q --rootdir C:/Users/Dan/dan_file/white-rabbit-run-business -p no:cacheprovider

# The wording check on public pages and emails
C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe C:/Users/Dan/dan_file/white-rabbit-run-business/scripts/check_wording.py

# A booking end to end in installed Chrome, with a local payment stand-in
# that lives only in scripts/serve_booking_check.py
node C:/Users/Dan/dan_file/white-rabbit-run-business/scripts/check_booking_flow.mjs
```

Browser checks start and stop their own local server with an empty database
in a temp folder; no check talks to the internet and no email leaves the
machine.

## Docs

- [Running the studio](docs/functional-operations.md): the admin, payments,
  the booking steps, waivers, delivery, enquiries and staff accounts.
- [Legal check](docs/legal-check.md): the waiver, booking terms and privacy
  wording waiting for a lawyer.
- [October open items](docs/october-open-items.md): what was closed and what
  was parked.
- [Content drop-in](docs/content-drop-in.md) and [shot list](docs/shot-list.md):
  adding real films and photos.
- [Film journey](docs/video-journey.md) and
  [texture and motion](docs/texture-and-motion.md): how the homepage is built.

The older notes under `docs/development/`, `docs/deployment/` and
`docs/getting-started/` describe the app before the October clean-up (the
retired AI, social posting and phone services and their keys). They are not
current; follow this README and the docs above instead.

## Contact

Bansko, Bulgaria. support@momentumclips.com

Proprietary. All rights reserved.
