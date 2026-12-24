"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today."""
import copy
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
import requests

from app import db
from app.models.conditions import WeatherRead
from app.services import conditions
from app.services.meetups import BANSKO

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
