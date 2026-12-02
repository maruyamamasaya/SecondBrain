const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../admin/app.js'),'utf8');
function setup(){
 let resolve,epoch=1,renders=0;
 const context={personaFiltersRestored:false,restorePersonaListFilters(){},window:{SecondBrainPersonaCache:{generation:()=>epoch,save(){}}},state:{personas:[]},api:()=>new Promise(r=>{resolve=r;}),renderPersonaCards(){renders++;},renderPersonaGenres(){},filterList(){}};
 vm.createContext(context);vm.runInContext(source.slice(source.indexOf('let personaDisplayRequest'),source.indexOf('async function load('))+'\nglobalThis.load=loadPersonaDisplay;',context);
 return {context,resolve:data=>resolve(data),invalidate:()=>epoch++,renders:()=>renders};
}
test('persona images become available independently of operational statistics',async()=>{
 const h=setup(),pending=h.context.load();h.resolve({items:[{id:'ai',icon:{sha256:'hash'}}]});await pending;
 assert.equal(h.context.state.personas[0].icon.sha256,'hash');assert.equal(h.renders(),1);
});
test('logout while fetching prevents persona data from being restored',async()=>{
 const h=setup(),pending=h.context.load();h.invalidate();h.resolve({items:[{id:'private-ai'}]});await pending;
 assert.equal(h.context.state.personas.length,0);assert.equal(h.renders(),0);
});
