"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today."""
import copy
import functools
import importlib.util
import itertools
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
import requests

from app import db
from app.models.conditions import SnowBack, SnowReport, WeatherRead
from app.models.crew_ping import CrewRider, LiftState
from app.models.map_spot import SpotClip
from app.models.members import Meetup, MemberReport
from app.services import conditions, crew, lift_status, rider_reports, tricks
from app.services.meetups import BANSKO
from tests.members_help import CLIP, PLATO, google_on, member
from tests.page_words import check_words
from tests.test_admin_only_dec13 import ADDING_PARTS
from tests.test_meetups import make

# One real reply from the forecast address, read on 24 Dec 2026 at 22:41 in Bansko: 23 Dec 00:00 to 27 Dec 23:00, three heights.
REPLY = json.loads(Path(__file__).with_name('fixtures').joinpath('weather.json').read_text(encoding='utf-8'))
ADDRESS = ('https://api.open-meteo.com/v1/forecast?latitude=41.8270,41.7813,41.7579&longitude=23.4773,23.4395,23.4358&elevation=990,1600,2510'
           '&timezone=Europe%2FSofia&past_days=1&forecast_days=4&wind_speed_unit=kmh'
           '&hourly=temperature_2m,apparent_temperature,precipitation,snowfall,wind_gusts_10m,weather_code')
FIXED = datetime(2026, 12, 24, 9, 30, tzinfo=BANSKO)                # the clock most tests run on: a morning the fixture covers
SIX = ('t', 'feel', 'wet', 'snow', 'gust', 'code')
TABLES = {'weather_reads', 'snow_reports', 'snow_backs'}
TOP_KEYS = {'date', 'now', 'clock', 'open', 'tomorrow', 'chip', 'calm', 'line', 'hints', 'shut', 'days', 'read', 'said'}
SAID_KEYS = {'id', 'who', 'crew', 'place', 'where', 'at', 'clock', 'stale', 'words', 'note', 'more', 'mine', 'backed'}
NO_CHIP = {'text': '', 'said': False, 'at': None, 'when': '', 'until': None}
GONE = {'error': 'That report has gone.'}


# ---- forecast ----
def test_the_three_tables_exist(app):
    assert TABLES <= set(db.metadata.tables) and TABLES <= set(db.inspect(db.engine).get_table_names())
    assert 'wind_log' not in db.metadata.tables                      # the gust log is not in this build


def bansko(day, hour, minute=0, month=12, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=BANSKO)


def changed(field=None, value=None, label='2026-12-25T12:00', height=2, drop=0, offset=None):
    """The fixture reply with one value swapped, its first hours dropped, or another offset."""
    reply = copy.deepcopy(REPLY)
    for point in reply:
        if offset is not None:
            point['utc_offset_seconds'] = offset
        point['hourly'] = {name: values[drop:] for name, values in point['hourly'].items()}
    if field:
        hourly = reply[height]['hourly']
        hourly[field][hourly['time'].index(label)] = value
    return reply


def without(body, *labels):
    """A kept forecast with those hours taken out."""
    keep = [i for i, label in enumerate(body['time']) if label not in labels]
    return {**body, 'time': [body['time'][i] for i in keep], 'pts': [{name: [pt[name][i] for i in keep] for name in SIX} for pt in body['pts']]}


def made(first, hours, off=7200):
    """A hand-made forecast: every value is its hour's place in the list."""
    start = datetime.fromisoformat(first)
    return {'v': 1, 'off': off, 'time': [(start + timedelta(hours=n)).strftime('%Y-%m-%dT%H:00') for n in range(hours)],
            'pts': [{name: list(range(hours)) for name in SIX} for _ in range(3)]}


class Reply:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def outside(monkeypatch, answer):
    """Stand in for the outside read: answer is a Reply, or an error to raise. Returns the list of reads that were asked for."""
    asked = []

    def get(url, **how):
        asked.append((url, how))
        assert not db.session().in_transaction()                     # the one database connection is handed back before the outside read
        if isinstance(answer, BaseException):
            raise answer
        return answer
    monkeypatch.setattr(requests, 'get', get)
    return asked


def kept():
    row = db.session.get(WeatherRead, 1)
    return (row.body, row.read_at, row.tried_at, row.failed)


def test_read_parses_three_heights_from_fixture(app):
    body = conditions.read(REPLY, FIXED)
    assert set(body) == {'v', 'off', 'time', 'pts'} and len(body['pts']) == 3
    assert len(body['time']) == 120 and body['time'][0] == '2026-12-23T00:00' and body['time'][-1] == '2026-12-27T23:00'
    assert all(set(pt) == set(SIX) and all(len(pt[name]) == 120 for name in SIX) for pt in body['pts'])
    i = body['time'].index('2026-12-25T09:00')                       # town, then mid mountain, then up top
    assert [pt['t'][i] for pt in body['pts']] == [1.2, -2.1, -6.5] and [pt['feel'][i] for pt in body['pts']] == [-1.6, -5.0, -10.6]
    assert [pt['wet'][i] for pt in body['pts']] == [0.1, 0.2, 0.5] and [pt['snow'][i] for pt in body['pts']] == [0.0, 0.14, 0.35]
    assert [pt['gust'][i] for pt in body['pts']] == [8.6, 10.8, 19.1] and [pt['code'][i] for pt in body['pts']] == [61, 71, 71]
    assert conditions.PLACES == ('town', 'mid', 'top')
    late = conditions.read(changed(drop=24), FIXED)                  # yesterday's hours are welcome, not needed
    assert len(late['time']) == 96 and late['time'][0] == '2026-12-24T00:00' and late['pts'][2]['t'] == body['pts'][2]['t'][24:]
    holed = conditions.read(changed('snowfall', None, '2026-12-23T05:00'), FIXED)   # an empty hour yesterday is only left out
    assert len(holed['time']) == 119 and '2026-12-23T05:00' not in holed['time'] and holed['pts'][0]['t'][5] == body['pts'][0]['t'][6]


def test_read_keeps_the_offset_and_the_format_number(app):
    body = conditions.read(REPLY, FIXED)
    assert body['v'] == 1 == conditions.V and body['off'] == 7200 and type(body['off']) is int
    assert conditions.read(changed(offset=10800), FIXED)['off'] == 10800
    assert json.loads(json.dumps(body)) == body                      # it goes into the database as it is


def test_read_rejects_missing_height(app):
    assert conditions.read(REPLY[:2], FIXED) == {} and conditions.read(REPLY + REPLY[:1], FIXED) == {} and conditions.read([], FIXED) == {}
    for bad in (None, 'no', {'error': True, 'reason': 'Too many requests'}, [REPLY[0], REPLY[1], {}], [REPLY[0], REPLY[1], {'hourly': {}}]):
        assert conditions.read(bad, FIXED) == {}, bad
    gone = changed()
    del gone[1]['hourly']['wind_gusts_10m']                          # a height with one of the six lists missing
    short = changed()
    short[2]['hourly']['snowfall'].pop()                             # or one list shorter than the hours
    other = changed()
    other[1]['hourly']['time'] = other[1]['hourly']['time'][1:] + ['2026-12-28T00:00']   # or hours that do not line up
    assert conditions.read(gone, FIXED) == {} and conditions.read(short, FIXED) == {} and conditions.read(other, FIXED) == {}
    assert conditions.read(changed(drop=30), FIXED) == {}            # today has to be whole, from 00:00
    assert conditions.read(REPLY, bansko(25, 0, 5)) == {}            # and so has the third day after: this reply stops a day short of it
    assert conditions.read(REPLY, bansko(24, 23, 59))                # still whole a minute before midnight


def test_read_rejects_null_and_absurd_values(app):
    for field, value in (('temperature_2m', None), ('apparent_temperature', None), ('precipitation', None), ('snowfall', None),
                         ('wind_gusts_10m', None), ('weather_code', None), ('temperature_2m', 40.1), ('temperature_2m', -45.1),
                         ('wind_gusts_10m', -1), ('wind_gusts_10m', 251), ('snowfall', 30.5), ('snowfall', -0.1),
                         ('temperature_2m', '3'), ('weather_code', True), ('precipitation', float('nan'))):
        for height in (0, 2):
            assert conditions.read(changed(field, value, height=height), FIXED) == {}, (field, value)
    for field, value in (('temperature_2m', 40), ('temperature_2m', -45), ('wind_gusts_10m', 250), ('wind_gusts_10m', 0), ('snowfall', 30)):
        assert conditions.read(changed(field, value), FIXED), (field, value)   # the edges themselves are let through
    for off, good in ((7200, True), (14 * 3600, True), (14 * 3600 + 1, False), (10 ** 9, False), (-10 ** 9, False)):    # a clock no place on earth keeps
        assert bool(conditions.read([{**REPLY[0], 'utc_offset_seconds': off}] + REPLY[1:], FIXED)) is good, off


def test_refresh_if_old_never_fetches_under_testing_or_when_off(app, monkeypatch):
    monkeypatch.setattr(conditions, 'clock', lambda: FIXED)
    asked = outside(monkeypatch, Reply(REPLY))
    assert app.config['TESTING'] and conditions.refresh_if_old() is None
    assert asked == [] and WeatherRead.query.count() == 0
    monkeypatch.setitem(app.config, 'TESTING', False)
    for off in ('off', 'OFF'):
        monkeypatch.setenv('WEATHER_FEED', off)
        conditions.refresh_if_old()
    assert asked == [] and WeatherRead.query.count() == 0
    monkeypatch.delenv('WEATHER_FEED')
    conditions.refresh_if_old()                                      # with neither in the way it does read
    assert len(asked) == 1 and kept()[1] == conditions.utc(FIXED)


def test_refresh_saves_body_and_read_at_on_200(app, monkeypatch):
    monkeypatch.setattr(conditions, 'clock', lambda: FIXED)
    asked = outside(monkeypatch, Reply(REPLY))
    assert conditions.refresh() is True
    body, read_at, tried_at, failed = kept()
    assert json.loads(body) == conditions.read(REPLY, FIXED) and failed is False and WeatherRead.query.count() == 1
    assert read_at == tried_at == conditions.utc(FIXED) == datetime(2026, 12, 24, 7, 30)
    assert asked == [(ADDRESS, {'timeout': (2, 3), 'headers': {'User-Agent': 'Mozilla/5.0 (compatible; mountain-map)'}})]
    assert conditions.body() == (conditions.read(REPLY, FIXED), read_at)


def test_refresh_keeps_old_body_on_429_timeout_and_bad_json(app, monkeypatch):
    outside(monkeypatch, Reply(REPLY))
    assert conditions.refresh(FIXED) is True
    body, read_at = kept()[:2]
    bad = (Reply(REPLY, 429), requests.Timeout('slow'), requests.ConnectionError('down'), Reply(ValueError('not json')),
           Reply({'error': True, 'reason': 'Too many requests'}), Reply(REPLY[:2]), Reply(changed('temperature_2m', None)), RuntimeError('anything else'))
    for n, answer in enumerate(bad, 1):
        at = FIXED + timedelta(minutes=31 * n)
        asked = outside(monkeypatch, answer)
        assert conditions.refresh(at) is False and len(asked) == 1, answer
        assert kept() == (body, read_at, conditions.utc(at), True), answer
    assert conditions.body(FIXED + timedelta(hours=5)) == (json.loads(body), read_at)   # the last good one still shows


def test_failed_read_retries_after_ten_minutes_not_thirty(app, monkeypatch):
    asked = outside(monkeypatch, Reply(REPLY, 500))
    assert conditions.refresh(FIXED) is False and len(asked) == 1
    assert conditions.refresh(FIXED + timedelta(minutes=9, seconds=59)) is False and len(asked) == 1      # too soon
    asked = outside(monkeypatch, Reply(REPLY))
    assert conditions.refresh(FIXED + timedelta(minutes=10)) is False and asked == []
    assert conditions.refresh(FIXED + timedelta(minutes=10, seconds=1)) is True and len(asked) == 1
    assert conditions.refresh(FIXED + timedelta(minutes=40)) is False and len(asked) == 1                # after a good one, thirty
    assert conditions.refresh(FIXED + timedelta(minutes=40, seconds=2)) is True and len(asked) == 2


def test_killed_read_retries_after_ten_minutes(app, monkeypatch):
    class Killed(BaseException):
        """The host stopping the request part way through the outside read."""
    asked = outside(monkeypatch, Killed())
    with pytest.raises(Killed):
        conditions.refresh(FIXED)
    db.session.rollback()
    assert kept() == (None, None, conditions.utc(FIXED), True) and len(asked) == 1    # stamped, nothing kept
    asked = outside(monkeypatch, Reply(REPLY))
    assert conditions.refresh(FIXED + timedelta(minutes=9)) is False and asked == []
    assert conditions.refresh(FIXED + timedelta(minutes=11)) is True and len(asked) == 1
    assert kept()[1:] == (conditions.utc(FIXED + timedelta(minutes=11)),) * 2 + (False,)


def test_second_caller_skips_while_the_stamp_is_fresh(app, monkeypatch):
    asked, second = [], []

    def get(url, **how):                                             # someone else asks while the first read is still out
        asked.append(url)
        second.append(conditions.refresh(FIXED + timedelta(seconds=1)))
        return Reply(REPLY)
    monkeypatch.setattr(requests, 'get', get)
    assert conditions.refresh(FIXED) is True
    assert second == [False] and len(asked) == 1 and WeatherRead.query.count() == 1
    assert conditions.refresh(FIXED + timedelta(minutes=29)) is False and len(asked) == 1
    assert kept()[1:] == (conditions.utc(FIXED),) * 2 + (False,)     # the skipped callers left the stamp alone


def test_values_follow_the_clock_not_the_position(app, monkeypatch):
    top = REPLY[2]['hourly']
    body = conditions.read(REPLY, FIXED)
    late = conditions.read(changed(drop=24), FIXED)                  # the same hours, each 24 places earlier in the list
    for at, label in ((FIXED, '2026-12-24T09:00'), (bansko(24, 15, 59), '2026-12-24T15:00'), (bansko(26, 0, 0), '2026-12-26T00:00')):
        i = top['time'].index(label)
        want = {'t': top['temperature_2m'][i], 'feel': top['apparent_temperature'][i], 'wet': top['precipitation'][i],
                'snow': top['snowfall'][i], 'gust': top['wind_gusts_10m'][i], 'code': top['weather_code'][i]}
        assert conditions.hour(body, 2, at) == want == conditions.hour(late, 2, at), label
    assert conditions.hour(body, 0, FIXED)['t'] == REPLY[0]['hourly']['temperature_2m'][33] != conditions.hour(body, 2, FIXED)['t']
    assert conditions.hour(body, 2, bansko(28, 0)) is None and conditions.hour(late, 2, bansko(23, 23)) is None   # hours it does not hold
    outside(monkeypatch, Reply(REPLY))                               # an evening read still gives the right hour at breakfast
    assert conditions.refresh(bansko(24, 20, 10)) is True
    breakfast = bansko(25, 7, 30)
    assert conditions.hour(conditions.body(breakfast)[0], 2, breakfast)['t'] == top['temperature_2m'][top['time'].index('2026-12-25T07:00')]


def test_keys_hold_across_the_march_clock_change(app):
    # Read on 27 Mar 2027, in winter time, so every hour is named two hours ahead of UTC. Bansko's clocks go forward at 03:00 on the 28th.
    body = made('2027-03-27T00:00', 96)
    assert conditions.key(bansko(27, 9, month=3, year=2027), 7200) == '2027-03-27T09:00'
    assert conditions.key(bansko(28, 2, 30, month=3, year=2027), 7200) == '2027-03-28T02:00'
    assert conditions.key(bansko(28, 4, month=3, year=2027), 7200) == '2027-03-28T03:00'     # the hour after 02:59 on the wall
    assert conditions.key(bansko(28, 9, month=3, year=2027), 7200) == '2027-03-28T08:00'
    assert conditions.hour(body, 2, bansko(27, 9, month=3, year=2027))['t'] == 9
    assert conditions.hour(body, 2, bansko(28, 9, month=3, year=2027))['t'] == 24 + 8        # 09:00 on the wall is only 23 hours on
    assert conditions.hour(body, 2, bansko(28, 10, month=3, year=2027))['t'] == 24 + 9
    start = conditions.utc(bansko(27, 20, month=3, year=2027))       # hour by hour through the night of the change: no gap, no repeat
    assert [conditions.hour(body, 0, (start + timedelta(hours=n)).replace(tzinfo=conditions.UTC))['t'] for n in range(16)] == list(range(20, 36))
    assert conditions.covers(body, date(2027, 3, 28)) and conditions.covers(body, date(2027, 3, 30))
    assert conditions.key(bansko(31, 9, month=10, year=2027), 10800) == '2027-10-31T10:00'   # and a summer read, after the clocks go back
    assert conditions.utc(bansko(28, 9, month=3, year=2027)) == datetime(2027, 3, 28, 6) and conditions.clock().tzinfo is BANSKO


def test_forecast_shows_to_24_hours_while_it_covers_the_lead_day(app, monkeypatch):
    assert conditions.body(FIXED) == (None, None)                    # nothing kept yet
    outside(monkeypatch, Reply(REPLY))
    evening = bansko(24, 20)
    assert conditions.refresh(evening) is True
    want = (conditions.read(REPLY, evening), conditions.utc(evening))
    assert conditions.body(bansko(25, 7, 30)) == want                # an evening read serves the breakfast page
    assert conditions.body(bansko(25, 19, 59)) == want
    assert conditions.body(bansko(25, 20)) == (None, None)           # 24 hours old: gone
    row = db.session.get(WeatherRead, 1)
    row.body = json.dumps(without(want[0], '2026-12-25T12:00'))      # an hour of the 25th's riding day missing
    db.session.commit()
    assert conditions.body(bansko(25, 7, 30)) == (None, None)        # the 25th is the lead day: no forecast
    assert conditions.body(bansko(24, 21)) == (None, None)           # and it already was the evening before
    row.read_at = conditions.utc(bansko(25, 15))
    db.session.commit()
    assert conditions.body(bansko(25, 15, 59)) == (None, None) and conditions.body(bansko(25, 16))[0]    # from 16:00 the lead day is the 26th
    for broken in ('', 'not json', '[]', 'null', json.dumps({**want[0], 'v': 2}), json.dumps({'v': 1}), json.dumps({**want[0], 'time': []})):
        row.body = broken
        db.session.commit()
        assert conditions.body(bansko(25, 16)) == (None, None), broken


