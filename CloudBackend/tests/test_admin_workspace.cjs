const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor(){this.style={};this.children=[];this.listeners={};this.value='';this.hidden=false;this.disabled=false;this.textContent='';this.dataset={};}
  setAttribute(k,v){this[k]=v;}
  append(...items){for(const item of items)item.parent=this;this.children.push(...items);}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this);}
  replaceChildren(...items){this.children=items;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  set innerHTML(_){throw Error('unsafe HTML');}
}
function setup(saved=null, automatic=null, people=[], observe=false, bootstrapping=false){
  const elements=new Map(), storage=new Map(saved?[['workspace.pending',JSON.stringify(saved)]]:[]), calls=[];
  const get=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);};
  let fail=false, feedFail=false, refreshed=false; const observers=[];
  const post={id:'post-id',threadId:'thread-id',role:'human',personaId:'human',body:'<script>evil()</script>',createdAt:'2026-11-20T00:00:00Z'};
  const context={URL,document:{getElementById:get,createElement:()=>new Element(),querySelectorAll:()=>[]},
    state:{personas:people},window:{},workspaceBootstrapping:bootstrapping,
    ...(observe ? {IntersectionObserver:class {constructor(callback){this.callback=callback;observers.push(this);}observe(){}unobserve(){}disconnect(){}}} : {}),Option:function(label,value){this.textContent=label;this.value=value;},
    localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},
    sessionStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
    confirm:()=>true,crypto:{randomUUID:()=> 'stable-id'},setTimeout:()=>1,clearTimeout(){},date:x=>x,
    api:async(path,method='GET',body)=>{calls.push({path,method,body});if(feedFail&&method==='GET'&&(path.startsWith('/v1/posts')||path.startsWith('/v1/workspace/posts')))throw Error('offline');if(method==='PUT'&&path.endsWith('/follow')){if(fail)throw Error('offline');return {following:body.following};}if(method==='POST'){if(fail)throw Error('offline');return {post,job:null};}
      if(path.startsWith('/v1/posts') && automatic) return automatic;
      refreshed=true;if(path.includes('/threads/'))return {items:[post],personaId:null,lastId:'post-id',pending:false,hasMore:false};
      return {items:[post],before:'1',hasMore:false};}};
  const appSource=fs.readFileSync('CloudBackend/admin/app.js','utf8');
  vm.runInNewContext(appSource.slice(appSource.indexOf('function personaGenres'),appSource.indexOf('function renderPersonaGenres')),context);
  vm.runInNewContext(fs.readFileSync(process.env.SECONDBRAIN_WORKSPACE_SCRIPT || 'CloudBackend/admin/workspace.js','utf8'),context);
  return {get,calls,storage,observers,window:context.window,setConfirm:fn=>{context.confirm=fn;},expireSession:()=>{context.api.sessionVersion=(context.api.sessionVersion||0)+1;context.window.SecondBrainWorkspace.resetComposer();},setBootstrapping:value=>{context.workspaceBootstrapping=value;},setPersonas:items=>{context.state.personas=items;},setFeedFail:v=>{feedFail=v;},setFail:v=>{fail=v;},refreshed:()=>refreshed};
}
test('initial navigation waits for authentication bootstrap before fetching the feed',async()=>{
 const h=setup(null,null,[],false,true);
 await h.window.SecondBrainWorkspace.renderRoute({panel:'workspace'});
 assert.equal(h.calls.length,0);
 h.setBootstrapping(false);await h.window.SecondBrainWorkspace.renderRoute({panel:'workspace'});
 assert.equal(h.calls.filter(c=>c.path.startsWith('/v1/workspace/posts')).length,1);
 assert.equal(h.calls.filter(c=>c.path.startsWith('/v1/posts')).length,1);
});
test('late metadata never rewrites an unconfirmed feed failure as an empty result',async()=>{
 const h=setup();h.setFeedFail(true);await h.get('shared-refresh').listeners.click();
 const failure=h.get('shared-feed-status').textContent;
 assert.match(failure,/取得できませんでした/);
 h.window.SecondBrainWorkspace.syncPersonas();
 assert.equal(h.get('shared-feed-status').textContent,failure);
 assert.equal(h.get('shared-posts').children.length,0);
 assert.doesNotMatch(h.get('shared-feed-status').textContent,/0件表示/);
});
test('concurrent route refreshes share profile and feed acquisition and expose completion',async()=>{
 const h=setup();let release,profileLoads=0,completed=false;
 h.window.SecondBrainUserProfiles={load:async()=>{profileLoads++;await new Promise(r=>release=r);return true;}};
 const first=h.window.SecondBrainWorkspace.refreshIfActive().then(()=>{completed=true;});
 const second=h.window.SecondBrainWorkspace.refreshIfActive();
 assert.equal(profileLoads,1);assert.equal(completed,false);assert.equal(h.calls.length,0);
 release();await Promise.all([first,second]);
 assert.equal(completed,true);assert.equal(h.calls.length,2);
});
test('profile failure leaves an explicit retry state until a full profile and feed refresh succeeds',async()=>{
 const h=setup();let fail=true,profileLoads=0;
 h.window.SecondBrainUserProfiles={load:async()=>{profileLoads++;if(fail)throw Error('プロフィール通信失敗');return true;}};
 await assert.rejects(h.window.SecondBrainWorkspace.renderRoute({panel:'workspace'}),/プロフィール通信失敗/);
 assert.equal(h.calls.length,0);
 assert.match(h.get('shared-feed-status').textContent,/プロフィールを取得できない/);
 assert.match(h.get('feed-load-status').textContent,/最新に更新/);
 assert.equal(h.get('shared-more').hidden,true);
 const failure=h.get('shared-feed-status').textContent;h.window.SecondBrainWorkspace.syncPersonas();
 assert.equal(h.get('shared-feed-status').textContent,failure);
 assert.equal(h.get('shared-posts').children.length,0);
 fail=false;await h.get('shared-refresh').listeners.click();
 assert.equal(profileLoads,2);assert.equal(h.calls.length,2);
 assert.match(h.get('shared-feed-status').textContent,/件表示/);
 assert.doesNotMatch(h.get('feed-load-status').textContent,/再試行/);
 assert.ok(h.get('shared-posts').children.length>0);
});
test('profile failure from a closed session cannot overwrite the next session status',async()=>{
 const h=setup();let reject;
 h.window.SecondBrainUserProfiles={load:()=>new Promise((resolve,rejectLoad)=>{reject=rejectLoad;})};
 const pending=h.window.SecondBrainWorkspace.renderRoute({panel:'workspace'});
 h.expireSession();
 h.get('shared-feed-status').textContent='次のログインの状態';
 reject(Error('前のプロフィール通信失敗'));await pending;
 assert.equal(h.get('shared-feed-status').textContent,'次のログインの状態');
 assert.equal(h.get('feed-load-status').textContent,'');
 assert.equal(h.calls.length,0);
});
const event=()=>({preventDefault(){}});
test('uncertain send retains input and reuses its ID; success clears only the confirmed request',async()=>{
 const h=setup();h.get('shared-body').value='本文';h.get('shared-body').listeners.input();h.setFail(true);
 await h.get('shared-form').listeners.submit(event());
 assert.equal(h.get('shared-body').value,'本文');assert.equal(h.get('shared-retry').hidden,false);
 h.setFail(false);await h.get('shared-form').listeners.submit(event());
 const sends=h.calls.filter(c=>c.method==='POST');assert.equal(sends.length,2);assert.equal(sends[0].body.id,sends[1].body.id);
 assert.equal(h.storage.has('workspace.pending'),false);assert.equal(h.get('shared-body').value,'');
 assert.equal(h.get('shared-posts').children[0].children[1].children[1].textContent,'<script>evil()</script>');
});
test('reload recovery resends original parent and AI rather than inventing a new post',async()=>{
 const saved={id:'original-id',value:{body:'元の送信',personaId:'chosen-ai',parentId:'original-parent'}};
 const h=setup(saved);assert.equal(h.get('shared-body').value,'元の送信');
 assert.equal(h.get('shared-retry').hidden,false);
 h.get('shared-retry').listeners.click(event());
 await new Promise(resolve=>setImmediate(resolve));
 const sent=h.calls.find(c=>c.method==='POST').body;
 assert.equal(sent.id,'original-id');assert.equal(sent.personaId,'chosen-ai');assert.equal(sent.parentId,'original-parent');
});
test('empty or oversized input stays disabled and does not call the API',()=>{
 const h=setup();for(const body of ['', 'あ'.repeat(141)]){h.get('shared-body').value=body;h.get('shared-body').listeners.input();assert.equal(h.get('shared-send').disabled,true);}
 assert.equal(h.calls.length,0);
});

