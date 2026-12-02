const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const {JSDOM}=require('../web-reading/node_modules/jsdom');const {webcrypto}=require('node:crypto');
const tick=()=>new Promise(r=>setTimeout(r,800));
const fixture=JSON.parse(fs.readFileSync(__dirname+'/integration-v1.fixture.json'));
test('Swift fixture merge retains orphan records, removals, latest position and case-insensitive UUID collision',async()=>{
 const {merge}=await import('./merge.mjs');const base=fixture.state.backup,local=structuredClone(base),remote=structuredClone(base),id=fixture.article.id;
 local.favorites=[];local.collections=[];local.progress[id].completed=false;remote.progress[id].completed=true;remote.progress[id].readingPosition.updatedAt++;
 const v=merge(base,local,remote);assert.deepEqual(v.favorites,[]);assert.deepEqual(v.collections,[]);assert.equal(v.progress[id].completed,true);assert.equal(v.progress[id].readingPosition.updatedAt,816480001);assert.equal(v.sessions.length,1);
 const r=structuredClone(remote);r.sessions[0].id=r.sessions[0].id.toLowerCase();r.sessions[0].durationSeconds++;assert.throws(()=>merge(base,local,r),/異なる記録/);
 local.progress[id].completed=true;remote.progress[id].completed=false;const b=structuredClone(base);b.progress[id].completed=true;local.progress[id].completed=false;assert.equal(merge(b,local,remote).progress[id].completed,false);
 assert.ok(merge(base,local,remote).progress[id]);
});
test('PUT uncertainty performs GET reconciliation without a second PUT or UUID',async()=>{
 const {saveState}=await import('./merge.mjs');const calls=[];const state=fixture.state;
 const v=await saveState({api:async(p,m)=>{calls.push(m||'GET');if(m==='PUT')throw Error('lost');return state;}},state,state.backup);
 assert.deepEqual(calls,['PUT','GET']);assert.equal(v.saved,true);assert.equal(v.state.backup.sessions[0].id,state.backup.sessions[0].id);
});
test('client hashes normalized UTF-8 and never sends token to signed content URL',async()=>{
 const {createClient}=await import('./client.mjs');const text='# 契約検証\n本文\n';const hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex');const item={...fixture.article,contentHash:hash};const calls=[];
 const c=createClient({apiUrl:'https://api.test',contentOrigins:['https://content.test']},{token:async()=> 'token'},async(url,opts)=>{calls.push([url,opts]);return url.startsWith('https://api.test')?new Response(JSON.stringify({articleId:item.id,contentHash:hash,url:'https://content.test/body'})):new Response(text.replaceAll('\n','\r\n'));});
 assert.equal(await c.article(item),text);assert.equal(calls[1][1].headers,undefined);assert.deepEqual(JSON.parse(calls[0][1].body),{articleId:item.id,contentHash:hash});
 await assert.rejects(c.article({...item,contentHash:'0'.repeat(64)}),/対応/);
});
test('401 retries reads without resending state PUT and reports status even with a non-JSON gateway error',async()=>{
 const {createClient}=await import('./client.mjs');let count=0,refresh=0;const auth={token:async()=> 'token',refreshAfter401:async()=>{refresh++;}};
 const c=createClient({apiUrl:'https://api.test'},auth,async()=>{count++;return new Response('gateway',{status:401});});
 await assert.rejects(c.api('/v2/state','PUT',fixture.state),e=>e.status===401);assert.equal(count,1);assert.equal(refresh,1);
 count=0;await assert.rejects(c.api('/v2/me'),e=>e.status===401);assert.equal(count,2);
 for(const status of [403,404,409,429]) {const x=createClient({apiUrl:'https://api.test'},auth,async()=>new Response('',{status}));await assert.rejects(x.api('/v2/me'),e=>e.status===status);}
});
function setup(request,enabled=true){const dom=new JSDOM('<div id="workspace"></div><div id="learn-root"></div>',{runScripts:'outside-only',url:'https://web.test/#/learn'});const w=dom.window;
 w.SECONDBRAIN_CONFIG={learning:{enabled,stateWrite:true,apiUrl:'https://api.test',contentOrigins:['https://content.test']}};w.SecondBrainAuth={token:async()=> 'token'};w.SecondBrainNavigation={reading:()=>{},readingBack:()=>{}};w.TextEncoder=TextEncoder;w.TextDecoder=TextDecoder;Object.defineProperty(w.crypto,'subtle',{value:webcrypto.subtle});w.fetch=request;w.scrollTo=()=>{};w.requestAnimationFrame=fn=>setTimeout(fn,0);w.eval(fs.readFileSync(__dirname+'/../admin/learning.js','utf8'));return dom;}
