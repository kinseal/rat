# RAT Specification — Multi-Platform Agent & C2 Server

## 1. Transport

- **Agent dials OUT** to `ws(s)://host/ws`. Agents never bind ports.
- **Auth token** in the hello frame (first frame after WebSocket upgrade).
- **Reconnect forever**: exponential backoff 1s → 2s → 4s → 8s → 16s → 32s → 60s (cap), with ±20% jitter.
- **WS read loop never blocks**. Capture/input runs in separate thread (Python) or timer (JS).
- **Never log the token**.

## 2. Framing

| Frame Type | Format |
|------------|--------|
| Text | JSON: `{"op": string, "id": string, "args": object}` |
| Binary | 4-byte big-endian frame ID (uint32) + raw JPEG (screen only) |

- Every command returns a result within **30s** or the server times out.
- Binary frames carry only screen JPEG payloads.

## 3. Protocol Operations

Identical names on every platform. Browser agents implement a documented subset and must return `{"ok": false, "error": "unsupported"}` for ops they cannot do. **Never silently no-op.**

| Op | Args | Returns |
|----|------|---------|
| `ping` | `{}` | `{"ok": true}` |
| `info` | `{}` | `{"os": string, "arch": string, "hostname": string, "username": string, "pid": int, "cwd": string}` |
| `monitors` | `{}` | `{"monitors": [{"id": int, "x": int, "y": int, "width": int, "height": int, "scale": float}]}` |
| `stream` | `{"monitor": int?, "fps": int?, "quality": int?}` | `{"ok": true}` — starts binary JPEG frames |
| `stop_stream` | `{}` | `{"ok": true}` |
| `mouse` | `{"x": float, "y": float, "monitor": int?}` | `{"ok": true}` — normalized 0..1 |
| `click` | `{"x": float, "y": float, "button": "left"\|"right"\|"middle", "count": int, "monitor": int?}` | `{"ok": true}` |
| `scroll` | `{"x": float, "y": float, "dx": int, "dy": int, "monitor": int?}` | `{"ok": true}` |
| `key` | `{"key": string, "down": bool}` | `{"ok": true}` — printable keys |
| `special` | `{"key": string, "down": bool}` | `{"ok": true}` — modifiers, arrows, function keys |
| `shell` | `{"cmd": string, "timeout": int?}` | `{"ok": bool, "stdout": string, "stderr": string, "exit_code": int}` |
| `cd` | `{"path": string}` | `{"ok": bool, "cwd": string}` |
| `ls` | `{"path": string?}` | `{"ok": bool, "entries": [{"name": string, "type": "file"\|"dir"\|"symlink", "size": int, "mode": string}]}` |
| `get` | `{"path": string, "offset": int, "length": int?}` | `{"ok": bool, "data": string (base64), "eof": bool}` |
| `put` | `{"path": string, "offset": int, "data": string (base64), "eof": bool}` | `{"ok": bool}` |
| `rm` | `{"path": string}` | `{"ok": bool}` |
| `clip_get` | `{}` | `{"ok": bool, "text": string}` |
| `clip_set` | `{"text": string}` | `{"ok": bool}` |
| `tabs` | `{}` | `{"ok": bool, "tabs": [{"id": int, "url": string, "title": string, "active": bool}]}` |
| `focus` | `{"tab_id": int}` | `{"ok": bool}` |

**Chunked file transfer**: `get`/`put` use 256KB chunks with `offset` and `eof`.

**Shell**: 25s timeout, truncate output to 20KB, persist `cwd` across calls.

## 4. Target Matrix — Build Artifacts

| Platform | Architectures | Baseline | Notes |
|----------|---------------|----------|-------|
| **Windows** | x64, arm64 | Win10 / Win11 | Win7/8 fallback: Python 3.8 build (EOL upstream, document only) |
| **Linux** | x64, arm64 | glibc 2.28+ (Debian 10 / Ubuntu 20.04) | musl static build for old/odd distros |
| **macOS** | universal2 | 10.15+ | Unsigned — document Gatekeeper bypass (`xattr -d com.apple.quarantine`) |
| **ChromeOS (A)** | — | — | Unpacked Chrome extension MV3 + MV2 fallback (ChromeOS 76-87) |
| **ChromeOS (B)** | x64, arm64 | — | Crostini `.deb` — reuses Linux agent |

