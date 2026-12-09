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
    assert exc.value.code==1008
    assert len(manager.room['general'])==0
    
def test_invalid_room():
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/rock"):
            pass
    assert exc.value.code == 1008

def test_missing_jwt():
    with client.websocket_connect('/ws/general') as websocket:
        
        with pytest.raises(WebSocketDisconnect) as exc:
            websocket.receive_json()
        assert exc.value.code ==1008
        assert len(manager.room['general'])==0
        
def test_expired_jwt_token():
    expiration = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode(
            {"sub": str(1), "exp": expiration},
            jwt_secret_key,
            algorithm=algorithm,
        )
    with client.websocket_connect('/ws/general') as websocket:
            websocket.send_text(token)
            with pytest.raises(WebSocketDisconnect) as exc:
                websocket.receive_json()
            assert exc.value.code ==1008
            assert len(manager.room['general'])==0
        
        
def test_valid_jwt_authentication(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    with client.websocket_connect('/ws/general') as websocket:
        websocket.send_text(token)
        data = websocket.receive_json()
        assert data["type"] == "join"
        assert data["room"] == "general"
        assert data['username'] =='jack'
        assert 'jack' in manager.room['general'].values()
    assert len(manager.room["general"]) == 0


def test_verified_username(monkeypatch):
    monkeypatch.setattr("main.retrieve_user", lambda user_id: "jack")
    token = create_token(1)
    message={
        'type':'message',
        'username':'rose',
        'message':'test content'
    }
    with client.websocket_connect('/ws/general') as websocket:
        websocket.send_text(token)
        websocket.receive_json()
        websocket.send_json(message)
        data=websocket.receive_json()
        assert data.get('username') =='jack'
        assert data["message"] == "test content"
        assert data.get('type') == 'message'
    assert len(manager.room["general"]) == 0