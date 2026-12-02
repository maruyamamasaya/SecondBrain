const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
function setup(hash='#/',saved=null){
 const events={},els={'workspace-label':{},'operations-menu':{open:false},'page-title':{focus(){}},'reader-profile-name':{focus(){}},message:{}},body={dataset:{}};
 const panels=[],routes=[],entries=[{hash,state:saved}],frames=[];let index=0,counter=0;
 const location={hash};
 const history={get state(){return entries[index].state;},replaceState(state,_,url){entries[index]={hash:url||location.hash,state};if(url)location.hash=url;},pushState(state,_,url){entries.splice(++index);entries[index]={hash:url,state};location.hash=url;},back(){if(index){index--;location.hash=entries[index].hash;events.popstate();}},forward(){if(index+1<entries.length){index++;location.hash=entries[index].hash;events.popstate();}}};
 const nav=['workspace','people','library','overview','usage','architecture'].map(panel=>({dataset:{panel},hidden:false,addEventListener(_,f){this.click=f;}}));
 const window={scrollY:0,addEventListener(n,f){events[n]=f;},scrollTo({top}){this.scrollY=top;},SecondBrainPanels:{show:p=>panels.push(p)},SecondBrainWorkspace:{snapshot:()=>({feedCount:60,search:'珈琲'}),renderRoute:async(route,snapshot)=>routes.push({route,snapshot})}};
 vm.runInNewContext(fs.readFileSync('CloudBackend/admin/workspace-modes.js','utf8'),{window,document:{body,getElementById:id=>els[id],querySelectorAll:()=>nav,querySelector:()=>null},location,history,crypto:{randomUUID:()=>String(++counter)},requestAnimationFrame:f=>frames.push(f)});
 async function settle(){for(let i=0;i<5;i++)await Promise.resolve();while(frames.length)frames.shift()();}
 return {window,history,location,els,nav,panels,routes,entries,events,settle,body};
}
test('shared routes support menu URLs, back/forward, scroll and loaded-list state without adding history on restore',async()=>{
 const h=setup();await h.settle();h.window.scrollY=1460;h.events.scroll();
 h.nav[1].click();await h.settle();assert.equal(h.location.hash,'#/ai');assert.equal(h.window.scrollY,0);
 h.window.scrollY=620;h.events.scroll();h.window.SecondBrainNavigation.profile('ai-123');await h.settle();
 assert.equal(h.location.hash,'#/ai/ai-123');assert.equal(h.routes.at(-1).route.persona,'ai-123');
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/ai');assert.equal(h.window.scrollY,620);
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/');assert.equal(h.window.scrollY,1460);assert.equal(h.routes.at(-1).snapshot.feedCount,60);
 const length=h.entries.length;h.history.forward();await h.settle();assert.equal(h.location.hash,'#/ai');assert.equal(h.window.scrollY,620);assert.equal(h.entries.length,length);
 h.nav[4].click();await h.settle();assert.equal(h.location.hash,'#/settings/usage');assert.equal(h.els['operations-menu'].open,false);assert.ok(h.nav.every(b=>!b.hidden));
});
test('direct profiles and reload restore URL and position, with a safe home fallback for an external entry',async()=>{
 const h=setup('#/ai/a%20b',{secondbrain:true,entry:'old',scroll:850,workspace:{feedCount:90}});await h.settle();
 assert.equal(h.routes.at(-1).route.persona,'a b');assert.equal(h.window.scrollY,850);assert.equal(h.routes.at(-1).snapshot.feedCount,90);
 h.window.SecondBrainNavigation.back();await h.settle();assert.equal(h.location.hash,'#/');
 const malformed=setup('#/ai/%ZZ');await malformed.settle();assert.equal(malformed.location.hash,'#/');
});
test('rapid navigation does not restore the previous route scroll after the next screen',async()=>{
 const h=setup();await h.settle();h.window.scrollY=700;h.events.scroll();
 h.nav[1].click();h.nav[2].click();await h.settle();assert.equal(h.location.hash,'#/library');assert.equal(h.window.scrollY,0);
});
test('common navigation sits above content and settings use a contained dropdown',()=>{
 const html=fs.readFileSync('CloudBackend/admin/index.html','utf8');
 assert.ok(html.indexOf('<nav class="workspace-nav"')<html.indexOf('<section class="intro"'));
 assert.match(html.replace(/<svg\b[\s\S]*?<\/svg>/g,''),/<summary>設定・運用<\/summary><div class="operations-items">/);
 const css=fs.readFileSync('CloudBackend/admin/style.css','utf8');assert.match(css,/共通メニューは上部タブ/);
});
test('home tab restores reading position and loaded feed after other tabs and keeps independent history entries',async()=>{
 const h=setup();await h.settle();h.window.scrollY=2840;h.events.scroll();
 h.nav[1].click();await h.settle();h.window.scrollY=450;h.events.scroll();
 h.nav[0].click();await h.settle();assert.equal(h.window.scrollY,2840);assert.equal(h.routes.at(-1).snapshot.feedCount,60);assert.equal(h.routes.at(-1).snapshot.search,'珈琲');
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/ai');assert.equal(h.window.scrollY,450);
 h.history.forward();await h.settle();assert.equal(h.location.hash,'#/');assert.equal(h.window.scrollY,2840);
 h.window.scrollY=3960;h.events.scroll();h.nav[4].click();await h.settle();h.nav[0].click();await h.settle();assert.equal(h.window.scrollY,3960);
});
test('profile scrolling does not replace home position and a fresh page can reuse the saved home state',async()=>{
 const h=setup();await h.settle();h.window.scrollY=1900;h.events.scroll();h.window.SecondBrainNavigation.profile('ai');await h.settle();h.window.scrollY=350;h.events.scroll();
 h.nav[1].click();await h.settle();const saved=JSON.parse(JSON.stringify(h.history.state));
 const fresh=setup('#/ai',saved);await fresh.settle();fresh.nav[0].click();await fresh.settle();assert.equal(fresh.window.scrollY,1900);assert.equal(fresh.routes.at(-1).snapshot.feedCount,60);
});

