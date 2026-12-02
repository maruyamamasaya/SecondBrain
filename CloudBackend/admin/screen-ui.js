/* 既存の一覧取得・読書・保存を変更せず、検索結果の表示条件を共通化する。 */
'use strict';
(()=>{
 for(const button of document.querySelectorAll('[data-scroll-target]'))button.addEventListener('click',()=>{const target=document.getElementById(button.dataset.scrollTarget);target?.setAttribute('tabindex','-1');target?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});target?.focus({preventScroll:true});});
 const root=document.getElementById('learn-root');if(!root)return;
 let folder='',state='',queued=false;
 function select(label,values,initial,change){const wrap=document.createElement('label');wrap.textContent=label;const el=document.createElement('select');el.setAttribute('aria-label',label);for(const[value,text]of values){const option=document.createElement('option');option.value=value;option.textContent=text;el.append(option);}el.value=initial;el.addEventListener('change',()=>change(el.value));wrap.append(el);return wrap;}
 function apply(){
  const list=root.querySelector('.reading-list');if(!list)return;
  const cards=[...list.children].filter(el=>el.tagName==='ARTICLE');
  let tools=root.querySelector('.learning-filters');
  if(!tools){tools=document.createElement('div');tools.className='learning-filters';tools.setAttribute('aria-label','学習記事の絞り込み');list.before(tools);}
  const loading=[...root.querySelectorAll('[role="status"]')].some(el=>el.textContent.includes('学習記事を読み込み中'));tools.hidden=loading;if(loading)return;
  const folders=[...new Set(cards.map(el=>el.querySelector('.meta')?.textContent.trim().split('/')[0]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'ja'));
  if(folder&&!folders.includes(folder))folders.push(folder);
  const signature=folders.join('|');
  if(tools.dataset.folders!==signature){
   tools.dataset.folders=signature;tools.replaceChildren(
    select('分類',[['','すべての分類'],...folders.map(v=>[v,v])],folder,value=>{folder=value;apply();}),
    select('学習状況',[['','すべて'],['favorite','お気に入り'],['completed','読了'],['unread','未読了']],state,value=>{state=value;apply();})
   );
   const clear=document.createElement('button');clear.type='button';clear.textContent='分類・状況を解除';clear.addEventListener('click',()=>{folder='';state='';delete tools.dataset.folders;apply();});tools.append(clear);
   const count=document.createElement('p');count.className='help learning-filter-count';count.setAttribute('role','status');tools.append(count);
  }
  let shown=0;for(const card of cards){const meta=card.querySelector('.meta')?.textContent.trim()||'';const matchFolder=!folder||meta.split('/')[0]===folder;const matchState=!state||(state==='favorite'?meta.includes('お気に入り'):state==='completed'?meta.includes('読了'):!meta.includes('読了'));card.hidden=!(matchFolder&&matchState);if(!card.hidden)shown++;}
  const count=tools.querySelector('.learning-filter-count');const text='表示 '+shown+'件 ／ 検索結果 '+cards.length+'件';if(count.textContent!==text)count.textContent=text;
 }
 const observer=new MutationObserver(()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;apply();});});observer.observe(root,{childList:true,characterData:true,subtree:true});apply();
})();
