import pytest
from unittest.mock import patch
from flask import Flask, redirect, url_for

import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from blueprints.warehouse_routes import warehouse_bp
from blueprints.auth_routes import auth_bp


@pytest.fixture
def app():
    app = Flask(__name__)
    app.register_blueprint(warehouse_bp)
    app.register_blueprint(auth_bp)
  
    return app
  
@pytest.fixture
def client(app):
    return app.test_client()
  
# TC1: Token valid dan data stok berhasil diambil
def test_get_warehouse_stock_success(client):
  mock_stock_data = [
      {"_id": "1", "nama_produk": "Produk A", "stok": 100},
      {"_id": "2", "nama_produk": "Produk B", "stok": 50},
    ]

  with patch("blueprints.warehouse_routes.check_login", return_value=None), \
    patch("blueprints.warehouse_routes.mongo.find", return_value=mock_stock_data):
    response = client.get("/api/stock_gudang")
    assert response.status_code == 200
    data = response.get_json()
    assert data == mock_stock_data
    
# TC2: Tanpa token
def test_get_warehouse_stock_unauthorized(client, app):
  with app.test_request_context():
    mock_response = redirect(url_for("auth_bp.login_page"))

  with patch("blueprints.warehouse_routes.check_login", return_value=mock_response):
    response = client.get("/api/stock_gudang")
    assert response.status_code == 302
    assert "/login" in response.location