## 5. Browser Agent Constraints (Hard Limits)

- **captureVisibleTab**: capped at 2 calls/sec, needs window focused → ~2fps max.
- **desktopCapture**: can exceed 2fps but requires one user gesture.
- **MV3 service workers sleep** → WebSocket held in **offscreen document**, not service worker. Service worker handles `chrome.*` calls only.
- **System-wide keystrokes impossible** from extension. Content script captures keys **inside focused tab only**.
- **No shell**. Ops reduce to: `tabs`, `focus`, `screenshot`, `keys`, `clip_get`, `clip_set`, `download`, `upload`.

### Chrome Extension Architecture

| Component | MV3 | MV2 Fallback |
|-----------|-----|--------------|
| WebSocket | Offscreen document | Background page |
| chrome.* calls | Service worker | Background page |
| Key capture | Content script | Content script |
| Permissions | `host_permissions` + `service_worker` | `host_permissions` (no SW) |

**Required permissions**: `tabs`, `scripting`, `activeTab`, `storage`, `clipboardRead`, `clipboardWrite`, `downloads`, `desktopCapture`. Host permission on C2 origin.

## 6. Server (C2)

- **Stack**: FastAPI + uvicorn.
- **Routes**:
  - `GET /` → Operator UI (single HTML file, no framework, no build step)
  - `GET /implants` → JSON list
  - `WS /op` → Operator socket
  - `WS /ws` → Agent socket
- **Token**: generated into `server/token.txt` on first run. Agent hello must match or socket closes with `4001`.
- **Operator protocol**: attach to one implant at a time. Binary frames forward only to operators attached to that implant. Command futures with 30s timeout. Online/offline events broadcast to operators.

### Operator UI Components

- Implant list with online state
- Canvas blitting incoming JPEG
- Click/wheel/key handlers sending **normalized 0..1 coordinates**
- Terminal pane
- File browser
- Clipboard box
- Tab list (browser agents)

## 7. Python Agent Implementation Details

### DPI Awareness (Windows)
```python
# At startup, before any coordinates
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_DPI_AWARE_V2
except AttributeError:
    ctypes.windll.user32.SetProcessDPIAware()  # Fallback
```

### Screen Capture
- Library: `mss`
- Grab raw buffer → `Image.frombytes(..., "raw", "BGRX")` → JPEG
- Cap width at 1600px
- Binary frame: 4-byte big-endian frame counter (uint32) + JPEG bytes

### Input
- Library: `pynput`
- Coordinates arrive normalized (0..1) → multiply by `GetSystemMetrics(SM_CXSCREEN)` / `SM_CYSCREEN`

### Shell
- `asyncio.create_subprocess_shell(cmd, ..., creationflags=CREATE_NO_WINDOW)`
- 25s timeout
- Truncate stdout/stderr to 20KB each
- Persist `cwd` across calls

### Files
- Chunked `get`/`put` at 256KB with `offset` and `eof`
- Base64 in JSON frames

### Persistence

