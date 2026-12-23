(() => {
  'use strict';
  if (location.pathname !== '/catalog' && location.pathname !== '/catalog/') return;
  const api = globalThis.browser || chrome;
  if (api.extension?.inIncognitoContext) return;
  // STORE_BRIDGE
})();
