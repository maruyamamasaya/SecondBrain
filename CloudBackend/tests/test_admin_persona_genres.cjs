const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../admin/app.js'), 'utf8');
test('genres support multiple tags, retain unknown people and combine search and genre', () => {
  const rows = [
    {id:'coffee',followerCount:1,dataset:{personaId:'coffee',genres:'["コーヒー"]',search:'しずく'},textContent:'珈琲抽出室'},
    {id:'tech',followerCount:0,dataset:{personaId:'tech',genres:'["AI・テック"]',search:'あかり'},textContent:'AIモデル通信'},
  ];
  const controls = {personas:{children:rows},'persona-search':{value:''},'persona-genre':{value:'コーヒー'},'persona-visible-count':{},'persona-following-only':{checked:false}};
  const c = {$:id=>controls[id],state:{personas:rows}}; vm.createContext(c);
  vm.runInContext(source.slice(source.indexOf('function personaGenres'),source.indexOf('function renderImageSettings')),c);
  vm.runInContext(source.slice(source.indexOf('function filterList'),source.indexOf('const panelDescriptions')),c);
  assert.equal(JSON.stringify(c.personaGenres({name:'珈琲AI',topics:'開発'})),JSON.stringify(['コーヒー','AI・テック']));
  assert.equal(JSON.stringify(c.personaGenres({name:'みなと放送部',topics:'Mrs. GREEN APPLE 音楽'})),JSON.stringify(['音楽']));
  assert.equal(JSON.stringify(c.personaGenres({name:'未知の人'})),JSON.stringify(['日常・会話']));
  assert.equal(JSON.stringify(c.personaGenres({name:'つむぎ',topics:'アニメ新作'})),JSON.stringify(['アニメ・漫画']));
  assert.equal(JSON.stringify(c.personaGenres({name:'かな',topics:'VTuber 音楽'})),JSON.stringify(['音楽','VTuber']));
  assert.equal(JSON.stringify(c.personaGenres({name:'レン',topics:'ポケモン'})),JSON.stringify(['ゲーム']));
  assert.ok(c.personaGenres({accountRole:'bot',name:'天気bot',topics:'天気'}).includes('bot（定時情報）'));
  c.filterList('personas','persona-search'); assert.equal(rows[0].hidden,false);assert.equal(rows[1].hidden,true);
  controls['persona-search'].value='あかり';c.filterList('personas','persona-search');assert.equal(rows[0].hidden,true);assert.equal(rows[1].hidden,true);
  controls['persona-genre'].value='';c.filterList('personas','persona-search');assert.equal(rows[1].hidden,false);
  controls['persona-search'].value='';c.filterList('personas','persona-search');assert.ok(rows.every(r=>!r.hidden));
  controls['persona-following-only'].checked=true;c.filterList('personas','persona-search');assert.equal(rows[0].hidden,false);assert.equal(rows[1].hidden,true);
});
