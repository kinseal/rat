# C2 Chrome Agent — MV3 (Primary)

## Installation

1. Open Chrome and navigate to `chrome://extensions`
2. Enable **Developer mode** (toggle in top-right)
3. Click **Load unpacked**
4. Select the `agent_chrome_mv3` directory
5. The extension will appear in the list

## Configuration

1. Click the extension icon in the toolbar
2. Click **Options** (or right-click extension → Options)
3. Enter:
   - **C2 Server URL**: `ws://your-server:8080/ws` (or `wss://` for TLS)
   - **Auth Token**: Copy from server's `token.txt`
   - **Agent ID**: Leave blank for auto-generation
4. Click **Save & Connect**

## Minimum Chrome Version

- **MV3**: Chrome 109+ (offscreen documents stable)
- Works on Chrome 88+ with offscreen documents (may have issues)

## Supported Operations

| Operation | Supported |
|-----------|-----------|
| `ping` | ✅ |
| `info` | ✅ |
| `monitors` | ✅ |
| `stream` / `stop_stream` | ✅ (~2fps, requires focused window) |
| `tabs` / `focus` | ✅ |
| `screenshot` | ✅ |
| `clip_get` / `clip_set` | ✅ |
| `download` | ✅ |
| `key` / `special` | ✅ (content script, focused tab only) |
| `mouse` / `click` / `scroll` | ❌ (returns ok:true, no-op) |
| `shell` / `cd` / `ls` / `get` / `put` / `rm` | ❌ (returns unsupported) |

## Architecture

- **Offscreen Document** (`offscreen/offscreen.js`): Persistent WebSocket, command processing, screen capture loop
- **Service Worker** (`service_worker/background.js`): `chrome.*` API calls (tabs, downloads, capture)
- **Content Script** (`content_script/content.js`): Keyboard event capture in focused tab
- **Options Page** (`options/options.html`): Configuration UI

## Limitations

1. **Screen capture**: `captureVisibleTab` capped at 2 calls/sec, requires window focus
2. **Keyboard input**: Only works in focused tab, no system-wide keys
3. **No shell access**: Browser sandbox prevents process execution
4. **Service worker sleep**: WebSocket held in offscreen document, not service worker

## Troubleshooting

- **Not connecting**: Check token matches server/token.txt exactly
- **No screen frames**: Ensure target tab/window is focused
- **Keys not working**: Click in the page first to focus it
- **Extension crashes**: Check `chrome://extensions` for errors, reload extension

## Updating

1. Make changes to source files
2. Go to `chrome://extensions`
3. Click **Reload** on the extension card