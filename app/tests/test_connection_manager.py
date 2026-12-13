import asyncio
from unittest.mock import AsyncMock
import pytest
from main import connectionManager

def test_fixed_rooms():
    manager = connectionManager()

    expected = {"general", "random", "tech", "projects"}

    assert set(manager.room) == expected


def test_empty_rooms():
    manager = connectionManager()
    for room in manager.room.values():
        assert len(room) == 0


def test_invalid_room_disconnect():
    manager = connectionManager()
    websocket = object()

    # Your assertion
    expected = False
    assert manager.disconnect(websocket, "FOOTBALL") == expected


def test_repeated_disconnect():
    manager = connectionManager()

    websocket = object()

    manager.room["general"][websocket] = "jack"
    assert manager.disconnect(websocket, "general") is True
    assert manager.disconnect(websocket, "general") is False


def test_room_isolation():
    manager = connectionManager()
    websocket1 = object()
    websocket2 = object()

    manager.room["general"][websocket1] = "jack"
    manager.room["tech"][websocket2] = "rose"

    assert manager.disconnect(websocket1, "general") is True

    assert websocket1 not in manager.room["general"]
    assert manager.room["tech"].get(websocket2) == "rose"
    assert websocket2 in manager.room["tech"]


@pytest.mark.asyncio
async def test_successful_broadcast():
    # arrange
    manager = connectionManager()
    websocket1 = AsyncMock()
    websocket2 = AsyncMock()
    manager.room["general"][websocket1] = "jack"
    manager.room["general"][websocket2] = "rose"
    message = {"type": "message", "message": "hello test"}

    # act
    await manager.broadcast(message, "general")

    # assert
    websocket1.send_json.assert_awaited_once_with(message)
    websocket2.send_json.assert_awaited_once_with(message)


@pytest.mark.asyncio
async def test_broadcast_room_isolation():
    # arrange
    manager = connectionManager()
    websocket1 = AsyncMock()
    websocket2 = AsyncMock()
    websocket3 = AsyncMock()
    manager.room["general"][websocket1] = "jack"
    manager.room["general"][websocket2] = "rose"
    manager.room["tech"][websocket3] = "john"
    message1 = {"type": "message", "message": "hello test1"}
    # act
    await manager.broadcast(message1, "general")

    # assert
    websocket1.send_json.assert_awaited_once_with(message1)
    websocket2.send_json.assert_awaited_once_with(message1)
    websocket3.send_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_broadcast_failed_connnection():
    # arrange
    manager = connectionManager()
    websocket1 = AsyncMock()
    websocket2 = AsyncMock()
    websocket3 = AsyncMock()
    websocket2.send_json.side_effect = RuntimeError("Connection failed")
    manager.room["general"][websocket1] = "jack"
    manager.room["general"][websocket2] = "rose"
    manager.room["general"][websocket3] = "john"
    message1 = {"type": "message", "message": "hello test1"}
    # act
    await manager.broadcast(message1, "general")

    # assert
    websocket1.send_json.assert_any_await(message1)
    websocket3.send_json.assert_any_await(message1)
    assert websocket2 not in manager.room["general"]

    assert websocket2.send_json.await_count == 1
    assert websocket1.send_json.await_count == 2
    assert websocket3.send_json.await_count == 2

    leave_event = websocket1.send_json.await_args_list[1].args[0]
    leave_event2 = websocket3.send_json.await_args_list[1].args[0]
    assert leave_event["type"] == "leave"
    assert leave_event["room"] == "general"
    assert leave_event["username"] == "rose"
    assert leave_event == leave_event2
    assert set(manager.room["general"]) == {websocket1, websocket3}


