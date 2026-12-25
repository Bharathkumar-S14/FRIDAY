# server.py
# Serves the dashboard, live state and the typed chat box. Local only.

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import overview_data
import system_data
import ui_state
from dashboard_data import today_data
from tools.privacy import is_private

app = FastAPI()

HOSTS = {"localhost:8000", "127.0.0.1:8000"}
ORIGINS = {"http://localhost:8000", "http://127.0.0.1:8000"}

_brain = None
_brain_lock = threading.Lock()
_chat_lock = threading.Lock()


def _check_host(request: Request):
    if request.headers.get("host", "") not in HOSTS:
        raise HTTPException(status_code=403, detail="Forbidden")


def _check_post(request: Request):
    _check_host(request)
    if request.headers.get("origin") not in ORIGINS:
        raise HTTPException(status_code=403, detail="Forbidden")


def _get_brain():
    global _brain
    with _brain_lock:
        if _brain is None:
            from brain.model import FridayBrain

            _brain = FridayBrain()
        return _brain


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ModelIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class FlagIn(BaseModel):
    enabled: bool


@app.get("/api/state")
def api_state(request: Request):
    _check_host(request)
    return ui_state.snapshot()


@app.get("/api/today")
def api_today(request: Request):
    _check_host(request)
    return today_data()


@app.get("/api/overview")
def api_overview(request: Request):
    _check_host(request)
    return overview_data.overview()


@app.post("/api/chat")
def api_chat(body: ChatIn, request: Request):
    _check_post(request)
    text = body.text.strip()

    if not text:
        raise HTTPException(status_code=400, detail="Empty message")

    with _chat_lock:
        ui_state.add_message("you", text)
        ui_state.set_state("thinking")

        try:
            reply = _get_brain().chat(text)
        except Exception:
            reply = "Sir, something went wrong with that request."

        if is_private():
            ui_state.add_message("friday", "(private reply, not shown)")
        else:
            ui_state.add_message("friday", reply)

        ui_state.set_state("standby")

    return {"ok": True}


@app.post("/api/listen")
def api_listen(request: Request):
    _check_post(request)
    return {"ok": overview_data.listen_now()}


@app.get("/api/system")
def api_system(request: Request):
    _check_host(request)
    return system_data.status()


@app.get("/api/login")
def api_login_get(request: Request):
    _check_host(request)
    return {"enabled": system_data.login_item_enabled()}


@app.post("/api/login")
def api_login_set(body: FlagIn, request: Request):
    _check_post(request)
    return {"enabled": system_data.set_login_item(body.enabled)}


@app.post("/api/mic")
def api_mic(body: FlagIn, request: Request):
    _check_post(request)
    return {"enabled": system_data.set_mic(body.enabled)}


@app.post("/api/model")
def api_model(body: ModelIn, request: Request):
    _check_post(request)
    return system_data.choose_model(body.name)


app.mount(
    "/",
    StaticFiles(directory=Path(__file__).resolve().parent / "frontend",
                html=True),
    name="frontend",
)