const serverInput = document.getElementById('server');
const tokenInput = document.getElementById('token');
const agentIdInput = document.getElementById('agentId');
const saveBtn = document.getElementById('save');
const disconnectBtn = document.getElementById('disconnect');
const statusDiv = document.getElementById('status');

async function loadConfig() {
  const { c2_server, c2_token, c2_agent_id } = await chrome.storage.sync.get(['c2_server', 'c2_token', 'c2_agent_id']);
  serverInput.value = c2_server || 'ws://localhost:8080/ws';
  tokenInput.value = c2_token || '';
  agentIdInput.value = c2_agent_id || '';
}

function showStatus(message, isError = false) {
  statusDiv.textContent = message;
  statusDiv.className = isError ? 'error' : 'success';
}

saveBtn.addEventListener('click', async () => {
  const server = serverInput.value.trim();
  const token = tokenInput.value.trim();
  const agentId = agentIdInput.value.trim() || 'cr_' + Math.random().toString(36).substring(2, 10);

  if (!server || !token) {
    showStatus('Server URL and token are required', true);
    return;
  }

  try {
    await chrome.storage.sync.set({ c2_server: server, c2_token: token, c2_agent_id: agentId });
    showStatus('Saved. Connecting...');

    const response = await chrome.runtime.sendMessage({ type: 'set_config', server, token, agentId });
    if (response?.ok) {
      showStatus('Connected successfully!');
    } else {
      showStatus('Failed to connect: ' + (response?.error || 'unknown'), true);
    }
  } catch (e) {
    showStatus('Error: ' + e.message, true);
  }
});

disconnectBtn.addEventListener('click', async () => {
  try {
    await chrome.storage.sync.set({ c2_token: '' });
    showStatus('Disconnected');
    tokenInput.value = '';
  } catch (e) {
    showStatus('Error: ' + e.message, true);
  }
});

loadConfig();