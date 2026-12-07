"""No payment bypass (GAPS.md G-05): nothing under app/ or config/ holds a
payment stand-in, a bypass, a test card or a flag that marks an order paid
without the provider's verified answer, and a guest order is marked paid in
one place only: checkout_service.verify_payment, called only after the
provider's answer was read back (success page) or its signature checked
(webhook). The test reads the source; it starts nothing.

(my call) "Order" means the guest order, PublicBooking. The old Booking model
in app/models/booking.py has its own paid_at, set only by its own
confirm_payment, whose only callers sit in app/routes/booking.py, a blueprint
the app never registers. The test pins that: if that blueprint is ever
registered, it fails.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNED = [ROOT / 'app', ROOT / 'config']
TEXT_SUFFIXES = {'.py', '.html', '.jinja', '.j2', '.js', '.mjs', '.json', '.txt',
                 '.cfg', '.ini', '.toml', '.yaml', '.yml', '.env', '.md'}

# Words a stand-in, a bypass or a test card would carry.
BANNED = [
    (r'4242[\s-]?4242', 'Stripe test card number'),
    (r'\b4000[\s-]?0000[\s-]?0000', 'Stripe test card number'),
    (r'test[\s_-]?card', 'test card'),
    (r'bypass', 'bypass'),
    (r'skip[\s_-]?(payment|checkout|stripe|verif)', 'skipped payment'),
    (r'(fake|mock|dummy|stub|stand[\s_-]?in|standin|simulat\w*)[\s_-]?'
     r'(stripe|payment|checkout|gateway|provider|order|card)', 'payment stand-in'),
    (r'(stripe|payment|checkout|gateway|provider)[\s_-]?'
     r'(fake|mock|dummy|stub|stand[\s_-]?in|standin|simulat\w*|free|override)', 'payment stand-in'),
    (r'(mark|force|auto)[\s_-]?(as[\s_-]?)?paid', 'flag that marks an order paid'),
    (r'(PAYMENTS?|STRIPE|CHECKOUT)_(DISABLED|OFF|TEST_MODE|FAKE|MOCK|STUB|BYPASS|SKIP|LOCAL)',
     'payment switch'),
    (r'serve_booking_check', 'browser-check stand-in referenced from the app'),
    (r'cs_test_[A-Za-z0-9]', 'hard-coded test checkout id'),
    (r'sk_test_[A-Za-z0-9]', 'hard-coded test key'),
]


def _files():
    for base in SCANNED:
        for path in sorted(base.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix.lower() in TEXT_SUFFIXES:
                yield path


def _rel(path):
    return path.relative_to(ROOT).as_posix()


def _tree(rel):
    return ast.parse((ROOT / rel).read_text(encoding='utf-8-sig'), filename=rel)


def _enclosing(tree):
    """Map every node to the dotted name of the class/function holding it."""
    owner = {}

    def walk(node, name):
        for child in ast.iter_child_nodes(node):
            here = name
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                here = f'{name}.{child.name}' if name else child.name
            owner[child] = here
            walk(child, here)
    walk(tree, '')
    return owner


def _python_files():
    return [p for p in _files() if p.suffix == '.py']


def test_scan_reads_the_app_and_config():
    rels = {_rel(p) for p in _files()}
    assert 'app/services/checkout_service.py' in rels
    assert 'app/routes/payment.py' in rels
    assert 'config/config.py' in rels
    assert any(r.startswith('app/templates/') for r in rels)
    assert len(rels) > 40


def test_no_stand_in_bypass_or_test_card_in_app_or_config():
    found = []
    for path in _files():
        text = path.read_text(encoding='utf-8', errors='replace')
        for number, line in enumerate(text.splitlines(), 1):
            for pattern, what in BANNED:
                if re.search(pattern, line, re.I):
                    found.append(f'{_rel(path)}:{number}: {what}: {line.strip()[:120]}')
    assert not found, 'Payment stand-in, bypass or test card found:\n' + '\n'.join(found)


def _paid_writes():
    """Every place under app/ and config/ that writes paid_at or sets a status to 'paid'."""
    writes = []
    for path in _python_files():
        rel = _rel(path)
        tree = _tree(rel)
        owner = _enclosing(tree)
        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            for target in targets:
                for sub in ast.walk(target):
                    if isinstance(sub, ast.Attribute) and sub.attr == 'paid_at':
                        writes.append((rel, owner.get(node, ''), 'paid_at'))
                    if (isinstance(sub, ast.Attribute) and sub.attr == 'status'
                            and isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                            and node.value.value == 'paid'):
                        writes.append((rel, owner.get(node, ''), "status='paid'"))
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == 'paid_at':
                        writes.append((rel, owner.get(node, ''), 'paid_at='))
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, 'id', '')
                if name == 'setattr' and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) \
                        and node.args[1].value in ('paid_at', 'status'):
                    writes.append((rel, owner.get(node, ''), f'setattr {node.args[1].value}'))
                if name == 'update' and any(
                        isinstance(k, ast.Constant) and k.value == 'paid_at'
                        for a in node.args if isinstance(a, ast.Dict) for k in a.keys):
                    writes.append((rel, owner.get(node, ''), 'update paid_at'))
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and key.value == 'paid_at' and not (
                            isinstance(value, ast.IfExp) or isinstance(value, ast.Attribute)):
                        writes.append((rel, owner.get(node, ''), "{'paid_at': ...}"))
    return writes


def test_a_guest_order_is_marked_paid_in_one_place_only():
    writes = _paid_writes()
    legacy = [w for w in writes if w[0] == 'app/models/booking.py' and w[1] == 'Booking.confirm_payment']
    orders = [w for w in writes if w not in legacy]
    assert orders == [
        ('app/services/checkout_service.py', 'verify_payment', 'paid_at'),
        ('app/services/checkout_service.py', 'verify_payment', "status='paid'"),
    ], f'An order is marked paid outside verify_payment: {orders}'
    # PublicBooking's own column must not default to a paid time.
    model = (ROOT / 'app/models/public_booking.py').read_text(encoding='utf-8')
    paid_col = re.search(r'paid_at\s*=\s*db\.Column\((.*)\)', model).group(1)
    assert 'default' not in paid_col and 'server_default' not in paid_col


def test_verify_payment_checks_the_providers_answer_before_marking_paid():
    tree = _tree('app/services/checkout_service.py')
    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'verify_payment')
    source = ast.get_source_segment((ROOT / 'app/services/checkout_service.py').read_text(encoding='utf-8'), func)
    for check in ("payload.get('payment_status') != 'paid'", "payload.get('amount_total') != order.amount_cents",
                  "payload.get('currency') != order.currency", "str(payload.get('client_reference_id')) != str(order.id)",
                  "raise ValueError('Payment does not match this order')"):
        assert check in source, check
    assert source.index("raise ValueError('Payment does not match this order')") < source.index('order.paid_at = ')


def test_verify_payment_is_fed_only_by_the_provider():
    callers = []
    for path in _python_files():
        rel = _rel(path)
        tree = _tree(rel)
        owner = _enclosing(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 'verify_payment':
                callers.append((rel, owner.get(node, ''), ast.unparse(node.args[0]) if node.args else ''))
    assert sorted(callers) == [
        ('app/routes/payment.py', 'success', '_stripe().retrieve(session_id)'),
        ('app/routes/payment.py', 'webhook', 'payload'),
    ], callers
    source = (ROOT / 'app/routes/payment.py').read_text(encoding='utf-8-sig')
    webhook = source[source.index('def webhook():'):source.index('def waiver(')]
    assert 'stripe.Webhook.construct_event(' in webhook
    assert webhook.index('construct_event(') < webhook.index('verify_payment(')
    assert "payload = event['data']['object']" in webhook
    # The provider client is only the real one, only with a real key shape.
    stripe_fn = source[source.index('def _stripe():'):source.index('def _order(')]
    assert "key.startswith(('sk_test_', 'sk_live_'))" in stripe_fn
    assert 'return stripe.checkout.Session' in stripe_fn


def test_the_old_booking_blueprint_with_its_own_paid_mark_is_not_registered():
    init = (ROOT / 'app/__init__.py').read_text(encoding='utf-8-sig')
    assert 'register_blueprint(booking_bp' not in init
    assert 'app.routes.booking' not in init
    callers = [(r, o) for r, o, _ in _confirm_payment_callers()]
    assert set(r for r, _ in callers) <= {'app/routes/booking.py'}, callers


def _confirm_payment_callers():
    out = []
    for path in _python_files():
        rel = _rel(path)
        tree = _tree(rel)
        owner = _enclosing(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr == 'confirm_payment' and rel != 'app/services/payment_service.py':
                out.append((rel, owner.get(node, ''), ast.unparse(node)))
    return out


def test_the_app_registers_no_route_that_writes_an_order_paid(app):
    """Load the real app: no URL rule belongs to the old booking blueprint."""
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert not any(e.startswith('booking.') for e in endpoints), sorted(e for e in endpoints if e.startswith('booking.'))
    assert 'payment.success' in endpoints and 'payment.webhook' in endpoints
