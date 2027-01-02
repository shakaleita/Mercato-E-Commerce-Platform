"""v0.6 regression tests: throttling, session lifecycle, API boundaries and SPA serving.

Uses an isolated database so the suite never shares state with other test modules.
"""
import os, sys, tempfile
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
temp = tempfile.mkdtemp(prefix='portfolio-hardening-')
os.environ['APP_DB'] = str(Path(temp) / 'hardening.db')
os.environ['OWNER_SETUP_TOKEN'] = 'hardening-only-setup-token-1234567890'
if 'main' in sys.modules:
    del sys.modules['main']
from main import app, mount_spa
from security import install_auth

client = TestClient(app)
OWNER = {'username': 'hardowner', 'password': 'DemoPassword123!'}
assert client.post('/api/auth/register',
                   json={**OWNER, 'setup_token': os.environ['OWNER_SETUP_TOKEN']}).status_code == 201
assert client.post('/api/auth/login', json=OWNER).status_code == 200


def test_order_history_limit_boundaries():
    assert client.get('/api/orders', params={'limit': 0}).status_code == 422
    assert client.get('/api/orders', params={'limit': 201}).status_code == 422
    assert client.get('/api/orders', params={'limit': 200}).status_code == 200


def test_missing_product_and_order_paths_return_404():
    assert client.post('/api/checkout', json={'product_id': 999999, 'quantity': 1}).status_code == 404
    assert client.post('/api/products/999999/restock', json={'quantity': 1}).status_code == 404
    assert client.post('/api/orders/999999/cancel').status_code == 404


def test_single_checkout_idempotency_key_conflict():
    a = client.post('/api/items', json={'name': 'Conflict A', 'price': '1.00', 'stock': 5}).json()
    b = client.post('/api/items', json={'name': 'Conflict B', 'price': '2.00', 'stock': 5}).json()
    key = 'conflict-key-single-checkout-0001'
    first = client.post('/api/checkout',
                        json={'product_id': a['id'], 'quantity': 1, 'idempotency_key': key})
    assert first.status_code == 200
    replay = client.post('/api/checkout',
                         json={'product_id': a['id'], 'quantity': 1, 'idempotency_key': key})
    assert replay.status_code == 200 and replay.json()['replayed'] is True
    conflict = client.post('/api/checkout',
                           json={'product_id': b['id'], 'quantity': 1, 'idempotency_key': key})
    assert conflict.status_code == 409


def test_cart_with_missing_product_commits_nothing():
    product = client.post('/api/items', json={'name': 'Cart Solo', 'price': '3.50', 'stock': 4}).json()
    before = {x['id']: x['stock'] for x in client.get('/api/items').json()}
    orders_before = len(client.get('/api/orders', params={'limit': 200}).json())
    body = {'lines': [{'product_id': product['id'], 'quantity': 1, 'expected_price_cents': 350},
                      {'product_id': 999999, 'quantity': 1, 'expected_price_cents': 100}],
            'idempotency_key': 'cart-missing-product-case-0001'}
    assert client.post('/api/cart/checkout', json=body).status_code == 404
    after = {x['id']: x['stock'] for x in client.get('/api/items').json()}
    assert after == before
    assert len(client.get('/api/orders', params={'limit': 200}).json()) == orders_before


def test_registration_input_validation():
    token = os.environ['OWNER_SETUP_TOKEN']
    assert client.post('/api/auth/register',
                       json={'username': 'okname', 'password': 'short', 'setup_token': token}).status_code == 422
    assert client.post('/api/auth/register',
                       json={'username': 'bad name!', 'password': 'DemoPassword123!', 'setup_token': token}).status_code == 422


def test_product_field_length_limits():
    assert client.post('/api/items',
                       json={'name': 'x' * 121, 'price': '1.00', 'stock': 1}).status_code == 422
    assert client.post('/api/items',
                       json={'name': 'Valid', 'category': 'c' * 61, 'price': '1.00', 'stock': 1}).status_code == 422


def test_login_throttling_after_ten_failures(tmp_path, monkeypatch):
    monkeypatch.setenv('OWNER_SETUP_TOKEN', 'isolated-throttle-setup-token-12345678')
    isolated = FastAPI()
    install_auth(isolated, tmp_path / 'throttle.db')
    with TestClient(isolated) as browser:
        for _ in range(10):
            assert browser.post('/api/auth/login',
                                json={'username': 'ghost', 'password': 'WrongPassword123!'}).status_code == 401
        assert browser.post('/api/auth/login',
                            json={'username': 'ghost', 'password': 'WrongPassword123!'}).status_code == 429


def test_logout_revokes_only_the_current_session(tmp_path, monkeypatch):
    monkeypatch.setenv('OWNER_SETUP_TOKEN', 'isolated-logout-setup-token-1234567890')
    isolated = FastAPI()
    install_auth(isolated, tmp_path / 'logout.db')
    creds = {'username': 'logoutowner', 'password': 'DemoPassword123!'}
    with TestClient(isolated) as first, TestClient(isolated) as second:
        assert first.post('/api/auth/register',
                          json={**creds, 'setup_token': 'isolated-logout-setup-token-1234567890'}).status_code == 201
        assert first.post('/api/auth/login', json=creds).status_code == 200
        assert second.post('/api/auth/login', json=creds).status_code == 200
        assert first.post('/api/auth/logout').status_code == 200
        assert first.get('/api/auth/me').status_code == 401
        assert second.get('/api/auth/me').status_code == 200


def test_logout_all_revokes_every_session(tmp_path, monkeypatch):
    monkeypatch.setenv('OWNER_SETUP_TOKEN', 'isolated-logoutall-setup-token-12345678')
    isolated = FastAPI()
    install_auth(isolated, tmp_path / 'logout-all.db')
    creds = {'username': 'revocationowner', 'password': 'DemoPassword123!'}
    with TestClient(isolated) as first, TestClient(isolated) as second:
        assert first.post('/api/auth/register',
                          json={**creds, 'setup_token': 'isolated-logoutall-setup-token-12345678'}).status_code == 201
        assert first.post('/api/auth/login', json=creds).status_code == 200
        assert second.post('/api/auth/login', json=creds).status_code == 200
        result = first.post('/api/auth/logout-all')
        assert result.status_code == 200 and result.json()['sessions_revoked'] == 2
        assert first.get('/api/auth/me').status_code == 401
        assert second.get('/api/auth/me').status_code == 401


def test_spa_mount_serves_built_frontend(tmp_path):
    dist = tmp_path / 'dist'
    dist.mkdir()
    (dist / 'index.html').write_text('<!doctype html><title>Mercato SPA</title>')
    spa = FastAPI()
    mount_spa(spa, dist)
    with TestClient(spa) as browser:
        response = browser.get('/')
        assert response.status_code == 200
        assert 'Mercato SPA' in response.text
