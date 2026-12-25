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
@pytest.fixture
def subscription_client(monkeypatch):
    monkeypatch.setattr(
        "main.retrieve_user",
        lambda user_id: {1: "jack", 2: "rose"}.get(user_id)
    )

    with TestClient(app) as test_client:
        yield test_client


def authenticate(websocket, user_id=1):
    websocket.send_text(create_token(user_id))
    data = websocket.receive_json()
    assert data["type"] == "auth_ok"


def join_room(websocket, room_id):
    websocket.send_json({
        "type": "join",
        "room": room_id
    })

    data = websocket.receive_json()
    assert data["type"] == "join"
    assert data["room"] == room_id
    return data


def test_v2_successful_join(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        data = join_room(ws, "general")

        assert data["username"] == "jack"
        assert len(manager.room["general"]) == 1
        assert "jack" in manager.room["general"].values()
        
def test_v2_multi_room_join(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        join_room(ws, "general")
        join_room(ws, "tech")
        join_room(ws, "projects")

        assert len(manager.room["general"]) == 1
        assert len(manager.room["tech"]) == 1
        assert len(manager.room["projects"]) == 1

        general = next(iter(manager.room["general"]))
        tech = next(iter(manager.room["tech"]))
        projects = next(iter(manager.room["projects"]))

        assert general is tech is projects
        
def test_v2_duplicate_join(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        join_room(ws, "general")

        ws.send_json({
            "type": "join",
            "room": "general"
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "user is already joined"
        assert len(manager.room["general"]) == 1
        
        
        
def test_v2_invalid_room(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        ws.send_json({
            "type": "join",
            "room": "unknown"
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "Enter a valid room"
        assert "unknown" not in manager.room

        join_room(ws, "general")
        

def test_v2_unsupported_event(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        ws.send_json({
            "type": "delete",
            "room": "general"
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "Unsupported event type"
        assert len(manager.room["general"]) == 0

        join_room(ws, "general")
        
def test_v2_invalid_json_object(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        ws.send_json([1, 2, 3])

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "Expected a JSON object"

        join_room(ws, "general")
        
def test_v2_successful_leave(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        join_room(ws, "general")

        ws.send_json({
            "type": "leave",
            "room": "general"
        })

        data = ws.receive_json()

        assert data["type"] == "leave"
        assert data["room"] == "general"
        assert data["username"] == "jack"
        assert len(manager.room["general"]) == 0

        join_room(ws, "general")
        
        
def test_v2_leave_without_membership(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        ws.send_json({
            "type": "leave",
            "room": "general"
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "Not subscribed to this room"

        join_room(ws, "general")
        
def test_v2_room_isolation(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        join_room(ws, "general")
        join_room(ws, "tech")
        join_room(ws, "projects")

        ws.send_json({
            "type": "leave",
            "room": "tech"
        })

        data = ws.receive_json()

        assert data["type"] == "leave"
        assert data["room"] == "tech"

        assert len(manager.room["general"]) == 1
        assert len(manager.room["tech"]) == 0
        assert len(manager.room["projects"]) == 1
        
def test_v2_disconnect_cleanup(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)

        join_room(ws, "general")
        join_room(ws, "tech")
        join_room(ws, "projects")

        assert len(manager.room["general"]) == 1
        assert len(manager.room["tech"]) == 1
        assert len(manager.room["projects"]) == 1

    for room in manager.room.values():
        assert len(room) == 0
        
def test_v2_disconnect_notifications(subscription_client):
    with subscription_client.websocket_connect("/ws") as rose:
        authenticate(rose, 2)

        join_room(rose, "general")
        join_room(rose, "tech")

        with subscription_client.websocket_connect("/ws") as jack:
            authenticate(jack, 1)

            join_room(jack, "general")
            data = rose.receive_json()
            assert data["type"] == "join"
            assert data["username"] == "jack"
            assert data["room"] == "general"

            join_room(jack, "tech")
            data = rose.receive_json()
            assert data["type"] == "join"
            assert data["username"] == "jack"
            assert data["room"] == "tech"

        received_rooms = set()

        for _ in range(2):
            data = rose.receive_json()

            assert data["type"] == "leave"
            assert data["username"] == "jack"

            received_rooms.add(data["room"])

        assert received_rooms == {"general", "tech"}

        assert len(manager.room["general"]) == 1
        assert len(manager.room["tech"]) == 1
        
        
def test_v2_successful_message(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        join_room(ws, "general")
        ws.send_json({
            "type": "message",
            "room": "general",
            "message": "Hello Pulse!"
        })
        data=ws.receive_json()
        assert data['type']=='message'
        assert data["username"] == "jack"
        assert data["message"] == "Hello Pulse!"
        assert data["room"] == "general"
        
def test_v2_message_without_join(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        ws.send_json({
            "type": "message",
            "room": "general",
            "message": "Hello Pulse!"
        })
        data=ws.receive_json()
        assert data['type']=='error'
        assert data["message"] =="Not subscribed to this room"
        join_room(ws, "general")
        
def test_v2_message_after_leave(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        join_room(ws, "general")

        ws.send_json({
            "type": "leave",
            "room": "general"
        })

        data = ws.receive_json()
        assert data["type"] == "leave"
        assert data["room"] == "general"

        ws.send_json({
            "type": "message",
            "room": "general",
            "message": "Hello!"
        })

        data = ws.receive_json()
        assert data["type"] == "error"
        assert data["message"] == "Not subscribed to this room"
        
def test_v2_multi_client_message(subscription_client):
    with subscription_client.websocket_connect("/ws") as jack:
        authenticate(jack, 1)
        join_room(jack, "general")

        with subscription_client.websocket_connect("/ws") as rose:
            authenticate(rose, 2)
            join_room(rose, "general")

            jack.receive_json()  # Consume Rose's join event

            jack.send_json({
                "type": "message",
                "room": "general",
                "message": "Hello Rose!"
            })

            for ws in (jack, rose):
                data = ws.receive_json()

                assert data["type"] == "message"
                assert data["username"] == "jack"
                assert data["room"] == "general"
                assert data["message"] == "Hello Rose!"
                
def test_v2_message_isolation(subscription_client):
    with subscription_client.websocket_connect("/ws") as jack:
        authenticate(jack, 1)
        join_room(jack, "general")

        with subscription_client.websocket_connect("/ws") as rose:
            authenticate(rose, 2)
            join_room(rose, "tech")

            jack.send_json({
                "type": "message",
                "room": "general",
                "message": "General message"
            })

            data = jack.receive_json()
            assert data["message"] == "General message"

            rose.send_json({
                "type": "message",
                "room": "tech",
                "message": "Tech message"
            })

            data = rose.receive_json()
            assert data["room"] == "tech"
            assert data["message"] == "Tech message"
            
@pytest.mark.parametrize("message", [
    "",
    "   ",
    123,
    None,
    [],
    {}
])
def test_v2_invalid_message(subscription_client, message):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws)
        join_room(ws, "general")

        ws.send_json({
            "type": "message",
            "room": "general",
            "message": message
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == "Expected a non-empty string"

        ws.send_json({
            "type": "message",
            "room": "general",
            "message": "Valid message"
        })

        assert ws.receive_json()["message"] == "Valid message"
        
def test_v2_username_spoofing(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws, 1)
        join_room(ws, "general")

        ws.send_json({
            "type": "message",
            "room": "general",
            "username": "rose",
            "message": "  Hello Pulse!  "
        })

        data = ws.receive_json()

        assert data["type"] == "message"
        assert data["username"] == "jack"
        assert data["message"] == "Hello Pulse!"
        assert data["room"] == "general"
        
def test_message_at_max_length(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws, 1)
        join_room(ws, "general")
        ws.send_json({
            "type": "message",
            "room": "general",
            "username": "rose",
            "message": "a"*2000
        })
        data = ws.receive_json()

    assert data["type"] == "message"
    assert len(data["message"]) == 2000
    assert data["message"] == "a" * 2000
    
def test_message_exceeds_max_length(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws, 1)
        join_room(ws, "general")

        ws.send_json({
            "type": "message",
            "room": "general",
            "username": "rose",
            "message": "a" * 2001
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == ("Message exceeds the maximum length of 2000 characters")
        
def test_message_recovery_after_length_error(subscription_client):
    with subscription_client.websocket_connect("/ws") as ws:
        authenticate(ws, 1)
        join_room(ws, "general")

        # Send an oversized message
        ws.send_json({
            "type": "message",
            "room": "general",
            "username": "rose",
            "message": "a" * 2001
        })

        data = ws.receive_json()

        assert data["type"] == "error"
        assert data["message"] == (
            "Message exceeds the maximum length of 2000 characters"
        )

        # Send a valid message using the same connection
        ws.send_json({
            "type": "message",
            "room": "general",
            "username": "rose",
            "message": "Hello"
        })

        data = ws.receive_json()

        assert data["type"] == "message"
        assert data["message"] == "Hello"
        assert data["room"] == "general"