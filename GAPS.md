# Gaps — Momentum Clips, plan 2: open for business

Every question a builder would otherwise guess, answered. "(my call)" marks a
decision made by the Foreman at intake. "(assumption)" marks a pick that was
put to Dan and not changed by him, but that he has not said yes to in words.
Builders do not re-decide either kind.

## G-01 What this run starts from

Answered (my call). Plan 1 (the immersive scroll) must already be in the
branch this run starts from. The run relies on these from plan 1:
`scripts/check_wording.py`, the independence line in the public footer,
`docs/legal-check.md`, `tests/test_public_footer.py`, and the wording rules
of plan 1 (copied into G-13 below). If `scripts/check_wording.py` is missing
from the worktree, the first job stops and says so in the report; it does
not rebuild plan 1.

## G-02 The three working assumptions

Answered (assumption, all three).

- Paying: the full price is paid up front on the site. No deposit, no
  part-payment, no discount codes.
- Bad weather, closed lifts, illness or injury: the date is moved to another
  day. There is no automatic refund. Any refund is decided by the owners and
  made by them in Stripe. This is draft wording for the legal check.
- Prices: the starting prices of G-03. Dan, 27 Nov: "kind of go off general
  pricing from what you see in competition in the same market ... Let's
  start there. We will do a review. If we see that it's a bit too much, too
  little, we can change it on the spot." The numbers come from the research
  file named in NOTES.md and are its judgement; his approval of this plan is
  his yes to them as a start.

The research also suggested a 50% deposit and a full refund when weather
stops a session that cannot be moved. Those were not taken up: the two
assumptions above stand until Dan says otherwise.

## G-03 The packages

Answered. Tiers, prices and what each includes: approved by Dan on 2026-11-28
("Yes, approve", in answer to "Do you approve the three tiers at €220, €650 and €1,390 — yes, or change something?"), from
`C:/Users/Dan/dan_file/.runs/2026-11-27-finish-three/research/clips-packages-v2.md`.
The field values below (duration, video_count, wording) are my call; the owner
edits every word and number in the admin.

Three packages are added to the catalogue when the packages table is empty,
by a function that runs at startup after the tables are made. It is skipped
when the app is in testing mode and tests call it directly. It never runs
twice and never touches a table that already has a row.

1. `Plateau Session` — EUR 220, duration 2 hours, up to 4 riders, 2 videos, order 1.
   Description: `Meet us at the gondola. Two hours of filming from the moment we reach Banderishka Polyana.`
   Features, one per line: `A 60 to 90 second edited film`, `One vertical cut for your phone`, `10 photos`, `On your private film page within 3 days`.
2. `Two Days and a Night` — EUR 650, duration 6 hours, up to 4 riders, 3 videos, order 2.
   Description: `About three hours of filming each day, and a night out in between: dinner at a mehana, then two bars, with one of us hosting.`
   Features: `A 2 to 3 minute edited film`, `2 vertical reels`, `25 photos`, `A teaser the next morning, everything within 5 days`, `We pick the runs and lead you between spots`.
3. `Hosted Weekend` — EUR 1390, duration 11 hours, up to 4 riders, 4 videos, order 3.
   Description: `Three days. We meet you the morning you arrive, show you the town, sort your rental and lift passes, ride and film with you every day, take you to dinner and on the pub crawl.`
   Features: `A short highlight every evening`, `A 3 to 5 minute trip film`, `3 vertical reels`, `40 photos`, `Pub crawl tickets for your group`, `Everything within 7 days of your last day`.

All three: `is_active` true, `includes_drone` false (drone filming over the
pistes is not cleared: the ski area is inside Pirin National Park). The price
is for the group, not per rider; the package page says
`One price for your group of up to 4. Lift passes, rental, food and drinks are yours.`
and `More than 4 riders? Talk to us.` with a link to the contact page.

Under the three packages, one block titled `Build your own`:
`Half days, full days, a whole week, extra hours, a hosted night out: tell us what you want and we will quote.`
with a button to the contact page. It is not a package row and has no price.
The add-on prices in the research file are for the owners' quotes; none of
them is shown on the site.

