const {test,afterEach}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {JSDOM,VirtualConsole}=require('jsdom');
const admin=path.resolve(process.env.SECONDBRAIN_ADMIN_DIR||path.join(__dirname,'../admin'));
const active=new Set();afterEach(()=>{for(const dom of active){dom.window.close();active.delete(dom);}});
const tick=()=>new Promise(r=>setTimeout(r,25));
async function setup(){
 const errors=[],console=new VirtualConsole();console.on('jsdomError',error=>errors.push(error.message));console.on('error',error=>errors.push(String(error)));
 const dom=new JSDOM(fs.readFileSync(path.join(admin,'index.html'),'utf8'),{runScripts:'outside-only',url:'https://example.test/index.html#/',virtualConsole:console}),w=dom.window,d=w.document;
 active.add(dom);w.setInterval=()=>0;w.SECONDBRAIN_CONFIG={};w.SecondBrainAuth={token:async()=>null};w.confirm=()=>false;w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=function(){};
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new w.Event('close'));};
 w.eval(fs.readFileSync(path.join(admin,'views.js'),'utf8'));
 w.eval(fs.readFileSync(path.join(admin,'app.js'),'utf8')+';window.fixture={state,date,attachPersonaIcon,openPost,api:(...args)=>api(...args),renderPersonaCards,renderDocumentFolders,renderSourceSettings,renderUsage,renderCosts,renderPosts,renderJobs,renderPersonaRestore,openPersona,showLogin,setUsage:v=>{usageSnapshot=v;},setAPI:fn=>{api=fn;},setLoad:fn=>{load=fn;}};');
 await tick();Object.assign(w,{state:w.fixture.state,date:w.fixture.date,attachPersonaIcon:w.fixture.attachPersonaIcon,openPost:w.fixture.openPost,api:w.fixture.api});d.getElementById('workspace').hidden=false;
 return {dom,w,d,ui:w.fixture,errors,async close(){w.SecondBrainViews.reset();await tick();dom.window.close();active.delete(dom);assert.deepEqual(errors,[]);}};
}

test('React templates preserve every ID, uncontrolled form defaults and reset behavior before controllers start',async()=>{
 const dom=new JSDOM(fs.readFileSync(path.join(admin,'index.html'),'utf8'),{runScripts:'outside-only'}),w=dom.window,d=w.document;
 const before=[...d.querySelectorAll('[id]')].map(el=>el.id).sort();
 const defaults=[...d.querySelectorAll('input,textarea,select')].filter(el=>el.id).map(el=>({id:el.id,value:el.value,checked:el.checked}));
 w.eval(fs.readFileSync(path.join(admin,'views.js'),'utf8'));
 assert.deepEqual([...d.querySelectorAll('[id]')].map(el=>el.id).sort(),before);
 for(const item of defaults){const el=d.getElementById(item.id);assert.equal(el.value,item.value,item.id);assert.equal(el.checked,item.checked,item.id);}
 const input=d.getElementById('persona-name');input.value='変更';d.getElementById('persona-form').reset();assert.equal(input.value,'');
 dom.window.close();
});

test('React AI cards delegate profile, follow and editing without HTML injection',async()=>{
 const h=await setup(),{w,d,ui}=h,opened=[];w.SecondBrainNavigation={profile:id=>opened.push(id)};
 w.SecondBrainWorkspace={createFollowButton:p=>{const b=d.createElement('button');b.textContent='フォロー';b.onclick=()=>opened.push('follow:'+p.id);return b;}};
 ui.state.personas=[{id:'ai',name:'<script>AI</script>',topics:'資料',followerCount:0}];ui.renderPersonaCards();
 const row=d.querySelector('#personas article');assert.equal(row.dataset.personaId,'ai');assert.equal(row.querySelector('script'),null);
 row.querySelector('.persona-name').click();row.querySelector('.persona-card-actions button').click();assert.deepEqual(opened,['ai','follow:ai']);
 row.querySelector('.persona-edit').click();assert.equal(d.getElementById('persona-dialog').open,true);
 d.getElementById('persona-name').value='未保存';ui.renderPersonaCards();assert.equal(d.getElementById('persona-name').value,'未保存');
 await h.close();
});

test('React document folders preserve nested counts, filtering, permission navigation and open state',async()=>{
 const h=await setup(),{ui,d,w}=h;
 ui.state.documents=[{id:'a',title:'<img src=x>',sourcePath:'mac/dev/a.md',revision:1,updatedAt:'2026-11-22T00:00:00Z'},{id:'b',title:'直接資料',sourcePath:'b.md',revision:1,updatedAt:'2026-11-22T00:00:00Z'}];
 ui.state.personas=[{id:'ai',name:'案内役',documentIds:['a']}];ui.renderDocumentFolders();
 assert.match(d.querySelector('#documents summary').textContent,/mac（1件）/);assert.equal(d.querySelector('#documents img'),null);
 const folder=d.querySelector('#documents details');folder.open=true;folder.dispatchEvent(new w.Event('toggle'));await tick();ui.renderDocumentFolders();assert.equal(d.querySelector('#documents details').open,true);
 d.getElementById('document-search').value='案内役';ui.renderDocumentFolders();assert.match(d.getElementById('document-count').textContent,/表示 1件 ／ 全 2件/);
 d.querySelector('.document-persona').click();assert.equal(d.getElementById('persona-dialog').open,true);assert.equal(d.getElementById('persona-name').value,'案内役');
 await h.close();
});

