const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(process.env.SECONDBRAIN_TEST_ADMIN_DIR ? process.env.SECONDBRAIN_TEST_ADMIN_DIR+'/app.js' : 'CloudBackend/admin/app.js','utf8');
function element(tag='div') {
 return {tagName:tag.toUpperCase(),children:[],disabled:false,attrs:{},textContent:'',isConnected:false,
 append(...nodes){this.children.push(...nodes);nodes.forEach(n=>{n.parentElement=this;n.isConnected=true;});},replaceChildren(){this.children=[];},
 querySelectorAll(){return this.children;},querySelector(){return null;},closest(){return null;},
 setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];},remove(){this.isConnected=false;}};
}
function safetyContext(){
 const form=element('form'), button=element('button'), disabled=element('input'), field=element('input'), other=element('button');
 disabled.disabled=true;button.textContent='保存';form.append(button,disabled,field);
 button.closest=q=>q.includes('form')?form:null;form.closest=q=>q.includes('form')?form:null;
 const dialog={open:true,close(){this.open=false;}};
 const parent=element();parent.append(form);
 form.querySelector=()=>button;
 const controls={'persona-form':form,'persona-dialog':dialog,'persona-id':{value:'a'}};let notifications=[],confirmations=0,allow=false;
 const c={state:{personas:[{id:'a',revision:2}]},crypto:{randomUUID:()=> 'new'},document:{createElement:element,activeElement:button},$:id=>controls[id],message:x=>notifications.push(x),confirm:()=>{confirmations++;return allow;}};
 vm.createContext(c);vm.runInContext(source.slice(source.indexOf('const pendingScopes ='),source.indexOf('function renderSourceSettings')),c);
 return {c,form,button,disabled,field,other,dialog,notifications,get confirmations(){return confirmations},allow(){allow=true;}};
}
test('only the target form locks, duplicates are ignored and original disabled states survive failure',async()=>{
 const h=safetyContext();let release;let calls=0;
 const pending=h.c.run(()=>{calls++;return new Promise(r=>release=r)},h.button);
 assert.equal(h.button.disabled,true);assert.equal(h.field.disabled,true);assert.equal(h.other.disabled,false);
 assert.equal(await h.c.run(()=>calls++,h.button),false);assert.equal(calls,1);
 release();await pending;
 assert.equal(h.button.disabled,false);assert.equal(h.field.disabled,false);assert.equal(h.disabled.disabled,true);assert.equal(h.button.textContent,'保存');
 assert.equal(await h.c.run(()=>{throw Error('保存できません')},h.button),false);
 assert.equal(h.disabled.disabled,true);assert.match(h.form.parentElement.children.at(-1).textContent,/保存できません/);
});
test('closing preserves dirty AI fields without a discard confirmation',()=>{
 const h=safetyContext();h.c.beginPersonaEditing();assert.equal(h.c.canLeavePersona(),true);
 h.field.value='編集した本文';assert.equal(h.c.closePersona(),true);assert.equal(h.dialog.open,false);
 assert.equal(h.field.value,'編集した本文');assert.equal(h.confirmations,0);
 assert.equal(vm.runInContext('personaDrafts.size',h.c),1);
});
test('saving editor cannot close until save finishes',async()=>{
 const h=safetyContext();h.c.beginPersonaEditing();let release;
 const pending=h.c.run(()=>new Promise(r=>release=r),h.form);
 assert.equal(h.c.closePersona(),false);assert.equal(h.dialog.open,true);
 release();await pending;assert.equal(h.c.closePersona(),true);
});
test('older operations cannot replace the latest result message',async()=>{
 const h=safetyContext();let release;
 const pending=h.c.run(()=>new Promise(r=>release=r),h.button);
 await h.c.run(async()=> '最新の操作結果',h.other);release('古い結果');await pending;
 assert.equal(h.notifications.at(-1),'最新の操作結果');
});
function importContext(){
 const controls=Object.fromEntries(['document-import-list','document-import-preview','document-import-confirm'].map(id=>[id,element()]));
 const writes=[];let fail=false,refreshFail=false,ids=0;
 const c={document:{createElement:element},$:id=>controls[id],state:{documents:[{id:'old',sourcePath:'same.md',revision:4}]},
 crypto:{randomUUID:()=>`new-${++ids}`},setTimeout:f=>f(),load:async()=>{if(refreshFail)throw Error('取得失敗')},
 api:async(path,method,value)=>{writes.push({path,method,value});if(fail&&path.endsWith('new-1'))throw Error('通信失敗');}};
 vm.createContext(c);vm.runInContext(source.slice(source.indexOf('let documentImportPlan ='),source.indexOf("$('documents-input').addEventListener")),c);
 return {c,controls,writes,fail(){fail=true},recover(){fail=false},refreshFail(){refreshFail=true}};
}
const file=(name,body='本文')=>({name,size:10,text:async()=>body});
test('import selection previews new/update and makes no writes before confirmation',async()=>{
 const h=importContext();await h.c.prepareDocumentImport([file('same.md'),file('new.md')]);
 assert.equal(h.writes.length,0);assert.match(h.controls['document-import-list'].children[0].textContent,/更新/);assert.match(h.controls['document-import-list'].children[1].textContent,/新規/);
 await h.c.importPreparedDocuments();assert.equal(h.writes[0].value.revision,4);assert.equal(h.writes[0].path,'/v1/documents/old');
});
test('partial import retries only incomplete files using the same ID and reports refresh failure separately',async()=>{
 const h=importContext();await h.c.prepareDocumentImport([file('same.md'),file('new.md'),file('later.md')]);h.fail();
 assert.match(await h.c.importPreparedDocuments(),/保存済み 1件.*未完了 2件/);assert.equal(h.writes.length,2);
 h.recover();h.refreshFail();const message=await h.c.importPreparedDocuments();
 assert.equal(h.writes.length,4);assert.equal(h.writes[1].path,h.writes[2].path);assert.equal(h.writes.filter(w=>w.path.endsWith('old')).length,1);
 assert.match(message,/保存済み 3件.*一覧の更新に失敗/);
});
test('invalid duplicate, empty and over-limit selections never write',async()=>{
 const h=importContext();await assert.rejects(h.c.prepareDocumentImport([file('x.md'),file('x.md')]),/同名/);
 await assert.rejects(h.c.prepareDocumentImport([file('x.md',' ')]),/空/);
 h.c.state.documents=Array.from({length:200},()=>({sourcePath:'old.md'}));await assert.rejects(h.c.prepareDocumentImport([file('x.md')]),/上限200/);
 assert.equal(h.writes.length,0);
});

test('invalid replacement preserves the previous import plan and stable IDs',async()=>{
 const h=importContext();await h.c.prepareDocumentImport([file('keep.md')]);
 await assert.rejects(h.c.prepareDocumentImport([file('invalid.md',' ')]),/空/);
 assert.match(h.controls['document-import-list'].children[0].textContent,/keep.md/);
 await h.c.importPreparedDocuments();assert.equal(h.writes[0].path,'/v1/documents/new-1');
});
