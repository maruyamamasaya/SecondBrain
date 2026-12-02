const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
function context(rows) {
  const controls = {
    'persona-document-search': {value:''},
    'persona-documents-selected-only': {checked:false},
    'persona-document-count': {textContent:''},
    'persona-documents': {children:rows},
  };
  const c = {$:id=>controls[id]};
  const source=fs.readFileSync(path.join(__dirname,'../admin/app.js'),'utf8');
  vm.createContext(c);
  vm.runInContext(source.slice(source.indexOf('function filterSourceDocuments('),source.indexOf('function openPersona(')),c);
  return {c,controls};
}
const row=(text,checked)=>({textContent:text,hidden:false,querySelector:()=>({checked})});
test('source search and selected-only compose without changing selected items',()=>{
  const rows=[row('Swift mac-notes/a.md',true),row('Design b.md',false),row('Swift c.md',false)];
  const {c,controls}=context(rows);
  controls['persona-document-search'].value='swift';
  c.filterSourceDocuments();
  assert.deepEqual(rows.map(r=>r.hidden),[false,true,false]);
  controls['persona-documents-selected-only'].checked=true;
  c.filterSourceDocuments();
  assert.deepEqual(rows.map(r=>r.hidden),[false,true,true]);
  assert.match(controls['persona-document-count'].textContent,/選択 1件 ／ 表示 1件/);
  controls['persona-document-search'].value='';
  controls['persona-documents-selected-only'].checked=false;
  c.filterSourceDocuments();
  assert.deepEqual(rows.map(r=>r.hidden),[false,false,false]);
  assert.equal(rows[0].querySelector().checked,true);
});
test('provenance distinguishes owner web, Mac sync, machine service and unknown history',()=>{
  const {c}=context([]);
  assert.equal(c.documentActor('owner','admin'),'所有者（管理画面）');
  assert.equal(c.documentActor('owner','notes_sync'),'所有者（Mac同期）');
  assert.equal(c.documentActor('sync_service','machine_sync'),'資料同期サービス');
  assert.equal(c.documentActor(undefined,undefined),'未記録');
});

function folderContext() {
  const el = () => ({children:[], textContent:'', open:false, append(...items){this.children.push(...items)}, replaceChildren(){this.children=[]}, addEventListener(){}});
  const controls = {'document-search':{value:''}, 'document-count':el(), documents:el()};
  const c = {$:id=>controls[id], document:{createElement:el}, state:{documents:[
    {id:'1',title:'Swift',sourcePath:'mac-notes/dev/swift.md'},
    {id:'2',title:'Design',sourcePath:'mac-notes/design.md'},
    {id:'3',title:'Direct',sourcePath:'direct.md'}
  ],personas:[{name:'案内役',documentIds:['1']}]}, renderDocumentRow:(parent,d)=>parent.append({id:d.id})};
  vm.createContext(c);
  const js=fs.readFileSync(path.join(__dirname,'../admin/app.js'),'utf8');
  vm.runInContext(js.slice(js.indexOf('function documentTree('),js.indexOf('function renderDocumentRow(')),c);
  return {c,controls};
}
test('folders count descendants, keep root files and collapse initially',()=>{
  const {c,controls}=folderContext();c.renderDocumentFolders();
  const folder=controls.documents.children[0];
  assert.equal(folder.children[0].textContent,'mac-notes（2件）');
  assert.equal(folder.open,false);
  assert.equal(folder.children[1].children[0].children[0].textContent,'dev（1件）');
  assert.equal(controls.documents.children[1].id,'3');
  assert.equal(controls['document-count'].textContent,'3件');
});
test('search opens matching ancestors, counts matches and restores collapsed browsing',()=>{
  const {c,controls}=folderContext();controls['document-search'].value='案内役';c.renderDocumentFolders();
  const folder=controls.documents.children[0];
  assert.equal(folder.children[0].textContent,'mac-notes（1 / 2件）');
  assert.equal(folder.open,true);
  assert.equal(folder.children[1].children[0].open,true);
  assert.equal(controls['document-count'].textContent,'表示 1件 ／ 全 3件');
  controls['document-search'].value='no match';c.renderDocumentFolders();
  assert.equal(controls.documents.children[0].textContent,'一致する資料はありません。');
  controls['document-search'].value='';c.renderDocumentFolders();
  assert.equal(controls.documents.children[0].open,false);
  assert.equal(c.state.documents.length,3);
});
