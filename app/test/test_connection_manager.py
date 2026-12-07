from main import connectionManager
from unittest.mock import AsyncMock

websocket = AsyncMock()

def test_fixed_rooms():
    manager = connectionManager()

    expected = {"general", "random", "tech", "projects"}

    assert set(manager.room) == expected
def test_empty_rooms():
    manager = connectionManager()
    for room in manager.room.values():
        assert len(room) ==0
        
def test_invalid_room_disconnect():
    manager = connectionManager()
    websocket = object()

    # Your assertion
    expected=False
    assert manager.disconnect(websocket,"FOOTBALL") ==expected
    
def test_repeated_disconnect():
    manager = connectionManager()
    
    websocket = object()

    manager.room["general"][websocket]="jack"
    assert manager.disconnect(websocket,"general") is True
    assert manager.disconnect(websocket,"general") is False
def test_room_isolation():
    manager = connectionManager()
    websocket1 = object()
    websocket2=object()
    
    manager.room["general"][websocket1]="jack" 
    manager.room['tech'][websocket2]="rose"
    
    assert manager.disconnect(websocket1,"general") is True
    assert manager.room['tech'].get(websocket2) =="rose"


