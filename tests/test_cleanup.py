"""The October clean-up (GAPS.md G-12, B28).

The retired booking route, its templates, the AI and social services, the
admin social page, the Claude, Retell and Ayrshare settings and the packages
nothing imports are gone. The database models stay, including Booking.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RETIRED_PATHS = (
    'app/routes/booking.py',
    'app/templates/booking',
    'app/services/ai_service.py',
    'app/services/social_service.py',
    'app/templates/admin/social.html',
    'app/templates/emails/booking_confirmation.html',
)

# Every place the running app is built from (G-12) plus the scripts.
CODE_ROOTS = ('app', 'config', 'api', 'scripts')
CODE_FILES = ('wsgi.py', 'app.py')

RETIRED_MODULES = ('app.routes.booking', 'app.services.ai_service', 'app.services.social_service',
                   'ai_service', 'social_service')
RETIRED_NAMES = ('booking_bp', 'AIService', 'SocialMediaService', 'social_media')
RETIRED_PACKAGES = ('anthropic', 'retell', 'apscheduler')
RETIRED_SETTING = re.compile(r'\b(ANTHROPIC|CLAUDE|RETELL|AYRSHARE|SOCIAL_MEDIA)_[A-Z_]+\b')

# Pins this clean-up must not raise (G-12: the major bumps are parked).
KEPT_PINS = ('gunicorn==21.2.0', 'Flask-CORS==4.0.2', 'Pillow==10.3.0', 'pytest==7.4.3',
             'Flask==3.1.3', 'stripe==14.0.1', 'SQLAlchemy==2.0.44')


def _python_files():
    files = [ROOT / name for name in CODE_FILES if (ROOT / name).exists()]
    for folder in CODE_ROOTS:
        base = ROOT / folder
        if base.exists():
            files += [p for p in base.rglob('*.py') if '__pycache__' not in p.parts]
    return files


def _templates():
    return [p for p in (ROOT / 'app' / 'templates').rglob('*') if p.is_file()]


def _rel(path):
    return path.relative_to(ROOT).as_posix()


def _imports(path):
    tree = ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ''
            found.append(module)
            found += [f'{module}.{alias.name}' if module else alias.name for alias in node.names]
    return found


def test_cleanup_retired_files_are_gone():
    left = [p for p in RETIRED_PATHS if (ROOT / p).exists()]
    assert left == [], left


def test_cleanup_nothing_imports_a_retired_module_or_name():
    hits = []
    for path in _python_files():
        for name in _imports(path):
            parts = name.split('.')
            if any(name == m or name.endswith('.' + m) or name.startswith(m + '.') for m in RETIRED_MODULES) \
                    or parts[-1] in RETIRED_NAMES:
                hits.append((_rel(path), name))
    assert hits == [], hits


def test_cleanup_no_code_or_template_points_at_the_retired_route_or_page():
    pattern = re.compile(r"""url_for\(\s*['"](booking\.|admin\.social_media)|['"]/admin/social['"]|admin/social\.html|booking/(index|new|view|payment)\.html""")
    hits = []
    for path in _python_files() + _templates():
        text = path.read_text(encoding='utf-8-sig', errors='replace')
        for number, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                hits.append(f'{_rel(path)}:{number}')
    assert hits == [], hits


def test_cleanup_no_retired_setting_is_named_in_code_or_examples():
    hits = []
    files = _python_files() + [ROOT / 'env.example', ROOT / '.env.example']
    for path in files:
        if not path.exists() or _rel(path).startswith('scripts/'):
            continue
        for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if RETIRED_SETTING.search(line) and 'GAPS.md' not in line:
                hits.append(f'{_rel(path)}:{number}: {line.strip()}')
    assert hits == [], hits


def test_cleanup_the_loaded_config_has_no_retired_setting(app):
    left = sorted(k for k in app.config if RETIRED_SETTING.fullmatch(k))
    assert left == [], left


def test_cleanup_requirements_list_no_package_nothing_imports():
    lines = [line.split('#', 1)[0].strip() for line in
             (ROOT / 'requirements.txt').read_text(encoding='utf-8-sig').splitlines()]
    names = {re.split(r'[=<>~!\[ ]', line, 1)[0].lower() for line in lines if line}
    assert not names & {'anthropic', 'retell-sdk', 'apscheduler'}, names
    importing = []
    for path in _python_files():
        for name in _imports(path):
            if name.split('.')[0].lower() in RETIRED_PACKAGES:
                importing.append((_rel(path), name))
    assert importing == [], importing


def test_cleanup_raises_no_version():
    text = (ROOT / 'requirements.txt').read_text(encoding='utf-8-sig')
    pins = {line.split('#', 1)[0].strip() for line in text.splitlines()}
    missing = [pin for pin in KEPT_PINS if pin not in pins]
    assert missing == [], missing


def test_cleanup_the_app_has_no_retired_route(app):
    rules = list(app.url_map.iter_rules())
    endpoints = {rule.endpoint for rule in rules}
    assert not any(e.startswith('booking.') for e in endpoints), sorted(endpoints)
    assert 'admin.social_media' not in endpoints
    assert not any(rule.rule.startswith('/admin/social') for rule in rules)


def test_cleanup_admin_menu_has_no_integrations_link_and_the_page_is_gone(client, admin_user):
    from flask import g
    g.pop('_login_user', None)
    with client.session_transaction() as session:
        session['_user_id'] = str(admin_user.id)
        session['_fresh'] = True
    html = client.get('/admin/').get_data(as_text=True)
    assert '>Integrations</a>' not in html
    assert '/admin/social' not in html
    assert client.get('/admin/social').status_code == 404


def test_cleanup_database_models_stay(app):
    from app import db
    from app.models.booking import Booking
    assert Booking.__tablename__ in db.metadata.tables
