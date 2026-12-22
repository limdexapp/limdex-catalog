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
  const watch = document.getElementById('market-watch');
  const disconnect = document.getElementById('market-disconnect');
  const message = document.getElementById('market-status');
  const result = document.getElementById('send-result');
  const notice = document.getElementById('market-notice');
  let busy = false;
  function state(allowed) {
    if (!allowed) result.textContent = '';
    connect.hidden = allowed;
    send.hidden = watch.hidden = disconnect.hidden = !allowed;
    notice.textContent = allowed
      ? 'Import your latest export from Market or Trades.'
      : 'Export saves item IDs and filters for Market and Trades on this PC.';
    document.getElementById('market-controls').hidden = false;
    syncButtons();
  }
  function syncButtons() {
    send.disabled = busy || !rawIds.length;
    disconnect.disabled = connect.disabled = busy;
  }
  const setup = 'Run Catalog Setup, then open Settings and choose Connect to Limdex.';
  const ready = 'Ready. Choose Export to Limdex from the preview.';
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
      message.textContent = 'Disconnected. The latest export is still available in Limdex.';
    } catch { message.textContent = 'Could not disconnect. Check Chrome permissions.'; }
  };
  send.onclick = async () => {
    if (busy || !rawIds.length) return;
    const ids = rawIds.map(Number);
    const request = exportRequest;
    let latest;
    const failed = text => {
      const time = latest?.saved_at ? new Date(latest.saved_at * 1000).toLocaleString() : '';
      result.textContent = text + (time ? ' Last successful export: ' + time + '.' : '');
    };
    busy = true;
    syncButtons();
    result.textContent = 'Checking matches…';
    try {
      if (!await allowed()) { state(false); result.textContent = 'Reconnect to Limdex in Settings.'; return; }
      latest = (await chrome.runtime.sendNativeMessage(host, {action:'ping'}))?.latest;
      const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
      const snapshot = await chrome.tabs.sendMessage(tab.id, {type:'LIMDEX_STAGE_REQUEST'}).catch(() => null);
      if (request !== exportRequest || !snapshot?.filters || !Array.isArray(snapshot.ids) ||
          snapshot.ids.length !== ids.length || ids.some((id, i) => Number(snapshot.ids[i]) !== id)) {
        failed('Matches changed. Reload the catalog and reopen this popup.');
        return;
      }
      if (!await allowed() || request !== exportRequest) return;
      const response = await chrome.runtime.sendNativeMessage(host, {action:'stage', ids, filters:snapshot.filters});
      if (response?.ok && response.saved_at && response.count > 0) {
        const time = new Date(response.saved_at * 1000).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
        result.textContent = response.count + (response.count === 1 ? ' item exported at ' : ' items exported at ') + time + '.';
      } else {
        latest = response?.latest || latest;
        failed('Export failed. Check Catalog Setup and try again.');
      }
    } catch { failed(setup); }
    finally { busy = false; syncButtons(); }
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
