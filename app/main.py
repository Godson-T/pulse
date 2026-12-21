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
from collections import deque
from fastapi.staticfiles import StaticFiles

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(auth_router)
Base.metadata.create_all(bind=engine)
logger = logging.getLogger(__name__)


class connectionManager:
    def __init__(self):
        self.room: dict[str, dict[WebSocket, str]] = {
            "general": {},
            "random": {},
            "tech": {},
            "projects": {},
        }

    def connect(self, websocket: WebSocket, room_id: str, username: str):
        if room_id not in self.room:
            return False
        if websocket in self.room[room_id]:
            return False
        self.room[room_id][websocket] = username
        return True

    def disconnect(self, websocket: WebSocket, room_id: str) -> bool:
        room = self.room.get(room_id, {})

        if websocket in room:
            room.pop(websocket, None)
            return True
        # return false if room didn't exist ,to remove duplicate removal
        return False

    def disconnect_all(self, websocket: WebSocket) -> list[str]:
        exit_room = []
        for room in self.room.keys():
            if self.disconnect(websocket, room):
                exit_room.append(room)
        return exit_room

    async def broadcast(self, message: dict, room_id: str):
        queue = deque([(room_id, message)])

        while queue:
            room_id, message = queue.popleft()

            for connection in list(self.room.get(room_id, {})):
                username = self.room[room_id].get(connection)

                if connection not in self.room[room_id]:
                    continue

                try:
                    await asyncio.wait_for(connection.send_json(message), timeout=2)

                except (
                    WebSocketDisconnect,
                    asyncio.TimeoutError,
                    RuntimeError,
                    OSError,
                ) as e:

                    logger.warning(f"Send failed in {room_id}: {type(e).__name__}: {e}")

                    removed_rooms = self.disconnect_all(connection)

                    for room in removed_rooms:
                        leave_message = {
                            "type": "leave",
                            "username": username,
                            "room": room,
                            "sent_at": datetime.now(timezone.utc).isoformat(),
                        }

                        queue.append((room, leave_message))

                    if isinstance(e, asyncio.TimeoutError) and removed_rooms:
                        try:
                            await asyncio.wait_for(connection.close(), timeout=2)
                        except (
                            asyncio.TimeoutError,
                            WebSocketDisconnect,
                            RuntimeError,
                            OSError,
                        ) as close_error:
                            logger.warning(f"Close failed: {close_error}")


manager = connectionManager()


@app.get("/")
def show_main():
    return FileResponse("templates/index.html")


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

    if room_id not in manager.room:
        await websocket.close(code=1008)
        return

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

        manager.connect(websocket, room_id, username)
        joined_room = True
        message = {
            "type": "join",
            "username": username,
            "room": room_id,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        await manager.broadcast(message, room_id)
        while True:
            try:
                data = await websocket.receive_json()
                room = manager.room.get(room_id, {})
            except json.JSONDecodeError:
                room = manager.room.get(room_id, {})
                if websocket not in room:
                    await websocket.close(code=1008)
                    return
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
            # checking if the user in the  room

            if websocket not in room:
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
            if manager.disconnect(websocket, room_id):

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


@app.websocket("/ws")
async def websocket_endpoint_v2(websocket: WebSocket):
    await websocket.accept()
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
        if time.time() >= expiration_time:
            await websocket.close(code=1008)
            return
        await websocket.send_json({"type": "auth_ok", "username": username})

        while True:
            try:
                remaining_time = expiration_time - time.time()
                if remaining_time <= 0:
                    await websocket.close(code=1008)
                    return
                data = await asyncio.wait_for(
                    websocket.receive_json(), timeout=remaining_time
                )
                if time.time() >= expiration_time:
                    await websocket.close(code=1008)
                    return
                if not isinstance(data,dict):
                    await websocket.send_json({
                        "type" :"error",
                        'message':"Expected a JSON object"
                    })
                    continue
                event_type = data.get("type")
                room_id = data.get("room")
                if not isinstance(room_id, str) or not room_id.strip():
                    await websocket.send_json(
                        {"type": "error", "message": "Expected a non-empty string"}
                    )
                    continue
                if event_type not in ("join", "leave","message"):
                    await websocket.send_json(
                            {"type": "error", "message": "Unsupported event type"}
                        )
                    continue
                if room_id not in manager.room:
                    await websocket.send_json(
                            {"type": "error", "message": "Enter a valid room"}
                        )
                    continue
                if event_type == "join":
                    joined=manager.connect(websocket, room_id, username)
                    
                    if not joined:
                        await websocket.send_json({
                            "type":"error","message":"user is already joined"
                        })
                        continue
                    message = {
                    "type": "join",
                    "username": username,
                    "room": room_id,
                    "sent_at": datetime.now(timezone.utc).isoformat(),
                    }
                    await manager.broadcast(message,room_id)
                elif event_type == "leave":
                    removed = manager.disconnect(websocket, room_id)

                    if not removed:
                        await websocket.send_json({
                            "type": "error",
                            "message": "Not subscribed to this room"
                        })
                        continue
                    
                    message = {
                        "type": "leave",
                        "username": username,
                        "room": room_id,
                        "sent_at": datetime.now(timezone.utc).isoformat(),
                    }

                    await manager.broadcast(message, room_id)
                    await websocket.send_json(message)
                elif event_type=='message':
                    if websocket not  in manager.room[room_id]:
                        await websocket.send_json({
                             "type": "error",
                            "message": "Not subscribed to this room"
                        })
                        continue
                    message=data.get("message")
                    
                    if not isinstance(message,str) or not message.strip():
                        await websocket.send_json({
                             "type": "error",
                            "message": "Expected a non-empty string"
                            })
                        continue
                    message={
                        "type":"message",
                        "username":username,
                        "room":room_id,
                        "message":message.strip(),
                        "sent_at": datetime.now(timezone.utc).isoformat(),
                    }
                    await manager.broadcast(message,room_id)
                    
                    
            except json.JSONDecodeError:
                if time.time() >= expiration_time:
                    await websocket.close(code=1008)
                    return
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue
    except (
        ValueError,
        jwt.InvalidTokenError,
        asyncio.TimeoutError,
        KeyError,
        TypeError,
    ):
        await websocket.close(code=1008)
        return

    except WebSocketDisconnect:
        pass
    finally:
        rooms=manager.disconnect_all(websocket)
        for room in rooms:
            message = {
                "type": "leave",
                "username": username,
                "room": room,
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }
            await manager.broadcast(message, room)
