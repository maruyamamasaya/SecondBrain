const {test}=require('node:test');const pause=()=>new Promise(resolve=>setTimeout(resolve,20));const assert=require('node:assert/strict');const fs=require('node:fs');const {JSDOM}=require('jsdom');
function setup(){const dom=new JSDOM(fs.readFileSync(__dirname+'/../admin/index.html','utf8'),{runScripts:'outside-only',url:'https://example.com/index.html#/'});const w=dom.window,calls=[];w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};w.SecondBrainNavigation={panel:p=>calls.push(p)};w.SecondBrainWorkspace={compose:()=>calls.push('compose')};w.document.getElementById('workspace').hidden=false;w.eval(fs.readFileSync(__dirname+'/../admin/browser-ui.js','utf8'));return {dom,w,d:w.document,calls};}
test('native navigation preserves modified clicks and routes ordinary clicks without replacing form state',async()=>{const {dom,w,d,calls}=setup();const nav=d.querySelector('a[data-panel="people"]');assert.equal(nav.getAttribute('href'),'#/ai');const modified=new w.MouseEvent('click',{button:0,ctrlKey:true,bubbles:true,cancelable:true});nav.dispatchEvent(modified);assert.equal(modified.defaultPrevented,false);assert.deepEqual(calls,[]);const normal=new w.MouseEvent('click',{button:0,bubbles:true,cancelable:true});nav.dispatchEvent(normal);assert.equal(normal.defaultPrevented,true);assert.deepEqual(calls,['people']);assert.equal(d.querySelectorAll('#home-edit-profile').length,1);assert.ok(d.querySelector('#account-menu #home-edit-profile'));await pause();dom.window.close();});
test('command search supports filtering and Enter; shortcuts leave typing and existing modals alone',async()=>{const {dom,w,d,calls}=setup();d.getElementById('open-commands').click();await pause();const dialog=d.getElementById('command-dialog'),input=dialog.querySelector('input');assert.ok(dialog.open);input.value='投稿';input.dispatchEvent(new w.Event('input',{bubbles:true}));await pause();assert.equal(dialog.querySelectorAll('.command-results button').length,1);input.focus();input.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));assert.equal(dialog.open,false);assert.deepEqual(calls,['compose']);const body=d.getElementById('shared-body');body.dispatchEvent(new w.KeyboardEvent('keydown',{key:'n',bubbles:true}));assert.deepEqual(calls,['compose']);d.getElementById('compose-dialog').open=true;d.dispatchEvent(new w.KeyboardEvent('keydown',{key:'n',bubbles:true}));assert.deepEqual(calls,['compose']);d.getElementById('compose-dialog').open=false;d.dispatchEvent(new w.KeyboardEvent('keydown',{key:'n',bubbles:true}));assert.deepEqual(calls,['compose','compose']);await pause();dom.window.close();});
test('all original IDs and post drafts survive the enhancement; logged out commands do nothing',async()=>{const {dom,w,d,calls}=setup();d.getElementById('shared-body').value='未送信の下書き';d.getElementById('global-compose').click();assert.equal(d.getElementById('shared-body').value,'未送信の下書き');assert.ok(d.getElementById('account-menu').contains(d.getElementById('logout')));d.getElementById('workspace').hidden=true;d.getElementById('open-commands').click();assert.equal(d.getElementById('command-dialog').open,false);await pause();dom.window.close();});

test('profile refresh keeps legacy controls, listeners, drafts and modal input nodes alive',async()=>{
 const {dom,w,d,calls}=setup();
 const edit=d.getElementById('home-edit-profile'),draft=d.getElementById('shared-body'),profileInput=d.getElementById('user-profile-name');
 let edited=0;edit.addEventListener('click',()=>edited++);draft.value='React移行中の下書き';profileInput.value='未保存の名前';
 d.getElementById('self-profile-name').textContent='切り替えた本人';await pause();
 assert.equal(d.querySelector('#account-menu summary').textContent,'切り替えた本人');
 assert.equal(d.getElementById('home-edit-profile'),edit);assert.equal(d.getElementById('shared-body'),draft);assert.equal(d.getElementById('user-profile-name'),profileInput);
 assert.equal(draft.value,'React移行中の下書き');assert.equal(profileInput.value,'未保存の名前');
 d.getElementById('account-menu').open=true;edit.click();assert.equal(edited,1);assert.equal(d.getElementById('account-menu').open,false);assert.deepEqual(calls,[]);
 assert.equal(d.querySelectorAll('.account-items').length,1);assert.equal(d.querySelectorAll('#logout').length,1);
 await pause();dom.window.close();
});

