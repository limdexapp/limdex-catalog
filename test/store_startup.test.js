const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = name => fs.readFileSync(path.join(__dirname, '..', 'stores', name), 'utf8');

test('regular catalog routes activate directly, private windows and other routes do not', () => {
  const code = source('start-bridge.js').replace('// STORE_BRIDGE', 'globalThis.started = true;');
  for (const [pathname, inIncognitoContext, expected] of [
    ['/catalog', false, true], ['/catalog/', false, true],
    ['/catalog', true, undefined], ['/catalogue', false, undefined],
  ]) {
    const context = {location:{pathname}, chrome:{extension:{inIncognitoContext}}};
    vm.runInNewContext(code, context);
    assert.equal(context.started, expected);
  }
});

test('Deals and profiles still require a separate match reuse preference', async () => {
  for (const [prefs, expected] of [[{},0],[{reuseMatches:true},1],[{reuseMatches:false},0],
      [{reuseMatches:true,rcfConsentV1:false},0]]) {
    const posted=[];
    const context={location:{origin:"https://www.rolimons.com"},window:{postMessage:m=>posted.push(m)},
      chrome:{extension:{},storage:{local:{get:async()=>prefs}}}};
    await vm.runInNewContext(source('chrome-pages.js'),context);
    assert.equal(posted.length,expected);
  }
});
