const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '..', 'stores/chrome-options.js'), 'utf8');
const settle = () => new Promise(r => setImmediate(r));

async function popup({approve=true, missing=false, win=true, changed=false, alreadyGranted=false, consent=true}={}) {
  const ui = {}, messages = [];
  let granted = alreadyGranted;
  const permissions = {
    request:async () => (granted = approve), contains:async () => granted,
    remove:async () => { granted = false; }, onRemoved:{addListener(){}}
  };
  const context = {
    btnSettings:{addEventListener(){}},
    navigator:{platform:win ? 'Win32' : 'Linux'},
    setTimeout(){}, clearTimeout(){},
    document:{getElementById:key => (ui[key] ||= {
      hidden:true, classList:{add(){},remove(){}}, setAttribute(){}, removeAttribute(){}, focus(){},
      querySelector:() => (ui.dismiss ||= {})
    })},
    rawIds:['15','30'], exportRequest:1, exportActions:{}, MutationObserver:class {observe(){}},
    chrome:{storage:{local:{get:async () => ({rcfConsentV1:consent})}}, permissions,
      tabs:{query:async () => [{id:4}],sendMessage:async () => ({ids:changed?[1]:[15,30],filters:{}})},
      runtime:{sendNativeMessage:async (name, msg) => {
        assert.equal(name,'app.limdex.catalog.export');
        messages.push(JSON.parse(JSON.stringify(msg)));
        if (missing) throw new Error();
        return msg.action==='ping'?{ok:true,protocol:1}:{ok:true,count:2,saved_at:1};
      }}}
  };
  vm.runInNewContext(source,context);
  await settle();
  return {ui,messages,permissions};
}
test('ordinary use and denied permission never start the connector',async()=>{
  const {ui,messages}=await popup({approve:false});
  await ui['market-connect'].onclick();
  assert.deepEqual(messages,[]);
  assert.ok(ui['market-send'].hidden);
  assert.equal((await popup({win:false})).ui['market-connect'],undefined);
});
test('connect sends no IDs and send stages only after confirmation',async()=>{
  const {ui,messages,permissions}=await popup();
  assert.deepEqual(messages,[]);
  await ui['market-connect'].onclick();
  assert.deepEqual(messages,[{action:'ping'}]);
  assert.ok(!ui['market-send'].hidden);
  await ui['market-send'].onclick();
  assert.equal(ui['market-send'].textContent,'Exported');
  assert.deepEqual(messages[2],{action:'stage',ids:[15,30],filters:{}});
  await ui['market-disconnect'].onclick();
  assert.equal(await permissions.contains(),false);
  assert.equal(ui['market-send'].hidden,true);
});
test('missing host rolls back permission, changed previews never send',async()=>{
  const broken=await popup({missing:true});
  await broken.ui['market-connect'].onclick();
  assert.equal(await broken.permissions.contains(),false);
  const {ui,messages}=await popup({changed:true});
  await ui['market-connect'].onclick();
  await ui['market-send'].onclick();
  assert.deepEqual(messages,[{action:'ping'},{action:'ping'}]);
  assert.match(ui['send-result'].textContent,/Matches changed/);
  assert.equal(ui['export-error'].hidden,false);
  ui.dismiss.onclick();
  assert.equal(ui['export-error'].hidden,true);
});
test('reopening after permission approval verifies the helper without exporting',async()=>{
  const {ui,messages}=await popup({alreadyGranted:true});
  assert.deepEqual(messages,[{action:'ping'}]);
  assert.equal(ui['market-status'].textContent,'');
  const withoutConsent=await popup({alreadyGranted:true,consent:false});
  assert.deepEqual(withoutConsent.messages,[]);
  const missing=await popup({alreadyGranted:true,missing:true});
  assert.deepEqual(missing.messages,[{action:'ping'}]);
  assert.match(missing.ui['market-status'].textContent,/Run Catalog Setup/);
});
