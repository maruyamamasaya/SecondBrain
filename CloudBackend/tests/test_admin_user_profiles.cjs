const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
function setup(profiles=[], saved=null){
 const events={},elements=new Map(),storage=new Map(saved?[['secondbrain.userProfile.v1',JSON.stringify(saved)]]:[]),calls=[];let fail=false,reloads=0,allow=true,confirmations=0,gate=null;
 const get=id=>{if(!elements.has(id))elements.set(id,{classList:{add(){}},querySelector(){return null;},prepend(v){this.children.unshift(v);},value:'',textContent:'',disabled:false,children:[],listeners:{},showModal(){this.open=true;},close(){this.open=false;},replaceChildren(){this.children=[];},append(v){this.children.push(v);},addEventListener(n,f){this.listeners[n]=f;}});return elements.get(id);};
 const context={confirm:()=>{confirmations++;return allow;},document:{getElementById:get,createElement:()=>({children:[],append(v){this.children.push(v);},listeners:{},addEventListener(n,f){this.listeners[n]=f;}})},localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},window:{addEventListener(n,f){events[n]=f;},location:{reload(){reloads++;}}},
 api:async(path,method='GET',body)=>{calls.push({path,method,body});if(gate)await gate;if(fail)throw Error('競合');if(path==='/v1/profiles'&&method==='GET')return{items:profiles};if(method==='POST')return{id:'new',handle:body.handle,displayName:body.displayName,revision:1};if(method==='PUT')return{...profiles[0],...body,revision:body.revision+1};const p=profiles.find(p=>path.endsWith('/'+p.id)||path.endsWith('/'+p.handle));if(!p)throw Error('未登録');return p;}};
 vm.runInNewContext(fs.readFileSync(process.env.SECONDBRAIN_TEST_ADMIN_DIR ? process.env.SECONDBRAIN_TEST_ADMIN_DIR+'/user-profiles.js' : 'CloudBackend/admin/user-profiles.js','utf8'),context);
 return{events,get,storage,calls,app:context.window.SecondBrainUserProfiles,setFail:v=>fail=v,reloads:()=>reloads,setAllow:v=>allow=v,confirmations:()=>confirmations,setGate:v=>gate=v};
}
const alice={id:'a',handle:'alice',displayName:'<script>名前</script>',revision:2,legacy:true,iconJPEG:'/9j/dGVzdA=='};
test('AWS profile updates name and avatar using text and image nodes; local pointer excludes image',async()=>{
 const h=setup([alice]);assert.equal(await h.app.load(),true);assert.equal(h.get('self-profile-name').textContent,alice.displayName);assert.equal(h.get('self-profile-handle').textContent,'@alice');assert.equal(h.get('self-profile-avatar').children[0].src,'data:image/jpeg;base64,'+alice.iconJPEG);assert.equal(JSON.parse(h.storage.get('secondbrain.userProfile.v1')).iconJPEG,undefined);
});
test('unknown @ID or network failure leaves selected profile and screen in place',async()=>{
 const h=setup([alice]);await h.app.load();h.get('user-profile-select').value='missing';await h.get('user-profile-switch').listeners.click();assert.equal(h.app.current.id,'a');assert.equal(h.reloads(),0);assert.match(h.get('user-profile-status').textContent,/未登録/);
});
test('creation selects explicit @ID and reloads; empty workspace requests first profile',async()=>{
 const h=setup();assert.equal(await h.app.load(),false);h.get('user-profile-target').value='@New_ID';h.get('user-profile-name').value='新しい自分';await h.get('user-profile-create').listeners.click();assert.equal(h.app.current.handle,'new_id');assert.equal(h.reloads(),1);
});
test('save keeps image and passes displayed revision; failure retains input',async()=>{
 const h=setup([alice]);await h.app.load();h.get('user-profile-name').value='変更';h.setFail(true);await h.get('user-profile-save').listeners.click();assert.equal(h.get('user-profile-name').value,'変更');assert.equal(h.app.current.revision,2);h.setFail(false);await h.get('user-profile-save').listeners.click();const saved=h.calls.find(v=>v.method==='PUT');assert.equal(saved.body.iconJPEG,alice.iconJPEG);assert.equal(saved.body.revision,2);assert.equal(h.app.current.displayName,'変更');
});

test('switch options show names and handles and switch by stable ID',async()=>{const bob={id:'b',handle:'sub',displayName:'masaya',revision:1};const h=setup([alice,bob]);await h.app.load();assert.equal(h.get('user-profile-select').children[1].textContent,'masaya · @sub');h.get('user-profile-select').value='b';await h.get('user-profile-switch').listeners.click();assert.equal(h.app.current.id,'b');assert.equal(h.reloads(),1);});

