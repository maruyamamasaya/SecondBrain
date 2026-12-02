const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('CloudBackend/admin/persona-cache.js','utf8');
const token=id=>'header.'+Buffer.from(JSON.stringify({sub:id})).toString('base64url')+'.signature';
function setup(storage={},blocked=false, browserCaches){
 const localStorage={getItem:k=>storage[k]||null,setItem:(k,v)=>{if(blocked)throw Error('quota');storage[k]=v;},removeItem:k=>delete storage[k]};
 const proxy=new Proxy(localStorage,{ownKeys:()=>Object.keys(storage),getOwnPropertyDescriptor:()=>({enumerable:true,configurable:true})});
 const c={...(browserCaches ? {caches:browserCaches,Response,Blob} : {}),crypto:require('node:crypto').webcrypto,window:{SECONDBRAIN_CONFIG:{apiUrl:'https://api.example'}},localStorage:proxy,atob:s=>Buffer.from(s,'base64').toString('binary')};
 vm.runInNewContext(source,c);return {cache:c.window.SecondBrainPersonaCache,storage};
}
const person={id:'ai',name:'案内AI',displayTitle:'案内役',introduction:'紹介',icon:{sha256:'a'.repeat(64)},followerCount:1,instructions:'private',documentIds:['private'],revision:9};
test('fresh page reuses basic information and icons, excluding follow state and settings',()=>{
 const h=setup();h.cache.open(token('owner'));h.cache.save([person]);h.cache.saveIcon('ai:'+person.icon.sha256,'data:image/jpeg;base64,/9j/',h.cache.generation());
 const next=setup(h.storage);next.cache.open(token('owner'));const p=next.cache.items()[0];
 assert.equal(p.name,person.name);assert.equal(p.cachedDisplayOnly,true);assert.equal(p.followerCount,undefined);assert.equal(p.instructions,undefined);assert.equal(p.revision,undefined);
 assert.match(next.cache.icon('ai:'+person.icon.sha256),/^data:image/);
 next.cache.save([{...person,name:'新しい名前',icon:{sha256:'b'.repeat(64)}}]);assert.equal(next.cache.items()[0].name,'新しい名前');assert.equal(next.cache.icon('ai:'+person.icon.sha256),undefined);
});
test('owners are isolated and logout blocks late image writes and removes persisted displays',()=>{
 const h=setup();h.cache.open(token('first'));h.cache.save([person]);const generation=h.cache.generation();
 h.cache.open(token('second'));assert.equal(h.cache.items().length,0);h.cache.saveIcon('late','image',generation);assert.equal(h.cache.icon('late'),undefined);
 h.cache.clear();assert.equal(Object.keys(h.storage).length,0);h.cache.saveIcon('late','image',generation);assert.equal(h.cache.items().length,0);
});
test('corrupt, expired or unavailable storage falls back safely; icon storage stays bounded',()=>{
 const h=setup();h.cache.open(token('owner'));h.cache.save([person]);const key=Object.keys(h.storage)[0];
 h.storage[key]='broken';assert.equal(h.cache.items().length,0);
 h.storage[key]=JSON.stringify({savedAt:Date.now()-8*86400000,items:[person],icons:{}});assert.equal(h.cache.items().length,0);
 h.cache.save([person]);for(let i=0;i<15;i++)h.cache.saveIcon('icon'+i,'x'.repeat(100000),h.cache.generation());assert.ok(h.storage[key].length<=1000000);
 const blocked=setup({},true);blocked.cache.open(token('owner'));assert.doesNotThrow(()=>blocked.cache.save([person]));assert.equal(blocked.cache.items().length,0);
});

