/* 共有投稿専用。外部文字列はtextContentで描画し、画面操作と生成要求を分ける。 */
'use strict';
(() => {
  const el = id => document.getElementById(id);
  const workspaceAPI = (path,method,body) => {
    const profile=window.SecondBrainUserProfiles?.current;
    return api(path+(profile&&path.startsWith('/v1/workspace/') ? (path.includes('?')?'&':'?')+'profile='+encodeURIComponent(profile.id) : ''),method,body);
  };
  const profileStorageSuffix = window.SecondBrainUserProfiles?.current?.id && !window.SecondBrainUserProfiles.current.legacy ? ':'+window.SecondBrainUserProfiles.current.id : '';
  const pendingStorageKey='workspace.pending'+profileStorageSuffix;
  let personas = [], posts = [], before = null, thread = null, threadPosts = [], older = null;
  let feedBusy = false, feedFailed = false, feedComplete = false, feedLoaded = false, retryFeedAppend = false;
  let timer = null, pollCount = 0, busy = false, requestVersion = 0;
  let workspaceSessionVersion = 0;
  function readPendingPost() {
    try { return JSON.parse(sessionStorage.getItem(pendingStorageKey) || 'null'); }
    catch { return null; }
  }
  const statuses = {queued:'返信の開始を待っています。', running:'AIが返信を作成しています。', completed:'返信を保存しました。',
    failed:'返信を生成できませんでした。元の投稿は保存済みです。新しいメッセージから会話を続けられます。',
    unconfirmed:'返信の完了を確認できません。自動で再生成しません。「最新に更新」で確認するか、新しい会話を始めてください。'};
  function stop() { clearTimeout(timer); timer = null; requestVersion++; }
  function active() { return !el('workspace').hidden && !el('panel-workspace').hidden; }
  function name(p) { return p.role === 'human' ? (window.SecondBrainUserProfiles?.current?.displayName || 'あなた') : personas.find(a => a.id === p.personaId)?.name || p.personaName || 'AI'; }
  function setPersonas() {
    personas = state.personas;
    const current = el('shared-persona').value;
    (globalThis.window?.SecondBrainViews?.clear(el('shared-persona')), el('shared-persona').replaceChildren(new Option('AIを呼ばずに投稿する', '')));
    for (const p of personas) el('shared-persona').append(new Option(p.name, p.id));
    el('shared-persona').value = current;
  }
  function count() {
    const size = Array.from(el('shared-body').value.trim()).length;
    el('shared-count').textContent = size + ' / 140文字';
    el('shared-send').disabled = busy || (window.SecondBrainUserProfiles && !window.SecondBrainUserProfiles.current) || size < 1 || size > 140 || !!thread?.pending;
    if(el('compose-close'))el('compose-close').disabled = busy; el('shared-new').hidden = !thread;
    el('shared-send').textContent = busy ? '保存しています…' : el('shared-persona').value ? '送信してAIの返信を依頼' : '投稿する';
  }
  const node = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  const tagsOf = p => [...new Set((p.body || '').match(/#[\p{L}\p{N}_]+/gu) || [])];
  function handle(p) { const person = personas.find(a => a.id === p.personaId); return p.role === 'human' ? '@'+(window.SecondBrainUserProfiles?.current?.handle || 'you') : '@' + (person?.handle || person?.archiveHandle || 'ai_' + (p.personaId || p.id).slice(0,8)); }
  function avatar(p) {
    const a = node('button', Array.from(name(p))[0], 'persona-avatar stream-avatar'); a.type='button'; a.setAttribute('aria-label',name(p)+'のプロフィール'); a.addEventListener('click',()=>openReaderProfile(p));
    const person = personas.find(v => v.id === p.personaId);
    if(p.role==='human'&&window.SecondBrainUserProfiles?.current?.iconJPEG){const img=node('img');img.src='data:image/jpeg;base64,'+window.SecondBrainUserProfiles.current.iconJPEG;img.alt='';a.append(img);}
    if (person && typeof attachPersonaIcon === 'function') {
      attachPersonaIcon(a,person);
      if (!person.icon && person.iconData && /^[A-Za-z0-9+/=\r\n]+$/.test(person.iconData)) { const img = node('img'); img.src = 'data:image/jpeg;base64,' + person.iconData; img.alt = ''; a.append(img); }
    }
    return a;
  }
  const followingBusy = new Set(), followButtons = new Map(), followChanges = new Map(), unconfirmedFollows = new Set();
  let followVersion = 0;
  function followButton(person, statusOutput, onSaved, checkbox = false) {
    const button=node('button'); button.type='button';button.className='follow-toggle';
    if (checkbox) { button.className='follow-check'; button.setAttribute('role','checkbox'); }
    const update=()=>{
      const current=state.personas.find(p=>p.id===person.id)||person;
      const checked=current.followerCount>0, saving=followingBusy.has(person.id);
      const unknown=Boolean(current.cachedDisplayOnly)||unconfirmedFollows.has(person.id);
      button.textContent=checkbox ? (unknown ? '…' : checked ? '✓' : '') : saving ? '保存中…' : unknown ? 'フォロー状態を要確認' : checked ? 'フォロー中' : 'フォロー';
      button.disabled=saving||unknown;
      button.setAttribute(checkbox?'aria-checked':'aria-pressed',unknown?'mixed':String(checked));
      button.setAttribute('aria-busy',String(saving));
      button.setAttribute('aria-label',current.name+(unknown?'のフォロー状態を再取得してください':checked?'のフォローを解除':'をフォロー'));
      button.title=unknown?'一覧を更新してフォロー状態を確認してください':saving?'保存中…':checked?'フォロー中':'フォロー';
    };
    update(); if(!followButtons.has(person.id)) followButtons.set(person.id,new Set());followButtons.get(person.id).add({button,update});
    button.addEventListener('click',async()=>{
      const current=state.personas.find(p=>p.id===person.id)||person;
      if(followingBusy.has(person.id)||current.cachedDisplayOnly||unconfirmedFollows.has(person.id))return;
      const session=workspaceSessionVersion;
      const previous=current.followerCount;
      const following=!(previous>0);
      followChanges.set(person.id,++followVersion); followingBusy.add(person.id); refreshFollowButtons(person.id);
      let saved=false;
      try { const result=await workspaceAPI('/v1/personas/'+encodeURIComponent(person.id)+'/follow','PUT',{following});if(session!==workspaceSessionVersion)return;if(typeof result.following!=='boolean')throw Error('フォロー状態を確認できませんでした。');person.followerCount=result.following ? 1 : 0;const latest=state.personas.find(p=>p.id===person.id);if(latest)latest.followerCount=person.followerCount;unconfirmedFollows.delete(person.id);saved=true;onSaved?.();el('home-following').textContent=personas.filter(p=>p.followerCount>0).length;el('follow-list-status').textContent=person.name+'を'+(result.following ? 'フォローしました。' : 'フォロー解除しました。');el('shared-feed-status').textContent=el('follow-list-status').textContent;if(statusOutput)statusOutput.textContent=el('follow-list-status').textContent; }
      catch(error){if(session!==workspaceSessionVersion)return;if(!saved)unconfirmedFollows.add(person.id);el('follow-list-status').textContent=(saved?'変更は保存済みですが表示を更新できませんでした。一覧を更新してください。':'変更結果を確認できませんでした。一覧を更新して状態を確認してください。')+error.message;el('shared-feed-status').textContent=el('follow-list-status').textContent;if(statusOutput)statusOutput.textContent=el('follow-list-status').textContent;}
      finally{if(session===workspaceSessionVersion){followChanges.set(person.id,++followVersion);followingBusy.delete(person.id);refreshFollowButtons(person.id);if(profilePost?.personaId===person.id)el('reader-profile-follow').textContent=unconfirmedFollows.has(person.id)?'フォロー状態は未確認です。一覧を更新してください。':(person.followerCount>0?'フォロー中':'未フォロー')+' · 解除すると自動生成が休止します。';}}
    });return button;
  }
  function acceptPersonas(items, version) {
    for(const item of items){const receivedFollow=item.followerCount,cached=item.cachedDisplayOnly;const previous=state.personas.find(p=>p.id===item.id);if(previous?.revision>item.revision)Object.assign(item,previous);if(previous&&(followingBusy.has(item.id)||(followChanges.get(item.id)||0)>version))item.followerCount=previous.followerCount;else if(!cached && typeof receivedFollow==='number'){item.followerCount=receivedFollow;item.cachedDisplayOnly=false;unconfirmedFollows.delete(item.id);}}
    state.personas=items;personas=items;for(const id of followButtons.keys())refreshFollowButtons(id);
  }
  function refreshFollowButtons(id){for(const entry of followButtons.get(id)||[]){if(entry.button.isConnected===false){followButtons.get(id).delete(entry);continue;}entry.update();}}
  function renderFollowList(){if(globalThis.window?.SecondBrainViews){globalThis.window?.SecondBrainViews.people(el('home-profile-people'),{items:personas.filter(p=>!el('follow-list-only').checked||p.followerCount>0),follow:true,api:{name:p=>p.name,attachIcon:typeof attachPersonaIcon==='function'?attachPersonaIcon:null,profile:p=>{el('home-profile-dialog').close();openReaderProfile({personaId:p.id,personaName:p.name});},follow:p=>followButton(p)}});return;}(globalThis.window?.SecondBrainViews?.clear(el('home-profile-people')), el('home-profile-people').replaceChildren());for(const person of personas.filter(p=>!el('follow-list-only').checked || p.followerCount>0)){const row=node('div',null,'follow-list-row');const author=node('button',person.name,'author-profile-link');author.type='button';author.addEventListener('click',()=>{el('home-profile-dialog').close();openReaderProfile({id:person.id,personaId:person.id,personaName:person.name});});row.append(avatar({id:person.id,personaId:person.id,personaName:person.name}),author,followButton(person));el('home-profile-people').append(row);}}
  el('home-follow-list').addEventListener('click',async()=>{el('home-profile-dialog').showModal();el('follow-list-status').textContent='フォロー状態を取得しています。';try{const version=followVersion;const data=await workspaceAPI('/v1/personas?assets=1');acceptPersonas(data.items,version);setPersonas();renderFollowList();el('follow-list-status').textContent='取得しました。';}catch(error){el('follow-list-status').textContent='取得できませんでした。'+error.message;}});
  el('follow-list-only').addEventListener('change',renderFollowList);
  let profilePost = null;
  function openReaderProfile(p) {
    if (window.SecondBrainNavigation) {
      window.SecondBrainNavigation.profile(p.role === 'human' ? 'you' : p.personaId); return;
    }
    renderReaderProfile(p);
  }
  function renderReaderProfile(p) {
    if(el('home-profile-dialog').open)el('home-profile-dialog').close();
    window.SecondBrainDetailView?.profileChanged?.(p);
    profilePost=p; const human=p.role==='human'; const person=personas.find(v=>v.id===p.personaId);
    el('reader-profile').hidden=false; el('panel-workspace').classList?.add('reading-profile');
    el('reader-profile-name').textContent=name(p); el('reader-profile-handle').textContent=handle(p);
    (globalThis.window?.SecondBrainViews?.clear(el('reader-profile-avatar')), el('reader-profile-avatar').replaceChildren(avatar(p)));
    const cover = el('reader-profile-cover');
    if (cover) { const src = human ? '' : window.SecondBrainPersonaHeaders?.url(person?.headerTemplateId); cover.style.backgroundImage = src ? 'url("'+src+'")' : ''; }
    el('reader-profile-title').textContent=human ? '' : person?.displayTitle || 'AIペルソナ';
    el('reader-profile-bio').textContent=human ? '' : person?.introduction || 'このAIの紹介はまだ登録されていません。';
    el('reader-profile-follow').textContent=human ? 'フォロー中 '+personas.filter(v=>v.followerCount>0).length+'人'+(unconfirmedFollows.size?'（未確認あり）':'') : (person?.cachedDisplayOnly || unconfirmedFollows.has(person?.id)) ? 'フォロー状態は未確認です。一覧を更新してください。' : (person?.followerCount>0 ? 'フォロー中' : '未フォロー')+' · 解除すると自動生成が休止します。';
    if(el('reader-profile-message'))el('reader-profile-message').hidden=human || !person;
    el('reader-self-profile-actions').hidden=!human;
    (globalThis.window?.SecondBrainViews?.clear(el('reader-profile-follow-control')), el('reader-profile-follow-control').replaceChildren());if(!human&&person)el('reader-profile-follow-control').append(followButton(person));
    renderProfilePosts(); document.title=name(p)+' · SecondBrain';
  }
  function renderProfilePosts() {
    if (!profilePost) return;
    renderRows(el('reader-profile-posts'),currentPage.filter(p=>(profilePost.role==='human' ? p.role==='human' : p.role!=='human' && p.personaId===profilePost.personaId) && (!window.SecondBrainDetailView?.profileQuery?.() || (p.body||'').toLocaleLowerCase('ja').includes(window.SecondBrainDetailView.profileQuery().toLocaleLowerCase('ja')))),true);
    el('reader-profile-more').hidden=feedComplete;
  }
  function closeReaderProfile() {profilePost=null;el('reader-profile').hidden=true;el('panel-workspace').classList?.remove('reading-profile');}
  const interactionKey = 'secondbrain.web.postInteractions.v1'+profileStorageSuffix;
  let interactions = {};
  try { interactions = JSON.parse(localStorage.getItem(interactionKey) || '{}'); if (!interactions || Array.isArray(interactions) || typeof interactions !== 'object') interactions = {}; } catch {}
  function interaction(p) { const key=(p.threadId ? 'shared:' : 'automatic:')+p.id; return interactions[key] || (interactions[key]={liked:false,bookmarked:false,views:0,lastViewed:0}); }
  function saveInteractions() { try { localStorage.setItem(interactionKey,JSON.stringify(interactions)); return true; } catch { el('shared-feed-status').textContent='このブラウザに保存できませんでした。空き容量やブラウザ設定を確認してください。'; return false; } }
  const viewJobs = new WeakMap();
  const viewObserver = typeof IntersectionObserver === 'function' ? new IntersectionObserver(entries => {
    for (const entry of entries) {
      const job=viewJobs.get(entry.target); if (!job) continue;
      clearTimeout(job.timer);
      if (entry.isIntersecting && entry.intersectionRatio >= .5) job.timer=setTimeout(()=>{
        if (!entry.target.isConnected || document.visibilityState !== 'visible') return;
        const v=interaction(job.post), now=Date.now(); if (now-(v.lastViewed||0)<30000) return;
        const previous={...v}; v.views=(Number(v.views)||0)+1; v.lastViewed=now;
        if (!saveInteractions()) Object.assign(v,previous); job.update();
      },700);
    }
  },{threshold:[0,.5]}) : null;
  const mediaJobs = new WeakMap();
  const mediaObserver = typeof IntersectionObserver === 'function' ? new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) { mediaObserver.unobserve(entry.target); mediaJobs.get(entry.target)?.(); }
  }, {rootMargin:'160px'}) : null;
  let imageRunning = 0; const imageQueue = [];
  function drainImages() { while (imageRunning < 3 && imageQueue.length) { imageRunning++; imageQueue.shift()().finally(() => { imageRunning--; drainImages(); }); } }
  function media(p, container) {
    const sources = p.sources || [];
    const articleOnly = p.imageState === 'source_only' || sources.some(s => s.imageURL || /^(news-|feed-|web-|weekly-)/.test(s.id || ''));
    if (articleOnly) {
      const grid = node('div',null,'stream-media'); grid.dataset.count = 1;
      const seen = new Set();
      for (const source of sources) {
        let url;
        try {
          url = new URL(source.imageURL);
          if (url.protocol !== 'https:' || url.username || url.password || (url.port && url.port !== '443') || !url.hostname.includes('.') || /^[0-9.]+$/.test(url.hostname) || /\.(local|localhost|internal|test|invalid)$/.test(url.hostname) || seen.has(url.href)) continue;
        } catch { continue; }
        if (seen.size >= 4) break;
        seen.add(url.href);
        const link = node('a',null,'media-slot'); link.href = source.url || url.href; link.target = '_blank'; link.rel = 'noopener noreferrer';
        // 元記事URLもHTTPS以外はリンクに使わない。
        try { const target = new URL(link.href); if (target.protocol !== 'https:' || target.username || target.password) link.href = url.href; } catch { link.href = url.href; }
        const img = node('img'); img.alt = '記事の画像（参照）'; img.loading = 'lazy'; img.referrerPolicy = 'no-referrer';
        img.onerror = () => { link.remove(); grid.dataset.count = grid.children.length; if (!grid.children.length) grid.remove(); };
        link.append(img); grid.append(link); img.src = url.href;
      }
      if (seen.size) { grid.dataset.count = seen.size; container.append(grid); }
      return;
    }
    if (!p.images?.length) return;
    const grid = node('div',null,'stream-media'); grid.dataset.count = Math.min(p.images.length,4); container.append(grid);
    for (const m of p.images.slice(0,4)) {
      if (!Number.isInteger(m.index) || m.index < 0 || m.index > 3 || !/^[a-f0-9]{64}$/.test(m.sha256)) continue;
      const slot = node('button','画像を読み込み中','media-slot'); slot.type = 'button'; slot.disabled = true; grid.append(slot);
      const load = async () => {
        if (!slot.isConnected) return;
        try {
          const data = await (window.SecondBrainPersonaCache?.image ? window.SecondBrainPersonaCache.image(p.id + ':' + m.index, m.sha256, () => workspaceAPI('/v1/post-images/' + encodeURIComponent(p.id) + '/' + m.index)) : workspaceAPI('/v1/post-images/' + encodeURIComponent(p.id) + '/' + m.index));
          if (!slot.isConnected) return;
          if (typeof data.jpeg !== 'string' || data.jpeg.length > 8000000 || !/^[A-Za-z0-9+/=]+$/.test(data.jpeg) || data.sha256 !== m.sha256) throw Error('画像を確認できません');
          const bytes = Uint8Array.from(atob(data.jpeg), c => c.charCodeAt(0));
          const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)), b => b.toString(16).padStart(2,'0')).join('');
          if (digest !== m.sha256) throw Error('画像を確認できません');
          const img = node('img'); img.src = 'data:image/jpeg;base64,' + data.jpeg; img.alt = name(p) + 'の投稿画像'; img.loading = 'lazy';
          slot.replaceChildren(img); slot.disabled = false; slot.onclick = () => { if (typeof openPost === 'function') openPost(p); };
        } catch { slot.textContent = '画像を再取得'; slot.disabled = false; slot.onclick = () => { slot.disabled = true; imageQueue.push(load); drainImages(); }; }
      };
      const enqueue = () => { imageQueue.push(load); drainImages(); };
      if (mediaObserver) { mediaJobs.set(slot,enqueue); mediaObserver.observe(slot); } else enqueue();
    }
  }
  function renderRows(container, rows, canOpen, append = false) {
    if (globalThis.window?.SecondBrainViews) {
      globalThis.window?.SecondBrainViews.rows(container,rows,canOpen,append,{name,handle,date,interaction,saveInteractions,person:p=>personas.find(a=>a.id===p.personaId),profile:openReaderProfile,attachIcon:typeof attachPersonaIcon==='function'?attachPersonaIcon:null,humanIcon:window.SecondBrainUserProfiles?.current?.iconJPEG,media,
        follow:(person,status)=>followButton(person,status),openPost:p=>{if(typeof openPost==='function')openPost(p);},reply:p=>p.threadId?openThread(p.threadId).catch(error=>{el('shared-status').textContent=error.message;}):discussPost(p),
        observe:(row,p,update)=>{if(!viewObserver||!canOpen)return;const job={post:p,update,timer:null};viewJobs.set(row,job);viewObserver.observe(row);return()=>{clearTimeout(job.timer);viewObserver.unobserve?.(row);};}
      });return;
    }
    if (!append && mediaObserver && container === el('shared-posts')) mediaObserver.disconnect();
    if (!append && viewObserver && container === el('shared-posts')) viewObserver.disconnect();
    if (!append) container.replaceChildren();
    if (!rows.length) container.append(node('p','該当する投稿はありません。','stream-empty'));
    for (const p of rows) {
      const row = node('article',null,'stream-post'); row.dataset.role = p.role || 'ai'; row.dataset.postKey=(p.threadId ? 'shared:' : 'automatic:')+p.id;
      row.append(avatar(p));
      const content = node('div',null,'stream-content'); row.append(content);
      const heading = node('div',null,'stream-author'); const author=node('button',name(p),'author-profile-link'); author.type='button'; author.addEventListener('click',()=>openReaderProfile(p)); heading.append(author,node('span',handle(p),'stream-handle'),node('span',date(p.createdAt),'stream-date')); content.append(heading);
      if (p.parentId && p.parentPreview) {
        const origin=node('div',null,'help'); origin.setAttribute('aria-label','返信元');
        origin.append(node('strong',p.parentPreview.personaName+'への解説返信'),node('p','元投稿の抜粋：'+p.parentPreview.body)); content.append(origin);
      }
      const chars = Array.from(p.body || ''); const text = node('p',chars.slice(0,140).join('') + (chars.length > 140 ? '…' : ''),'stream-body'); content.append(text);
      if (chars.length > 140) { const more = node('button','続きを読む','stream-expand'); more.type = 'button'; more.setAttribute('aria-expanded','false'); more.addEventListener('click',() => { const expanded = more.textContent === '閉じる'; text.textContent = expanded ? chars.slice(0,140).join('') + '…' : p.body; more.textContent = expanded ? '続きを読む' : '閉じる'; more.setAttribute('aria-expanded',String(!expanded)); }); content.append(more); }
      if (p.quotedPostId) {
        const quote=node('blockquote',null,'quoted-post'); quote.setAttribute('aria-label','引用元の投稿');
        if(p.quotedPost?.id===p.quotedPostId){
          const source=p.quotedPost, chars=Array.from(source.body||'');
          quote.append(node('strong',(source.personaName||'投稿者不明')+'の投稿を引用'),node('p',chars.slice(0,200).join('')+(chars.length>200?'…':'')));
          const open=node('button','引用元の全文・出典を開く'); open.type='button'; open.addEventListener('click',()=>{if(typeof openPost==='function')openPost(source);});
          quote.append(open,node('small','引用時点の内容'));
        }else quote.append(node('p','引用元の内容が記録されていません。'));
        content.append(quote);
      }
      media(p,content);
      const feedback = node('p',null,'post-action-result'); feedback.setAttribute('role','status');
      const notify = value => { feedback.textContent = value; };
      const actions = node('div',null,'stream-actions');
      const actionText = (button,kind,label) => {
        button.dataset.action=kind;
        const icon=node('span',null,'action-icon'); icon.setAttribute('aria-hidden','true');
        button.replaceChildren(icon,node('span',label,'action-label'));
      };
      const action = (kind,label,fn,shortLabel) => { const b = node('button'); b.type = 'button'; b.title = label; b.setAttribute('aria-label',label); actionText(b,kind,shortLabel); b.addEventListener('click',fn); actions.append(b); return b; };
      if (canOpen && p.threadId) action('reply','会話・返信を開く',() => openThread(p.threadId).catch(error => {el('shared-status').textContent=error.message;}),'返信');
      else if (canOpen) action('reply','このAIに詳しく聞く',() => discussPost(p),'AIに聞く');
      action('copy','本文をコピー',() => { navigator.clipboard.writeText(p.body).then(()=>{notify('本文をコピーしました。');}).catch(()=>{notify('コピーできませんでした。本文を選択してコピーできます。');}); },'コピー');
      if (p.sources?.length && typeof openPost === 'function') action('source','参照資料を見る',() => openPost(p),'参照元');
      const person=personas.find(a=>a.id===p.personaId);if(canOpen&&person&&p.role!=='human')actions.append(followButton(person,feedback));
      const v=interaction(p);
      const toggle=(key,button,symbol,label)=>{
        const old=v[key]; v[key]=!old; if (!saveInteractions()) v[key]=old;
        actionText(button,key==='liked'?'like':'bookmark',key==='liked'?'いいね':'保存');
        button.setAttribute('aria-pressed',String(!!v[key]));
        button.setAttribute('aria-label',label+(v[key] ? 'を解除' : 'に追加')+'（このブラウザ）');
      };
      const like=action('like','いいね（このブラウザ）',()=>toggle('liked',like,'♥','いいね'),'いいね');
      like.setAttribute('aria-pressed',String(!!v.liked));
      const bookmark=action('bookmark','ブックマーク（このブラウザ）',()=>toggle('bookmarked',bookmark,'▣','ブックマーク'),'保存');
      bookmark.setAttribute('aria-pressed',String(!!v.bookmarked));
      const eye=action('views','このブラウザでの閲覧数 '+(v.views||0)+'回',()=>{notify('このブラウザでの閲覧：'+(v.views||0)+'回。投稿が半分以上、0.7秒表示されると記録します。同じ投稿は30秒間重複計測しません。');},String(v.views||0));
      const update=()=>{actionText(eye,'views',String(v.views||0));eye.setAttribute('aria-label','このブラウザでの閲覧数 '+(v.views||0)+'回');};
      content.append(actions,feedback); container.append(row);
      if (viewObserver && canOpen) {viewJobs.set(row,{post:p,update,timer:null});viewObserver.observe(row);}

    }
  }
  let currentPage = [], buffers = [[],[]], cursors = [null,null], ended = [false,false], selectedTag = '';
  function applyFilters(append = false, added = []) {
    // 人物情報だけが先に届いても、投稿の未取得・取得失敗を空件数へ置き換えない。
    if (!feedLoaded && !currentPage.length) {
      (globalThis.window?.SecondBrainViews?.clear(el('shared-posts')), el('shared-posts').replaceChildren());
      if (!feedFailed) el('shared-feed-status').textContent = '投稿を取得しています。';
      return;
    }
    const q = el('home-search').value.trim().toLocaleLowerCase('ja'); const day = el('home-date').value;
    el('shared-more').hidden=feedComplete || (!!feedObserver && !q && !day && !selectedTag && !feedFailed);
    const rows = currentPage.filter(p => (!q || (name(p)+' '+handle(p)+' '+p.body).toLocaleLowerCase('ja').includes(q)) && (!day || new Date(p.createdAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}) === day) && (!selectedTag || tagsOf(p).includes(selectedTag)));
    if (append && !q && !day && !selectedTag) renderRows(el('shared-posts'),added,true,true);
    else renderRows(el('shared-posts'),rows,true);
    if (!feedFailed) el('shared-feed-status').textContent = rows.length + '件表示 / 読み込み済み' + currentPage.length + '件' + (selectedTag ? ' · ' + selectedTag : '');
  }
  function discovery() {
    const counts = new Map(); for (const p of currentPage) for (const t of tagsOf(p)) counts.set(t,(counts.get(t)||0)+1);
    (globalThis.window?.SecondBrainViews?.clear(el('home-tags')), el('home-tags').replaceChildren());
    if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.chips(el('home-tags'),[...counts].sort((a,b)=>b[1]-a[1]).slice(0,8).map(([tag,count])=>({key:tag,label:tag+'  ·  '+count+'件',run:()=>{selectedTag=tag;applyFilters();}})),'読み込み済みの投稿にはタグがありません。');
    for (const [tag,count] of (globalThis.window?.SecondBrainViews?[]:[...counts].sort((a,b)=>b[1]-a[1]).slice(0,8))) { const b=node('button',tag+'  ·  '+count+'件','topic-chip'); b.type='button'; b.addEventListener('click',()=>{selectedTag=tag;applyFilters();}); el('home-tags').append(b); }
    if (!globalThis.window?.SecondBrainViews && !counts.size) el('home-tags').append(node('p','読み込み済みの投稿にはタグがありません。','help'));
    (globalThis.window?.SecondBrainViews?.clear(el('home-people')), el('home-people').replaceChildren());
    if(globalThis.window?.SecondBrainViews)globalThis.window?.SecondBrainViews.people(el('home-people'),{items:personas.filter(p=>currentPage.some(r=>r.personaId===p.id)).slice(0,5),api:{name:p=>p.name,attachIcon:typeof attachPersonaIcon==='function'?attachPersonaIcon:null,profile:p=>openReaderProfile({personaId:p.id,personaName:p.name})}});
    for (const person of (globalThis.window?.SecondBrainViews?[]:personas.filter(p=>currentPage.some(r=>r.personaId===p.id)).slice(0,5))) {
      const item=node('div',null,'discovery-person'); const author=node('button',person.name,'author-profile-link'); author.type='button'; author.addEventListener('click',()=>openReaderProfile({personaId:person.id,personaName:person.name})); item.append(avatar({personaId:person.id,personaName:person.name}),author); el('home-people').append(item);
    }
    el('home-following').textContent=personas.filter(p=>p.followerCount>0).length;
    renderGenreDiscovery();
  }
  let selectedPersonaGenre = '';
  function genreTags(person) { return typeof personaGenres === 'function' ? personaGenres(person) : ['日常・会話']; }
  function renderGenreDiscovery() {
    const genres=[...new Set(personas.flatMap(genreTags))].sort((a,b)=>a.localeCompare(b,'ja'));
    (globalThis.window?.SecondBrainViews?.clear(el('home-genres')), el('home-genres').replaceChildren());
    if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.chips(el('home-genres'),genres.map(genre=>({key:genre,label:'#'+genre,pressed:String(selectedPersonaGenre===genre),run:()=>{selectedPersonaGenre=selectedPersonaGenre===genre?'':genre;renderGenreDiscovery();}})));
    for (const genre of (globalThis.window?.SecondBrainViews?[]:genres)) {
      const button=node('button','#'+genre,'topic-chip');button.type='button';
      button.setAttribute('aria-pressed',String(selectedPersonaGenre===genre));
      button.addEventListener('click',()=>{selectedPersonaGenre=selectedPersonaGenre===genre ? '' : genre;renderGenreDiscovery();});
      el('home-genres').append(button);
    }
    (globalThis.window?.SecondBrainViews?.clear(el('home-genre-people')), el('home-genre-people').replaceChildren());
    if (!selectedPersonaGenre) return;
    const matches=personas.filter(p=>genreTags(p).includes(selectedPersonaGenre));
    if(globalThis.window?.SecondBrainViews){globalThis.window?.SecondBrainViews.people(el('home-genre-people'),{items:matches,label:selectedPersonaGenre+' · '+matches.length+'人',api:{name:p=>p.name,attachIcon:typeof attachPersonaIcon==='function'?attachPersonaIcon:null,profile:p=>openReaderProfile({personaId:p.id,personaName:p.name})}});return;}
    el('home-genre-people').append(node('p',selectedPersonaGenre+' · '+matches.length+'人','help'));
    for (const person of matches) {
      const row=node('div',null,'discovery-person');
      const author=node('button',person.name,'author-profile-link');author.type='button';
      author.addEventListener('click',()=>openReaderProfile({personaId:person.id,personaName:person.name}));
      row.append(avatar({personaId:person.id,personaName:person.name}),author);el('home-genre-people').append(row);
    }
  }
  async function loadFeed(append = false) {
    if (feedBusy) return; feedBusy=true; feedFailed=false; retryFeedAppend=append;
    const session=workspaceSessionVersion;
    el('feed-load-status').textContent='読み込み中…';
    el('shared-more').hidden=true;
    el('shared-feed-status').textContent='投稿を取得しています。'; el('shared-more').disabled=true;
    const nextBuffers=append ? buffers.map(a=>[...a]) : [[],[]];
    const nextCursors=append ? [...cursors] : [null,null], nextEnded=append ? [...ended] : [false,false];
    const page=[]; let requests=0;
    try {
      while (page.length < 30) {
        await Promise.all([0,1].map(async i => {
          if (nextBuffers[i].length || nextEnded[i]) return;
          if (++requests > 8) throw Error('読み込みの上限に達しました。時間を置いて再試行してください。');
          const path=i===0 ? '/v1/workspace/posts' : '/v1/posts'; const key=i===0 ? 'before' : 'cursor';
          const data=await workspaceAPI(path+(nextCursors[i] ? '?'+key+'='+encodeURIComponent(nextCursors[i]) : ''));
          nextBuffers[i]=data.items; nextCursors[i]=data[key]; nextEnded[i]=i===0 ? !data.hasMore : !data.cursor;
        }));
        if(session!==workspaceSessionVersion)return;
        if (!nextBuffers[0].length && !nextBuffers[1].length) break;
        const i=!nextBuffers[0].length ? 1 : !nextBuffers[1].length ? 0 : nextBuffers[0][0].createdAt >= nextBuffers[1][0].createdAt ? 0 : 1;
        page.push(nextBuffers[i].shift());
      }
      buffers=nextBuffers; cursors=nextCursors; ended=nextEnded; currentPage=append ? [...currentPage,...page] : page; feedLoaded=true;
      applyFilters(append,page); discovery(); feedComplete=ended.every((v,i)=>v&&!buffers[i].length);
      el('shared-more').hidden=feedComplete || !!feedObserver;
      el('feed-load-status').textContent=feedComplete ? 'すべての投稿を読み込みました。' : '下へスクロールすると続きを読み込みます。';
      renderProfilePosts();
      feedObserver?.unobserve(el('feed-sentinel')); feedObserver?.observe(el('feed-sentinel'));
    } catch (error) { if(session!==workspaceSessionVersion)return;feedFailed=true; el('shared-more').hidden=false; el('shared-more').textContent='再試行'; el('feed-load-status').textContent='読み込めませんでした。再試行してください。'; el('shared-feed-status').textContent='取得できませんでした。現在の投稿を残しています。'+error.message; }
    finally { if(session===workspaceSessionVersion){feedBusy=false; el('shared-more').disabled=false;} }
  }
  const feedObserver = typeof IntersectionObserver === 'function' ? new IntersectionObserver(entries => {
    if (entries.some(entry=>entry.isIntersecting) && active() && !profilePost && !feedBusy && !feedFailed && !feedComplete && currentPage.length && !el('home-search').value.trim() && !el('home-date').value && !selectedTag) loadFeed(true);
  }, {rootMargin:'300px'}) : null;
  feedObserver?.observe(el('feed-sentinel'));
  function merge(a,b) { return [...new Map([...a,...b].map(p=>[p.id,p])).values()]; }
  async function openThread(id, append = false, reveal = true) {
    stop(); const version = requestVersion;
    const data = await workspaceAPI('/v1/workspace/threads/' + encodeURIComponent(id) + (append && older ? '?before=' + encodeURIComponent(older) : ''));
    if (version !== requestVersion || !active()) return;
    if(reveal) {const dialog=el('compose-dialog');if(dialog){if(!dialog.open)dialog.showModal?.();}else el('shared-compose-title').closest?.('details')?.setAttribute('open','');}
    thread = {...data, id}; older = data.before;
    threadPosts = append ? merge(data.items, threadPosts) : data.items;
    renderRows(el('shared-thread'), threadPosts, false);
    el('shared-thread-more').hidden = !data.hasMore;
    el('shared-compose-title').textContent = data.personaId ? (personas.find(p=>p.id === data.personaId)?.name || 'AI') + 'との会話' : '投稿への返信';
    el('shared-persona').value = data.personaId || ''; el('shared-persona').disabled = true;
    const job = data.job;
    el('shared-status').textContent = job ? statuses[job.state] || '状態を確認しています。' : 'この会話に続けて投稿できます。';
    if (job?.state === 'failed' && job.error === 'busy_or_expired') el('shared-status').textContent = '他のAI生成が実行中だったため返信を開始できませんでした。投稿は保存済みです。少し待ってから新しいメッセージを送れます。';
    if (job?.error === 'daily_limit') el('shared-status').textContent = '今日の手動会話は200試行の上限に達しました。元の投稿は保存済みです。翌日以降に新しいメッセージを送れます。';
    if (job?.error === 'budget_stopped') el('shared-status').textContent = '月額予算の制限により返信を停止しました。元の投稿は保存済みです。「費用・使用量」で状態を確認してください。';
    count();
    if (data.pending && ['queued','running'].includes(job?.state) && pollCount < 40) {
      pollCount++;
      timer = setTimeout(() => { if (active()) openThread(id,false,false).then(()=>loadFeed()).catch(error=>{el('shared-status').textContent = error.message + '「最新に更新」で確認できます。';}); }, 3000);
    } else if (data.pending && pollCount >= 40) el('shared-status').textContent += ' 自動確認を終了しました。「最新に更新」で再確認できます。';
  }
  function discussPost(p) {
    if(busy)return false;
    if(p.threadId){openThread(p.threadId).catch(error=>{el('shared-status').textContent=error.message;});return true;}
    const draft='「'+Array.from(p.body||'').slice(0,90).join('')+'」について詳しく教えて。';
    if(el('shared-body').value.trim() && (el('shared-body').value!==draft || el('shared-persona').value!==(p.personaId||'')) && !confirm('入力中の投稿があります。この投稿について聞く内容に置き換えますか？'))return false;
    newPost();el('shared-persona').value=p.personaId||'';el('shared-body').value=draft;showComposer();count();return true;
  }
  function newPost() {
    stop(); thread = null; threadPosts = []; older = null; pollCount = 0;
    (globalThis.window?.SecondBrainViews?.clear(el('shared-thread')), el('shared-thread').replaceChildren()); el('shared-thread-more').hidden = true;
    el('shared-compose-title').textContent = '新しい投稿'; el('shared-persona').disabled = false;
    el('shared-status').textContent = ''; count();
  }
  async function submit(event, recovered = null) {
    event.preventDefault(); if (busy || (!recovered && el('shared-send').disabled)) return;
    const session=workspaceSessionVersion;
    const value = recovered?.value || {body: el('shared-body').value.trim(), personaId: el('shared-persona').value || null, parentId: thread?.lastId || null};
    let pending = recovered;
    try { pending = recovered || JSON.parse(sessionStorage.getItem(pendingStorageKey) || 'null'); } catch { pending = null; }
    if (!pending || typeof pending.id!=='string' || !pending.id || !pending.value || JSON.stringify(pending.value) !== JSON.stringify(value)) pending = {id:crypto.randomUUID(), value};
    try { sessionStorage.setItem(pendingStorageKey, JSON.stringify(pending)); }
    catch { el('shared-status').textContent='再送用の投稿IDをこのブラウザに保存できないため、送信していません。入力は残しています。ブラウザの保存設定・空き容量を確認してください。';return; }
    el('shared-retry').hidden = true;
    busy = true; stop(); count(); el('shared-new').disabled = true;
    let saved = false;
    let cleanupFailed = false;
    try {
      const result = await workspaceAPI('/v1/workspace/posts', 'POST', {id:pending.id,...value});
      if(session!==workspaceSessionVersion)return;
      if(!result?.post || typeof result.post.threadId!=='string')throw Error('投稿結果を確認できませんでした。');
      saved = true;try { sessionStorage.removeItem(pendingStorageKey); } catch { cleanupFailed = true; }
      if (el('shared-body').value.trim() === value.body) el('shared-body').value = ''; pollCount = 0;
      el('shared-status').textContent = cleanupFailed ? '投稿は保存済みです。再送情報の片付けに失敗したため、再送せず一覧で確認してください。' : '投稿を保存しました。';
      await loadFeed();if(session!==workspaceSessionVersion)return;await openThread(result.post.threadId);
      if(session===workspaceSessionVersion && cleanupFailed)el('shared-status').textContent='投稿は保存済みです。再送情報の片付けに失敗したため、再送せず一覧で確認してください。';
    } catch (error) {
      if(session!==workspaceSessionVersion)return;
      el('shared-status').textContent = saved ? '投稿は保存済みですが表示を更新できませんでした。「最新に更新」で確認できます。' : error.message + ' 入力は残しています。同じ内容の再送は同じ投稿IDを使います。';
    } finally { if(session===workspaceSessionVersion){busy = false; el('shared-new').disabled = false; el('shared-retry').hidden = saved || !readPendingPost(); count();} }
  }
  let refreshRequest = null;
  function refresh() {
    if (refreshRequest) return refreshRequest;
    const session=workspaceSessionVersion;
    const pending = (async () => {
      try {
        if(window.SecondBrainUserProfiles && !await window.SecondBrainUserProfiles.load()){count();return;}
      } catch (error) {
        if(session!==workspaceSessionVersion)return;
        feedFailed=true;
        el('shared-feed-status').textContent='プロフィールを取得できないため、投稿を取得していません。'+(error.message || '通信状態を確認してください。');
        el('feed-load-status').textContent='「最新に更新」で再試行してください。';
        // プロフィールの確認を飛ばす、投稿だけの追加取得は開始しない。
        el('shared-more').hidden=true;
        throw error;
      }
      if(session!==workspaceSessionVersion)return;
      pollCount = 0; setPersonas(); await loadFeed(); if (session===workspaceSessionVersion && thread) await openThread(thread.id);
    })().finally(() => { if(refreshRequest===pending)refreshRequest = null; });
    refreshRequest=pending;
    return refreshRequest;
  }
  function showComposer() { window.SecondBrainNavigation?.panel('workspace'); closeReaderProfile(); const dialog=el('compose-dialog'); if(dialog) {if(!dialog.open)dialog.showModal?.();} else el('shared-compose-title').closest?.('details')?.setAttribute('open',''); el('shared-body').focus?.({preventScroll:true}); }
  el('compose-close')?.addEventListener('click',()=>{if(!busy){el('compose-dialog')?.close?.();stop();}});
  el('compose-dialog')?.addEventListener('cancel',event=>{if(busy)event.preventDefault();else stop();});
  el('compose-dialog')?.addEventListener('close',()=>{if(!busy)stop();});
  el('home-compose')?.addEventListener('click',()=>{ if (!busy) { newPost(); showComposer(); } });
  el('home-top').addEventListener('click',()=>{window.SecondBrainNavigation?.panel('workspace');closeReaderProfile();el('home-search').value='';el('home-date').value='';selectedTag='';applyFilters();window.scrollTo?.({top:0,behavior:'smooth'});});
  el('home-search').addEventListener('input',()=>applyFilters()); el('home-date').addEventListener('change',()=>applyFilters());
  el('home-reset').addEventListener('click',()=>{el('home-search').value='';el('home-date').value='';selectedTag='';applyFilters();});
  el('home-profile').addEventListener('click',()=>openReaderProfile({role:'human',id:'you'}));
  for (const id of ['self-profile-avatar','self-profile-name']) el(id).addEventListener('click',()=>openReaderProfile({role:'human',id:'you'}));
  el('reader-profile-back').addEventListener('click',()=>{if(window.SecondBrainNavigation) window.SecondBrainNavigation.back();else closeReaderProfile();});
  el('reader-profile-more').addEventListener('click',async()=>{el('reader-profile-more').disabled=true;el('reader-profile-status').textContent='過去の投稿を取得しています。';await loadFeed(true);el('reader-profile-status').textContent=el('shared-feed-status').textContent;el('reader-profile-more').disabled=false;});
  el('reader-profile-message')?.addEventListener('click',()=>{const id=profilePost?.personaId;window.SecondBrainNavigation?.panel('workspace');closeReaderProfile();if(!busy){newPost();el('shared-persona').value=id||'';showComposer();count();}});
  el('home-profile-close').addEventListener('click',()=>el('home-profile-dialog').close());
  el('shared-form').addEventListener('submit', submit);
  el('shared-retry').addEventListener('click', event => {
    let recovered; try { recovered = JSON.parse(sessionStorage.getItem(pendingStorageKey)); } catch {}
    if (recovered?.id && recovered?.value) submit(event, recovered);
  });
  el('shared-body').addEventListener('input', count); el('shared-persona').addEventListener('change', count);
  el('shared-new').addEventListener('click', () => { if (!busy) newPost(); });
  el('shared-refresh').addEventListener('click', () => refresh().catch(error => {el('shared-status').textContent = error.message;}));
  el('shared-more').addEventListener('click', () => loadFeed(feedFailed ? retryFeedAppend : currentPage.length > 0));
  el('shared-thread-more').addEventListener('click', () => {if(thread) openThread(thread.id,true).catch(error=>{el('shared-status').textContent=error.message;});});
  try { const pending = JSON.parse(sessionStorage.getItem(pendingStorageKey) || 'null'); if (pending?.value) el('shared-body').value = pending.value.body; } catch {}
  el('shared-retry').hidden = !readPendingPost();
  let routeVersion=0;
  window.SecondBrainWorkspace = {stop,
    discussPost, filterProfilePosts:renderProfilePosts,
    syncPersonas:()=>{setPersonas();if(active()){applyFilters();discovery();if(profilePost)renderReaderProfile(profilePost);}}, compose:()=>{if(!busy){newPost();showComposer();}},
    resetComposer:()=>{workspaceSessionVersion++;routeVersion++;stop();busy=false;feedBusy=false;feedFailed=false;feedComplete=false;feedLoaded=false;refreshRequest=null;posts=[];currentPage=[];buffers=[[],[]];cursors=[null,null];ended=[false,false];threadPosts=[];older=null;before=null;closeReaderProfile();followingBusy.clear();unconfirmedFollows.clear();followChanges.clear();followButtons.clear();thread=null;el('shared-body').value='';(globalThis.window?.SecondBrainViews?.clear(el('shared-thread')), el('shared-thread').replaceChildren());(globalThis.window?.SecondBrainViews?.clear(el('shared-posts')), el('shared-posts').replaceChildren());el('compose-dialog')?.close?.();el('shared-new').disabled=false;el('shared-more').disabled=false;count();},
    followVersion:()=>followVersion, acceptPersonas,
    createFollowButton:(person,onSaved,checkbox=false)=>{personas=state.personas;return followButton(person,el('message'),onSaved,checkbox);},
    snapshot:()=>{
      const row=[...el('shared-posts').children].find(row=>row.dataset.postKey && row.getBoundingClientRect?.().bottom>0);
      return {feedCount:currentPage.length,search:el('home-search').value,day:el('home-date').value,tag:selectedTag,genre:selectedPersonaGenre,anchor:row ? {key:row.dataset.postKey,top:row.getBoundingClientRect().top} : null};
    },
    restoreAnchor:snapshot=>{
      if(profilePost || !snapshot?.anchor) return;
      const row=[...el('shared-posts').children].find(row=>row.dataset.postKey===snapshot.anchor.key);
      if(row) {
        row.scrollIntoView?.({block:'start',behavior:'instant'});
        window.scrollTo({top:window.scrollY+row.getBoundingClientRect().top-snapshot.anchor.top,behavior:'instant'});
      }
    },
    renderRoute: async (route, snapshot) => {
      const version=++routeVersion;
      if (route.panel !== 'workspace') { closeReaderProfile(); stop(); return; }
      if (typeof workspaceBootstrapping !== 'undefined' && workspaceBootstrapping) return;
      if (!el('workspace').hidden && !currentPage.length) await refresh();
      if (version!==routeVersion) return;
      while (snapshot?.feedCount > currentPage.length && !feedComplete && !feedFailed && !feedBusy) { await loadFeed(true); if(version!==routeVersion) return; }
      if (snapshot && (el('home-search').value!==snapshot.search || el('home-date').value!==snapshot.day || selectedTag!==snapshot.tag)) {
        el('home-search').value=snapshot.search || ''; el('home-date').value=snapshot.day || ''; selectedTag=snapshot.tag || ''; applyFilters();
      }
      if(snapshot) { selectedPersonaGenre=snapshot.genre || ''; renderGenreDiscovery(); }
      if (route.persona) {
        setPersonas();
        const person=personas.find(p=>p.id===route.persona);
        if (route.persona==='you') renderReaderProfile({role:'human',id:'you'});
        else if (person) renderReaderProfile({personaId:person.id,personaName:person.name});
        else { closeReaderProfile(); el('shared-feed-status').textContent='このAIが見つかりません。一覧から選び直してください。'; }
      } else closeReaderProfile();
    },
    refreshIfActive: () => { if (window.SecondBrainNavigation) return window.SecondBrainNavigation.restore(); else if (active()) return refresh().catch(error=>{el('shared-status').textContent=error.message;}); }
  }; count();
})();
