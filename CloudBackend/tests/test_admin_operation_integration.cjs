const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
const {JSDOM}=require('../web-reading/node_modules/jsdom');
function setup(){
 const dom=new JSDOM(fs.readFileSync('CloudBackend/admin/index.html','utf8'),{runScripts:'outside-only',url:'https://example.test/index.html'}),w=dom.window;
 w.SECONDBRAIN_CONFIG={};w.SecondBrainAuth={token:async()=>null};w.confirm=()=>false;
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};
 w.eval(fs.readFileSync('CloudBackend/admin/app.js','utf8')+';window.operationFixture={run,openPersona,showWorkspacePanel,beginPersonaEditing,showWorkspaceLoadError,setLoad:fn=>{load=fn;}};');
 return{dom,w,app:w.operationFixture,get:id=>w.document.getElementById(id)};
}
test('AI editing from library keeps drafts across close, Escape and reopening and guards page exit',()=>{
 const h=setup(),persona={id:'a',name:'検証',instructions:'指示',topics:'資料',enabled:true};h.app.showWorkspacePanel('library');h.app.openPersona(persona);
 const dialog=h.get('persona-dialog');assert.equal(dialog.open,true);assert.equal(dialog.parentElement,h.w.document.body);
 h.get('persona-title').value='未保存';h.get('close-persona').click();assert.equal(dialog.open,false);
 h.app.openPersona(persona);assert.equal(h.get('persona-title').value,'未保存');
 const cancel=new h.w.Event('cancel',{cancelable:true});dialog.dispatchEvent(cancel);assert.equal(cancel.defaultPrevented,true);assert.equal(dialog.open,false);
 const exit=new h.w.Event('beforeunload',{cancelable:true});h.w.dispatchEvent(exit);assert.equal(exit.defaultPrevented,true);
 h.app.openPersona(persona);assert.equal(h.get('persona-title').value,'未保存');h.dom.window.close();
});
test('a real AI form locks only its controls, ignores duplicates and blocks exit until the request completes',async()=>{
 const h=setup();h.app.openPersona({id:'a',name:'検証',instructions:'指示',topics:'資料',enabled:true});
 const form=h.get('persona-form'),source=form.querySelector('button[type="submit"]');h.get('persona-image-count').disabled=true;h.get('shared-send').disabled=true;
 let release,calls=0;const saving=h.app.run(()=>{calls++;return new Promise(r=>release=r);},source);
 assert.equal(source.disabled,true);assert.equal(h.get('logout').disabled,false);assert.equal(h.get('shared-send').disabled,true);
 await h.app.run(()=>calls++,source);assert.equal(calls,1);
 h.get('close-persona').click();assert.equal(h.get('persona-dialog').open,true);
 const exit=new h.w.Event('beforeunload',{cancelable:true});h.w.dispatchEvent(exit);assert.equal(exit.defaultPrevented,true);
 release();await saving;assert.equal(source.disabled,false);assert.equal(h.get('persona-image-count').disabled,true);assert.equal(h.get('shared-send').disabled,true);h.dom.window.close();
});

test('failed initial load shows a retry on the current screen and another failure keeps the recovery action',async()=>{
 const h=setup();let calls=0,release;
 h.app.setLoad(async()=>{calls++;await new Promise(r=>release=r);throw Error('一時的な通信制限');});
 h.app.showWorkspaceLoadError(Error('一時的な通信制限'));h.get('workspace-load-retry').click();
 await new Promise(r=>setImmediate(r));
 assert.match(h.get('message').textContent,/再取得/);assert.equal(calls,1);release();await new Promise(r=>setImmediate(r));
 assert.equal(h.get('workspace-load-retry').disabled,false);
 h.app.setLoad(async()=>{calls++;});h.get('workspace-load-retry').click();await new Promise(r=>setImmediate(r));
 assert.equal(calls,2);assert.equal(h.get('workspace-load-retry'),null);assert.equal(h.get('message').textContent,'');h.dom.window.close();
});

test('global retry restores the primary screen before a repeated management failure',async()=>{
 const h=setup(),events=[];
 h.w.SecondBrainWorkspace={refreshIfActive:async()=>{
  events.push('primary');h.get('shared-feed-status').textContent='30件表示 / 読み込み済み30件';
 }};
 h.app.setLoad(async()=>{events.push('management');throw Error('管理履歴が取得できません');});
 h.app.showWorkspaceLoadError(Error('管理履歴が取得できません'));h.get('workspace-load-retry').click();
 await new Promise(r=>setImmediate(r));
 assert.deepEqual(events,['primary','management']);
 assert.match(h.get('shared-feed-status').textContent,/30件表示/);
 assert.match(h.get('message').textContent,/管理履歴が取得できません/);
 assert.equal(h.get('workspace-load-retry').disabled,false);
 h.dom.window.close();
});

test('shared workspace still initializes when a layout omits the optional profile message button',async()=>{
 const dom=new JSDOM(fs.readFileSync('CloudBackend/admin/index.html','utf8'),{runScripts:'outside-only',url:'https://example.test/index.html'}),w=dom.window;
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};
 w.document.getElementById('reader-profile-message')?.remove();w.SECONDBRAIN_CONFIG={};w.SecondBrainAuth={token:async()=>null};
 vm.runInContext(fs.readFileSync('CloudBackend/admin/app.js','utf8'),dom.getInternalVMContext());
 vm.runInContext(fs.readFileSync('CloudBackend/admin/workspace.js','utf8'),dom.getInternalVMContext());
 assert.equal(typeof w.SecondBrainWorkspace.snapshot,'function');assert.equal(typeof w.SecondBrainWorkspace.compose,'function');
 w.SecondBrainWorkspace.compose();assert.equal(w.document.getElementById('shared-compose-title').closest('dialog,details').open,true);dom.window.close();
});