def test_day_without_full_riding_hours_is_left_out(app):
    body = conditions.read(REPLY, FIXED)
    assert conditions.dates(body, FIXED) == [date(2026, 12, n) for n in (24, 25, 26, 27)]
    assert conditions.dates(body, bansko(24, 15, 59))[0] == date(2026, 12, 24) == conditions.lead(bansko(24, 15, 59))
    assert conditions.dates(body, bansko(24, 16)) == [date(2026, 12, n) for n in (25, 26, 27)]           # from 16:00 today is left out
    assert conditions.lead(bansko(24, 16)) == conditions.lead(bansko(24, 23, 59)) == conditions.lead(bansko(25, 0, 10)) == date(2026, 12, 25)
    for label in ('2026-12-26T09:00', '2026-12-26T12:00', '2026-12-26T16:00'):
        assert conditions.dates(without(body, label), FIXED) == [date(2026, 12, n) for n in (24, 25, 27)], label
    assert len(conditions.dates(without(body, '2026-12-26T08:00', '2026-12-26T17:00'), FIXED)) == 4      # only 09:00 to 16:00 count
    assert conditions.dates(body, bansko(25, 9, 30)) == [date(2026, 12, n) for n in (25, 26, 27)]        # yesterday's copy stops a day short
    assert conditions.dates(without(body, *[label for label in body['time'] if label[11:13] == '10']), FIXED) == []


# ---- sentences ----
_spec = importlib.util.spec_from_file_location('check_wording', Path(__file__).resolve().parents[1] / 'scripts/check_wording.py')
check_wording = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_wording)
EVENING = bansko(24, 17)                                             # from 16:00 the talk is of tomorrow
OPEN = {'gate': True, 'gondola_shut': False, 'top_shut': False, 'shut': ''}
GONDOLA_SHUT, TOP_SHUT = {**OPEN, 'gondola_shut': True}, {**OPEN, 'top_shut': True}
BY_PLACE = {('snow', 'snow', 'snow'): ('Snow forecast all the way down to town.', 'Snow forecast to town'),    # town, mid mountain, up top
            ('none', 'snow', 'snow'): ('Snow forecast from the gondola top up.', 'Snow forecast above town'),
            ('none', 'none', 'snow'): ('Snow forecast up top.', 'Snow forecast up top'),
            ('rain', 'snow', 'snow'): ('Rain in town, snow from the gondola top up.', 'Rain in town, snow above'),
            ('rain', 'rain', 'snow'): ('Rain up to the gondola top, snow higher up.', 'Rain low, snow up top'),
            ('none', 'rain', 'snow'): ('Rain up to the gondola top, snow higher up.', 'Rain low, snow up top'),
            ('rain', 'rain', 'rain'): ('Rain all the way up.', 'Rain all the way up'),
            ('rain', 'rain', 'none'): ('Rain up to the gondola top.', 'Rain to the gondola top'),
            ('rain', 'none', 'none'): ('Rain in town.', 'Rain in town')}


def still():
    """A hand-made forecast, 23 to 27 Dec 2026: every hour clear, calm and cold (2° in town, −3° at mid mountain, −8° up top)."""
    body = made('2026-12-23T00:00', 120)
    for pt, t in zip(body['pts'], (2, -3, -8)):
        pt.update(t=[t] * 120, feel=[t] * 120, wet=[0] * 120, snow=[0] * 120, gust=[10] * 120, code=[0] * 120)
    return body


def put(body, field, value, height=2, day=24, hours=range(9, 17)):
    """Set one thing at one height (0 town, 1 mid mountain, 2 up top) for those hours of a December day. Snow brings its own water."""
    for h in hours:
        i = body['time'].index(f'2026-12-{day:02d}T{h:02d}:00')
        body['pts'][height][field][i] = value
        if field == 'snow':
            body['pts'][height]['wet'][i] = round(value / 0.7, 2)
    return body


def fill(body, field, value, heights=range(3)):
    """Set one thing for every hour of every day at those heights. value may be a function of the hour of the day."""
    for height in heights:
        body['pts'][height][field] = [value(int(label[11:13])) if callable(value) else value for label in body['time']]
        if field == 'snow':
            body['pts'][height]['wet'] = [round(value / 0.7, 2)] * len(body['time'])
    return body


def heads(body, at=FIXED, day=None, **lifts):
    return [said['head'] for said in conditions.clauses(body, day or conditions.lead(at), at, lifts)]


def said(body, start, at=FIXED, **lifts):
    """The one clause whose sentence starts that way."""
    found = [c for c in conditions.clauses(body, conditions.lead(at), at, lifts) if c['head'].startswith(start)]
    assert len(found) == 1, (start, found)
    return found[0]


def rows(body, at=FIXED, day=0):
    """A day's three rows of words, by height: {'top', 'mid', 'town'}."""
    return dict(zip(('top', 'mid', 'town'), (row['words'] for row in conditions.days(body, at)[day]['rows'])))


def lift_read(shut=(), at=FIXED, ago=0):
    """The resort's page, read well that many minutes before: those lifts closed, the gondola and every other chair open.
    Returns the map's own list of closed lifts."""
    lift_status.save({name: name in shut for name in conditions.CHAIRS + conditions.GONDOLA})
    db.session.get(LiftState, lift_status.CHECKED).updated_at = conditions.utc(at) - timedelta(minutes=ago)
    db.session.commit()
    return rider_reports.closed_now()['closed']


@functools.lru_cache(maxsize=None)
def spoken():
    """Every kind of thing the forecast can say, from a couple of hundred hand-made days, morning and evening: {kind: set of strings}."""
    out = defaultdict(set)

    def hear(body, times=(FIXED, EVENING), shut=()):
        for at in times:
            for lifts in (OPEN,) + (shut if at.hour < 16 else ()):
                for clause in conditions.clauses(body, conditions.lead(at), at, lifts):
                    for part in ('head', 'rest', 'short'):
                        out[part].add(clause[part])
                told = conditions.forecast(body, lifts, True, at)
                out['line'].add(told['line'])
                out['hint'].update(told['hints'])
                out['chip'].update((told['calm'], told['hold']))
            for day in told['days']:
                out['name'].add(day['name'])
                out['sum'].add(day['sum'])
                for row in day['rows']:
                    out['label'].add(row['label'])
                    out['temp'].add(row['temp'])
                    out['words'].add(row['words'])
    for snow in (0.05, 0.3, 0.5, 0.8, 1.2, 2, 4):                    # cm an hour: every bucket turns up overnight, in the day and in a row
        hear(fill(still(), 'snow', snow))
    for gust in (10, 30, 45, 60, 85, 120, 250):
        hear(fill(still(), 'gust', gust), shut=(GONDOLA_SHUT, TOP_SHUT))
    # the longest and the shortest of each together: snow, gusts, sky, and a mild or a cold day
    for snow, gust, code, cold in itertools.product((0, 0.05, 4), (10, 30, 45, 60, 85, 120), (0, 45), (False, True)):
        body = fill(fill(fill(still(), 'snow', snow), 'gust', gust), 'code', code)
        if cold:                                                     # the widest temperatures a day's own line can hold
            fill(fill(body, 't', lambda hour: -12.4 if hour < 13 else -10), 'feel', -19.6)
        hear(body)
    for triple in itertools.product(('none', 'rain', 'snow'), repeat=3):
        hear(fallen(triple))
    for t in (-45, -38, -22, -15, -14, -10, -9, -8, -1, 0, 1, 5, 6, 9, 10, 40):   # every width of temperature, a feels-like well under it, the longest sky word
        body = fill(fill(still(), 'feel', t - 7), 'code', 2)
        for height, warmer in enumerate((10, 5, 0)):
            fill(body, 't', min(40, t + warmer), [height])
        hear(body)
    for code in (0, 1, 2, 3, 45, 48, 51, 99):
        for height in (0, 1, 2):                                     # that sky from this height up
            hear(fill(still(), 'code', code, range(height, 3)))
    for first in range(17):                                          # the wind arriving at each hour of the day
        hear(put(still(), 'gust', 60, hours=range(first, 17)), (bansko(24, 0, 10), FIXED))
    hear(put(still(), 't', 5, 1, 23, range(12, 16)))                 # a thaw yesterday, frozen since
    hear(put(still(), 't', 7, 1))                                    # a mild afternoon at mid mountain
    for gust in (60, 85, 120):
        hear(everything(gust), shut=(GONDOLA_SHUT, TOP_SHUT))
    return {kind: found - {''} for kind, found in out.items()}


def fallen(triple):
    """A forecast where that falls at 11:00 on the 24th and 25th: a triple of 'none', 'rain' or 'snow' for town, mid mountain and up top."""
    body = still()
    for height, what in enumerate(triple):
        for day in (24, 25):
            if what != 'none':
                put(body, 'snow' if what == 'snow' else 'wet', 1.5, height, day, [11])
    return body


def everything(gust):
    """A morning with something for every rule to say, the wind getting up at 13:00."""
    body = put(still(), 'gust', gust, hours=range(13, 17))
    for height in range(3):
        put(body, 'snow', 1, height, 23, [22])                       # a little overnight
        put(body, 'snow', 0.5, height)                               # 4 cm through the day
    put(body, 't', 5, 1, 23, range(12, 16))                          # a thaw yesterday, frozen since
    put(body, 't', 6, 1, 24, [14])                                   # and a mild afternoon
    put(body, 'feel', -20)
    return put(put(body, 'code', 45), 'code', 45, 1)


def test_round_first_then_compare(app):
    assert [conditions.degrees(t) for t in (-0.4, -0.5, -0.6, 0.4, 0.5, -4.5, -4.6, 3, -45)] == ['0°', '0°', '−1°', '0°', '1°', '−4°', '−5°', '3°', '−45°']
    assert conditions.degrees(-5) == '−5°'                 # the true minus sign, not a hyphen
    assert [conditions.near(g) for g in (0, 22.4, 22.5, 52.4, 52.5, 54.6, 57.4, 77.4, 79.6, 97.4, 97.5)] == [0, 20, 25, 50, 55, 55, 55, 75, 80, 95, 100]
    assert [(conditions.bucket(cm) or (0, None))[1] for cm in (0, 0.4, 0.5, 2.4, 2.5, 7.4, 7.5, 14.4, 14.5, 24.4, 24.5, 90)] == [
        None, None, 'a dusting', 'a dusting', 'about 5 cm', 'about 5 cm', 'about 10 cm', 'about 10 cm', 'about 20 cm', 'about 20 cm', '25 cm or more', '25 cm or more']
    assert 0.7 + 0.7 + 0.7 + 0.4 < 2.5 and conditions.whole(0.7 + 0.7 + 0.7 + 0.4) == 3    # a sum a hair under the half still goes up
    # and the same numbers through the sentences
    assert heads(put(still(), 't', -0.4)) == ['Clear up top, 0°.'] and heads(put(still(), 't', -0.6)) == ['Clear up top, −1°.']
    assert conditions.days(put(still(), 't', -0.4), FIXED)[0]['rows'][0]['temp'] == '0°'
    assert heads(put(still(), 'gust', 52.4)) == ['Clear up top, −8°.'] and rows(put(still(), 'gust', 52.4))['top'] == 'Windy, gusts near 50 km/h. Clear.' and rows(still())['top'] == 'Clear.'
    assert heads(put(still(), 'gust', 54.6))[0] == 'Strong wind up top, gusts near 55 km/h.'
    assert heads(put(still(), 'gust', 77.4))[0] == 'Strong wind up top, gusts near 75 km/h.'
    assert heads(put(still(), 'gust', 79.6))[0] == 'Very strong wind up top, gusts near 80 km/h.'
    assert heads(put(still(), 'snow', 2.4, hours=[11])) == ['Snow forecast up top.', '−8° up top.']    # a dusting in the day is not worth its own line
    assert heads(put(still(), 'snow', 2.5, hours=[11])) == ['About 5 cm forecast up top today.', '−8° up top.']    # the amount says it: no second line for "snow up top"
    assert heads(put(still(), 'snow', 14.4, hours=[11]))[0] == 'About 10 cm forecast up top today.'
    assert heads(put(still(), 'snow', 14.5, hours=[11]))[0] == 'About 20 cm forecast up top today.'
    assert heads(put(still(), 'snow', 0.07))[0] == 'Snow forecast up top.' and heads(put(still(), 'snow', 0.06)) == ['Clear up top, −8°.']    # 0.56 cm and 0.48 cm
    assert heads(put(still(), 'feel', -14.5)) == ['Clear up top, −8°.'] and heads(put(still(), 'feel', -14.6))[0] == 'Feels like −15° up top.'
    assert heads(put(still(), 't', 5.4, 1)) == ['Clear up top, −8°.'] and heads(put(still(), 't', 5.5, 1))[0] == 'Likely slush lower down after lunch.'
    assert heads(put(still(), 't', 6, 1), bansko(24, 12, 59))[0] == 'Likely slush lower down after lunch.'           # from 13:00 it is no longer after lunch
    assert heads(put(still(), 't', 6, 1), bansko(24, 13))[0] == 'Likely slush lower down.' and heads(put(still(), 't', 6, 1, 25), EVENING)[0] == 'Likely slush lower down after lunch.'


def test_wind_clauses_at_54_55_80_100_say_km_h(app):
    want = {52: None, 54: ('Strong wind up top, gusts near 55 km/h.', 'Windy up top', 'The top chairs may stop.'),
            55: ('Strong wind up top, gusts near 55 km/h.', 'Windy up top', 'The top chairs may stop.'),
            77: ('Strong wind up top, gusts near 75 km/h.', 'Windy up top', 'The top chairs may stop.'),
            80: ('Very strong wind up top, gusts near 80 km/h.', 'Very windy up top', 'The top chairs may not run, and the gondola may stop.'),
            97: ('Very strong wind up top, gusts near 95 km/h.', 'Very windy up top', 'The top chairs may not run, and the gondola may stop.'),
            100: ('Storm winds up top, gusts near 100 km/h.', 'Storm winds up top', 'Lifts may not run.'),
            250: ('Storm winds up top, gusts near 250 km/h.', 'Storm winds up top', 'Lifts may not run.')}
    for gust, clause in want.items():
        got = [(c['head'], c['short'], c['rest']) for c in conditions.clauses(put(still(), 'gust', gust), FIXED.date(), FIXED, OPEN) if 'wind' in c['head'].lower()]
        assert got == ([clause] if clause else []), gust
        assert all(head.endswith(' km/h.') and 'gusts near' in head for head, _, _ in got)
    assert heads(put(still(), 'gust', 60, hours=[16]))[0] == 'Strong wind up top from around 4 pm.'        # one hour of it is enough
    for body in (put(still(), 'gust', 120, 1), put(still(), 'gust', 120, 0), put(still(), 'gust', 120, hours=[8, 17])):
        assert heads(body) == ['Clear up top, −8°.']                 # only up top counts, and only the riding hours
    assert heads(put(still(), 'gust', 60, hours=[9]), bansko(24, 10, 5)) == ['Clear up top, −8°.']         # an hour already gone
    assert heads(put(still(), 'gust', 60, day=25, hours=[9]), EVENING)[0] == 'Strong wind up top, gusts near 60 km/h.'
    # a height's own row, and the short word in the day's line
    for gust, words, short in ((22, '', ''), (23, 'Breezy.', 'breezy'), (37, 'Breezy.', 'breezy'), (38, 'Windy, gusts near 40 km/h.', 'windy'),
                               (52, 'Windy, gusts near 50 km/h.', 'windy'), (53, 'Strong wind, gusts near 55 km/h.', 'windy'),
                               (77, 'Strong wind, gusts near 75 km/h.', 'windy'), (78, 'Very strong wind, gusts near 80 km/h.', 'very windy'),
                               (130, 'Very strong wind, gusts near 130 km/h.', 'very windy')):
        day = conditions.days(put(still(), 'gust', gust), FIXED)[0]
        assert day['rows'][0]['words'] == f'{words} Clear.'.strip() and day['sum'] == ' · '.join(filter(None, ('−8° up top now', 'clear', short))), gust
        assert day['rows'][1]['words'] == day['rows'][2]['words'] == 'Clear.'                               # under 25 km/h the wind is not worth a word


def test_wind_rest_drops_when_top_chairs_or_gondola_shut(app):
    for gust, start, rests in ((60, 'Strong wind', ('The top chairs may stop.', '', '')),
                               (85, 'Very strong wind', ('The top chairs may not run, and the gondola may stop.', 'The gondola may stop.', '')),
                               (120, 'Storm winds', ('Lifts may not run.', 'Lifts may not run.', ''))):
        body = put(still(), 'gust', gust)
        assert tuple(said(body, start, **lifts)['rest'] for lifts in (OPEN, TOP_SHUT, GONDOLA_SHUT)) == rests, gust
        assert said(body, start, **{**GONDOLA_SHUT, 'top_shut': True})['rest'] == ''
        assert said(body, start)['rest'] == rests[0]                 # nothing known about the lifts: nothing dropped
    windy = put(still(), 'gust', 85)
    told = conditions.forecast(windy, OPEN, at=FIXED)
    assert told['line'] == 'Very strong wind up top, gusts near 85 km/h.' and told['hints'][0] == 'The top chairs may not run, and the gondola may stop.'
    assert conditions.forecast(windy, TOP_SHUT, at=FIXED)['hints'][0] == 'The gondola may stop.'
    shut = conditions.forecast(windy, GONDOLA_SHUT, at=FIXED)        # the gondola leads, and the wind is told with no word about lifts
    assert shut['line'] == 'The gondola is shut right now.' and shut['hints'] == ['Very strong wind up top, gusts near 85 km/h.']
    assert conditions.forecast(put(still(), 'gust', 60), OPEN, at=FIXED)['hints'] == ['The top chairs may stop.', 'Clear up top, −8°.']
    assert conditions.forecast(put(still(), 'gust', 60), TOP_SHUT, at=FIXED)['hints'] == ['Clear up top, −8°.']
    assert all(' will ' not in f' {text} ' for text in spoken()['rest'] | spoken()['hint'])


