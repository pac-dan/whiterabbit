"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today.

Every sentence and every label a rider reads is a string in this file, so one test can read them all.
The page draws them; mountain-snow.js holds no words of its own.

The forecast is read from Open-Meteo by the server, at most every thirty minutes (ten after a try that failed),
and kept in the database so the map never waits on it. Set WEATHER_FEED=off to stop reading it.
"""
import json
import os
from datetime import datetime, time, timedelta

from flask import current_app
from sqlalchemy import and_, or_, update
from sqlalchemy.exc import IntegrityError

from app import db
from app.models.conditions import WeatherRead
from app.services.meetups import BANSKO, UTC

# The report form: the places, then the rows of taps, then the one short line.
FORM = {'places': [['base', 'Gondola queue'], ['low', 'Lower down'], ['mid', 'Mid mountain'], ['top', 'Up top']],
        'rows': [{'key': 'snow', 'label': 'Snow', 'options': [['powder', 'Powder'], ['groomed', 'Groomed'], ['icy', 'Icy'], ['slush', 'Slush']]},
                 {'key': 'sight', 'label': 'Visibility', 'options': [['clear', 'Clear'], ['flat', 'Flat light'], ['cloud', 'Cloud']]},
                 {'key': 'wind', 'label': 'Wind', 'options': [['calm', 'Calm'], ['breezy', 'Breezy'], ['strong', 'Blowing hard']]},
                 {'key': 'queue', 'label': 'Queues', 'options': [['none', 'Walk on'], ['q15', '15 min'], ['q30', '30 min'], ['q60', '1 hour+']]}],
        'note': {'hint': 'Plato is scraped, Shiligarnik is good', 'max': 80}}

# Every label the page draws. {n} is a number and {t} a clock time, filled in on the phone.
WORDS = {
    'say': 'Say how it is',
    'send': 'Send it',
    'back': 'Back',
    'where': 'Where are you',
    'dot': 'From your dot on the map.',
    'now_q': 'What is it like now?',
    'add_line': 'Add a line',
    'still': 'Still true',
    'changed': 'It has changed',
    'flag': 'Flag it',
    'flag_sure': 'Flag this for Dan and Kevin to look at?',
    'down': 'Take it down',
    'pull': 'Pull it',
    'pull_sure': 'Pull this report?',
    'crew': 'Crew',
    'earlier': 'Earlier today',
    'none': 'No word from the hill yet today.',
    'none_late': 'Nobody reported today.',
    'signin': 'Sign in to say how it is up there.',
    'ask': 'How is it up there?',
    'just_now': 'just now',
    'min_ago': '{n} min ago',
    'read_min': 'Forecast from {n} min ago.',
    'read_hour': 'Forecast from an hour ago.',
    'read_old': 'This forecast is {n} hours old.',
    'no_forecast': 'No forecast just now.',
    'foot': "The forecast is a guess and a report is one rider's view. Follow the resort's signs and ski patrol.",
    'credit': 'Weather data by Open-Meteo.com',
    'credit_url': 'https://open-meteo.com/',
    'offline': 'No signal. This is from {t}.',
    'oops': 'That did not work. Try again.',
    'no_signal': 'No signal just now. Try again.',
}

# What the message line says after each thing a rider can do to a report.
THANKS = {'post': 'Thanks. Riders can see it now.', 'same': 'Thanks.', 'off': '', 'flag': 'Thanks. Dan or Kevin will look at it.', 'pull': 'Pulled.'}
SIGN_IN = 'Sign in to the crew map first.'
GONE = 'That report has gone.'


# The forecast: one outside read for the three heights, always in this order.
URL = ('https://api.open-meteo.com/v1/forecast?latitude=41.8270,41.7813,41.7579&longitude=23.4773,23.4395,23.4358&elevation=990,1600,2510'
       '&timezone=Europe%2FSofia&past_days=1&forecast_days=4&wind_speed_unit=kmh'
       '&hourly=temperature_2m,apparent_temperature,precipitation,snowfall,wind_gusts_10m,weather_code')
AGENT = {'User-Agent': 'Mozilla/5.0 (compatible; mountain-map)'}
PLACES = ('town', 'mid', 'top')
V = 1                                                           # the format we keep; body() shows nothing kept in another
FIELDS = {'t': 'temperature_2m', 'feel': 'apparent_temperature', 'wet': 'precipitation', 'snow': 'snowfall',
          'gust': 'wind_gusts_10m', 'code': 'weather_code'}     # our name -> the provider's
SANE = {'t': (-45, 40), 'gust': (0, 250), 'snow': (0, 30)}      # a value outside these throws the whole read away
ANY = (-999, 999)                                               # the rest only have to be numbers
EVERY, RETRY, KEEP = timedelta(minutes=30), timedelta(minutes=10), timedelta(hours=24)


def clock():
    """Now in Bansko. Every time in this file starts here, so a test or a local serve can set the clock in one place."""
    return datetime.now(BANSKO)


def utc(at):
    """A Bansko time as the database keeps times: UTC with no zone on it."""
    return at.astimezone(UTC).replace(tzinfo=None)


def key(dt, off):
    """The name a kept forecast gives the hour holding dt. off is the provider's seconds ahead of UTC when it was read,
    so an hour is found by the clock and stays right when the clocks change."""
    return (utc(dt) + timedelta(seconds=off)).strftime('%Y-%m-%dT%H:00')


def _local(day, hour):
    return datetime.combine(day, time(hour), tzinfo=BANSKO)


def _sane(name, value):
    low, high = SANE.get(name, ANY)
    return type(value) in (int, float) and low <= value <= high


def read(payload, at=None):
    """The forecast as we keep it, from the provider's reply: {'v', 'off', 'time', 'pts'}, with pts town, mid, top.

    {} unless the reply is three whole heights holding every hour from today 00:00 to the end of the third day after,
    none of them empty or absurd. Yesterday's hours are kept where they are whole."""
    start = datetime.combine((at or clock()).date(), time(0))
    try:
        hourly = [point['hourly'] for point in payload]
        times = hourly[0]['time']
        if len(payload) != 3 or any(h['time'] != times or len(h[theirs]) != len(times) for h in hourly for theirs in FIELDS.values()):
            return {}
        spot = {label: i for i, label in enumerate(times)}
        out = {'v': V, 'off': int(payload[0]['utc_offset_seconds']), 'time': [], 'pts': [{name: [] for name in FIELDS} for _ in hourly]}
        for n in range(-24, 96):
            label = (start + timedelta(hours=n)).strftime('%Y-%m-%dT%H:00')
            i = spot.get(label)
            if i is not None and all(_sane(name, h[theirs][i]) for h in hourly for name, theirs in FIELDS.items()):
                out['time'].append(label)
                for pt, h in zip(out['pts'], hourly):
                    for name, theirs in FIELDS.items():
                        pt[name].append(h[theirs][i])
            elif n >= 0:
                return {}
        return out
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return {}


