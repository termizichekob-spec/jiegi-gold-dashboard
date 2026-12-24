import hmac
import json
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
SAMPLE = BASE / "sample_state.json"

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

_lock = threading.Lock()
_latest = None

NO_STORE = {"Cache-Control": "no-store"}


def _load_sample():
    try:
        with open(SAMPLE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", media_type="text/html", headers=NO_STORE)


@app.get("/static/{path:path}")
def static_file(path: str):
    target = (STATIC / path).resolve()
    try:
        target.relative_to(STATIC.resolve())
    except ValueError:
        return JSONResponse({"error": "not_found"}, status_code=404)
    if not target.is_file():
        return JSONResponse({"error": "not_found"}, status_code=404)
    return FileResponse(target)


@app.get("/api/state")
def api_state():
    with _lock:
        data = _latest
    if data is None:
        data = _load_sample()
    return JSONResponse(data, headers=NO_STORE)


@app.post("/api/ingest")
async def api_ingest(request: Request):
    global _latest
    expected = os.environ.get("INGEST_TOKEN") or ""
    auth = request.headers.get("authorization", "")
    supplied = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
    if not expected or not supplied or not hmac.compare_digest(supplied.encode(), expected.encode()):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "invalid_json"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "invalid_payload"}, status_code=400)
    with _lock:
        _latest = payload
    return JSONResponse({"ok": True}, headers=NO_STORE)


def _view_only():
    return JSONResponse(
        {"error": "view_only", "detail": "Public dashboard is view-only"},
        status_code=403,
    )


@app.post("/api/auto-entry")
async def api_auto_entry(request: Request):
    return _view_only()


@app.post("/api/close-basket")
async def api_close_basket(request: Request):
    return _view_only()


@app.post("/api/timeframe")
async def api_timeframe(request: Request):
    return JSONResponse({"ok": True, "view_only": True})


@app.get("/health")
def health():
    return JSONResponse({"ok": True})
