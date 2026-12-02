/* 接続済み所有者のワークスペース内で選択するプロフィール。認証情報は保持しない。 */
'use strict';
(() => {
  const el=id=>document.getElementById(id), key='secondbrain.userProfile.v1';
  let current=null, busy=false, selectedIcon=null, profiles=[], baseline=null, loadVersion=0;
  let sessionVersion=0, pendingControls=[], editDraft=null;
  function reset() {
    sessionVersion++;loadVersion++;
    pendingControls.forEach(([control,disabled])=>control.disabled=disabled);pendingControls=[];
    busy=false;current=null;profiles=[];selectedIcon=null;baseline=null;editDraft=null;
    el('user-profile-dialog').close();
    for(const id of ['user-profile-name','user-profile-handle','user-profile-new-name','user-profile-target'])el(id).value='';
    (globalThis.window?.SecondBrainViews?.clear(el('user-profile-select')), el('user-profile-select').replaceChildren());(globalThis.window?.SecondBrainViews?.clear(el('user-profile-quick-list')), el('user-profile-quick-list').replaceChildren());
    el('user-profile-status').textContent='';
    el('self-profile-name').textContent='';el('self-profile-handle').textContent='';(globalThis.window?.SecondBrainViews?.clear(el('self-profile-avatar')), el('self-profile-avatar').replaceChildren());
  }
  function snapshot() {
    const switching=el('user-profile-edit-fields').hidden;
    return JSON.stringify(switching
      ? [el('user-profile-new-name').value,el('user-profile-target').value]
      : [el('user-profile-name').value,el('user-profile-handle').value,selectedIcon]);
  }
  function hasUnsavedChanges() {
    return el('user-profile-dialog').open && baseline!==null && baseline!==snapshot();
  }
  function close() {
    if(busy) { el('user-profile-status').textContent='処理中です。完了するまでお待ちください。'; return false; }
    if(!el('user-profile-edit-fields').hidden) {
      editDraft=hasUnsavedChanges()?{id:current?.id,profile:current,name:el('user-profile-name').value,handle:el('user-profile-handle').value,icon:selectedIcon,baseline}:null;
    } else if(hasUnsavedChanges() && !confirm('プロフィール作成の入力を破棄しますか？')) return false;
    el('user-profile-dialog').close(); baseline=null; return true;
  }
  try { current=JSON.parse(localStorage.getItem(key)||'null'); } catch {}
  function remember(profile, requirePersistence=false) {
    const {iconJPEG,...pointer}=profile;
    let persisted=true;
    try { localStorage.setItem(key,JSON.stringify(pointer)); }
    catch {
      // 切替はreload後も同じ@IDが選ばれる場合だけ実行する。
      if(requirePersistence)throw Error('このブラウザに選択先を保存できないため、プロフィールを切り替えていません。ブラウザの保存設定・空き容量を確認してください。新しく作成したプロフィールは一覧から選び直せます。');
      persisted=false;
    }
    current=profile;
    return persisted;
  }
  function render() {
    if(!current)return;
    el('self-profile-name').textContent=current.displayName;
    el('self-profile-handle').textContent='@'+current.handle;
    if(!el('user-profile-dialog').open) {
      el('user-profile-name').value=current.displayName;
      el('user-profile-handle').value=current.handle;
    }
    const avatar=el('self-profile-avatar');avatar.replaceChildren();avatar.textContent=Array.from(current.displayName)[0]||'自';
    if(current.iconJPEG&&/^[A-Za-z0-9+/=]+$/.test(current.iconJPEG)) {const img=document.createElement('img');img.src='data:image/jpeg;base64,'+current.iconJPEG;img.alt='';avatar.append(img);}
  }
  async function load() {
    const version=++loadVersion;
    const list=await api('/v1/profiles');
    if(version!==loadVersion)return !!current;
    profiles=list.items;
    renderQuickList();
    (globalThis.window?.SecondBrainViews?.clear(el('user-profile-select')), el('user-profile-select').replaceChildren());
    for(const profile of list.items){const option=document.createElement('option');option.value=profile.id;option.textContent=profile.displayName+' · @'+profile.handle;el('user-profile-select').append(option);}
    let rememberedID;
    try { rememberedID=JSON.parse(localStorage.getItem(key)||'null')?.id; } catch {}
    // 認証後の一覧に実在するIDだけを、前回の選択先として再利用する。
    const selected=list.items.find(p=>p.id===current?.id)||list.items.find(p=>p.id===rememberedID)||list.items.find(p=>p.legacy);
    if(!selected){current=null;el('user-profile-status').textContent='最初の@IDと表示名を入力し、「新しく作成」を選んでください。既存の投稿を引き継ぎます。';return false;}
    el('user-profile-select').value=selected.id;
    const profile=await api('/v1/profiles/'+selected.id);
    if(version!==loadVersion)return !!current;
    // 編集開始後に届いた再取得結果では、編集中の値と保存用revisionを変えない。
    if(!el('user-profile-dialog').open || el('user-profile-edit-fields').hidden) remember(profile);
    render();renderQuickList();return true;
  }
  function reloadWithProfile(profile, session) {
    if(session!==sessionVersion)return;
    if(editDraft && !confirm('プロフィールを切り替えると、未保存のプロフィール編集は破棄されます。切り替えますか？'))return;
    remember(profile,true);editDraft=null;baseline=null;el('user-profile-dialog').close();
    window.location.reload();
  }
  function renderQuickList() {
    const list=el('user-profile-quick-list');list.replaceChildren();
    if (globalThis.window?.SecondBrainViews) {globalThis.window?.SecondBrainViews.profileChoices(list,{profiles,current,busy,choose:profile=>act(async()=>{const session=sessionVersion;reloadWithProfile(await api('/v1/profiles/'+encodeURIComponent(profile.id)),session);})});return;}
    for(const profile of profiles) {
      const button=document.createElement('button');button.type='button';
      const selected=profile.id===current?.id;
      button.textContent=profile.displayName+' · @'+profile.handle+(selected?'（選択中）':'');
      button.disabled=selected || busy;
      button.addEventListener('click',()=>act(async()=>{
        const session=sessionVersion;
        reloadWithProfile(await api('/v1/profiles/'+encodeURIComponent(profile.id)),session);
      }));
      list.append(button);
    }
  }
  async function open(mode) {
    if(busy)return;
    loadVersion++;
    if(el('user-profile-dialog').open && !close())return;
    const switching=mode==='switch';
    el('user-profile-title').textContent=switching?'プロフィールの切り替え':'プロフィールを編集';
    el('user-profile-edit-fields').hidden=switching;
    el('user-profile-switch-fields').hidden=!switching;
    selectedIcon=null;render();el('user-profile-new-name').value='';el('user-profile-target').value='';el('user-profile-status').textContent='';
    baseline=snapshot();
    if(!switching && editDraft?.id===current?.id) {
      current=editDraft.profile;selectedIcon=editDraft.icon;
      el('user-profile-name').value=editDraft.name;el('user-profile-handle').value=editDraft.handle;baseline=editDraft.baseline;
      el('user-profile-status').textContent='未保存の編集を再開しました。';
    }
    el('user-profile-dialog').showModal();
    if(switching) { const session=sessionVersion;await act(load);if(session===sessionVersion)baseline=snapshot(); }
  }
  for(const id of ['home-edit-profile','reader-edit-profile']) el(id).addEventListener('click',()=>open('edit'));
  for(const id of ['home-switch-profile','reader-switch-profile']) el(id).addEventListener('click',()=>open('switch'));
  el('user-profile-close').addEventListener('click',close);
  el('user-profile-dialog').addEventListener('cancel',event=>{event.preventDefault();close();});
  el('user-profile-retry').addEventListener('click',()=>act(load));
  async function act(operation) {
    if(busy)return;loadVersion++;busy=true;el('user-profile-status').textContent='処理しています…';
    const session=sessionVersion;
    const controls=['user-profile-switch','user-profile-create','user-profile-save','user-profile-retry','user-profile-close','user-profile-name','user-profile-handle','user-profile-new-name','user-profile-target','user-profile-select','user-profile-sun-icon'];
    const previous=controls.map(id=>[el(id),el(id).disabled]);controls.forEach(id=>el(id).disabled=true);
    pendingControls=previous;
    renderQuickList();
    try{await operation();if(session===sessionVersion && el('user-profile-status').textContent==='処理しています…')el('user-profile-status').textContent='';}catch(error){if(session===sessionVersion)el('user-profile-status').textContent=error.message||'処理できませんでした。入力は保持しています。';}
    finally{if(session===sessionVersion){busy=false;previous.forEach(([control,disabled])=>control.disabled=disabled);pendingControls=[];renderQuickList();}}
  }
  async function choose(create) {
    const session=sessionVersion;
    if(!create){const id=el('user-profile-select').value;if(!id)throw Error('アカウントを選択してください。');reloadWithProfile(await api('/v1/profiles/'+encodeURIComponent(id)),session);return;}
    const handle=el('user-profile-target').value.trim().replace(/^@/,'').toLowerCase();
    if(!/^[a-z0-9_]{3,30}$/.test(handle))throw Error('@IDは半角英数字と_で3〜30文字にしてください。');
    const profile=create ? await api('/v1/profiles','POST',{handle,displayName:el('user-profile-new-name').value||el('user-profile-name').value,revision:0,iconJPEG:null}) : await api('/v1/profiles/'+handle);
    reloadWithProfile(profile,session);
  }
  el('user-profile-switch').addEventListener('click',()=>act(()=>choose(false)));
  el('user-profile-create').addEventListener('click',()=>act(()=>choose(true)));
  el('user-profile-sun-icon').addEventListener('click',()=>act(async()=>{const session=sessionVersion;const response=await fetch(window.SecondBrainStaticAssets?.url('masaya-avatar.jpg') || 'masaya-avatar.jpg');if(!response.ok)throw Error('アイコンを取得できませんでした。');const bytes=new Uint8Array(await response.arrayBuffer());if(session!==sessionVersion)return;selectedIcon=btoa(Array.from(bytes,b=>String.fromCharCode(b)).join(''));el('user-profile-status').textContent='アイコンを選択しました。保存すると反映されます。';}));
  el('user-profile-save').addEventListener('click',()=>act(async()=>{
    if(!current)throw Error('先に@IDを作成してください。');
    const session=sessionVersion, editing=current;
    const fresh=await api('/v1/profiles/'+editing.id);
    if(session!==sessionVersion)return;
    // 改訂競合を隠さない。画面を開いた時点のrevisionで保存する。
    const saved=await api('/v1/profiles/'+editing.id,'PUT',{handle:el('user-profile-handle').value,displayName:el('user-profile-name').value,revision:editing.revision,iconJPEG:selectedIcon??fresh.iconJPEG??null});
    if(session!==sessionVersion)return;
    const persisted=remember(saved);editDraft=null;selectedIcon=null;el('user-profile-name').value=saved.displayName;el('user-profile-handle').value=saved.handle;render();baseline=snapshot();
    const savedMessage=persisted?'AWSへ保存しました。':'AWSへ保存しました。このブラウザには選択情報を保存できませんでした。ブラウザの保存設定・空き容量を確認してください。';
    el('user-profile-status').textContent=savedMessage;
    try { await window.SecondBrainWorkspace?.refreshIfActive(); }
    catch { if(session===sessionVersion)el('user-profile-status').textContent=savedMessage+' 投稿一覧を更新できませんでした。再保存せず、一覧の「最新に更新」で確認してください。'; }
  }));
  window.addEventListener('beforeunload',event=>{
    if(editDraft || hasUnsavedChanges() || (busy && el('user-profile-dialog').open)) {
      event.preventDefault();event.returnValue='';
    }
  });
  const actions=document.createElement('div');actions.className='editor-actions';
  const save=el('user-profile-save');save.textContent='変更を保存';save.classList.add('primary');actions.append(save);
  const cancel=document.createElement('button');cancel.type='button';cancel.textContent='保存せず閉じる';cancel.addEventListener('click',close);actions.append(cancel);
  const discard=document.createElement('button');discard.type='button';discard.className='quiet';discard.textContent='変更を破棄';discard.addEventListener('click',()=>{if(busy || !confirm('編集中の変更を破棄しますか？'))return;editDraft=null;selectedIcon=null;baseline=null;el('user-profile-dialog').close();render();});actions.append(discard);
  el('user-profile-edit-fields').append(actions);
  const profileHelp=el('user-profile-edit-fields').querySelector('.help');if(profileHelp)profileHelp.textContent='@IDごとに投稿と会話を管理します。';
  const note=document.createElement('p');note.className='editor-draft-note';note.textContent='閉じても、このタブ内で編集を再開できます。保存するまでプロフィールは変わりません。';el('user-profile-edit-fields').prepend(note);
  window.SecondBrainUserProfiles={get current(){return current;},load,render,open,close,reset};
})();
