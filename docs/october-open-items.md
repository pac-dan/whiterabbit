# October open items

The October runs (`.runs/2026-10-30-builder-sweep/HANDOFF.md` and
`.runs/2026-10-31-launch-prime/HANDOFF-2.md` and `HANDOFF-3.md` in the
original checkout) left these items for the owner. The December run settled
each one as GAPS.md G-12 says. Related items from those lists are joined into
one line here (my call): the welcome-email wording goes with the follow-up
emails, the screening "Other" question goes with the screening store, and the
booking TODO and the Ayrshare TODO go with the code they lived in.

1. Email provider for launch. Parked: choosing and opening an email sending account is owner work; it is step 3 of `docs/go-live.md` and the `email-sender` item of the run's PARKED.md. The site already sends through any SMTP server set in MAIL_SERVER, MAIL_PORT, MAIL_USERNAME and MAIL_PASSWORD, and a failed send does not break a booking.
2. Scheduled follow-up emails, and the welcome email that promises a note "next week". Parked: to plan 3, because a scheduler needs a hosted worker or cron and an email provider, neither of which exists yet; APScheduler was removed from requirements.txt since nothing used it. The welcome wording is changed together with the schedule in plan 3, so the copy and the sending are decided at once.
3. Signup-screening answers had no place to be kept, and the screening "Other" option had no free-text box. Closed: the booking date page now asks "How do you ride?" and keeps the answer on the booking (`riding_level` on PublicBooking), shown on the admin booking page (GAPS.md G-04); the unused `includes/signup_screening.html` is not part of any form, so the "Other" question no longer applies.
4. A screen for staff to send marketing emails in batches. Parked: to plan 3 and the go-live list; the templates stay on disk, and sending in batches needs the email provider of item 1 first.
5. Major-version package upgrades (gunicorn 22, Flask-CORS 6, Pillow 12 or 13, pytest 9). Parked: this run may not install packages, so it cannot test the upgrades; the versions in requirements.txt are unchanged and the advisories are noted beside each line there.
6. CLAUDE_MODEL pointing at an old Claude model, with the other Claude, Retell and Ayrshare settings and the Ayrshare TODO in the admin. Closed: the settings, their env.example lines, `app/services/ai_service.py`, `app/services/social_service.py` and the admin social page and its menu link are removed, and anthropic and retell-sdk are gone from requirements.txt (B28; `tests/test_cleanup.py`).
7. A database migration for the Feedback table. Closed: no migration is needed; the table is made at startup by `db.create_all()` in `app/__init__.py`, the same way as the other tables this app creates on boot.
8. Orphan booking routes and old README. Closed: `app/routes/booking.py` and `app/templates/booking/` removed, README.md rewritten; `tests/test_cleanup.py` proves the files are gone and nothing imports them.
9. Deprecation warnings from `datetime.utcnow()` and SQLAlchemy `Query.get()`. Parked: fixed in the files this run edits; the remaining call sites sit in files the run does not otherwise touch and are left for a later sweep, since changing them all would widen this run past its plan.