test('React catalog and safe reader use contract; logout discards delayed private result',async()=>{
 const text='# 題名\n<script>evil()</script>\n[x](javascript:evil)\n[[契約検証用記事]]';const hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex');const a={...fixture.article,contentHash:hash};
 const dom=setup(async url=>new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[a]}:url.endsWith('/state')?fixture.state:url.endsWith('/download')?{articleId:a.id,contentHash:hash,url:'https://content.test/body'}:{})));
 const w=dom.window;w.fetch=async(url)=>url==='https://content.test/body'?new Response(text):new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read']}:url.endsWith('/catalog')?{articles:[a]}:url.endsWith('/state')?fixture.state:{articleId:a.id,contentHash:hash,url:'https://content.test/body'}));
 w.SecondBrainLearning.show('learn',a.id);await tick();await tick();await tick();assert.match(w.document.body.textContent,/題名/);assert.equal(w.document.querySelectorAll('script,img,iframe,a[href^="javascript"]').length,0);assert.equal(w.document.querySelectorAll('a[href^="#/learn/articles/"]').length,1);
 w.SecondBrainLearning.reset();await tick();assert.doesNotMatch(w.document.body.textContent,/題名/);
 let resolve;w.fetch=()=>new Promise(r=>resolve=r);w.SecondBrainLearning.show('learn');await tick();w.SecondBrainLearning.reset();resolve(new Response(JSON.stringify({contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read']})));await tick();assert.doesNotMatch(w.document.body.textContent,/契約検証用記事/);dom.window.close();
});
test('disabled learning does not call any API',async()=>{let count=0;const d=setup(()=>{count++;},false);d.window.SecondBrainLearning.show('learn');await tick();assert.equal(count,0);assert.match(d.window.document.body.textContent,/接続準備中/);d.window.close();});

test('successful state PUT response contains revision only and preserves the sent backup',async()=>{const {saveState}=await import('./merge.mjs');const v=await saveState({api:async()=>({revision:8})},fixture.state,fixture.state.backup);assert.equal(v.state.revision,8);assert.deepEqual(v.state.backup,fixture.state.backup);});
test('state controls preserve unrelated article records and use the read CAS revision',async()=>{
 let written;const id=fixture.article.id;
 const dom=setup(async(url,opts={})=>{
   if(url.endsWith('/state')&&opts.method==='PUT'){written=JSON.parse(opts.body);return new Response('{"revision":8}');}
   return new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[fixture.article]}:url.endsWith('/state')?fixture.state:{articleId:id,contentHash:fixture.article.contentHash,url:'https://content.test/body'}));
 });const w=dom.window;w.SecondBrainLearning.show('learn',id);await tick();await tick();
 const inputs=w.document.querySelectorAll('input[type=checkbox]');assert.ok(inputs.length>=2);inputs[0].click();await tick();assert.equal(w.SecondBrainLearning.dirty,true);
 [...w.document.querySelectorAll('button')].find(b=>b.textContent==='記録を保存').click();await tick();await tick();
 assert.equal(written.revision,7);assert.equal(written.backup.progress[id].completed,true);assert.equal(written.backup.sessions[0].id,fixture.state.backup.sessions[0].id);assert.equal(w.SecondBrainLearning.dirty,false);dom.window.close();
});
test('relative Wiki Links prefer exact paths and reject ambiguous titles or unsafe schemes',async()=>{
 const {resolveArticle,readingFraction}=await import('./article-links.mjs');
 const current={id:'20261119-120000',path:'学習/A/原稿.md',title:'原稿'},first={id:'20261119-120001',path:'学習/共有.md',title:'共有'},other={id:'20261119-120002',path:'仕事/共有.md',title:'共有'};
 const cat=[current,first,other];assert.equal(resolveArticle('../共有#節',current,cat).article.id,first.id);assert.equal(resolveArticle('共有',current,cat),null);assert.equal(resolveArticle('javascript:evil',current,cat),null);assert.equal(resolveArticle('#節',current,cat).article.id,current.id);
 assert.equal(readingFraction(-400,1000,200),.5);assert.equal(readingFraction(30,1000,200),0);assert.equal(readingFraction(-1000,1000,200),1);
});
test('Markdown renders tables, code blocks, lists and relative links without active HTML or images',async()=>{
 const text='# 見出し\n\n**太字** と `inline`\n\n- 項目1\n- 項目2\n\n| 名前 | 値 |\n| --- | --- |\n| a | b |\n\n```html\n<img src="https://evil.test">\n<script>evil()</script>\n```\n\n![画像](https://evil.test)\n\n[節](#見出し)\n\n[[../共有|別の記事]]';
 const hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex'),a={...fixture.article,path:'学習/A/原稿.md',contentHash:hash};
 const dom=setup(async url=>url==='https://content.test/body'?new Response(text):new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read']}:url.endsWith('/catalog')?{articles:[a,{id:'20261119-120001',title:'共有',path:'学習/共有.md'}]}:{articleId:a.id,contentHash:hash,url:'https://content.test/body'})));
 dom.window.SecondBrainLearning.show('learn',a.id);await tick();await tick();await tick();const d=dom.window.document;
 assert.equal(d.querySelectorAll('table tbody tr').length,1);assert.equal(d.querySelectorAll('ul li').length,2);assert.equal(d.querySelector('strong').textContent,'太字');assert.match(d.querySelector('pre code').textContent,/<script>/);assert.equal(d.querySelectorAll('img,script').length,0);assert.match(d.body.textContent,/画像配信は未対応/);assert.equal(d.querySelector('a[href$="20261119-120001"]').textContent,'別の記事');dom.window.close();
});
test('scroll position is captured with the content hash and Swift epoch before explicit CAS save',async()=>{
 const text='# 読書位置\n本文',hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex'),a={...fixture.article,contentHash:hash};let written;
 const dom=setup(async(url,opts={})=>{
   if(url.endsWith('/state')&&opts.method==='PUT'){written=JSON.parse(opts.body);return new Response('{"revision":8}');}
   return url==='https://content.test/body'?new Response(text):new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[a]}:url.endsWith('/state')?fixture.state:{articleId:a.id,contentHash:hash,url:'https://content.test/body'}));
 });const w=dom.window;w.SecondBrainLearning.show('learn',a.id);await tick();await tick();await tick();const body=w.document.querySelector('.learning-body');body.getBoundingClientRect=()=>({top:-400});Object.defineProperty(body,'offsetHeight',{value:1000});Object.defineProperty(w,'innerHeight',{value:200});w.dispatchEvent(new w.Event('scroll'));await new Promise(r=>setTimeout(r,550));
 assert.equal(written,undefined);[...w.document.querySelectorAll('button')].find(b=>b.textContent==='記録を保存').click();await tick();
 const p=written.backup.progress[a.id].readingPosition;assert.equal(p.fraction,.5);assert.equal(p.contentHash,hash);assert.ok(p.updatedAt<Date.now()/1000-978307190);assert.ok(p.updatedAt>Date.now()/1000-978307210);dom.window.close();
});

