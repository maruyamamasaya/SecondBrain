const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
test('backup differences retain text safely and distinguish unset, ON and OFF',()=>{
  const source=fs.readFileSync(path.join(__dirname,'../admin/app.js'),'utf8');
  const c={};vm.createContext(c);
  vm.runInContext(source.slice(source.indexOf('function backupValue('),source.indexOf('function renderPersonaRestore(')),c);
  assert.equal(c.backupValue(null),'未設定');
  assert.equal(c.backupValue(false),'OFF');
  assert.equal(c.backupValue(true),'ON');
  assert.equal(c.backupValue('<script>text</script>'),'<script>text</script>');
  assert.match(c.backupValue(['one','two']),/one/);
});

test('file and paste inputs share Japanese errors and reject incompatible formats',()=>{
  const source=fs.readFileSync(path.join(__dirname,'../admin/app.js'),'utf8');
  const c={};vm.createContext(c);
  vm.runInContext(source.slice(source.indexOf('function parsePersonaBackup('),source.indexOf('function backupValue(')),c);
  assert.throws(()=>c.parsePersonaBackup('{bad'),/JSONを読み込めません/);
  assert.throws(()=>c.parsePersonaBackup('{"version":1}'),/管理画面から/);
  assert.equal(c.parsePersonaBackup('{"format":"secondbrain-persona-settings","version":1,"personas":[]}').version,1);
});
