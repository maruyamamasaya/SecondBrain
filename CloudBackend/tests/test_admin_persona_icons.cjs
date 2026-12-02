const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {webcrypto, createHash} = require('node:crypto');
const source = fs.readFileSync(require('node:path').join(__dirname, '../admin/app.js'), 'utf8');
const helpers = source.slice(source.indexOf('const personaIconCache'), source.indexOf('function renderImageSettings'));
const bytes = Buffer.from([255,216,255,10]);
const sha = createHash('sha256').update(bytes).digest('hex');
function setup(bad = false, transientFailures = 0, cache = undefined) {
  let callback, calls = 0;
  const context = {window: {SecondBrainPersonaCache: cache}, Map, WeakMap, Uint8Array, Number, Array, Error, Promise, crypto: webcrypto,
    queueMicrotask, setTimeout: fn => setTimeout(fn, 1), encodeURIComponent, atob: s => Buffer.from(s, 'base64').toString('binary'),
    document: {createElement: () => ({addEventListener() {}, remove() {}})},
    IntersectionObserver: class {constructor(cb) {callback = cb;} observe() {} unobserve() {}},
    api: async () => {calls++; if (calls <= transientFailures) throw Object.assign(new Error('throttled'), {status: 429}); return {sha256: sha, byteCount: bytes.length, mimeType: 'image/jpeg', jpeg: (bad ? Buffer.from([255,216,255,11]) : bytes).toString('base64')};}};
  vm.createContext(context);
  vm.runInContext(helpers + '\nglobalThis.icons = {attachPersonaIcon, cache: personaIconCache};', context);
  return {icons: context.icons, show: target => callback([{target, isIntersecting: true}]), calls: () => calls};
}
const avatar = () => ({isConnected: true, attributes: {}, setAttribute(key,value) {this.attributes[key]=value;}, children: [], append(image) {this.children.push(image);}});
async function settle(predicate) {
  for (let i=0; i<100 && !predicate(); i++) await new Promise(resolve => setTimeout(resolve, 2));
  assert.ok(predicate());
}
test('icons are fetched only for visible cards and unchanged hashes share one request', async () => {
  const env = setup(), first = avatar(), second = avatar();
  const p = {id: 'id', icon: {sha256: sha}};
  env.icons.attachPersonaIcon(first,p); env.icons.attachPersonaIcon(second,p);
  assert.equal(env.calls(),0);
  env.show(first); env.show(second);
  await settle(() => first.children.length && second.children.length);
  assert.equal(env.calls(),1);
  assert.match(first.children[0].src,/^data:image\/jpeg;base64,/);
});
test('tampered image is not displayed or cached and can be retried', async () => {
  const env = setup(true), first = avatar();
  env.icons.attachPersonaIcon(first,{id:'id',icon:{sha256:sha}}); env.show(first);
  await settle(() => env.calls() === 1 && env.icons.cache.size === 0);
  assert.equal(first.children.length,0);
});
test('invalid references and detached cards never issue requests', async () => {
  const env = setup(), target = avatar();
  env.icons.attachPersonaIcon(target,{id:'id',icon:{sha256:'../bad'}});
  target.isConnected = false;
  env.icons.attachPersonaIcon(target,{id:'id',icon:{sha256:sha}}); env.show(target);
  await new Promise(resolve => setTimeout(resolve,5));
  assert.equal(env.calls(),0);
});
test('throttled icons retry at most twice and recover without reloading the list', async () => {
  const env = setup(false, 2), target = avatar();
  env.icons.attachPersonaIcon(target,{id:'id',icon:{sha256:sha}}); env.show(target);
  await settle(() => target.children.length === 1);
  assert.equal(env.calls(), 3);
  const stopped = setup(false, 100), missing = avatar();
  stopped.icons.attachPersonaIcon(missing,{id:'id',icon:{sha256:sha}}); stopped.show(missing);
  await settle(() => stopped.calls() === 3);
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(stopped.calls(), 3);
  assert.equal(missing.children.length, 0);
});

test('persisted verified icon avoids network; corrupt persisted image is discarded and fetched again',async()=>{
 const src='data:image/jpeg;base64,'+bytes.toString('base64');let stored=src,evicted=0;
 const cache={generation:()=>1,icon:()=>stored,saveIcon:(_id,value)=>{stored=value;},removeIcon:()=>{stored=null;evicted++;}};
 const env=setup(false,0,cache),target=avatar();env.icons.attachPersonaIcon(target,{id:'id',icon:{sha256:sha}});env.show(target);
 await settle(()=>target.children.length===1);assert.equal(env.calls(),0);
 stored='data:image/jpeg;base64,'+Buffer.from([255,216,255,11]).toString('base64');
 const broken=setup(false,0,cache),next=avatar();broken.icons.attachPersonaIcon(next,{id:'id',icon:{sha256:sha}});broken.show(next);
 await settle(()=>next.children.length===1);assert.equal(broken.calls(),1);assert.equal(evicted,1);assert.equal(stored,src);
});

test('queued avatars removed or hidden by navigation do not request images', async () => {
 const env=setup(), hidden=avatar(), detached=avatar(), visible=avatar();
 hidden.getClientRects=()=>[];
 for(const target of [hidden,detached,visible]) env.icons.attachPersonaIcon(target,{id:'id',icon:{sha256:sha}});
 detached.isConnected=false;
 env.show(hidden);env.show(detached);env.show(visible);
 await settle(()=>visible.children.length===1);
 assert.equal(env.calls(),1);
 assert.equal(hidden.children.length,0);assert.equal(detached.children.length,0);
});
