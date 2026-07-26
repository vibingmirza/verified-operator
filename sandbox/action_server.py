"""
Action server that runs INSIDE the sandbox container.
Exposes a small HTTP API the agent loop (running outside, in the
orchestrator) calls to see the screen and act on it.

Endpoints:
  GET  /screenshot          -> PNG bytes of current display
  POST /action               -> execute one action {type, ...params}
  GET  /health                -> liveness check
"""
import base64
import io
import os
import subprocess
import time
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Sandbox Action Server")

DISPLAY = os.environ.get("DISPLAY", ":99")
SCREENSHOT_DIR = "/app/screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DISPLAY"] = DISPLAY
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=15)


class ActionRequest(BaseModel):
    type: str                       # click | double_click | type | key | scroll | move | drag
    x: Optional[int] = None
    y: Optional[int] = None
    x2: Optional[int] = None
    y2: Optional[int] = None
    text: Optional[str] = None
    key: Optional[str] = None
    amount: Optional[int] = None     # scroll amount, positive = down


@app.get("/health")
def health():
    return {"status": "ok", "display": DISPLAY}


@app.get("/screenshot")
def screenshot():
    """Capture the current display and return as base64 PNG."""
    path = f"{SCREENSHOT_DIR}/frame_{int(time.time() * 1000)}.png"
    result = run(["scrot", "-o", path])
    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=f"scrot failed: {result.stderr}")
    with open(path, "rb") as f:
        data = f.read()
    return {
        "image_base64": base64.b64encode(data).decode("utf-8"),
        "path": path,
    }


@app.post("/action")
def action(req: ActionRequest):
    """Execute a single UI action via xdotool."""
    t = req.type

    if t == "click":
        run(["xdotool", "mousemove", str(req.x), str(req.y)])
        result = run(["xdotool", "click", "1"])
    elif t == "double_click":
        run(["xdotool", "mousemove", str(req.x), str(req.y)])
        result = run(["xdotool", "click", "--repeat", "2", "1"])
    elif t == "right_click":
        run(["xdotool", "mousemove", str(req.x), str(req.y)])
        result = run(["xdotool", "click", "3"])
    elif t == "move":
        result = run(["xdotool", "mousemove", str(req.x), str(req.y)])
    elif t == "type":
        result = run(["xdotool", "type", "--delay", "30", req.text or ""])
    elif t == "key":
        result = run(["xdotool", "key", req.key or ""])
    elif t == "scroll":
        # amount positive = scroll down, negative = scroll up
        button = "5" if (req.amount or 0) > 0 else "4"
        clicks = abs(req.amount or 1)
        result = run(["xdotool", "click", "--repeat", str(clicks), button])
    elif t == "drag":
        run(["xdotool", "mousemove", str(req.x), str(req.y)])
        run(["xdotool", "mousedown", "1"])
        run(["xdotool", "mousemove", str(req.x2), str(req.y2)])
        result = run(["xdotool", "mouseup", "1"])
    else:
        raise HTTPException(status_code=400, detail=f"unknown action type: {t}")

    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=f"xdotool failed: {result.stderr}")

    return {"status": "ok", "action": t}


@app.post("/navigate")
def navigate(url: str):
    """Convenience endpoint: focus chromium and go to a URL via keyboard (Ctrl+L)."""
    run(["xdotool", "search", "--name", "Chromium", "windowactivate"])
    run(["xdotool", "key", "ctrl+l"])
    run(["xdotool", "type", "--delay", "20", url])
    run(["xdotool", "key", "Return"])
    return {"status": "ok", "url": url}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
