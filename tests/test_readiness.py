"""The readiness page and production start-up (GAPS.md G-11).

`-k page` runs the staff page tests (B24); `-k config` runs the start-up and
service-readiness command tests (B25).
"""
import re
import shutil
from pathlib import Path

from app import create_app, db
from app.models.package import Package
from app.models.user import User

LINES = [
    'Bookings are kept',
    'Payment key present',
    'Payment webhook secret present',
    'Email sender set',
    'A staff account exists',
    'At least one package published with a price',
    'Waiver and booking terms legally checked',
    'The site address is the main address',
]

SECRET_KEY_VALUE = 'sk_live_' + 'A1b2C3d4E5f6G7h8'
WEBHOOK_VALUE = 'whsec_' + 'Z9y8X7w6V5u4'
MAIL_USER_VALUE = 'bookings-sender@example.test'
MAIL_PASSWORD_VALUE = 'mail-pass-' + 'Q1w2E3r4'
APP_SECRET_VALUE = 'flask-secret-' + 'P0o9I8u7'
SITE_VALUE = 'https://momentum-main.example.test'


def _login(client, user):
    from flask import g
    g.pop('_login_user', None)
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True


def _staff(email='staff@example.test', is_admin=True):
    user = User(email=email, name='Staff Person', is_admin=is_admin)
    user.set_password('a-long-password-123')
    db.session.add(user)
    db.session.commit()
    return user


def _rows(html):
    """{label: status} for each row of the readiness table."""
    rows = {}
    for row in re.findall(r'<tr data-check="[a-z_]+">(.*?)</tr>', html, re.S):
        cells = re.findall(r'<td>(.*?)</td>', row, re.S)
        label = re.sub(r'<br>.*', '', cells[0], flags=re.S).strip()
        status = re.sub(r'<[^>]+>', '', cells[1]).strip()
        rows[label] = status
    return rows


def test_readiness_page_refuses_visitors_and_non_staff(client, app):
    anon = client.get('/admin/readiness')
    assert anon.status_code == 302
    assert 'Ready' not in anon.get_data(as_text=True)

    guest = _staff('guest@example.test', is_admin=False)
    _login(client, guest)
    refused = client.get('/admin/readiness')
    assert refused.status_code == 302
    assert '/admin/readiness' not in refused.headers['Location']
    assert 'Not ready' not in refused.get_data(as_text=True)


def test_readiness_page_shows_every_line_not_ready_on_a_bare_setup(client, app):
    # A staff account is needed to see the page, so that one line is Ready.
    staff = _staff()
    app.config.update(STRIPE_SECRET_KEY=None, STRIPE_WEBHOOK_SECRET=None,
                      MAIL_USERNAME=None, MAIL_PASSWORD=None,
                      LEGAL_CHECKED='no', SITE_URL='')
    _login(client, staff)
    response = client.get('/admin/readiness')
    assert response.status_code == 200
    rows = _rows(response.get_data(as_text=True))
    assert list(rows) == LINES
    for label in LINES:
        expected = 'Ready' if label == 'A staff account exists' else 'Not ready'
        assert rows[label] == expected, label
    html = response.get_data(as_text=True)
    assert 'Set STRIPE_SECRET_KEY' in html and 'LEGAL_CHECKED' in html and 'SITE_URL' in html


def test_readiness_page_shows_every_line_ready_and_no_secret():
    # A file outside any temp folder, so bookings count as kept (G-06).
    folder = Path(__file__).resolve().parent / '_readiness_kept_db'
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    try:
        _check_all_ready(folder / 'kept.db')
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _check_all_ready(db_path):
    database_url = f"sqlite:///{db_path.as_posix()}"
    app = create_app('testing', config_overrides={
        'SQLALCHEMY_DATABASE_URI': database_url,
        'SECRET_KEY': APP_SECRET_VALUE,
        'STRIPE_SECRET_KEY': SECRET_KEY_VALUE,
        'STRIPE_WEBHOOK_SECRET': WEBHOOK_VALUE,
        'MAIL_USERNAME': MAIL_USER_VALUE,
        'MAIL_PASSWORD': MAIL_PASSWORD_VALUE,
        'LEGAL_CHECKED': 'yes',
        'SITE_URL': SITE_VALUE,
    })
    with app.app_context():
        db.create_all()
        staff = _staff()
        db.session.add(Package(name='Plateau Session', description='A day of filming',
                               price=220, duration=4, is_active=True))
        db.session.commit()
        client = app.test_client()
        _login(client, staff)
        response = client.get('/admin/readiness')
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        rows = _rows(html)
        assert list(rows) == LINES
        assert all(status == 'Ready' for status in rows.values()), rows
        assert 'Live key' in html
        for secret in (SECRET_KEY_VALUE, 'A1b2C3d4', WEBHOOK_VALUE, 'Z9y8X7w6', MAIL_PASSWORD_VALUE,
                       'Q1w2E3r4', APP_SECRET_VALUE, 'P0o9I8u7', database_url, db_path.name,
                       'sqlite:', 'postgresql:'):
            assert secret not in html, secret
        db.session.remove()
        db.engine.dispose()