test('commands handle empty results, keyboard focus, session end and a new session',async()=>{
 const {dom,w,d,calls}=setup();
 d.dispatchEvent(new w.KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true,cancelable:true}));await pause();
 const dialog=d.getElementById('command-dialog'),input=dialog.querySelector('input');
 assert.equal(d.activeElement,input);
 input.value='存在しない操作';input.dispatchEvent(new w.Event('input',{bubbles:true}));await pause();
 assert.equal(dialog.querySelectorAll('.command-results button').length,0);assert.equal(dialog.querySelector('[role=status]').textContent,'該当する操作はありません。');
 input.value='AIブログ';input.dispatchEvent(new w.Event('input',{bubbles:true}));await pause();
 input.dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true,cancelable:true}));assert.equal(d.activeElement.textContent,'AIブログ');
 d.activeElement.dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowUp',bubbles:true,cancelable:true}));assert.equal(d.activeElement,input);
 // ログアウトの直後、Reactの再描画前に残った操作をクリックしても実行しない。
 d.getElementById('workspace').hidden=true;dialog.querySelector('.command-results button').click();assert.deepEqual(calls,[]);await pause();
 assert.equal(dialog.open,false);assert.equal(input.value,'');assert.equal(dialog.querySelector('.command-results').children.length,0);
 d.getElementById('global-compose').click();assert.deepEqual(calls,[]);
 d.getElementById('workspace').hidden=false;d.getElementById('open-commands').click();await pause();
 assert.ok(dialog.querySelectorAll('.command-results button').length>=9);assert.equal(input.value,'');
 dialog.querySelector('.command-results button').click();assert.deepEqual(calls,['compose']);
 await pause();dom.window.close();
});

test('initialization preserves existing IDs and listeners and is idempotent',async()=>{
 const html=fs.readFileSync(__dirname+'/../admin/index.html','utf8'),dom=new JSDOM(html,{runScripts:'outside-only',url:'https://example.com/index.html#/'}),w=dom.window,d=w.document;
 w.HTMLDialogElement.prototype.close=function(){this.open=false;};
 const nodes=new Map([...d.querySelectorAll('[id]')].map(node=>[node.id,node]));
 const edit=d.getElementById('home-edit-profile');let count=0;edit.addEventListener('click',()=>count++);
 const bundle=fs.readFileSync(__dirname+'/../admin/browser-ui.js','utf8');w.eval(bundle);w.eval(bundle);
 for(const [id,node]of nodes)assert.equal(d.getElementById(id),node,id);
 edit.click();assert.equal(count,1);assert.equal(d.querySelectorAll('#browser-actions-root').length,1);assert.equal(d.querySelectorAll('#command-dialog').length,1);
 await pause();dom.window.close();
});

test('React bridge and real router preserve modified links, cancelled navigation, history and draft identity',async()=>{
 const {dom,w,d}=setup();w.requestAnimationFrame=fn=>w.setTimeout(fn,0);w.scrollTo=()=>{};
 let allowed=true;w.SecondBrainPanels={canLeave:()=>allowed,show:panel=>{
  for(const node of d.querySelectorAll('.workspace-panel'))node.hidden=node.id!=='panel-'+panel;
 }};
 w.SecondBrainWorkspace.snapshot=()=>({feedCount:60,search:'保持する検索'});w.SecondBrainWorkspace.renderRoute=async()=>{};
 w.eval(fs.readFileSync(__dirname+'/../admin/workspace-modes.js','utf8'));await pause();
 const draft=d.getElementById('shared-body');draft.value='保存前の投稿';const nav=d.querySelector('a[data-panel="people"]');
 // JSDOMは修飾キーの別タブ既定動作を再現しない。アプリが処理しないことを先に確認する。
 nav.addEventListener('click',event=>{if(event.ctrlKey){assert.equal(event.defaultPrevented,false);assert.equal(w.location.hash,'#/');event.preventDefault();}});
 nav.dispatchEvent(new w.MouseEvent('click',{button:0,ctrlKey:true,bubbles:true,cancelable:true}));await pause();assert.equal(w.location.hash,'#/');
 allowed=false;nav.click();await pause();assert.equal(w.location.hash,'#/');
 allowed=true;nav.click();await pause();assert.equal(w.location.hash,'#/ai');assert.equal(d.getElementById('shared-body'),draft);assert.equal(draft.value,'保存前の投稿');
 w.history.back();await pause();assert.equal(w.location.hash,'#/');assert.equal(draft.value,'保存前の投稿');
 await pause();dom.window.close();
});
