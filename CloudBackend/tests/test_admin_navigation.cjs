const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('CloudBackend/admin/app.js', 'utf8');
const html = fs.readFileSync('CloudBackend/admin/index.html', 'utf8');
test('every navigation destination switches one panel and its accessible page heading without API calls', () => {
  const names = [...html.matchAll(/data-panel="([^"]+)"/g)].map(m => m[1]);
  const panels = names.map(name => ({id: 'panel-' + name, hidden: name !== 'overview'}));
  const controls = names.map(name => ({dataset:{panel:name}, attrs:{}, addEventListener(_, fn){this.click=fn;},setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];}}));
  let focus=0, scroll=0;
  const elements = {'page-title':{textContent:'',focus(){focus++;}},'page-description':{textContent:''},'persona-dialog':{open:false}};
  const context = {latestOperation:0,message(){},closePersona(){return true;},document:{title:'',querySelectorAll(selector){return selector === '[data-panel]' ? controls : selector === '.operation-result' ? [] : panels;}},window:{scrollTo(){scroll++;}},$:id=>elements[id]};
  const start = source.indexOf('const panelDescriptions =');
  const end = source.indexOf("$('persona-search').addEventListener", start);
  vm.runInNewContext(source.slice(start,end), context);
  for (const control of controls) {
    assert.ok(html.includes('id="panel-' + control.dataset.panel + '"'));
    context.window.SecondBrainPanels.show(control.dataset.panel);
    assert.equal(panels.filter(p=>!p.hidden).length,1);
    assert.equal(panels.find(p=>!p.hidden).id,'panel-'+control.dataset.panel);
    assert.equal(controls.filter(c=>c.attrs['aria-current']==='page').length,1);
    assert.ok(elements['page-title'].textContent);
    assert.equal(elements['page-description'].textContent,'');assert.equal(elements['page-description'].hidden,true);
  }
  assert.equal(focus,0); assert.equal(scroll,0);
  assert.ok(names.includes('architecture'));
});
