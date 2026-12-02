const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('CloudBackend/admin/app.js','utf8');
function setup(raw=null,fail=false){
 const controls={'persona-search':{value:''},'persona-genre':{value:'',children:[{value:''},{value:'VTuber'}]},'persona-following-only':{checked:false}};
 const storage=new Map(raw===null?[]:[['secondbrain.aiList.filters.v1',raw]]);let filtered=0,notice='';
 const c={$:id=>controls[id],filterList:()=>filtered++,message:value=>notice=value,localStorage:{getItem:k=>{if(fail)throw Error('blocked');return storage.get(k)||null;},setItem:(k,v)=>{if(fail)throw Error('blocked');storage.set(k,v);}}};
 vm.runInNewContext(source.slice(source.indexOf('function readPersonaListFilters'),source.indexOf('function renderPersonaGenres')),c);
 return {c,controls,storage,filtered:()=>filtered,notice:()=>notice};
}
test('all three AI filters survive a fresh screen and reset together',()=>{
 const h=setup();h.controls['persona-search'].value='かな';h.controls['persona-genre'].value='VTuber';h.controls['persona-following-only'].checked=true;h.c.changePersonaListFilters();
 const fresh=setup(h.storage.get('secondbrain.aiList.filters.v1'));fresh.c.restorePersonaListFilters();
 assert.equal(fresh.controls['persona-search'].value,'かな');assert.equal(fresh.controls['persona-genre'].value,'VTuber');assert.equal(fresh.controls['persona-following-only'].checked,true);
 fresh.c.resetPersonaListFilters();assert.deepEqual(JSON.parse(fresh.storage.get('secondbrain.aiList.filters.v1')),{search:'',genre:'',followingOnly:false});assert.equal(fresh.filtered(),1);
});
test('corrupt or unavailable storage uses defaults, and removed genres preserve other filters',()=>{
 for(const raw of ['broken','null','[]','{"search":{},"genre":1,"followingOnly":"true"}']){
  const h=setup(raw);h.c.restorePersonaListFilters();assert.equal(h.controls['persona-search'].value,'');assert.equal(h.controls['persona-following-only'].checked,false);
 }
 const h=setup('{"search":"AI","genre":"removed","followingOnly":true}');h.c.restorePersonaListFilters();assert.equal(h.controls['persona-search'].value,'AI');assert.equal(h.controls['persona-genre'].value,'');assert.equal(h.controls['persona-following-only'].checked,true);
 const blocked=setup(null,true);blocked.c.restorePersonaListFilters();blocked.c.changePersonaListFilters();assert.match(blocked.notice(),/保存できません/);assert.equal(blocked.filtered(),1);
});