Having prices on the page does not mean money can be taken: with no payment
key set, or with a database that would forget the booking, checkout sends
the visitor to the contact page as now (G-06).

Rules that keep an unpriced package from being sold:
- A package with price 0 cannot be made active in the admin; the form says
  `Set a price before publishing`.
- Checkout already refuses a package that is inactive or priced at 0. Keep
  that.
- The public pages show only active packages, as now. With none active the
  packages page keeps its "coming soon" block and its `Talk to us` button.
- The starter function runs only on an empty packages table, so a price the
  owner has changed is never put back.

A new optional text field on a package, `duration_label`, replaces
"N hours on the mountain" on the public pages when it is set. It is editable
in the admin package form.

The line `Follow-cam & drone` on the packages page is removed, and no public
page promises drone shots unless the package it describes has
`includes_drone` set. No public page promises a delivery time.

## G-04 The booking steps

Answered (my call). Order, each on its own page, each usable at 375x812:

1. The package page: `Book this session` goes to the payment provider's
   hosted checkout. Card details never touch this app. (Exists.)
2. Back from payment, verified by the server: the waiver page. (Exists.)
3. The date page (replaces the bare calendar link page). A form:
   - `First choice of day` (date, required, today or later, within 180 days)
   - `Second choice` (date, optional)
   - `How many riders` (1 to the package's `max_riders`, required)
   - `How do you ride?` (one of `First week on a board`, `Comfortable on blue and red runs`, `Anywhere on the mountain`, required)
   - `Phone or WhatsApp, so we can find you on the day` (optional, at most 30 characters)
   - `Anything we should know?` (optional, at most 1000 characters)
   If the package has a calendar link set, it is shown under the form as
   before. A booking is `date requested` after this step, never "confirmed".
4. The confirmation page: what was bought, the amount paid, the days asked
   for, and the line `We will confirm your day by email. Nothing is fixed until we do.`

The answers are stored on the booking and shown on the admin booking page.
Staff confirm the real day in the admin as now. Every page of the flow
carries `noindex`. Signed links stay bound to one order, as now.

The "How do you ride?" answer closes the October open item about storing
screening answers; `includes/signup_screening.html` is not used elsewhere.

## G-05 The payment provider in this run

Answered (my call). No Stripe key exists and none is created.

- Python tests mock the provider's calls, the way
  `tests/test_functional_commerce.py` does.
- The browser check uses a stand-in that lives only in
  `scripts/serve_booking_check.py`: that script starts the app on a free
  port with an empty file database and replaces the provider's two calls
  (create a checkout, read a checkout back) with local ones, so the browser
  is sent to a local page that returns to the app as a paid order.
- Nothing under `app/` or `config/` may contain a stand-in, a bypass, a test
  card, or a flag that marks an order paid without the provider's verified
  answer. `tests/test_no_payment_bypass.py` proves it by reading the source.
- Currency stays EUR. Amounts stay taken from the catalogue at checkout and
  frozen on the order.

## G-06 The database

Answered (my call).

- A hosted Postgres database is the owner's step (DAN-PACK). The app already
  reads `DATABASE_URL` and already has the Postgres driver. The run cannot
  reach one and does not try.
- "Kept" means: not SQLite in memory and not a SQLite file under a temp
  folder (`/tmp`, `%TEMP%`). One function, `bookings_are_kept()`, decides
  it. Proved with a file database: make a booking, start a second app on the
  same file, find the booking.
- When the app is not in debug or testing mode and bookings are not kept:
  checkout does not start a payment and sends the visitor to the contact
  page with the existing "online payment is unavailable" message; `/health`
  reports `bookings_kept: false`; the admin dashboard shows a red line
  `Bookings are not being kept. Do not take payments.`
- New columns: after `db.create_all()`, one small function adds any column a
  model has that its table lacks (nullable columns only, `ALTER TABLE ADD
  COLUMN`, works on SQLite and Postgres, a failure because another instance
  got there first is ignored). Proved on a database made in the old shape.
  No Alembic step is added for the owner. `migrations/` is left as it is and
  `migrations/README` gains one line saying it is not used.
- Every new column in this plan is nullable or has a default.

## G-07 The waiver

Answered (my call; draft for the legal check).

- `CURRENT_WAIVER_VERSION` becomes `1.1`. Old signed waivers keep `1.0`.
- Section 6 of the text ("MEDIA RELEASE", which lets the company use any
  footage for any purpose) is replaced, exactly, by:
  `6. FILM AND PHOTOS`
  `Momentum Clips films me in order to make my film. Momentum Clips will not post or publish footage that shows me unless I have ticked the separate permission box. I can withdraw that permission at any time by writing to Momentum Clips, and footage already posted will then be taken down.`
- Section 1 keeps "snowboard filming and videography services". Add one
  sentence to it, exactly: `Momentum Clips is a film crew. It does not guide, teach or supervise my riding, and I choose where and how I ride.`
- Nothing else in the text changes. The walk-in waiver page uses the same
  text.
- Customers do not see the word "draft". The draft state is shown to staff
  on the readiness page (G-11) and written in `docs/legal-check.md`.

## G-08 Permission to post

Answered (assumption: opt-in, never on by default).

- On the waiver page, a separate tick box, not ticked, not required:
  `You may post clips that show me on Momentum Clips' pages. (Optional. You can change your mind at any time.)`
- Stored on the booking: yes or no, and when. Shown on the admin booking
  page as `May post: yes` or `May post: no`, with a staff button to set it
  to no. Staff cannot set it to yes.
- The walk-in waiver gets the same box, stored on the waiver.

## G-09 Booking emails

Answered (my call). Sent once the date page is submitted. A failed send
never breaks the booking; the time each was sent is stored, and the admin
booking page has a `Send again` button.

To the guest, subject `Your booking with Momentum Clips`, plain text and
HTML, containing: the package name, the amount paid, the days asked for, the
line `We will confirm your day by email. Nothing is fixed until we do.`, the
line `If the weather or the lifts stop us, we move your day.`, a link to the
booking terms page, and the support email address.

To the staff address (`ADMIN_EMAIL`), subject `New booking: ` followed by
the package name, containing: guest name and email, phone if given, days
asked for, riders, riding answer, the note, whether posting is allowed, and
a link to the admin booking page.

No email promises a delivery time, a named place, drone shots, or a refund.

## G-10 The booking terms page

Answered (assumption for the content; draft for the legal check). Route
`/booking-terms`, linked from the footer, the package page, the waiver page
and the guest email. Title and heading `Booking terms`. Body, exactly:

`You pay the full price when you book.`
`Your day is fixed only when we confirm it by email.`
`If the weather, closed lifts, illness or injury stop the session, we move it to another day of your stay. If no other day works, write to us and we will sort it out together.`
`You need your own lift pass, your own kit and your own insurance.`
`We are a film crew. We do not guide, teach or supervise your riding.`
`We post clips that show you only if you have said we may.`
`Questions: ` followed by the support email address.

The two words "guide" and "teach" on this page and in the waiver are the
only new uses allowed; `scripts/check_wording.py` is told about these two
places and nowhere else.

## G-11 The readiness page and the go-live list

Answered (my call).

Staff page `/admin/readiness`, linked from the admin menu. One line each,
`Ready` or `Not ready` with what to do, and no secret value ever shown:
bookings are kept; payment key present, and whether it is a test or a live
key; payment webhook secret present; email sender set; at least one package
published with a price; a staff account exists; the waiver and terms have
been legally checked (reads `LEGAL_CHECKED`, default no); the site address
is the main address (reads `SITE_URL`, default no). The same facts are
printed, without secrets, by the existing `service-readiness` command.

`docs/go-live.md`: the owner's steps in order, each with what to click or
type, the name of each setting, and how to tell it worked. Sections, in this
order: `## 1. Database`, `## 2. Payments`, `## 3. Email`,
`## 4. Staff account`, `## 5. Packages and prices`, `## 6. Main address`,
`## 7. One real test booking`, `## 8. Legal check`. It names settings, never
values. The payments section says exactly what "working" needs, as a
checklist: (a) `STRIPE_SECRET_KEY` set where the site runs; (b) a webhook
in the Stripe dashboard pointing at `/payment/webhook` on the site's real
address, for the events `checkout.session.completed` and
`checkout.session.async_payment_succeeded`; (c) that webhook's signing
secret in `STRIPE_WEBHOOK_SECRET`; (d) the site redeployed; (e) one booking
paid with Stripe's test card while the key is a test key; (f) the same
again with the live key and a real card, then refunded in Stripe. It says
that having a Stripe account is not enough by itself: as seen by setting
name on 27 Nov 2026, the hosting project had a database address and a
secret key and no payment or email setting at all. It says plainly that hosting a business on a free hosting plan may
break that host's terms and tells the owner to check before going live.

Production start-up: only `SECRET_KEY` and `DATABASE_URL` are required.
`ANTHROPIC_API_KEY` is no longer required or read. Missing payment or email
settings do not stop the site; they show on the readiness page and those
features fail closed as they do now.

## G-12 The October clean-up

Answered (my call). `docs/october-open-items.md` lists all nine items from
the October runs, each marked `Closed:` with how, or `Parked:` with why.

- Removed: `app/routes/booking.py`, `app/templates/booking/`,
  `app/services/ai_service.py`, `app/services/social_service.py` and their
  imports, the admin "social" page and its menu link, `CLAUDE_MODEL` and the
  other Claude, Retell and Ayrshare settings, and the matching lines of
  `env.example`. The database models stay, including `Booking`.
- `requirements.txt`: `anthropic`, `retell-sdk` and `APScheduler` are
  removed once nothing under `app/`, `config/`, `api/`, `wsgi.py` or
  `app.py` imports them. No version is raised and nothing is installed:
  the major-version bumps (gunicorn, Flask-CORS, Pillow, pytest) are
  `Parked:` because the run may not install packages to test them.
- `README.md` is rewritten to describe the app as it is: what it does, how
  to run it and its tests on this PC, where the docs are. No retired
  feature is mentioned.
- The Feedback table needs no migration: it is made at startup. `Closed:`.
- Deprecation warnings (`datetime.utcnow`, `Query.get`): fixed in files this
  run edits; the rest `Parked:`.
- Email provider, scheduled follow-up emails and the screen to send emails:
  `Parked:` to plan 3 and the go-live list.

## G-13 Wording

Answered (my call, carried from plan 1). On every public page, email and
page title: no lift company name, no Sky Bansko, no "official", and none of
tour, tours, lesson, lessons, coach, coaching, instructor, instruct,
instruction, guide, guides, guided, guiding, teach, teaching as whole words,
except in the places plan 1 allowed and the two of G-07 and G-10. Words to
use: "snowboard filming in Bansko", "your own film crew for the day".
`scripts/check_wording.py` is extended to read the email templates and the
new pages. Existing wording that breaks the line is rewritten.

## G-14 Tools, Python and tests

Answered (my call).

- The worktree has no virtual environment. Use the base checkout's Python:
  `C:/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe`. Install
  nothing. Disk space is tight.
- Browser checks use installed Google Chrome through Playwright, found the
  way `scripts/check_video_journey.mjs` finds it. No `npm install`.
- Each browser script starts and stops its own local server on a free port
  with its own empty database file in a temp folder. No check talks to the
  internet. No email leaves the machine: sending is suppressed and captured.
- A verify may run from any working folder.
- Evidence and screenshots go under the run folder.

## G-15 What this plan leaves alone

Answered (my call). The homepage journey, the sticker link, the showcase
page and the shot list (plan 1). The film tracker, the guest's private film
page, follow-up emails and the guest-day page (plan 3). The 3D mountain
(plan 4). A fault found there is written in the report and not fixed.

## G-17 The privacy page

Answered (my call; draft for the legal check). The site takes names, email
addresses and signed waivers and has no privacy page. Route `/privacy`,
title and heading `Privacy`, linked from the footer, the waiver page and
the date page. It says, in short plain lines, what the site stores and
why, taken from the code and nothing else: the name and email a guest
gives, the answers on the date page, the signed waiver with its time,
internet address and browser, whether posting is allowed, contact and
feedback messages, newsletter addresses; that card details go to the
payment provider and never reach this site; that sticker scans are counted
with nothing about the visitor; that the site sets one cookie to keep a
booking in progress and uses none for tracking; and who to write to
(`SUPPORT_EMAIL`) to see, correct or delete one's details. It does not name
a company, an address or a time limit for keeping data: those are questions
in `docs/legal-check.md` under `## Privacy`. If a public page loads a font
or script from another company's server, the page says so and names it.

## G-18 Being found on Google

Answered (my call). Dan, 27 Nov: "even get some natural SEO off it as well
pretty soon."

On every public page:
- its own title, at most 60 characters, and its own description, at most
  160, both naming what the page is about; the place and the service
  ("snowboard filming in Bansko") appear in the title of the homepage, the
  packages page and the service page;
- a canonical address built from `SITE_URL` (the request's own address when
  it is unset), and title, description and image for link previews;
- one `h1`.
Pages that must not be indexed carry `noindex`: every payment step, the
admin, the login pages, `/showcase`, error pages.

`/robots.txt` allows everything except `/admin`, `/auth`, `/payment`, `/s/`
and `/api`, and names the sitemap. The sitemap lists every indexable public
page, the new ones included, and nothing else.

Data search engines read (JSON-LD, valid JSON, taken from real values only):
the business on the homepage (name, site address, the area served as Bansko,
Bulgaria; no street address, phone, rating or review is invented), each
active priced package as an offer on the packages and service pages, and the
FAQ entries on the FAQ page.

One service page, `/snowboard-filming-bansko`, title
`Snowboard & Ski Filming in Bansko | 2 Hours, 2 Days or a Hosted Weekend`. It says what
the service is, shows the active packages with their prices and a button to
each, the booking steps of G-04 in four short lines, three FAQ entries, and
links to the booking terms. It uses these phrases in natural sentences, once
each at least: `Bansko ski videographer`, `snowboard video Bansko`,
`ski filming Bansko`, `film my ski holiday`.

Three tips pages, linked from the footer and from each other, each 300 to
600 words, each ending with a link to the service page:
- `/tips/what-to-wear-on-camera`
- `/tips/getting-the-best-snowboard-video`
- `/tips/your-bansko-snowboard-holiday-on-film`

What the tips pages may say: practical advice about being filmed on a
snowboard or skis that is true anywhere (colours that show against snow,
riding the same line twice, warming up before the camera is on, charging a
phone), and these facts about the place and no others: Bansko is a town in
Bulgaria below the Pirin mountains, and a gondola runs from the town up to
the ski area. What they may not say: piste or lift names, the lift company,
opening dates, prices of anything but our own packages, snow or weather
claims, other businesses, drone promises, delivery times, or any banned
word of G-13. The address and the word are "tips", never the banned
alternative.

`docs/search.md` lists the phrases, which page aims at which, and the
owner's two steps (a Google Business Profile, and adding the site to Google
Search Console), neither of which the run does.

## G-16 Before the run starts

Answered (my call; read from the launch scripts, not yet tried).

- This plan is its own project in the registry, slug
  `momentum-clips-business`, path `C:/Users/Dan/dan_file/white-rabbit`,
  `--existing`.
- Base branch: plan 1's run branch, `claude/run-momentum-clips`. It holds
  plan 1 whether or not its pull request has been merged.
- Work folder: this plan has its own,
  `C:/Users/Dan/dan_file/white-rabbit-run-business`, named when the run is
  registered. Nothing left by plan 1 is reused or removed.

Open gaps: none
