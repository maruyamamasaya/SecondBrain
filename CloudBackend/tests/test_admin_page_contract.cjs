const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
test('all navigation destinations and startup settings exist exactly once in HTML',()=>{
 const html=fs.readFileSync(path.join(__dirname,'../admin/index.html'),'utf8');
 const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
 const panels=[...html.matchAll(/data-panel="([^"]+)"/g)].map(m=>'panel-'+m[1]);
 for(const id of [...panels,'settings-form','secret-form','enabled','daily-limit','model','key-status','api-key','stop','personas']) {
  assert.equal(ids.filter(v=>v===id).length,1,`${id} must exist exactly once`);
 }
});
