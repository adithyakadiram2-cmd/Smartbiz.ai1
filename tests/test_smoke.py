"""Smoke tests. Run with:  pip install pytest && pytest -q
Uses an in-memory SQLite database; needs the packages in requirements.txt."""
import os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['ADMIN_USERNAME'] = 'admin'
os.environ['ADMIN_PASSWORD'] = 'test-pass'
import pytest
from app import app, db, Product, Sale

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c

def login(c, pw='test-pass'):
    return c.post('/login', data={'username': 'admin', 'password': pw}, follow_redirects=True)

def test_health(client):
    assert client.get('/health').json['status'] == 'ok'

def test_login_required_and_error_page(client):
    assert client.get('/').status_code == 302
    r = client.get('/no-such-page')          # logged out: error.html must render
    assert r.status_code == 404 and b'Page not found' in r.data

def test_bad_login(client):
    assert b'Incorrect' in login(client, 'wrong').data

def test_pages_load(client):
    login(client)
    for path in ['/', '/products', '/sales', '/reports', '/faq', '/settings', '/reports/export']:
        assert client.get(path).status_code == 200, path

def test_sale_deducts_stock_and_blocks_oversell(client):
    login(client)
    with app.app_context():
        p = Product.query.filter_by(sku='USB-001').first(); pid, before = p.id, p.stock
    client.post('/sales', data={'product_id': pid, 'quantity': 1})
    with app.app_context():
        assert db.session.get(Product, pid).stock == before - 1
    client.post('/sales', data={'product_id': pid, 'quantity': 999})
    with app.app_context():
        assert db.session.get(Product, pid).stock == before - 1
        assert Sale.query.count() == 1

def test_chatbot(client):
    login(client)
    r = client.post('/chat', json={'message': 'Is USB Cable available?'})
    assert 'USB Cable' in r.json['reply']
    low = client.post('/chat', json={'message': 'show low stock items'}).json['reply']
    assert 'Low-stock items' in low and 'USB Cable' in low
