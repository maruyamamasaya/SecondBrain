const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
function setup(){
 const doc={body:{},querySelector:()=>null,querySelectorAll:()=>[],createElementNS:(_,tag)=>({tag,dataset:{},attrs:{},setAttribute(k,v){this.attrs[k]=v;},append(child){this.child=child;}})};
 const c={document:doc,window:{},MutationObserver:class{observe(){}},requestAnimationFrame:fn=>fn()};
 vm.runInNewContext(fs.readFileSync('CloudBackend/admin/icons.js','utf8'),c);return c;
}
function button(text,attrs={}){return {tagName:'BUTTON',id:'',dataset:{},classList:{contains:()=>false},childNodes:[],textContent:text,children:[],matches:()=>false,closest:()=>null,getAttribute:k=>attrs[k]||null,querySelectorAll(){return this.children;},querySelector(){return this.children[0]||null;},prepend(el){el.remove=()=>{this.children=[];};this.children.unshift(el);}};}
test('dynamic icons keep accessible labels and are idempotent after text updates',()=>{
 const c=setup(),el=button('本文をコピー',{'aria-label':'本文をコピー'}),root={querySelectorAll:()=>[el]};
 c.window.SecondBrainIcons.decorate(root);assert.equal(el.children.length,1);assert.equal(el.children[0].child.attrs.href,'#ui-copy');assert.equal(el.textContent,'本文をコピー');
 c.window.SecondBrainIcons.decorate(root);assert.equal(el.children.length,1);
 el.children=[];el.textContent='保存中…';c.window.SecondBrainIcons.decorate(root);assert.equal(el.children[0].child.attrs.href,'#ui-copy');
});
test('profile names and avatars keep their existing images, and legacy post glyphs are replaced',()=>{
 const c=setup(),avatar=button('人');avatar.matches=()=>true;assert.equal(c.window.SecondBrainIcons.iconName(avatar),null);
 const like=button('♡',{'aria-label':'いいね（このブラウザ）'});like.closest=selector=>selector==='.stream-actions' ? {} : null;const text={nodeType:3,textContent:'♡'};like.childNodes=[text];
 c.window.SecondBrainIcons.decorate({querySelectorAll:()=>[like]});assert.equal(text.textContent,'');assert.equal(like.children[0].child.attrs.href,'#ui-heart');assert.equal(like.children[0].attrs['aria-hidden'],'true');
});
