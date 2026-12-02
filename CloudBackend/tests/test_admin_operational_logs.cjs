const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const path=require('node:path');
const esbuild=require('../web-reading/node_modules/esbuild');
const bundle=esbuild.buildSync({entryPoints:[path.join(__dirname,'../web-reading/operational-logs.jsx')],bundle:true,write:false,format:'iife',globalName:'Logs',platform:'browser'}).outputFiles[0].text;
const ctx={console,setTimeout,clearTimeout};vm.createContext(ctx);vm.runInContext(bundle,ctx);
const warning=ctx.Logs.costWarning;
const now=new Date('2026-11-23T12:00:00Z');
const cost=(values)=>({state:'ok',checkedAt:now.toISOString(),daily:[{date:'2026-11-22',services:values.map(([name,amount])=>({name,amount}))}]});
test('daily warning is per service, not account or month total',()=>{
 assert.match(warning(cost([['S3','1'],['Lambda','3']]),now),/注意：S3 1.00 USD/);
 assert.match(warning(cost([['S3','0.99']]),now),/1 USD以上のサービスはありません/);
 assert.match(warning(cost([['S3','2.99']]),now),/注意：S3 2.99 USD/);
 assert.match(warning(cost([['S3','1'],['Lambda','3']]),now),/警告：Lambda 3.00 USD/);
 assert.match(warning(cost([['S3','0.5'],['Lambda','0.5']]),now),/1 USD以上のサービスはありません/);
});
test('missing daily data and obsolete dates never imply safe current costs',()=>{
 assert.match(warning({state:'ok',amount:'0'},now),/未確認/);
 const old=cost([['S3','0']]);old.daily[0].date='2026-11-21';assert.match(warning(old,now),/未確認/);
 old.daily[0].date='2026-11-22';old.checkedAt='2026-11-19';assert.match(warning(old,now),/再取得/);
});