test('background refresh respects fifteen minutes, page visibility and failed retrieval',async()=>{
 const app=fs.readFileSync('CloudBackend/admin/app.js','utf8');let calls=0,renders=0,fail=false,hidden=false;
 const c={window:{SecondBrainPersonaCache:{generation:()=>1,save(){}},SecondBrainWorkspace:{followVersion:()=>0,acceptPersonas(){}}},
 document:{hidden:false,addEventListener(){}},$:()=>({hidden}),api:async()=>{calls++;if(fail)throw Error('offline');return {items:[]};},
 setInterval(){},renderPersonaCards:()=>renders++,renderPersonaGenres(){},filterList(){}};
 vm.runInNewContext(app.slice(app.indexOf('let personaCheckedAt'),app.indexOf('function costAmount')),c);
 await c.refreshPersonaBasics();await c.refreshPersonaBasics();assert.equal(calls,1);assert.equal(renders,1);
 vm.runInNewContext('personaCheckedAt=0',c);hidden=true;await c.refreshPersonaBasics();assert.equal(calls,1);
 hidden=false;fail=true;await c.refreshPersonaBasics();assert.equal(calls,2);assert.equal(renders,1);
 fail=false;await c.refreshPersonaBasics();assert.equal(calls,3);assert.equal(renders,2);
});

 test('post images persist by hash, deduplicate requests, isolate owners and reject corrupt bytes',async()=>{
 const h=setup();h.cache.open(token('owner'));
 const jpeg=Buffer.from('image bytes').toString('base64');
 const sha=require('node:crypto').createHash('sha256').update('image bytes').digest('hex');
 let calls=0;const load=async()=>{calls++;return {jpeg,sha256:sha};};
 await Promise.all([h.cache.image('post:0',sha,load),h.cache.image('post:0',sha,load)]);assert.equal(calls,1);
 const next=setup(h.storage);next.cache.open(token('owner'));await next.cache.image('post:0',sha,load);assert.equal(calls,1);
 next.cache.open(token('other'));await next.cache.image('post:0',sha,load);assert.equal(calls,2);
 await assert.rejects(next.cache.image('post:1','b'.repeat(64),async()=>({jpeg,sha256:'b'.repeat(64)})));
 next.cache.clear();assert.equal(Object.keys(h.storage).length,0);
 await next.cache.image('post:0',sha,load);assert.equal(calls,3);assert.equal(Object.keys(h.storage).length,0);
 });
 test('late images cannot repopulate storage after logout and storage denial still displays images',async()=>{
 const jpeg=Buffer.from('photo').toString('base64'),sha=require('node:crypto').createHash('sha256').update('photo').digest('hex'),data={jpeg,sha256:sha};
 const h=setup();h.cache.open(token('owner'));let resolve;const pending=h.cache.image('post:0',sha,()=>new Promise(r=>resolve=r));
 while(!resolve)await new Promise(r=>setImmediate(r));h.cache.clear();resolve(data);await pending;assert.equal(Object.keys(h.storage).length,0);
 const blocked=setup({},true);blocked.cache.open(token('owner'));assert.equal((await blocked.cache.image('post:0',sha,async()=>data)).jpeg,jpeg);
 });

function imageCaches(){
 const stores=new Map();
 return {keys:async()=>[...stores.keys()],delete:async name=>stores.delete(name),open:async name=>{
  if(!stores.has(name))stores.set(name,new Map());const data=stores.get(name);
  return {keys:async()=>[...data.keys()],match:async key=>data.get(key)?.clone(),put:async(key,response)=>data.set(key,response.clone()),delete:async key=>data.delete(key)};
 }};
}
test('Cache Storage retains all 68 icons across reload even when localStorage rejects writes',async()=>{
 const browserCaches=imageCaches(),h=setup({},true,browserCaches);h.cache.open(token('owner'));
 const jpeg=Buffer.from('icon').toString('base64'),sha=require('node:crypto').createHash('sha256').update('icon').digest('hex');let calls=0;
 const load=async()=>{calls++;return{jpeg,sha256:sha};};
 for(let i=0;i<68;i++)await h.cache.image('persona:'+i,sha,load);
 const next=setup({},true,browserCaches);next.cache.open(token('owner'));
 for(let i=0;i<68;i++)await next.cache.image('persona:'+i,sha,load);
 assert.equal(calls,68);
 for(let i=68;i<130;i++)await next.cache.image('persona:'+i,sha,load);
 const store=await browserCaches.open((await browserCaches.keys())[0]);assert.equal((await store.keys()).length,128);
 next.cache.clear();await new Promise(r=>setImmediate(r));assert.equal((await browserCaches.keys()).length,0);
});
