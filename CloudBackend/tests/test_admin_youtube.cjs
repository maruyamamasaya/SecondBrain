const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');
const {JSDOM}=require('../web-reading/node_modules/jsdom');
function setup(){
 const dom=new JSDOM(fs.readFileSync('CloudBackend/admin/index.html','utf8'),{runScripts:'outside-only',url:'https://example.test/index.html'}),w=dom.window;
 w.SECONDBRAIN_CONFIG={};w.SecondBrainAuth={token:async()=>null};w.confirm=()=>false;
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(){this.open=false};
 w.eval(fs.readFileSync('CloudBackend/admin/app.js','utf8')+';window.ytFixture={openPersona,beginPersonaEditing,canLeavePersona,setApi:fn=>{api=fn;},setPeople:p=>{state.personas=p;},setLoad:fn=>{load=fn;}};');
 return{dom,w,app:w.ytFixture,get:id=>w.document.getElementById(id)};
}
test('YouTube settings reopen, preserve zero views and empty exclusions, and protect edits',()=>{
 const h=setup();h.app.openPersona({id:'a',name:'動画',instructions:'指示',topics:'動画',enabled:true,externalSearchMode:'youtube',youtubeSettings:{channelIds:['UC5CwaMl1eIgY8h02uZw7u8A'],maxAgeHours:12,minViews:0,includeTerms:['cover'],excludeTerms:[]}});
 assert.equal(h.get('persona-search-mode').value,'youtube');assert.equal(h.get('persona-youtube-views').value,'0');assert.equal(h.get('persona-youtube-exclude').value,'');
 assert.equal(h.app.canLeavePersona(),true);h.get('persona-youtube-age').value='24';assert.equal(h.app.canLeavePersona(),true);h.get('close-persona').click();h.app.openPersona({id:'a',name:'動画',instructions:'指示',topics:'動画',enabled:true});assert.equal(h.get('persona-youtube-age').value,'24');assert.equal(h.get('persona-youtube-views').value,'0');
 h.dom.window.close();
});
test('real save includes the shared acquisition settings, not only persona instructions',async()=>{
 const h=setup(),p={id:'a',name:'動画',instructions:'指示',topics:'動画',enabled:true,revision:7};h.app.setPeople([p]);h.app.openPersona(p);
 h.get('persona-search-enabled').checked=true;h.get('persona-search-mode').value='youtube';h.get('persona-youtube-channels').value='UC5CwaMl1eIgY8h02uZw7u8A';h.get('persona-youtube-include').value='歌ってみた\ncover';
 let saved;h.app.setApi(async(path,method,value)=>{saved={path,method,value};return p});h.app.setLoad(async()=>{});
 h.get('persona-form').dispatchEvent(new h.w.Event('submit',{cancelable:true}));await new Promise(r=>setTimeout(r,20));
 assert.equal(saved.method,'PUT');assert.equal(saved.value.revision,7);assert.equal(saved.value.externalSearchMode,'youtube');
 assert.deepEqual(Array.from(saved.value.youtubeSettings.channelIds),['UC5CwaMl1eIgY8h02uZw7u8A']);assert.equal(saved.value.youtubeSettings.maxAgeHours,24);assert.equal(saved.value.youtubeSettings.minViews,1000);assert.deepEqual(Array.from(saved.value.youtubeSettings.includeTerms),['歌ってみた','cover']);h.dom.window.close();
});

test('article image policy and individual instructions survive drafts and reach the save API',async()=>{
 const h=setup(),p={id:'art',name:'画家と展覧会ノート',instructions:'人物像',topics:'美術',enabled:true,revision:4};
 h.app.setPeople([p]);h.app.openPersona(p);
 assert.equal(h.get('persona-image-policy').value,'artwork');
 h.get('persona-image-instructions').value='作品そのもの。広告は不要';
 h.get('close-persona').click();h.app.openPersona(p);
 assert.equal(h.get('persona-image-instructions').value,'作品そのもの。広告は不要');
 let saved;h.app.setApi(async(path,method,value)=>{saved=value;return p});h.app.setLoad(async()=>{});
 h.get('persona-form').dispatchEvent(new h.w.Event('submit',{cancelable:true}));await new Promise(r=>setTimeout(r,20));
 assert.equal(saved.imageSelectionPolicy,'artwork');assert.equal(saved.imageSelectionInstructions,'作品そのもの。広告は不要');
 h.app.openPersona({id:'news',name:'ニュース',instructions:'指示',enabled:true});
 assert.equal(h.get('persona-image-policy').value,'charts');assert.equal(h.get('persona-image-instructions').value,'');
 h.dom.window.close();
});

test('broad discovery modes remain visible and survive editing other fields',async()=>{
 const h=setup(),p={id:'all',name:'YouTube・歌ってみた新着',instructions:'指示',topics:'音楽',enabled:true,revision:2,externalSearchMode:'youtube',youtubeSettings:{discoveryMode:'covers',channelIds:[],minViews:0,maxAgeHours:24,includeTerms:['cover'],excludeTerms:[]}};
 h.app.setPeople([p]);h.app.openPersona(p);
 assert.match(h.get('persona-youtube-discovery-note').textContent,/新人・個人/);
 let saved;h.app.setApi(async(path,method,value)=>{saved=value;return p});h.app.setLoad(async()=>{});
 h.get('persona-form').dispatchEvent(new h.w.Event('submit',{cancelable:true}));await new Promise(r=>setTimeout(r,20));
 assert.equal(saved.youtubeSettings.discoveryMode,'covers');assert.equal(saved.youtubeSettings.minViews,0);h.dom.window.close();
});