test('React source selection remains uncontrolled and combines search with selected-only',async()=>{
 const h=await setup(),{ui,d,w}=h;ui.state.documents=[{id:'a',title:'Swift',sourcePath:'a.md'},{id:'b',title:'Design',sourcePath:'b.md'}];
 ui.renderSourceSettings({documentIds:['a']});const boxes=d.querySelectorAll('#persona-documents input');assert.equal(boxes[0].checked,true);assert.equal(boxes[1].checked,false);
 boxes[1].click();assert.equal(boxes[1].checked,true);d.getElementById('persona-documents-selected-only').checked=true;d.getElementById('persona-documents-selected-only').dispatchEvent(new w.Event('change'));
 assert.equal([...d.querySelectorAll('#persona-documents label')].filter(el=>!el.hidden).length,2);await h.close();
});

test('React feed retains existing rows and expanded text while appending and filtering; logout clears roots',async()=>{
 const h=await setup(),{ui,w,d}=h;
 const p={id:'p',role:'human',threadId:'thread',body:'長'.repeat(180),createdAt:'2026-11-22T00:00:00Z'};
 ui.setAPI(async route=>route.startsWith('/v1/workspace/posts')?{items:[p],hasMore:false}:route.startsWith('/v1/posts')?{items:[],cursor:null}:{});
 w.SecondBrainUserProfiles={current:{id:'owner',legacy:true,displayName:'本人',handle:'me'},load:async()=>true};
 d.getElementById('panel-workspace').hidden=false;w.eval(fs.readFileSync(path.join(admin,'workspace.js'),'utf8'));await w.SecondBrainWorkspace.refreshIfActive();await tick();
 const row=d.querySelector('#shared-posts article');assert.ok(row,d.getElementById('shared-feed-status').textContent+' / '+d.getElementById('shared-status').textContent+' / '+h.errors.join('|'));row.querySelector('.stream-expand').click();await tick();assert.equal(row.querySelector('.stream-body').textContent,p.body);
 w.SecondBrainWorkspace.syncPersonas();await tick();assert.equal(d.querySelector('#shared-posts article'),row);assert.equal(row.querySelector('.stream-body').textContent,p.body);
 row.querySelector('[data-action=like]').click();await tick();assert.equal(row.querySelector('[data-action=like]').getAttribute('aria-pressed'),'true');
 w.SecondBrainWorkspace.resetComposer();assert.equal(d.getElementById('shared-posts').children.length,0);assert.equal(d.getElementById('shared-body').value,'');await h.close();
});

test('React feed reuses keys on append, supports reply and reports clipboard failures',async()=>{
 const h=await setup(),{w,d}=h,container=d.getElementById('shared-posts'),calls=[];
 const a={id:'a',body:'本文',role:'ai',threadId:'t',createdAt:'2026-11-22T00:00:00Z'},b={...a,id:'b'};
 const data={name:()=> 'AI',handle:()=> '@ai',date:v=>v,interaction:()=>({}),saveInteractions:()=>true,person:()=>null,profile:()=>{},media:()=>{},reply:p=>calls.push(p.id)};
 Object.defineProperty(w.navigator,'clipboard',{value:{writeText:async()=>{throw Error('denied');}}});
 w.SecondBrainViews.rows(container,[a],true,false,data);const row=container.firstElementChild;
 w.SecondBrainViews.rows(container,[b],true,true,data);assert.equal(container.firstElementChild,row);assert.equal(container.querySelectorAll('article').length,2);
 row.querySelector('[data-action=reply]').click();assert.deepEqual(calls,['a']);row.querySelector('[data-action=copy]').click();await tick();assert.match(row.querySelector('[role=status]').textContent,/コピーできません/);await h.close();
});

test('automatic commentary shows its parent preview as escaped text',async()=>{
 const h=await setup(),{w,d}=h,container=d.getElementById('shared-posts');
 const p={id:'reply',parentId:'parent',personaId:'commentator',body:'専門的な解説',createdAt:'2026-11-23T00:00:00Z',parentPreview:{personaName:'文化の標本室',body:'<script>外部の文字列</script>'}};
 const data={name:()=> '文化の深層',handle:()=> '@culture_depth',date:v=>v,interaction:()=>({}),saveInteractions:()=>true,person:()=>null,profile:()=>{},media:()=>{},reply:()=>{}};
 w.SecondBrainViews.rows(container,[p],true,false,data);
 const origin=container.querySelector('[aria-label="返信元"]');assert.ok(origin);
 assert.match(origin.textContent,/文化の標本室への解説返信/);assert.match(origin.textContent,/<script>外部の文字列<\/script>/);
 assert.equal(origin.querySelector('script'),null);await h.close();
});