test('CAS conflict preserves the local completion and remote additions pending explicit save',async()=>{
 const {saveState}=await import('./merge.mjs');const local=structuredClone(fixture.state.backup);local.progress[fixture.article.id].completed=true;
 const remote=structuredClone(fixture.state);remote.revision=8;remote.backup.favorites.push('20261119-120002');let puts=0;
 const v=await saveState({api:async(p,m)=>{if(m==='PUT'){puts++;const e=Error('conflict');e.status=409;throw e;}return remote;}},fixture.state,local);
 assert.equal(v.saved,false);assert.equal(puts,1);assert.equal(v.pending.progress[fixture.article.id].completed,true);assert.ok(v.pending.favorites.includes('20261119-120002'));assert.equal(v.state.revision,8);
});

test('nullable optional collections and favorites reconcile with Swift empty sets',async()=>{
 const {merge}=await import('./merge.mjs');const b=structuredClone(fixture.state.backup);b.favorites=null;b.collections=null;const l=structuredClone(b),r=structuredClone(b);l.favorites=[fixture.article.id];assert.deepEqual(merge(b,l,r).favorites,[fixture.article.id]);assert.deepEqual(merge(b,l,r).collections,[]);
});
test('records page shows historical records without downloading article content',async()=>{
 const calls=[];const state=structuredClone(fixture.state);state.backup.progress['20200101-000000']={title:'過去の記事',completed:true};
 const d=setup(async url=>{calls.push(url);return new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read']}:url.endsWith('/catalog')?{articles:[fixture.article]}:state));});d.window.SecondBrainLearning.show('learn','@records');await tick();await tick();assert.match(d.window.document.body.textContent,/過去の記事/);assert.match(d.window.document.body.textContent,/原本にない記事の記録/);assert.equal(calls.some(url=>url.includes('download')),false);d.window.close();
});

test('collections, favorites and completion can be added and removed while preserving unrelated history',async()=>{
 const id=fixture.article.id,text='# 記録の検証',hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex');let written;const state=structuredClone(fixture.state);state.backup.progress['20000101-000000']={title:'過去',completed:true};
 const d=setup(async(url,opts={})=>{if(url.endsWith('/state')&&opts.method==='PUT'){written=JSON.parse(opts.body);return new Response('{"revision":8}');}return url==='https://content.test/body'?new Response(text):new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[{...fixture.article,contentHash:hash}]}:url.endsWith('/state')?state:{articleId:id,contentHash:hash,url:'https://content.test/body'}));});
 const w=d.window;w.confirm=()=>true;w.SecondBrainLearning.show('learn',id);await tick();await tick();await tick();const boxes=()=>w.document.querySelectorAll('input[type=checkbox]');const initial=boxes()[0].checked;boxes()[0].click();await tick();boxes()[0].click();boxes()[1].click();await tick();boxes()[1].click();await tick();const form=w.document.querySelector('form');form.elements.collectionName.value='確認用';form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();assert.match(w.document.body.textContent,/確認用/);const count=boxes().length;boxes()[count-1].click();await tick();const remove=[...w.document.querySelectorAll('button')].filter(b=>b.textContent==='削除').at(-1);remove.click();await tick();assert.doesNotMatch(w.document.body.textContent,/確認用/);[...w.document.querySelectorAll('button')].find(b=>b.textContent==='記録を保存').click();await tick();await tick();assert.equal(written.backup.progress[id].completed,initial);assert.deepEqual(written.backup.favorites,state.backup.favorites);assert.deepEqual(written.backup.collections,state.backup.collections);assert.deepEqual(written.backup.progress['20000101-000000'],state.backup.progress['20000101-000000']);assert.deepEqual(written.backup.sessions,state.backup.sessions);d.window.close();
});
test('time accrues only while visible and focused; simultaneous save calls issue one PUT',async()=>{
 const id=fixture.article.id,text='# 時間',hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(text))).toString('hex');let now=0,focused=true,hidden=false,written,release,puts=0;
 const d=setup(async(url,opts={})=>{if(url.endsWith('/state')&&opts.method==='PUT'){puts++;written=JSON.parse(opts.body);return new Promise(r=>release=()=>r(new Response('{"revision":8}')));}return url==='https://content.test/body'?new Response(text):new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[{...fixture.article,contentHash:hash}]}:url.endsWith('/state')?fixture.state:{articleId:id,contentHash:hash,url:'https://content.test/body'}));});const w=d.window;w.performance.now=()=>now;w.document.hasFocus=()=>focused;Object.defineProperty(w.document,'hidden',{get:()=>hidden});w.SecondBrainLearning.show('learn',id);await tick();await tick();await tick();now=5000;focused=false;w.dispatchEvent(new w.Event('blur'));await tick();now=65000;hidden=true;w.document.dispatchEvent(new w.Event('visibilitychange'));await tick();const save=[...w.document.querySelectorAll('button')].find(b=>b.textContent==='記録を保存');save.click();save.click();await tick();assert.equal(puts,1);assert.equal(w.SecondBrainLearning.canLeave(),false);const sessions=written.backup.sessions.slice(fixture.state.backup.sessions.length);assert.equal(sessions.length,1);assert.equal(sessions[0].durationSeconds,5);release();await tick();await tick();assert.equal(w.SecondBrainLearning.saving,false);d.window.close();
});