def refresh_if_old():
    """Read the forecast if it is due. Only the map's conditions address calls this; the page itself never does."""
    if current_app.config.get('TESTING') or os.environ.get('WEATHER_FEED', '').lower() == 'off':
        return
    refresh()


def refresh(at=None):
    """Read the forecast from outside, if the last try is thirty minutes old (ten if it failed), and keep it.

    The try is stamped first, in one statement only one caller can win, so two who arrive together cannot both read.
    A bad read keeps the forecast we had. Never raises. True when a new forecast was kept."""
    try:
        at = at or clock()
        now = utc(at)
        if not db.session.get(WeatherRead, 1):
            try:
                db.session.add(WeatherRead(id=1))
                db.session.commit()
            except IntegrityError:                              # someone else made the row just now
                db.session.rollback()
        due = or_(WeatherRead.tried_at.is_(None), and_(WeatherRead.failed, WeatherRead.tried_at < now - RETRY), WeatherRead.tried_at < now - EVERY)
        won = db.session.execute(update(WeatherRead).where(WeatherRead.id == 1, due).values(tried_at=now, failed=True)
                                 .execution_options(synchronize_session=False)).rowcount
        db.session.commit()                                     # hands the database back before the outside read
        if won != 1:
            return False
        import requests
        try:
            reply = requests.get(URL, timeout=(2, 3), headers=AGENT)
            got = read(reply.json(), at) if reply.status_code == 200 else {}
        except (requests.RequestException, ValueError):
            got = {}
        if not got:                                             # the stamp already says this try failed
            return False
        row = db.session.get(WeatherRead, 1)
        row.body, row.read_at, row.failed = json.dumps(got, separators=(',', ':')), now, False
        db.session.commit()
        return True
    except Exception:                                           # the map must still load if this goes wrong
        db.session.rollback()
        current_app.logger.warning('Forecast read failed', exc_info=True)
        return False


def _sound(got):
    """A kept forecast in the shape read() makes."""
    try:
        return got['v'] == V and type(got['off']) is int and all(type(label) is str for label in got['time']) and len(got['pts']) == 3 and all(
            len(pt[name]) == len(got['time']) for pt in got['pts'] for name in FIELDS)
    except (KeyError, TypeError):
        return False


def lead(at):
    """The day the chip and the heading talk about: today, and tomorrow from 16:00."""
    return at.date() + timedelta(days=at.hour >= 16)


