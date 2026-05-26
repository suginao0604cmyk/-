"""
iPhone Remote Control Server
Run on your PC/Mac, then open http://<your-ip>:8000 on iPhone.
"""

import asyncio
import base64
import io
import json
import time
from typing import Optional

import pyautogui
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import ImageGrab

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

app = FastAPI(title="iPhone Remote Control")

# Track last mouse position for relative movement
_last_touch: dict = {}


def _screenshot_jpeg(quality: int = 40) -> bytes:
    img = ImageGrab.grab()
    w, h = img.size
    # Downscale to reduce bandwidth
    scale = 0.4
    img = img.resize((int(w * scale), int(h * scale)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/screenshot")
async def screenshot():
    data = _screenshot_jpeg()
    return StreamingResponse(io.BytesIO(data), media_type="image/jpeg")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    screen_w, screen_h = pyautogui.size()
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            action = msg.get("action")

            if action == "move":
                # Relative trackpad movement
                dx = msg.get("dx", 0)
                dy = msg.get("dy", 0)
                sensitivity = msg.get("sensitivity", 1.5)
                x, y = pyautogui.position()
                nx = max(0, min(screen_w - 1, x + int(dx * sensitivity)))
                ny = max(0, min(screen_h - 1, y + int(dy * sensitivity)))
                pyautogui.moveTo(nx, ny, _pause=False)

            elif action == "click":
                button = msg.get("button", "left")
                pyautogui.click(button=button)

            elif action == "double_click":
                pyautogui.doubleClick()

            elif action == "right_click":
                pyautogui.rightClick()

            elif action == "scroll":
                dx = msg.get("dx", 0)
                dy = msg.get("dy", 0)
                if dy != 0:
                    pyautogui.scroll(int(-dy / 5))
                if dx != 0:
                    pyautogui.hscroll(int(-dx / 5))

            elif action == "key":
                key = msg.get("key", "")
                if key:
                    pyautogui.press(key)

            elif action == "hotkey":
                keys = msg.get("keys", [])
                if keys:
                    pyautogui.hotkey(*keys)

            elif action == "type":
                text = msg.get("text", "")
                if text:
                    pyautogui.write(text, interval=0.02)

            elif action == "screenshot":
                data = _screenshot_jpeg(quality=msg.get("quality", 40))
                await ws.send_text(json.dumps({
                    "type": "screenshot",
                    "data": "data:image/jpeg;base64," + base64.b64encode(data).decode()
                }))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WS error: {e}")


if __name__ == "__main__":
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    print(f"\n{'='*50}")
    print(f"  iPhone Remote Control Server")
    print(f"  Open on iPhone: http://{local_ip}:8000")
    print(f"{'='*50}\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)
