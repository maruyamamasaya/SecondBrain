const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {JSDOM}=require('../web-reading/node_modules/jsdom');
function setup(){
 const w=new JSDOM(fs.readFileSync('CloudBackend/admin/index.html','utf8')).window,d=w.document;
 for(const dialog of d.querySelectorAll('dialog')){dialog.showModal=()=>dialog.open=true;dialog.close=()=>dialog.open=false;}
 const source=fs.readFileSync(process.env.SECONDBRAIN_TEST_ADMIN_DIR ? process.env.SECONDBRAIN_TEST_ADMIN_DIR+'/app.js' : 'CloudBackend/admin/app.js','utf8');
 const c={document:d,window:w,Event:w.Event,$:id=>d.getElementById(id),state:{personas:[{id:'a',revision:3}],documents:[]},crypto:{randomUUID:()=> 'stable-new'},pendingScopes:new WeakSet(),message(){},confirm:()=>true};
 vm.createContext(c);vm.runInContext(source.slice(source.indexOf('let personaBaseline ='),source.indexOf('// 一覧用の短い肩書き。')),c);
 return {c,d,run:s=>vm.runInContext(s,c)};
}
test('AI drafts restore fields and document selection independently, retaining the original revision',()=>{
 const h=setup();h.d.getElementById('persona-id').value='a';h.d.getElementById('persona-dialog').open=true;
 h.c.beginPersonaEditing();h.d.getElementById('persona-name').value='未保存A';h.d.getElementById('persona-instructions').value='長い人物設定';h.c.closePersona();
 h.c.state.personas[0].revision=8;
 h.d.getElementById('persona-id').value='';h.d.getElementById('persona-name').value='';h.c.beginPersonaEditing();h.d.getElementById('persona-name').value='未保存の新AI';h.c.keepPersonaDraft();
 h.d.getElementById('persona-id').value='a';h.d.getElementById('persona-name').value='サーバー値';h.c.beginPersonaEditing();
 assert.equal(h.d.getElementById('persona-name').value,'未保存A');assert.equal(h.d.getElementById('persona-instructions').value,'長い人物設定');assert.equal(h.run('personaEditingRevision'),3);
 h.d.getElementById('persona-id').value='';h.c.beginPersonaEditing();assert.equal(h.d.getElementById('persona-name').value,'未保存の新AI');assert.equal(h.run('personaCreateID'),'stable-new');
});
test('AI drafts retain selected references even when a later list omits them',()=>{
 const h=setup();h.c.state.documents=[{id:'doc-a',title:'参照資料',sourcePath:'notes/a.md'}];
 h.d.getElementById('persona-id').value='a';h.d.getElementById('persona-dialog').open=true;
 h.c.renderSourceSettings();h.c.beginPersonaEditing();h.d.querySelector('#persona-documents input').checked=true;h.c.closePersona();
 h.c.state.documents=[];h.c.renderSourceSettings();h.c.beginPersonaEditing();
 assert.equal(h.d.querySelector('#persona-documents input').value,'doc-a');assert.equal(h.d.querySelector('#persona-documents input').checked,true);
});
