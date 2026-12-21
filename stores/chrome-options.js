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
  const host = 'app.limdex.catalog';
  const permission = {permissions: ['nativeMessaging']};
  const connect = document.getElementById('market-connect');
  const send = document.getElementById('market-send');
  const disconnect = document.getElementById('market-disconnect');
  const message = document.getElementById('market-status');
  const result = document.getElementById('send-result');
  const notice = document.getElementById('market-notice');
  let busy = false;
  function state(allowed) {
    if (!allowed) result.textContent = '';
    connect.hidden = allowed;
    send.hidden = disconnect.hidden = !allowed;
    notice.textContent = allowed
      ? 'Review sent items in Market before loading.'
      : 'Send shares IDs and filters with Market on this PC.';
    document.getElementById('market-controls').hidden = false;
    syncButtons();
  }
  function syncButtons() {
    send.disabled = busy || !rawIds.length;
    disconnect.disabled = connect.disabled = busy;
  }
  const setup = 'In Market 0.2.4 or later, open Settings → Extensions → Catalog and enable the connector.';
  async function allowed() {
    return (await local.get('rcfConsentV1')).rcfConsentV1 === true &&
      await chrome.permissions.contains(permission);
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
      const response = await chrome.runtime.sendNativeMessage(host, {action:'ping'});
      if (!response?.ok || response.protocol !== 1) throw new Error();
      state(true);
      message.textContent = 'Connected. Send from the preview.';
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
      message.textContent = 'Disconnected. Previously sent items stay in Market.';
    } catch { message.textContent = 'Could not disconnect. Check Chrome permissions.'; }
  };
  send.onclick = async () => {
    if (busy || !rawIds.length) return;
    const ids = rawIds.map(Number);
    const request = exportRequest;
    busy = true;
    syncButtons();
    result.textContent = 'Checking matches…';
    try {
      if (!await allowed()) { state(false); result.textContent = 'Reconnect to Market first.'; return; }
      const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
      const snapshot = await chrome.tabs.sendMessage(tab.id, {type:'LIMDEX_STAGE_REQUEST'}).catch(() => null);
      if (request !== exportRequest || !snapshot?.filters || !Array.isArray(snapshot.ids) ||
          snapshot.ids.length !== ids.length || ids.some((id, i) => Number(snapshot.ids[i]) !== id)) {
        result.textContent = 'Matches changed or unavailable. Reload the catalog and reopen this popup.';
        return;
      }
      if (!await allowed() || request !== exportRequest) return;
      const response = await chrome.runtime.sendNativeMessage(host, {action:'stage', ids, filters:snapshot.filters});
      result.textContent = response?.ok && response.count === ids.length
        ? 'Sent ' + ids.length + (ids.length === 1 ? ' item' : ' items') + '. Review in Market → Adurite Deals → Catalog.'
        : 'Could not stage these items. Check Market and try again.';
    } catch { result.textContent = setup; }
    finally { busy = false; syncButtons(); }
  };
  new MutationObserver(syncButtons).observe(exportActions, {attributes:true, attributeFilter:['hidden']});
  chrome.permissions.onRemoved.addListener(change => {
    if (change.permissions?.includes('nativeMessaging')) state(false);
  });
  allowed().then(state).catch(() => { state(false); message.textContent = 'Could not check Chrome permissions.'; });
})();
