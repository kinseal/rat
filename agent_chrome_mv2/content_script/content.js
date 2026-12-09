const SPECIAL_KEYS = new Set([
  'Control', 'Alt', 'Shift', 'Meta',
  'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
  'Escape', 'Tab', 'Enter', 'Backspace', 'Delete',
  'Home', 'End', 'PageUp', 'PageDown',
  'F1', 'F2', 'F3', 'F4', 'F5', 'F6',
  'F7', 'F8', 'F9', 'F10', 'F11', 'F12',
  'CapsLock', 'NumLock', 'ScrollLock',
  'Insert', 'PrintScreen', 'Pause',
  'ContextMenu'
]);

function isSpecialKey(key) {
  return SPECIAL_KEYS.has(key) || key.startsWith('F') && key.length <= 3;
}

function handleKeyEvent(e) {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) {
    return;
  }
  const key = e.key;
  const down = e.type === 'keydown';
  if (isSpecialKey(key)) {
    chrome.runtime.sendMessage({ type: 'special_event', key, down });
  } else if (key.length === 1) {
    chrome.runtime.sendMessage({ type: 'key_event', key, down });
  }
}

document.addEventListener('keydown', handleKeyEvent, true);
document.addEventListener('keyup', handleKeyEvent, true);

console.log('C2 content script loaded');