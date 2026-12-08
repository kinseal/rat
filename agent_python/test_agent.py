#!/usr/bin/env python3
"""
Throwaway Python agent for GATE 3 testing.
Connects to C2, responds to ping, sends screen frames.
Reconnects forever with exponential backoff.
"""

import asyncio
import json
import uuid
import platform
import socket
import os
import base64
import struct
import sys
import random

try:
    import websockets
except ImportError:
    print("Installing websockets...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "websockets"])
    import websockets

try:
    from PIL import Image
    import mss
except ImportError:
    print("Installing mss, pillow...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "mss", "pillow"])
    from PIL import Image
    import mss

import ctypes
import ctypes.wintypes

# DPI Awareness for Windows
if platform.system() == "Windows":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except AttributeError:
        ctypes.windll.user32.SetProcessDPIAware()


def get_monitors():
    """Return monitor info list."""
    monitors = []
    if platform.system() == "Windows":
        try:
            from screeninfo import get_monitors as get_monitors_si
            for i, m in enumerate(get_monitors_si()):
                monitors.append({
                    "id": i,
                    "x": m.x,
                    "y": m.y,
                    "width": m.width,
                    "height": m.height,
                    "scale": 1.0
                })
        except ImportError:
            user32 = ctypes.windll.user32
            w = user32.GetSystemMetrics(0)
            h = user32.GetSystemMetrics(1)
            monitors.append({"id": 0, "x": 0, "y": 0, "width": w, "height": h, "scale": 1.0})
    else:
        try:
            from screeninfo import get_monitors as get_monitors_si
            for i, m in enumerate(get_monitors_si()):
                monitors.append({
                    "id": i,
                    "x": m.x,
                    "y": m.y,
                    "width": m.width,
                    "height": m.height,
                    "scale": 1.0
                })
        except ImportError:
            monitors.append({"id": 0, "x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0})
    return monitors


def get_info():
    return {
        "os": platform.system().lower(),
        "arch": platform.machine().lower(),
        "hostname": socket.gethostname(),
        "username": os.getenv("USER") or os.getenv("USERNAME") or "unknown",
        "pid": os.getpid(),
        "cwd": os.getcwd()
    }


async def capture_screen(monitor_idx=0, max_width=1600, quality=80):
    """Capture screen and return JPEG bytes."""
    with mss.mss() as sct:
        monitors = sct.monitors
        if monitor_idx + 1 >= len(monitors):
            monitor_idx = 0
        mon = monitors[monitor_idx + 1]
        img = sct.grab(mon)
        pil_img = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
        if pil_img.width > max_width:
            ratio = max_width / pil_img.width
            pil_img = pil_img.resize((max_width, int(pil_img.height * ratio)), Image.LANCZOS)
        from io import BytesIO
        buf = BytesIO()
        pil_img.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()


async def run_agent(uri, token, agent_id):
    """Run a single connection attempt."""
    print(f"Connecting to {uri}...")
    try:
        async with websockets.connect(uri) as ws:
            # Send hello (no response expected)
            hello = {
                "op": "hello",
                "id": str(uuid.uuid4()),
                "args": {
                    "token": token,
                    "id": agent_id,
                    "info": get_info(),
                    "monitors": get_monitors(),
                    "cwd": os.getcwd()
                }
            }
            await ws.send(json.dumps(hello))
            print("Sent hello")

            streaming = False
            stream_task = None
            frame_counter = 0

            async def stream_loop(ws, monitor_idx, fps, quality):
                nonlocal frame_counter
                interval = 1.0 / fps
                while streaming:
                    start = asyncio.get_event_loop().time()
                    try:
                        jpeg = await capture_screen(monitor_idx, 1600, quality)
                        frame_data = struct.pack(">I", frame_counter & 0xFFFFFFFF) + jpeg
                        await ws.send(frame_data)
                        frame_counter += 1
                    except Exception as e:
                        print(f"Stream error: {e}")
                    elapsed = asyncio.get_event_loop().time() - start
                    await asyncio.sleep(max(0, interval - elapsed))

            while True:
                try:
                    msg = await ws.recv()
                except websockets.ConnectionClosed:
                    print("Connection closed")
                    return False  # Signal to reconnect

                if isinstance(msg, bytes):
                    continue

                try:
                    data = json.loads(msg)
                except json.JSONDecodeError:
                    continue

                op = data.get("op")
                msg_id = data.get("id")
                args = data.get("args", {})

                if op == "ping":
                    await ws.send(json.dumps({"id": msg_id, "ok": True}))

                elif op == "info":
                    await ws.send(json.dumps({"id": msg_id, "ok": True, **get_info()}))

                elif op == "monitors":
                    await ws.send(json.dumps({"id": msg_id, "ok": True, "monitors": get_monitors()}))

                elif op == "stream":
                    if streaming:
                        await ws.send(json.dumps({"id": msg_id, "ok": False, "error": "already streaming"}))
                    else:
                        monitor_idx = args.get("monitor", 0)
                        fps = args.get("fps", 10)
                        quality = args.get("quality", 80)
                        streaming = True
                        stream_task = asyncio.create_task(stream_loop(ws, monitor_idx, fps, quality))
                        await ws.send(json.dumps({"id": msg_id, "ok": True}))

                elif op == "stop_stream":
                    streaming = False
                    if stream_task:
                        stream_task.cancel()
                        try:
                            await stream_task
                        except asyncio.CancelledError:
                            pass
                    await ws.send(json.dumps({"id": msg_id, "ok": True}))

                else:
                    await ws.send(json.dumps({"id": msg_id, "ok": False, "error": "unsupported"}))
    except Exception as e:
        print(f"Connection error: {e}")
        return False
    return True


async def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--token", required=True)
    parser.add_argument("--id", default=None)
    args = parser.parse_args()

    uri = f"ws://{args.host}:{args.port}/ws"
    agent_id = args.id or str(uuid.uuid4())[:8]

    backoff = 1.0
    max_backoff = 60.0

    while True:
        should_reconnect = await run_agent(uri, args.token, agent_id)
        if not should_reconnect:
            jitter = random.uniform(-0.2, 0.2) * backoff
            wait = min(backoff + jitter, max_backoff)
            print(f"Reconnecting in {wait:.1f}s...")
            await asyncio.sleep(wait)
            backoff = min(backoff * 2, max_backoff)
        else:
            break


if __name__ == "__main__":
    asyncio.run(main())