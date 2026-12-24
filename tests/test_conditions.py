"""Conditions on the map: the forecast in words at three heights, and what riders say it is like up there today."""
from app import db

TABLES = {'weather_reads', 'snow_reports', 'snow_backs'}
TOP_KEYS = {'date', 'now', 'clock', 'open', 'tomorrow', 'chip', 'calm', 'line', 'hints', 'shut', 'days', 'read', 'said'}
SAID_KEYS = {'id', 'who', 'crew', 'place', 'where', 'at', 'clock', 'stale', 'words', 'note', 'more', 'mine', 'backed'}


# ---- forecast ----
def test_the_three_tables_exist(app):
    assert TABLES <= set(db.metadata.tables) and TABLES <= set(db.inspect(db.engine).get_table_names())
    assert 'wind_log' not in db.metadata.tables                      # the gust log is not in this build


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
