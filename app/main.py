from fastapi import FastAPI, WebSocket, WebSocketDisconnect, WebSocketException
from fastapi.responses import HTMLResponse, FileResponse
from models import Base
from datetime import datetime, timezone
from database import engine
from database import SessionLocal
from auth.routes import router as auth_router
from auth.jwt_utils import decode_token
import jwt, logging, time, json, asyncio
from models import User

app = FastAPI()
app.include_router(auth_router)
Base.metadata.create_all(bind=engine)
logger = logging.getLogger(__name__)


class connectionManager:
    def __init__(self):
        self.room: dict[str, dict[WebSocket, str]] = {}

    async def connect(self, websocket: WebSocket, room_id: str, username: str):

        if room_id in self.room:
            self.room[room_id][websocket] = username
        else:
            self.room[room_id] = {}
            self.room[room_id][websocket] = username

    def disconnect(self, websocket: WebSocket, room_id: str):
        room = self.room.get(room_id)
        if room is None:
            return
        room.pop(websocket, None)
        if not room:
            self.room.pop(room_id)

    async def broadcast(self, message: dict, room_id: str):
        for connection in list(self.room.get(room_id, {})):
            try:
                await asyncio.wait_for(connection.send_json(message), timeout=2)
            except WebSocketDisconnect:
                self.disconnect(connection, room_id)

            except asyncio.TimeoutError:
                self.disconnect(connection, room_id)
                try:
                    await asyncio.wait_for(connection.close(), timeout=2)

                except (
                    asyncio.TimeoutError,
                    WebSocketDisconnect,
                    RuntimeError,
                    OSError,
                ):
                    logger.warning(f"Failed to close WebSocket in room {room_id}")
                    #log to to  the server the closing this  connection is failed

manager = connectionManager()


@app.get("/")
def show_main():
    return FileResponse("../index.html")


@app.get("/get_rooms")
def get_rooms():
    rooms_exist = []
    for room in manager.room:
        rooms_exist.append(room)
    return rooms_exist


@app.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: str,
):

    await websocket.accept()
    joined_room = False
    try:
        token = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
        user_token = decode_token(token)
        user_id = int(user_token["sub"])
        expiration_time = user_token["exp"]
        username = await asyncio.to_thread(
            retrieve_user, user_id
        )  # pass function(),argument
        if not username:
            await websocket.close(code=1008)
            return

        await manager.connect(websocket, room_id, username)
        joined_room = True
        message = {"type": "join", "username": username, "room": room_id}

        await manager.broadcast(message, room_id)
        while True:
            try:
                data = await websocket.receive_json()
            except json.JSONDecodeError:
                if time.time() >= expiration_time:
                    await websocket.close(code=1008)
                    return

                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue

            if (
                expiration_time - time.time() <= 0
            ):  # checking the expiry of token before messaging
                await websocket.close(code=1008)
                return
            if not isinstance(data, dict):
                await websocket.send_json(
                    {"type": "error", "message": "Expected a JSON object"}
                )
                continue
            message = data.get("message")
            if not isinstance(message, str) or not message.strip():
                await websocket.send_json(
                    {"type": "error", "message": "Expected a non-empty string"}
                )
                continue
            room=manager.room.get(room_id,{})
            if websocket not in room:
                await websocket.close(code=1008)
                return
            message_data = {
                "type": "message",
                "username": username,
                "room": room_id,
                "message": message.strip(),
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }
            await manager.broadcast(message_data, room_id)

    except jwt.InvalidTokenError:
        await websocket.close(code=1008)
        return
    except asyncio.TimeoutError:
        await websocket.close(code=1008)
        return
    except ValueError:
        await websocket.close(code=1008)
        return

    except WebSocketDisconnect:
        pass

    finally:
        if joined_room:
            manager.disconnect(websocket, room_id)

            message = {
                "type": "leave",
                "username": username,
                "room": room_id,
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }

            if room_id in manager.room:
                await manager.broadcast(message, room_id)


def retrieve_user(user_id: int) -> str | None:
    with SessionLocal() as db:
        existing_user = db.query(User).filter(User.id == user_id).first()

        return existing_user.username if existing_user else None
