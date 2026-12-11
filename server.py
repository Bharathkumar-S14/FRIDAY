# server.py
# Serves the dashboard and its live state.

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import ui_state

app = FastAPI()


@app.get("/api/state")
def api_state():
    return ui_state.snapshot()


@app.get("/api/demo/{state}")
def demo(state: str):
    # Temporary test route: lets us change the state from the browser.
    ui_state.set_state(state)
    ui_state.add_message("friday", f"Demo state: {state}")
    return {"ok": True}


app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "frontend", html=True),
    name="frontend",
)