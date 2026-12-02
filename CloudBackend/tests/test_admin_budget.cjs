const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function el(){return {textContent:'',value:0,checked:false,dataset:{}}}
function context(){
 const controls=Object.fromEntries(['budget-enabled','budget-limit','budget-warning','budget-status','budget-amount','budget-progress','budget-coverage'].map(k=>[k,el()]));
 const c={$:k=>controls[k],date:x=>x};vm.createContext(c);
 const source=fs.readFileSync(require('node:path').join(__dirname,'../admin/app.js'),'utf8');
 vm.runInContext(source.slice(source.indexOf('let monthlyBudgetState ='),source.indexOf("$('budget-refresh').addEventListener")),c);
 return {c,controls};
}
const view={settings:{enabled:true,limitUsd:'1.00',warningPercent:80,revision:1},month:'2026-11',spentNanoUsd:800000000,limitNanoUsd:1000000000,warning:true,stopped:false,configured:true,baselineUnpriced:1,unknownCalls:0,pending:false,checkedAt:'now'};
test('warning, stop and disabled state distinguish cap from billing and keep full percentage',()=>{
 const {c,controls}=context();c.renderMonthlyBudget(view);
 assert.match(controls['budget-status'].textContent,/80%以上/);assert.equal(controls['budget-progress'].value,80);
 c.renderMonthlyBudget({...view,spentNanoUsd:1200000000,stopped:true,reason:'monthly_budget_reached'});
 assert.match(controls['budget-status'].textContent,/停止/);assert.match(controls['budget-amount'].textContent,/120.0%/);assert.equal(controls['budget-progress'].value,100);
 c.renderMonthlyBudget({...view,warning:false,settings:{...view.settings,enabled:false}});
 assert.match(controls['budget-status'].textContent,/OFF/);
 assert.match(c.budgetReason('monthly_budget_unconfirmed'),/未確認/);
});
test('failed refresh clears stale amounts and prevents using an old revision',async()=>{
 const {c,controls}=context();c.renderMonthlyBudget(view);c.api=async()=>{throw Error('offline')};
 await assert.rejects(c.loadMonthlyBudget(),/offline/);
 assert.equal(controls['budget-amount'].textContent,'');assert.equal(controls['budget-progress'].value,0);
 assert.equal(vm.runInContext('monthlyBudgetState',c),null);
});
