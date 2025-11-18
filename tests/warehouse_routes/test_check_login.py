import pytest
from unittest.mock import patch
from flask import Flask
import jwt
import datetime

import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from blueprints.warehouse_routes import (warehouse_bp, check_login)
from blueprints.auth_routes import auth_bp
from config import SECRET_KEY

@pytest.fixture
def app():
    app = Flask(__name__)
    app.register_blueprint(warehouse_bp)
    app.register_blueprint(auth_bp)
    return app

@pytest.fixture
def client(app):
    return app.test_client()

# TC1: Tidak ada token
def test_check_login_no_token(client):
    response = client.get("/gudang")
    assert response.status_code == 302
    assert "/login" in response.location
    
# TC2: Token valid
@patch("blueprints.warehouse_routes.session_manager.verify_token", return_value={"user_id": 1, "username": "admin"})
def test_check_login_valid_token(mock_verify_token, app):
    with app.test_request_context("/", headers={"Cookie": "token=validtoken"}):
        response = check_login()
        assert response is None 
        mock_verify_token.assert_called_once_with("validtoken")
        
# TC3: Invalid token
expired_token = jwt.encode({
        "user_id": 1,
        "username": "admin",
        "exp": datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=1)
    },
    SECRET_KEY,
    algorithm="HS256"
)

@patch("blueprints.warehouse_routes.session_manager.verify_token", return_value=None)
def test_check_login_expired_token(mock_verify_token, app):
    with app.test_request_context("/", headers={"Cookie": f"token={expired_token}"}):
        response = check_login()
        assert response.status_code == 302
        assert "/login" in response.location
        mock_verify_token.assert_called_once_with(expired_token)
        
# TC4: Exception handling
@patch("blueprints.warehouse_routes.session_manager.verify_token", side_effect=Exception("server error"))
def test_check_login_exception(mock_verify_token, app):
    with app.test_request_context("/", headers={"Cookie": "token=validtoken"}):
        response, status = check_login()
        assert status == 500
        assert response.json == {"error": "Kesalahan server saat validasi login"}
        mock_verify_token.assert_called_once_with("validtoken")
