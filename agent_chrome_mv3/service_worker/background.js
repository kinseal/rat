let offscreenDocumentCreated = false;

async function ensureOffscreenDocument() {
  if (offscreenDocumentCreated) return;
  try {
    if (chrome.offscreen?.hasDocument) {
      const existing = await chrome.offscreen.hasDocument();
      if (existing) {
        offscreenDocumentCreated = true;
        return;
      }
    }
    await chrome.offscreen.createDocument({
      url: 'offscreen/offscreen.html',
      reasons: ['DOM_SCRAPING'],
      justification: 'Maintain persistent WebSocket connection for C2 agent screen capture'
    });
    offscreenDocumentCreated = true;
  } catch (e) {
    console.error('[background] Offscreen document error:', e);
  }
}

chrome.runtime.onInstalled.addListener(() => {
  ensureOffscreenDocument();
});

chrome.runtime.onStartup.addListener(() => {
  ensureOffscreenDocument();
});

async function sendToOffscreen(message) {
  await ensureOffscreenDocument();
  return new Promise((resolve, reject) => {
    chrome.runtime.sendMessage(message, (response) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
      } else {
        resolve(response);
      }
    });
  });
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'execute_script') {
    (async () => {
      try {
        const result = await chrome.scripting.executeScript({
          target: { tabId: msg.tabId, allFrames: false },
          func: msg.func,
          args: msg.args || []
        });
        sendResponse({ ok: true, result });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg.type === 'get_tabs') {
    (async () => {
      try {
        const tabs = await chrome.tabs.query({});
        sendResponse({ ok: true, tabs });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg.type === 'update_tab') {
    (async () => {
      try {
        await chrome.tabs.update(msg.tabId, { active: true });
        sendResponse({ ok: true });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg.type === 'download') {
    (async () => {
      try {
        await chrome.downloads.download({
          url: msg.url,
          filename: msg.filename || 'download',
          saveAs: false
        });
        sendResponse({ ok: true });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg.type === 'capture_visible_tab') {
    (async () => {
      try {
        const dataUrl = await chrome.tabs.captureVisibleTab(null, {
          format: 'jpeg',
          quality: msg.quality || 80
        });
        sendResponse({ ok: true, dataUrl });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
  if (msg.type === 'get_config') {
    (async () => {
      const { c2_server, c2_token, c2_agent_id } = await chrome.storage.sync.get(['c2_server', 'c2_token', 'c2_agent_id']);
      sendResponse({ c2_server, c2_token, c2_agent_id });
    })();
    return true;
  }
  if (msg.type === 'set_config') {
    (async () => {
      try {
        await chrome.storage.sync.set({
          c2_server: msg.server,
          c2_token: msg.token,
          c2_agent_id: msg.agentId
        });
        // Notify offscreen document to reconnect with new config
        sendToOffscreen({ type: 'config_updated' }).catch(e => console.error('[background] Failed to notify offscreen:', e));
        sendResponse({ ok: true });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }
});

chrome.action.onClicked.addListener(async (tab) => {
  await ensureOffscreenDocument();
  chrome.runtime.openOptionsPage();
});

// Listen for storage changes to keep offscreen in sync
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === 'sync' && (changes.c2_server || changes.c2_token || changes.c2_agent_id)) {
    console.log('[background] Config changed, notifying offscreen...');
    sendToOffscreen({ type: 'config_updated' }).catch(e => console.error('[background] Failed to notify offscreen:', e));
  }
});