test('edit and switch buttons open separate screens; switching uses a row and stable UUID',async()=>{
 const bob={id:'b',handle:'bob',displayName:'別の自分',revision:1};const h=setup([alice,bob]);await h.app.load();
 await h.get('home-edit-profile').listeners.click();assert.equal(h.get('user-profile-dialog').open,true);assert.equal(h.get('user-profile-switch-fields').hidden,true);assert.equal(h.get('user-profile-name').value,alice.displayName);
 h.get('user-profile-name').value='保存しない変更';h.get('user-profile-close').listeners.click();assert.equal(h.get('user-profile-dialog').open,false);
 await h.get('reader-switch-profile').listeners.click();assert.equal(h.get('user-profile-edit-fields').hidden,true);const rows=h.get('user-profile-quick-list').children;assert.equal(rows[0].disabled,true);assert.match(rows[0].textContent,/選択中/);await rows[1].listeners.click();assert.equal(h.app.current.id,'b');assert.equal(h.reloads(),1);
});
test('failed switch preserves current profile and supports retry',async()=>{
 const h=setup([alice]);await h.app.load();h.setFail(true);await h.app.open('switch');assert.equal(h.app.current.id,'a');assert.equal(h.get('user-profile-dialog').open,true);assert.match(h.get('user-profile-status').textContent,/競合/);h.setFail(false);await h.get('user-profile-retry').listeners.click();assert.equal(h.get('user-profile-quick-list').children.length,1);
});

test('close and Escape keep the edit draft; reopening restores it and save clears it',async()=>{
 const h=setup([alice]);await h.app.load();await h.app.open('edit');
 h.get('user-profile-name').value='変更';assert.equal(h.app.close(),true);assert.equal(h.confirmations(),0);
 await h.app.load();await h.app.open('edit');assert.equal(h.get('user-profile-name').value,'変更');
 let prevented=false;h.get('user-profile-dialog').listeners.cancel({preventDefault(){prevented=true;}});assert.equal(prevented,true);
 await h.app.open('edit');assert.equal(h.get('user-profile-name').value,'変更');
 await h.get('user-profile-save').listeners.click();assert.equal(h.app.close(),true);
 let guarded=false;h.events.beforeunload({preventDefault(){guarded=true;}});assert.equal(guarded,false);
});
test('pending profile save blocks every close path and failure retains dirty input for confirmation',async()=>{
 const h=setup([alice]);await h.app.load();await h.app.open('edit');h.get('user-profile-name').value='保持';
 let release;h.setGate(new Promise(r=>release=r));h.setFail(true);
 const saving=h.get('user-profile-save').listeners.click();assert.equal(h.get('user-profile-name').disabled,true);
 assert.equal(h.app.close(),false);h.get('user-profile-dialog').listeners.cancel({preventDefault(){}});assert.equal(h.get('user-profile-dialog').open,true);assert.equal(h.confirmations(),0);
 release();await saving;h.setGate(null);assert.equal(h.get('user-profile-name').disabled,false);assert.equal(h.get('user-profile-name').value,'保持');h.setAllow(false);assert.equal(h.app.close(),true);await h.app.open('edit');assert.equal(h.get('user-profile-name').value,'保持');
});

test('late refresh and a refresh during editing cannot replace draft fields or displayed revision',async()=>{
 const profiles=[{...alice}];const h=setup(profiles);await h.app.load();let release;
 h.setGate(new Promise(r=>release=r));const oldLoad=h.app.load();await h.app.open('edit');
 h.get('user-profile-name').value='未保存';profiles[0]={...alice,revision:9,displayName:'サーバー更新'};
 release();await oldLoad;h.setGate(null);await h.app.load();
 assert.equal(h.get('user-profile-name').value,'未保存');assert.equal(h.app.current.revision,2);
 h.setAllow(false);assert.equal(h.app.close(),true);await h.app.open('edit');assert.equal(h.get('user-profile-name').value,'未保存');
});
test('page exit protects dirty or pending profiles, but a successful selection clears the exit guard',async()=>{
 const h=setup([alice]);await h.app.load();await h.app.open('edit');
 const attempt=()=>{let prevented=false;const event={preventDefault(){prevented=true;}};h.events.beforeunload(event);return prevented;};
 assert.equal(attempt(),false);h.get('user-profile-name').value='変更';assert.equal(attempt(),true);
 h.setAllow(true);h.app.close();await h.app.open('switch');
 let release;h.setGate(new Promise(r=>release=r));const selecting=h.get('user-profile-switch').listeners.click();
 assert.equal(attempt(),true);release();await selecting;assert.equal(h.reloads(),1);assert.equal(attempt(),false);
});