def test_readiness_page_tells_a_test_key_from_a_live_key(client, app):
    staff = _staff()
    _login(client, staff)
    app.config['STRIPE_SECRET_KEY'] = 'sk_test_' + 'Abc123Def456'
    html = client.get('/admin/readiness').get_data(as_text=True)
    assert _rows(html)['Payment key present'] == 'Ready'
    assert 'Test key' in html and 'Live key' not in html
    assert 'Abc123Def456' not in html

    app.config['STRIPE_SECRET_KEY'] = 'not-a-stripe-key-' + 'Xyz789'
    html = client.get('/admin/readiness').get_data(as_text=True)
    assert _rows(html)['Payment key present'] == 'Not ready'
    assert 'Xyz789' not in html


def test_readiness_page_main_address_and_legal_check_default_to_no(client, app):
    staff = _staff()
    _login(client, staff)
    for site_url in ('', 'http://momentum-main.example.test', 'https://localhost:5000',
                     'https://momentum-preview.vercel.app'):
        app.config['SITE_URL'] = site_url
        html = client.get('/admin/readiness').get_data(as_text=True)
        assert _rows(html)['The site address is the main address'] == 'Not ready', site_url
    for legal in ('', 'no', 'false', '0'):
        app.config['LEGAL_CHECKED'] = legal
        html = client.get('/admin/readiness').get_data(as_text=True)
        assert _rows(html)['Waiver and booking terms legally checked'] == 'Not ready', legal


def test_readiness_page_is_linked_from_the_admin_menu(client, app):
    staff = _staff()
    _login(client, staff)
    html = client.get('/admin/').get_data(as_text=True)
    assert 'href="/admin/readiness"' in html
    assert '>Readiness</a>' in html


# ---- Production start-up and the service-readiness command (B25, `-k config`) ----

import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL_SETTINGS = ('ANTHROPIC_API_KEY', 'STRIPE_SECRET_KEY', 'STRIPE_PUBLISHABLE_KEY',
                     'STRIPE_WEBHOOK_SECRET', 'MAIL_USERNAME', 'MAIL_PASSWORD', 'MAIL_SERVER',
                     'LEGAL_CHECKED', 'SITE_URL', 'VERCEL')

START_PRODUCTION = (
    "import json\n"
    "from app import create_app\n"
    "app = create_app()\n"
    "print('STARTED ' + json.dumps({'debug': app.debug,"
    " 'has_anthropic_setting': 'ANTHROPIC_API_KEY' in app.config}))\n"
)


def _production_env(folder, **extra):
    env = {k: v for k, v in os.environ.items()
           if k not in OPTIONAL_SETTINGS and k not in ('SECRET_KEY', 'DATABASE_URL', 'FLASK_ENV')}
    env.update(FLASK_ENV='production', PYTHONUTF8='1', PYTHONPATH=str(ROOT))
    env['SECRET_KEY'] = APP_SECRET_VALUE
    env['DATABASE_URL'] = f"sqlite:///{(folder / 'prod.db').as_posix()}"
    env.update(extra)
    return env


def _run_python(code, env):
    return subprocess.run([sys.executable, '-c', code], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=300)


def _prod_folder(name):
    folder = Path(__file__).resolve().parent / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    return folder


def test_config_production_starts_with_only_secret_key_and_database_url():
    folder = _prod_folder('_readiness_prod_min')
    try:
        result = _run_python(START_PRODUCTION, _production_env(folder))
        output = result.stdout + result.stderr
        assert result.returncode == 0, output[-4000:]
        assert 'STARTED ' in result.stdout
        assert '"debug": false' in result.stdout
        assert '"has_anthropic_setting": false' in result.stdout
        assert 'PRODUCTION SECURITY ERROR' not in output
        assert APP_SECRET_VALUE not in output
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_config_production_still_refuses_to_start_without_secret_key_or_database_url():
    folder = _prod_folder('_readiness_prod_missing')
    try:
        for missing in ('SECRET_KEY', 'DATABASE_URL'):
            env = _production_env(folder)
            env.pop(missing)
            result = _run_python(START_PRODUCTION, env)
            output = result.stdout + result.stderr
            assert result.returncode != 0, missing
            assert 'STARTED ' not in result.stdout, missing
            assert f'{missing} is missing or empty' in output, missing
            assert 'ANTHROPIC_API_KEY' not in output, missing
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_config_validation_needs_only_the_two_settings(monkeypatch):
    from config.config import validate_production_secrets
    for name in OPTIONAL_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setenv('SECRET_KEY', APP_SECRET_VALUE)
    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pw@db.example.test/momentum')
    validate_production_secrets()  # raises if anything else were required

    monkeypatch.delenv('SECRET_KEY')
    try:
        validate_production_secrets()
    except ValueError as error:
        assert 'SECRET_KEY is missing or empty' in str(error)
        assert 'ANTHROPIC_API_KEY' not in str(error)
        assert 'MAIL_' not in str(error) and 'STRIPE_' not in str(error)
    else:
        raise AssertionError('production started without SECRET_KEY')


