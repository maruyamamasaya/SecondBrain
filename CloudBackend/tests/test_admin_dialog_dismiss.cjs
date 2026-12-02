const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
function setup(){
 const dialogs=['post-dialog','home-profile-dialog','persona-dialog','user-profile-dialog'].map(id=>({id,open:true,listeners:{},addEventListener(n,f){this.listeners[n]=f;},getBoundingClientRect(){return{left:20,right:120,top:20,bottom:120};},close(){this.open=false;}}));
 let ai=0,profile=0;
 vm.runInNewContext(fs.readFileSync('CloudBackend/admin/dialog-dismiss.js','utf8'),{document:{querySelectorAll:()=>dialogs},closePersona(){ai++;},window:{SecondBrainUserProfiles:{close(){profile++;}}}});
 const event=(d,x,y,target=d)=>({button:0,target,clientX:x,clientY:y});
 const click=(d,x,y)=>{d.listeners.pointerdown(event(d,x,y));d.listeners.click(event(d,x,y));};
 return {dialogs,event,click,counts:()=>[ai,profile]};
}
test('all dialogs dismiss on backdrop; editors delegate to their guarded close paths',()=>{
 const h=setup();for(const d of h.dialogs)h.click(d,0,0);
 assert.equal(h.dialogs[0].open,false);assert.equal(h.dialogs[1].open,false);assert.deepEqual(h.counts(),[1,1]);assert.equal(h.dialogs[2].open,true);
});
test('dialog padding, child clicks, drags and cancelled pointers do not dismiss',()=>{
 const h=setup();const d=h.dialogs[0];h.click(d,30,30);assert.equal(d.open,true);
 d.listeners.pointerdown(h.event(d,0,0,{}));d.listeners.click(h.event(d,0,0,{}));assert.equal(d.open,true);
 d.listeners.pointerdown(h.event(d,30,30));d.listeners.click(h.event(d,0,0));assert.equal(d.open,true);
 d.listeners.pointerdown(h.event(d,0,0));d.listeners.pointercancel();d.listeners.click(h.event(d,0,0));assert.equal(d.open,true);
});