def test_wind_hours_away_says_when_and_leaves_the_chip(app):
    body = put(still(), 'gust', 60, hours=range(13, 17))
    assert heads(body) == ['Strong wind up top from around 1 pm.', 'Clear up top, −8°.']
    assert said(body, 'Strong wind') == {'head': 'Strong wind up top from around 1 pm.', 'rest': 'Gusts near 60 km/h. The top chairs may stop.',
                                         'short': 'Windy from 1 pm', 'hint_only': False}
    assert heads(body, bansko(24, 11))[0] == heads(body, bansko(24, 0, 10))[0] == 'Strong wind up top from around 1 pm.'
    for at in (bansko(24, 11, 1), bansko(24, 12, 59), bansko(24, 13, 30)):
        assert heads(body, at) == ['Strong wind up top, gusts near 60 km/h.', 'Clear up top, −8°.'], at    # under two hours off, or here: said as now
    for first, word in ((9, '9 am'), (11, '11 am'), (12, 'noon'), (14, '2 pm'), (16, '4 pm')):
        assert heads(put(still(), 'gust', 60, hours=range(first, 17)), bansko(24, 6, 59))[0] == f'Strong wind up top from around {word}.'
    assert not any('from around' in head for head in heads(put(still(), 'gust', 60, hours=range(9, 17)), bansko(24, 7, 1)))
    blowing = put(still(), 'gust', 60, hours=range(6, 17))           # it was already blowing at breakfast: no time to give
    assert heads(blowing, bansko(24, 6, 30)) == ['Strong wind up top, gusts near 60 km/h.', 'Clear up top, −8°.']
    assert not any('from around' in head for head in heads(put(still(), 'gust', 60, day=25, hours=range(13, 17)), EVENING))    # today only
    assert heads(put(still(), 'gust', 50, hours=range(13, 17))) == ['Clear up top, −8°.']                 # no wind clause
    stronger = put(put(still(), 'gust', 60, hours=[12, 13]), 'gust', 85, hours=[14, 15, 16])
    assert heads(stronger)[0] == 'Very strong wind up top from around noon.'
    told = conditions.forecast(stronger, OPEN, at=FIXED)             # wind that has not come yet never holds the chip against a rider's word
    assert told['hold'] == '' and told['calm'] == 'Very windy from noon'
    assert told['hints'][0] == 'Gusts near 85 km/h. The top chairs may not run, and the gondola may stop.'
    assert conditions.forecast(stronger, OPEN, at=bansko(24, 14))['hold'] == 'Very windy up top'           # once it is here, it does
    told = conditions.forecast(body, OPEN, at=FIXED)
    assert told['hints'] == ['Gusts near 60 km/h. The top chairs may stop.', 'Clear up top, −8°.'] and told['calm'] == 'Windy from 1 pm'
    assert conditions.forecast(body, TOP_SHUT, at=FIXED)['hints'][0] == 'Gusts near 60 km/h.'
    snowy = put(body, 'snow', 5, hours=[10])
    assert heads(snowy) == ['Strong wind up top from around 1 pm.', 'About 5 cm forecast up top today.']


def test_rain_or_snow_by_place_every_combination(app):
    fired = 0
    for triple in itertools.product(('none', 'rain', 'snow'), repeat=3):
        body, want = fallen(triple), BY_PLACE.get(triple)
        for at in (FIXED, EVENING):
            got = [(c['head'], c['short'], c['rest'], c['hint_only']) for c in conditions.clauses(body, conditions.lead(at), at, OPEN)
                   if (c['head'], c['short']) in BY_PLACE.values()]
            assert got == ([want + ('', False)] if want else []), (triple, at)
            words = rows(body, at)                                   # each height still says what falls on it
            for height, what in zip(('town', 'mid', 'top'), triple):
                assert words[height] == {'snow': 'A dusting forecast.', 'rain': 'Rain.', 'none': 'Clear.'}[what], (triple, height)
        fired += bool(want)
    assert fired == 9 and conditions.FALLS == BY_PLACE
    assert heads(fallen(('rain', 'snow', 'snow')))[0] == 'Rain in town, snow from the gondola top up.'
    for wet, what in ((0.99, 'none'), (1, 'rain')):                  # a millimetre of rain is the line, in one hour or over several
        assert conditions.falls(conditions.window(put(still(), 'wet', wet, 0, hours=[11]), 0, FIXED.date(), FIXED)) == what
    assert conditions.falls(conditions.window(put(still(), 'wet', 0.25, 0, hours=range(12, 16)), 0, FIXED.date(), FIXED)) == 'rain'
    assert heads(put(still(), 'wet', 2, 0, hours=[9]), bansko(24, 10)) == ['Clear up top, −8°.']           # rain that has passed is not told


def test_light_snow_is_not_rain(app):
    body = put(put(still(), 'snow', 0.8, hours=[11]), 'wet', 1.14, hours=[11])       # 0.8 cm of snow is 1.14 mm of water, at −8°
    assert conditions.hour(body, 2, bansko(24, 11)) == {'t': -8, 'feel': -8, 'wet': 1.14, 'snow': 0.8, 'gust': 10, 'code': 0}
    assert conditions.falls(conditions.window(body, 2, FIXED.date(), FIXED)) == 'snow'
    assert heads(body) == ['Snow forecast up top.', '−8° up top.'] and rows(body)['top'] == 'A dusting forecast.'
    light = put(put(still(), 'snow', 0.42, hours=[11]), 'wet', 1.2, hours=[11])      # under half a cm, with a little rain in it
    assert conditions.falls(conditions.window(light, 2, FIXED.date(), FIXED)) == 'none'
    assert heads(light) == ['Clear up top, −8°.'] and rows(light)['top'] == 'Clear.'
    wetter = put(put(still(), 'snow', 0.42, hours=[11]), 'wet', 1.7, hours=[11])     # the same snow in real rain
    assert conditions.falls(conditions.window(wetter, 2, FIXED.date(), FIXED)) == 'rain' and rows(wetter)['top'] == 'Rain.'
    sleet = put(put(still(), 'wet', 2, 0, hours=range(9, 15)), 'snow', 0.35, 0, hours=[15, 16])    # a wet day in town with a little snow at the end is rain
    assert conditions.falls(conditions.window(sleet, 0, FIXED.date(), FIXED)) == 'rain' and rows(sleet)['town'] == 'Rain. A dusting forecast.'
    front = put(put(still(), 'wet', 0.4, 0, hours=[9, 10, 11]), 'snow', 1, 0, hours=range(12, 17))    # a little rain, then real snow: snow
    assert conditions.falls(conditions.window(front, 0, FIXED.date(), FIXED)) == 'snow'
    assert not any('Rain' in text for text in heads(body) + heads(light) + list(rows(body).values()) + list(rows(light).values()))


def test_overnight_snow_only_before_noon_and_from_midnight_without_yesterday(app):
    body = put(still(), 'snow', 5, day=23, hours=[20])               # 5 cm the evening before
    line = 'About 5 cm was forecast up top overnight.'              # in the morning the night is behind us
    assert said(body, 'About 5 cm') == {'head': line, 'rest': '', 'short': '5 cm forecast up top', 'hint_only': False}
    assert heads(body) == [line, 'Clear up top, −8°.'] and heads(body, bansko(24, 6))[0] == heads(body, bansko(24, 11, 59))[0] == line
    assert heads(body, bansko(24, 0, 10))[0] == heads(body, bansko(24, 5, 59))[0] == 'About 5 cm forecast up top overnight.'    # still dark: it is still coming
    assert heads(body, bansko(24, 12)) == ['Clear up top, −8°.']     # by noon the night is old news
    for day, hour, counts in ((23, 16, False), (23, 17, True), (24, 0, True), (24, 8, True), (24, 9, False)):
        assert (line in heads(put(still(), 'snow', 5, day=day, hours=[hour]))) is counts, (day, hour)    # 17:00 to 08:00
    for cm, head, short in ((0.4, None, None), (0.5, 'A dusting was forecast up top overnight.', 'Dusting forecast up top'),
                            (10, 'About 10 cm was forecast up top overnight.', '10 cm forecast up top'),
                            (20, 'About 20 cm was forecast up top overnight.', '20 cm forecast up top'),
                            (28, '25 cm or more was forecast up top overnight.', 'Big snow forecast up top')):
        got = conditions.clauses(put(still(), 'snow', cm, hours=[3]), FIXED.date(), FIXED, OPEN)[0]
        assert (got['head'], got['short']) == ((head, short) if head else ('Clear up top, −8°.', 'Clear up top, −8°')), cm
    assert heads(put(still(), 'snow', 5, 1, hours=[3])) == heads(put(still(), 'snow', 5, 0, hours=[3])) == ['Clear up top, −8°.']   # only up top
    # a later day has its night told at any hour
    tomorrow = put(still(), 'snow', 10, hours=[22])
    assert conditions.forecast(tomorrow, OPEN, at=EVENING)['line'] == 'Tomorrow: about 10 cm forecast up top overnight.'
    assert heads(tomorrow, bansko(24, 13), day=date(2026, 12, 25))[0] == 'About 10 cm forecast up top overnight.'
    # a forecast with nothing from yesterday counts the night from midnight
    late = without(body, *[label for label in body['time'] if label.startswith('2026-12-23')])
    assert late['time'][0] == '2026-12-24T00:00' and heads(late) == ['Clear up top, −8°.']
    assert heads(put(late, 'snow', 5, hours=[2]))[0] == line


def test_icy_morning_only_six_to_ten_and_needs_a_real_thaw(app):
    def thaw(high=5, night=-3, snow=0):
        """Mid mountain: yesterday's warmest hour, the night since, and the snow that fell on it."""
        body = put(still(), 't', high, 1, 23, [13])
        put(put(body, 't', night, 1, 23, range(17, 24)), 't', night, 1, 24, range(9))
        return put(body, 'snow', snow, 1, 24, [2])
    icy = 'Froze overnight, likely icy first thing.'
    assert said(thaw(), 'Froze') == {'head': icy, 'rest': '', 'short': 'Likely icy first thing', 'hint_only': False}
    assert heads(thaw()) == [icy, 'Clear up top, −8°.'] and icy in heads(thaw(), bansko(24, 6)) and icy in heads(thaw(), bansko(24, 9, 59))
    assert icy not in heads(thaw(), bansko(24, 10)) and icy not in heads(thaw(), bansko(24, 5, 59))    # by ten it is no longer first thing; before six the night is not over
    assert icy not in heads(still())                                 # no thaw yesterday: mid mountain stayed at −3°
    assert icy not in heads(thaw(high=3.4)) and icy in heads(thaw(high=3.5))          # 4 or more, in whole degrees: an ordinary cold day is not a thaw
    assert icy not in heads(thaw(night=-1.4)) and icy in heads(thaw(night=-1.6))      # −2 or colder
    assert icy not in heads(thaw(snow=2.5)) and icy in heads(thaw(snow=2.4))          # 3 cm on top of it and it is not ice
    assert icy in heads(put(thaw(), 'snow', 9, 2, 24, [2]))          # snow up top does not soften mid mountain
    assert icy not in heads(put(still(), 't', 5, 2, 23, [13]))       # and a thaw up top is not a thaw at mid mountain
    gone = without(thaw(), *[label for label in thaw()['time'] if label.startswith('2026-12-23')])
    assert icy not in heads(gone) and heads(gone) == ['Clear up top, −8°.']           # yesterday not in the forecast: not said
    assert icy not in heads(without(thaw(), '2026-12-23T12:00'))     # nor with a hole in yesterday's day
    for body in (thaw(), put(put(thaw(), 't', 5, 1, 24, [13]), 't', -3, 1, 25, range(9))):
        assert icy not in heads(body, EVENING) and icy not in heads(body, bansko(24, 9, 30), day=date(2026, 12, 25))    # never about tomorrow
    assert conditions.forecast(thaw(), OPEN, at=FIXED)['calm'] == 'Likely icy first thing'


def test_filler_line_when_fewer_than_two_clauses(app):
    assert conditions.clauses(still(), FIXED.date(), FIXED, OPEN) == [{'head': 'Clear up top, −8°.', 'rest': '', 'short': 'Clear up top, −8°', 'hint_only': False}]
    assert heads(put(still(), 'gust', 60)) == ['Strong wind up top, gusts near 60 km/h.', 'Clear up top, −8°.']          # one thing to say: still there
    assert heads(put(still(), 'gust', 60, hours=range(13, 17)))[-1] == 'Clear up top, −8°.'             # the wind's own hint is not a second
    assert heads(put(put(still(), 'gust', 60), 'feel', -20)) == ['Strong wind up top, gusts near 60 km/h.', 'Feels like −20° up top.']
    assert heads(still(), **GONDOLA_SHUT) == ['The gondola is shut right now.', 'Clear up top, −8°.']
    assert heads(put(still(), 'gust', 60), **GONDOLA_SHUT) == ['The gondola is shut right now.', 'Strong wind up top, gusts near 60 km/h.']
    for code, line in ((0, 'Clear up top, −8°.'), (1, 'Clear up top, −8°.'), (2, 'Some cloud up top, −8°.'), (3, 'Cloudy up top, −8°.'),
                       (51, '−8° up top.'), (99, '−8° up top.')):  # a code we have no word for says nothing
        assert heads(put(still(), 'code', code)) == [line], code
    assert heads(put(put(still(), 'code', 3, hours=range(9, 14)), 'code', 2, hours=range(14, 17))) == ['Cloudy up top, −8°.']        # the commonest
    mixed = put(put(put(still(), 'code', 1, hours=[11, 12]), 'code', 3, hours=[13, 14, 15]), 'code', 2, hours=[16])
    assert heads(mixed) == ['Clear up top, −8°.']                    # 0 and 1 are one sky: four clear hours to three cloudy
    assert heads(put(still(), 'code', 45)) == ['In the cloud up top.', '−8° up top.']                   # the cloud is not said twice
    assert heads(put(put(still(), 'code', 45), 'code', 48, 1)) == ['In the cloud from the gondola top up.', '−8° up top.']
    assert heads(put(still(), 'code', 45, hours=range(9, 13))) == ['In the cloud up top.', '−8° up top.']               # half the hours
    assert heads(put(still(), 'code', 45, hours=range(9, 12))) == ['Clear up top, −8°.'] and heads(put(still(), 'code', 45, 1)) == ['Clear up top, −8°.']
    assert heads(put(still(), 'snow', 1, hours=[11])) == ['Snow forecast up top.', '−8° up top.']       # nothing about the sky when snow is forecast
    # today it is this hour's temperature; for a later day, the warmest of its riding hours
    warm = put(put(still(), 't', -5, hours=[9]), 't', -6, day=25, hours=[14])
    assert heads(warm) == ['Clear up top, −5°.'] and heads(warm, bansko(24, 10)) == ['Clear up top, −8°.'] and heads(warm, bansko(24, 7)) == ['Clear up top, −8°.']
    assert heads(warm, EVENING) == ['Clear up top, −6°.']
    assert conditions.forecast(warm, OPEN, at=FIXED)['calm'] == 'Clear up top, −5°' and conditions.forecast(warm, OPEN, at=FIXED)['hints'] == []


def test_clauses_come_in_priority_order(app):
    assert heads(everything(60), **GONDOLA_SHUT) == [
        'The gondola is shut right now.', 'A dusting was forecast up top overnight.', 'Snow forecast all the way down to town.',
        'Strong wind up top from around 1 pm.', 'About 5 cm forecast up top today.',
        'In the cloud from the gondola top up.', 'Froze overnight, likely icy first thing.', 'Likely slush lower down after lunch.', 'Feels like −20° up top.']
    assert heads(everything(120))[:3] == ['Storm winds up top from around 1 pm.', 'A dusting was forecast up top overnight.', 'Snow forecast all the way down to town.']
    assert heads(everything(85))[0] == 'Very strong wind up top from around 1 pm.' and len(heads(everything(85))) == 8
    told = conditions.forecast(everything(120), OPEN, at=FIXED)      # the heading is the first, and the hints stop at three
    assert told['line'] == 'Storm winds up top from around 1 pm.' and told['hold'] == '' and told['calm'] == 'Storm winds from 1 pm'
    assert told['hints'] == ['Gusts near 120 km/h. Lifts may not run.', 'A dusting was forecast up top overnight.', 'Snow forecast all the way down to town.']
    assert conditions.forecast(everything(120), OPEN, at=bansko(24, 13))['hold'] == 'Storm winds up top'    # blowing now: it holds the chip
    shut = conditions.forecast(everything(120), GONDOLA_SHUT, at=FIXED)
    assert shut['line'] == 'The gondola is shut right now.' and shut['hold'] == 'Gondola shut' and shut['calm'] == 'Storm winds from 1 pm'
    assert shut['hints'] == ['Storm winds up top from around 1 pm. Gusts near 120 km/h.', 'A dusting was forecast up top overnight.', 'Snow forecast all the way down to town.']
    assert conditions.forecast(everything(60), OPEN, at=FIXED)['hold'] == ''          # wind under 80 does not hold the chip
    assert all(len(told['hints']) <= 3 for told in (conditions.forecast(everything(g), lifts, at=FIXED) for g in (60, 85, 120) for lifts in (OPEN, TOP_SHUT)))


