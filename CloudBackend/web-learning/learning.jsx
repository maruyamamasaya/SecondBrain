import React,{useState,useEffect,useRef} from '../web-reading/node_modules/react/index.js';
import {createRoot} from '../web-reading/node_modules/react-dom/client.js';
import {createClient} from './client.mjs';
import {emptyBackup,swiftNow,saveState} from './merge.mjs';
import {markdown} from './markdown.jsx';
import {headingID,readingFraction} from './article-links.mjs';
let root,epoch=0,current=null,mounted=null,lastQuery='';
const settings=()=>window.SECONDBRAIN_CONFIG?.learning;
const open=(id,fragment='')=>{if(fragment)window.SecondBrainLearning.fragment={id,value:fragment};window.SecondBrainNavigation.reading('learn',id);};
function Learning({id:routeId,generation}) {
  const records=routeId==='@records',id=records?null:routeId;
  const [catalog,setCatalog]=useState([]),[me,setMe]=useState(null),[text,setText]=useState(null),[bodyError,setBodyError]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(true),[query,setQuery]=useState(lastQuery),[attempt,retry]=useState(0),[backup,setBackup]=useState(null),[dirty,setDirty]=useState(false),[saving,setSaving]=useState(false),[savedMessage,setSavedMessage]=useState('');
  const base=useRef(null),body=useRef(null),client=useRef(null),data=useRef(null),flushTimer=useRef(()=>{});
  const active=()=>generation===epoch;
  const item=catalog.find(a=>a.id===id);
  const writable=settings()?.stateWrite===true && me?.capabilities.includes('learnleaf/state-write') && base.current!==null;
  const update=fn=>{if(!active()||!writable||saving)return;const next=JSON.parse(JSON.stringify(data.current));fn(next);data.current=next;setBackup(next);setSavedMessage('');setDirty(true);window.SecondBrainLearning.dirty=true;};
  useEffect(()=>{
    window.SecondBrainLearning.dirty=dirty;window.SecondBrainLearning.saving=saving;
    const leave=e=>{if(dirty||saving){e.preventDefault();e.returnValue='';}};
    window.addEventListener('beforeunload',leave);
    return()=>{window.removeEventListener('beforeunload',leave);};
  },[dirty,saving]);
  useEffect(()=>{
    let valid=true;setBusy(true);setError('');
    (async()=>{
      const c=createClient(settings(),window.SecondBrainAuth);client.current=c;
      const m=await c.api('/v2/me');
      if(m.contractVersion!=='learnleaf.integration.v1'||m.stateOwner!=='principal')throw Error('未対応の学習API契約です。');
      if(!m.capabilities.includes('learnleaf/article-read'))throw Error('記事の閲覧権限がありません。再認証してください。');
      if(!valid||!active())return;
      const cat=await c.api('/v2/catalog');
      if(!valid||!active())return;
      let state=null;
      let stateError='';
      if(m.capabilities.includes('learnleaf/state-read')) {try {state=await c.api('/v2/state');}catch(e){stateError='学習記録は未取得のため更新できません。'+e.message;}}
      if(!valid||!active())return;
      setMe(m);setCatalog(cat.articles);if(stateError)setError(stateError);base.current=state;data.current=state?.backup||emptyBackup();setBackup(state?data.current:null);
    })().catch(e=>{if(valid&&active())setError(e.message);}).finally(()=>{if(valid&&active())setBusy(false);});
    return()=>{valid=false;};
  },[attempt]);
  useEffect(()=>{
    let valid=true;setText(null);setBodyError('');if(!item)return;
    client.current.article(item).then(value=>{if(valid&&active())setText(value);}).catch(async e=>{
      if(valid&&active()) {setBodyError(e.message);setError(e.message);if(e.status===409){try{const cat=await client.current.api('/v2/catalog');if(valid&&active())setCatalog(cat.articles);}catch{} }}
    });
    return()=>{valid=false;};
  },[item?.id,item?.contentHash,attempt]);
  useEffect(()=>{
    if(!text||!item)return;
    const fragment=window.SecondBrainLearning.fragment;
    if(fragment?.id===id){window.SecondBrainLearning.fragment=null;requestAnimationFrame(()=>{if(active())document.getElementById(headingID(fragment.value))?.scrollIntoView({block:'start'});});return;}
    const position=data.current?.progress[id]?.readingPosition;
    if(position?.contentHash===item.contentHash) requestAnimationFrame(()=>{if(active()&&body.current){const el=body.current;window.scrollTo({top:el.getBoundingClientRect().top+window.scrollY+position.fraction*Math.max(0,el.offsetHeight-window.innerHeight),behavior:'instant'});}});
  },[text]);
  useEffect(()=>{
    if(!text||!item||!writable)return;
    let start=null;
    const flush=()=>{
      if(start===null)return;
      const began=start;start=null;
      const seconds=Math.min(86400,Math.max(0,(performance.now()-began.uptime)/1000));
      if(seconds<1||!active()||window.SecondBrainLearning.saving)return;
      update(next=>{next.sessions.push({id:crypto.randomUUID(),articleId:id,startedAt:began.date,durationSeconds:seconds});});
    };
    const toggle=()=>{flush();if(!document.hidden&&document.hasFocus()&&!saving)start={date:swiftNow(),uptime:performance.now()};};
    flushTimer.current=flush;window.SecondBrainLearning.flush=flush;
    const interval=setInterval(toggle,30000);toggle();
    document.addEventListener('visibilitychange',toggle);window.addEventListener('focus',toggle);window.addEventListener('blur',toggle);
    return()=>{flush();clearInterval(interval);document.removeEventListener('visibilitychange',toggle);window.removeEventListener('focus',toggle);window.removeEventListener('blur',toggle);};
  },[text,id,writable,saving]);
  useEffect(()=>{if(!id&&catalog.length)requestAnimationFrame(()=>{if(active())window.scrollTo({top:history.state?.scroll||0,behavior:'instant'});});},[catalog.length]);
  async function save() {
    if(saving||window.SecondBrainLearning.saving||!writable)return;
    flushTimer.current();window.SecondBrainLearning.saving=true;setSaving(true);setError('');
    try {
      const result=await saveState(client.current,base.current,data.current);
      if(!active())return;
      base.current=result.state;
      data.current=result.saved?result.state.backup:result.pending;setBackup(data.current);setDirty(!result.saved);
      if(result.saved)setSavedMessage('学習記録を保存しました。');
      if(!result.saved)setError('保存結果を再確認しました。記録を統合したので、もう一度「記録を保存」を押してください。');
    }catch(e){if(active())setError('保存できませんでした。未送信の記録を保持しています。'+e.message);}
    finally{if(active()){window.SecondBrainLearning.saving=false;setSaving(false);}}
  }
  function position() {const el=body.current;if(!el)return;update(next=>{const record=next.progress[id]||{title:item.title,completed:false};record.lastViewedAt=swiftNow();record.readingPosition={contentHash:item.contentHash,fraction:readingFraction(el.getBoundingClientRect().top,el.offsetHeight,window.innerHeight),updatedAt:swiftNow()};next.progress[id]=record;});}
  useEffect(()=>{
    if(!text||!item||!writable||saving)return;
    let timer;
    const capture=()=>{clearTimeout(timer);timer=setTimeout(()=>{if(active())position();},500);};
    window.addEventListener('scroll',capture,{passive:true});
    return()=>{clearTimeout(timer);window.removeEventListener('scroll',capture);};
  },[text,id,writable,saving]);
  return <section className="card reading-detail">
    <nav aria-label="学習のページ"><button onClick={()=>window.SecondBrainNavigation.panel('learn')}>記事一覧</button><button onClick={()=>open('@records')}>学習記録</button></nav>
    {!busy&&me&&<p className="meta">{catalog.length}記事 · {writable?'変更は「記録を保存」で反映します。':'学習記録は閲覧のみです。'}</p>}
    {id&&<button onClick={()=>window.SecondBrainNavigation.readingBack('learn')}>記事一覧へ戻る</button>}
    {busy&&<p role="status">学習記事を読み込み中…</p>}
    {error&&<div role="alert"><p>{error}</p><button disabled={dirty||saving} onClick={()=>retry(v=>v+1)}>再試行・一覧更新</button><button onClick={()=>{if(window.SecondBrainLearning.canLeave())window.SecondBrainLearning.reauthenticate();}}>再認証</button></div>}
    {records?<><h2 id="reading-detail-learn" tabIndex={-1}>学習記録</h2>{backup&&<><p>読了 {Object.values(backup.progress).filter(p=>p.completed).length}件 · お気に入り {(backup.favorites||[]).length}件 · 学習時間 {Math.floor(backup.sessions.reduce((n,s)=>n+s.durationSeconds,0)/60)}分</p><h3>記事ごとの記録</h3>{[...new Set([...Object.keys(backup.progress),...(backup.favorites||[]),...backup.sessions.map(s=>s.articleId)])].map(key=>{const article=catalog.find(a=>a.id===key),record=backup.progress[key];return <article key={key}><h4>{article?<button onClick={()=>open(key)}>{article.title}</button>:record?.title||key}</h4><p>{record?.completed?'読了':'未読了'} · {(backup.favorites||[]).includes(key)?'お気に入り · ':''}{Math.floor(backup.sessions.filter(s=>s.articleId===key).reduce((n,s)=>n+s.durationSeconds,0)/60)}分{!article?' · 原本にない記事の記録を保持しています。':''}</p></article>;})}<h3>コレクション</h3>{(backup.collections||[]).map(c=><p key={c.id}>{c.name} · {c.articleIDs.length}記事</p>)}</>}</>:id ? item?<><h2 id="reading-detail-learn" tabIndex={-1}>{item.title}</h2><p className="meta">{item.id} · {item.path}</p>{text===null?<p role="status">{bodyError?'本文を取得できませんでした。上の再試行ボタンから取得し直せます。':'本文を読み込み中…'}</p>:<div ref={body} className="reading-body learning-body">{markdown(text,catalog,item,(target,fragment)=>{if(target===id&&fragment){document.getElementById(headingID(fragment))?.scrollIntoView({block:'start'});}else open(target,fragment);})}</div>}
      {backup&&<section aria-label="学習記録"><p>学習時間 {Math.floor(backup.sessions.filter(s=>s.articleId===id).reduce((n,s)=>n+s.durationSeconds,0)/60)}分</p>
      <label><input type="checkbox" disabled={!writable||saving} checked={backup.progress[id]?.completed||false} onChange={()=>update(n=>{const r=n.progress[id]||{title:item.title,completed:false};r.completed=!r.completed;n.progress[id]=r;})}/>読了</label>
      <label><input type="checkbox" disabled={!writable||saving} checked={(backup.favorites||[]).includes(id)} onChange={()=>update(n=>{n.favorites=(n.favorites||[]).includes(id)?n.favorites.filter(x=>x!==id):[...(n.favorites||[]),id];})}/>お気に入り</label>
      <button disabled={!writable||saving||text===null} onClick={position}>現在の読書位置を記録</button>
      <fieldset disabled={!writable||saving}><legend>コレクション</legend>{(backup.collections||[]).map(c=><div key={c.id}><label><input type="checkbox" checked={c.articleIDs.includes(id)} onChange={()=>update(n=>{const v=n.collections.find(x=>x.id===c.id);v.articleIDs=v.articleIDs.includes(id)?v.articleIDs.filter(x=>x!==id):[...v.articleIDs,id];})}/>{c.name}</label><button onClick={()=>{const name=window.prompt('コレクション名',c.name)?.trim();if(name&&[...name].length<=80)update(n=>{n.collections.find(x=>x.id===c.id).name=name;});}}>名前を変更</button><button onClick={()=>{if(window.confirm('このコレクションを削除しますか？'))update(n=>{n.collections=n.collections.filter(x=>x.id!==c.id);});}}>削除</button></div>)}<form onSubmit={e=>{e.preventDefault();const name=e.currentTarget.elements.collectionName.value.trim();if(!name||[...name].length>80)return;update(n=>{n.collections=[...(n.collections||[]),{id:crypto.randomUUID(),name,articleIDs:[id]}];});e.currentTarget.reset();}}><label>新しいコレクション<input name="collectionName" maxLength={80} required/></label><button>作成して追加</button></form></fieldset></section>}
    </>:!busy&&<p>記事が見つかりません。一覧から開き直してください。</p>:<><label>記事を探す<input type="search" value={query} onChange={e=>{lastQuery=e.target.value;setQuery(lastQuery);}}/></label><div className="reading-list">{catalog.filter(a=>[a.title,a.path,...(a.tags||[])].join(' ').toLocaleLowerCase().includes(query.toLocaleLowerCase())).map(a=><article key={a.id}><h3><button onClick={()=>open(a.id)}>{a.title}</button></h3><p className="meta">{a.path} {(backup?.favorites||[]).includes(a.id)?'お気に入り':''} {backup?.progress[a.id]?.completed?'読了':''}</p></article>)}</div>{!busy&&!error&&!catalog.length&&<p>記事はまだありません。</p>}{!busy&&catalog.length>0&&!catalog.some(a=>[a.title,a.path,...(a.tags||[])].join(' ').toLocaleLowerCase().includes(query.toLocaleLowerCase()))&&<p>条件に一致する記事はありません。</p>}</>}
    {savedMessage&&<p role="status">{savedMessage}</p>}
    {dirty&&<p role="status">未送信の学習記録があります。画面を離れる前に保存してください。</p>}
    {writable&&<button disabled={!dirty||saving} onClick={save}>{saving?'保存中…':'記録を保存'}</button>}
  </section>;
}
window.SecondBrainLearning={dirty:false,saving:false,
  canLeave(){this.flush?.();if(this.saving)return false;if(!this.dirty)return true;if(!window.confirm('未送信の学習記録は画面を離れると失われます。破棄して移動しますか？'))return false;this.dirty=false;return true;},
  reauthenticate(){window.SecondBrainAuth.clear();this.reset();login();},
  show(panel,id){current={panel,id};
    const node=document.getElementById('learn-root');if(!node)return;
    if(!root)root=createRoot(node);
    if(panel!=='learn'){mounted=null;epoch++;root.render(null);this.dirty=false;return;}
    if(!settings()?.enabled){root.render(<section className="card"><p>学習機能は接続準備中です。</p></section>);return;}
    if(document.getElementById('workspace')?.hidden)return;
    epoch++;mounted={panel,id};this.dirty=false;this.saving=false;root.render(<Learning key={epoch} id={id} generation={epoch}/>);
  },resume(){if(current?.panel==='learn'&&(!mounted||mounted.panel!==current.panel||mounted.id!==current.id))this.show(current.panel,current.id);},reset(){epoch++;mounted=null;lastQuery='';root?.render(null);this.dirty=false;this.saving=false;this.flush=null;}
};
