const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(process.env.SECONDBRAIN_STARTUP_APP || require('node:path').join(__dirname,'../admin/app.js'),'utf8');
function setup({personasFail=false}={}) {
 const events=[],elements=new Map();let releaseFeed,releasePersonas;
 const feed=new Promise(resolve=>{releaseFeed=resolve;});
 const personas=new Promise(resolve=>{releasePersonas=resolve;});
 const context={Promise,Error,config:{},workspaceBootstrapping:true,location:{hash:'#/'},
  $:id=>{if(!elements.has(id))elements.set(id,{hidden:true});return elements.get(id);},
  callback:async()=>{},state:{personas:[]},
  window:{SecondBrainAuth:{token:async()=> 'fixture'},SecondBrainWorkspace:{refreshIfActive:async()=>{
   events.push('feed-start');await feed;events.push('feed-shown');
  }}},
  loadPersonaDisplay:async()=>{events.push('personas-start');await personas;if(personasFail)throw Error('人物取得失敗');events.push('personas-shown');},
  load:async(options)=>{events.push('management-start');events.push('reuse-'+options.reusePersonas);throw Error('管理履歴取得失敗');},
  showWorkspaceLoadError:error=>events.push(error.message)};
 vm.createContext(context);
 const start=source.indexOf('(async () => {\n  if (!config)');
 const end=source.indexOf('// 表示切替と絞り込み',start);
 const done=vm.runInContext(source.slice(start,end),context);
 return{events,done,releaseFeed,releasePersonas,context};
}
test('initial home does not wait for persona metadata or management statistics',async()=>{
 const h=setup();for(let i=0;i<6;i++)await Promise.resolve();
 assert.ok(h.events.includes('feed-start'));assert.ok(h.events.includes('personas-start'));
 h.releaseFeed();for(let i=0;i<6;i++)await Promise.resolve();
 assert.ok(h.events.includes('feed-shown'));assert.ok(!h.events.includes('management-start'));
 h.releasePersonas();await h.done;
 assert.ok(h.events.indexOf('feed-shown')<h.events.indexOf('management-start'));
 assert.ok(h.events.includes('reuse-true'));assert.ok(h.events.includes('管理履歴取得失敗'));
 assert.equal(h.events.filter(e=>e==='feed-start').length,1);
});
test('persona and management failures preserve the independently loaded home',async()=>{
 const h=setup({personasFail:true});h.releaseFeed();h.releasePersonas();await h.done;
 assert.ok(h.events.includes('feed-shown'));assert.ok(h.events.includes('人物取得失敗'));
 assert.ok(h.events.includes('管理履歴取得失敗'));assert.ok(h.events.includes('reuse-false'));
 assert.equal(h.context.workspaceBootstrapping,false);
});
