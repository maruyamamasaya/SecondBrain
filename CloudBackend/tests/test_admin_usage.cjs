const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../admin/app.js'),'utf8');
function element(){return {value:'',textContent:'',children:[],append(...xs){this.children.push(...xs)},replaceChildren(...xs){this.children=xs}}}
function setup(){
 const ids=['usage-persona','usage-period','usage-range','usage-totals','usage-rows','usage-estimate-note','usage-estimate-models','usage-pricing-date','usage-pricing-rates','usage-cost-summary','usage-cost-rows'];
 const controls=Object.fromEntries(ids.map(k=>[k,element()]));
 const c={$:k=>controls[k],document:{createElement:element},date:x=>x,article:(parent,title,value)=>parent.append({title,value})};
 vm.createContext(c);
 vm.runInContext(source.slice(source.indexOf('let usageSnapshot ='),source.indexOf("$('usage-refresh').addEventListener")),c);
 return {c,controls};
}
const row={personaId:'a',personaName:'<script>name</script>',generations:2,posts:2,articles:0,images:1,inputTokens:100,outputTokens:20,searchInputTokens:4,searchOutputTokens:2,missing:1,searchMissing:1};
test('filter totals, safe names and incomplete range remain visible',()=>{
 const {c,controls}=setup();
 c.data={startAt:'start',endAt:'end',checkedAt:'now',coverage:[{kind:'POSTS',count:1000,truncated:true,oldestAt:'old'}],items:[row,{...row,personaId:'b',generations:1}]};
 controls['usage-persona'].value='a';
 vm.runInContext('usageSnapshot=data;renderUsage()',c);
 assert.match(controls['usage-range'].textContent,/取得上限.*一部のみ/);
 assert.equal(controls['usage-rows'].children.length,1);
 assert.equal(controls['usage-rows'].children[0].children[0].textContent,row.personaName);
 assert.equal(controls['usage-totals'].children[0].value,'2回');
 assert.match(controls['usage-rows'].children[0].children[5].textContent,/未記録 1件/);
});
test('failed refresh clears old totals and requests can be retried',async()=>{
 const {c,controls}=setup();c.api=async()=>{throw Error('offline')};
 await assert.rejects(c.loadUsage(),/offline/);
 assert.match(controls['usage-range'].textContent,/取得できません/);
 assert.equal(controls['usage-rows'].children.length,0);
 assert.equal(controls['usage-totals'].children.length,0);
});

test('cost distinguishes unknown, partial, zero and sub-micro amounts and follows persona filter',()=>{
 const {c,controls}=setup();
 assert.equal(c.usageEstimateAmount({priced:0,unpriced:1,nanoUsd:0}),'未計算');
 assert.equal(c.usageEstimateAmount({priced:0,unpriced:0,nanoUsd:0}),'—');
 assert.equal(c.usageEstimateAmount({priced:1,unpriced:0,nanoUsd:0}),'$0.000000');
 assert.equal(c.usageEstimateAmount({priced:1,unpriced:1,nanoUsd:20000}),'$0.000020（一部）');
 assert.equal(c.usageEstimateAmount({priced:1,unpriced:0,nanoUsd:20}),'<$0.000001');
 const model={model:'gpt-5.6-luna',calls:1,inputTokens:1000,outputTokens:10,cachedInputTokens:0,nanoUsd:212000,priced:1,unpriced:0,cacheAssumed:1};
 c.data={startAt:'start',endAt:'end',checkedAt:'now',coverage:[],pricing:{checkedAt:'2026-11-20',rates:[]},items:[{...row,estimate:{...model,models:[model]}},{...row,personaId:'b',estimate:{...model,nanoUsd:900000,models:[model]}}]};
 controls['usage-persona'].value='a';vm.runInContext('usageSnapshot=data;renderUsage()',c);
 assert.equal(controls['usage-totals'].children[4].value,'$0.000212');
 assert.equal(controls['usage-rows'].children[0].children[7].textContent,'gpt-5.6-luna');
 assert.match(controls['usage-estimate-note'].textContent,/キャッシュ内訳なし 1/);
 assert.match(controls['usage-pricing-date'].textContent,/2026-11-20/);
});

test('body, image and search costs filter together and total only the recorded charges',()=>{
 const {c,controls}=setup();
 const part=n=>({nanoUsd:n,priced:1,unpriced:0,cacheAssumed:0,models:[]});
 c.data={startAt:'start',endAt:'end',checkedAt:'now',coverage:[],pricing:{rates:[]},items:[{...row,costBreakdown:{body:part(320000),images:part(6500000),search:part(20032000)},estimate:part(26852000)},{...row,personaId:'b',costBreakdown:{body:part(5000000),images:part(0),search:part(0)},estimate:part(5000000)}]};
 controls['usage-persona'].value='a';vm.runInContext('usageSnapshot=data;renderUsage()',c);
 const cells=controls['usage-cost-rows'].children[0].children.map(c=>c.textContent);
 assert.deepEqual(cells,[row.personaName,'$0.000320','$0.006500','$0.020032','$0.026852']);
 assert.match(controls['usage-cost-summary'].textContent,/本文 \$0.000320.*画像 \$0.006500.*検索 \$0.020032/);
});