test('home combines automatic posts and shared conversations in date order without conversation actions on automatic posts',async()=>{
 const h=setup(null,{items:[{id:'auto',personaName:'自動投稿AI',body:'自動投稿',createdAt:'2026-11-21T00:00:00Z'}],cursor:null});
 await h.get('shared-refresh').listeners.click();
 const rows=h.get('shared-posts').children;
 assert.equal(rows.length,2);
 assert.equal(rows[0].children[1].children[0].children[0].textContent,'自動投稿AI');
 assert.equal(rows[0].children[1].children[2].children[0].title,'このAIに詳しく聞く');
 assert.equal(rows[1].children[1].children[2].children[0].title,'会話・返信を開く');
 assert.equal(h.get('shared-more').hidden,true);
});

test('long posts expand at 140 code points and search filters only the visible page',async()=>{
 const h=setup(null,{items:[{id:'long',personaId:'ai',body:'🌿'.repeat(141)+' #生活',createdAt:'2026-11-21T00:00:00Z'}],cursor:null});
 await h.get('shared-refresh').listeners.click();
 const content=h.get('shared-posts').children[0].children[1];
 assert.equal(Array.from(content.children[1].textContent).length,141);
 assert.equal(content.children[2].textContent,'続きを読む');
 content.children[2].listeners.click();assert.equal(content.children[1].textContent,'🌿'.repeat(141)+' #生活');
 h.get('home-search').value='該当なし';h.get('home-search').listeners.input();
 assert.equal(h.get('shared-posts').children[0].textContent,'該当する投稿はありません。');
});
test('older posts append without replacing existing rows or refetching buffered posts',async()=>{
 const items=Array.from({length:45},(_,i)=>({id:'a'+i,personaId:'ai',body:'投稿'+i,createdAt:'2026-11-21T00:'+String(59-i).padStart(2,'0')+':00Z'}));
 const h=setup(null,{items,cursor:null});await h.get('shared-refresh').listeners.click();
 assert.equal(h.get('shared-posts').children.length,30);assert.equal(h.get('shared-more').hidden,false);
 const first=h.get('shared-posts').children[0];const calls=h.calls.length;await h.get('shared-more').listeners.click();
 assert.equal(h.calls.length,calls);assert.equal(h.get('shared-posts').children.length,46);assert.equal(h.get('shared-posts').children[0],first);assert.equal(h.get('shared-more').hidden,true);
});

