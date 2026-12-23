// Runs only in the trusted extension popup, after filtering consent.
function showPreferences() {
  mainView.style.display = 'none';
  document.getElementById('export-title').hidden = true;
  const title = document.getElementById('settings-title');
  title.textContent = 'Settings';
  title.hidden = false;
  btnSettings.hidden = true;
  btnSettings.setAttribute('aria-expanded', 'true');
  document.getElementById('preferences').hidden = false;
  document.getElementById('drop-settings').focus();
}
btnSettings.addEventListener('click', showPreferences);
document.getElementById('drop-settings').onclick = () => {
  document.getElementById('preferences').hidden = true;
  document.getElementById('settings-title').textContent = 'Drop Detection';
  openSettings();
};
document.getElementById('preferences-back').onclick = () => {
  document.getElementById('preferences').hidden = true;
  document.getElementById('settings-title').hidden = true;
  document.getElementById('export-title').hidden = false;
  mainView.style.display = 'block';
  btnSettings.hidden = false;
  btnSettings.setAttribute('aria-expanded', 'false');
  btnSettings.focus();
};

(() => {
  'use strict';
  const local = chrome.storage.local;
  const reuse = document.getElementById('reuse-matches');
  const reuseStatus = document.getElementById('reuse-status');
  reuse.disabled = true;
  local.get('reuseMatches').then(saved => {
    reuse.checked = saved.reuseMatches === true;
    reuse.disabled = false;
  }).catch(() => { reuseStatus.textContent = 'Cannot read your preference.'; });
  reuse.onchange = async () => {
    reuse.disabled = true;
    try {
      await local.set({reuseMatches: reuse.checked});
      reuseStatus.textContent = 'Reload open Rolimon’s tabs.';
    } catch {
      reuse.checked = !reuse.checked;
      reuseStatus.textContent = 'Could not save this setting.';
    } finally { reuse.disabled = false; }
  };

  if (!navigator.platform.startsWith('Win')) return;
  const host = 'app.limdex.catalog.export';
  const permission = {permissions: ['nativeMessaging']};
  const connect = document.getElementById('market-connect');
  const send = document.getElementById('market-send');
  const disconnect = document.getElementById('market-disconnect');
  const message = document.getElementById('market-status');
  const result = document.getElementById('send-result');
  const error = document.getElementById('export-error');
  const dismiss = error.querySelector('button');
  dismiss.onclick = () => { error.hidden = true; send.focus(); };
  let feedbackTimer;
  let busy = false;
  function state(allowed) {
    if (!allowed) error.hidden = true;
    connect.hidden = allowed;
    send.hidden = disconnect.hidden = !allowed;
    document.getElementById('market-controls').hidden = false;
    syncButtons();
  }
  function syncButtons() {
    send.disabled = busy || !rawIds.length;
    disconnect.disabled = connect.disabled = busy;
  }
  const setup = 'Run Catalog Setup, then open Settings and choose Connect to Limdex.';
  const ready = '';
  async function allowed() {
    return (await local.get('rcfConsentV1')).rcfConsentV1 === true &&
      await chrome.permissions.contains(permission);
  }
  async function verifyHost() {
    const response = await chrome.runtime.sendNativeMessage(host, {action:'ping'});
    if (!response?.ok || response.protocol !== 1) throw new Error();
  }
  connect.onclick = async () => {
    busy = true;
    syncButtons();
    try {
      if (!await chrome.permissions.request(permission)) {
        message.textContent = 'Connection declined.';
        return;
      }
      if (!await allowed()) return;
      await verifyHost();
      state(true);
      message.textContent = ready;
    } catch {
      await chrome.permissions.remove(permission).catch(() => {});
      state(await allowed().catch(() => false));
      message.textContent = setup;
    } finally { busy = false; syncButtons(); }
  };
  disconnect.onclick = async () => {
    try {
      await chrome.permissions.remove(permission);
      if (await chrome.permissions.contains(permission)) throw new Error();
      state(false);
      message.textContent = 'Disconnected.';
    } catch { message.textContent = 'Could not disconnect. Check Chrome permissions.'; }
  };
  send.onclick = async () => {
    if (busy || !rawIds.length) return;
    const ids = rawIds.map(Number);
    const request = exportRequest;
    const failed = text => {
      error.hidden = false;
      result.textContent = text;
    };
    error.hidden = true;
    clearTimeout(feedbackTimer);
    send.classList.remove('done');
    send.textContent = 'Export to Limdex';
    send.setAttribute('aria-busy','true');
    busy = true;
    syncButtons();
    try {
      if (!await allowed()) { state(false); failed('Reconnect in Settings'); return; }
      await verifyHost();
      const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
      const snapshot = await chrome.tabs.sendMessage(tab.id, {type:'LIMDEX_STAGE_REQUEST'}).catch(() => null);
      if (request !== exportRequest || !snapshot?.filters || !Array.isArray(snapshot.ids) ||
          snapshot.ids.length !== ids.length || ids.some((id, i) => Number(snapshot.ids[i]) !== id)) {
        failed('Matches changed. Reopen Catalog.');
        return;
      }
      if (!await allowed() || request !== exportRequest) return failed('Export failed');
      const response = await chrome.runtime.sendNativeMessage(host, {action:'stage', ids, filters:snapshot.filters});
      if (response?.ok && response.saved_at && response.count > 0) {
        send.textContent = 'Exported';
        send.classList.add('done');
        feedbackTimer = setTimeout(() => {
          send.classList.remove('done');
          send.textContent = 'Export to Limdex';
        }, 1800);
      } else failed('Export failed');
    } catch { failed('Export failed'); }
    finally { send.removeAttribute('aria-busy'); busy = false; syncButtons(); }
  };
  new MutationObserver(syncButtons).observe(exportActions, {attributes:true, attributeFilter:['hidden']});
  chrome.permissions.onRemoved.addListener(change => {
    if (change.permissions?.includes('nativeMessaging')) state(false);
  });
  allowed().then(async permitted => {
    state(permitted);
    // The browser may close the popup while asking for permission. Check the
    // helper on reopening after an earlier opt-in, without sending any items.
    if (!permitted) return;
    let status = ready;
    try { await verifyHost(); } catch { status = setup; }
    if (await allowed()) message.textContent = status;
  }).catch(() => { state(false); message.textContent = 'Could not check Chrome permissions.'; });
})();
