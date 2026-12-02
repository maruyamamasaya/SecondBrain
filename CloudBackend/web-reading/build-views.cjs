const path=require('node:path'),esbuild=require('esbuild'),formContract=require('./generate-form-contract.cjs');
const args=process.argv.slice(2);if(args.length&&!(args.length===2&&args[0]==='--admin-dir'))throw Error('使用方法: node build-views.cjs [--admin-dir 配布候補フォルダ]');
const admin=path.resolve(args[1]||path.join(__dirname,'../admin'));
esbuild.build({entryPoints:[path.join(__dirname,'views.jsx')],bundle:true,minify:true,format:'iife',target:'es2020',outfile:path.join(admin,'views.js'),legalComments:'eof',logLevel:'info',plugins:[{name:'secondbrain-form-contract',setup(build){
 build.onResolve({filter:/^secondbrain-form-contract$/},()=>({path:'forms',namespace:'secondbrain'}));
 build.onLoad({filter:/.*/,namespace:'secondbrain'},()=>({contents:JSON.stringify(formContract(admin)),loader:'json'}));
}}]}).catch(()=>{process.exitCode=1;});
