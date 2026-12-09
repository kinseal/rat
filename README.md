# RAT — Remote Administration Tool

Multi-platform C2 framework with Python agents (Windows/Linux/macOS), Chrome extensions (MV3/MV2), and a FastAPI operator UI.

## Architecture

```
┌─────────────┐     WebSocket      ┌─────────────┐     WebSocket      ┌─────────────┐
│   Agent     │ ◄─────────────────► │   Server    │ ◄─────────────────► │  Operator   │
│  (implants) │   ws://host:8080/ws │  (C2)       │   ws://host:8080/op │   (UI)      │
└─────────────┘                     └─────────────┘                     └─────────────┘
       ▲                                    ▲                                    ▲
       │                                    │                                    │
       ▼                                    ▼                                    ▼
Python/Chrome                    FastAPI + uvicorn                        Browser UI
Windows/Linux/macOS              Token auth                              Canvas + WS
Chrome MV3/MV2                   Binary frame relay
```

**Transport:** Agents dial OUT to `ws://host:8080/ws` (or `wss://` for TLS). Hello frame contains auth token. Reconnection: exponential backoff 1s→60s ±20% jitter.

**Framing:** Text frames = JSON `{op, id, args}`. Binary frames = 4-byte big-endian frame ID + raw JPEG.

## Quick Start (Linux)

```bash
# 1. Clone and enter
git clone https://github.com/kinseal/rat.git
cd rat

# 2. Start server
python3 server/main.py
# Output shows: Token: <TOKEN> (save this)

# 3. Open operator UI
# Browser → http://localhost:8080

# 4. Run agent (separate terminal)
./dist/rat_agent --token <TOKEN> --id myagent
# Or from source:
python3 agent_python/agent.py --token <TOKEN> --id myagent

# 5. In UI: Click implant → "Attach" → use toolbar / panels
```

## Components

### Server (`server/main.py`)
- **Routes:** `GET /` (UI), `GET /implants`, `WS /ws` (agents), `WS /op` (operators)
- **Auth:** Token in `server/token.txt` (auto-generated on first run)
- **Run:** `python3 server/main.py` (listens on `0.0.0.0:8080`)

### Python Agent (`agent_python/agent.py`)
**Capabilities (18 ops):**
| Category | Operations |
|----------|------------|
| System | `ping`, `info`, `monitors` |
| Screen | `stream` (JPEG @ fps/quality), `stop_stream` |
| Input | `mouse`, `click`, `scroll`, `key`, `special` |
| Shell | `shell` (25s timeout, 20KB truncate), `cd`, `ls` |
| Files | `get` (256KB chunks), `put` (base64), `rm` |
| Clipboard | `clip_get`, `clip_set` |
| Browser | `tabs`, `focus` (stub — not implemented) |

**Flags:**
```
--host HOST       Default: localhost
--port PORT       Default: 8080
--token TOKEN     Required (from server/token.txt)
--id ID           Optional (auto-generated)
--delay SEC       Optional delay before connect
--install         Install persistence + re-exec from install dir
```

**Persistence (`--install`):**
| OS | Mechanism |
|----|-----------|
| Linux | systemd user unit (`~/.config/systemd/user/edge-update.service`) + autostart desktop (`~/.config/autostart/edge-update.desktop`) |
| Windows | `HKCU\Run` + startup folder shortcut |
| macOS | `~/Library/LaunchAgents/com.microsoft.edgeupdate.plist` |

Installs as `msedgeupdate` (or `msedgeupdate.exe` on Windows) to `~/.local/bin` / `%LOCALAPPDATA%\Microsoft\EdgeUpdate`.

### Chrome MV3 Extension (`agent_chrome_mv3/`)
**Architecture:**
- **Service Worker** (`service_worker/background.js`) — Chrome APIs only (tabs, clipboard, runtime). No WebSocket (SW sleeps).
- **Offscreen Document** (`offscreen/offscreen.js`) — Persistent WebSocket to C2, screen capture via `chrome.tabCapture`.
- **Content Script** (`content_script/content.js`) — Keyboard capture (`keydown` listener), forwards to SW.
- **Options Page** (`options/options.html`) — Configure C2 URL + token, saved to `chrome.storage.sync`.

**Load:** Chrome → `chrome://extensions` → Developer mode → "Load unpacked" → select `agent_chrome_mv3/`.

**Constraints:** captureVisibleTab ≤2fps, no system-wide keys, no shell, no file access.

### Chrome MV2 Extension (`agent_chrome_mv2/`)
- **Background Page** (`background/background.html+js`) — Persistent, WebSocket + Chrome APIs in one context.
- **Content Script** + **Options** same as MV3.
- Target: Chrome 76–87 (legacy).

## Building from Source

### Linux (glibc) — Tested
```bash
cd packaging
pyinstaller agent.spec --clean
# Output: packaging/dist/rat_agent (18MB)
```

### Linux (musl static) — Requires Alpine/musllinux
```bash
# In Alpine container:
apk add python3 py3-pip musl-dev gcc
pip install pyinstaller websockets pillow mss screeninfo pynput pyperclip
pyinstaller agent_linux_musl.spec --clean
```

### Windows — Use GitHub Actions (free)
1. Push to GitHub (repo already has workflow)
2. GitHub → Actions → "Build Windows Agent" → Run workflow
3. Download `msedgeupdate.exe` from artifacts

**Or build locally on Windows:**
```cmd
pip install pyinstaller websockets pillow mss screeninfo pynput pyperclip
pyinstaller packaging/agent_windows.spec --clean
# Output: packaging/dist/msedgeupdate.exe
```