test('editor guard cancels tab navigation and restores the accepted URL after cancelled browser back',async()=>{
 const h=setup();await h.settle();
 h.nav[1].click();await h.settle();assert.equal(h.location.hash,'#/ai');
 h.window.SecondBrainPanels.canLeave=()=>false;
 h.nav[2].click();await h.settle();assert.equal(h.location.hash,'#/ai');
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/ai');
 h.window.SecondBrainPanels.canLeave=()=>true;
 h.nav[2].click();await h.settle();assert.equal(h.location.hash,'#/library');
});
test('AI and library tabs retain separate positions while a new tab starts at the top',async()=>{
 const h=setup();await h.settle();h.window.scrollY=1400;h.events.scroll();
 h.nav[1].click();await h.settle();assert.equal(h.window.scrollY,0);h.window.scrollY=2120;h.events.scroll();
 h.nav[2].click();await h.settle();assert.equal(h.window.scrollY,0);h.window.scrollY=3360;h.events.scroll();
 h.nav[1].click();await h.settle();assert.equal(h.window.scrollY,2120);assert.equal(h.routes.at(-1).snapshot,undefined);
 h.nav[0].click();await h.settle();assert.equal(h.window.scrollY,1400);assert.equal(h.routes.at(-1).snapshot.feedCount,60);
 h.nav[2].click();await h.settle();assert.equal(h.window.scrollY,3360);
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/');assert.equal(h.window.scrollY,1400);
 h.history.forward();await h.settle();assert.equal(h.location.hash,'#/library');assert.equal(h.window.scrollY,3360);
});
test('tab positions survive an intermediate screen reload without treating a profile as the AI list',async()=>{
 const h=setup();await h.settle();h.nav[1].click();await h.settle();h.window.scrollY=1270;h.events.scroll();
 h.window.SecondBrainNavigation.profile('ai');await h.settle();h.window.scrollY=350;h.events.scroll();
 h.nav[2].click();await h.settle();h.window.scrollY=2460;h.events.scroll();h.nav[0].click();await h.settle();
 const fresh=setup('#/',JSON.parse(JSON.stringify(h.history.state)));await fresh.settle();
 fresh.nav[1].click();await fresh.settle();assert.equal(fresh.window.scrollY,1270);
 fresh.nav[2].click();await fresh.settle();assert.equal(fresh.window.scrollY,2460);
});