def covers(body, day):
    """True when the forecast holds every riding hour of that day, 09:00 to 16:00."""
    have = set(body['time'])
    return all(key(_local(day, hour), body['off']) in have for hour in range(9, 17))


def dates(body, at=None):
    """The days the box can show, in order: the lead day to three days after today, leaving out any the forecast does not cover."""
    at = at or clock()
    first = lead(at)
    return [day for day in (first + timedelta(days=n) for n in range((at.date() - first).days + 4)) if covers(body, day)]


def hour(body, pt, dt):
    """One height's values for the hour holding dt, found by the clock (pt: 0 town, 1 mid, 2 top). None if the forecast lacks that hour."""
    name = key(dt, body['off'])
    if name not in body['time']:
        return None
    i = body['time'].index(name)
    return {field: body['pts'][pt][field][i] for field in FIELDS}


def body(at=None):
    """(the kept forecast, when it was read in UTC), or (None, None) when there is none to show: nothing kept, not readable,
    another format, a read 24 hours old or more, or one that does not hold the lead day's riding hours."""
    at = at or clock()
    row = db.session.get(WeatherRead, 1)
    if not row or not row.body or not row.read_at or utc(at) - row.read_at >= KEEP:
        return None, None
    try:
        got = json.loads(row.body)
    except ValueError:
        return None, None
    if not _sound(got) or not covers(got, lead(at)):
        return None, None
    return got, row.read_at


def now(rider=None, staff=False, closed=(), at=None):
    """Everything the chip and the box show, for this viewer.

    STUB, to be replaced by the real thing: the same made-up morning for everyone (24 Dec 2026, 10:50 in Bansko),
    in the shape the page is built against. Nothing here is read from the database or from outside."""
    top, mid, town = 'Up top · 2500 m', 'Mid mountain · gondola top, 1600 m', 'Town · 990 m'
    return {
        'date': '2026-12-24', 'now': 1798102200, 'clock': '10:50', 'open': True, 'tomorrow': False,
        'chip': {'text': 'Icy up top', 'said': True, 'at': 1798101000, 'when': '20 min ago', 'until': 1798106400},
        'calm': '10 cm forecast up top',
        'line': 'About 10 cm forecast up top overnight.',
        'hints': ['Rain in town, snow from the gondola top up.',
                  'Strong wind up top, gusts near 60 km/h. The top chairs may stop.',
                  'Wind picks up around 1 pm.'],
        'shut': 'The Todorka chair is shut right now.',
        'days': [
            {'name': 'Today', 'sum': '−5° up top now · about 10 cm · windy', 'rows': [
                {'label': top, 'temp': '−5°', 'words': 'Feels like −12°. Snowing. About 10 cm forecast. Strong wind, gusts near 60 km/h. In the cloud.'},
                {'label': mid, 'temp': '−1°', 'words': 'Snowing. About 5 cm forecast. Breezy.'},
                {'label': town, 'temp': '3°', 'words': 'Rain. Light wind.'}]},
            {'name': 'Fri', 'sum': '−9° to −4° up top · about 10 cm · breezy', 'rows': [
                {'label': top, 'temp': '−9° to −4°', 'words': 'Snowing. About 10 cm forecast. Breezy.'},
                {'label': mid, 'temp': '−5° to −1°', 'words': 'Snowing. About 5 cm forecast. Light wind.'},
                {'label': town, 'temp': '0° to 3°', 'words': 'Rain. Light wind.'}]},
            {'name': 'Sat', 'sum': '−12° to −8° up top · clear · light wind', 'rows': [
                {'label': top, 'temp': '−12° to −8°', 'words': 'Light wind. Clear.'},
                {'label': mid, 'temp': '−8° to −3°', 'words': 'Light wind. Clear.'},
                {'label': town, 'temp': '−3° to 2°', 'words': 'Light wind. Clear.'}]},
            {'name': 'Sun', 'sum': '−6° to −2° up top · cloudy · very windy', 'rows': [
                {'label': top, 'temp': '−6° to −2°', 'words': 'Very strong wind, gusts near 85 km/h. Cloudy.'},
                {'label': mid, 'temp': '−3° to 1°', 'words': 'Windy, gusts near 45 km/h. Cloudy.'},
                {'label': town, 'temp': '1° to 5°', 'words': 'Breezy. Cloudy.'}]},
        ],
        'read': {'at': 1798101000},
        'said': [
            {'id': 41, 'who': 'Kev and 1 more', 'crew': False, 'place': 'top', 'where': 'up top',
             'at': 1798101000, 'clock': 'at 10:30', 'stale': 1798115400,
             'words': 'Icy. Flat light. Blowing hard.', 'note': 'Left side of Plato is scraped',
             'more': 1, 'mine': False, 'backed': False},
        ],
    }