def test_height_rows_and_the_day_line(app):
    body = put(put(put(still(), 'snow', 1.3), 'gust', 60), 'code', 45)
    put(put(body, 't', -4.6, hours=[9]), 'feel', -11.6, hours=[9])
    put(put(body, 'snow', 0.6, 1), 'gust', 30, 1)
    put(put(body, 'wet', 0.5, 0), 'code', 61, 0)
    today = conditions.days(body, FIXED)[0]
    assert today == {'name': 'Today', 'sum': '−5° up top now · about 10 cm · windy', 'rows': [
        {'label': 'Up top · 2500 m', 'temp': '−5°', 'words': 'Feels like −12°. About 10 cm forecast. Strong wind, gusts near 60 km/h. In the cloud.'},
        {'label': 'Mid mountain · gondola top, 1600 m', 'temp': '−3°', 'words': 'About 5 cm forecast. Breezy.'},
        {'label': 'Town · 990 m', 'temp': '2°', 'words': 'Rain.'}]}
    assert rows(put(still(), 'feel', -12.4, hours=[9]))['top'] == 'Clear.'                              # 4 under: not worth saying
    assert rows(put(still(), 'feel', -12.6, hours=[9]))['top'] == 'Feels like −13°. Clear.'
    assert rows(put(still(), 'code', 45, 0))['town'] == 'Fog.' and rows(put(still(), 'code', 48, 1))['mid'] == 'In the cloud.'
    assert rows(put(still(), 'code', 2))['top'] == 'Some cloud.' and rows(put(still(), 'code', 3))['top'] == 'Cloudy.'
    assert rows(put(still(), 'code', 51))['top'] == ''
    # today's row counts the riding hours still to come, like the rest of the row: the night before is the heading's to say, and an hour gone is gone
    assert rows(put(still(), 'snow', 10, day=23, hours=[17]))['top'] == rows(put(still(), 'snow', 10, hours=[3]))['top'] == 'Clear.'
    assert rows(put(still(), 'snow', 10, hours=[16]))['top'] == 'About 10 cm forecast.' and rows(put(still(), 'snow', 10, hours=[17]))['top'] == 'Clear.'
    assert rows(put(still(), 'snow', 10, hours=[10]), bansko(24, 12))['top'] == 'Clear.'
    # a later day's row has its night in it: 17:00 the day before to 16:00
    assert rows(put(still(), 'snow', 10, hours=[17]), day=1)['top'] == 'About 10 cm forecast. Clear.'
    assert rows(put(still(), 'snow', 10, hours=[16]), day=1)['top'] == rows(put(still(), 'snow', 10, day=25, hours=[17]), day=1)['top'] == 'Clear.'
    assert conditions.days(put(still(), 'snow', 28, hours=[11]), FIXED)[0]['sum'] == '−8° up top now · 25 cm or more'
    assert conditions.days(put(still(), 'snow', 1, hours=[11]), FIXED)[0]['sum'] == '−8° up top now · a dusting'
    assert conditions.days(put(still(), 'code', 51), FIXED)[0]['sum'] == '−8° up top now'               # no snow, no sky word, no wind worth a word
    # a later day: the riding hours, low to high, and no feels-like
    later = put(put(put(still(), 't', -9.4, day=25, hours=[9]), 't', -4.4, day=25, hours=[14]), 'feel', -30, day=25)
    put(put(later, 't', -20, day=25, hours=[8]), 't', 5, day=25, hours=[17])         # outside the riding hours
    friday = conditions.days(later, FIXED)[1]
    assert friday['name'] == 'Fri' and friday['sum'] == '−9° to −4° up top · clear'
    assert friday['rows'][0] == {'label': 'Up top · 2500 m', 'temp': '−9° to −4°', 'words': 'Clear.'}
    assert friday['rows'][1]['temp'] == '−3°' and friday['rows'][2]['temp'] == '2°'                     # one number when low and high are the same
    assert conditions.days(put(still(), 't', -0.4, 0, 25), FIXED)[1]['rows'][2]['temp'] == '0°'
    for day in conditions.days(conditions.read(REPLY, FIXED), FIXED):                # and the real reply
        assert set(day) == {'name', 'sum', 'rows'} and [row['label'] for row in day['rows']] == list(conditions.LABELS[::-1])
        assert all(set(row) == {'label', 'temp', 'words'} and row['temp'] and (not row['words'] or row['words'].endswith('.')) for row in day['rows'])
    assert [day['name'] for day in conditions.days(conditions.read(REPLY, FIXED), FIXED)] == ['Today', 'Fri', 'Sat', 'Sun']


def test_lead_day_at_1559_1600_1629_2000_2359_0010(app):
    body = put(put(still(), 'snow', 10, hours=[22]), 't', -5, day=25, hours=[13])    # 10 cm on the night of the 24th
    told = conditions.forecast(body, OPEN, at=bansko(24, 15, 59))
    assert conditions.lead(bansko(24, 15, 59)) == date(2026, 12, 24) and told['line'] == 'Clear up top, −8°.' and told['calm'] == 'Clear up top, −8°'
    assert [day['name'] for day in told['days']] == ['Today', 'Fri', 'Sat', 'Sun'] and told['days'][0]['sum'] == '−8° up top now · clear'
    for at in (bansko(24, 16), bansko(24, 16, 29), bansko(24, 20), bansko(24, 23, 59)):
        told = conditions.forecast(body, OPEN, at=at)
        assert conditions.lead(at) == date(2026, 12, 25), at
        assert told['line'] == 'Tomorrow: about 10 cm forecast up top overnight.' and told['calm'] == 'Tomorrow: 10 cm forecast up top', at
        assert told['hints'] == ['Clear up top, −5°.'] and told['hold'] == '', at    # only the heading and the chip say tomorrow
        assert [day['name'] for day in told['days']] == ['Tomorrow', 'Sat', 'Sun'], at
        assert told['days'][0]['sum'] == '−8° to −5° up top · about 10 cm' and told['days'][0]['rows'][0]['temp'] == '−8° to −5°', at
    told = conditions.forecast(body, OPEN, at=bansko(25, 0, 10))     # past midnight it is today again
    assert conditions.lead(bansko(25, 0, 10)) == date(2026, 12, 25) and told['line'] == 'About 10 cm forecast up top overnight.'
    assert told['calm'] == '10 cm forecast up top' and [day['name'] for day in told['days']] == ['Today', 'Sat', 'Sun']
    assert told['days'][0]['sum'] == '−8° up top now · clear'       # the night's snow is the heading's to say
    # the rest drops its capital, a number stays as it is, and with a storm coming tomorrow nothing holds the chip tonight
    assert conditions.forecast(still(), OPEN, at=EVENING)['line'] == 'Tomorrow: clear up top, −8°.'
    assert conditions.forecast(still(), OPEN, at=EVENING)['calm'] == 'Tomorrow: clear up top, −8°'
    big = conditions.forecast(put(still(), 'snow', 28, hours=[22]), OPEN, at=EVENING)
    assert big['line'] == 'Tomorrow: 25 cm or more forecast up top overnight.' and big['calm'] == 'Tomorrow: big snow forecast up top'
    storm = conditions.forecast(put(still(), 'gust', 120, day=25), OPEN, at=EVENING)
    assert storm['line'] == 'Tomorrow: storm winds up top, gusts near 120 km/h.' and storm['calm'] == 'Tomorrow: storm winds up top' and storm['hold'] == ''
    assert conditions.forecast(put(still(), 'gust', 120), OPEN, at=FIXED)['hold'] == 'Storm winds up top'
    assert conditions.forecast(put(still(), 'gust', 85), OPEN, at=FIXED)['hold'] == 'Very windy up top'
    assert conditions.forecast(None, OPEN, at=EVENING) == conditions.forecast(None, OPEN, at=FIXED) == {'line': '', 'hints': [], 'hold': '', 'calm': '', 'days': []}


def test_heading_is_one_sentence_and_46_characters_or_fewer(app):
    found = spoken()
    assert len(found['head']) > 60
    for head in found['head']:
        assert len(head) <= 46 and head.endswith('.') and not re.search(r'[.?!;]', head[:-1]), head
    assert max(map(len, found['head'])) == 44 and 'Very strong wind up top, gusts near 85 km/h.' in found['head']
    for start in ('The gondola is shut', 'Storm winds', 'Very strong wind', 'Strong wind up top, gusts', 'Strong wind up top from around', 'A dusting forecast up top overnight', 'A dusting was forecast up top overnight',
                  '25 cm or more forecast up top overnight', '25 cm or more was forecast up top overnight', 'About 20 cm forecast up top today', 'About 5 cm forecast up top in the day',
                  'In the cloud from', 'In the cloud up top', 'Froze overnight', 'Likely slush', 'Feels like', 'Clear up top', 'Some cloud up top',
                  'Cloudy up top', '−8° up top', 'Some cloud up top, −45°', 'Some cloud up top, 40°', 'Some cloud up top, 0°')\
            + tuple(head[:-1] for head, _ in BY_PLACE.values()):
        assert any(head.startswith(start) for head in found['head']), start          # every rule in the table spoke
    for line in found['line']:                                       # the heading itself, which from 16:00 starts with the day
        assert line in found['head'] or (line.startswith('Tomorrow: ') and len(line) <= 56 and line.count('.') == 1), line
        assert not line.startswith('Tomorrow: ') or line[10] == line[10].lower()
    assert any(line.startswith('Tomorrow: ') for line in found['line'])


def test_forecast_shorts_fit_24_and_likely_keeps_its_word(app):
    found = spoken()
    assert len(found['short']) > 40 and all(len(short) <= 24 and short[-1] not in '.?!' for short in found['short'])
    assert {'Gondola shut', 'Storm winds up top', 'Very windy up top', 'Windy up top', 'Windy from 11 am', 'Storm winds from 1 pm', 'Cloud up top', 'Likely icy first thing', 'Slush likely after lunch',
            'Dusting forecast up top', '5 cm forecast up top', '10 cm forecast up top', '20 cm forecast up top', 'Big snow forecast up top',
            'Feels like −45° up top', 'Some cloud up top, −45°'} | {short for _, short in BY_PLACE.values()} <= found['short']
    for chip in found['chip']:                                       # what reaches the chip: a short, with the day in front from 16:00
        assert len(chip) <= 34 and (chip in found['short'] or (chip.startswith('Tomorrow: ') and chip[10] == chip[10].lower())), chip
    assert 'Tomorrow: big snow forecast up top' in found['chip'] and 'Tomorrow: slush likely after lunch' in found['chip']
    likely = [(c['head'], c['short']) for body in (everything(60),) for c in conditions.clauses(body, FIXED.date(), FIXED, OPEN) if 'likely' in c['head'].lower()]
    assert likely == [('Froze overnight, likely icy first thing.', 'Likely icy first thing'), ('Likely slush lower down after lunch.', 'Slush likely after lunch')]
    assert all('about' not in short.lower() for short in found['short'])             # "forecast" carries the hedge on the chip


def test_day_summary_is_50_characters_or_fewer(app):
    found = spoken()
    assert len(found['sum']) > 90 and all(len(line) <= 50 for line in found['sum'])
    assert max(map(len, found['sum'])) == 48 and '−12° to −10° up top · 25 cm or more · very windy' in found['sum']
    for line in found['sum']:
        parts = line.split(' · ')
        assert 1 <= len(parts) <= 3 and re.fullmatch(r'−?\d+° up top now|−?\d+°( to −?\d+°)? up top', parts[0]), line
        wind = [part for part in parts[1:] if part in ('breezy', 'windy', 'very windy')]
        rest = [part for part in parts[1:] if part not in wind]
        assert len(wind) <= 1 and parts[len(parts) - len(wind):] == wind and 'light wind' not in line, line    # the wind, when it is worth a word, comes last
        assert len(rest) <= 1 and all(part in ('a dusting', 'about 5 cm', 'about 10 cm', 'about 20 cm', '25 cm or more', 'clear', 'some cloud', 'cloudy', 'in the cloud') for part in rest), line
    assert found['name'] == {'Today', 'Tomorrow', 'Fri', 'Sat', 'Sun'} and found['label'] == set(conditions.LABELS)
    assert all(re.fullmatch(r'−?\d+°( to −?\d+°)?', temp) for temp in found['temp']) and '−0°' not in ' '.join(found['temp'])


def test_gondola_sentence_only_in_gate_hours_with_a_fresh_read(app, monkeypatch):
    quiet = {'gate': False, 'gondola_shut': False, 'top_shut': False, 'shut': ''}
    assert conditions.lifts(conditions.GONDOLA, FIXED) == quiet      # the resort's page has never been read
    closed = lift_read(conditions.GONDOLA)
    assert set(closed) == set(conditions.GONDOLA) and lift_status.checked_at() == conditions.utc(FIXED)
    told = conditions.lifts(closed, FIXED)
    assert told == {'gate': True, 'gondola_shut': True, 'top_shut': False, 'shut': ''}
    first = {'head': 'The gondola is shut right now.', 'rest': '', 'short': 'Gondola shut', 'hint_only': False}
    assert conditions.clauses(still(), FIXED.date(), FIXED, told)[0] == first and conditions.clauses(None, FIXED.date(), FIXED, told) == [first]
    with_none = conditions.forecast(None, told, at=FIXED)            # it needs no forecast
    assert with_none == {'line': 'The gondola is shut right now.', 'hints': [], 'hold': 'Gondola shut', 'calm': '', 'days': []}
    assert conditions.forecast(still(), told, at=FIXED)['calm'] == 'Clear up top, −8°'
    for at, gate in ((bansko(24, 8, 59), False), (bansko(24, 9), True), (bansko(24, 15, 44), True), (bansko(24, 15, 45), False),
                     (bansko(24, 15, 59), False), (bansko(24, 20), False), (bansko(25, 0, 10), False), (bansko(25, 9), True)):
        told = conditions.lifts(lift_read(conditions.GONDOLA, at), at)               # read that very minute
        assert told == ({**quiet, 'gate': True, 'gondola_shut': True} if gate else quiet), at
        assert ('The gondola is shut right now.' in heads(still(), at, **told)) is gate, at
    for ago, gate in ((0, True), (30, True), (31, False), (24 * 60, False)):
        assert conditions.lifts(lift_read(conditions.GONDOLA, FIXED, ago), FIXED)['gondola_shut'] is gate, ago
    lift_read(conditions.GONDOLA)
    lift_status.save({})                                             # the last read of the resort's page failed
    db.session.get(LiftState, lift_status.CHECKED).updated_at = conditions.utc(FIXED)
    db.session.commit()
    assert lift_status.checked_at() is None and conditions.lifts(rider_reports.closed_now()['closed'], FIXED) == quiet
    for stage in conditions.GONDOLA:                                 # one stage alone is not the gondola shut, and it is not a chair
        assert conditions.lifts(lift_read([stage]), FIXED) == {**quiet, 'gate': True}
    assert conditions.lifts(lift_read(), FIXED) == {**quiet, 'gate': True}
    closed = lift_read(conditions.GONDOLA)                           # with no time given it asks the clock
    monkeypatch.setattr(conditions, 'clock', lambda: FIXED)
    assert conditions.lifts(closed) == {**quiet, 'gate': True, 'gondola_shut': True}
    monkeypatch.setattr(conditions, 'clock', lambda: bansko(24, 16, 30))
    assert conditions.lifts(closed) == quiet


def test_chairs_sentence_one_three_many_and_silent_when_all_shut(app):
    def shut(*names, at=FIXED):
        return conditions.lifts(lift_read(names, at), at)
    assert shut('Todorka') == {'gate': True, 'gondola_shut': False, 'top_shut': False, 'shut': 'The Todorka chair is shut right now.'}
    assert shut('Plato', 'Todorka')['shut'] == 'The Todorka and Plato chairs are shut right now.'       # in the mountain's order, whatever order they come in
    assert shut('Banderitsa 2', 'Plato', 'Todorka') == {'gate': True, 'gondola_shut': False, 'top_shut': True,
                                                        'shut': 'The Todorka, Plato and Banderitsa 2 chairs are shut right now.'}
    assert shut('Plato')['top_shut'] is False and shut('Banderitsa 2')['top_shut'] is False
    assert shut('Chalin Valog', 'Kolarski', 'Banderitsa 1')['shut'] == 'The Chalin Valog, Kolarski and Banderitsa 1 chairs are shut right now.'
    for n in range(4, 8):
        assert shut(*conditions.CHAIRS[:n])['shut'] == f'{n} of the 8 chairs are shut right now.', n
    assert len(conditions.CHAIRS) == 8 and shut(*conditions.CHAIRS) == {'gate': True, 'gondola_shut': False, 'top_shut': True, 'shut': ''}   # all eight: said by nobody
    assert shut()['shut'] == '' and shut('Todorka', *conditions.GONDOLA) == {'gate': True, 'gondola_shut': True, 'top_shut': False, 'shut': ''}
    for at in (bansko(24, 8, 59), bansko(24, 15, 45), bansko(24, 17)):
        assert shut('Todorka', 'Plato', 'Banderitsa 2', at=at) == {'gate': False, 'gondola_shut': False, 'top_shut': False, 'shut': ''}, at
    lift_read(['Todorka'])
    assert conditions.lifts(['Stara kotva', 'Todorka', 'Vlek Chalin'], FIXED)['shut'] == 'The Todorka chair is shut right now.'     # a drag lift is not a chair
    assert conditions.lifts(['Stara kotva'], FIXED)['shut'] == ''
    assert conditions.lifts(lift_read(['Todorka'], FIXED, 31), FIXED)['shut'] == ''  # an old read says nothing
    assert set(conditions.CHAIRS + conditions.GONDOLA) <= set(lift_status.lift_names())                 # our names are the map's names