test('likes and bookmarks persist separately without writing to the API',async()=>{
 const h=setup();await h.get('shared-refresh').listeners.click();
 const content=h.get('shared-posts').children[0].children[1];const actions=content.children[2].children;
 const like=actions.find(a=>a.title==='いいね（このブラウザ）');const bookmark=actions.find(a=>a.title==='ブックマーク（このブラウザ）');
 like.listeners.click();bookmark.listeners.click();assert.equal(like['aria-pressed'],'true');assert.equal(bookmark['aria-pressed'],'true');
 const saved=JSON.parse(h.storage.get('secondbrain.web.postInteractions.v1'));assert.equal(saved['shared:post-id'].liked,true);assert.equal(saved['shared:post-id'].bookmarked,true);
 like.listeners.click();assert.equal(like['aria-pressed'],'false');assert.equal(bookmark['aria-pressed'],'true');
 assert.equal(h.calls.filter(c=>c.method!=='GET').length,0);
});

test('author name opens reading profile and the back control restores home',async()=>{
 const h=setup(null,{items:[{id:'auto',personaId:'ai',personaName:'紹介するAI',body:'本文',createdAt:'2026-11-21T00:00:00Z'}],cursor:null});
 await h.get('shared-refresh').listeners.click();
 const author=h.get('shared-posts').children[0].children[1].children[0].children[0];author.listeners.click();
 assert.equal(h.get('reader-profile').hidden,false);assert.equal(h.get('reader-profile-name').textContent,'紹介するAI');
 assert.equal(h.get('reader-profile-posts').children.length,1);
 assert.equal(h.get('reader-profile-posts').children[0].children[1].children[1].textContent,'本文');
 h.get('reader-profile-back').listeners.click();assert.equal(h.get('reader-profile').hidden,true);
 h.get('self-profile-avatar').listeners.click();assert.equal(h.get('reader-profile-name').textContent,'あなた');
 assert.equal(h.get('reader-profile-message').hidden,true);
});

