from fastapi.testclient import TestClient
from fastapi import WebSocketDisconnect
from main import app, manager
import pytest
import jwt
from datetime import datetime, timezone, timedelta
from auth.jwt_utils import jwt_secret_key, algorithm
from auth.jwt_utils import create_token

client = TestClient(app)


def test_invalid_jwt():
    with client.websocket_connect("/ws/general") as websocket:
        websocket.send_text("invalid-token")
        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()
    assert exc.value.code == 1008
    assert len(manager.room["general"]) == 0


def test_invalid_room():
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/rock"):
            pass
    assert exc.value.code == 1008


def test_missing_jwt():
    with client.websocket_connect("/ws/general") as websocket:

        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()
        assert exc.value.code == 1008
        assert len(manager.room["general"]) == 0


def test_expired_jwt_token():
    expiration = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": str(1), "exp": expiration},
        jwt_secret_key,
        algorithm=algorithm,
    )
    with client.websocket_connect("/ws/general") as websocket:
        websocket.send_text(token)
        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()
        assert exc.value.code == 1008
        assert len(manager.room["general"]) == 0


def test_valid_jwt_authentication(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    with client.websocket_connect("/ws/general") as websocket:
        websocket.send_text(token)
        data = websocket.receive_json()
        assert data["type"] == "join"
        assert data["room"] == "general"
        assert data["username"] == "jack"
        assert "jack" in manager.room["general"].values()
    assert len(manager.room["general"]) == 0


def test_verified_username(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    message = {"type": "message", "username": "rose", "message": "test content"}
    with client.websocket_connect("/ws/general") as websocket:
        websocket.send_text(token)
        websocket.receive_json()
        websocket.send_json(message)
        data = websocket.receive_json()
        assert data.get("username") == "jack"
        assert data["message"] == "test content"
        assert data.get("type") == "message"
    assert len(manager.room["general"]) == 0


def test_two_client_communication(monkeypatch):
    # arrange
    users = {1: "jack", 2: "rose"}

    monkeypatch.setattr("main.retrieve_user", lambda user_id: users.get(user_id))
    token1 = create_token(1)
    token2 = create_token(2)
    message = {"type": "message", "username": "rose", "message": "test content"}
    # act
    with TestClient(app) as client:
        with client.websocket_connect("/ws/general") as ws1:
            with client.websocket_connect("/ws/general") as ws2:
                # assert
                ws1.send_text(token1)
                ws1.receive_json()
                ws2.send_text(token2)
                ws1.receive_json()  # receive joining jsom
                ws2.receive_json()
                ws2.send_json(message)
                data1 = ws1.receive_json()
                data2 = ws2.receive_json()  # recive message json
                assert data1.get("username") == "rose"
                assert data1.get("message") == "test content"
                assert data2["username"] == "rose"
                assert data2["message"] == "test content"

                assert data1["type"] == "message"
                assert data2["type"] == "message"

            assert len(manager.room["general"]) == 1
            leave_event = ws1.receive_json()
            assert leave_event["type"] == "leave"
            assert leave_event["username"] == "rose"
            assert leave_event["room"] == "general"
    assert len(manager.room["general"]) == 0


def test_invalid_json(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    message = {"type": "message", "username": "jack", "message": "test content"}
    with client.websocket_connect("/ws/general") as websocket:
        websocket.send_text(token)
        websocket.receive_json()
        websocket.send_text("{invalid Json}")
        data = websocket.receive_json()
        assert data["type"] == "error"
        assert data["message"] == "Invalid JSON"

        websocket.send_json(message)
        data1 = websocket.receive_json()
        assert data1["type"] == "message"
        assert data1["username"] == "jack"
        assert data1["message"] == "test content"

        assert len(manager.room["general"]) == 1
    assert len(manager.room["general"]) == 0


@pytest.mark.parametrize(
    "message",
    [{"message": ""}, {"message": 123}, {"message": "  "}, {"username": "jack"}],
)
def test_invalid_message(monkeypatch, message):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    with client.websocket_connect('/ws/general') as websocket:
        websocket.send_text(token)
        websocket.receive_json()
        websocket.send_json(message)
        data = websocket.receive_json() 
        assert data['type']=="error"
        assert data['message']=="Expected a non-empty string"
        assert len(manager.room["general"]) == 1

    assert len(manager.room["general"]) == 0