### macOS — Build on macOS host
```bash
pip install pyinstaller websockets pillow mss screeninfo pynput pyperclip
pyinstaller packaging/agent_macos.spec --clean
# Output: packaging/dist/msedgeupdate (universal2, ad-hoc signed)
```

### Crostini .deb (ChromeOS Linux)
```bash
cd packaging
./build_crostini_deb.sh
# Output: packaging/dist/rat-agent_1.0.0_amd64.deb
# Install: sudo dpkg -i rat-agent_1.0.0_amd64.deb
# Enable: systemctl --user enable --now edge-update.service
# (Edit token/ID in /lib/systemd/user/edge-update.service first)
```

## Operator UI Guide

Open `http://<server-ip>:8080` in browser.

### Implant List (left sidebar)
- Shows all connected implants: ID, OS/arch, connected time, streaming status
- Click **"Attach"** to select an implant

### Screen Canvas (center)
- Live JPEG stream when `stream` active
- **Toolbar:** Start/Stop Stream, FPS/Quality sliders, Fullscreen
- **Click/drag** on canvas → sends normalized `mouse` + `click` coordinates

### Terminal Panel (bottom)
- `shell` command input → shows stdout/stderr/exit_code
- Persistent `cwd` per implant (tracked server-side)

### Files Panel (right)
- `ls` current directory → click folders to `cd`, files to `get`
- `put`: Click "Upload" → selects file → chunked base64 upload
- `rm`: Right-click → "Delete"

### Clipboard Panel
- "Get" → `clip_get` → shows text
- "Set" → input → `clip_set`

### Tabs Panel (Chrome implants only)
- Lists browser tabs → click to `focus`
- Not implemented for Python agents

## Protocol Reference

**Agent → Server (text):**
```json
{"op": "hello", "id": "1", "args": {"token": "...", "id": "agent1", "info": {}, "monitors": [], "cwd": "/"}}
{"op": "ping", "id": "2", "args": {}}
{"op": "shell", "id": "3", "args": {"cmd": "whoami", "timeout": 25}}
```

**Server → Agent (text):**
```json
{"op": "shell", "id": "3", "args": {"cmd": "whoami", "timeout": 25}}
```

**Agent → Server (result):**
```json
{"id": "3", "ok": true, "stdout": "user\n", "stderr": "", "exit_code": 0}
```

**Binary (screen):**
```
[4-byte BE frame_id][JPEG bytes...]
```

## TLS / Production Hardening

1. **TLS termination:** Run behind nginx/Caddy with cert:
   ```nginx
   server {
       listen 443 ssl;
       location /ws { proxy_pass http://localhost:8080; proxy_http_version 1.1; proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade"; }
       location /op { proxy_pass http://localhost:8080; proxy_http_version 1.1; proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade"; }
       location / { proxy_pass http://localhost:8080; }
   }
   ```
   Agents connect to `wss://your.domain/ws`, operators to `wss://your.domain/op`.

2. **Token rotation:** Replace `server/token.txt` → restart server. Agents reconnect with new token (if updated) or fail auth.

3. **Firewall:** Only expose 443 (TLS). Block 8080 externally.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `address already in use` | `pkill -9 -f "uvicorn.*main"` then restart |
| Agent connects but no hello_ack | Check token matches `server/token.txt` exactly |
| Screen stream shows black | X11: ensure `$DISPLAY` set. Wayland: use `mss` with `GDK_BACKEND=x11` |
| Input (mouse/click) not working | Linux: needs X11 + uinput permissions. Wayland: not supported by pynput |
| `clip_get`/`clip_set` fails | Linux: install `xclip` or `wl-copy`/`wl-paste` |
| PyInstaller "Event loop stopped" | Fixed in agent.py — uses manual event loop, disables signals in frozen mode |
| Single-instance lock blocks start | Remove `/tmp/rat_agent_<user>.lock` |
| Chrome MV3 offscreen doc closes | Keep offscreen document alive: `chrome.offscreen.createDocument` + `window.addEventListener('beforeunload', e => e.preventDefault())` |

## File Tree

```
rat/
├── server/
│   ├── main.py          # FastAPI C2 server
│   ├── ui.html          # Single-file operator UI
│   └── token.txt        # Auth token (auto-generated)
├── agent_python/
│   ├── agent.py         # Full Python agent (~750 lines)
│   └── test_agent.py    # Throwaway test script
├── agent_chrome_mv3/    # Chrome MV3 extension
│   ├── manifest.json
│   ├── service_worker/background.js
│   ├── offscreen/offscreen.html + offscreen.js
│   ├── content_script/content.js
│   └── options/options.html + options.js
├── agent_chrome_mv2/    # Chrome MV2 extension (legacy)
│   ├── manifest.json
│   ├── background/background.html + background.js
│   ├── content_script/content.js
│   └── options/options.html + options.js
├── packaging/
│   ├── agent.spec               # Linux glibc
│   ├── agent_windows.spec       # Windows x64/arm64
│   ├── agent_macos.spec         # macOS universal2
│   ├── agent_linux_musl.spec    # Linux musl (needs Alpine)
│   ├── build_crostini_deb.sh    # Crostini .deb builder
│   └── dist/                    # Built artifacts
├── .github/workflows/build-windows.yml  # GitHub Actions Windows build
├── SPEC.md              # Full technical specification
├── VERIFY.md            # Gate 7 verification matrix (observed results)
└── README.md            # This file
```

## License

Internal use only. Unauthorized deployment to systems you don't own/control is illegal.