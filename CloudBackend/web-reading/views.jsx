import {mountOperationalLogs} from './operational-logs.jsx';
import React, {useLayoutEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {flushSync} from 'react-dom';
import formTemplates from 'secondbrain-form-contract';
const roots=new Map();
function render(container,content){
 if(!container)return;
 let root=roots.get(container);if(!root){root=createRoot(container);roots.set(container,root);}
 flushSync(()=>root.render(content));
}
function clear(container){const root=roots.get(container);if(root){flushSync(()=>root.unmount());roots.delete(container);}}
// 非表示・未接続の古い一覧は保持せず、controllerの認証世代と同時に破棄する。
function reset(){for(const container of [...roots.keys()])clear(container);}
function NativeRegion({mount,tag:Tag='span',className,version}){
 const ref=useRef(null),initial=useRef(mount);initial.current=mount;
 useLayoutEffect(()=>{const el=ref.current,cleanup=initial.current(el);return()=>{if(typeof cleanup==='function')cleanup();el.replaceChildren();};},[version]);
 return <Tag ref={ref} className={className} style={{display:'contents'}}/>;
}
function Avatar({person,label,initial,onClick,attach,iconJPEG,className='persona-avatar'}){
 const ref=useRef(null),[failedSource,setFailedSource]=useState(null);
 useLayoutEffect(()=>{if(person)attach?.(ref.current,person);},[person?.id,person?.icon?.sha256]);
 const raw=iconJPEG || (!person?.icon&&person?.iconData);
 return <button ref={ref} type="button" className={className} aria-label={label} onClick={onClick}>{initial}{raw&&raw!==failedSource&&/^[A-Za-z0-9+/=\r\n]+$/.test(raw)?<img src={'data:image/jpeg;base64,'+raw} alt="" loading="lazy" onError={()=>setFailedSource(raw)}/>:null}</button>;
}
function Personas({items,title,introduction,genres,attach,profile,edit,follow}){
 return items.map(p=><article key={p.id} className="persona-card" data-persona-id={p.id} data-search={[p.name,p.role,p.topics,title(p),introduction(p)].filter(Boolean).join(' ')} data-genres={JSON.stringify(genres(p))}>
  <Avatar person={p} label={p.name+'のプロフィールを開く'} initial={Array.from(p.name||'？')[0]} onClick={()=>profile(p.id)} attach={attach}/>
  <strong title={p.name}><button type="button" className="persona-name" aria-label={p.name+'のプロフィールを開く'} onClick={()=>profile(p.id)}>{p.name}</button></strong>
  <span className="persona-genres">{genres(p).map(t=>'#'+t).join(' ')}</span>
  <div className="persona-card-actions"><NativeRegion mount={el=>el.append(follow(p))}/><button type="button" className="persona-edit" aria-label={p.name+'の設定を編集'} disabled={Boolean(p.cachedDisplayOnly)} onClick={()=>edit(p)}>設定</button></div>
 </article>);
}
function Summary({title,description,metadata}){return <><strong>{title}</strong>{description?<p>{description}</p>:null}{metadata?<div className="meta">{metadata}</div>:null}</>;}
function DocumentCard({document:d,people,date,actor,open,opened,onToggle,remove}){
 return <article><strong>{d.title}</strong><div className="meta">{date(d.updatedAt)}</div><p className="help">参照を許可：{people.length}人</p>
  <details open={opened.has(d.id)} onToggle={event=>{if(event.currentTarget.isConnected)onToggle(d.id,event.currentTarget.open);}}><summary>詳細・参照設定</summary><p>{d.sourcePath+' · 版'+d.revision}</p>
   <p className="meta">{'作成者（登録者）：'+actor(d.createdBy,d.createdVia)+' · 作成日時：'+(d.createdAt?date(d.createdAt):'未記録')+'\n更新者：'+actor(d.updatedBy,d.updatedVia)}</p>
   <div className="document-people"><p className="help">参照を許可：{people.length}人</p>{people.length?people.map(p=><button key={p.id} type="button" className="document-persona" title={p.name+'の参照設定を開く'} onClick={()=>open(p)}>{p.name}</button>):<p className="help">許可したAIはいません。</p>}</div>
   <button type="button" onClick={event=>remove(event.currentTarget,d)}>参照対象から外す</button>
  </details>
 </article>;
}
function Documents({tree,totals,query,folders,details,people,date,actor,open,toggleFolder,toggleDetail,remove}){
 function branch(node,total,path){return <>
  {[...node.folders].sort(([a],[b])=>a.localeCompare(b,'ja')).map(([name,child])=>{const key=path+'/'+name,count=total.folders.get(name).count;return <details key={key} className="document-folder" open={Boolean(query)||folders.has(key)} onToggle={event=>{if(event.target===event.currentTarget&&!query)toggleFolder(key,event.currentTarget.open);}}><summary>{name+'（'+(query?child.count+' / '+count:count)+'件）'}</summary><div className="document-folder-content list">{branch(child,total.folders.get(name),key)}</div></details>;})}
  {[...node.documents].sort((a,b)=>String(a.title).localeCompare(String(b.title),'ja')).map(d=><DocumentCard key={d.id} document={d} people={people.filter(p=>(p.documentIds||[]).includes(d.id))} date={date} actor={actor} open={open} opened={details} onToggle={toggleDetail} remove={remove}/>)}
 </>;}
 return tree.count?branch(tree,totals,''):<p>{query?'一致する資料はありません。':'参照資料はまだありません。'}</p>;
}
function PublicFeeds({sources,query,date,legacy=false}){
 return sources.length?sources.map(source=><details key={source.id||source.url||source.name} className="list-item" open={Boolean(query)}><summary>{legacy?source.name:source.name+'（'+source.items.length+'件） · '+(source.state==='cached'?'前回の資料を利用中（再取得は失敗）':source.state==='waitingKey'?'appID待ち・休止中':source.state==='failed'?'取得失敗':source.stale?'期限切れ':source.state==='ok'?'取得成功':'未取得')}</summary>
  <p>{`${source.state==='cached'?'前回の資料を利用中（再取得は失敗）':source.state==='waitingKey'?'appID待ち・休止中':source.state==='failed'?'取得失敗':source.state==='ok'?'取得成功':'未取得'} · ${source.stale?'確認期限切れ':'確認期限内'} · ${source.items.length?source.items.length+'件':'対象期間の情報なし'} · 確認 ${source.checkedAt?date(source.checkedAt):'未確認'} · ${source.intervalSeconds/3600}時間間隔`}</p>
  {source.items.map((item,index)=>{let url;try{url=new URL(item.url);if(url.protocol!=='https:'||url.username||url.password||!source.hosts.includes(url.hostname))return null;}catch{return null;}return <p key={item.id||index}><a href={url.href} target="_blank" rel="noopener noreferrer">{item.title}</a>{' · 発表 '+date(item.publishedAt)}</p>;})}
 </details>):<p>条件に一致する配信はありません。</p>;
}
function Post({post:p,canOpen,api}){
 const [expanded,setExpanded]=useState(false),[message,setMessage]=useState(''),[views,setViews]=useState(()=>api.interaction(p).views||0),[revision,refresh]=useState(0);
 const row=useRef(null),feedback=useRef(null),callbacks=useRef(api);callbacks.current=api;
 useLayoutEffect(()=>api.observe?.(row.current,p,()=>setViews(api.interaction(p).views||0)),[p,canOpen]);
 const chars=Array.from(p.body||''),v=api.interaction(p),person=api.person(p);
 const action=(kind,label,fn,short,props={})=><button type="button" data-action={kind} title={label} aria-label={label} onClick={fn} {...props}><span className="action-icon" aria-hidden="true"/><span className="action-label">{short}</span></button>;
 function toggle(key,label){const old=v[key];v[key]=!old;if(!api.saveInteractions())v[key]=old;refresh(revision+1);}
 return <article ref={row} className="stream-post" data-role={p.role||'ai'} data-post-key={(p.threadId?'shared:':'automatic:')+p.id}>
  <Avatar person={person} label={api.name(p)+'のプロフィール'} initial={Array.from(api.name(p))[0]} onClick={()=>api.profile(p)} attach={api.attachIcon} iconJPEG={p.role==='human'?api.humanIcon:null} className="persona-avatar stream-avatar"/>
  <div className="stream-content"><div className="stream-author"><button type="button" className="author-profile-link" onClick={()=>api.profile(p)}>{api.name(p)}</button><span className="stream-handle">{api.handle(p)}</span><span className="stream-date">{api.date(p.createdAt)}</span></div>
   {p.parentId&&p.parentPreview?<div className="help" aria-label="返信元"><strong>{p.parentPreview.personaName}への解説返信</strong><p>元投稿の抜粋：{p.parentPreview.body}</p></div>:null}
   <p className="stream-body">{expanded?p.body:chars.slice(0,140).join('')+(chars.length>140?'…':'')}</p>
   {chars.length>140?<button type="button" className="stream-expand" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?'閉じる':'続きを読む'}</button>:null}
   {p.quotedPostId?<blockquote className="quoted-post" aria-label="引用元の投稿">{p.quotedPost?.id===p.quotedPostId?<><strong>{p.quotedPost.personaName||'投稿者不明'}の投稿を引用</strong><p>{Array.from(p.quotedPost.body||'').slice(0,200).join('')}{Array.from(p.quotedPost.body||'').length>200?'…':''}</p><button type="button" onClick={()=>api.openPost(p.quotedPost)}>引用元の全文・出典を開く</button><small>引用時点の内容</small></>:<p>引用元の内容が記録されていません。</p>}</blockquote>:null}
   <NativeRegion tag="div" version={JSON.stringify([p.images,p.sources,p.imageState])} mount={el=>api.media(p,el)}/>
   <div className="stream-actions">
    {canOpen?action('reply',p.threadId?'会話・返信を開く':'このAIに詳しく聞く',()=>api.reply(p),p.threadId?'返信':'AIに聞く'):null}
    {action('copy','本文をコピー',()=>navigator.clipboard.writeText(p.body).then(()=>setMessage('本文をコピーしました。')).catch(()=>setMessage('コピーできませんでした。本文を選択してコピーできます。')),'コピー')}
    {p.sources?.length?action('source','参照資料を見る',()=>api.openPost(p),'参照元'):null}
    {canOpen&&person&&p.role!=='human'?<NativeRegion mount={el=>el.append(api.follow(person,feedback.current))}/>:null}
    {action('like','いいね'+(v.liked?'を解除':'に追加')+'（このブラウザ）',()=>toggle('liked','いいね'),'いいね',{'aria-pressed':String(!!v.liked)})}
    {action('bookmark','ブックマーク'+(v.bookmarked?'を解除':'に追加')+'（このブラウザ）',()=>toggle('bookmarked','ブックマーク'),'保存',{'aria-pressed':String(!!v.bookmarked)})}
    {action('views','このブラウザでの閲覧数 '+views+'回',()=>setMessage('このブラウザでの閲覧：'+views+'回。投稿が半分以上、0.7秒表示されると記録します。同じ投稿は30秒間重複計測しません。'),String(views))}
   </div><p ref={feedback} className="post-action-result" role="status">{message}</p>
  </div>
 </article>;
}
const feeds=new Map();
function rows(container,items,canOpen,append,api){
 const values=append?[...(feeds.get(container)||[]),...items]:items;feeds.set(container,values);
 render(container,values.length?values.map(p=><Post key={(p.threadId?'shared:':'automatic:')+p.id} post={p} canOpen={canOpen} api={api}/>):<p className="stream-empty">該当する投稿はありません。</p>);
}
function chips(container,items,empty){render(container,items.length?items.map(item=><button key={item.key||item.label} type="button" className={item.className||'topic-chip'} aria-pressed={item.pressed} onClick={item.run}>{item.label}</button>):empty?<p className="help">{empty}</p>:null);}
let sourceVersion=0;
function People({items,api,follow=false}){return items.map(p=><div key={p.id} className={follow?'follow-list-row':'discovery-person'}><Avatar person={p} label={api.name(p)+'のプロフィール'} initial={Array.from(api.name(p))[0]} onClick={()=>api.profile(p)} attach={api.attachIcon}/><button type="button" className="author-profile-link" onClick={()=>api.profile(p)}>{api.name(p)}</button>{follow?<NativeRegion mount={el=>el.append(api.follow(p))}/>:null}</div>);}
window.SecondBrainViews={people(container,props){render(container,<>{props.label?<p className="help">{props.label}</p>:null}<People {...props}/></>);},sources(container,documents,selected,change){const version=++sourceVersion;render(container,documents.map(d=><label key={version+':'+d.id} className="check"><input type="checkbox" value={d.id} defaultChecked={selected.has(d.id)} onChange={change}/>{d.title+' · '+d.sourcePath}</label>));},render,clear(container){feeds.delete(container);clear(container);},reset(){feeds.clear();reset();},personas:(container,props)=>render(container,<Personas {...props}/>),documents:(container,props)=>render(container,<Documents {...props}/>),publicFeeds:(container,props)=>render(container,<PublicFeeds {...props}/>),rows,chips,
 table(container,rows,columns){render(container,rows.length?rows.map((row,index)=><tr key={index}>{row.map((cell,i)=><td key={i}>{cell}</td>)}</tr>):<tr><td colSpan={columns}>対象の記録はありません。</td></tr>);},
 article(parent,title,description,metadata){const element=document.createElement('article');parent.append(element);render(element,<Summary title={title} description={description} metadata={metadata}/>);return element;},
 profileChoices(container,{profiles,current,busy,choose}){render(container,profiles.map(profile=><button key={profile.id} type="button" disabled={profile.id===current?.id||busy} onClick={()=>choose(profile)}>{profile.displayName+' · @'+profile.handle+(profile.id===current?.id?'（選択中）':'')}</button>));},
 importPlan(container,items){render(container,items.map(item=><li key={item.id}>{item.file.name+' · '+(item.existing?'更新（直下の同名資料）':'新規（直下）')+' · '+({pending:'未処理',saved:'保存済み',failed:'失敗・再試行できます'}[item.status])+(item.error?'：'+item.error:'')}</li>));},
 restore(container,{rows,labels,value}){const actions={create:'新規追加',update:'上書き',unchanged:'変更なし'};render(container,rows.map(row=><details key={row.id} className="restore-persona"><summary>{actions[row.action]+'：'+row.name+'（'+row.changes.length+'項目）'}</summary><p className="meta">人物ID：{row.id}</p>{row.changes.map(change=><React.Fragment key={change.field}><h4>{labels[change.field]||change.field}</h4><div className="restore-comparison"><div><strong>現在</strong><pre>{value(change.before)}</pre></div><div><strong>復元後</strong><pre>{value(change.after)}</pre></div></div></React.Fragment>)}</details>));}
};
// 小さな集計カードも、親の置換後にrootを残さない。
new MutationObserver(()=>{for(const container of [...roots.keys()])if(!container.isConnected){clear(container);feeds.delete(container);}}).observe(document.body,{childList:true,subtree:true});

// 非制御フォームを初期化する。以後の値・disabled・改訂管理は既存controllerが所有する。
// 子の一覧はそれぞれ別のReact rootで更新し、この静的フォームrootを再描画しない。
function TemplateNode({node}){if(typeof node==='string')return node;return React.createElement(node.tag,node.props,...node.children.map((child,index)=><TemplateNode key={index} node={child}/>));}
for(const template of formTemplates){
 const container=document.getElementById(template.id);if(!container)continue;
 const values=[...container.querySelectorAll('input,textarea,select')].map(el=>({id:el.id,value:el.value,checked:el.checked}));
 flushSync(()=>createRoot(container).render(template.children.map((node,index)=><TemplateNode key={index} node={node}/>)));
 for(const value of values){if(!value.id)continue;const el=document.getElementById(value.id);if(el){if(el.type!=='file')el.value=value.value;if('checked'in el)el.checked=value.checked;}}
}

mountOperationalLogs();
