from fastapi import FastAPI, WebSocket, WebSocketDisconnect, WebSocketException
from fastapi.responses import HTMLResponse, FileResponse
from models import Base
from database import engine
from database import SessionLocal
from auth.routes import router as auth_router
from auth.jwt_utils import decode_token
import jwt
import time
from models import User
import asyncio

app = FastAPI()
app.include_router(auth_router)
Base.metadata.create_all(bind=engine)


class connectionManager:
    def __init__(self):
        self.room: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, room_id: str):

        if room_id in self.room:
            self.room[room_id].append(websocket)
        else:
            self.room[room_id] = []
            self.room[room_id].append(websocket)

    def disconnect(self, websocket: WebSocket, room_id: str):
        self.room[room_id].remove(websocket)
        if self.room[room_id] == []:
            self.room.pop(room_id)

    async def broadcast(self, message: str, room_id: str):
        for connection in self.room[room_id]:
            await connection.send_text(message)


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


@app.websocket("/ws/{room_id}/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: int,
    room_id: str,
):

    await websocket.accept()
    joined_room = False
    try:
        token = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
        user_token = decode_token(token)
        user_id = int(user_token["sub"])
        expiration_time = user_token["exp"]
        existing_user = await asyncio.to_thread(
            retrieve_user, user_id
        )  # pass function(),argument
        if not existing_user:
            await websocket.close(code=1008)
            return

        await manager.connect(websocket, room_id)
        joined_room = True

        while True:
            data = await websocket.receive_text()
            if (
                expiration_time - time.time() <= 0
            ):  # checking the expiry of token before messaging
                await websocket.close(code=1008)
                return
            await manager.broadcast(f"Client #{client_id} says: {data}", room_id)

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

            if room_id in manager.room:
                await manager.broadcast(f"Client #{client_id} left the chat", room_id)


def retrieve_user(user_id: int) -> str:
    with SessionLocal() as db:
        existing_user = db.query(User).filter(User.id == user_id).first()

        return existing_user.username if existing_user else None