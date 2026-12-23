from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, username: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[username] = websocket

    def disconnect(self, username: str):
        self.active_connections.pop(username, None)

    async def broadcast(self, message: dict):
        for sock in list(self.active_connections.values()):
            try:
                await sock.send_json(message)
            except Exception:
                pass


manager = ConnectionManager()


def new_msg(kind: str, username: str, text: str) -> dict:
    return {
        "type": kind,
        "username": username,
        "text": text,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    }


@app.websocket("/ws/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str):
    if username in manager.active_connections:
        await websocket.accept()
        await websocket.send_json(
            new_msg("system", "system", f"Имя {username} уже занято")
        )
        await websocket.close()
        return

    await manager.connect(username, websocket)
    await manager.broadcast(new_msg("system", "system", f"{username} вошёл в чат"))

    try:
        while True:
            try:
                body = await websocket.receive_json()
            except ValueError:
                await websocket.send_json(
                    new_msg("system", "system", "Некорректное сообщение")
                )
                continue
            if not isinstance(body, dict):
                continue
            text = str(body.get("text", "")).strip()
            if text:
                await manager.broadcast(new_msg("message", username, text))
    except WebSocketDisconnect:
        manager.disconnect(username)
        await manager.broadcast(
            new_msg("system", "system", f"{username} вышел из чата")
        )