| Platform | Mechanism |
|----------|-----------|
| **Windows** | HKCU `Run` key (no admin) + `ONLOGON` scheduled task → both point to copy in `%LOCALAPPDATA%\Microsoft\EdgeUpdate\` |
| **Linux** | `systemd --user` unit + `~/.config/autostart/*.desktop` |
| **macOS** | `~/Library/LaunchAgents/*.plist` |

### Single Instance
- Windows: named mutex (`CreateMutex`)
- POSIX: lockfile (`flock` on `~/.rat.lock`)

### Boot Storm Mitigation
- `--delay N` flag: sleep N seconds before connecting

### Install Flag
- `--install`: performs copy to persistence location + registers both persistence mechanisms

## 8. Chrome Agent Implementation Details

### Shared Transport Layer
- Identical WebSocket framing + protocol ops
- Reconnect logic shared

### MV3 (Primary)
- **Offscreen document**: holds WebSocket, runs capture loop
- **Service worker**: handles `chrome.*` API calls (tabs, scripting, clipboard, downloads, desktopCapture)
- **Content script**: injected into active tab, captures keydown/keyup, sends to offscreen doc via `chrome.runtime.sendMessage`
- **Options page**: UI for C2 URL + token entry (stored in `chrome.storage.sync`)

### MV2 Fallback (ChromeOS 76-87)
- **Background page**: holds WebSocket + all `chrome.*` calls
- Same content script for keys
- Same options page
- Manifest uses `background.page` + `host_permissions`

### Ops Implemented
| Op | Implementation |
|----|----------------|
| `tabs` | `chrome.tabs.query({})` |
| `focus` | `chrome.tabs.update(id, {active: true})` |
| `screenshot` | `chrome.tabs.captureVisibleTab(null, {format: "jpeg", quality: 80})` — throttled to 2/s |
| `key` | Content script dispatches `KeyboardEvent` on `document.activeElement` |
| `clip_get` | `navigator.clipboard.readText()` (needs clipboardRead) |
| `clip_set` | `navigator.clipboard.writeText()` |
| `download` | `chrome.downloads.download({url: dataUrl, filename: ...})` |
| `upload` | Inject `<input type="file">`, click, read as data URL, send via `put` |

### Minimum Chrome Versions
- **MV3**: Chrome 88+ (offscreen documents), Chrome 109+ (offscreen documents stable)
- **MV2**: Chrome 76-87 (MV2 deprecated in 88, removed in 115)

## 9. Packaging

| Platform | Tool | Flags |
|----------|------|-------|
| All Python | PyInstaller | `--onefile --noconsole --noupx` |
| macOS | PyInstaller | `universal2` build, ad-hoc codesign (`codesign -s -`) |
| Linux glibc | PyInstaller | Standard |
| Linux musl | PyInstaller | `--target-arch` + musl toolchain |
| Crostini | `dpkg-deb` | Drops binary, installs systemd unit |
| Windows | PyInstaller | Document SmartScreen + Defender false positive, exclusion fix |

## 10. Gate Definitions

| Gate | Criteria |
|------|----------|
| **GATE 1** | Phase 1 hardening checklist all pass |
| **GATE 2** | `SPEC.md` complete + target × capability table shown |
| **GATE 3** | Server running, throwaway Python agent connects, ping/pong works, live screen frame in browser, server killed mid-session → agent reconnects unaided |
| **GATE 4** | Python agent built + smoke tested on every reachable platform: connect, shell, ls, screen frame, click lands at 150% scaling, survives reboot, survives 2-min server outage |
| **GATE 5** | Chrome agent loaded on real Chrome, screenshot + keystroke through, minimum Chrome version stated per variant |
| **GATE 6** | All packaging artifacts produced |
| **GATE 7** | `VERIFY.md` filled with observed results (not intentions) |

---

## Target × Capability Table

| Capability | Windows x64 | Windows arm64 | Linux x64 glibc | Linux arm64 glibc | Linux x64 musl | Linux arm64 musl | macOS universal2 | ChromeOS MV3 | ChromeOS MV2 | Crostini .deb |
|------------|-------------|---------------|-----------------|-------------------|----------------|------------------|------------------|--------------|--------------|---------------|
| `ping` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `info` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅* | ✅* | ✅ |
| `monitors` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `stream` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ~2fps | ~2fps | ✅ |
| `mouse` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `click` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `scroll` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `key` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Tab only | Tab only | ✅ |
| `special` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Tab only | Tab only | ✅ |
| `shell` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `cd` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `ls` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `get` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `put` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Download | Download | ✅ |
| `rm` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| `clip_get` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `clip_set` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `tabs` | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ |
| `focus` | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ |
| Persistence | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Extension install | Extension install | ✅ |
| Single instance | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | N/A | N/A | ✅ |

* Browser `info` returns subset: `os`, `arch`, `hostname` (from `navigator`), `username` (unavailable → empty).