import io, uuid, time, asyncio, random
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import qrcode

from speech import analyse_audio

app = FastAPI(title="Russian Trainer A2")
app.mount("/static", StaticFiles(directory="static"), name="static")

# --- Хранилище сессий ---
SESSIONS: dict[str, dict] = {}
WS_CLIENTS: dict[str, WebSocket] = {}

# --- База заданий ---
EXERCISE_DATA = {
    1: [
        "Ты вчера был в университете? Что там было?",
        "Какая погода тебе нравится? Почему?",
        "Ты любишь готовить? Что ты умеешь готовить?"
    ],
    2: [
        "Ты пришёл в кафе, но забыл кошелёк. Расскажи, что ты будешь делать.",
        "Твой друг пригласил тебя на день рождения. Расскажи, что ты подаришь и почему.",
        "Ты опоздал на занятие. Объясни, почему."
    ],
    3: [
        "Расскажи, что ты делал в выходные.",
        "А почему ты не пошёл в кино?",
        "Подожди, а ты вообще любишь кино? Почему?"
    ]
}

class SessionOut(BaseModel):
    session_id: str
    qr_url: str

@app.post("/api/session", response_model=SessionOut)
async def create_session(request: Request):
    sid = uuid.uuid4().hex[:12]
    SESSIONS[sid] = {"confirmed": False, "created": time.time()}
    # QR всегда генерируется с https:// для Railway
    base_url = str(request.base_url).replace("http://", "https://").rstrip("/")
    return {"session_id": sid, "qr_url": f"{base_url}/confirm?sid={sid}"}

@app.get("/api/qr/{sid}")
async def get_qr(sid: str, request: Request):
    # Для Railway жестко прописываем https
    base = str(request.base_url).replace("http://", "https://").rstrip("/")
    img = qrcode.make(f"{base}/confirm?sid={sid}")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")

@app.get("/confirm", response_class=HTMLResponse)
async def confirm_page(sid: str):
    SESSIONS.setdefault(sid, {})["confirmed"] = True
    ws = WS_CLIENTS.get(sid)
    if ws:
        await ws.send_json({"event": "confirmed"})
    # Автоматически перекидываем телефон на страницу упражнений
    return f"""
    <html>
        <head><meta http-equiv="refresh" content="1;url=/exercise?sid={sid}"></head>
        <body style="background:#111;color:#fff;font-family:sans-serif;text-align:center;padding-top:50px;">
            <h2>✅ Вход подтверждён!</h2>
            <p>Перенаправляем на упражнения...</p>
        </body>
    </html>
    """
@app.get("/api/stimulus/{ex_id}")
async def get_stimulus(ex_id: int):
    if ex_id in EXERCISE_DATA:
        return {"text": random.choice(EXERCISE_DATA[ex_id])}
    return {"text": "Упражнение не найдено"}

@app.websocket("/ws/{sid}")
async def ws_endpoint(websocket: WebSocket, sid: str):
    await websocket.accept()
    WS_CLIENTS[sid] = websocket
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "answer":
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
