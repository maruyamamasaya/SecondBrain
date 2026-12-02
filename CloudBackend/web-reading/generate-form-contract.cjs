// 既存HTMLのフォーム契約をビルド時にReact用データへ変換する。利用者データは入力しない。
const fs=require('node:fs'),path=require('node:path'),{JSDOM}=require('jsdom');
function formContract(admin){
const document=new JSDOM(fs.readFileSync(path.join(admin,'index.html'),'utf8')).window.document;
const attributes={class:'className',for:'htmlFor',tabindex:'tabIndex',maxlength:'maxLength',minlength:'minLength',readonly:'readOnly',autocomplete:'autoComplete',autofocus:'autoFocus',colspan:'colSpan',rowspan:'rowSpan',viewbox:'viewBox','stroke-width':'strokeWidth','stroke-linecap':'strokeLinecap','stroke-linejoin':'strokeLinejoin','fill-rule':'fillRule','clip-rule':'clipRule',spellcheck:'spellCheck',inputmode:'inputMode',crossorigin:'crossOrigin'};
const boolean=new Set(['hidden','disabled','required','multiple','checked','open','autofocus','readonly','selected']);
function node(element){
 if(element.nodeType===3)return element.textContent;
 if(element.nodeType!==1)return null;
 const tag=element.localName,props={};
 for(const attribute of element.attributes){
  const key=attribute.name;if(/^on/i.test(key)||tag==='script')throw Error('実行可能な属性はフォーム契約に含めません');
  if(key==='selected')continue;
  if(key==='style'){props.style=Object.fromEntries([...element.style].map(name=>[name.replace(/-([a-z])/g,(_,c)=>c.toUpperCase()),element.style.getPropertyValue(name)]));continue;}
  props[key==='value'&&tag==='input'?'defaultValue':key==='checked'?'defaultChecked':attributes[key]||key]=boolean.has(key)?true:attribute.value;
 }
 if(tag==='select')props.defaultValue=element.multiple?[...element.selectedOptions].map(o=>o.value):element.value;
 if(tag==='textarea'){props.defaultValue=element.value;return {tag,props,children:[]};}
 return {tag,props,children:[...element.childNodes].map(node).filter(v=>v!==null)};
}
const ids=['panel-overview','panel-usage','panel-library','panel-people','panel-architecture','reader-profile','user-profile-dialog','compose-dialog','post-dialog','home-profile-dialog'];
const templates=ids.filter(id=>document.getElementById(id)).map(id=>({id,children:[...document.getElementById(id).childNodes].map(node).filter(v=>v!==null)}));
return templates;
}
module.exports=formContract;
if(require.main===module)process.stdout.write(JSON.stringify(formContract(path.resolve(process.argv[2]||path.join(__dirname,'../admin'))),null,2)+'\n');
