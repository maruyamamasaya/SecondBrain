const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const admin=path.join(__dirname,'../admin');
function setup(){
 function element(){return {children:[],value:'',dataset:{},attrs:{},append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},addEventListener(event,callback){this[event]=callback},setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this[k]},querySelectorAll(){return this.children}}}
 const controls=Object.fromEntries(['persona-header-template','persona-header-choices','persona-header-preview'].map(id=>[id,element()]));
 const ctx={window:{},document:{createElement:element},$:id=>controls[id]};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(admin,'persona-headers.js'),'utf8'),ctx);
 const source=fs.readFileSync(path.join(admin,'app.js'),'utf8');
 const start=source.indexOf('function renderHeaderSettings('),end=source.indexOf("$('assign-persona-headers').addEventListener",start);
 assert.ok(start>=0 && end>start,'header preview functions must precede assignment handler');
 vm.runInContext(source.slice(start,end),ctx);
 return {ctx,controls,catalog:ctx.window.SecondBrainPersonaHeaders};
}
test('20 bundled images have safe IDs and assets; unknown values cannot become URLs',()=>{
 const {catalog}=setup();assert.equal(catalog.templates.length,20);assert.equal(new Set(catalog.templates.map(t=>t.id)).size,20);
 for(const template of catalog.templates){assert.match(template.id,/^[a-z]+$/);const svg=fs.readFileSync(path.join(admin,catalog.url(template.id)),'utf8');assert.match(svg,/<svg /);assert.ok(svg.includes(template.name));assert.doesNotMatch(svg,/<script|href=/);}
 for(const bad of ['../../bad','https://example.org','',null])assert.equal(catalog.url(bad),'');
});
test('editing previews saved selection, supports selecting and resetting, and clears on new AI',()=>{
 const {ctx,controls}=setup();ctx.renderHeaderSettings({headerTemplateId:'sakura'});
 const select=controls['persona-header-template'],preview=controls['persona-header-preview'];assert.equal(select.value,'sakura');assert.equal(preview.src,'persona-headers/sakura.svg');assert.equal(preview.hidden,false);
 const choices=controls['persona-header-choices'].children;assert.equal(choices.length,20);choices.find(b=>b.dataset.template==='night').click();assert.equal(select.value,'night');assert.equal(preview.src,'persona-headers/night.svg');assert.equal(choices.find(b=>b.dataset.template==='night').attrs['aria-pressed'],'true');
 select.value='';select.onchange();assert.equal(preview.hidden,true);assert.equal(preview.src,undefined);
 ctx.renderHeaderSettings();assert.equal(select.value,'');ctx.renderHeaderSettings({headerTemplateId:'unknown'});assert.equal(select.value,'');
});
