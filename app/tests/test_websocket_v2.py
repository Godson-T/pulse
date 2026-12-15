from fastapi.testclient import TestClient
from fastapi import WebSocketDisconnect
from main import app, manager
from auth.jwt_utils import create_token
import pytest
from unittest.mock import Mock
import jwt
from datetime import datetime, timezone, timedelta
from auth.jwt_utils import jwt_secret_key, algorithm

client = TestClient(app)


def test_auth_success(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(token)
        data = websocket.receive_json()

        assert data["type"] == "auth_ok"
        assert data["username"] == "jack"

        for room in manager.room.values():
            assert len(room) == 0
def test_invalid_jwt():
    with client.websocket_connect("/ws") as websocket:
            websocket.send_text("Invalid token")
            with pytest.raises(WebSocketDisconnect) as exc:
                websocket.receive_json()
            
            assert exc.value.code == 1008
def test_invalid_user(monkeypatch):


    lookup = Mock(return_value=None)
    monkeypatch.setattr("main.retrieve_user", lookup)            
    token=create_token(1)
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(token)
        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_text()
        assert exc.value.code == 1008
    lookup.assert_called_once_with(1)
        
    
def test_expired_jwt():
    expiration = datetime.now(timezone.utc) - timedelta(minutes=5)

    token = jwt.encode(
        {"sub": "1", "exp": expiration},
        jwt_secret_key,
        algorithm=algorithm,
    )

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(token)

        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()

        assert exc.value.code == 1008
        
def test_missing_jwt():
    with client.websocket_connect("/ws") as websocket:

        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()

        assert exc.value.code == 1008
def test_idle_token_expiration(monkeypatch):
    monkeypatch.setattr(
        "main.retrieve_user",
        lambda user_id: "jack"
    )

    expiration = datetime.now(timezone.utc) + timedelta(seconds=4)

    token = jwt.encode(
        {"sub": "1", "exp": expiration},
        jwt_secret_key,
        algorithm=algorithm,
    )

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(token)

        data = websocket.receive_json()
        assert data["type"] == "auth_ok"

        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()

        assert exc.value.code == 1008
        
def test_invalid_json_recovery(monkeypatch):
    monkeypatch.setattr(
        "main.retrieve_user",
        lambda user_id: "jack"
    )

    token = create_token(1)

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(token)

        data = websocket.receive_json()
        assert data["type"] == "auth_ok"

        websocket.send_text("{invalid JSON}")

        data = websocket.receive_json()
        assert data["type"] == "error"
        assert data["message"] == "Invalid JSON"

        websocket.send_text("{another invalid JSON}")

        data = websocket.receive_json()
        assert data["type"] == "error"
        assert data["message"] == "Invalid JSON"