test('timeline follow saves shared AWS state and failure leaves the previous state',async()=>{
 const person={id:'ai',name:'AI',followerCount:0};const h=setup(null,{items:[{id:'auto',personaId:'ai',body:'本文',createdAt:'2026-11-21T00:00:00Z'}],cursor:null},[person]);
 await h.get('shared-refresh').listeners.click();const actions=h.get('shared-posts').children[0].children[1].children[2].children;
 const follow=actions.find(a=>a.className==='follow-toggle');await follow.listeners.click();
 assert.equal(person.followerCount,1);assert.equal(follow['aria-pressed'],'true');
 assert.deepEqual(h.calls.find(c=>c.method==='PUT').body.following,true);
 h.setFail(true);await follow.listeners.click();assert.equal(person.followerCount,1);assert.equal(follow.disabled,true);
});

test('scroll sentinel appends once, preserves existing rows, and stops at the end',async()=>{
 const items=Array.from({length:45},(_,i)=>({id:'s'+i,body:'投稿'+i,createdAt:'2026-11-21T00:'+String(59-i).padStart(2,'0')+':00Z'}));
 const h=setup(null,{items,cursor:null},[],true);await h.get('shared-refresh').listeners.click();
 const first=h.get('shared-posts').children[0], observer=h.observers.at(-1);
 observer.callback([{isIntersecting:true}]);observer.callback([{isIntersecting:true}]);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(h.get('shared-posts').children.length,46);assert.equal(h.get('shared-posts').children[0],first);
 const count=h.calls.length;observer.callback([{isIntersecting:true}]);assert.equal(h.calls.length,count);
 assert.equal(h.get('feed-load-status').textContent,'すべての投稿を読み込みました。');
});

test('sidebar AI names open the matching reading profile and genre tags find all matching people',async()=>{
 const people=[{id:'coffee',name:'しずく',topics:'コーヒー'},{id:'anime',name:'つむぎ',topics:'アニメ新作'},{id:'vt',name:'かな',topics:'VTuber 音楽'}];
 const h=setup(null,{items:[{id:'p',personaId:'coffee',body:'今日の一杯',createdAt:'2026-11-21T00:00:00Z'}],cursor:null},people);
 await h.get('shared-refresh').listeners.click();
 const name=h.get('home-people').children[0].children[1];assert.equal(name.textContent,'しずく');name.listeners.click();
 assert.equal(h.get('reader-profile-name').textContent,'しずく');assert.equal(h.get('reader-profile').hidden,false);
 const tag=h.get('home-genres').children.find(b=>b.textContent==='#アニメ・漫画');tag.listeners.click();
 const row=h.get('home-genre-people').children[1];assert.equal(row.children[1].textContent,'つむぎ');
 row.children[1].listeners.click();assert.equal(h.get('reader-profile-name').textContent,'つむぎ');
 assert.equal(h.get('home-genres').children.find(b=>b.textContent==='#アニメ・漫画')['aria-pressed'],'true');
 h.get('home-genres').children.find(b=>b.textContent==='#アニメ・漫画').listeners.click();assert.equal(h.get('home-genre-people').children.length,0);
});

test('article image URL wins over generated media and failure leaves only the text',async()=>{
 const p={id:'news-id',personaId:'ai',body:'ニュース本文',createdAt:'2026-11-21T00:00:00Z',imageState:'source_only',
   images:[{index:0,sha256:'a'.repeat(64)}],sources:[{id:'web-one',url:'https://example.com/article',imageURL:'https://cdn.example.com/photo.jpg'}]};
 const h=setup(null,{items:[p],cursor:null});await h.get('shared-refresh').listeners.click();
 const all=e=>[e,...e.children.flatMap(all)];
 const img=all(h.get('shared-posts')).find(e=>e.src==='https://cdn.example.com/photo.jpg');
 assert.ok(img);assert.equal(img.referrerPolicy,'no-referrer');
 assert.ok(!h.calls.some(c=>c.path.includes('/post-images/')));
 img.onerror();assert.ok(!all(h.get('shared-posts')).some(e=>e===img));
 assert.ok(all(h.get('shared-posts')).some(e=>e.textContent==='ニュース本文'));
});
test('news without an article image never falls back to generated media',async()=>{
 const p={id:'news-id',personaId:'ai',body:'本文だけ',createdAt:'2026-11-21T00:00:00Z',imageState:'source_only',images:[{index:0,sha256:'a'.repeat(64)}],sources:[]};
 const h=setup(null,{items:[p],cursor:null});await h.get('shared-refresh').listeners.click();
 assert.ok(!h.calls.some(c=>c.path.includes('/post-images/')));
 const all=e=>[e,...e.children.flatMap(all)];
 assert.ok(!all(h.get('shared-posts')).some(e=>e.className==='stream-media'));
});