test('React usage tables retain unknown-price semantics and safe names; roots can be refreshed after clearing',async()=>{
 const h=await setup(),{ui,d}=h;
 const row={personaId:'a',personaName:'<script>AI</script>',generations:1,posts:1,articles:0,images:0,inputTokens:10,outputTokens:20,searchInputTokens:0,searchOutputTokens:0,missing:0,searchMissing:0};
 ui.setUsage({startAt:'2026-11-01',endAt:'2026-11-22',checkedAt:'2026-11-22',coverage:[],items:[row]});ui.renderUsage();
 assert.equal(d.querySelector('#usage-rows td').textContent,row.personaName);assert.equal(d.querySelector('#usage-rows script'),null);assert.match(d.getElementById('usage-cost-summary').textContent,/—/);
 ui.renderUsage();assert.equal(d.querySelectorAll('#usage-rows tr').length,1);
 ui.setUsage({startAt:'2026-11-01',endAt:'2026-11-22',checkedAt:'2026-11-22',coverage:[],items:[]});ui.renderUsage();assert.equal(d.querySelector('#usage-rows td').colSpan,8);await h.close();
});

test('React restore preview preserves labels and treats payloads as text',async()=>{
 const h=await setup(),{ui,d}=h;ui.renderPersonaRestore({created:0,updated:1,unchanged:0,totalAfter:1,rows:[{id:'a',name:'確認',action:'update',changes:[{field:'name',before:'以前',after:'<script>after</script>'}]}]});
 assert.equal(d.querySelector('#restore-changes script'),null);assert.equal(d.querySelector('.restore-comparison strong').textContent,'現在');assert.equal(d.querySelectorAll('.restore-comparison pre')[1].textContent,'<script>after</script>');await h.close();
});


test('quote posts show escaped origin after the body and open its full text and sources',async()=>{
 const h=await setup(),{w,d,ui}=h,container=d.getElementById('shared-posts');
 const source={id:'original',personaId:'source',personaName:'発見担当',body:'<script>悪意</script>'+ '原文'.repeat(150),createdAt:'2026-11-24T00:00:00Z',sources:[{title:'原資料',excerpt:'根拠',url:'https://example.org/source'}]};
 const p={id:'quote',personaId:'commentator',body:'新しい知識',createdAt:source.createdAt,quotedPostId:source.id,quotedPost:source};
 const opened=[],data={name:()=> '解説担当',handle:()=> '@commentator',date:v=>v,interaction:()=>({}),saveInteractions:()=>true,person:()=>null,profile:()=>{},media:()=>{},reply:()=>{},openPost:p=>{opened.push(p);ui.openPost(p);}};
 w.SecondBrainViews.rows(container,[p],true,false,data);
 const origin=container.querySelector('[aria-label="引用元の投稿"]');assert.ok(origin);
 assert.equal(container.querySelector('[aria-label="返信元"]'),null);assert.equal(origin.querySelector('script'),null);
 assert.ok(origin.compareDocumentPosition(container.querySelector('.stream-body')) & w.Node.DOCUMENT_POSITION_PRECEDING);
 assert.match(origin.textContent,/引用時点の内容/);origin.querySelector('button').click();await tick();
 assert.equal(opened[0],source);assert.equal(d.getElementById('post-body').textContent,source.body);
 assert.match(d.getElementById('post-sources').textContent,/原資料/);
 await ui.openPost(p);assert.match(d.getElementById('post-sources').textContent,/発見担当の投稿を引用/);
 await h.close();
});

test('missing quote snapshot has an explicit unavailable state',async()=>{
 const h=await setup(),{w,d}=h,container=d.getElementById('shared-posts');
 const data={name:()=> 'AI',handle:()=> '@ai',date:v=>v,interaction:()=>({}),saveInteractions:()=>true,person:()=>null,profile:()=>{},media:()=>{}};
 w.SecondBrainViews.rows(container,[{id:'quote',body:'解説',quotedPostId:'missing'}],false,false,data);
 assert.match(container.querySelector('[aria-label="引用元の投稿"]').textContent,/記録されていません/);await h.close();
});

test('React source status distinguishes usable previous cache and intentional key pause',async()=>{
 const {w,d,close}=await setup(),container=d.createElement('div');d.body.append(container);
 w.SecondBrainViews.publicFeeds(container,{sources:[
  {id:'cached',name:'NDL',state:'cached',stale:false,items:[],hosts:[],intervalSeconds:21600},
  {id:'paused',name:'e-Stat',state:'waitingKey',stale:true,items:[],hosts:[],intervalSeconds:21600}
 ],query:'',date:v=>v});
 await tick();assert.match(container.textContent,/前回の資料を利用中（再取得は失敗）/);assert.match(container.textContent,/appID待ち・休止中/);
 await close();
});