test('operations dropdown dismisses outside, on Escape and after selecting the current destination',async()=>{
 const h=setup('#/settings/usage');await h.settle();const menu=h.els['operations-menu'];
 assert.equal(menu.open,false);
 const inside={};menu.contains=target=>target===inside;
 menu.open=true;h.events.click({target:inside});assert.equal(menu.open,true);
 h.events.click({target:{}});assert.equal(menu.open,false);
 let focused=false,prevented=false;
 menu.querySelector=()=>({focus(){focused=true;}});
 menu.open=true;h.events.keydown({key:'Enter'});assert.equal(menu.open,true);
 h.events.keydown({key:'Escape',preventDefault(){prevented=true;}});
 assert.equal(menu.open,false);assert.equal(focused,true);assert.equal(prevented,true);
 menu.open=true;const length=h.entries.length;h.nav[4].click();await h.settle();
 assert.equal(menu.open,false);assert.equal(h.entries.length,length);
 menu.open=true;h.nav[3].click();await h.settle();
 assert.equal(menu.open,false);assert.equal(h.location.hash,'#/settings');
});
test('each settings destination retains its own position across tabs and history',async()=>{
 const h=setup();await h.settle();
 for(const [index,y] of [[3,680],[4,1420],[5,3780]]) {
  h.nav[index].click();await h.settle();assert.equal(h.window.scrollY,0);h.window.scrollY=y;h.events.scroll();
 }
 for(const [index,y] of [[3,680],[4,1420],[5,3780]]) {
  h.nav[1].click();await h.settle();h.nav[index].click();await h.settle();assert.equal(h.window.scrollY,y);
 }
 h.history.back();await h.settle();assert.equal(h.location.hash,'#/ai');h.history.forward();await h.settle();assert.equal(h.window.scrollY,3780);
});

test('reading detail URLs keep list and detail positions with browser back, forward and direct reload',async()=>{
 const h=setup('#/blog');await h.settle();h.window.scrollY=980;h.events.scroll();
 h.window.SecondBrainNavigation.reading('blog','article /1');await h.settle();assert.equal(h.location.hash,'#/blog/article%20%2F1');assert.equal(h.routes.at(-1).route.readingId,'article /1');
 h.window.scrollY=430;h.events.scroll();h.history.back();await h.settle();assert.equal(h.location.hash,'#/blog');assert.equal(h.window.scrollY,980);
 h.history.forward();await h.settle();assert.equal(h.window.scrollY,430);
 h.window.SecondBrainNavigation.readingBack('blog');await h.settle();assert.equal(h.location.hash,'#/blog');
 const direct=setup('#/letters/letter-1');await direct.settle();assert.equal(direct.routes.at(-1).route.readingId,'letter-1');
 direct.window.SecondBrainNavigation.readingBack('letters');await direct.settle();assert.equal(direct.location.hash,'#/letters');
});

test('removed post and history pages open statistics', async()=>{
 for (const path of ['/settings/posts','/settings/history']) {
  const h=setup('#'+path);await h.settle();assert.equal(h.routes.at(-1).route.panel,'usage');
 }
 const html=fs.readFileSync('CloudBackend/admin/index.html','utf8');
 assert.ok(!/id="panel-(timeline|history)"/.test(html));
 assert.ok(!/data-panel="(timeline|history)"/.test(html));
 assert.ok(html.indexOf('id="posts"')>html.indexOf('id="panel-usage"'));
});

test('learning uses independent article URLs and restores catalog position through back and forward',async()=>{
 const h=setup('#/learn');await h.settle();assert.equal(h.routes.at(-1).route.panel,'learn');
 h.window.scrollY=580;h.events.scroll();h.window.SecondBrainNavigation.reading('learn','20261119-120000');await h.settle();
 assert.equal(h.location.hash,'#/learn/articles/20261119-120000');assert.equal(h.routes.at(-1).route.readingId,'20261119-120000');
 h.window.SecondBrainNavigation.readingBack('learn');await h.settle();assert.equal(h.location.hash,'#/learn');assert.equal(h.window.scrollY,580);
 h.history.forward();await h.settle();assert.equal(h.routes.at(-1).route.panel,'learn');
 const direct=setup('#/learn/articles/20261119-120000');await direct.settle();assert.equal(direct.routes.at(-1).route.readingId,'20261119-120000');
});

test('learning has distinct catalog, article and records URLs with history restoration',async()=>{
 const h=setup('#/learn');await h.settle();h.window.scrollY=830;h.events.scroll();h.window.SecondBrainNavigation.reading('learn','20261119-120000');await h.settle();assert.equal(h.location.hash,'#/learn/articles/20261119-120000');h.window.SecondBrainNavigation.readingBack('learn');await h.settle();assert.equal(h.location.hash,'#/learn');assert.equal(h.window.scrollY,830);h.window.SecondBrainNavigation.reading('learn','@records');await h.settle();assert.equal(h.location.hash,'#/learn/records');const deep=setup('#/learn/records');await deep.settle();assert.equal(deep.routes.at(-1).route.readingId,'@records');
});