def test_config_anthropic_api_key_is_never_read():
    # No code under app/ or config/ names the setting, so it cannot be read.
    for folder in ('app', 'config'):
        for path in (ROOT / folder).rglob('*.py'):
            text = path.read_text(encoding='utf-8', errors='replace')
            assert 'ANTHROPIC_API_KEY' not in text, path
            assert 'import anthropic' not in text, path
    for name in ('env.example', '.env.example'):
        path = ROOT / name
        if path.exists():
            assert 'ANTHROPIC_API_KEY' not in path.read_text(encoding='utf-8'), name


def test_config_production_ignores_an_anthropic_key_when_one_is_set():
    folder = _prod_folder('_readiness_prod_anthropic')
    try:
        env = _production_env(folder, ANTHROPIC_API_KEY='sk-ant-' + 'Ignored123')
        result = _run_python(START_PRODUCTION, env)
        assert result.returncode == 0, (result.stdout + result.stderr)[-4000:]
        assert '"has_anthropic_setting": false' in result.stdout
        assert 'Ignored123' not in result.stdout + result.stderr
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_config_no_ai_helper_is_left_to_call_out(app):
    # The AI helpers were removed in the October clean-up (GAPS.md G-12).
    assert not (ROOT / 'app' / 'services' / 'ai_service.py').exists()


def _command_rows(output):
    rows = {}
    for raw in output.splitlines():
        match = re.match(r'^(Ready|Not ready)\s*\| (.+)$', raw)
        if match:
            rows[match.group(2).strip()] = match.group(1)
    return rows


def test_config_service_readiness_prints_the_same_facts_as_the_page(client, app, runner):
    staff = _staff()
    app.config.update(STRIPE_SECRET_KEY='sk_test_' + 'Cmd123Key456', STRIPE_WEBHOOK_SECRET=None,
                      MAIL_USERNAME=MAIL_USER_VALUE, MAIL_PASSWORD=MAIL_PASSWORD_VALUE,
                      LEGAL_CHECKED='no', SITE_URL=SITE_VALUE, SECRET_KEY=APP_SECRET_VALUE)
    _login(client, staff)
    page_rows = _rows(client.get('/admin/readiness').get_data(as_text=True))

    result = runner.invoke(args=['service-readiness'])
    assert result.exit_code == 0, result.output
    command_rows = _command_rows(result.output)
    assert list(command_rows) == LINES
    assert command_rows == page_rows
    assert command_rows['Payment key present'] == 'Ready'
    assert command_rows['Email sender set'] == 'Ready'
    assert command_rows['Payment webhook secret present'] == 'Not ready'
    assert 'Test key' in result.output
    assert 'STRIPE_WEBHOOK_SECRET' in result.output  # the setting is named, never its value
    ready = sum(status == 'Ready' for status in command_rows.values())
    assert f'{ready} of 8 ready' in result.output
    for secret in ('Cmd123Key456', MAIL_PASSWORD_VALUE, 'Q1w2E3r4', APP_SECRET_VALUE, 'P0o9I8u7',
                   'sqlite:', 'postgresql:', ':memory:'):
        assert secret not in result.output, secret


def test_config_service_readiness_runs_in_production_with_only_two_settings():
    folder = _prod_folder('_readiness_prod_cmd')
    try:
        env = _production_env(folder)
        result = subprocess.run([sys.executable, '-m', 'flask', '--app', 'wsgi:app', 'service-readiness'],
                                cwd=str(ROOT), env=env, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=300)
        assert result.returncode == 0, (result.stdout + result.stderr)[-4000:]
        rows = _command_rows(result.stdout)
        assert list(rows) == LINES
        assert rows['Payment key present'] == 'Not ready'
        assert rows['Email sender set'] == 'Not ready'
        assert rows['Waiver and booking terms legally checked'] == 'Not ready'
        assert rows['The site address is the main address'] == 'Not ready'
        for secret in (APP_SECRET_VALUE, 'P0o9I8u7', 'prod.db', 'sqlite:'):
            assert secret not in result.stdout, secret
    finally:
        shutil.rmtree(folder, ignore_errors=True)
