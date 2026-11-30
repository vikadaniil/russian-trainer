import io, uuid, time, asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import qrcode

from speech import analyse_audio

app = FastAPI(title="Russian Trainer A2")
app.mount("/static", StaticFiles(directory="static"), name="static")

# --- Хранилище сессий (в памяти; для продакшена — Redis) ---
SESSIONS: dict[str, dict] = {}
WS_CLIENTS: dict[str, WebSocket] = {}

class SessionOut(BaseModel):
    session_id: str
    qr_url: str

@app.post("/api/session", response_model=SessionOut)
async def create_session(request: Request):
    sid = uuid.uuid4().hex[:12]
    base = str(request.base_url).rstrip("/")
    SESSIONS[sid] = {"confirmed": False, "created": time.time()}
    # QR ведёт на страницу подтверждения с телефона
    return {"session_id": sid, "qr_url": f"{base}/confirm?sid={sid}"}

@app.get("/api/qr/{sid}")
async def get_qr(sid: str):
    base = "https://russian-trainer-production-828acb42.up.railway.app"
    img = qrcode.make(f"{base}/confirm?sid={sid}")
    buf = io.BytesIO(); img.save(buf, format="PNG"); buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")

@app.get("/confirm", response_class=HTMLResponse)
async def confirm_page(sid: str):
    # С телефона: подтверждение входа
    SESSIONS.setdefault(sid, {})["confirmed"] = True
    # Будим десктоп через WebSocket
    ws = WS_CLIENTS.get(sid)
    if ws:
        await ws.send_json({"event": "confirmed"})
    return "<h2>✅ Вход подтверждён. Вернитесь к компьютеру.</h2>"

@app.websocket("/ws/{sid}")
async def ws_endpoint(websocket: WebSocket, sid: str):
    await websocket.accept()
    WS_CLIENTS[sid] = websocket
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "answer":
                # data: {"audio_b64": "...", "exercise": "spontaneous", "duration": 20}
                metrics = analyse_audio(data["audio_b64"], data.get("duration", 20))
                await websocket.send_json({"type": "report", "metrics": metrics})
    except WebSocketDisconnect:
        WS_CLIENTS.pop(sid, None)

@app.get("/", response_class=HTMLResponse)
async def root():
    return open("static/index.html", encoding="utf-8").read()

@app.get("/exercise", response_class=HTMLResponse)
async def exercise():
    return open("static/exercise.html", encoding="utf-8").read()