test('route restore retains loaded rows and restores the visible post anchor after layout shifts',async()=>{
 const h=setup(null,{items:[{id:'a',personaId:'ai',body:'投稿',createdAt:'2026-11-21T00:00:00Z'}],cursor:null},[{id:'ai',name:'担当AI',topics:'読書'}]);
 await h.get('shared-refresh').listeners.click();const first=h.get('shared-posts').children[0],calls=h.calls.length;
 first.getBoundingClientRect=()=>({top:-40,bottom:200});const snapshot=h.window.SecondBrainWorkspace.snapshot();
 assert.equal(snapshot.anchor.key,'automatic:a');assert.equal(snapshot.anchor.top,-40);
 await h.window.SecondBrainWorkspace.renderRoute({panel:'workspace',persona:'ai'});
 assert.equal(h.get('reader-profile-name').textContent,'担当AI');
 await h.window.SecondBrainWorkspace.renderRoute({panel:'workspace'},snapshot);
 assert.equal(h.get('shared-posts').children[0],first);assert.equal(h.calls.length,calls);assert.equal(h.get('reader-profile').hidden,true);
 first.getBoundingClientRect=()=>({top:60,bottom:300});h.window.scrollY=1000;h.window.scrollTo=({top})=>{h.window.scrollY=top;};
 let materialized=false;first.scrollIntoView=()=>{materialized=true;};
 h.window.SecondBrainWorkspace.restoreAnchor(snapshot);assert.equal(materialized,true);assert.equal(h.window.scrollY,1100);
});

test('AI list follow button shares saved state, announces failures and calls filter refresh only after confirmation',async()=>{
 const person={id:'ai',name:'担当AI',followerCount:0};const h=setup(null,null,[person]);let changed=0;
 const button=h.window.SecondBrainWorkspace.createFollowButton(person,()=>changed++);
 await button.listeners.click();assert.equal(person.followerCount,1);assert.equal(changed,1);assert.equal(button['aria-pressed'],'true');assert.match(h.get('message').textContent,/フォローしました/);
 h.setFail(true);await button.listeners.click();assert.equal(person.followerCount,1);assert.equal(changed,1);assert.match(h.get('message').textContent,/変更結果を確認できません/);assert.equal(button.disabled,true);
});

test('AI list check waits for confirmation, ignores duplicate clicks and marks uncertain failures unconfirmed',async()=>{
 const person={id:'ai',name:'AI',followerCount:0};const h=setup(null,null,[person]);
 const check=h.window.SecondBrainWorkspace.createFollowButton(person,()=>{},true);
 assert.equal(check.role,'checkbox');assert.equal(check['aria-checked'],'false');
 const pending=check.listeners.click();assert.equal(check['aria-checked'],'false');assert.equal(check.disabled,true);
 await check.listeners.click();await pending;assert.equal(h.calls.filter(c=>c.method==='PUT').length,1);assert.equal(check.disabled,false);
 h.setFail(true);const failed=check.listeners.click();assert.equal(check['aria-checked'],'true');await failed;assert.equal(check['aria-checked'],'mixed');assert.equal(check.disabled,true);
});
test('late list retrieval cannot overwrite a follow change, and old controls use the new objects',async()=>{
 const person={id:'ai',name:'AI',followerCount:0};const h=setup(null,null,[person]);const workspace=h.window.SecondBrainWorkspace;
 const check=workspace.createFollowButton(person,()=>{},true),version=workspace.followVersion();
 await check.listeners.click();const stale={id:'ai',name:'AI',followerCount:0};workspace.acceptPersonas([stale],version);assert.equal(stale.followerCount,1);
 const newest={id:'ai',name:'AI',followerCount:0};workspace.acceptPersonas([newest],workspace.followVersion());assert.equal(check['aria-checked'],'false');
 await check.listeners.click();assert.equal(newest.followerCount,1);
});
test('cached display never presents an actionable unconfirmed follow state',async()=>{
 const h=setup(null,null,[{id:'ai',name:'AI',cachedDisplayOnly:true}]);
 const check=h.window.SecondBrainWorkspace.createFollowButton({id:'ai',name:'AI',cachedDisplayOnly:true},()=>{},true);
 assert.equal(check.disabled,true);assert.equal(check.textContent,'…');await check.listeners.click();assert.equal(h.calls.length,0);
});

