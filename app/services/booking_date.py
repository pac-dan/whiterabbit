"""The date form of the booking steps (GAPS.md G-04): read, check, store.

A booking is "date requested" after this form, never "confirmed": staff fix
the real day in the admin.
"""
from datetime import date, datetime, timedelta
from app.utils.clock import utc_now

RIDING_LEVELS = (
    'First week on a board',
    'Comfortable on blue and red runs',
    'Anywhere on the mountain',
)
MAX_DAYS_AHEAD = 180
PHONE_MAX = 30
NOTES_MAX = 1000
DATE_REQUESTED = 'date_requested'


def _day(raw):
    try:
        return date.fromisoformat((raw or '').strip())
    except ValueError:
        return None


def read_date_form(form, max_riders, today=None):
    """Return (answers, errors). Answers are only usable when errors is empty."""
    today = today or date.today()
    last = today + timedelta(days=MAX_DAYS_AHEAD)
    max_riders = max(1, int(max_riders or 1))
    errors = []

    first_raw = (form.get('first_choice') or '').strip()
    first = _day(first_raw)
    if not first_raw:
        errors.append('Choose your first choice of day.')
    elif not first:
        errors.append('Your first choice of day is not a date.')
    elif first < today:
        errors.append('Your first choice of day has already passed. Choose today or a later day.')
    elif first > last:
        errors.append(f'Choose a first day within {MAX_DAYS_AHEAD} days of today.')

    second_raw = (form.get('second_choice') or '').strip()
    second = _day(second_raw) if second_raw else None
    if second_raw and not second:
        errors.append('Your second choice is not a date.')
    elif second and second < today:
        errors.append('Your second choice has already passed. Choose today or a later day.')
    elif second and second > last:
        errors.append(f'Choose a second day within {MAX_DAYS_AHEAD} days of today.')

    riders_raw = (form.get('riders') or '').strip()
    riders = int(riders_raw) if riders_raw.isdigit() else None
    if not riders_raw:
        errors.append('Tell us how many riders.')
    elif riders is None or not 1 <= riders <= max_riders:
        errors.append(f'This package is for 1 to {max_riders} riders.')

    level = (form.get('riding_level') or '').strip()
    if level not in RIDING_LEVELS:
        errors.append('Tell us how you ride.')

    phone = (form.get('phone') or '').strip()
    if len(phone) > PHONE_MAX:
        errors.append(f'Keep the phone number to {PHONE_MAX} characters.')

    notes = (form.get('notes') or '').strip()
    if len(notes) > NOTES_MAX:
        errors.append(f'Keep your note to {NOTES_MAX} characters.')

    answers = dict(first_choice_date=first, second_choice_date=second, riders=riders,
                   riding_level=level, contact_phone=phone or None, rider_notes=notes or None)
    return answers, errors


def store_date_request(order, answers):
    for name, value in answers.items():
        setattr(order, name, value)
    order.date_requested_at = utc_now()
    order.status = DATE_REQUESTED
