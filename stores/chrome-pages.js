// Isolated world. Never run the page tools by default, even on upgrades.
(async () => {
  if (chrome.extension.inIncognitoContext) return;
  const choice = await chrome.storage.local.get('rcfConsentV1');
  if (choice.rcfConsentV1 !== true) return;
  const current = await chrome.storage.local.get(['rcfConsentV1', 'reuseMatches']);
  if (current.rcfConsentV1 === true && current.reuseMatches === true)
    window.postMessage({type:'LIMDEX_ENABLE_MATCHES'}, location.origin);
})().catch(() => {});