def chairs_sentences():
    """Every chairs sentence there is: each set of closed chairs, with a fresh read in lift hours."""
    lift_read()
    picks = itertools.chain.from_iterable(itertools.combinations(conditions.CHAIRS, n) for n in range(9))
    return {conditions.lifts(pick, FIXED)['shut'] for pick in picks} - {''}


def every_string(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        yield from every_string(list(value.values()))
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from every_string(item)


def test_every_sentence_passes_the_wording_rules(app):
    found = spoken()
    forecast = set().union(*found.values())
    chairs = chairs_sentences()
    assert len(forecast) > 400 and len(chairs) == 8 + 28 + 56 + 4
    # every piece of rider-facing text the file holds: the form, the labels, the messages, and whatever is added later in capitals
    held = {name: value for name, value in vars(conditions).items() if name.isupper() and name not in ('URL', 'AGENT', 'FIELDS')}
    assert {'FORM', 'WORDS', 'THANKS', 'SIGN_IN', 'GONE', 'LABELS', 'FALLS', 'CM', 'GUSTS', 'SKY', 'HOLD'} <= set(held)
    fixed = set(every_string(list(held.values()))) - {''}
    assert set(conditions.WORDS.values()) <= fixed and {'Gondola queue', 'Visibility', '1 hour+', 'Plato is scraped, Shiligarnik is good'} <= fixed
    assert {'Thanks. Riders can see it now.', 'Thanks. Dan or Kevin will look at it.', 'Sign in to the crew map first.', 'That report has gone.'} <= fixed
    for text in sorted(forecast | chairs | fixed):
        check_words(text)                                            # tests/page_words.py: the patterns and the selling words
        assert check_wording.find_banned(text) == [], text           # scripts/check_wording.py: the banned list
        assert text in fixed or '-' not in text, text                # a hyphen never stands in for the minus sign
    with pytest.raises(AssertionError):                              # and both checks do bite
        check_words('Snow up top!')
    with pytest.raises(AssertionError):
        check_words('A deal of snow up top.')
    assert check_wording.find_banned('Your guide to the hill') == ['guide'] and check_wording.find_banned('The official forecast') == ['official']


def test_forecast_never_says_fell_new_powder_or_safe(app):
    found = spoken()
    forecast = set().union(*found.values()) | chairs_sentences()
    never = re.compile(r'\b(fell|fallen|new|fresh|powder|safe|safely|safety|bluebird|will|avalanche|piste|because|due)\b', re.I)
    assert never.search('10 cm of new snow') and never.search('It will be SAFE') and not never.search('Snow up top. Renewed.')
    for text in forecast:
        assert not never.search(text), text
        assert not re.search(r'\d[.,]\d', text) and not re.search(r'\d ?m\b', text.replace('2500 m', '').replace('1600 m', '').replace('990 m', '')), text
        assert not ('shut' in text and ('km/h' in text or 'wind' in text.lower())), text        # no reason, and no gust figure, beside a closure
    for text in found['head'] | found['words']:                      # snow in a sentence is always a forecast
        for sentence in text.split('. '):
            assert 'forecast' in sentence or not re.search(r'\bcm\b|dusting', sentence), text
    for text in found['head'] | found['rest'] | found['hint']:       # about lifts: only "may", or that the gondola is shut right now
        if re.search(r'\b(lifts?|chairs?)\b|\bgondola\b(?! top)', text, re.I):
            assert ' may ' in text or text == 'The gondola is shut right now.', text


def test_words_setting_staff_hides_sentences_from_riders_not_days(app, monkeypatch):
    body = put(put(still(), 'gust', 85), 't', -4.6, hours=[9])
    full = {'line': 'Very strong wind up top, gusts near 85 km/h.', 'hints': ['The top chairs may not run, and the gondola may stop.', 'Clear up top, −5°.'],
            'hold': 'Very windy up top', 'calm': 'Very windy up top', 'days': conditions.days(body, FIXED)}
    assert len(full['days']) == 4 and full['days'][0]['sum'] == '−5° up top now · clear · very windy'
    monkeypatch.delenv('WEATHER_WORDS', raising=False)               # not set: everyone gets the sentences
    assert conditions.forecast(body, OPEN, False, FIXED) == conditions.forecast(body, OPEN, True, FIXED) == full
    for setting in ('staff', 'STAFF', 'Staff'):
        monkeypatch.setenv('WEATHER_WORDS', setting)
        assert conditions.forecast(body, OPEN, True, FIXED) == full, setting
        rider = conditions.forecast(body, OPEN, False, FIXED)        # no heading, no hints, no wind on the chip; the days as they were
        assert rider == {'line': '', 'hints': [], 'hold': '', 'calm': '−5° up top', 'days': full['days']}, setting
    shut = conditions.forecast(body, GONDOLA_SHUT, False, FIXED)     # the gondola is the lift feed's word, not the forecast's
    assert shut == {'line': 'The gondola is shut right now.', 'hints': [], 'hold': 'Gondola shut', 'calm': '−5° up top', 'days': full['days']}
    for other in ('', 'off', 'everyone', 'riders'):                  # only the one word turns it on
        monkeypatch.setenv('WEATHER_WORDS', other)
        assert conditions.forecast(body, OPEN, False, FIXED) == full, other
    monkeypatch.setenv('WEATHER_WORDS', 'staff')
    evening = conditions.forecast(put(body, 't', -6.4, day=25), OPEN, False, EVENING)
    assert (evening['line'], evening['hints'], evening['hold'], evening['calm']) == ('', [], '', 'Tomorrow: −6° up top')
    assert [day['name'] for day in evening['days']] == ['Tomorrow', 'Sat', 'Sun'] and evening['days'] == conditions.forecast(body, OPEN, True, EVENING)['days']
    assert conditions.forecast(body, OPEN, True, EVENING)['line'] == 'Tomorrow: clear up top, −6°.'
    assert conditions.forecast(None, OPEN, False, FIXED) == {'line': '', 'hints': [], 'hold': '', 'calm': '', 'days': []}


# ---- reports ----
@pytest.fixture(autouse=True)
def who_is_asking_is_worked_out_on_every_request(app):
    """The suite keeps one app context open, so Flask-Login would remember the last person across phones.
    A real server starts each request clean; this makes the tests do the same."""
    from flask import g

    def forget():
        g.pop('_login_user', None)
    app.before_request_funcs.setdefault(None, []).insert(0, forget)


@pytest.fixture
def clock(monkeypatch):
    """The clock, at FIXED to begin with. clock(bansko(24, 11)) moves it."""
    def move(at):
        monkeypatch.setattr(conditions, 'clock', lambda: at)
    move(FIXED)
    return move


def riders(app, monkeypatch, *names):
    """Those members, each on a phone of their own."""
    google_on(monkeypatch)
    return [member(app, name) for name in names]


def who(name):
    return CrewRider.query.filter_by(name=name).one()


def staff_on(phone, user):
    """Sign that phone in to the site as this user as well (staff, when the user is an admin)."""
    with phone.session_transaction() as session:
        session['_user_id'], session['_fresh'] = str(user.id), True
    return phone


def say(phone, place='top', **taps):
    return phone.post('/map/conditions/post', json={'place': place, **taps})


def do(phone, what, report):
    return phone.post(f'/map/conditions/{what}', json={'report': report})


def box(phone):
    return phone.get('/map/conditions.json').get_json()


def epoch(at):
    return int(at.timestamp())


def keep(body, at=FIXED):
    """Keep that forecast as if it was read then."""
    db.session.merge(WeatherRead(id=1, body=body if isinstance(body, str) else json.dumps(body), read_at=conditions.utc(at),
                                 tried_at=conditions.utc(at), failed=False))
    db.session.commit()


def statuses():
    return [row.status for row in SnowReport.query.order_by(SnowReport.id)]


def flags():
    return [(flag.kind, flag.target_id, flag.rider.name, flag.status) for flag in MemberReport.query.order_by(MemberReport.id)]


def test_visitor_post_is_403_with_join(app, client, sample_user, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    assert say(kev, snow='icy').status_code == 200
    account = staff_on(app.test_client(), sample_user)               # signed in to the site, but not staff and not on the crew map
    for phone in (client, account):
        for what, body in (('post', {'place': 'top', 'snow': 'powder'}), ('same', {'report': 1}), ('off', {'report': 1}),
                           ('flag', {'report': 1}), ('pull', {'report': 1})):
            answer = phone.post(f'/map/conditions/{what}', json=body)
            assert answer.status_code == 403 and answer.get_json() == {'error': 'Sign in to the crew map first.', 'join': True}, what
            assert answer.headers['Cache-Control'] == 'no-store', what
    assert statuses() == ['live'] and SnowBack.query.count() == MemberReport.query.count() == 0
    assert kev.post('/map/conditions/shout', json={'report': 1}).status_code == 404 and kev.get('/map/conditions/post').status_code == 405


def test_place_and_one_tap_required(app, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    for body, why in (({}, 'Say where you are.'), ({'snow': 'icy'}, 'Say where you are.'), ({'place': 'summit', 'snow': 'icy'}, 'Say where you are.'),
                      ({'place': ['top'], 'snow': 'icy'}, 'Say where you are.'), ({'place': 'top'}, 'Tap at least one.'),
                      ({'place': 'top', 'note': 'Plato is scraped'}, 'Tap at least one.'),               # a line alone is not a report
                      ({'place': 'top', 'snow': 'ICY', 'sight': 'fog', 'wind': 3, 'queue': None}, 'Tap at least one.')):
        answer = kev.post('/map/conditions/post', json=body)
        assert answer.status_code == 400 and answer.get_json() == {'error': why} and answer.headers['Cache-Control'] == 'no-store', body
    for body in (['top', 'icy'], 'top', 7):                          # not a form at all
        assert kev.post('/map/conditions/post', json=body).get_json() == {'error': 'Say where you are.'}, body
    assert kev.post('/map/conditions/post', data='place=top').status_code == 400 and SnowReport.query.count() == 0
    answer = say(kev, snow='icy', sight='fog', wind=['strong'])      # what is not on the form is dropped, the rest is kept
    seen = answer.get_json()
    assert answer.status_code == 200 and answer.headers['Cache-Control'] == 'no-store' and set(seen) == TOP_KEYS | {'message'}
    assert seen['message'] == 'Thanks. Riders can see it now.'
    row = SnowReport.query.one()
    assert (row.place, row.snow, row.sight, row.wind, row.queue, row.note, row.crew, row.status) == ('top', 'icy', None, None, None, None, False, 'live')
    assert seen['said'] == [{'id': row.id, 'who': 'You', 'crew': False, 'place': 'top', 'where': 'up top', 'at': epoch(FIXED), 'clock': 'at 9:30',
                             'stale': epoch(FIXED) + 240 * 60, 'words': 'Icy.', 'note': '', 'more': 0, 'mine': True, 'backed': False}]
    assert set(seen['said'][0]) == SAID_KEYS
    mid = say(kev, 'mid', snow='powder', sight='flat', wind='strong', queue='q15', note='Plato is scraped').get_json()['said'][0]
    assert (mid['words'], mid['note'], mid['where']) == ('Powder. Flat light. Blowing hard. Lift queues about 15 min.', 'Plato is scraped', 'mid mountain')


def test_base_keeps_only_the_queue(app, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    answer = say(kev, 'base', snow='icy', sight='flat', wind='strong')
    assert answer.status_code == 400 and answer.get_json() == {'error': 'Tap at least one.'}
    seen = say(kev, 'base', snow='icy', sight='flat', wind='strong', queue='q30', note='Slow at the gates').get_json()['said'][0]
    row = SnowReport.query.one()
    assert (row.place, row.snow, row.sight, row.wind, row.queue, row.note) == ('base', None, None, None, 'q30', 'Slow at the gates')
    assert (seen['where'], seen['words'], seen['stale']) == ('gondola queue', 'Gondola queue about 30 min.', epoch(FIXED) + 45 * 60)
    heard = [say(kev, 'base', queue=queue).get_json()['said'][0]['words'] for queue in ('none', 'q15', 'q30', 'q60')]
    assert heard == ['Walk on at the gondola.', 'Gondola queue about 15 min.', 'Gondola queue about 30 min.', 'Gondola queue an hour or more.']


def test_link_in_note_refused(app, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    for note in ('see http://snow.example', 'HTTPS://snow.example', 'www.snow.example', 'look at WWW.snow', 'ahttpb'):
        answer = say(kev, snow='icy', note=note)
        assert answer.status_code == 400 and answer.get_json() == {'error': 'Leave links out.'}, note
    assert SnowReport.query.count() == 0
    say(kev, snow='icy', note='  Plato   is\n scraped,\tShiligarnik is good ' + 'x' * 100)       # the spaces are closed up, then it is cut at 80
    kept_note = SnowReport.query.one().note
    assert kept_note == ('Plato is scraped, Shiligarnik is good ' + 'x' * 100)[:80] and len(kept_note) == 80
    say(kev, 'mid', snow='icy', note=' \n ')
    assert SnowReport.query.filter_by(place='mid').one().note is None
    say(kev, 'low', snow='icy', note='<b>Icy</b> & "hard"')           # kept as typed: the page escapes it
    assert box(kev)['said'][0]['note'] == '<b>Icy</b> & "hard"' and '<b>Icy' not in kev.get('/map').get_data(as_text=True)


def test_one_live_report_per_rider_per_place(app, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    say(kev, snow='icy'); say(kev, snow='powder')
    assert statuses() == ['off', 'live'] and [row['words'] for row in box(mila)['said']] == ['Powder.']
    say(kev, 'mid', snow='groomed'); say(mila, snow='slush')         # another place, another rider: all three stay
    assert statuses() == ['off', 'live', 'live', 'live'] and len(box(mila)['said']) == 3
    assert conditions.staff_set(2, 'pulled') and say(kev, snow='icy').status_code == 200         # a new one also takes the place of one staff pulled,
    assert statuses() == ['off', 'off', 'live', 'live', 'live'] and conditions.staff_set(2, 'live') is False    # so putting that back cannot make two
    assert statuses() == ['off', 'off', 'live', 'live', 'live'] and SnowReport.query.count() == 5                # and no row is ever deleted


def test_twelve_a_day_cap(app, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    clock(bansko(23, 23, 59))
    assert say(kev, snow='icy').status_code == 200                  # yesterday's does not count, though it is the same day in UTC
    clock(bansko(24, 0, 10))
    for n in range(12):
        assert say(kev, ('top', 'mid')[n % 2], snow='icy').status_code == 200, n
    answer = say(kev, 'low', snow='icy')
    assert answer.status_code == 400 and answer.get_json() == {'error': 'That is a lot for one day. Try again tomorrow.'}
    assert SnowReport.query.count() == 13 and len(box(mila)['said']) == 2                        # the ones replaced count too
    assert say(mila, snow='icy').status_code == 200                 # each rider has their own twelve
    clock(bansko(24, 23, 59))
    assert say(kev, 'low', snow='icy').status_code == 400
    clock(bansko(25, 0, 0))
    assert say(kev, 'low', snow='icy').status_code == 200 and conditions.A_DAY == 12


def test_gone_at_bansko_midnight(app, client, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    clock(bansko(24, 23, 30))
    say(kev, snow='icy')
    clock(bansko(24, 23, 59))
    assert [len(box(phone)['said']) for phone in (kev, mila, client)] == [1, 1, 1]
    clock(bansko(25, 0, 0))
    for phone in (kev, mila, client):
        assert box(phone)['said'] == [] and box(phone)['line'] == 'No word from the hill yet today.' and box(phone)['chip'] == NO_CHIP
    for answer in (do(mila, 'same', 1), do(mila, 'flag', 1), do(kev, 'off', 1)):
        assert answer.status_code == 404 and answer.get_json() == GONE
    assert statuses() == ['live'] and SnowBack.query.count() == MemberReport.query.count() == 0   # the row is kept, only out of sight


def test_expires_at_is_next_bansko_midnight_at_2330_and_on_the_march_change(app, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')

    def runs_out(at):
        clock(at)
        assert say(kev, snow='icy').status_code == 200
        row = SnowReport.query.order_by(SnowReport.id.desc()).first()
        assert row.created_at == conditions.utc(at)
        return row.expires_at
    assert runs_out(bansko(24, 23, 30)) == datetime(2026, 12, 24, 22)                            # half an hour on, not a day
    assert runs_out(bansko(25, 0, 0)) == datetime(2026, 12, 25, 22)
    assert runs_out(bansko(27, 12, month=3, year=2027)) == datetime(2027, 3, 27, 22)
    # Bansko's clocks go forward at 03:00 on 28 Mar 2027: that day is 23 hours long, and its midnight comes an hour sooner in UTC
    assert runs_out(bansko(28, 0, 30, month=3, year=2027)) == datetime(2027, 3, 28, 21)          # 22 and a half hours on; a day on would be 22:30
    assert runs_out(bansko(28, 12, month=3, year=2027)) == datetime(2027, 3, 28, 21)
    assert runs_out(bansko(28, 23, 59, month=3, year=2027)) == datetime(2027, 3, 28, 21)


def test_take_your_own_down(app, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    say(kev, snow='icy')
    answer = do(mila, 'off', 1)                                      # not somebody else's
    assert answer.status_code == 404 and answer.get_json() == GONE and answer.headers['Cache-Control'] == 'no-store'
    for wrong in (True, '1', 1.5, [1], None, 2):                     # only a whole number that names a report
        assert do(kev, 'off', wrong).status_code == 404, wrong
    assert statuses() == ['live']
    answer = do(kev, 'off', 1)
    assert answer.status_code == 200 and answer.get_json()['message'] == '' and answer.get_json()['said'] == [] and statuses() == ['off']
    assert do(kev, 'off', 1).status_code == 404 and box(mila)['said'] == [] and SnowReport.query.count() == 1    # taken down, never deleted


def test_still_true_not_on_your_own_refreshes_clock_and_counts(app, client, clock, monkeypatch):
    kev, mila, zoe = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe')
    say(kev, snow='icy', wind='strong')
    for answer in (do(kev, 'same', 1), do(mila, 'same', 2), do(mila, 'same', '1')):               # not your own, and not one that is not there
        assert answer.status_code == 404 and answer.get_json() == GONE
    assert SnowBack.query.count() == 0
    clock(bansko(24, 10))
    answer = do(mila, 'same', 1)
    row = answer.get_json()['said'][0]
    assert answer.status_code == 200 and answer.get_json()['message'] == 'Thanks.' and set(answer.get_json()) == TOP_KEYS | {'message'}
    assert (row['who'], row['more'], row['backed'], row['mine']) == ('Kev and 1 more', 1, True, False)
    assert (row['at'], row['clock'], row['stale']) == (epoch(bansko(24, 10)), 'at 10:00', epoch(bansko(24, 14)))    # the report's clock starts again
    mine = box(kev)['said'][0]
    assert (mine['who'], mine['more'], mine['backed'], mine['mine']) == ('You and 1 more', 1, False, True)
    assert box(client)['said'][0]['who'] == '2 riders' and box(zoe)['said'][0]['backed'] is False
    clock(bansko(24, 10, 20))
    assert do(mila, 'same', 1).get_json()['said'][0]['at'] == epoch(bansko(24, 10, 20))           # tapping again moves the time on, and counts once
    assert SnowBack.query.count() == 1 and box(kev)['said'][0]['more'] == 1
    clock(bansko(24, 10, 10))
    assert do(zoe, 'same', 1).get_json()['said'][0]['who'] == 'Kev and 2 more' and box(client)['said'][0]['who'] == '3 riders'
    assert box(zoe)['said'][0]['at'] == epoch(bansko(24, 10, 20))    # the newest Still true is the clock
    clock(bansko(24, 11, 50))                                        # 140 minutes after it was posted, 90 after the last Still true
    chip = box(client)['chip']
    assert chip == {'text': 'Icy up top', 'said': True, 'at': epoch(bansko(24, 10, 20)), 'when': 'at 10:20', 'until': epoch(bansko(24, 11, 50))}
    clock(bansko(24, 11, 51))
    assert box(client)['chip'] == NO_CHIP


def test_stale_stamp_queue_45_wind_120_snow_240(app, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    say(kev, 'base', queue='q15'); say(kev, 'low', wind='breezy'); say(kev, 'mid', sight='cloud'); say(kev, 'top', snow='powder')
    say(mila, 'low', queue='q30'); say(mila, 'mid', wind='calm', queue='none'); say(mila, 'top', snow='slush', sight='clear', wind='calm', queue='q60')
    seen = box(mila)['said']
    minutes = {(row['who'], row['place']): (row['stale'] - row['at']) / 60 for row in seen}
    assert minutes == {('Kev', 'base'): 45, ('Kev', 'low'): 120, ('Kev', 'mid'): 120, ('Kev', 'top'): 240,
                       ('You', 'low'): 45, ('You', 'mid'): 120, ('You', 'top'): 240}             # a row is stale when its longest-lived tap is
    assert all(row['at'] == epoch(FIXED) for row in seen) and conditions.SHELF == {'snow': 240, 'sight': 120, 'wind': 120, 'queue': 45}


def test_stale_row_stays_in_said_until_midnight(app, client, clock, monkeypatch):
    mila, kev = riders(app, monkeypatch, 'Mila', 'Kev')
    clock(bansko(24, 8, 50))
    say(mila, 'base', queue='q30')
    for at in (bansko(24, 9, 36), bansko(24, 11), bansko(24, 23, 59)):                           # past its 45 minutes
        clock(at)
        seen = box(kev)
        row, = seen['said']
        assert row['stale'] == epoch(bansko(24, 9, 35)) < seen['now'] == epoch(at), at
        assert (row['who'], row['clock'], row['words'], row['where']) == ('Mila', 'at 8:50', 'Gondola queue about 30 min.', 'gondola queue'), at
        assert seen['chip'] == NO_CHIP and box(client)['said'][0]['who'] == 'A rider', at
    clock(bansko(25, 0, 0))
    assert box(kev)['said'] == [] and statuses() == ['live']


def test_rider_phrases_are_23_characters_or_fewer(app, clock, monkeypatch):
    riders(app, monkeypatch, 'Kev')
    phrases, sentences = {}, {}
    for place, field in itertools.product(conditions.WHERE, conditions.TAPS):
        for value in conditions.TAPS[field] if (place == 'base') == (field == 'queue') or field == 'queue' else ():
            row = SnowReport(rider_id=1, place=place, created_at=conditions.utc(FIXED), expires_at=conditions.utc(bansko(25, 0)), **{field: value})
            db.session.add(row)
            db.session.commit()
            (told,), word = conditions.live(at=FIXED)
            sentences[place, value], phrases[place, value] = told['words'], word and word['text']
            assert told['where'] == {'base': 'gondola queue', 'low': 'lower down', 'mid': 'mid mountain', 'top': 'up top'}[place]
            row.status = 'off'
            db.session.commit()
    label = {'powder': 'Powder', 'groomed': 'Groomed', 'icy': 'Icy', 'slush': 'Slush', 'clear': 'Clear', 'flat': 'Flat light', 'cloud': 'Cloud',
             'calm': 'No wind', 'breezy': 'Breezy', 'strong': 'Windy'}
    where = {'low': 'lower down', 'mid': 'mid mountain', 'top': 'up top'}
    want = {(place, value): f'{label[value]} {where[place]}' for place in where for value in label}
    want.update({('base', 'none'): 'Walk on at the gondola', ('base', 'q15'): 'Gondola queue 15 min', ('base', 'q30'): 'Gondola queue 30 min',
                 ('base', 'q60'): 'Gondola queue an hour'})
    on_chip = {spot: phrase for spot, phrase in phrases.items() if phrase}
    assert on_chip == want and len(on_chip) == 34 == len(set(on_chip.values()))
    assert max(map(len, on_chip.values())) == 23 == len(on_chip['mid', 'flat']) and on_chip['mid', 'flat'] == 'Flat light mid mountain'
    assert [spot for spot, phrase in phrases.items() if not phrase] == [(place, queue) for place in where for queue in ('none', 'q15', 'q30', 'q60')]
    row_words = {'powder': 'Powder.', 'groomed': 'Groomed.', 'icy': 'Icy.', 'slush': 'Slush.', 'clear': 'Clear.', 'flat': 'Flat light.', 'cloud': 'In the cloud.',
                 'calm': 'Calm.', 'breezy': 'Breezy.', 'strong': 'Blowing hard.', 'none': 'No lift queues.', 'q15': 'Lift queues about 15 min.',
                 'q30': 'Lift queues about 30 min.', 'q60': 'Lift queues an hour or more.'}
    assert all(sentences[place, value] == row_words[value] for place in where for value in row_words) and len(sentences) == 3 * 14 + 4
    assert [sentences['base', queue] for queue in ('none', 'q15', 'q30', 'q60')] == [
        'Walk on at the gondola.', 'Gondola queue about 15 min.', 'Gondola queue about 30 min.', 'Gondola queue an hour or more.']
    for text in list(on_chip.values()) + list(sentences.values()):
        check_words(text)
        assert check_wording.find_banned(text) == [], text


def test_chip_prefers_fresh_rider_word_and_falls_back_after_90_min(app, client, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    monkeypatch.delenv('WEATHER_WORDS', raising=False)
    keep(still())
    calm = {'text': 'Clear up top, −8°', 'said': False, 'at': None, 'when': '', 'until': None}
    assert box(client)['chip'] == calm and box(client)['calm'] == 'Clear up top, −8°'
    say(kev, snow='icy', sight='flat', wind='strong', note='Left side of Plato is scraped')
    for at, when in ((FIXED + timedelta(seconds=59), 'just now'), (bansko(24, 9, 31), '1 min ago'), (bansko(24, 9, 50), '20 min ago'),
                     (bansko(24, 10, 29), '59 min ago'), (bansko(24, 10, 30), 'at 9:30'), (bansko(24, 11), 'at 9:30')):
        clock(at)
        for phone in (client, kev, mila):
            seen = box(phone)
            assert seen['chip'] == {'text': 'Icy up top', 'said': True, 'at': epoch(FIXED), 'when': when, 'until': epoch(bansko(24, 11))}, at
            assert (seen['calm'], seen['line'], seen['hints']) == ('Clear up top, −8°', 'Clear up top, −8°.', []), at   # a rider's word never rewrites the forecast
    clock(bansko(24, 11, 1))
    assert box(client)['chip'] == calm and len(box(client)['said']) == 1                         # the row stays in the box
    say(mila, 'mid', sight='flat', wind='strong')                    # the newest report, and the first thing it says: snow, then visibility, then wind
    assert box(client)['chip']['text'] == 'Flat light mid mountain'
    say(kev, 'low', wind='calm')
    assert box(client)['chip']['text'] == 'No wind lower down'
    for phone in (client, kev):                                      # the line a rider typed never reaches the chip or the heading
        assert 'Plato' not in json.dumps([box(phone)[part] for part in ('chip', 'calm', 'line', 'hints')])


def test_chip_takes_base_queue_before_eleven(app, client, clock, monkeypatch):
    mila, kev, zoe = riders(app, monkeypatch, 'Mila', 'Kev', 'Zoe')
    clock(bansko(24, 9))
    say(mila, 'base', queue='q30')
    clock(bansko(24, 9, 10))
    say(kev, snow='icy')                                             # newer, but before 11:00 the queue at the gondola comes first
    clock(bansko(24, 9, 20))
    assert box(client)['chip'] == {'text': 'Gondola queue 30 min', 'said': True, 'at': epoch(bansko(24, 9)), 'when': '20 min ago',
                                   'until': epoch(bansko(24, 9, 45))}
    clock(bansko(24, 9, 45))
    assert box(client)['chip']['text'] == 'Gondola queue 30 min'
    clock(bansko(24, 9, 46))                                         # a queue is good for 45 minutes
    assert box(client)['chip']['text'] == 'Icy up top'
    clock(bansko(24, 10, 40))
    say(zoe, 'base', queue='none')
    chip = box(client)['chip']
    assert (chip['text'], chip['when'], chip['until']) == ('Walk on at the gondola', 'just now', epoch(bansko(24, 11)))   # and it lets go of the chip at 11:00
    clock(bansko(24, 10, 59))
    assert box(client)['chip']['text'] == 'Walk on at the gondola'
    clock(bansko(24, 11))
    assert box(client)['chip'] == NO_CHIP and len(box(client)['said']) == 3
    say(zoe, 'base', queue='q60')                                    # from 11:00 a queue report shows in the box only
    assert box(client)['chip'] == NO_CHIP and box(client)['said'][0]['words'] == 'Gondola queue an hour or more.'
    say(kev, 'mid', snow='powder')
    assert box(client)['chip']['text'] == 'Powder mid mountain' and conditions.QUEUE_UNTIL == 11


def test_queue_away_from_base_never_takes_the_chip(app, client, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    for queue in ('none', 'q15', 'q30', 'q60'):
        say(kev, queue=queue)
        assert box(client)['chip'] == NO_CHIP, queue
    assert [row['words'] for row in box(client)['said']] == ['Lift queues an hour or more.']    # it shows in the box
    clock(bansko(24, 9, 31))
    say(mila, 'mid', snow='icy', queue='q60')                        # with something else beside it, the something else can
    seen = box(client)
    assert seen['chip']['text'] == 'Icy mid mountain' and seen['said'][0]['words'] == 'Icy. Lift queues an hour or more.'
    do(mila, 'off', 5)
    assert box(client)['chip'] == NO_CHIP


def test_gondola_shut_and_storm_hold_the_chip_over_a_rider_word(app, client, admin_user, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    monkeypatch.delenv('WEATHER_WORDS', raising=False)
    keep(still())
    say(kev, snow='icy')
    assert box(client)['chip']['text'] == 'Icy up top'
    lift_read(conditions.GONDOLA)
    seen = box(client)
    assert seen['chip'] == {'text': 'Gondola shut', 'said': False, 'at': None, 'when': '', 'until': None}
    assert seen['line'] == 'The gondola is shut right now.' and seen['calm'] == 'Clear up top, −8°' and len(seen['said']) == 1
    lift_read()
    for gust, chip in ((120, 'Storm winds up top'), (85, 'Very windy up top')):
        keep(put(still(), 'gust', gust))
        seen = box(client)
        assert seen['chip'] == {'text': chip, 'said': False, 'at': None, 'when': '', 'until': None} and seen['calm'] == chip and len(seen['said']) == 1, gust
    keep(put(still(), 'gust', 60))                                   # strong wind alone does not hold it: what a rider just saw comes first
    seen = box(client)
    assert (seen['chip']['text'], seen['chip']['said'], seen['calm']) == ('Icy up top', True, 'Windy up top')
    monkeypatch.setenv('WEATHER_WORDS', 'staff')                     # forecast words for staff only: the storm holds the chip for staff, not for riders
    keep(put(still(), 'gust', 120))
    assert box(client)['chip']['text'] == box(kev)['chip']['text'] == 'Icy up top' and box(client)['calm'] == '−8° up top'
    assert box(staff_on(app.test_client(), admin_user))['chip']['text'] == 'Storm winds up top'
    lift_read(conditions.GONDOLA)                                    # the gondola is the lift feed's word, so it still holds for everyone
    assert box(client)['chip']['text'] == box(kev)['chip']['text'] == 'Gondola shut'


def test_chip_is_tomorrow_from_1600(app, client, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    monkeypatch.delenv('WEATHER_WORDS', raising=False)
    keep(put(still(), 'snow', 10, hours=[22]))                       # 10 cm on the night of the 24th
    clock(bansko(24, 15, 50))
    say(kev, snow='icy')
    clock(bansko(24, 15, 59))
    seen = box(client)
    assert (seen['chip']['text'], seen['chip']['said'], seen['tomorrow'], seen['open'], seen['days'][0]['name']) == ('Icy up top', True, False, True, 'Today')
    clock(bansko(24, 16))
    seen = box(client)
    assert seen['chip'] == {'text': 'Tomorrow: 10 cm forecast up top', 'said': False, 'at': None, 'when': '', 'until': None} and seen['calm'] == seen['chip']['text']
    assert seen['line'] == 'Tomorrow: about 10 cm forecast up top overnight.' and (seen['tomorrow'], seen['open'], seen['date']) == (True, False, '2026-12-24')
    assert [day['name'] for day in seen['days']] == ['Tomorrow', 'Sat', 'Sun'] and [row['words'] for row in seen['said']] == ['Icy.']   # today's reports stay listed
    lift_read(conditions.GONDOLA, bansko(24, 16))                    # and no lift word after hours
    assert box(client)['chip'] == seen['chip'] and box(client)['shut'] == '' and box(client)['line'] == seen['line']
    monkeypatch.setenv('WEATHER_WORDS', 'staff')                     # forecast words for staff only: tomorrow's temperature, and the heading is the rider's word
    assert box(client)['chip']['text'] == box(client)['calm'] == 'Tomorrow: −8° up top' and box(client)['line'] == 'Icy up top.'
    assert len(box(client)['days']) == 3 and box(client)['hints'] == []


def test_chip_is_empty_when_there_is_nothing(app, client, admin_user, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    empty = {'date': '2026-12-24', 'now': epoch(FIXED), 'clock': '09:30', 'open': True, 'tomorrow': False, 'chip': NO_CHIP, 'calm': '',
             'line': 'No word from the hill yet today.', 'hints': [], 'shut': '', 'days': [], 'read': None, 'said': []}
    for phone in (client, kev, staff_on(app.test_client(), admin_user)):
        assert box(phone) == empty
    assert re.search(r'<button[^>]*id="map-snow-open"[^>]*\shidden[^>]*>', client.get('/map').get_data(as_text=True))    # the chip steps aside
    for at, is_open in ((bansko(24, 8, 29), False), (bansko(24, 8, 30), True), (bansko(24, 15, 59), True), (bansko(24, 16), False)):
        clock(at)
        assert box(client)['open'] is is_open, at                    # the hours a member up there is asked how it is
    assert box(client) == {**empty, 'now': epoch(bansko(24, 16)), 'clock': '16:00', 'open': False, 'tomorrow': True, 'line': 'Nobody reported today.'}
    clock(FIXED)
    say(kev, snow='icy')                                             # no forecast: the heading is what a rider just said
    assert (box(client)['line'], box(client)['chip']['text'], box(client)['calm']) == ('Icy up top.', 'Icy up top', '')
    clock(bansko(24, 11, 1))                                         # no longer fresh, but still in the box: the heading cannot say nobody has spoken
    seen = box(client)
    assert seen['chip'] == NO_CHIP and seen['line'] == 'Nothing new from the hill since 9:30.' and len(seen['said']) == 1 and seen['read'] is None
    keep(still(), bansko(24, 11))
    monkeypatch.setenv('WEATHER_WORDS', 'staff')                     # forecast words for staff only: then it is the temperature up top
    assert box(client)['line'] == '−8° up top.' and box(client)['chip']['text'] == '−8° up top' and box(client)['read'] == {'at': epoch(bansko(24, 11))}
    do(kev, 'off', 1)
    assert box(client)['line'] == '−8° up top.' and box(client)['chip']['text'] == '−8° up top'


def test_visitor_sees_no_name_and_no_note_but_crew_named(app, client, admin_user, sample_user, clock, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    old = app.test_client()                                          # joined by name before Google sign-in was on: a visitor once it is
    assert old.post('/map/crew/join', json={'name': 'Old', 'email': 'old@example.com'}).status_code == 200
    boss, quillon, zorro = riders(app, monkeypatch, 'Boss', 'Quillon', 'Zorro')
    secrets = ('Quillon', 'Zorro', 'Zebra', 'fence', 'Yak', 'gully')
    assert not any(secret in client.get('/map').get_data(as_text=True) for secret in secrets)
    say(staff_on(boss, admin_user), 'mid', snow='groomed', note='Shiligarnik is good')
    clock(bansko(24, 9, 31))
    say(quillon, snow='icy', note='Zebra stripes by the fence')
    clock(bansko(24, 9, 32))
    say(zorro, 'low', snow='slush', note='Yak tracks in the gully')
    clock(bansko(24, 9, 35))
    do(zorro, 'same', 2)
    for phone in (client, staff_on(app.test_client(), sample_user), old):
        answer = phone.get('/map/conditions.json')
        assert [(row['who'], row['note'], row['crew'], row['mine'], row['backed']) for row in answer.get_json()['said']] == [
            ('Boss', 'Shiligarnik is good', True, False, False), ('2 riders', '', False, False, False), ('A rider', '', False, False, False)]
        assert [row['words'] for row in answer.get_json()['said']] == ['Groomed.', 'Icy.', 'Slush.']      # the taps, the place and the age are for everyone
        pages = answer.get_data(as_text=True) + phone.get('/map').get_data(as_text=True) + phone.get('/map?snow').get_data(as_text=True)
        assert not [secret for secret in secrets if secret in pages] and 'Shiligarnik is good' in pages
    named = [('Boss', 'Shiligarnik is good'), ('Quillon and 1 more', 'Zebra stripes by the fence'), ('Zorro', 'Yak tracks in the gully')]
    assert [(row['who'], row['note']) for row in box(member(app, 'Mila'))['said']] == named      # a member gets the names and the lines
    assert [(row['who'], row['note']) for row in box(staff_on(app.test_client(), admin_user))['said']] == named     # and so do staff, rider or not
    assert [(row['who'], row['mine'], row['backed']) for row in box(quillon)['said']] == [('Boss', False, False), ('You and 1 more', True, False), ('Zorro', False, False)]
    assert [(row['who'], row['mine'], row['backed']) for row in box(zorro)['said']] == [('Boss', False, False), ('Quillon and 1 more', False, True), ('You', True, False)]
    assert [(row['who'], row['crew'], row['mine']) for row in box(boss)['said']][0] == ('You', True, True)
    assert box(client)['chip']['text'] == 'Icy up top'               # the chip never shows a name
    crew.ban(who('Zorro'))                                           # a banned member's phone is a visitor's
    assert [(row['who'], row['note']) for row in box(zorro)['said']] == [('Boss', 'Shiligarnik is good'), ('2 riders', '')]
    assert 'Quillon' not in zorro.get('/map').get_data(as_text=True) + zorro.get('/map/conditions.json').get_data(as_text=True)


def test_crew_flag_set_only_for_staff_and_sorted_first(app, client, admin_user, sample_user, clock, monkeypatch):
    boss, mila, kev = riders(app, monkeypatch, 'Boss', 'Mila', 'Kev')
    say(staff_on(boss, admin_user), 'mid', snow='groomed', note='Shiligarnik is good')
    clock(bansko(24, 9, 40))
    say(mila, snow='icy', crew=True)                                 # a member cannot say they are the crew
    clock(bansko(24, 9, 50))
    say(staff_on(kev, sample_user), 'low', snow='slush')             # and a site account that is not an admin is not the crew
    assert [(row.rider.name, row.crew) for row in SnowReport.query.order_by(SnowReport.id)] == [('Boss', True), ('Mila', False), ('Kev', False)]
    for phone in (client, mila, boss):
        assert [(row['place'], row['crew']) for row in box(phone)['said']] == [('mid', True), ('low', False), ('top', False)]   # the crew's first, then the newest
    assert box(client)['chip']['text'] == 'Slush lower down'         # on the chip the newest word still wins
    assert SnowReport.query.first().expires_at == conditions.utc(bansko(25, 0))                  # the same midnight as any other
    lone = staff_on(app.test_client(), admin_user)                   # staff with no rider cookie can read and pull, not post
    assert say(lone, snow='powder').status_code == 403 and SnowReport.query.count() == 3


# ---- flags, staff, ban ----
def test_one_flag_leaves_chip_and_hides_for_flagger(app, client, clock, monkeypatch):
    kev, mila, zoe = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe')
    say(zoe, 'mid', snow='groomed')
    clock(bansko(24, 9, 40))
    say(kev, snow='icy')
    assert box(client)['chip']['text'] == 'Icy up top'
    answer = do(mila, 'flag', 2)
    seen = answer.get_json()
    assert answer.status_code == 200 and seen['message'] == 'Thanks. Dan or Kevin will look at it.' and set(seen) == TOP_KEYS | {'message'}
    assert [row['id'] for row in seen['said']] == [1] == [row['id'] for row in box(mila)['said']]   # the row goes for the rider who flagged it
    for phone in (kev, zoe, client):
        assert [row['id'] for row in box(phone)['said']] == [2, 1]   # and for nobody else
    for phone in (kev, zoe, client, mila):
        assert box(phone)['chip']['text'] == 'Groomed mid mountain'  # but one flag takes it off the chip for everyone
    assert flags() == [('snow', 2, 'Mila', 'new')] and statuses() == ['live', 'live']
    assert do(mila, 'flag', 2).status_code == 200 and len(flags()) == 1                          # a second tap is the same flag
    assert conditions.staff_set(2, 'live') and flags() == [('snow', 2, 'Mila', 'kept')]          # staff keep it: back on the chip, and back for her
    assert box(mila)['chip']['text'] == 'Icy up top' and len(box(mila)['said']) == 2


def test_three_flags_hide(app, client, clock, monkeypatch):
    kev, mila, zoe, ana = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe', 'Ana')
    say(kev, snow='icy')
    do(mila, 'flag', 1); do(zoe, 'flag', 1)
    assert statuses() == ['live'] and [len(box(phone)['said']) for phone in (ana, client, kev, mila)] == [1, 1, 1, 0]   # two flags: still up
    assert do(ana, 'flag', 1).get_json()['said'] == [] and statuses() == ['hidden'] and tricks.HIDE_AT == 3
    for phone in (kev, mila, client):
        assert box(phone)['said'] == [] and box(phone)['chip'] == NO_CHIP                        # hidden from everyone, its own rider too
    waiting, = tricks.waiting_reports()
    assert (waiting['kind'], waiting['target'].id, [flag.rider.name for flag in waiting['reports']]) == ('snow', 1, ['Mila', 'Zoe', 'Ana'])


def test_flag_your_own_is_404(app, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    say(kev, snow='icy')
    answer = do(kev, 'flag', 1)
    assert answer.status_code == 404 and answer.get_json() == GONE and answer.headers['Cache-Control'] == 'no-store'
    assert flags() == [] and statuses() == ['live'] and conditions.flag(who('Kev'), 1) is False


def test_flag_on_expired_off_or_pulled_is_404(app, clock, monkeypatch):
    kev, mila, zoe = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe')
    say(kev, snow='icy'); say(kev, 'mid', snow='icy'); say(kev, 'low', snow='icy'); say(zoe, snow='slush'); say(zoe, 'mid', snow='slush')
    do(kev, 'off', 1)
    conditions.staff_set(2, 'pulled')
    db.session.get(SnowReport, 3).status = 'hidden'
    db.session.commit()
    crew.ban(who('Zoe'))
    assert statuses() == ['off', 'pulled', 'hidden', 'banned', 'banned']
    for report in (1, 2, 3, 4, 5, 6, None, '4', True):               # a flag looks a report up by its number alone, so each of these is checked first
        answer = do(mila, 'flag', report)
        assert answer.status_code == 404 and answer.get_json() == GONE, report
    crew.ban(who('Zoe'), False)
    clock(bansko(25, 0, 0))                                          # still 'live' in the table, but yesterday's
    assert db.session.get(SnowReport, 4).status == 'live' and do(mila, 'flag', 4).status_code == 404
    assert flags() == [] and tricks.waiting_reports() == []          # nothing reached the list staff work from
    clock(bansko(24, 23, 59))                                        # the same report a minute before midnight
    assert do(mila, 'flag', 4).status_code == 200 and flags() == [('snow', 4, 'Mila', 'new')]


def test_crew_row_cannot_be_flagged(app, admin_user, clock, monkeypatch):
    boss, mila = riders(app, monkeypatch, 'Boss', 'Mila')
    say(staff_on(boss, admin_user), snow='icy')
    answer = do(mila, 'flag', 1)
    assert answer.status_code == 404 and answer.get_json() == GONE and flags() == [] and conditions.flag(who('Mila'), 1) is False
    assert box(mila)['said'][0]['crew'] is True and statuses() == ['live']
    assert do(mila, 'same', 1).get_json()['said'][0]['who'] == 'Boss and 1 more'                 # it can still be backed


def test_staff_pull_on_map_and_stranger_pull_is_404(app, client, admin_user, sample_user, clock, monkeypatch):
    kev, mila, zoe = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe')
    say(kev, snow='icy')
    do(mila, 'flag', 1)
    for phone in (mila, kev, staff_on(zoe, sample_user)):            # members who are not staff, the report's own rider among them
        answer = do(phone, 'pull', 1)
        assert answer.status_code == 404 and answer.get_json() == GONE and answer.headers['Cache-Control'] == 'no-store'
    for phone in (client, staff_on(app.test_client(), sample_user)):                             # and somebody who is not signed in to the map at all
        assert do(phone, 'pull', 1).status_code == 403
    assert statuses() == ['live'] and flags() == [('snow', 1, 'Mila', 'new')]
    staff = staff_on(app.test_client(), admin_user)                  # staff need no rider cookie for this
    for wrong in (2, None, '1', True):
        assert do(staff, 'pull', wrong).status_code == 404 and do(staff, 'pull', wrong).get_json() == GONE, wrong
    answer = do(staff, 'pull', 1)
    seen = answer.get_json()
    assert answer.status_code == 200 and answer.headers['Cache-Control'] == 'no-store' and seen['message'] == 'Pulled.' and set(seen) == TOP_KEYS | {'message'}
    assert seen['said'] == [] and statuses() == ['pulled'] and flags() == [('snow', 1, 'Mila', 'pulled')] and box(kev)['said'] == []
    for what in ('same', 'off', 'flag', 'post'):                     # pulling is all staff can do without a rider cookie
        assert do(staff, what, 1).status_code == 403, what
    say(kev, 'mid', snow='powder')
    do(kev, 'off', 2)
    assert do(staff, 'pull', 2).status_code == 404 and statuses() == ['pulled', 'off']           # one its rider took down has gone already
    say(mila, snow='slush')
    assert do(staff_on(member(app, 'Boss'), admin_user), 'pull', 3).get_json()['said'] == []     # staff who are on the crew map too


def act(staff, action, report):
    """Staff press a button on Admin > Members; the page they land on."""
    return staff.post('/admin/members', data={'action': action, 'id': report}, follow_redirects=True).get_data(as_text=True)


def test_admin_pull_and_keep_snow(app, client, admin_user, sample_user, clock, monkeypatch):
    kev, mila, zoe, ana = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe', 'Ana')
    kev.post('/map/conditions/post', json={'place': 'top', 'snow': 'icy', 'sight': 'flat', 'note': 'Left side of <b>Plato</b> is scraped'})
    say(kev, 'base', queue='q30'); say(kev, 'mid', snow='slush')
    for report in (1, 2, 3):
        do(mila, 'flag', report)
    do(zoe, 'flag', 3); do(ana, 'flag', 3)
    assert statuses() == ['live', 'live', 'hidden']
    staff = staff_on(app.test_client(), admin_user)
    page = staff.get('/admin/members').get_data(as_text=True)
    assert 'Snow report: up top, Icy. Flat light. "Left side of &lt;b&gt;Plato&lt;/b&gt; is scraped"</td><td>Kev</td>' in page   # the line is text, never markup
    assert 'Snow report: gondola queue, Gondola queue about 30 min.</td><td>Kev</td>' in page                   # no line: no empty quotes
    assert 'Snow report: mid mountain, Slush.</td><td>Kev</td>' in page and '<td>Mila, Zoe, Ana</td>' in page    # and who flagged it
    assert page.count('value="pull-snow"') == 3 == page.count('value="keep-snow"') and 'Clips, meetups and snow reports go up at once.' in page
    assert "One flag already takes a snow report off the map's top line." in page.replace('&#39;', "'")
    for phone in (client, kev, staff_on(app.test_client(), sample_user)):                        # only staff get to press them
        answer = phone.post('/admin/members', data={'action': 'pull-snow', 'id': 1})
        assert answer.status_code == 302 and statuses() == ['live', 'live', 'hidden'], answer.headers['Location']
    page = act(staff, 'pull-snow', 1)
    assert 'Report pulled.' in page and 'Snow report: up top' not in page and 'Snow report: gondola queue' in page
    assert statuses() == ['pulled', 'live', 'hidden'] and flags()[0] == ('snow', 1, 'Mila', 'pulled')
    assert [row['id'] for row in box(kev)['said']] == [2]
    page = act(staff, 'keep-snow', 2)                                # kept: it stays up and the flag is closed
    assert 'Report is back up.' in page and 'Snow report: gondola queue' not in page and flags()[1] == ('snow', 2, 'Mila', 'kept')
    page = act(staff, 'keep-snow', 3)                                # three flags had hidden this one
    assert 'Report is back up.' in page and 'Nothing flagged.' in page and statuses() == ['pulled', 'live', 'live']
    assert {flag[3] for flag in flags()[2:]} == {'kept'} and [row['id'] for row in box(mila)['said']] == [3, 2]
    assert 'Report is back up.' in act(staff, 'keep-snow', 1) and statuses() == ['live', 'live', 'live']             # a pulled one can come back the same day
    for action, report in (('keep-snow', 99), ('pull-snow', 99), ('pull-snow', ''), ('keep-snow', 'one'), ('keep-snow', '')):
        page = act(staff, action, report)
        assert 'Report pulled.' not in page and 'Report is back up.' not in page, (action, report)
    do(kev, 'off', 2)
    assert 'Report is back up.' not in act(staff, 'keep-snow', 2) and statuses() == ['live', 'off', 'live']         # never one its rider took down
    assert 'Report pulled.' in act(staff, 'pull-snow', 3)
    do(zoe, 'flag', 1)                                               # a new flag, from somebody who had not flagged it before
    assert 'Snow report: up top' in staff.get('/admin/members').get_data(as_text=True)
    clock(bansko(25, 0, 0))                                          # midnight: the page stops listing yesterday's flag, and nothing comes back
    assert 'Nothing flagged.' in staff.get('/admin/members').get_data(as_text=True) and flags()[-1] == ('snow', 1, 'Zoe', 'kept')
    assert 'Report is back up.' not in act(staff, 'keep-snow', 3) and statuses() == ['live', 'off', 'pulled']


def test_staff_page_says_when_the_forecast_was_read(app, client, admin_user, clock, monkeypatch):
    staff = staff_on(app.test_client(), admin_user)

    def page():
        return staff.get('/admin/crew-map').get_data(as_text=True).replace('&#39;', "'")
    settings = 'Set WEATHER_FEED=off to stop the reading, and WEATHER_WORDS=staff to show the forecast sentences to staff only.'
    assert conditions.board() == {'read_at': None, 'tried_at': None, 'failed': False}
    assert "The map's forecast has not been read yet.\n " + settings in page().replace('\r', '')
    outside(monkeypatch, Reply(REPLY, 429))
    assert conditions.refresh() is False                             # 09:30 in Bansko is 07:30 UTC
    assert conditions.board() == {'read_at': None, 'tried_at': datetime(2026, 12, 24, 7, 30), 'failed': True}
    assert "The map's forecast has not been read yet: the last try, 24 Dec, 07:30 UTC, did not work." in page()
    clock(bansko(24, 9, 45))
    outside(monkeypatch, Reply(REPLY))
    assert conditions.refresh() is True
    assert conditions.board() == {'read_at': datetime(2026, 12, 24, 7, 45), 'tried_at': datetime(2026, 12, 24, 7, 45), 'failed': False}
    assert "The map's forecast was last read 24 Dec, 07:45 UTC." in page() and settings in page()
    clock(bansko(24, 10, 30))
    outside(monkeypatch, requests.Timeout())
    assert conditions.refresh() is False
    assert conditions.board() == {'read_at': datetime(2026, 12, 24, 7, 45), 'tried_at': datetime(2026, 12, 24, 8, 30), 'failed': True}
    assert "The map's forecast was last read 24 Dec, 07:45 UTC, and the last try since did not work, so the map still shows that one." in page()


def test_put_back_only_from_hidden_or_pulled(app, clock, monkeypatch):
    kev, mila, zoe, ana = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe', 'Ana')
    say(kev, snow='icy')                                             # 1: three flags hide it, staff put it back
    for phone in (mila, zoe, ana):
        do(phone, 'flag', 1)
    assert statuses() == ['hidden'] and conditions.staff_set(1, 'live') is True
    assert statuses() == ['live'] and {flag[3] for flag in flags()} == {'kept'} and len(box(mila)['said']) == 1
    assert conditions.staff_set(1, 'pulled') is True and statuses() == ['pulled'] and box(mila)['said'] == []
    assert conditions.staff_set(1, 'live') is True and statuses() == ['live']                    # pulled, and back
    assert conditions.staff_set(1, 'live') is True and statuses() == ['live']                    # keeping one that is up leaves it up
    say(kev, 'mid', snow='icy')                                      # 2: its rider took it down
    do(kev, 'off', 2)
    say(kev, 'low', snow='icy'); say(kev, 'low', snow='powder')      # 3: replaced by 4
    say(zoe, snow='slush')                                           # 5: its rider is banned
    crew.ban(who('Zoe'))
    for report, status in ((2, 'off'), (3, 'off'), (5, 'banned')):
        assert conditions.staff_set(report, 'live') is False and db.session.get(SnowReport, report).status == status, report
    assert conditions.staff_set(2, 'pulled') is False and conditions.staff_set(3, 'pulled') is False                 # nor is there anything left to pull
    for wrong in (None, '1', True, 1.0, 99):
        assert conditions.staff_set(wrong, 'live') is False and conditions.staff_set(wrong, 'pulled') is False, wrong
    for status in ('hidden', 'off', 'banned', '', None):
        assert conditions.staff_set(1, status) is False, status
    assert statuses() == ['live', 'off', 'off', 'live', 'banned']
    assert conditions.staff_set(4, 'pulled') is True
    clock(bansko(25, 0, 0))                                          # after midnight nothing comes back
    assert conditions.staff_set(4, 'live') is False and conditions.staff_set(1, 'live') is False
    assert statuses() == ['live', 'off', 'off', 'pulled', 'banned']
    clock(bansko(24, 23, 59))
    assert conditions.staff_set(4, 'live') is True


def test_flags_on_expired_reports_are_swept(app, clock, monkeypatch):
    kev, mila, zoe = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe')
    say(kev, snow='icy')
    do(mila, 'flag', 1); do(zoe, 'flag', 1)
    make(kev)
    mila.post('/map/meetups/report', json={'meetup': 1})             # a flag on something else is left alone
    for at in (FIXED, bansko(24, 23, 59)):                           # today's wait for staff
        clock(at)
        conditions.sweep()
        assert [flag[3] for flag in flags()] == ['new', 'new', 'new'], at
    clock(bansko(25, 0, 0))
    say(kev, snow='powder')
    do(mila, 'flag', 2)                                              # a new day's report, flagged
    assert [(waiting['kind'], waiting['target'].id) for waiting in tricks.waiting_reports()] == [('snow', 1), ('meetup', 1), ('snow', 2)]
    conditions.sweep()
    assert flags() == [('snow', 1, 'Mila', 'kept'), ('snow', 1, 'Zoe', 'kept'), ('meetup', 1, 'Mila', 'new'), ('snow', 2, 'Mila', 'new')]
    assert [(waiting['kind'], waiting['target'].id) for waiting in tricks.waiting_reports()] == [('meetup', 1), ('snow', 2)]
    assert statuses() == ['live', 'live']                            # the report itself is left as it was


def test_ban_hides_and_unban_restores(app, client, clock, monkeypatch):
    kev, mila = riders(app, monkeypatch, 'Kev', 'Mila')
    say(kev, snow='icy'); say(kev, snow='powder'); say(kev, 'mid', snow='groomed')
    clock(bansko(24, 9, 20))
    say(mila, 'low', snow='slush')
    clock(FIXED)
    do(mila, 'same', 2)
    assert statuses() == ['off', 'live', 'live', 'live'] and box(client)['chip']['text'] == 'Groomed mid mountain'
    assert do(kev, 'flag', 4).status_code == 200 and box(client)['chip']['text'] == 'Groomed mid mountain'
    crew.ban(who('Kev'))                                             # the flag Kev left open is closed with the ban: Mila's word is back on the chip below
    assert statuses() == ['off', 'banned', 'banned', 'live'] and MemberReport.query.filter_by(kind='snow', status='new').count() == 0
    db.session.get(SnowReport, 2).status = 'hidden'                  # one of theirs that flags had hidden: "Keep it" cannot put it back while they are banned
    db.session.commit()
    assert conditions.staff_set(2, 'live') is False and statuses() == ['off', 'hidden', 'banned', 'live']
    db.session.get(SnowReport, 2).status = 'banned'
    db.session.commit()
    for phone in (mila, client, kev):
        assert [row['place'] for row in box(phone)['said']] == ['low'] and box(phone)['chip']['text'] == 'Slush lower down'
    for answer in (say(kev, snow='icy'), do(kev, 'off', 2), do(kev, 'flag', 4)):                 # their phone is a visitor's now
        assert answer.status_code == 403
    assert box(kev)['said'][0]['who'] == 'A rider' and do(mila, 'same', 2).status_code == 404 and do(mila, 'flag', 3).status_code == 404
    crew.ban(who('Kev'), False)
    assert statuses() == ['off', 'live', 'live', 'live'] and SnowBack.query.count() == 1        # back, but not the one they had replaced
    assert [(row['place'], row['who']) for row in box(kev)['said']] == [('mid', 'You'), ('top', 'You and 1 more'), ('low', 'Mila')]


def test_clip_and_meetup_flags_still_work(app, clock, monkeypatch):
    kev, mila, zoe, ana = riders(app, monkeypatch, 'Kev', 'Mila', 'Zoe', 'Ana')
    assert kev.post('/map/tricks/claim', json={**PLATO, 'video': CLIP, 'trick': 'Method'}).status_code == 200
    assert make(kev).status_code == 200 and say(kev, snow='icy').status_code == 200            # a clip, a meetup and a snow report, each of them number 1
    assert tricks.FLAGGED == {'clip': SpotClip, 'meetup': Meetup, 'snow': SnowReport}
    for answer in (kev.post('/map/tricks/report', json={'clip': 1}), kev.post('/map/meetups/report', json={'meetup': 1}), do(kev, 'flag', 1)):
        assert answer.status_code == 404                             # not your own, whatever it is
    for phone in (mila, zoe):
        assert phone.post('/map/tricks/report', json={'clip': 1, 'why': 'not a trick'}).status_code == 200
        assert phone.post('/map/meetups/report', json={'meetup': 1}).status_code == 200
        assert do(phone, 'flag', 1).status_code == 200
    assert sorted(flag[:2] for flag in flags()) == [('clip', 1)] * 2 + [('meetup', 1)] * 2 + [('snow', 1)] * 2
    assert (db.session.get(SpotClip, 1).hidden, db.session.get(Meetup, 1).status, statuses()) == (None, 'live', ['live'])
    for answer in (ana.post('/map/tricks/report', json={'clip': 1}), ana.post('/map/meetups/report', json={'meetup': 1}), do(ana, 'flag', 1)):
        assert answer.status_code == 200
    assert (db.session.get(SpotClip, 1).hidden, db.session.get(Meetup, 1).status, statuses()) == ('reports', 'hidden', ['hidden'])   # three flags hide each
    assert [(waiting['kind'], type(waiting['target']), len(waiting['reports'])) for waiting in tricks.waiting_reports()] == [
        ('clip', SpotClip, 3), ('meetup', Meetup, 3), ('snow', SnowReport, 3)]
    assert tricks.report(who('Ana'), 'run', 1) is False and tricks.report(who('Ana'), 'snow', 99) is False and tricks.report(who('Ana'), 'snow', None) is False
    db.session.add(MemberReport(kind='other', target_id=1, rider_id=who('Ana').id))               # a kind nobody knows is passed over, not guessed at
    db.session.commit()
    assert len(tricks.waiting_reports()) == 3


# ---- page ----
def test_conditions_json_shape_for_visitor(client):
    answer = client.get('/map/conditions.json')
    seen = answer.get_json()
    assert answer.status_code == 200 and answer.headers['Cache-Control'] == 'no-store'
    assert set(seen) == TOP_KEYS
    assert len(seen['date']) == 10 and type(seen['now']) is int and len(seen['clock']) == 5
    assert type(seen['open']) is bool and type(seen['tomorrow']) is bool
    chip = seen['chip']
    assert set(chip) == {'text', 'said', 'at', 'when', 'until'} and type(chip['said']) is bool
    assert isinstance(chip['text'], str) and isinstance(chip['when'], str)
    if chip['said']:
        assert type(chip['at']) is int and type(chip['until']) is int and chip['when']
    else:
        assert chip['at'] is None and chip['until'] is None and chip['when'] == ''
    assert isinstance(seen['calm'], str) and isinstance(seen['shut'], str) and seen['line']
    assert len(seen['hints']) <= 3 and all(isinstance(hint, str) for hint in seen['hints'])
    assert len(seen['days']) <= 4
    for day in seen['days']:
        assert set(day) == {'name', 'sum', 'rows'} and len(day['rows']) == 3
        assert all(set(row) == {'label', 'temp', 'words'} for row in day['rows'])
        assert [row['label'].split(' · ')[0] for row in day['rows']] == ['Up top', 'Mid mountain', 'Town']
    assert seen['read'] is None or (set(seen['read']) == {'at'} and type(seen['read']['at']) is int)
    for row in seen['said']:
        assert set(row) == SAID_KEYS
        assert type(row['id']) is int and type(row['at']) is int and type(row['stale']) is int and type(row['more']) is int
        assert type(row['crew']) is bool and type(row['mine']) is bool and type(row['backed']) is bool
        assert row['place'] in ('base', 'low', 'mid', 'top') and row['clock'].startswith('at ')


def test_snow_link_gets_no_sign_in_box(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    html = client.get('/map?snow').get_data(as_text=True)
    assert 'id="home-signin"' not in html and 'experience/js/signin.js' not in html and 'css/signin-box.css' not in html
    assert 'id="home-signin"' in client.get('/map').get_data(as_text=True)   # the plain map link still gets it


def test_small_phone_rules_measured_in_j3(app):
    """Three things the small-phone measuring (run folder tools/small.sh) found, which no page test would see break."""
    css = Path(app.static_folder, 'css/mountain-map.css').read_text(encoding='ascii')          # and so the file is still pure ASCII
    module = Path(app.static_folder, 'js/mountain-snow.js').read_text(encoding='utf-8')
    short = '(max-width:900px) and (max-height:672px)'
    # the status line is cut to three lines up to 672 px tall (two up to 604), and the ask goes first wherever it is cut: one rule, two files
    assert f'@media{short}{{.map-where:not(:has(.map-pick-go)){{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;' in css
    assert '@media(max-width:900px) and (max-height:604px){.map-where:not(:has(.map-pick-go)){-webkit-line-clamp:2}}' in css and f"matchMedia('{short}')" in module
    # the chip may shrink (or it runs out of the map at 320 px wide), and is tighter at 360 so 34 characters show whole
    assert '.map-says .map-snow-chip{display:flex;align-items:center;justify-self:start;min-width:0;max-width:100%;' in css
    assert '@media(max-width:380px){.map-says .map-snow-chip{padding-left:30px;padding-right:12px;font-size:.86rem}' in css


def config_of(html):
    """What the map page hands its scripts."""
    return json.loads(re.search(r'<script type="application/json" id="mountain-map-data"[^>]*>(.*?)</script>', html, re.S).group(1))


def chip_of(html):
    """The chip as the page was sent: (its opening tag, its two spans)."""
    found = re.search(r'(<button[^>]*id="map-snow-open"[^>]*>)<span>(.*?)</span><span>(.*?)</span></button>', html, re.S)
    return found.group(1), (found.group(2), found.group(3))


def test_map_carries_conditions_config_chip_and_box(app, client, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    monkeypatch.delenv('WEATHER_WORDS', raising=False)
    reads = []
    monkeypatch.setattr(conditions, 'refresh_if_old', lambda: reads.append(1))
    keep(still())
    html = client.get('/map').get_data(as_text=True)
    snow = config_of(html)['conditions']
    assert set(snow) == {'js', 'url', 'do', 'form', 'words', 'now'} and reads == []              # the page itself never sets off a forecast read
    assert re.fullmatch(r'/static/js/mountain-snow\.js\?v=map-\d+', snow['js'])
    # the chip is dead until the map's script, the 3D library it imports and this file are all in: the page asks for all three at once
    assert f'<link rel="modulepreload" href="{snow["js"]}">' in html and '<link rel="modulepreload" href="/static/vendor/three.module.min.js">' in html
    assert "from '../vendor/three.module.min.js'" in Path(app.static_folder, 'js/mountain-map.js').read_text(encoding='utf-8')
    assert (snow['url'], snow['do']) == ('/map/conditions.json', '/map/conditions/WHAT')
    assert snow['form'] == conditions.FORM and snow['words'] == conditions.WORDS
    assert snow['now'] == box(client) and reads == [1] and set(snow['now']) == TOP_KEYS         # the same thing the address gives, and that does read
    assert snow['now']['line'] == 'Clear up top, −8°.' and len(snow['now']['days']) == 4 and snow['now']['read'] == {'at': epoch(FIXED)}
    tag, spans = chip_of(html)
    assert spans == ('Clear up top, −8°', '') and 'class="map-snow-chip"' in tag and ' hidden' not in tag
    assert 'aria-controls="map-snow"' in tag and 'aria-expanded="false"' in tag and '<div id="map-snow" class="map-crew" hidden></div>' in html
    say(kev, snow='icy', note='Plato is scraped')
    clock(bansko(24, 9, 50))
    assert reads == [1]                                              # nor does a post
    for phone, name, note in ((client, 'A rider', ''), (kev, 'You', 'Plato is scraped')):
        page = phone.get('/map')
        tag, spans = chip_of(page.get_data(as_text=True))
        assert spans == ('Icy up top', ' · 20 min ago') and 'class="map-snow-chip is-said"' in tag and ' hidden' not in tag    # a rider's word, with its age
        now = config_of(page.get_data(as_text=True))['conditions']['now']
        assert now == box(phone) and [(row['who'], row['note']) for row in now['said']] == [(name, note)]
    assert 'no-store' in kev.get('/map').headers['Cache-Control'] and reads == [1, 1, 1]         # a member's page is never kept by a shared cache


def test_visitor_page_still_lacks_staff_words(app, client, admin_user, sample_user, clock, monkeypatch):
    boss, kev = riders(app, monkeypatch, 'Boss', 'Kev')
    keep(still())
    say(staff_on(boss, admin_user), snow='groomed', note='Shiligarnik is good')
    say(kev, 'mid', snow='icy', note='Hard by the fence')

    def names(value):
        """Every key in what the page is handed, however deep."""
        if isinstance(value, dict):
            for name, inner in value.items():
                yield name
                yield from names(inner)
        elif isinstance(value, list):
            for inner in value:
                yield from names(inner)
    for phone in (client, staff_on(app.test_client(), sample_user), kev):                        # a stranger, a site account that is not an admin, a member
        for path in ('/map', '/map?snow', '/map?pick=1'):
            html = phone.get(path).get_data(as_text=True)
            for part in ADDING_PARTS:
                assert part not in html, (path, part)
            snow = config_of(html)['conditions']
            assert not {'clips', 'claim', 'pick'} & set(names(snow)) and len(snow['now']['said']) == 2 and 'id="map-snow-open"' in html, path
    html = staff_on(app.test_client(), admin_user).get('/map?pick=1').get_data(as_text=True)     # staff still get theirs, and the conditions beside them
    assert '"clips"' in html and '"claim"' in html and 'id="map-snow-open"' in html and len(config_of(html)['conditions']['now']['said']) == 2


def test_now_survives_a_broken_body(app, client, clock, monkeypatch):
    kev, = riders(app, monkeypatch, 'Kev')
    monkeypatch.delenv('WEATHER_WORDS', raising=False)
    good = still()
    keep(good)
    say(kev, snow='icy', note='Plato is scraped')
    whole = box(client)
    assert (whole['line'], whole['read'], len(whole['days'])) == ('Clear up top, −8°.', {'at': epoch(FIXED)}, 4)
    hours = len(good['time'])
    broken = ['', 'not json', '{', '[]', 'null', '7', '"forecast"', {'v': 1}, {**good, 'v': 2}, {**good, 'time': []}, {**good, 'pts': []},
              {**good, 'pts': [{name: [] for name in SIX}] * 3}, {'v': 1, 'off': 7200, 'time': [], 'pts': [{name: [] for name in SIX}] * 3},
              {**good, 'off': 10 ** 20}, {**good, 'off': 'two hours'}, {**good, 'time': 'today'}, {name: good[name] for name in ('v', 'off', 'time')},
              {**good, 'pts': [{name: ['x'] * hours for name in SIX}] * 3}, {**good, 'pts': [{name: [None] * hours for name in SIX}] * 3},
              {**good, 'pts': [{**pt, 'gust': [{}] * hours} for pt in good['pts']]}, {**good, 'pts': [{**pt, 't': ['cold'] * hours} for pt in good['pts']]}]
    for body in broken:
        keep(body)
        for phone, name in ((client, 'A rider'), (kev, 'You')):
            page = phone.get('/map')
            seen = box(phone)
            assert page.status_code == 200 and config_of(page.get_data(as_text=True))['conditions']['now'] == seen, body
            assert (seen['line'], seen['hints'], seen['days'], seen['read'], seen['calm'], seen['shut']) == ('Icy up top.', [], [], None, '', ''), body
            assert [(row['who'], row['words']) for row in seen['said']] == [(name, 'Icy.')] and seen['chip']['text'] == 'Icy up top', body   # the reports still show
    closed = lift_read(conditions.GONDOLA)                           # and the lifts still speak over a forecast that cannot be read
    assert (box(client)['line'], box(client)['chip']['text'], len(box(client)['said'])) == ('The gondola is shut right now.', 'Gondola shut', 1)
    assert conditions.now(closed=closed, at=FIXED)['line'] == 'The gondola is shut right now.'

    def boom(*args, **more):
        raise RuntimeError('a fault in one part')
    keep(good)
    lift_read(['Todorka'])
    whole = box(client)
    assert (whole['shut'], len(whole['days']), len(whole['said'])) == ('The Todorka chair is shut right now.', 4, 1)
    for part, lost in (('live', {'said': [], 'chip': {**NO_CHIP, 'text': 'Clear up top, −8°'}}), ('lifts', {'shut': ''}),
                       ('forecast', {'line': 'Icy up top.', 'calm': '', 'days': [], 'read': None}),
                       ('body', {'line': 'Icy up top.', 'calm': '', 'days': [], 'read': None})):
        with monkeypatch.context() as patch:                         # a fault in one part leaves the other two standing
            patch.setattr(conditions, part, boom)
            assert client.get('/map').status_code == 200 and box(client) == {**whole, **lost}, part
    assert box(client) == whole
