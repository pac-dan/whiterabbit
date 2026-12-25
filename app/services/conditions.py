"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today.

Every sentence and every label a rider reads is a string in this file, so one test can read them all.
The page draws them; mountain-snow.js holds no words of its own.

The forecast is read from Open-Meteo by the server, at most every thirty minutes (ten after a try that failed),
and kept in the database so the map never waits on it. Set WEATHER_FEED=off to stop reading it.
Set WEATHER_WORDS=staff to show the sentences made from the forecast to staff only; riders still get the day rows.
"""
import json
import os
from collections import Counter
from datetime import datetime, time, timedelta
from math import floor

from flask import current_app
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError

from app import db
from app.models.conditions import SnowBack, SnowReport, WeatherRead
from app.models.members import MemberReport
from app.services import lift_status, tricks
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
    'none_since': 'Nothing new from the hill since {t}.',
    'no_forecast': 'No forecast just now.',
    'foot': "The forecast is a guess and a report is one rider's view. Follow the resort's signs and ski patrol.",
    'foot_bare': "A report is one rider's view. Follow the resort's signs and ski patrol.",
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
    return (utc(dt) + timedelta(seconds=off)).isoformat(timespec='hours') + ':00'    # the same as strftime, many times quicker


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
        return out if abs(out['off']) <= 14 * 3600 else {}       # no clock on earth is further than that from UTC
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
            got, why = (read(reply.json(), at), 'the reply failed the checks') if reply.status_code == 200 else ({}, f'status {reply.status_code}')
        except (requests.RequestException, ValueError) as error:
            got, why = {}, type(error).__name__
        if not got:                                             # the stamp already says this try failed
            current_app.logger.warning('Forecast read failed: %s', why)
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


# ---- the forecast in words: every number is rounded first and compared after ----
LABELS = ('Town · 990 m', 'Mid mountain · gondola top, 1600 m', 'Up top · 2500 m')    # in the order of PLACES
GONDOLA = ('Bansko to Chalin Valog', 'Chalin Valog to Banderishka Polyana')            # both stages closed: the gondola is shut
TOP_CHAIRS = ('Plato', 'Banderitsa 2')
CHAIRS = ('Chalin Valog', 'Kolarski', 'Banderitsa 1', 'Mosta', 'Shiligarnik', 'Todorka', 'Plato', 'Banderitsa 2')
FRESH = timedelta(minutes=30)                                   # a lift read older than this says nothing
# Forecast snow: from this many whole cm, how a sentence says it, how the chip says it. Under 1 cm says nothing.
CM = ((25, '25 cm or more', 'Big snow'), (15, 'about 20 cm', '20 cm'), (8, 'about 10 cm', '10 cm'), (3, 'about 5 cm', '5 cm'), (1, 'a dusting', 'Dusting'))
# Gusts: from this many km/h, the words in a height's row, and the short word in a day's own line.
GUSTS = ((80, 'Very strong wind, gusts near {n} km/h.', 'very windy'), (55, 'Strong wind, gusts near {n} km/h.', 'windy'),
         (40, 'Windy, gusts near {n} km/h.', 'windy'), (25, 'Breezy.', 'breezy'), (0, '', ''))               # under 25 nothing is said: nobody acts on it
SKY = {0: 'Clear', 1: 'Clear', 2: 'Some cloud', 3: 'Cloudy'}    # the provider's weather code -> the sky in a word; any other code says nothing
# Rain or snow by place: what falls in town, at mid mountain and up top -> the sentence, and the chip's words.
FALLS = {('snow', 'snow', 'snow'): ('Snow forecast all the way down to town.', 'Snow forecast to town'),
         ('none', 'snow', 'snow'): ('Snow forecast from the gondola top up.', 'Snow forecast above town'),
         ('none', 'none', 'snow'): ('Snow forecast up top.', 'Snow forecast up top'),
         ('rain', 'snow', 'snow'): ('Rain in town, snow from the gondola top up.', 'Rain in town, snow above'),
         ('rain', 'rain', 'snow'): ('Rain up to the gondola top, snow higher up.', 'Rain low, snow up top'),
         ('none', 'rain', 'snow'): ('Rain up to the gondola top, snow higher up.', 'Rain low, snow up top'),
         ('rain', 'rain', 'rain'): ('Rain all the way up.', 'Rain all the way up'),
         ('rain', 'rain', 'none'): ('Rain up to the gondola top.', 'Rain to the gondola top'),
         ('rain', 'none', 'none'): ('Rain in town.', 'Rain in town')}
HOLD = ('Gondola shut', 'Storm winds up top', 'Very windy up top')    # these keep the chip even when a rider has just said something


def whole(x):
    """To the nearest whole number, a half going up."""
    return int(floor(round(x, 2) + 0.5))


def degrees(t):
    """A temperature as a rider reads it: whole degrees, with the true minus sign only below zero."""
    n = whole(t)
    return f'{"−" if n < 0 else ""}{abs(n)}°'


def near(gust):
    """Gusts to the nearest 5 km/h. Every wind rule is on this number."""
    return 5 * int(floor(gust / 5 + 0.5))


def bucket(cm):
    """Forecast snow in round words: its row of CM, or None under 1 cm."""
    n = whole(cm)
    return next((row for row in CM if n >= row[0]), None)


def _cap(text):
    return text[:1].upper() + text[1:]


def span(body, pt, first, last):
    """One height's hours from first to last, both counted, leaving out any the forecast lacks."""
    first, last = first.astimezone(UTC), last.astimezone(UTC)
    hours = (hour(body, pt, first + timedelta(hours=n)) for n in range((last - first) // timedelta(hours=1) + 1))
    return [h for h in hours if h]


def window(body, pt, day, at):
    """A height's riding hours on a day: 09:00 to 16:00, and today only from the hour we are in."""
    return span(body, pt, _local(day, max(9, at.hour) if day == at.date() else 9), _local(day, 16))


def night(body, pt, day):
    """The night before a day: 17:00 the day before to 08:00, or from 00:00 when the forecast lacks that evening."""
    return span(body, pt, _local(day - timedelta(days=1), 17), _local(day, 8))


def falls(hours):
    """What falls over those hours: 'rain' from 1 mm of rain alone when more of the wet is rain than snow, else 'snow' from 1 cm, else 'none'.
    The provider counts 0.7 cm of snow for each mm of water, so that much of the wet is snow and not rain."""
    rain, snow = round(sum(max(0, h['wet'] - h['snow'] / 0.7) for h in hours), 2), sum(h['snow'] for h in hours)
    if rain >= 1 and rain > snow / 0.7:
        return 'rain'
    return 'snow' if whole(snow) >= 1 else 'none'


def _cloud(hours):
    return bool(hours) and 2 * sum(h['code'] in (45, 48) for h in hours) >= len(hours)


def sky(hours, fog=False):
    """The sky over those hours in a word, or '': in the cloud when half of them are (fog, in town),
    else the commonest of the SKY words, and that only when nothing is falling."""
    if _cloud(hours):
        return 'Fog' if fog else 'In the cloud'
    if not hours or falls(hours) != 'none':
        return ''
    return Counter(SKY.get(h['code'], '') for h in hours).most_common(1)[0][0]


def lifts(closed, at=None):
    """What the lift read lets us say right now: {'gate', 'gondola_shut', 'top_shut', 'shut'}. closed is the map's own list of closed lifts.

    Nothing is said (the gate is shut) outside 09:00 to 15:45, or when the resort's page was not read well in the last thirty minutes:
    before opening, "not open yet" may look the same as "closed". shut is the one sentence about chairs, and '' when the gondola
    is shut, when no chair is, or when all eight are."""
    at = at or clock()
    read = lift_status.checked_at()
    gate = bool(read) and time(9) <= at.time() < time(15, 45) and utc(at) - read <= FRESH
    closed = set(closed) if gate else set()
    gondola, chairs, shut = closed >= set(GONDOLA), [name for name in CHAIRS if name in closed], ''
    if gondola or len(chairs) in (0, len(CHAIRS)):
        pass
    elif len(chairs) > 3:
        shut = f'{len(chairs)} of the {len(CHAIRS)} chairs are shut right now.'
    elif len(chairs) == 1:
        shut = f'The {chairs[0]} chair is shut right now.'
    else:
        shut = f"The {', '.join(chairs[:-1])} and {chairs[-1]} chairs are shut right now."
    return {'gate': gate, 'gondola_shut': gondola, 'top_shut': closed >= set(TOP_CHAIRS), 'shut': shut}


def _picks_up(body, at):
    """The clock hour today's gusts up top first reach 55 ('1 pm'), when that is two hours or more from now. Else None."""
    start = at.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    for n in range(17):
        then = (start + timedelta(hours=n)).astimezone(BANSKO)
        got = hour(body, 2, then)
        if then.date() != at.date() or then.hour > 16 or not got:
            return None
        if near(got['gust']) >= 55:
            if start + timedelta(hours=n) - at < timedelta(hours=2):
                return None
            return 'noon' if then.hour == 12 else f"{then.hour % 12 or 12} {'am' if then.hour < 12 else 'pm'}"
    return None


def _up_top(body, day, at):
    """The temperature up top to lead with: this hour's today, the riding hours' high on a later day. '' when the forecast lacks it."""
    here = hour(body, 2, at) if day == at.date() else None
    hours = window(body, 2, day, at)
    return degrees(here['t']) if here else degrees(max(h['t'] for h in hours)) if hours else ''


def clauses(body, day, at=None, lifts=None):
    """What there is to say about a day, most pressing first: a list of {'head', 'rest', 'short', 'hint_only'}.

    head is one sentence, rest what follows it when it is a hint, short the chip's words.
    lifts is what lifts() gave; left out, nothing is known to be shut. With no forecast only the gondola can speak.
    Snow is always "forecast", lifts only ever "may" stop, and a shut lift is never given a reason.
    Wind that is two hours or more away says when it comes, and then it does not hold the chip."""
    at, lifts, out = at or clock(), lifts or {}, []
    gondola, chairs, today = lifts.get('gondola_shut'), lifts.get('top_shut'), day == at.date()

    def say(head, short='', rest='', hint_only=False):
        out.append({'head': head, 'rest': rest, 'short': short, 'hint_only': hint_only})
    if gondola:
        say('The gondola is shut right now.', HOLD[0])
    town, mid, top = (window(body, pt, day, at) for pt in range(3)) if body else ([], [], [])
    if not top:
        return out
    gust = max(near(h['gust']) for h in top)
    later = _picks_up(body, at) if today and gust >= 55 else None

    def wind(head, short, rest):
        if later:                                               # hours away: say when, and leave the chip to what is true now
            say(f'{head} up top from around {later}.', f"{short.replace(' up top', '')} from {later}", f'Gusts near {gust} km/h. {rest}'.strip())
        else:
            say(f'{head} up top, gusts near {gust} km/h.', short, rest)
    if gust >= 100:
        wind('Storm winds', HOLD[1], '' if gondola else 'Lifts may not run.')
    elif gust >= 80:
        wind('Very strong wind', HOLD[2], '' if gondola else 'The gondola may stop.' if chairs else 'The top chairs may not run, and the gondola may stop.')
    fell = bucket(sum(h['snow'] for h in night(body, 2, day)))
    if fell and (not today or at.hour < 12):
        say(f"{_cap(fell[1])} {'was forecast' if today and at.hour >= 6 else 'forecast'} up top overnight.", f'{fell[2]} forecast up top')
    lands = bucket(sum(h['snow'] for h in top))
    place = FALLS.get(tuple(falls(hours) for hours in (town, mid, top)))
    if place and not (place[1] == 'Snow forecast up top' and lands and lands[0] >= 3):    # the amount, just below, already says it
        say(*place)
    if 55 <= gust < 80:
        wind('Strong wind', 'Windy up top', '' if gondola or chairs else 'The top chairs may stop.')
    if lands and lands[0] >= 3:
        say(f"{_cap(lands[1])} forecast up top {'today' if today else 'in the day'}.", f'{lands[2]} forecast up top')
    if _cloud(top):
        say('In the cloud from the gondola top up.' if _cloud(mid) else 'In the cloud up top.', 'Cloud up top')
    eve = day - timedelta(days=1)
    dark = night(body, 1, day)
    if today and 6 <= at.hour < 10 and dark and covers(body, eve):    # a real thaw yesterday, a hard frost since, and little snow on it
        if (whole(max(h['t'] for h in span(body, 1, _local(eve, 0), _local(eve, 23)))) >= 4 and whole(min(h['t'] for h in dark)) <= -2
                and whole(sum(h['snow'] for h in dark)) < 3):
            say('Froze overnight, likely icy first thing.', 'Likely icy first thing')
    if whole(max(h['t'] for h in mid)) >= 6:
        if today and at.hour >= 13:
            say('Likely slush lower down.', 'Slush likely lower down')
        else:
            say('Likely slush lower down after lunch.', 'Slush likely after lunch')
    cold = min(h['feel'] for h in top)
    if whole(cold) <= -15:
        say(f'Feels like {degrees(cold)} up top.', f'Feels like {degrees(cold)} up top')
    if sum(not said['hint_only'] for said in out) < 2:          # not much to say: the sky and the temperature
        word, temp = sky(top), _up_top(body, day, at)
        short = f'{temp} up top' if word in ('', 'In the cloud') else f'{word} up top, {temp}'
        say(f'{short}.', short)
    return out


def _row(body, pt, day, at):
    """One height on one day: its row for the box, and its words for the day's own line."""
    hours = window(body, pt, day, at)
    here = hour(body, pt, at) if day == at.date() else None
    low, high = (degrees(pick(h['t'] for h in hours)) for pick in (min, max))
    temp = degrees(here['t']) if here else low if low == high else f'{low} to {high}'
    fall, above = falls(hours), sky(hours, fog=pt == 0)
    cm = bucket(sum(h['snow'] for h in (hours if day == at.date() else span(body, pt, _local(day - timedelta(days=1), 17), _local(day, 16)))))
    gust = max(near(h['gust']) for h in hours)
    blow = next(row for row in GUSTS if gust >= row[0])
    words = [f"Feels like {degrees(here['feel'])}." if here and whole(here['t']) - whole(here['feel']) >= 5 else '',
             'Rain.' if fall == 'rain' else '', f'{_cap(cm[1])} forecast.' if cm else '',
             blow[1].format(n=gust), f'{above}.' if above else '']
    brief = [f'{temp} up top now' if here else f'{temp} up top', cm[1] if cm else above.lower(), blow[2]]
    return {'label': LABELS[pt], 'temp': temp, 'words': ' '.join(filter(None, words))}, ' · '.join(filter(None, brief))


def days(body, at=None):
    """The day rows: [{'name', 'sum', 'rows'}], each with up top, mid mountain and town in that order.
    Today shows this hour's temperature; a later day its riding hours, low to high. sum is the day in one line, all for up top."""
    at, out = at or clock(), []
    for day in dates(body, at):
        if not window(body, 2, day, at):
            continue
        rows = [_row(body, pt, day, at) for pt in (2, 1, 0)]
        name = 'Today' if day == at.date() else 'Tomorrow' if day == lead(at) else day.strftime('%a')
        out.append({'name': name, 'sum': rows[0][1], 'rows': [row for row, _ in rows]})
    return out


def forecast(body, lifts=None, staff=False, at=None):
    """The forecast's share of the chip and the box, for this viewer: {'line', 'hints', 'hold', 'calm', 'days'}.

    line is the heading, '' when neither the forecast nor the gondola has one. hints follow it, three at most.
    hold is what keeps the chip whatever riders say (the gondola shut, gusts of 80 and over that are here or nearly); calm is the chip when nobody has spoken.
    From 16:00 it is all about tomorrow. With WEATHER_WORDS=staff only staff get the sentences; everyone still gets the days."""
    at = at or clock()
    day = lead(at)
    late = day != at.date()
    said = clauses(body if staff or os.environ.get('WEATHER_WORDS', '').lower() != 'staff' else None, day, at, lifts)

    def tomorrow(text):
        return f'Tomorrow: {text[:1].lower()}{text[1:]}' if late and text else text
    first = said[0] if said else {'head': '', 'rest': '', 'short': ''}
    hints = [first['rest']] + [f"{c['head']} {c['rest']}".strip() for c in said[1:]]
    shorts = [c['short'] for c in said if c['short'] not in ('', HOLD[0])]
    temp = _up_top(body, day, at) if body else ''
    return {'line': tomorrow(first['head']), 'hints': [hint for hint in hints if hint][:3],
            'hold': first['short'] if first['short'] in HOLD and not late else '',
            'calm': tomorrow(shorts[0] if shorts else f'{temp} up top' if temp else ''),
            'days': days(body, at) if body else []}


# ---- what riders say: today's reports, each with a place, a few taps and one short line ----
WHERE = {'base': 'gondola queue', 'low': 'lower down', 'mid': 'mid mountain', 'top': 'up top'}    # the place, as a report's row says it
# Each tap: what it says in a report's row, and its word on the chip. A queue only reaches the chip from the gondola queue itself.
TAPS = {'snow': {'powder': ('Powder.', 'Powder'), 'groomed': ('Groomed.', 'Groomed'), 'icy': ('Icy.', 'Icy'), 'slush': ('Slush.', 'Slush')},
        'sight': {'clear': ('Clear.', 'Clear'), 'flat': ('Flat light.', 'Flat light'), 'cloud': ('In the cloud.', 'Cloud')},
        'wind': {'calm': ('Calm.', 'No wind'), 'breezy': ('Breezy.', 'Breezy'), 'strong': ('Blowing hard.', 'Windy')},
        'queue': {'none': ('No lift queues.', ''), 'q15': ('Lift queues about 15 min.', ''), 'q30': ('Lift queues about 30 min.', ''),
                  'q60': ('Lift queues an hour or more.', '')}}
AT_BASE = {'none': ('Walk on at the gondola.', 'Walk on at the gondola'), 'q15': ('Gondola queue about 15 min.', 'Gondola queue 15 min'),
           'q30': ('Gondola queue about 30 min.', 'Gondola queue 30 min'), 'q60': ('Gondola queue an hour or more.', 'Gondola queue an hour')}
SHELF = {'snow': 240, 'sight': 120, 'wind': 120, 'queue': 45}   # minutes a tap stays true, counted from the report's clock
ON_CHIP = 90                                                    # minutes a rider's word can hold the chip
QUEUE_UNTIL = 11                                                # before this hour a gondola queue report comes first on the chip
A_DAY = 12                                                      # reports one rider can post in a Bansko day
REFUSED = {'place': 'Say where you are.', 'tap': 'Tap at least one.', 'link': 'Leave links out.', 'cap': 'That is a lot for one day. Try again tomorrow.'}
# Who a row is by. A visitor is told no names, except for a report by the crew.
WHO = {'you': 'You', 'more': '{who} and {n} more', 'one': 'A rider', 'many': '{n} riders', 'at': 'at {t}'}


def _epoch(when):
    """A time from the database as seconds since 1970, which is how the page gets every time."""
    return int(when.replace(tzinfo=UTC).timestamp())


def _picked(value, allowed):
    return value if isinstance(value, str) and value in allowed else None


def _up(at):
    """Reports that are up right now: live, and from today (each one runs out at Bansko midnight)."""
    return SnowReport.query.filter(SnowReport.status == 'live', SnowReport.expires_at > utc(at))


def _one(report_id, at):
    return _up(at).filter(SnowReport.id == report_id).first() if type(report_id) is int else None


def post(rider, data, staff=False, at=None):
    """A member says how it is where they are. Returns (the report, the thanks) or (None, why not).

    It needs a place and at least one tap; from the gondola queue only the queue counts. One report up per rider per place:
    a new one takes the place of theirs. Twelve a day each, counting the ones replaced. It runs out at the next Bansko midnight."""
    at = at or clock()
    place = _picked(data.get('place'), WHERE)
    if not place:
        return None, REFUSED['place']
    taps = {field: _picked(data.get(field), TAPS[field]) if place != 'base' or field == 'queue' else None for field in TAPS}
    if not any(taps.values()):
        return None, REFUSED['tap']
    note = ' '.join(str(data.get('note') or '').split())
    if 'http' in note.lower() or 'www.' in note.lower():
        return None, REFUSED['link']
    today = SnowReport.query.filter(SnowReport.rider_id == rider.id, SnowReport.created_at >= utc(_local(at.date(), 0)))
    if today.count() >= A_DAY:
        return None, REFUSED['cap']
    # theirs from this place goes, also one that flags hid or staff pulled, so putting that one back cannot make two
    today.filter(SnowReport.place == place, SnowReport.status.in_(('live', 'hidden', 'pulled'))).update({'status': 'off'}, synchronize_session=False)
    row = SnowReport(rider_id=rider.id, place=place, note=note[:FORM['note']['max']] or None, crew=bool(staff), created_at=utc(at),
                     expires_at=utc(_local(at.date() + timedelta(days=1), 0)), **taps)    # not 24 hours on: the two differ when the clocks change
    db.session.add(row)
    db.session.commit()
    return row, THANKS['post']


def same(rider, report_id, at=None):
    """Still true: one per rider per report, not on your own. Tapping again moves its time on, and the report's clock with it."""
    at = at or clock()
    row = _one(report_id, at)
    if not row or row.rider_id == rider.id:
        return None
    back = next((b for b in row.backs if b.rider_id == rider.id), None)
    if not back:
        back = SnowBack(rider_id=rider.id)
        row.backs.append(back)
    back.created_at = utc(at)
    db.session.commit()
    return row


def off(rider, report_id, at=None):
    """A rider takes their own report down."""
    row = _one(report_id, at or clock())
    if not row or row.rider_id != rider.id:
        return False
    row.status = 'off'
    db.session.commit()
    return True


def flag(rider, report_id, at=None):
    """A member flags a report for staff. Only one that is up, not their own and not the crew's.
    One open flag takes it off the chip and out of the flagger's own list; three hide it from everyone until staff look."""
    row = _one(report_id, at or clock())
    return bool(row and row.rider_id != rider.id and not row.crew and tricks.report(rider, 'snow', row.id))


def staff_set(report_id, status, at=None):
    """Staff pull a report ('pulled'), or keep it up ('live'), which puts back one that flags hid or staff pulled.
    True when the report is now as asked.

    Putting back works only while the report is still today's, and never on one its rider took down or replaced.
    Either way the open flags on it are closed, so it leaves the list staff work from."""
    row = db.session.get(SnowReport, report_id) if type(report_id) is int else None
    if not row or status not in ('live', 'pulled'):
        return False
    back = row.status in ('live', 'hidden', 'pulled') and row.expires_at > utc(at or clock()) and not row.rider.banned_at
    done = back if status == 'live' else row.status != 'off'
    if done:
        row.status = status
    MemberReport.query.filter_by(kind='snow', target_id=row.id, status='new').update({'status': 'kept' if status == 'live' else 'pulled'})
    db.session.commit()
    return done


def sweep(at=None):
    """Flags still open on reports that have run out are closed as kept, so they do not wait for staff for ever."""
    gone = select(SnowReport.id).where(SnowReport.expires_at <= utc(at or clock()))
    MemberReport.query.filter(MemberReport.kind == 'snow', MemberReport.status == 'new', MemberReport.target_id.in_(gone)).update(
        {'status': 'kept'}, synchronize_session=False)
    db.session.commit()


def on_ban(rider, banned):
    """A banned member's reports go out of sight; they come back if the ban is lifted. The flags they left open are closed."""
    old, new = ('live', 'banned') if banned else ('banned', 'live')
    SnowReport.query.filter_by(rider_id=rider.id, status=old).update({'status': new})
    if banned:
        MemberReport.query.filter_by(kind='snow', rider_id=rider.id, status='new').update({'status': 'kept'})
    db.session.commit()


def sentence(row):
    """What a report's taps say, in the order snow, visibility, wind, queue: 'Icy. Flat light. Blowing hard.'"""
    return ' '.join((AT_BASE if field == 'queue' and row.place == 'base' else TAPS[field])[getattr(row, field)][0]
                    for field in TAPS if getattr(row, field))


def _who(row, mine, named):
    more = len(row.backs)
    lead = WHO['you'] if mine else row.rider.name if named else ''
    if not lead:
        return WHO['many'].format(n=more + 1) if more else WHO['one']
    return WHO['more'].format(who=lead, n=more) if more else lead


def live(rider=None, staff=False, at=None):
    """Today's reports as this viewer gets them, and the rider's word for the chip: (said, word).

    said is the crew's first, then the freshest. A report's clock is when it was posted, or the last Still true if that is newer.
    A visitor gets no name and no line, except on a report by the crew. A member does not get a report they flagged.
    word is {'text', 'at', 'when', 'until'}, or None: from the newest report whose clock is 90 minutes old or less and that nobody
    has flagged. Before 11:00 a gondola queue report (good for 45 minutes) comes first; a queue anywhere else never gets there."""
    at = at or clock()
    now, rows, said, words = utc(at), _up(at).all(), [], []
    flags = MemberReport.query.filter(MemberReport.kind == 'snow', MemberReport.status == 'new',
                                      MemberReport.target_id.in_([row.id for row in rows])).all() if rows else []
    flagged, by_me = {f.target_id for f in flags}, {f.target_id for f in flags if rider and f.rider_id == rider.id}
    for row in rows:
        if row.id in by_me:
            continue
        mine, taps = bool(rider) and row.rider_id == rider.id, [field for field in TAPS if getattr(row, field)]
        seen = max([row.created_at] + [b.created_at for b in row.backs])
        local = seen.replace(tzinfo=UTC).astimezone(BANSKO)
        named = bool(rider or staff or row.crew)
        said.append({'id': row.id, 'who': _who(row, mine, named), 'crew': row.crew, 'place': row.place, 'where': WHERE[row.place],
                     'at': _epoch(seen), 'clock': WHO['at'].format(t=f'{local.hour}:{local.minute:02d}'),
                     'stale': _epoch(seen + timedelta(minutes=max(SHELF[field] for field in taps))),
                     'words': sentence(row), 'note': (row.note or '') if named else '', 'more': len(row.backs), 'mine': mine,
                     'backed': bool(rider) and any(b.rider_id == rider.id for b in row.backs)})
        fact = 'queue' if row.place == 'base' else next((field for field in ('snow', 'sight', 'wind') if getattr(row, field)), None)
        good = timedelta(minutes=min(ON_CHIP, SHELF[fact])) if fact else None
        if fact and row.id not in flagged and now - seen <= good and (fact != 'queue' or at.hour < QUEUE_UNTIL):
            minutes = (now - seen) // timedelta(minutes=1)
            until = min(seen + good, utc(_local(at.date(), QUEUE_UNTIL))) if fact == 'queue' else seen + good
            words.append((fact == 'queue', seen, row.id, {
                'text': AT_BASE[row.queue][1] if fact == 'queue' else f'{TAPS[fact][getattr(row, fact)][1]} {WHERE[row.place]}', 'at': _epoch(seen),
                'when': WORDS['just_now'] if minutes < 1 else WORDS['min_ago'].format(n=minutes) if minutes < 60 else said[-1]['clock'],
                'until': _epoch(until)}))
    said.sort(key=lambda r: (not r['crew'], -r['at'], -r['id']))
    return said, max(words, key=lambda w: w[:3])[3] if words else None


NOTHING = {'line': '', 'hints': [], 'hold': '', 'calm': '', 'days': []}    # what the forecast gives when it has nothing to give


def now(rider=None, staff=False, closed=(), at=None):
    """Everything the chip and the box show, for this viewer. From the database only, and it never raises: the map page itself calls it.

    Three parts, each made on its own, so a fault in one cannot take the others with it: what riders say, the lifts, the forecast.
    closed is the map's own list of closed lifts. The chip is the first of these that there is: from 16:00 tomorrow's forecast;
    the gondola shut; gusts of 80 and over; a rider's fresh word with its age; the forecast; and with nothing at all it is empty.
    The heading is the forecast's or the gondola's, else the rider's fresh word, else the temperature up top when that is all this
    viewer has of the forecast. With none of those it says nobody has reported, or since when nobody has."""
    at = at or clock()

    def part(make, empty):
        try:
            return make()
        except Exception:
            db.session.rollback()
            current_app.logger.warning('Conditions: one part could not be made', exc_info=True)
            return empty

    def told(got=True):
        kept, read_at = body(at) if got else (None, None)
        return forecast(kept, shut, staff, at), read_at
    said, word = part(lambda: live(rider, staff, at), ([], None))
    shut = part(lambda: lifts(closed, at), {})
    cast, read_at = part(told, None) or part(lambda: told(False), None) or (NOTHING, None)    # a forecast we cannot read: the lifts still speak
    late = at.hour >= 16
    if word and not late and not cast['hold']:
        chip = {'text': word['text'], 'said': True, 'at': word['at'], 'when': word['when'], 'until': word['until']}
    else:
        chip = {'text': cast['hold'] or cast['calm'], 'said': False, 'at': None, 'when': '', 'until': None}
    line = cast['line'] or (f"{word['text']}." if word else f"{cast['calm']}." if cast['calm'] else WORDS['none_late' if late else 'none'] if not said
                            else WORDS['none_since'].format(t=max(said, key=lambda r: r['at'])['clock'][3:]))
    return {'date': at.date().isoformat(), 'now': int(at.timestamp()), 'clock': at.strftime('%H:%M'),
            'open': time(8, 30) <= at.time() < time(16), 'tomorrow': late, 'chip': chip, 'calm': cast['calm'],
            'line': line, 'hints': cast['hints'], 'shut': shut.get('shut', ''), 'days': cast['days'],
            'read': {'at': _epoch(read_at)} if read_at else None, 'said': said}


def board():
    """For the staff page: when the forecast was last read well, when it was last tried (both UTC), and whether that try failed."""
    row = db.session.get(WeatherRead, 1)
    return {'read_at': row.read_at if row else None, 'tried_at': row.tried_at if row else None, 'failed': bool(row and row.failed)}
