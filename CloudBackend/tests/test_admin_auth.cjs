const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
function setup(fetch) {
  const storage = () => {const values = new Map(); return {getItem: k => values.get(k) ?? null, setItem: (k,v) => values.set(k,String(v)), removeItem: k => values.delete(k)};};
  const context = {window: {SECONDBRAIN_CONFIG:{clientId:'id',loginDomain:'https://login.example'}}, sessionStorage:storage(),localStorage:storage(),URLSearchParams,fetch,Date,Error};
  vm.runInNewContext(fs.readFileSync('CloudBackend/admin/auth.js','utf8'), context);
  return {...context, auth:context.window.SecondBrainAuth};
}
test('expired token refreshes once for concurrent requests and survives page session loss', async () => {
  let calls=0;
  const c=setup(async () => {calls++; return {ok:true,json:async()=>({access_token:'new',expires_in:900})};});
  c.auth.save({access_token:'old',expires_in:-1,refresh_token:'refresh'});
  c.sessionStorage.removeItem('accessToken');
  assert.deepEqual(await Promise.all([c.auth.token(),c.auth.token()]),['new','new']); assert.equal(calls,1);
});
test('network failure retains refresh token; invalid_grant removes it', async () => {
  let invalid=false;
  const c=setup(async()=>{if(!invalid)throw new Error('offline');return {ok:false,status:400};});
  c.auth.save({access_token:'old',expires_in:-1,refresh_token:'refresh'});
  await assert.rejects(c.auth.token()); invalid=true;
  assert.equal(await c.auth.token(),null); assert.equal(c.localStorage.getItem('secondbrain.admin.refresh'),null);
});
test('logout revokes and in-flight refresh cannot restore login', async () => {
  let finish;
  const c=setup(async url => url.endsWith('/revoke') ? {ok:true} : new Promise(r=>{finish=r}));
  c.auth.save({access_token:'old',expires_in:-1,refresh_token:'refresh'});
  const pending=c.auth.token(); await c.auth.logout();
  finish({ok:true,json:async()=>({access_token:'new',expires_in:900,refresh_token:'rotated'})});
  assert.equal(await pending,null); assert.equal(c.sessionStorage.getItem('accessToken'),null);
});

test('concurrent 401 refresh shares one update and a delayed rejected token cannot expire the newer token', async()=>{
 let calls=0;
 const h=setup(async()=>{calls++;return {ok:true,json:async()=>({access_token:'new',expires_in:900})};});
 h.window.SecondBrainAuth.save({access_token:'old',expires_in:900,refresh_token:'refresh'});
 await Promise.all([h.window.SecondBrainAuth.refreshAfter401('old'),h.window.SecondBrainAuth.refreshAfter401('old')]);
 assert.equal(calls,1);
 await h.window.SecondBrainAuth.refreshAfter401('old');assert.equal(calls,1);
});
