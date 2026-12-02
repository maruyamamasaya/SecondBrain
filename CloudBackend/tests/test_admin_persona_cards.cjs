const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
class Element {
 constructor(tag){this.tag=tag;this.dataset={};this.children=[];this.listeners={};}
 append(...items){this.children.push(...items);}
 replaceChildren(){this.children=[];}
 setAttribute(k,v){this[k]=v;}
 addEventListener(k,v){this.listeners[k]=v;}
}
test('AI cards open profiles from name and icon, isolate editing and include a direct follow action',()=>{
 const source=fs.readFileSync('CloudBackend/admin/app.js','utf8');const list=new Element('div'),opened=[],edited=[],follows=[];
 const p={id:'ai-1',name:'担当AI',topics:'コーヒー',followerCount:1};
 const context={document:{createElement:tag=>new Element(tag)},state:{personas:[p]},$:()=>list,personaIconObserver:null,personaIconQueue:[],attachPersonaIcon(){},personaTitle:()=> '担当',personaIntroduction:()=> '紹介',personaGenres:()=>['コーヒー'],openPersona:person=>edited.push(person.id),filterList(){},window:{SecondBrainNavigation:{profile:id=>opened.push(id)},SecondBrainWorkspace:{createFollowButton:person=>{follows.push(person.id);return new Element('button');}}}};
 vm.runInNewContext(source.slice(source.indexOf('function renderPersonaCards()'),source.indexOf('async function load(')),context);context.renderPersonaCards();
 const card=list.children[0],avatar=card.children[0],name=card.children[1].children[0],actions=card.children.at(-1);
 assert.equal(card.children.some(child=>child.className==='persona-role'||child.className==='persona-intro'),false);assert.equal(card.tag,'article');assert.equal(card.listeners.click,undefined);assert.equal(card.dataset.personaId,p.id);
 avatar.listeners.click();name.listeners.click();assert.deepEqual(opened,[p.id,p.id]);assert.deepEqual(edited,[]);
 actions.children[1].listeners.click();assert.deepEqual(edited,[p.id]);assert.deepEqual(follows,[p.id]);assert.equal(actions.children[1].textContent,'設定');
});
