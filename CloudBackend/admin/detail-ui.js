/* 詳細を読む操作だけを追加し、保存・生成は既存controllerへ委譲する。 */
'use strict';
(()=>{
 const $=id=>document.getElementById(id),button=(text,fn)=>{const el=document.createElement('button');el.type='button';el.textContent=text;el.addEventListener('click',fn);return el;};
 function reveal(el){
  const dialog=el.closest('dialog');const bars=dialog?[dialog.querySelector('.detail-toolbar')]:[document.querySelector('body > header'),document.querySelector('.workspace-nav'),document.querySelector('.article-detail-controls')];
  const bottom=Math.max(0,...bars.filter(bar=>bar&&!bar.hidden).map(bar=>bar.getBoundingClientRect().bottom));const top=el.getBoundingClientRect().top;if(top<bottom+16)(dialog||window).scrollBy?.({top:top-bottom-16,behavior:'instant'});
 }
 function jump(el){if(!el)return;el.setAttribute('tabindex','-1');el.scrollIntoView({block:'start'});reveal(el);el.focus({preventScroll:true});}
 function finder(getBody,key){
  const box=document.createElement('div');box.className='detail-find';box.hidden=true;
  const label=document.createElement('label');label.textContent='本文内を検索';const input=document.createElement('input');input.type='search';input.setAttribute('aria-label','本文内を検索');input.placeholder='本文の言葉を入力';label.append(input);
  const count=document.createElement('span');count.setAttribute('role','status');const prev=button('前へ',()=>move(-1)),next=button('次へ',()=>move(1)),close=button('検索を閉じる',()=>{box.hidden=true;clear();});
  box.append(label,prev,next,count,close);let ranges=[],index=-1;
  function clear(){if(window.CSS?.highlights)CSS.highlights.delete(key);ranges=[];index=-1;count.textContent='';prev.disabled=next.disabled=true;}
  function move(direction){if(!ranges.length)return;index=(index+direction+ranges.length)%ranges.length;const range=ranges[index];if(typeof Highlight==='function'&&window.CSS?.highlights)CSS.highlights.set(key,new Highlight(range));else{const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);}range.startContainer.parentElement.scrollIntoView({block:'center'});reveal(range.startContainer.parentElement);count.textContent=(index+1)+' / '+ranges.length+'件';}
  function search(){clear();const body=getBody(),q=input.value.trim().toLocaleLowerCase('ja');if(!body||!q)return;
   const walker=document.createTreeWalker(body,NodeFilter.SHOW_TEXT);const nodes=[];let text='',node;while(node=walker.nextNode()){nodes.push({node,start:text.length,end:text.length+node.textContent.length});text+=node.textContent;}
   const haystack=text.toLocaleLowerCase('ja');let offset=0;while(ranges.length<500){const pos=haystack.indexOf(q,offset);if(pos<0)break;const start=nodes.find(v=>v.end>pos),end=nodes.find(v=>v.end>=pos+q.length);if(!start||!end)break;const range=document.createRange();range.setStart(start.node,pos-start.start);range.setEnd(end.node,pos+q.length-end.start);ranges.push(range);offset=pos+q.length;}
   prev.disabled=next.disabled=!ranges.length;count.textContent=ranges.length?'0 / '+ranges.length+'件':'一致する箇所はありません';if(ranges.length)move(1);
  }
  input.addEventListener('input',search);input.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();move(event.shiftKey?-1:1);}if(event.key==='Escape'){event.preventDefault();event.stopPropagation();box.hidden=true;clear();}});
  clear();return{box,open(){box.hidden=false;input.focus();input.select();},reset(){box.hidden=true;input.value='';clear();}};
 }
 const profile=$('reader-profile');let query='',profileKey='';
 if(profile){
  const bar=document.createElement('div');bar.className='detail-toolbar profile-toolbar';bar.append($('reader-profile-back'),$('reader-profile-message'));profile.prepend(bar);
  const label=document.createElement('label');label.className='profile-post-search';label.textContent='このプロフィールの投稿を検索';const input=document.createElement('input');input.type='search';input.placeholder='読み込み済みの本文から検索';label.append(input);$('reader-profile-posts').before(label);input.addEventListener('input',()=>{query=input.value;window.SecondBrainWorkspace?.filterProfilePosts?.();});
  profile.dataset.detailEnhanced='true';window.SecondBrainDetailView={profileQuery:()=>query,profileChanged:p=>{const key=p.role==='human'?'you':p.personaId;if(key!==profileKey){profileKey=key;query='';input.value='';}}};
 }
 const dialog=$('post-dialog');let current=null;
 if(dialog){
  const bar=document.createElement('div');bar.className='detail-toolbar post-toolbar';const close=$('close-post');close.textContent='閉じて戻る';
  const search=finder(()=>$('post-body'),'post-detail-search');const ask=button('この投稿についてAIに聞く',()=>{if(current&&window.SecondBrainWorkspace?.discussPost?.(current))dialog.close();});ask.className='primary';ask.hidden=true;
  const status=document.createElement('p');status.className='help detail-copy-status';status.setAttribute('role','status');
  bar.append(close,button('本文を検索',()=>search.open()),button('本文をコピー',async()=>{try{await navigator.clipboard.writeText(current?.body||$('post-body').textContent);if(dialog.open)status.textContent='本文をコピーしました。';}catch{if(dialog.open)status.textContent='コピーできませんでした。本文を選択してコピーしてください。';}}),ask);
  dialog.prepend(bar,search.box);$('post-body').after(status);
  for(const id of ['post-sources','post-generation']){const section=$(id).closest('section');const heading=section.querySelector('h3');const details=document.createElement('details');details.className='post-secondary';const summary=document.createElement('summary');summary.textContent=heading.textContent;details.append(summary);for(const child of [...section.childNodes])if(child!==heading)details.append(child);section.replaceWith(details);}
  window.SecondBrainDetailView=Object.assign(window.SecondBrainDetailView||{},{setPost:p=>{current={id:p.id,body:p.body||'',personaId:p.personaId,threadId:p.threadId,role:p.role};ask.hidden=!p.personaId&&!p.threadId;status.textContent='';search.reset();for(const details of dialog.querySelectorAll('.post-secondary'))details.open=false;dialog.scrollTop=0;}});
  dialog.addEventListener('close',()=>{current=null;search.reset();status.textContent='';});
 }
 const root=$('learn-root');if(root){
  const bar=document.createElement('div');bar.className='detail-toolbar article-detail-toolbar';bar.hidden=true;const search=finder(()=>root.querySelector('.learning-body'),'learning-detail-search');
  const toc=document.createElement('details');toc.className='article-toc';const summary=document.createElement('summary');summary.textContent='目次';const entries=document.createElement('div');entries.className='toc-entries';toc.append(summary,entries);
  bar.append(button('記事一覧へ戻る',()=>window.SecondBrainNavigation?.readingBack('learn')),toc,button('本文を検索',()=>search.open()),button('学習記録へ',()=>jump(root.querySelector('section[aria-label="学習記録"]'))));
  const host=document.createElement('div');host.className='article-detail-controls';host.append(bar,search.box);root.before(host);let body=null,queued=false;
  function refresh(){const next=root.querySelector('.learning-body');bar.hidden=!next;root.classList.toggle('detail-enhanced',!!next);if(next!==body){body=next;search.reset();entries.replaceChildren();toc.open=false;if(body)for(const h of body.querySelectorAll('h1,h2,h3')){const item=button(h.textContent,()=>{toc.open=false;jump(h);});entries.append(item);}toc.hidden=!entries.children.length;}
   for(const el of root.querySelectorAll('button'))if(el.textContent==='記事一覧へ戻る')el.dataset.legacyReadingBack='true';
   const record=root.querySelector('section[aria-label="学習記録"]');bar.lastElementChild.hidden=!record;
  }
  new MutationObserver(()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;refresh();});}).observe(root,{childList:true,subtree:true});refresh();
 }
 const workspace=$('workspace');if(workspace)new MutationObserver(()=>{if(workspace.hidden){window.SecondBrainDetailView?.setPost?.({});query='';profileKey='';const input=profile?.querySelector('.profile-post-search input');if(input)input.value='';}}).observe(workspace,{attributes:true,attributeFilter:['hidden']});
})();