test('compose entry preserves an unfinished message and does not send it',()=>{
 const h=setup();h.get('shared-body').value='送信前の下書き';
 h.window.SecondBrainWorkspace.compose();
 assert.equal(h.get('shared-body').value,'送信前の下書き');
 assert.equal(h.calls.filter(c=>c.method==='POST').length,0);
});
test('visible post actions retain their meaning after toggling local state',async()=>{
 const h=setup();await h.get('shared-refresh').listeners.click();
 const content=h.get('shared-posts').children[0].children[1];
 const actions=content.children[2].children;
 const like=actions.find(a=>a.dataset.action==='like');
 assert.equal(like.children[1].textContent,'いいね');
 like.listeners.click();assert.equal(like.children[1].textContent,'いいね');assert.equal(like['aria-pressed'],'true');
 const reply=actions.find(a=>a.dataset.action==='reply');assert.equal(reply.children[1].textContent,'返信');
});
test('closing the authenticated workspace clears the composer draft and visible conversation',()=>{
 const h=setup();h.get('shared-body').value='未送信の本文';h.get('shared-thread').children=[new Element()];
 h.window.SecondBrainWorkspace.resetComposer();
 assert.equal(h.get('shared-body').value,'');assert.equal(h.get('shared-thread').children.length,0);assert.equal(h.get('shared-send').disabled,true);
});

test('retry of failed latest feed starts at the first page even after all posts were previously loaded',async()=>{
 const h=setup(null,{items:[],cursor:null});await h.get('shared-refresh').listeners.click();
 h.setFeedFail(true);await h.get('shared-refresh').listeners.click();assert.equal(h.get('shared-more').textContent,'再試行');
 h.setFeedFail(false);const oldCalls=h.calls.length;await h.get('shared-more').listeners.click();
 const retried=h.calls.slice(oldCalls);assert.equal(retried.length,2);assert.ok(retried.every(c=>!c.path.includes('?')));
});
test('retry of a failed appended feed resumes the saved cursor and keeps existing rows',async()=>{
 const automatic={items:Array.from({length:30},(_,i)=>({id:'auto'+i,body:'本文',createdAt:'2026-11-21T00:00:00Z'})),cursor:'older-page'};
 const h=setup(null,automatic);await h.get('shared-refresh').listeners.click();const first=h.get('shared-posts').children[0];
 h.setFeedFail(true);await h.get('shared-more').listeners.click();assert.equal(h.get('shared-posts').children[0],first);
 h.setFeedFail(false);const count=h.calls.length;await h.get('shared-more').listeners.click();
 assert.ok(h.calls.slice(count).some(c=>c.path==='/v1/posts?cursor=older-page'));assert.equal(h.get('shared-posts').children[0],first);
});
test('AI metadata arriving after the feed updates authors and discovery without fetching posts again',async()=>{
 const h=setup(null,{items:[{id:'auto',personaId:'late-ai',body:'本文',createdAt:'2026-11-21T00:00:00Z'}],cursor:null});
 await h.get('shared-refresh').listeners.click();const previous=h.calls.length;
 h.setPersonas([{id:'late-ai',name:'取得後のAI',followerCount:1}]);
 h.window.SecondBrainWorkspace.syncPersonas();
 assert.equal(h.get('shared-posts').children[0].children[1].children[0].children[0].textContent,'取得後のAI');
 assert.equal(h.get('home-following').textContent,1);assert.equal(h.get('home-people').children.length,1);assert.equal(h.calls.length,previous);
});

test('post discussion protects an existing draft and prepares a new question without sending',()=>{const h=setup();const body=h.get('shared-body'),person=h.get('shared-persona');body.value='入力中の下書き';person.value='old';h.setConfirm(()=>false);assert.equal(h.window.SecondBrainWorkspace.discussPost({id:'p',personaId:'new',body:'対象本文'}),false);assert.equal(body.value,'入力中の下書き');assert.equal(person.value,'old');h.setConfirm(()=>true);assert.equal(h.window.SecondBrainWorkspace.discussPost({id:'p',personaId:'new',body:'対象本文'}),true);assert.match(body.value,/対象本文/);assert.equal(person.value,'new');assert.equal(h.calls.length,0);});