@pytest.mark.asyncio
async def test_broadcast_duplicate_leave_prevention():
    # arrange
    manager = connectionManager()
    websocket1 = AsyncMock()
    websocket2 = AsyncMock()
    websocket3 = AsyncMock()
    websocket2.send_json.side_effect = RuntimeError("Connection failed")
    manager.room["general"][websocket1] = "jack"
    manager.room["general"][websocket2] = "rose"
    manager.room["general"][websocket3] = "john"
    message1 = {"type": "message", "message": "hello test1"}
    # act
    await manager.broadcast(message1, "general")

    # assert
    assert manager.disconnect(websocket2, "general") is False

    assert websocket1.send_json.await_count == 2
    assert websocket3.send_json.await_count == 2
    assert set(manager.room["general"]) == {websocket1, websocket3}


@pytest.mark.asyncio
async def test_broadcast_timeout_handling():
    # arrange
    manager = connectionManager()
    websocket1 = AsyncMock()
    websocket2 = AsyncMock()
    websocket3 = AsyncMock()
    websocket2.send_json.side_effect = slow_send

    manager.room["general"][websocket1] = "jack"
    manager.room["general"][websocket2] = "rose"
    manager.room["general"][websocket3] = "john"
    message1 = {"type": "message", "message": "hello test1"}
    # act
    await manager.broadcast(message1, "general")

    # assert
    websocket2.close.assert_awaited_once()
    websocket1.send_json.assert_any_await(message1)
    websocket3.send_json.assert_any_await(message1)
    leave_event = websocket1.send_json.await_args_list[1].args[0]
    leave_event2 = websocket3.send_json.await_args_list[1].args[0]
    assert websocket2.send_json.await_count == 1
    assert websocket1.send_json.await_count == 2
    assert websocket3.send_json.await_count == 2

    assert leave_event["type"] == "leave"
    assert leave_event["username"] == "rose"
    assert leave_event["room"] == "general"

    assert leave_event == leave_event2
    assert set(manager.room["general"]) == {websocket1, websocket3}
async def slow_send(message):
    await asyncio.sleep(3)

def test_connect_valid_room():
    
    # arrange
    manager = connectionManager()
    websocket1 = object()
    #assert
    assert manager.connect(websocket1,'general','jack') is True
    assert manager.room['general'][websocket1]=='jack'
    
def test_connect_invalid_room():
    # arrange
    manager = connectionManager()
    websocket1 = object()
    
    assert manager.connect(websocket1,'football','jack') is False
    assert 'football' not in manager.room
    
def test_duplicate_connection():
     # arrange
    manager = connectionManager()
    websocket1 = object()
    
    assert manager.connect(websocket1,'general','jack') is True
    assert manager.connect(websocket1,'general','jack') is False
    assert len(manager.room['general'])==1
    
def test_connect_multiple_rooms():
     # arrange
    manager = connectionManager()
    websocket1 = object()
    assert manager.connect(websocket1,'general','jack') is True
    assert manager.connect(websocket1,'tech','jack') is True
    assert manager.connect(websocket1,'projects','jack') is True
    
    assert websocket1 in manager.room['general'] 
    assert websocket1 in manager.room['tech']
    assert websocket1 in manager.room['projects']
    
    
def test_disconnect_all():
    
     # arrange
    manager = connectionManager()
    websocket1 = object()
    #act
    manager.connect(websocket1,'general','jack')
    manager.connect(websocket1,'tech','jack')
    manager.connect(websocket1,'projects','jack')
    
    #assert
    removed=manager.disconnect_all(websocket1)
    
    assert set(removed)=={'general',"tech","projects"}
    for room in manager.room.values():
        assert websocket1 not in room
def test_disconnect_all_isolation():
    manager = connectionManager()
    websocket1 = object()
    websocket2 = object()
    
    
    manager.connect(websocket1, "general", "jack")
    manager.connect(websocket1, "tech", "jack")
    manager.connect(websocket2, "general", "rose")
    
    manager.disconnect_all(websocket1)
    
    assert websocket1 not in manager.room['general']
    assert websocket1 not in manager.room['tech']
    assert websocket2 in manager.room['general']
        
    
def test_repeated_disconnect_all():
    #arrange
    manager = connectionManager()
    websocket = object()
    #act
    manager.connect(websocket, "general", "jack")
    #assert
    assert manager.disconnect_all(websocket) == ["general"]
    assert manager.disconnect_all(websocket) == []