test('learning can load independently while the unrelated operations bootstrap is pending',async()=>{
 let calls=0;const d=setup(async url=>{calls++;return new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read']}:url.endsWith('/catalog')?{articles:[fixture.article]}:{}));});d.window.eval('let workspaceBootstrapping = true');d.window.SecondBrainLearning.show('learn');await tick();await tick();assert.equal(calls,2);assert.match(d.window.document.body.textContent,/契約検証用記事/);d.window.close();
});

test('late operations bootstrap resume does not remount learning or discard unsaved edits',async()=>{
 let calls=0;const d=setup(async url=>{calls++;return new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read','learnleaf/state-read','learnleaf/state-write']}:url.endsWith('/catalog')?{articles:[fixture.article]}:url.endsWith('/state')?fixture.state:{articleId:fixture.article.id,contentHash:fixture.article.contentHash,url:'https://content.test/body'}));});const w=d.window;w.SecondBrainLearning.show('learn',fixture.article.id);await tick();await tick();await tick();w.document.querySelector('input[type=checkbox]').click();await tick();const count=calls;assert.equal(w.SecondBrainLearning.dirty,true);w.SecondBrainLearning.resume();await tick();assert.equal(calls,count);assert.equal(w.SecondBrainLearning.dirty,true);assert.equal(w.document.querySelector('input[type=checkbox]').checked,true);d.window.close();
});

test('learning request starts are paced; transient reads and read-only URL issuance recover without retrying PUT',async()=>{
 const {createClient}=await import('./client.mjs');let now=100000,attempts=0;const starts=[];const timing={now:()=>now,interval:650,wait:async ms=>{now+=ms;}};const auth={token:async()=> 'same-session'};
 const c=createClient({apiUrl:'https://api.test'},auth,async()=>{starts.push(now);attempts++;if(attempts===1)throw new TypeError('network');if(attempts===2)return new Response('gateway',{status:429});return new Response('{}');},timing);
 await c.api('/v2/catalog');assert.equal(attempts,3);assert.ok(starts[1]-starts[0]>=650);assert.ok(starts[2]-starts[1]>=650);
 attempts=0;await c.api('/v2/articles/download','POST',{});assert.equal(attempts,3);
 attempts=0;await assert.rejects(c.api('/v2/state','PUT',{}),/PUT \/v2\/state/);assert.equal(attempts,1);
});
test('a queued learning request does not use a replacement login session',async()=>{
 const {createClient}=await import('./client.mjs');let now=1000,token='first',calls=0;const c=createClient({apiUrl:'https://api.test'},{token:async()=>token},async()=>{calls++;return new Response('{}');},{now:()=>now,interval:650,wait:async ms=>{now+=ms;token='new-session';}});
 await c.api('/v2/me');await assert.rejects(c.api('/v2/state'),e=>e.status===401);assert.equal(calls,1);
});
test('signed content GET recovers transport failure and keeps all content requests anonymous',async()=>{
 const {createClient}=await import('./client.mjs');const body='# 本文\n',hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(body))).toString('hex');let contentCalls=0;const c=createClient({apiUrl:'https://api.test',contentOrigins:['https://content.test']},{token:async()=> 'token'},async(url,opts)=>{if(url.startsWith('https://api.test'))return new Response(JSON.stringify({articleId:fixture.article.id,contentHash:hash,url:'https://content.test/hash.md'}));assert.equal(opts.headers,undefined);if(++contentCalls===1)throw new TypeError('network');return new Response(body);},{wait:async()=>{},interval:0});assert.equal(await c.article({...fixture.article,contentHash:hash}),body);assert.equal(contentCalls,2);
});

test('slow authentication cannot release reserved learning requests as a simultaneous burst',async()=>{
 const {createClient}=await import('./client.mjs');let calls=0,released=false,release;const gate=new Promise(r=>release=r),starts=[];
 const c=createClient({apiUrl:'https://api.test'},{token:async()=>{if(++calls>3&&!released)await gate;return 'same';}},async()=>{starts.push(Date.now());return new Response('{}');},{wait:ms=>new Promise(r=>setTimeout(r,ms)),interval:25});
 const pending=Promise.all([c.api('/v2/me'),c.api('/v2/catalog'),c.api('/v2/state')]);await new Promise(r=>setTimeout(r,80));assert.equal(calls,4);assert.equal(starts.length,0);released=true;release();await pending;assert.equal(starts.length,3);assert.ok(starts[1]-starts[0]>=20);assert.ok(starts[2]-starts[1]>=20);
});
test('article transport failure ends the loading message and exposes a bounded manual retry',async()=>{
 const d=setup(async url=>{if(url.endsWith('/download'))throw new TypeError('blocked');return new Response(JSON.stringify(url.endsWith('/me')?{contractVersion:'learnleaf.integration.v1',stateOwner:'principal',capabilities:['learnleaf/article-read']}:url.endsWith('/catalog')?{articles:[fixture.article]}:{}));});d.window.SecondBrainLearning.show('learn',fixture.article.id);for(let i=0;i<6;i++)await tick();const text=d.window.document.body.textContent;assert.match(text,/本文を取得できませんでした/);assert.doesNotMatch(text,/本文を読み込み中/);assert.match(text,/POST \/v2\/articles\/download/);d.window.close();
});

test('article hash follows the contract CRLF-only normalization and rejects invalid UTF-8',async()=>{
 const {createClient}=await import('./client.mjs');const body='# 本文\r段落\r\n次\n',normalized=body.replace(/\r\n/g,'\n'),hash=Buffer.from(await webcrypto.subtle.digest('SHA-256',new TextEncoder().encode(normalized))).toString('hex');let invalid=false;
 const c=createClient({apiUrl:'https://api.test',contentOrigins:['https://content.test']},{token:async()=> 'token'},async url=>url.startsWith('https://api.test')?new Response(JSON.stringify({articleId:fixture.article.id,contentHash:hash,url:'https://content.test/body'})):new Response(invalid?new Uint8Array([0xc3,0x28]):body),{wait:async()=>{},interval:0});assert.equal(await c.article({...fixture.article,contentHash:hash}),normalized);invalid=true;await assert.rejects(c.article({...fixture.article,contentHash:hash}),e=>e instanceof TypeError);
});

function sharedLearningClock(){let now=1000,chain=Promise.resolve();const values=new Map(),reservations=[];const storage={getItem:k=>values.get(k),setItem:(k,v)=>{values.set(k,v);reservations.push(Number(v));}};const locks={request:(_,fn)=>{const next=chain.then(fn);chain=next.then(()=>{},()=>{});return next;}};return {timing:{now:()=>now,interval:650,wait:async ms=>{now+=ms;},storage,locks},reservations};}
test('separate learning clients share request spacing across browser tabs',async()=>{
 const {createClient}=await import('./client.mjs'),h=sharedLearningClock(),auth={token:async()=> 'same'},request=async()=>new Response('{}');const a=createClient({apiUrl:'https://api.test'},auth,request,h.timing),b=createClient({apiUrl:'https://api.test'},auth,request,h.timing);await Promise.all([a.api('/v2/me'),b.api('/v2/catalog')]);assert.equal(h.reservations.length,2);assert.ok(h.reservations[1]-h.reservations[0]>=650);
});
test('a different tab 429 extends an already waiting learning request without holding the shared lock',{timeout:3000},async()=>{
 const {createClient}=await import('./client.mjs'),h=sharedLearningClock(),auth={token:async()=> 'same'},starts=[];let inject=false,injected=false,b;const originalWait=h.timing.wait;h.timing.wait=async ms=>{await originalWait(ms);if(inject&&!injected){injected=true;await assert.rejects(b.api('/v2/state','PUT',{}),e=>e.status===429);}};const request=async(url,opts)=>{starts.push([opts.method,h.timing.now()]);return new Response('{}',{status:opts.method==='PUT'?429:200});};const a=createClient({apiUrl:'https://api.test'},auth,request,h.timing);b=createClient({apiUrl:'https://api.test'},auth,request,h.timing);await a.api('/v2/me');inject=true;await a.api('/v2/catalog');assert.deepEqual(starts.map(x=>x[0]),['GET','PUT','GET']);assert.ok(starts[2][1]-starts[1][1]>=1500);
});
