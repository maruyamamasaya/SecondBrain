// ローカル専用。admin配布物に含めない。認証tokenや実記事は使用しない。
const raw=await (await fetch('./integration-v1.fixture.json')).json();
const text='# 契約検証用記事\n\nこれは架空の記事です。\n\n## 読書と記録\n\n[[契約検証用記事]]\n\n<script>alert("実行しない")</script>\n\n[危険なリンク](javascript:alert)\n';
const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),v=>v.toString(16).padStart(2,'0')).join('');
const article={...raw.article,contentHash:hash};let state=structuredClone(raw.state);
window.SECONDBRAIN_CONFIG={learning:{enabled:true,stateWrite:true,apiUrl:'https://learning-fixture.invalid',contentOrigins:['https://content-fixture.invalid']}};
window.SecondBrainAuth={token:async()=> 'fixture-only',refreshAfter401:async()=>null,clear(){}};
window.fetch=async(url,options={})=>{
 const path=new URL(url).pathname;
 let value;
 if(url==='https://content-fixture.invalid/body')return new Response(text);
 if(!url.startsWith('https://learning-fixture.invalid/'))throw Error('fixture外の通信は禁止しています');
 if(path==='/v2/me')value={contractVersion:'learnleaf.integration.v1',stateOwner:'principal',principalId:'11111111-1111-4111-8111-111111111111',libraryId:'22222222-2222-4222-8222-222222222222',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']};
 else if(path==='/v2/catalog')value={schemaVersion:1,articles:[article]};
 else if(path==='/v2/articles/download')value={articleId:article.id,contentHash:hash,url:'https://content-fixture.invalid/body',expiresIn:300};
 else if(path==='/v2/state'&&options.method==='PUT'){const body=JSON.parse(options.body);if(body.revision!==state.revision)return new Response('{"error":"sync_conflict"}',{status:409});state={revision:state.revision+1,backup:body.backup};value={revision:state.revision};}
 else if(path==='/v2/state')value=state;
 else return new Response('{}',{status:404});
 return new Response(JSON.stringify(value),{headers:{'Content-Type':'application/json'}});
};
const script=document.createElement('script');script.src='../admin/learning.js';document.body.append(script);await new Promise(resolve=>script.onload=resolve);
function show(){const id=location.hash==='#/learn/records'?'@records':/^#\/learn\/articles\/(.+)$/.exec(location.hash)?.[1];window.SecondBrainLearning.show('learn',id?decodeURIComponent(id):null);}
window.SecondBrainNavigation={panel:()=>{if(window.SecondBrainLearning.canLeave())location.hash='/learn';},reading:(_,id)=>{if(window.SecondBrainLearning.canLeave())location.hash=id==='@records'?'/learn/records':'/learn/articles/'+encodeURIComponent(id);},readingBack:()=>{if(window.SecondBrainLearning.canLeave())location.hash='/learn';}};
window.addEventListener('hashchange',show);show();
