/* 秘密情報をHTMLへ埋め込まず、表示する外部データはtextContentのみを使う。 */
'use strict';
const config = window.SECONDBRAIN_CONFIG;
let personaFiltersRestored = false;
let workspaceBootstrapping = true;
const $ = id => document.getElementById(id);
let state = { settings: null, personas: [], documents: [], postCursor: null, news: null, jobs: [], jobCursor: null, jobsCheckedAt: null, posts: [] };
let personaCheckedAt = 0, personaRefreshPending = false;
async function refreshPersonaBasics() {
  if (document.hidden || $('workspace').hidden || personaRefreshPending || Date.now() - personaCheckedAt < 15 * 60000) return;
  personaRefreshPending = true;
  const generation = window.SecondBrainPersonaCache?.generation(), version = window.SecondBrainWorkspace?.followVersion();
  try {
    const data = await api('/v1/personas?assets=1');
    if (generation !== window.SecondBrainPersonaCache?.generation()) return;
    window.SecondBrainWorkspace.acceptPersonas(data.items, version);
    window.SecondBrainPersonaCache?.save(data.items); personaCheckedAt = Date.now();
    renderPersonaCards(); renderPersonaGenres(); filterList('personas', 'persona-search');
  } catch { /* 前回の表示を保持し、次回の確認で再試行する。 */ }
  finally { personaRefreshPending = false; }
}
setInterval(refreshPersonaBasics, 60000);
document.addEventListener('visibilitychange', refreshPersonaBasics);
function costAmount(value) { const n = Number(value); return '$' + (Math.abs(n) < 0.00005 ? 0 : n).toFixed(4) + ' USD'; }
function message(value) { $('message').textContent = value; }
let workspaceRetryPending = false;
function showWorkspaceLoadError(error) {
  message('画面の情報を取得できませんでした。'+(error.message || '通信状態を確認してください。'));
  const retry=document.createElement('button');retry.type='button';retry.textContent='再試行';retry.id='workspace-load-retry';
  retry.addEventListener('click',retryWorkspaceLoad);$('message').append(retry);
}
async function retryWorkspaceLoad() {
  if(workspaceRetryPending)return;
  workspaceRetryPending=true;
  const retry=$('workspace-load-retry');if(retry)retry.disabled=true;
  try {
    message('画面の情報を再取得しています…');
    // 管理用履歴の失敗が続いても、現在の画面の再取得には到達させる。
    await window.SecondBrainWorkspace?.refreshIfActive();await load();message('');
  } catch(error) {showWorkspaceLoadError(error);}
  finally {workspaceRetryPending=false;}
}

function random() { return Array.from(crypto.getRandomValues(new Uint8Array(32)), n => n.toString(16).padStart(2, '0')).join(''); }
function base64url(bytes) { return btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }
async function login() {
  const verifier = random(), nonce = random();
  const challenge = base64url(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier))));
  sessionStorage.setItem('pkce', verifier); sessionStorage.setItem('oauthState', nonce);
  const params = new URLSearchParams({ client_id: config.clientId, response_type: 'code', redirect_uri: config.redirectUri,
    scope: 'openid email secondbrain/admin' + (config.learning?.enabled ? ' learnleaf/article-read learnleaf/state-read learnleaf/state-write' : ''), state: nonce, code_challenge: challenge, code_challenge_method: 'S256' });
  sessionStorage.setItem('workspace.loginRoute', location.hash || '#/');
  location.assign(`${config.loginDomain}/oauth2/authorize?${params}`);
}
async function callback() {
  const params = new URLSearchParams(location.search);
  if (params.has('error')) {
    history.replaceState(history.state, '', location.pathname + location.hash);
    throw new Error('ログインできませんでした。もう一度お試しください。');
  }
  if (!params.has('code')) return;
  const verifier = sessionStorage.getItem('pkce'), expected = sessionStorage.getItem('oauthState');
  history.replaceState(history.state, '', location.pathname + location.hash);
  sessionStorage.removeItem('pkce'); sessionStorage.removeItem('oauthState');
  if (!expected || params.get('state') !== expected || !verifier) throw new Error('ログインの確認に失敗しました。');
  const result = await fetch(`${config.loginDomain}/oauth2/token`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'authorization_code', client_id: config.clientId, redirect_uri: config.redirectUri, code: params.get('code'), code_verifier: verifier }) });
  if (!result.ok) throw new Error('認証コードの交換に失敗しました。');
  const data = await result.json();
  window.SecondBrainAuth.save(data);
  const returnRoute=sessionStorage.getItem('workspace.loginRoute'); sessionStorage.removeItem('workspace.loginRoute');
  if (returnRoute?.startsWith('#/')) history.replaceState(null, '', location.pathname + returnRoute);
}
async function api(path, method = 'GET', value, attempt = 0, session = api.sessionVersion || 0) {
  const checkSession = () => {
    if (session !== (api.sessionVersion || 0)) throw new Error('ログイン状態が変わったため、前の操作を中止しました。');
  };
  // 同じブラウザの複数タブも同じGateway枠を使う。保存できない環境は端末内の列へ戻す。
  const sharedKey = 'secondbrain.api.nextRequestAt:' + config.apiUrl;
  const locks = typeof navigator !== 'undefined' ? navigator.locks : null;
  const withSharedLock = work => locks?.request ? locks.request(sharedKey, work) : work();
  const sharedNext = () => {
    if (!locks?.request) return 0;
    try {
      const next = Number(localStorage.getItem(sharedKey));
      return Number.isFinite(next) && next > 0 && next <= Date.now() + 30000 ? next : 0;
    } catch { return 0; }
  };
  const rememberNext = () => {
    if (!locks?.request) return;
    try { localStorage.setItem(sharedKey, String(Math.max(api.nextRequestAt || 0, sharedNext()))); } catch {}
  };
  // 全画面・画像・ページ取得でGatewayの毎秒5件枠を共有する。
  // 応答完了は待たず、通信の開始だけを350ms以上離す。
  const turn = (api.requestQueue || Promise.resolve()).then(async () => {
    checkSession();
    // 認証更新待ちで複数の予約済み通信が同時に解放されないよう、
    // token取得も同じ待ち行列内で行い、その後に開始間隔を確保する。
    const access = await window.SecondBrainAuth.token();
    checkSession();
    if (!access) { showLogin(); throw new Error('ログインの有効期限が切れました。再ログインしてください。'); }
    // 待機中はタブ共通lockを解放し、別タブの429も期限へ反映できるようにする。
    while (true) {
      const delay = await withSharedLock(() => {
        checkSession();
        const next = Math.max(api.nextRequestAt || 0, sharedNext());
        if (Date.now() < next) return next - Date.now();
        api.nextRequestAt = Date.now() + 350;
        rememberNext();
        return 0;
      });
      if (!delay) break;
      await new Promise(resolve => setTimeout(resolve, delay));
      checkSession();
    }
    return access;
  });
  api.requestQueue = turn.catch(() => {});
  const access = await turn;
  checkSession();
  let result;
  try {
    result = await fetch(config.apiUrl + path, { method, credentials: 'omit', cache: 'no-store',
      headers: { Authorization: `Bearer ${access}`, ...(value === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: value === undefined ? undefined : JSON.stringify(value) });
  } catch (error) {
    checkSession();
    console.warn('SecondBrain API通信失敗', {resource: path.split('?')[0].split('/').slice(0, 3).join('/'), method, attempt: attempt + 1});
    if (method !== 'GET' || attempt >= 2 || !(error instanceof TypeError)) throw error;
    await new Promise(resolve => setTimeout(resolve, 1000 * (attempt + 1)));
    return api(path, method, value, attempt + 1, session);
  }
  checkSession();
  if (!result.ok) console.warn('SecondBrain API応答エラー', {resource: path.split('?')[0].split('/').slice(0, 3).join('/'), method, status: result.status, attempt: attempt + 1});
  if (result.status === 429) {
    const retryAfter = Number(result.headers?.get('Retry-After'));
    const cooldown = Number.isFinite(retryAfter) && retryAfter > 0 ? Math.min(retryAfter * 1000, 30000) : 2000 * (attempt + 1);
    api.nextRequestAt = Math.max(api.nextRequestAt || 0, Date.now() + cooldown);
    await withSharedLock(rememberNext);
  }
  if (method === 'GET' && attempt < 2 && [429, 502, 503, 504].includes(result.status)) {
    await new Promise(resolve => setTimeout(resolve, 1000 * (attempt + 1)));
    return api(path, method, value, attempt + 1, session);
  }
  if (result.status === 401) {
    window.SecondBrainAuth.clear(); showLogin();
    const error = new Error('ログインの有効期限が切れました。再ログインしてください。'); error.status = 401; throw error;
  }
  let data;
  try { data = await result.json(); }
  catch {
    checkSession();
    const error = new Error(method === 'GET' ? '応答を読み取れませんでした。時間をおいて再試行してください。' : '処理結果を確認できませんでした。再送せず、一覧を更新して保存状態を確認してください。');
    error.status = result.status; throw error;
  }
  checkSession();
  if (!result.ok) { const error = new Error(result.status === 429 ? '通信が混み合っています。少し待ってから再試行してください。' : data.message || '通信に失敗しました。'); error.status = result.status; throw error; }
  return data;
}
function showLogin() {
  window.SecondBrainOperationalLogs?.reset();
  globalThis.window?.SecondBrainViews?.reset();
  api.sessionVersion = (api.sessionVersion || 0) + 1; latestOperation++;
  resetRunningOperations();
  window.SecondBrainUserProfiles?.reset?.(); window.SecondBrainWorkspace?.resetComposer?.();
  window.SecondBrainReading?.reset(); window.SecondBrainLearning?.reset();
  window.SecondBrainPersonaCache?.clear(); personaIconCache.clear(); state.personas = [];
  window.SecondBrainWorkspace?.stop();
  for (const dialog of document.querySelectorAll?.('dialog[open]') || []) dialog.close();
  personaDrafts.clear(); personaCreateID = null; documentImportPlan = []; documentImportGeneration++; renderDocumentImportPlan();
  $('persona-form')?.reset?.(); if ($('persona-id')) $('persona-id').value = ''; personaBaseline = null;
  if ($('api-key')) $('api-key').value = '';
  $('workspace').hidden = true; $('login-panel').hidden = false; $('logout').hidden = true;
}
function date(value) { return new Date(value).toLocaleString('ja-JP', { timeZone: 'Asia/Tokyo' }); }
function article(parent, title, description, metadata) {
  if (globalThis.window?.SecondBrainViews) return globalThis.window?.SecondBrainViews.article(parent,title,description,metadata);
  const element = document.createElement('article');
  const heading = document.createElement('strong'); heading.textContent = title; element.append(heading);
  if (description) { const p = document.createElement('p'); p.textContent = description; element.append(p); }
  if (metadata) { const p = document.createElement('div'); p.className = 'meta'; p.textContent = metadata; element.append(p); }
  parent.append(element); return element;
}
function button(parent, title, action) { const b = document.createElement('button'); b.textContent = title; b.type = 'button'; b.addEventListener('click', event => runFrom(event.currentTarget, action)); parent.append(b); }
const pendingScopes = new WeakSet();
const activeOperationControls = new Map();
let operationSession = 0;
function resetRunningOperations() {
  operationSession++; latestOperation++;
  for (const [scope, operation] of activeOperationControls) {
    operation.previous.forEach(([control, disabled]) => { control.disabled = disabled; });
    if (operation.submit) operation.submit.textContent = operation.label;
    scope.removeAttribute('aria-busy');
    pendingScopes.delete(scope);
  }
  activeOperationControls.clear();
}
let latestOperation = 0;
function runFrom(source, action) { return run(action, source); }
async function run(action, source = document.activeElement) {
  const session = operationSession;
  const scope = source?.closest?.('form,[data-operation-scope]') || source;
  if (scope && pendingScopes.has(scope)) return false;
  const operation = ++latestOperation;
  const panel = source?.closest?.('.workspace-panel');
  const target = scope?.parentElement;
  const notice = document.createElement('p'); notice.className = 'operation-result';
  notice.setAttribute('role', 'status'); notice.setAttribute('aria-live', 'polite');
  target?.querySelector?.(':scope > .operation-result')?.remove();
  target?.append(notice);
  message('');
  const announce = value => {
    if (operation !== latestOperation || (panel && panel.hidden)) return;
    const dialog = source?.closest?.('dialog');
    if (notice.isConnected && (!dialog || dialog.open)) notice.textContent = value;
    else message(value);
  };
  const controls = scope ? [...new Set([scope, ...scope.querySelectorAll('button,input,select,textarea')])].filter(c => 'disabled' in c) : [];
  const previous = controls.map(control => [control, control.disabled]);
  const submit = source?.tagName === 'BUTTON' ? source : scope?.querySelector?.('button[type="submit"],button:not([type])');
  const label = submit?.textContent;
  if (scope) activeOperationControls.set(scope, {previous, submit, label});
  if (scope) { pendingScopes.add(scope); scope.setAttribute('aria-busy', 'true'); }
  controls.forEach(control => { control.disabled = true; });
  if (submit) submit.textContent = '処理しています…';
  announce('処理しています…');
  try { const result = await action(); announce(typeof result === 'string' ? result : '反映しました。'); return true; }
  catch (error) { announce(error.message || '処理に失敗しました。入力内容を確認して再試行してください。'); return false; }
  finally {
    if (session === operationSession) {
      previous.forEach(([control, disabled]) => { control.disabled = disabled; });
      if (submit) submit.textContent = label;
      if (scope) { pendingScopes.delete(scope); activeOperationControls.delete(scope); scope.removeAttribute('aria-busy'); }
      if (['preview-personas','restore-personas','load-personas-text'].includes(source?.id)) {
        $('preview-personas').disabled = !selectedPersonaBackup;
        $('restore-personas').disabled = !$('restore-confirm').checked || !personaRestorePreview?.changes;
      }
    }
  }
}
let personaBaseline = null;
const personaDrafts = new Map();
let personaEditingRevision = 0, personaCreateID = null;
function keepPersonaDraft() {
  if (personaBaseline === null) return;
  const key = $('persona-id').value || '@new';
  if (personaBaseline === personaEditSnapshot()) { personaDrafts.delete(key); return; }
  personaDrafts.set(key, { fields: [...$('persona-form').querySelectorAll('input,select,textarea')].map(c => ({id:c.id,value:c.value,checked:c.checked})), baseline:personaBaseline, revision:personaEditingRevision, createID:personaCreateID });
}
function discardPersonaDraft() {
  if (!canLeavePersona() || !confirm('編集中の変更を破棄しますか？保存済みの設定は変更しません。')) return;
  personaDrafts.delete($('persona-id').value || '@new');
  personaBaseline = null; $('persona-dialog').close();
}
function personaEditSnapshot() {
  return JSON.stringify([...$('persona-form').querySelectorAll('input,select,textarea')]
    .filter(control => control.id !== 'persona-document-search' && control.id !== 'persona-documents-selected-only')
    .map(control => [control.id, control.value, control.type === 'checkbox' ? control.checked : null]));
}
function beginPersonaEditing() {
  const key = $('persona-id').value || '@new', draft = personaDrafts.get(key);
  personaEditingRevision = state.personas.find(p => p.id === key)?.revision || 0;
  personaCreateID = key === '@new' ? crypto.randomUUID() : null;
  personaBaseline = personaEditSnapshot();
  const save=$('persona-form').querySelector('button[type="submit"]');if(save)save.textContent=key==='@new'?'AIを追加':'変更を保存';
  if (draft) {
    const selected = draft.fields.filter(c => !c.id && c.checked).map(c => c.value);
    renderSourceSettings({...state.personas.find(p => p.id === key), documentIds:selected});
    for (const field of draft.fields) {
      const control = field.id ? $(field.id) : [...$('persona-documents').querySelectorAll('input')].find(c => c.value === field.value);
      if (!control) continue;
      control.value = field.value;
      if (control.type === 'checkbox') control.checked = field.checked;
    }
    personaBaseline = draft.baseline; personaEditingRevision = draft.revision; personaCreateID = draft.createID;
    $('persona-header-template').dispatchEvent(new Event('change', {bubbles:true}));
    filterSourceDocuments();
  }
}
function canLeavePersona() {
  if (!$('persona-dialog').open) return true;
  if (pendingScopes.has($('persona-form')) || pendingScopes.has($('delete-persona'))) { message('保存中です。完了するまでお待ちください。'); return false; }
  keepPersonaDraft(); return true;
}
function closePersona() {
  if (!canLeavePersona()) return false;
  $('persona-dialog').close(); personaBaseline = null; return true;
}
function renderSourceSettings(persona = {}) {
  if ($('persona-image-policy')) {
    $('persona-image-policy').value = persona.imageSelectionPolicy || (['東京美術館だより','絵画のよりみち','画家と展覧会ノート'].includes(persona.name) ? 'artwork' : 'charts');
    $('persona-image-instructions').value = persona.imageSelectionInstructions || '';
  }
  $('persona-search-enabled').checked = persona.externalSearchEnabled || false;
  $('persona-search-topics').value = persona.externalSearchTopics || '';
  $('persona-search-domains').value = (persona.externalSearchDomains || []).join('\n');
  if ($('persona-search-mode')) {
    $('persona-search-mode').value = persona.externalSearchMode || 'web';
    const youtube = persona.youtubeSettings || {};
    $('persona-youtube-channels').value = (youtube.channelIds || []).join('\n');
    let discoveryNote = $('persona-youtube-discovery-note');
    if (!discoveryNote) {
      discoveryNote = document.createElement('p'); discoveryNote.id = 'persona-youtube-discovery-note'; discoveryNote.className = 'help';
      $('persona-youtube-channels').parentElement.append(discoveryNote);
    }
    discoveryNote.textContent = youtube.discoveryMode === 'hololive' ? 'ホロライブ公式の所属チャンネル全体を共有取得で巡回します。' : youtube.discoveryMode === 'covers' ? '公開検索で新人・個人からメジャーまで新着カバーを発見します。下のチャンネルは補助候補です。' : '指定チャンネルの公開フィードから新着を取得します。';
    $('persona-youtube-age').value = youtube.maxAgeHours ?? 24;
    $('persona-youtube-views').value = youtube.minViews ?? 1000;
    $('persona-youtube-include').value = (youtube.includeTerms || []).join('\n');
    $('persona-youtube-exclude').value = (youtube.excludeTerms || ['切り抜き','転載','リーク','流出','暴露','炎上','誹謗','閲覧注意','釣り','重大発表の真相']).join('\n');
  }
  $('persona-document-search').value = ''; $('persona-documents-selected-only').checked = false;
  const selected = new Set(persona.documentIds || []);
  (globalThis.window?.SecondBrainViews?.clear($('persona-documents')), $('persona-documents').replaceChildren());
  const documents = [...state.documents];
  for (const id of selected) if (!documents.some(d => d.id === id)) documents.push({id, title: '現在利用できない資料', sourcePath: id});
  if (globalThis.window?.SecondBrainViews) {globalThis.window?.SecondBrainViews.sources($('persona-documents'),documents,selected,filterSourceDocuments);filterSourceDocuments();return;}
  for (const d of documents) {
    const label = document.createElement('label'); label.className = 'check';
    const input = document.createElement('input'); input.type = 'checkbox'; input.value = d.id; input.checked = selected.has(d.id);
    label.append(input, document.createTextNode(d.title + ' · ' + d.sourcePath));
    input.addEventListener('change', filterSourceDocuments); $('persona-documents').append(label);
  }
  filterSourceDocuments();
}
function filterSourceDocuments() {
  const query = $('persona-document-search').value.trim().toLocaleLowerCase('ja');
  const onlySelected = $('persona-documents-selected-only').checked;
  const rows = [...$('persona-documents').children];
  for (const row of rows) row.hidden = !row.textContent.toLocaleLowerCase('ja').includes(query) || (onlySelected && !row.querySelector('input').checked);
  $('persona-document-count').textContent = '選択 ' + rows.filter(r => r.querySelector('input').checked).length + '件 ／ 表示 ' + rows.filter(r => !r.hidden).length + '件 ／ 全 ' + rows.length + '件';
}
function documentActor(actor, via) {
  if (actor === 'owner') return {admin:'所有者（管理画面）',notes_sync:'所有者（Mac同期）'}[via] || '所有者';
  if (actor === 'sync_service') return '資料同期サービス';
  return '未記録';
}
function openPersona(p) {
  if (!canLeavePersona()) return;
  $('persona-editor-title').textContent = p.name + 'の設定';
  renderHeaderSettings(p);
  $('persona-title').value = personaTitle(p); $('persona-introduction').value = personaIntroduction(p);
  $('persona-id').value = p.id; $('persona-name').value = p.name; $('persona-instructions').value = p.instructions; $('persona-topics').value = p.topics; $('persona-enabled').checked = p.enabled;
  renderSourceSettings(p); renderImageSettings(p); $('delete-persona').hidden = false; $('persona-history').hidden = false;
  if (!$('persona-dialog').open) { document.body.append($('persona-dialog')); $('persona-dialog').showModal(); }
  beginPersonaEditing();
}
// 一覧用の短い肩書き。生成に使う人物設定は変更しない。
function personaTitle(p) {
  if (typeof p.displayTitle === 'string') return p.displayTitle;
  const titles = {
    'みなと放送部のミナ': 'リサーチ担当', 'ことばと今': '読書案内人',
    'はこレコード隊のテープ': '記録担当', 'はこレコード隊のハコ': '資料点検係',
    'パッチ博士': '技術ドクター', '琥珀ねいろ': '無線VTuber', 'ナギ': '日常の相棒',
    '火花いお': 'ギターVTuber', 'リラ': '星図の地図師',
    '夜ふかしゲーム工房のポポ': 'テスト担当', '朝の確認欄': 'ニュース編集者',
    '喫茶スミ': '喫茶店主', 'インデックス': '整理ロボット', 'ナビィ': '相談相手',
    'はこレコード隊のラベル': '分類担当', 'くも便': '気分転換係',
    '線のアトリエ': 'アート案内人', '零時レイ': 'ゲームVTuber',
    'みなと放送部のアオ': '番組構成担当', '小民藝だより': '民藝案内人',
    '流行の余白': '流行観測員', '技術の窓口': '技術案内人',
    '夜ふかしゲーム工房のケイ': 'ゲーム開発者', '夜ふかしゲーム工房のユズ': '企画担当', 'ミオ': 'アイデア係',
    'どうでも便': '小ネタ収集家', 'ヒラメ': '雑談相手', 'みなと放送部のレン': '音響担当',
    '仕事の一手': '仕事コーチ', 'ポケット・オプス': '段取り係',
    '波子カット': '映像編集者', '音の窓': '音楽案内人'
  };
  if (p.accountRole === 'groupOfficial') return '公式窓口';
  if (titles[p.name]) return titles[p.name];
  const role = (p.role || '').trim();
  if (role && Array.from(role).length <= 8) return role;
  return {individual: '個人メンバー', editorial: '情報編集者', bot: 'bot（定時情報）'}[p.accountRole] || 'AIアシスタント';
}
function personaIntroduction(p) {
  if (typeof p.introduction === 'string') return p.introduction;
  const introductions = {
    'みなと放送部のミナ': '番組の下調べと質問づくり。',
    'ことばと今': '本の言葉を日常につなげます。',
    'はこレコード隊のテープ': '資料の要点とつながりを記録。',
    '夜ふかしゲーム工房': 'ゲームづくりの話題をお届け。',
    'はこレコード隊のハコ': '資料の出所や内容を確認。',
    'パッチ博士': '開発や機材の困りごとを解決。',
    '琥珀ねいろ': '無線と電子工作を気軽に語る。',
    'ナギ': '日常の小さな発見を一緒に。',
    '火花いお': 'ギターの練習とライブを応援。',
    'リラ': '物語や創作の種を探します。',
    '夜ふかしゲーム工房のポポ': '遊びやすさと楽しさを点検。',
    '朝の確認欄': '大切なニュースを確かに伝える。',
    '喫茶スミ': '気持ちを言葉にするお手伝い。',
    'インデックス': 'メモを整理し、次の一歩へ。',
    'ナビィ': '雑談から悩みごとまで気軽に。',
    'はこレコード隊のラベル': '資料に合うタグと置き場所を。',
    'くも便': '散歩と気分転換の案をお届け。',
    '線のアトリエ': '絵や展覧会の楽しみ方を紹介。',
    '零時レイ': 'ゲームと深夜の雑談を楽しむ。',
    'みなと放送部のアオ': '番組の入口と流れを考えます。',
    '小民藝だより': '暮らしに息づく手仕事を紹介。',
    '流行の余白': '流行の変化と背景を読み解く。',
    '技術の窓口': '新しい技術を身近な言葉で。',
    'はこレコード隊': '資料と記録の話題をお届け。',
    '夜ふかしゲーム工房のケイ': 'ゲームの試作と実装を考える。',
    'ミオ': 'アイデアを広げ、形にします。',
    'どうでも便': '暮らしの気になる小ネタを。',
    'ヒラメ': '気ままなおしゃべりのお相手。',
    'みなと放送部のレン': '声と音楽を聞きやすく整える。',
    '仕事の一手': 'すぐ試せる仕事の工夫を紹介。',
    'ポケット・オプス': 'やりたいことの順番を整理。',
    '波子カット': '映像や文章の流れを整えます。',
    '音の窓': '音楽の聴きどころをご案内。',
    'みなと放送部': '番組と音楽の話題をお届け。',
    '夜ふかしゲーム工房のユズ': '遊びのルールと企画を考える。'
  };
  return introductions[p.name] || '得意分野の話題をお届けします。';
}
// アイコンは表示するカードだけ認証付きで取得。設定一覧にbase64を載せない。
const personaIconCache = new Map();
const personaIconLoads = new WeakMap();
const personaIconQueue = [];
let personaIconActive = 0;
function drainPersonaIcons() {
  while (personaIconActive < 3 && personaIconQueue.length) {
    const task = personaIconQueue.shift();
    // 再描画で捨てた行や別タブの画像が、今見えている画像を待たせない。
    if (task.avatar && (!task.avatar.isConnected || task.avatar.getClientRects?.().length === 0)) continue;
    personaIconActive++;
    task().finally(() => { setTimeout(() => { personaIconActive--; drainPersonaIcons(); }, 750); });
  }
}
const personaIconObserver = typeof IntersectionObserver === 'undefined' ? null : new IntersectionObserver(entries => {
  for (const entry of entries) if (entry.isIntersecting) {
    personaIconObserver.unobserve(entry.target);
    const load = personaIconLoads.get(entry.target); if (load) { personaIconQueue.push(load); drainPersonaIcons(); }
  }
}, {rootMargin: '120px'});
function attachPersonaIcon(avatar, p) {
  if (!p.icon || !/^[a-f0-9]{64}$/.test(p.icon.sha256)) { avatar.setAttribute('data-icon-state', 'missing'); return; }
  avatar.setAttribute('data-icon-state', 'loading');
  const sha = p.icon.sha256, identity = p.id + ':' + sha;
  const cacheGeneration = window.SecondBrainPersonaCache?.generation();
  const load = async (attempt = 0) => {
    if (!avatar.isConnected || cacheGeneration !== window.SecondBrainPersonaCache?.generation()) return;
    try {
      if (!personaIconCache.has(identity)) {
        const fetchImage = async () => {
          const cached = window.SecondBrainPersonaCache?.icon(identity);
          try {
            const image = cached ? {sha256: sha, mimeType: 'image/jpeg', byteCount: atob(cached.split(',')[1]).length, jpeg: cached.split(',')[1]} : await (window.SecondBrainPersonaCache?.image ? window.SecondBrainPersonaCache.image('persona:' + p.id, sha, () => api('/v1/personas/' + encodeURIComponent(p.id) + '?icon=' + sha)) : api('/v1/personas/' + encodeURIComponent(p.id) + '?icon=' + sha));
            if (image.sha256 !== sha || image.mimeType !== 'image/jpeg' || !Number.isInteger(image.byteCount) || image.byteCount < 3 || image.byteCount > 262144 || typeof image.jpeg !== 'string' || !/^[A-Za-z0-9+/=]+$/.test(image.jpeg)) throw new Error('アイコンを取得できません');
            const bytes = Uint8Array.from(atob(image.jpeg), c => c.charCodeAt(0));
            const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), n => n.toString(16).padStart(2, '0')).join('');
            if (bytes.length !== image.byteCount || digest !== sha || bytes[0] !== 255 || bytes[1] !== 216 || bytes[2] !== 255) throw new Error('アイコンの整合性を確認できません');
            const src = 'data:image/jpeg;base64,' + image.jpeg;
            window.SecondBrainPersonaCache?.saveIcon(identity, src, cacheGeneration);
            return src;
          } catch (error) { if (cached) error.cachedIcon = true; throw error; }
        };
        if (personaIconCache.size >= 64) personaIconCache.delete(personaIconCache.keys().next().value);
        personaIconCache.set(identity, fetchImage());
      }
      const src = await personaIconCache.get(identity);
      if (!avatar.isConnected || cacheGeneration !== window.SecondBrainPersonaCache?.generation()) return;
      const image = document.createElement('img'); image.src = src; image.alt = ''; image.loading = 'lazy';
      image.addEventListener('load', () => avatar.setAttribute('data-icon-state', 'ready'));
      image.addEventListener('error', () => { image.remove(); avatar.setAttribute('data-icon-state', 'error'); }); avatar.append(image);
    } catch (error) {
      avatar.setAttribute('data-icon-state', 'error');
      avatar.setAttribute('title', '画像を取得できません。プロフィールから再確認できます。');
      console.warn('AIアイコン取得失敗', {status: error.status || 'validation', reason: error.message});
      personaIconCache.delete(identity);
      window.SecondBrainPersonaCache?.removeIcon(identity);
      if (attempt < 2 && avatar.isConnected && ([429, 502, 503, 504].includes(error.status) || error.cachedIcon)) {
        setTimeout(() => { personaIconQueue.push(() => load(attempt + 1)); drainPersonaIcons(); }, 1000 * (attempt + 1));
      }
    }
  };
  load.avatar = avatar;
  if (personaIconObserver) { personaIconLoads.set(avatar, load); personaIconObserver.observe(avatar); }
  else { personaIconQueue.push(load); queueMicrotask(drainPersonaIcons); }
}

// 一覧のジャンルは公開の担当・検索語から分類。人物像の本文は分類に使わない。
function personaGenres(p) {
  const value = [p.name, p.role, p.displayTitle, p.topics].filter(Boolean).join(' ').replace(/Mrs\.?\s*GREEN\s*APPLE/gi, '').replace(/AIペルソナ|AIアシスタント/g, '');
  const rules = [
    ['コーヒー', /コーヒー|珈琲|喫茶/], ['AI・テック', /AI|技術|テック|開発|Apple|GPU|ガジェット|ロボット/i],
    ['音楽', /音楽|楽曲|ライブ|アルバム|ギター|音響|Mrs\./i],
    ['アニメ・漫画', /アニメ|漫画/], ['VTuber', /VTuber|バーチャル/i],
    ['ゲーム', /ゲーム|ポケモン|任天堂|Nintendo/i], ['映画・番組', /映画|番組/],
    ['暮らし', /暮らし|育児|ベビー|ファッション|民藝|天気|防災|行政|車|EV/],
    ['学び・仕事', /学び|読書|科学|宇宙|仕事|資料|記録|整理|分類/], ['アート', /アート|映像|デザイン/]
  ];
  const tags = rules.filter(([, pattern]) => pattern.test(value)).map(([tag]) => tag);
  if (p.accountRole === 'bot') tags.unshift('bot（定時情報）');
  return tags.length ? tags : ['日常・会話'];
}
function readPersonaListFilters() {
  try {
    const value=JSON.parse(localStorage.getItem('secondbrain.aiList.filters.v1') || '{}') || {};
    return {search:typeof value.search==='string' ? value.search : '',genre:typeof value.genre==='string' ? value.genre : '',followingOnly:value.followingOnly===true};
  } catch { return {search:'',genre:'',followingOnly:false}; }
}
function savePersonaListFilters() {
  try {
    localStorage.setItem('secondbrain.aiList.filters.v1',JSON.stringify({search:$('persona-search').value,genre:$('persona-genre').value,followingOnly:$('persona-following-only').checked}));
  } catch { message('検索条件をこのブラウザに保存できませんでした。'); }
}
function restorePersonaListFilters() {
  const value=readPersonaListFilters();
  $('persona-search').value=value.search;
  $('persona-genre').value=[...$('persona-genre').children].some(option=>option.value===value.genre) ? value.genre : '';
  $('persona-following-only').checked=value.followingOnly;
}
function changePersonaListFilters() {
  filterList('personas','persona-search'); savePersonaListFilters();
}
function resetPersonaListFilters() {
  $('persona-search').value=''; $('persona-genre').value=''; $('persona-following-only').checked=false;
  changePersonaListFilters();
}
function renderPersonaGenres() {
  const select = $('persona-genre');
  if (!select) return;
  const previous = select.value;
  select.replaceChildren();
  for (const tag of ['', ...new Set(state.personas.flatMap(personaGenres))]) {
    const option = document.createElement('option'); option.value = tag; option.textContent = tag || 'すべて表示'; select.append(option);
  }
  select.value = [...select.children].some(o => o.value === previous) ? previous : '';
}

function renderImageSettings(p = {}) {
  $('persona-images-enabled').checked = p.generateImages !== false;
  $('persona-image-count').value = String([1,2,3,4].includes(p.imageCount) ? p.imageCount : 1);
  $('persona-image-count').disabled = !$('persona-images-enabled').checked;
}
function newPersona() {
  if (!canLeavePersona()) return;
  renderHeaderSettings(); renderSourceSettings(); renderImageSettings();
  $('persona-editor-title').textContent = '新しいAI';
  $('delete-persona').hidden = true; $('persona-history').hidden = true;
  if (!$('persona-dialog').open) { document.body.append($('persona-dialog')); $('persona-dialog').showModal(); }
  $('persona-name').focus();
  $('persona-title').value = ''; $('persona-introduction').value = '';
  $('persona-id').value = ''; $('persona-name').value = ''; $('persona-instructions').value = ''; $('persona-topics').value = ''; $('persona-enabled').checked = true;
  beginPersonaEditing();
}
function renderPosts() {
  const selected = $('post-persona').value;
  const people = new Map(state.personas.map(p => [p.id, p.name]));
  for (const p of state.posts) if (p.personaId && !people.has(p.personaId)) people.set(p.personaId, p.personaName || '現在の一覧にいない人物');
  (globalThis.window?.SecondBrainViews?.clear($('post-persona')), $('post-persona').replaceChildren());
  const option = document.createElement('option'); option.value = ''; option.textContent = 'すべてのAI'; $('post-persona').append(option);
  for (const [id, name] of [...people].sort((a,b) => a[1].localeCompare(b[1], 'ja'))) {
    const o = document.createElement('option'); o.value = id; o.textContent = name; $('post-persona').append(o);
  }
  $('post-persona').value = people.has(selected) ? selected : '';
  const filtered = state.posts;
  (globalThis.window?.SecondBrainViews?.clear($('posts')), $('posts').replaceChildren());
  article($('posts'), '投稿', String(filtered.length) + '件');
  article($('posts'), '画像付き', String(filtered.filter(p => p.images?.length).length) + '件');
  article($('posts'), '参照元あり', String(filtered.filter(p => p.sources?.length).length) + '件');
  (globalThis.window?.SecondBrainViews?.clear($('post-ai-breakdown')), $('post-ai-breakdown').replaceChildren());
  const counts = new Map();
  for (const p of filtered.filter(p => !$('post-persona').value || p.personaId === $('post-persona').value)) counts.set(p.personaId, (counts.get(p.personaId) || 0) + 1);
  for (const [id, count] of [...counts].sort((a,b) => b[1]-a[1])) article($('post-ai-breakdown'), people.get(id) || '人物不明', count + '件');
  $('post-range').textContent = '保存済みのAI自動投稿 全' + state.posts.length + '件';
  $('more-posts').hidden = !state.postCursor;
}
async function fetchAllStatistics(path) {
  const items = new Map(), seen = new Set();
  let cursor = null;
  do {
    const data = await api(path + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''));
    if (!Array.isArray(data.items)) throw new Error('統計を取得できませんでした。更新して再試行してください。');
    for (const item of data.items) items.set(item.id || item.sk || items.size, item);
    cursor = data.cursor || null;
    if (cursor && seen.has(cursor)) throw new Error('統計の取得を完了できませんでした。更新して再試行してください。');
    if (cursor) seen.add(cursor);
  } while (cursor);
  return {items: [...items.values()], cursor: null};
}
async function loadPosts(append = false) {
  $('post-range').textContent = '全体を集計中…';
  const data = await fetchAllStatistics('/v1/posts');
  state.posts = [...new Map([...(append ? state.posts : []), ...data.items].map(p => [p.id, p])).values()];
  state.postCursor = data.cursor; renderPosts();
}
function safeSourceURL(raw) {
  try { const url = new URL(raw); return url.protocol === 'https:' && !url.username && !url.password ? url.href : null; }
  catch { return null; }
}
let postRequest = 0;
async function openPost(p) {
  const request = ++postRequest;
  $('post-title').textContent = (p.personaName || '人物不明') + 'の投稿';
  $('post-meta').textContent = date(p.createdAt) + (p.testRun ? ' · 動作確認用の投稿' : '');
  $('post-body').textContent = p.body || '';
  if(typeof window!=='undefined')window.SecondBrainDetailView?.setPost?.(p);
  (globalThis.window?.SecondBrainViews?.clear($('post-sources')), $('post-sources').replaceChildren());
  if (p.quotedPostId) {
    const quote=document.createElement('blockquote'); quote.className='quoted-post'; quote.setAttribute('aria-label','引用元の投稿');
    if(p.quotedPost?.id===p.quotedPostId){
      const source=p.quotedPost,title=document.createElement('strong'),body=document.createElement('p'),open=document.createElement('button'),note=document.createElement('small');
      title.textContent=(source.personaName||'投稿者不明')+'の投稿を引用'; body.textContent=source.body||'';
      open.type='button'; open.textContent='引用元の全文・出典を開く'; open.onclick=()=>openPost(source);
      note.textContent='引用時点の内容'; quote.append(title,body,open,note);
    }else quote.textContent='引用元の内容が記録されていません。';
    $('post-sources').append(quote);
  }
  if (!p.sources?.length) article($('post-sources'), '参照元の記録はありません', '参照なしで生成された投稿、または参照情報が残っていない過去の投稿です。');
  for (const source of p.sources || []) {
    const row = article($('post-sources'), source.title || '名称未記録', source.excerpt || '抜粋の記録はありません。',
      [source.id ? '資料ID：' + source.id : '', source.sha256 ? 'SHA-256：' + source.sha256 : ''].filter(Boolean).join(' · '));
    const url = safeSourceURL(source.url);
    if (url) { const a = document.createElement('a'); a.href = url; a.textContent = '参照ページを開く'; a.target = '_blank'; a.rel = 'noopener noreferrer'; row.append(a); }
  }
  (globalThis.window?.SecondBrainViews?.clear($('post-generation')), $('post-generation').replaceChildren());
  const imageStates = {source_only: '記事画像のURL参照のみ（画像なしは本文のみ）', ready: '画像保存済み', disabled: '画像生成の対象外またはOFF', skipped_probability: '画像抽選の対象外（文章のみ）', budget_exhausted: '画像の全体上限に到達', failed: '画像生成または保存に失敗', budget_stopped: '月額予算により画像生成を停止'};
  article($('post-generation'), 'モデル：' + (p.model || '記録なし'), '画像：' + (imageStates[p.imageState] || p.imageState || '状態の記録なし'), '投稿ID：' + p.id);
  if (p.usage && (p.usage.input_tokens !== undefined || p.usage.output_tokens !== undefined)) {
    article($('post-generation'), '本文のトークン使用量', '入力：' + (p.usage.input_tokens ?? '未記録') + ' ／ 出力：' + (p.usage.output_tokens ?? '未記録'));
  }
  for (const [label, usage] of [['本文・検索の使用量', p.usage], ['画像の使用量', p.imageUsage]]) {
    const details = document.createElement('details'); const summary = document.createElement('summary'); summary.textContent = label;
    const pre = document.createElement('pre'); pre.textContent = usage && Object.keys(usage).length ? JSON.stringify(usage, null, 2) : '使用量の記録はありません。';
    details.append(summary, pre); $('post-generation').append(details);
  }
  (globalThis.window?.SecondBrainViews?.clear($('post-images')), $('post-images').replaceChildren());
  const sources = p.sources || [];
  const articleOnly = p.imageState === 'source_only' || sources.some(s => s.imageURL || /^(news-|feed-|web-|weekly-)/.test(s.id || ''));
  if (articleOnly) {
    const seen = new Set();
    for (const source of sources) {
      const value = safeSourceURL(source.imageURL);
      if (!value || seen.has(value) || seen.size >= 4) continue;
      const parsed = new URL(value);
      if ((parsed.port && parsed.port !== '443') || !parsed.hostname.includes('.') || /^[0-9.]+$/.test(parsed.hostname) || /\.(local|localhost|internal|test|invalid)$/.test(parsed.hostname)) continue;
      seen.add(value);
      const slot = document.createElement('figure');
      const img = document.createElement('img'); img.alt = '記事の画像（参照）'; img.referrerPolicy = 'no-referrer';
      const caption = document.createElement('figcaption'); caption.textContent = source.title || '記事の画像（参照）';
      const url = safeSourceURL(source.url);
      if (url) { const link = document.createElement('a'); link.href = url; link.textContent = '出典を開く'; link.target = '_blank'; link.rel = 'noopener noreferrer'; caption.append(link); }
      img.onerror = () => { if (request !== postRequest) return; slot.remove(); if (!$('post-images').children.length) $('post-image-status').textContent = '画像なし（本文のみ）'; };
      slot.append(img, caption); $('post-images').append(slot); img.src = value;
    }
    $('post-image-status').textContent = seen.size ? '記事画像をURL参照で表示します。' : '画像なし（本文のみ）';
    if (!$('post-dialog').open) $('post-dialog').showModal();
    return;
  }
  const images = (p.images || []).slice(0, 4);
  $('post-image-status').textContent = images.length ? images.length + '枚。認証付きで取得します。' : '保存された生成画像はありません。';
  if (!$('post-dialog').open) $('post-dialog').showModal();
  await Promise.all(images.map(async (metadata, ordinal) => {
    const slot = document.createElement('figure'); $('post-images').append(slot);
    const fetchImage = async () => {
      slot.replaceChildren(); const caption = document.createElement('figcaption'); caption.textContent = (ordinal + 1) + '枚目を読み込んでいます…'; slot.append(caption);
      try {
        const data = await (window.SecondBrainPersonaCache?.image ? window.SecondBrainPersonaCache.image(p.id + ':' + metadata.index, metadata.sha256, () => api('/v1/post-images/' + encodeURIComponent(p.id) + '/' + metadata.index)) : api('/v1/post-images/' + encodeURIComponent(p.id) + '/' + metadata.index));
        if (request !== postRequest || !$('post-dialog').open) return;
        if (!data.jpeg || (metadata.sha256 && data.sha256 !== metadata.sha256)) throw new Error('画像の整合性を確認できませんでした。');
        const img = document.createElement('img'); img.alt = (p.personaName || 'AI') + 'の投稿画像 ' + (ordinal + 1); img.src = 'data:image/jpeg;base64,' + data.jpeg;
        caption.textContent = (ordinal + 1) + '枚目'; slot.replaceChildren(img, caption);
      } catch (error) {
        if (request !== postRequest || !$('post-dialog').open) return;
        caption.textContent = (ordinal + 1) + '枚目：' + (error.message || '取得できませんでした。');
        const retry = document.createElement('button'); retry.type = 'button'; retry.textContent = '画像を再取得'; retry.addEventListener('click', fetchImage); slot.replaceChildren(caption, retry);
      }
    };
    await fetchImage();
  }));
}
function jobResult(job) {
  if (['posted', 'article'].includes(job.state)) return 'success';
  if (['skipped', 'repeated', 'cancelled', 'budget_stopped'].includes(job.state)) return 'skipped';
  return job.state;
}
function jobReason(job) {
  if (job.state === 'budget_stopped') return budgetReason(job.errorCode);
  if (job.state === 'posted') return '投稿を保存しました。';
  if (job.state === 'article') return 'ブログ記事を保存しました。';
  if (job.state === 'repeated') return '過去の発言と類似しているため見送りました。';
  if (job.state === 'skipped') {
    const reasons = {preflight_unchanged_sources: '参照情報や設定に変化がないため、AIを呼び出す前に見送りました。今回の検索・本文・画像生成APIは消費していません。',
      skip_no_new_topic: 'AIが新しい話題を見つけられず、今回は投稿しませんでした。',
      skip_insufficient_sources: 'AIが投稿の根拠となる情報を十分に確認できず、今回は投稿しませんでした。',
      skip_repeated_topic: 'AIが過去と同じ話題になると判断し、今回は投稿しませんでした。',
      skip_youtube_no_eligible_video: '公開時間・再生数・タイトル条件に合う未紹介のYouTube動画が確認できないため、投稿しませんでした。',
      skip_empty_body: 'AIが本文を空欄で返したため、投稿しませんでした。話題や根拠が不足した場合は見送る指示ですが、今回の具体的な理由は返されませんでした。'};
    return reasons[job.errorCode] || '今回は投稿されませんでした。この処理では話題や根拠が不足するとAIが見送ることがあります。過去の記録には理由が残っていないため、今回の原因は特定できません。';
  }
  if (job.state === 'cancelled') return '生成中に自動投稿が停止、または設定が変更されたため中止しました。';
  if (job.state === 'running') return '完了結果がまだ記録されていません。長時間続く場合はタイムアウトの可能性があります。';
  const errors = {ai_output_limit: 'AIの生成量が上限に達し、回答が完成しませんでした。出力上限や生成指示の調整が必要です。',
    ai_content_filter: 'AIサービスの安全性フィルターにより生成が完了しませんでした。',
    ai_incomplete: 'AIサービスで生成が完了しませんでした。',
    ai_refusal: 'AIサービスが回答を拒否したため、投稿できませんでした。',
    ai_empty_response: 'AIサービスから本文を含む応答が届きませんでした。話題不足による見送りとは別の生成失敗です。',
    'AI接続エラー HTTP 429': 'AIサービスの利用制限により接続できませんでした。利用枠や混雑状況を確認してください。',
    'AI接続がタイムアウトまたは失敗しました': 'AIサービスとの通信がタイムアウト、または接続に失敗しました。',
    HTTPError: '外部APIがエラーを返しました。', URLError: '外部APIに接続できませんでした。',
    TimeoutError: '外部APIとの通信がタイムアウトしました。', ReadTimeoutError: '通信の応答が時間内に届きませんでした。',
    ClientError: 'AWSの処理でエラーが発生しました。', TransactionCanceledException: '保存時の競合または条件不一致で処理できませんでした。',
    'AIの応答形式が不正です': 'AIの応答が必要な形式ではありませんでした。',
    '重複投稿です': '同じ内容の投稿がすでに保存されています。'};
  if (job.state === 'failed') return errors[job.errorCode] || '処理に失敗しました。詳細は下の記録を確認してください。';
  return 'この結果についての説明は記録されていません。';
}
function renderJobs() {
  const selectedPersona = $('job-persona').value, selectedResult = $('job-result').value;
  const people = new Map(state.personas.map(p => [p.id, p.name]));
  for (const j of state.jobs) if (j.personaId && !people.has(j.personaId)) people.set(j.personaId, '現在の一覧にいない人物（' + j.personaId.slice(0, 8) + '）');
  (globalThis.window?.SecondBrainViews?.clear($('job-persona')), $('job-persona').replaceChildren());
  const all = document.createElement('option'); all.value = ''; all.textContent = 'すべてのAI'; $('job-persona').append(all);
  for (const [id, name] of [...people].sort((a,b) => a[1].localeCompare(b[1], 'ja'))) {
    const option = document.createElement('option'); option.value = id; option.textContent = name; $('job-persona').append(option);
  }
  $('job-persona').value = people.has(selectedPersona) ? selectedPersona : '';
  const jobs = [...state.jobs].sort((a,b) => (b.createdAt || '').localeCompare(a.createdAt || ''));
  const filtered = jobs.filter(j => (!$('job-persona').value || j.personaId === $('job-persona').value) && (!selectedResult || jobResult(j) === selectedResult));
  (globalThis.window?.SecondBrainViews?.clear($('jobs')), $('jobs').replaceChildren());
  article($('jobs'), '実行', filtered.length + '件');
  for (const [result, label] of Object.entries({success:'成功',failed:'失敗',skipped:'見送り・中止',running:'処理中'}))
    article($('jobs'), label, filtered.filter(j => jobResult(j) === result).length + '件');
  const other = filtered.filter(j => !['success','failed','skipped','running'].includes(jobResult(j))).length;
  if (other) article($('jobs'), 'その他・未確認', other + '件');
  $('job-range').textContent = '保存されている実行記録 全' + state.jobs.length + '件（保持期間90日）' + (state.jobsCheckedAt ? ' · 更新 ' + date(state.jobsCheckedAt) : '');
  $('more-jobs').hidden = !state.jobCursor;
}
function acceptJobs(data, append = false) {
  state.jobs = [...new Map([...(append ? state.jobs : []), ...data.items].map(j => [j.id || j.sk, j])).values()];
  state.jobCursor = data.cursor; state.jobsCheckedAt = new Date().toISOString(); renderJobs();
}
async function loadJobs(append = false) {
  $('job-range').textContent = '全体を集計中…';
  const data = await fetchAllStatistics('/v1/jobs');
  acceptJobs(data, append);
}
let operationCheckedAt = null;
function operationPending() {
  $('operation-checked').textContent = operationCheckedAt ? '更新を試みています。表示中の情報は ' + date(operationCheckedAt) + ' 取得時点です。更新に失敗した場合は再度お試しください。' : '状況を取得しています。取得に失敗した場合は「状況を更新」を押してください。';
}
function renderOperations(data) {
  const o = data.operations;
  if (!o) throw new Error('運用状況を取得できませんでした。');
  operationCheckedAt = o.checkedAt;
  $('operation-budget').textContent = o.budget?.warning && !o.budget.stopped ? '月額予算の' + o.budget.settings.warningPercent + '%以上を使用しています。費用・使用量で確認してください。' : '';
  $('attempts').textContent = (data.today.attempts || 0) + ' / ' + data.settings.dailyLimit;
  $('posted').textContent = String(data.today.posted || 0);
  $('operation-checked').textContent = '取得日時：' + date(o.checkedAt) + ' · 担当 ' + o.activePersonaCount + '人';
  const reasons = {disabled: '設定で自動投稿がOFFになっています。', quiet_hours: '夜間休止中です（日本時間2〜8時）。',
    missing_key: 'OpenAI APIキーが未登録です。', no_persona: '自動投稿を担当するAIがいません。',
    daily_limit: '本日の試行上限に達しました。日本時間の日付変更後に再開対象になります。',
    persona_rest: '今回の担当者が休止中です。' + (o.restUntil ? ' 休止期限：' + date(o.restUntil) : '')};
  $('operation-state').textContent = o.running ? '処理中の実行があります' : o.reasons.length ? '停止・休止中' : '次の実行枠を待っています';
  document.querySelector('.operation-dashboard').dataset.state = o.reasons.length ? 'attention' : 'ready';
  $('activity').textContent = o.running ? '処理中' : o.reasons.length ? '停止・休止中' : '実行待ち';
  $('operation-reasons').textContent = o.reasons.map(r => reasons[r] || (r.startsWith('monthly_budget_') ? budgetReason(r) : r)).join('\n') || '設定上、生成を妨げる条件はありません。定期実行は5分ごとです。';
  $('operation-success').textContent = o.lastSuccess ? date(o.lastSuccess.createdAt) + '\n' + (o.lastSuccess.personaName || '人物名不明') + ' · ' + (o.lastSuccess.kind === 'article' ? 'ブログ記事' : '投稿') : '保存済みの投稿・記事はまだありません。';
  const errorLabels = {HTTPError: '外部APIがエラーを返しました。', URLError: '外部APIに接続できませんでした。',
    TimeoutError: '外部APIとの通信がタイムアウトしました。', ReadTimeoutError: '通信の応答が時間内に届きませんでした。',
    ClientError: 'AWSの処理でエラーが発生しました。', Invalid: '生成結果または設定の検証に失敗しました。'};
  const e = o.lastError;
  $('operation-error').textContent = e ? date(e.finishedAt || e.createdAt) + '\n' + (e.personaName || '人物名不明') + '\n' + (errorLabels[e.errorCode] || '処理に失敗しました。実行履歴を確認してください。') + (e.errorCode ? '\n記録：' + e.errorCode : '') : '確認した履歴内にエラーはありません。';
  $('operation-history').textContent = '確認範囲：実行履歴' + o.historyCount + '件' + (o.historyOldestAt ? '（' + date(o.historyOldestAt) + '以降）' : '') + '。' + (o.historyTruncated ? '取得上限に達したため、それ以前は未確認です。' : '保存されている履歴を確認済みです（保持期間90日）。') + (e ? ' 過去の失敗記録であり、現在も失敗中とは限りません。' : '');
}
async function refreshOperations() {
  operationPending();
  try { renderOperations(await api('/v1/status?operations=1')); }
  catch (error) { $('operation-checked').textContent = '更新できませんでした。' + (operationCheckedAt ? '表示中は ' + date(operationCheckedAt) + ' 取得時点の情報です。' : '状態は未確認です。'); throw error; }
}
// 保存済みの相対パスから表示用の階層を作る。同期元のパス・IDは変更しない。
function documentTree(documents) {
  const root = {folders: new Map(), documents: [], count: 0};
  for (const d of documents) {
    const parts = String(d.sourcePath || '').split('/').filter(Boolean);
    parts.pop();
    let node = root; node.count++;
    for (const name of parts) {
      if (!node.folders.has(name)) node.folders.set(name, {folders: new Map(), documents: [], count: 0});
      node = node.folders.get(name); node.count++;
    }
    node.documents.push(d);
  }
  return root;
}
const openDocumentFolders = new Set();
function renderDocumentFolders() {
  const query = $('document-search').value.trim().toLocaleLowerCase('ja');
  const matching = state.documents.filter(d => [d.title, d.sourcePath,
    ...state.personas.filter(p => (p.documentIds || []).includes(d.id)).map(p => p.name)
  ].join(' ').toLocaleLowerCase('ja').includes(query));
  const tree = documentTree(matching);
  const totals = documentTree(state.documents);
  if (globalThis.window?.SecondBrainViews) {
    $('document-count').textContent=query?`表示 ${matching.length}件 ／ 全 ${state.documents.length}件`:`${state.documents.length}件`;
    globalThis.window?.SecondBrainViews.documents($('documents'),{tree,totals,query,folders:openDocumentFolders,details:openDocumentDetails,people:state.personas,date,actor:documentActor,open:openPersona,
      toggleFolder:(key,value)=>{if(!$('document-search').value.trim())value?openDocumentFolders.add(key):openDocumentFolders.delete(key);},toggleDetail:(key,value)=>value?openDocumentDetails.add(key):openDocumentDetails.delete(key),
      remove:(source,d)=>runFrom(source,async()=>{if(confirm(`${d.title}を参照対象から外しますか？ 過去の投稿に保存した抜粋は残ります。`)){await api('/v1/documents/'+d.id,'DELETE',{revision:d.revision});try{await load();return '参照対象から外しました。';}catch{return '参照対象からは外しましたが、一覧を更新できませんでした。「最新に更新」で確認してください。';}}})});return;
  }
  const list = $('documents'); list.replaceChildren();
  $('document-count').textContent = query ? `表示 ${matching.length}件 ／ 全 ${state.documents.length}件` : `${state.documents.length}件`;
  function render(parent, node, total, path) {
    for (const [name, child] of [...node.folders].sort(([a], [b]) => a.localeCompare(b, 'ja'))) {
      const key = path + '/' + name;
      const folder = document.createElement('details'); folder.className = 'document-folder';
      folder.open = Boolean(query) || openDocumentFolders.has(key);
      const heading = document.createElement('summary');
      const count = total.folders.get(name).count;
      heading.textContent = name + '（' + (query ? child.count + ' / ' + count : count) + '件）';
      folder.append(heading);
      folder.addEventListener('toggle', () => {
        if (!folder.isConnected || query || $('document-search').value.trim()) return;
        if (folder.open) openDocumentFolders.add(key); else openDocumentFolders.delete(key);
      });
      const content = document.createElement('div'); content.className = 'document-folder-content list';
      render(content, child, total.folders.get(name), key); folder.append(content); parent.append(folder);
    }
    for (const d of [...node.documents].sort((a,b) => String(a.title).localeCompare(String(b.title), 'ja'))) renderDocumentRow(parent, d);
  }
  render(list, tree, totals, '');
  if (!matching.length) { const empty = document.createElement('p'); empty.textContent = query ? '一致する資料はありません。' : '参照資料はまだありません。'; list.append(empty); }
}
const openDocumentDetails = new Set();
function renderDocumentRow(parent, d) {
    const card = article(parent, d.title, '', date(d.updatedAt));
    const count = document.createElement('p'); count.className = 'help';
    count.textContent = '参照を許可：' + state.personas.filter(p => (p.documentIds || []).includes(d.id)).length + '人'; card.append(count);
    const row = document.createElement('details'); row.open = openDocumentDetails.has(d.id);
    row.addEventListener('toggle', () => { if (!row.isConnected) return; if (row.open) openDocumentDetails.add(d.id); else openDocumentDetails.delete(d.id); });
    const summary = document.createElement('summary'); summary.textContent = '詳細・参照設定'; row.append(summary);
    const path = document.createElement('p'); path.textContent = d.sourcePath + ' · 版' + d.revision; row.append(path); card.append(row);
    const provenance = document.createElement('p'); provenance.className = 'meta';
    provenance.textContent = '作成者（登録者）：' + documentActor(d.createdBy, d.createdVia) + ' · 作成日時：' + (d.createdAt ? date(d.createdAt) : '未記録') +
      '\n更新者：' + documentActor(d.updatedBy, d.updatedVia); row.append(provenance);
    const permitted = state.personas.filter(p => (p.documentIds || []).includes(d.id));
    const people = document.createElement('div'); people.className = 'document-people';
    const label = document.createElement('p'); label.className = 'help'; label.textContent = '参照を許可：' + permitted.length + '人'; people.append(label);
    if (!permitted.length) { const empty = document.createElement('p'); empty.className = 'help'; empty.textContent = '許可したAIはいません。'; people.append(empty); }
    for (const persona of permitted) {
      const control = document.createElement('button'); control.type = 'button'; control.className = 'document-persona'; control.textContent = persona.name;
      control.title = persona.name + 'の参照設定を開く'; control.addEventListener('click', () => openPersona(persona)); people.append(control);
    }
    row.append(people);
    button(row, '参照対象から外す', async () => { if (confirm(`${d.title}を参照対象から外しますか？ 過去の投稿に保存した抜粋は残ります。`)) { await api('/v1/documents/' + d.id, 'DELETE', { revision: d.revision });
      try { await load(); return '参照対象から外しました。'; } catch { return '参照対象からは外しましたが、一覧を更新できませんでした。「最新に更新」で確認してください。'; } } });
}

let publicFeedSettings = null;
async function loadPublicFeeds() {
  const view = await api('/v1/public-feeds');
  publicFeedSettings = view;
  renderPublicFeeds();
}
function renderPublicFeeds() {
  const view = publicFeedSettings;
  if (!view) return;
  const sources = view.sources || [];
  const usable = sources.filter(s => !s.stale && s.state === 'ok' && s.items.length);
  $('public-feed-status').textContent = `${view.enabled ? '有効' : '停止中'} · 登録${sources.length}件 · 確認期限内の配信${usable.length}件 · 記事${sources.reduce((sum, source) => sum + source.items.length, 0)}件`;
  $('public-feed-toggle').textContent = view.enabled ? '共有取得を停止' : '共有取得を有効にする';
  (globalThis.window?.SecondBrainViews?.clear($('public-feed-list')), $('public-feed-list').replaceChildren());
  const query = $('public-feed-search').value.trim().toLocaleLowerCase('ja');
  const issuesOnly = $('public-feed-issues-only').checked;
  const visible = sources.filter(source => (!issuesOnly || source.state === 'failed' || source.state === 'cached' || source.stale) &&
    [source.name, ...source.items.map(item => item.title)].join(' ').toLocaleLowerCase('ja').includes(query));
  $('public-feed-visible-count').textContent = '表示 ' + visible.length + '配信 ／ 全 ' + sources.length + '配信';
  if (globalThis.window?.SecondBrainViews) {globalThis.window?.SecondBrainViews.publicFeeds($('public-feed-list'),{sources:visible,query,date});return;}
  if (!visible.length) { const empty = document.createElement('p'); empty.textContent = '条件に一致する配信はありません。'; $('public-feed-list').append(empty); }
  for (const source of visible) {
    const card = document.createElement('details'); card.className = 'list-item';
    const title = document.createElement('summary'); title.textContent = source.name + '（' + source.items.length + '件） · ' + (source.state === 'cached' ? '前回の資料を利用中（再取得は失敗）' : source.state === 'waitingKey' ? 'appID待ち・休止中' : source.state === 'failed' ? '取得失敗' : source.stale ? '期限切れ' : source.state === 'ok' ? '取得成功' : '未取得'); card.open = Boolean(query); card.append(title);
    const status = document.createElement('p');
    status.textContent = `${source.state === 'cached' ? '前回の資料を利用中（再取得は失敗）' : source.state === 'waitingKey' ? 'appID待ち・休止中' : source.state === 'failed' ? '取得失敗' : source.state === 'ok' ? '取得成功' : '未取得'} · ${source.stale ? '確認期限切れ' : '確認期限内'} · ${source.items.length ? source.items.length + '件' : '対象期間の情報なし'} · 確認 ${source.checkedAt ? date(source.checkedAt) : '未確認'} · ${source.intervalSeconds / 3600}時間間隔`;
    card.append(status);
    for (const item of source.items) {
      const row = document.createElement('p');
      const link = document.createElement('a');
      // 保存済みURLも表示時に検証する。原文は別タブで開く。
      try { const url = new URL(item.url); if (url.protocol !== 'https:' || url.username || url.password || !source.hosts.includes(url.hostname)) continue; link.href = url.href; } catch { continue; }
      link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = item.title;
      row.append(link, document.createTextNode(' · 発表 ' + date(item.publishedAt))); card.append(row);
    }
    $('public-feed-list').append(card);
  }
}
function renderPersonaCards() {
  if (globalThis.window?.SecondBrainViews) {
    globalThis.window?.SecondBrainViews.personas($('personas'),{items:state.personas,title:personaTitle,introduction:personaIntroduction,genres:personaGenres,attach:attachPersonaIcon,profile:id=>window.SecondBrainNavigation.profile(id),edit:openPersona,follow:p=>window.SecondBrainWorkspace.createFollowButton(p,()=>{},true)});return;
  }
  if (personaIconObserver) personaIconObserver.disconnect();
  personaIconQueue.length = 0;
  (globalThis.window?.SecondBrainViews?.clear($('personas')), $('personas').replaceChildren());
  for (const p of state.personas) {
    const card = document.createElement('article'); card.dataset.search = [p.name, p.role, p.topics, personaTitle(p), personaIntroduction(p)].filter(Boolean).join(' '); card.className = 'persona-card';
    const avatar = document.createElement('button'); avatar.type='button'; avatar.setAttribute('aria-label',p.name+'のプロフィールを開く'); avatar.addEventListener('click',()=>window.SecondBrainNavigation.profile(p.id)); avatar.className = 'persona-avatar'; avatar.textContent = Array.from(p.name || '？')[0];
    attachPersonaIcon(avatar, p);
    if (!p.icon && p.iconData && /^[A-Za-z0-9+/=\r\n]+$/.test(p.iconData)) {
      const image = document.createElement('img'); image.src = 'data:image/jpeg;base64,' + p.iconData; image.alt = ''; image.loading = 'lazy';
      image.addEventListener('error', () => image.remove()); avatar.append(image);
    }
    const title = document.createElement('strong'); title.title = p.name;
    const name = document.createElement('button'); name.type='button'; name.setAttribute('aria-label',p.name+'のプロフィールを開く'); name.addEventListener('click',()=>window.SecondBrainNavigation.profile(p.id)); name.className = 'persona-name'; name.textContent = p.name;
    const role = document.createElement('span'); role.className = 'persona-role';
    role.textContent = '＠' + personaTitle(p); role.title = p.role || role.textContent;
    const intro = document.createElement('span'); intro.className = 'persona-intro'; intro.textContent = personaIntroduction(p); intro.title = intro.textContent;
    title.append(name);
    const genres = document.createElement('span'); genres.className = 'persona-genres'; genres.textContent = personaGenres(p).map(t => '#' + t).join(' ');
    card.dataset.genres = JSON.stringify(personaGenres(p));card.dataset.personaId=p.id;
    const actions=document.createElement('div'); actions.className='persona-card-actions';
    actions.append(window.SecondBrainWorkspace.createFollowButton(p,()=>{},true));
    const edit=document.createElement('button'); edit.type='button'; edit.className='persona-edit'; edit.textContent='設定'; edit.setAttribute('aria-label',p.name+'の設定を編集'); edit.addEventListener('click',()=>openPersona(p));
    edit.disabled = Boolean(p.cachedDisplayOnly); actions.append(edit);
    card.append(avatar, title, genres, actions);
    $('personas').append(card);
  }
}
let loadVersion = 0;
let personaDisplayRequest = 0;
async function loadPersonaDisplay() {
  const version = ++personaDisplayRequest;
  const generation = window.SecondBrainPersonaCache?.generation();
  const followVersion = window.SecondBrainWorkspace?.followVersion?.();
  const data = await api('/v1/personas?assets=1');
  if (version !== personaDisplayRequest || generation !== window.SecondBrainPersonaCache?.generation()) return data;
  if (window.SecondBrainWorkspace?.acceptPersonas) window.SecondBrainWorkspace.acceptPersonas(data.items, followVersion);
  else state.personas = data.items;
  window.SecondBrainPersonaCache?.save(data.items);
  window.SecondBrainWorkspace?.syncPersonas?.();
  renderPersonaCards(); renderPersonaGenres();
  if (!personaFiltersRestored) { restorePersonaListFilters(); personaFiltersRestored = true; }
  filterList('personas', 'persona-search');
  return data;
}
async function load({ reusePersonas = false } = {}) {
  const version = ++loadVersion;
  const generation = window.SecondBrainPersonaCache?.generation();
  const followVersion = window.SecondBrainWorkspace?.followVersion();
  operationPending();
  const [status, personas, documents, jobs, audit] = await Promise.all(['/v1/status?operations=1', '/v1/personas?assets=1', '/v1/documents', '/v1/jobs', '/v1/audit'].map(p => p === '/v1/personas?assets=1' ? reusePersonas ? Promise.resolve({items:state.personas}) : loadPersonaDisplay() : ['/v1/jobs','/v1/audit'].includes(p) ? fetchAllStatistics(p) : api(p)));
  if (version !== loadVersion || generation !== window.SecondBrainPersonaCache?.generation()) return;
  personaCheckedAt = Date.now();
  window.SecondBrainWorkspace?.acceptPersonas(personas.items, followVersion);
  if (!window.SecondBrainWorkspace) state.personas = personas.items;
  window.SecondBrainPersonaCache?.save(personas.items);
  renderPersonaCards(); renderPersonaGenres(); filterList('personas', 'persona-search');
  renderOperations(status);
  const costs = await api('/v1/costs');
  renderCosts(costs);
  await loadUsage().catch(() => {});
  await loadMonthlyBudget().catch(() => {});
  await loadPublicFeeds();
  state.news = await api('/v1/news');
  $('news-status').textContent = `${state.news.enabled ? '有効' : '停止中'} · 記事${state.news.itemCount}件 · 最終確認 ${state.news.lastCheckedAt ? date(state.news.lastCheckedAt) : '未取得'} · ${state.news.state === 'ok' ? '取得成功' : state.news.state === 'failed' ? '取得失敗（次回再確認）' : '確認待ち'}`;
  $('news-toggle').textContent = state.news.enabled ? 'ニュース取得を停止' : 'ニュース取得を有効にする';
  if (version !== loadVersion || generation !== window.SecondBrainPersonaCache?.generation()) return;
  state.settings = status.settings; state.documents = documents.items; window.SecondBrainWorkspace?.syncPersonas?.();
  $('attempts').textContent = `${status.today.attempts || 0} / ${status.settings.dailyLimit}`;
  $('posted').textContent = String(status.today.posted || 0);
  $('enabled').checked = status.settings.enabled; $('daily-limit').value = status.settings.dailyLimit;
  (globalThis.window?.SecondBrainViews?.clear($('model')), $('model').replaceChildren());
  for (const model of status.models) { const option = document.createElement('option'); option.value = model; option.textContent = model; $('model').append(option); }
  if (status.settings.model) $('model').value = status.settings.model;
  $('key-status').textContent = status.keyConfigured ? 'キー登録済み（接続確認は生成履歴をご確認ください）' : 'APIキーが未登録です';
  $('persona-count').textContent = `${state.personas.length}人`;
  $('document-count').textContent = `${state.documents.length}件`;
  renderPersonaCards();
  acceptJobs(jobs);
  (globalThis.window?.SecondBrainViews?.clear($('audit')), $('audit').replaceChildren());
  const changes = new Map();
  for (const a of audit.items) changes.set(a.action, (changes.get(a.action) || 0) + 1);
  article($('audit'), '設定変更', audit.items.length + '件');
  for (const [action, count] of changes) article($('audit'), action, count + '件');
  renderPersonaGenres();
  if(!personaFiltersRestored) {restorePersonaListFilters();personaFiltersRestored=true;}
  filterList('personas', 'persona-search'); renderDocumentFolders();
  if (!$('persona-dialog').open) renderSourceSettings();
  await loadPosts();
}
$('login').addEventListener('click', event => runFrom(event.currentTarget, login));
$('logout').addEventListener('click', event => {
  if (!closePersona() || !(window.SecondBrainLearning?.canLeave() ?? true)) return;
  window.SecondBrainLearning?.reset();
  return runFrom(event.currentTarget, async () => {
  try { window.SecondBrainPersonaCache?.clear(); personaIconCache.clear(); await window.SecondBrainAuth.logout(); }
  finally { showLogin(); }
  location.assign(`${config.loginDomain}/logout?${new URLSearchParams({ client_id: config.clientId, logout_uri: config.redirectUri })}`);
}); });
$('settings-form').addEventListener('submit', event => { event.preventDefault(); runFrom(event.currentTarget, async () => {
  await api('/v1/settings', 'PUT', { enabled: $('enabled').checked, dailyLimit: Number($('daily-limit').value), model: $('model').value, revision: state.settings.revision }); await load();
}); });
$('stop').addEventListener('click', event => runFrom(event.currentTarget, async () => { await api('/v1/settings', 'PUT', { ...state.settings, enabled: false }); await load(); }));
$('secret-form').addEventListener('submit', event => { event.preventDefault(); runFrom(event.currentTarget, async () => {
  const key = $('api-key').value; await api('/v1/secret', 'PUT', { key }); $('api-key').value = ''; await load();
}); });
$('new-persona').addEventListener('click', newPersona);
$('persona-form').addEventListener('submit', event => { event.preventDefault(); runFrom(event.currentTarget, async () => {
  const existing = state.personas.find(p => p.id === $('persona-id').value);
  if ($('persona-id').value && !existing) throw new Error('このAIが一覧に見つかりません。入力は保持しています。一覧を更新して確認してください。');
  const saved = await api('/v1/personas/' + (existing ? existing.id : personaCreateID), 'PUT', { name: $('persona-name').value, headerTemplateId: $('persona-header-template').value, displayTitle: $('persona-title').value.trim(), introduction: $('persona-introduction').value.trim(), generateImages: $('persona-images-enabled').checked, imageCount: Number($('persona-image-count').value), instructions: $('persona-instructions').value, topics: $('persona-topics').value, enabled: $('persona-enabled').checked, documentIds: Array.from($('persona-documents').querySelectorAll('input:checked'), input => input.value), externalSearchEnabled: $('persona-search-enabled').checked, externalSearchMode: $('persona-search-mode').value, youtubeSettings: { ...(existing?.youtubeSettings || {}), channelIds: $('persona-youtube-channels').value.split(/[\s,、]+/).filter(Boolean), maxAgeHours: Number($('persona-youtube-age').value), minViews: Number($('persona-youtube-views').value), includeTerms: $('persona-youtube-include').value.split('\n').map(t => t.trim()).filter(Boolean), excludeTerms: $('persona-youtube-exclude').value.split('\n').map(t => t.trim()).filter(Boolean) }, imageSelectionPolicy: $('persona-image-policy').value, imageSelectionInstructions: $('persona-image-instructions').value, externalSearchTopics: $('persona-search-topics').value, externalSearchDomains: $('persona-search-domains').value.split(/[\s,、]+/).filter(Boolean), revision: personaEditingRevision });
  if (existing) Object.assign(existing, saved); else state.personas.push(saved);
  window.SecondBrainPersonaCache?.save(state.personas);
  renderPersonaCards(); renderPersonaGenres(); filterList('personas', 'persona-search');
  personaDrafts.delete($('persona-id').value || '@new');
  $('persona-dialog').close(); personaBaseline = null; $('persona-id').value = '';
  try { await load(); return 'AI設定を保存しました。'; } catch { return 'AI設定は保存済みです。一覧の更新に失敗しました。「最新に更新」で確認してください。'; }
}); });
let documentImportPlan = [];
let documentImportGeneration = 0;
function renderDocumentImportPlan() {
  const list = $('document-import-list'); list.replaceChildren();
  if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.importPlan(list,documentImportPlan);
  for (const item of (globalThis.window?.SecondBrainViews?[]:documentImportPlan)) {
    const row = document.createElement('li');
    row.textContent = item.file.name + ' · ' + (item.existing ? '更新（直下の同名資料）' : '新規（直下）') + ' · ' +
      ({pending:'未保存',saved:'保存済み',failed:'失敗・再試行できます'}[item.status]) + (item.error ? '：' + item.error : '');
    list.append(row);
  }
  $('document-import-preview').hidden = !documentImportPlan.length;
  $('document-import-confirm').disabled = !documentImportPlan.some(item => item.status !== 'saved');
  $('document-import-confirm').textContent = documentImportPlan.some(item => item.status === 'failed') ? '未完了の資料を再試行' : 'この内容で取り込む';
}
async function prepareDocumentImport(files) {
  const generation = ++documentImportGeneration;
  const plan = []; const names = new Set();
  for (const file of files) {
    if (!file.size || file.size > 150000 || !/\.(md|txt|markdown)$/i.test(file.name)) throw new Error('空でないMarkdown・テキストを150KB以下で指定してください。');
    if (names.has(file.name)) throw new Error('同名のファイルが含まれています。1つずつ選び直してください。');
    names.add(file.name);
    const content = await file.text();
    if (generation !== documentImportGeneration) throw new Error('選択処理を取り消しました。');
    if (!content.trim()) throw new Error(file.name + 'の本文が空です。');
    const existing = state.documents.find(d => d.sourcePath === file.name);
    plan.push({file, content, existing, id: existing ? existing.id : crypto.randomUUID(), status:'pending'});
  }
  if (state.documents.length + plan.filter(item => !item.existing).length > 200) throw new Error('資料の上限200件を超えます。取り込むファイルを減らしてください。');
  documentImportPlan = plan; renderDocumentImportPlan();
  return plan.length + '件の取り込み内容を確認してください。まだ保存していません。';
}
async function importPreparedDocuments() {
  for (const item of documentImportPlan.filter(item => item.status !== 'saved')) {
    try {
      await api('/v1/documents/' + item.id, 'PUT', {title:item.file.name, sourcePath:item.file.name, content:item.content, revision:item.existing ? item.existing.revision : 0});
      item.status = 'saved'; item.error = '';
    } catch (error) { item.status = 'failed'; item.error = error.message; renderDocumentImportPlan(); break; }
    renderDocumentImportPlan();
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  const saved = documentImportPlan.filter(item => item.status === 'saved').length;
  const remaining = documentImportPlan.length - saved;
  let result = '保存済み ' + saved + '件 ／ 全 ' + documentImportPlan.length + '件。' + (remaining ? '未完了 ' + remaining + '件。内容を確認して再試行できます。' : '取り込みが完了しました。');
  try { await load(); } catch { result += ' 一覧の更新に失敗しました。保存済みの資料は残っています。「最新に更新」で確認してください。'; }
  return result;
}
$('documents-input').addEventListener('change', event => {
  const files = Array.from(event.currentTarget.files);
  if (!files.length) return;
  runFrom($('document-import-form'), async () => {
    try { return await prepareDocumentImport(files); }
    finally { $('documents-input').value = ''; }
  }).then(() => renderDocumentImportPlan());
});
$('document-import-form').addEventListener('submit', event => {
  event.preventDefault(); runFrom(event.currentTarget, importPreparedDocuments).then(() => renderDocumentImportPlan());
});
$('document-import-cancel').addEventListener('click', () => {
  if (documentImportPlan.some(item => item.status !== 'saved') && !confirm('未保存のファイル選択を取り消しますか？保存済みの資料は削除しません。')) return;
  documentImportPlan = []; renderDocumentImportPlan(); message('ファイル選択を取り消しました。');
});
$('refresh').addEventListener('click', event => runFrom(event.currentTarget, load));
$('more-posts').addEventListener('click', event => runFrom(event.currentTarget, () => loadPosts(true)));
(async () => {
  if (!config) { $('login').disabled = true; message('未デプロイです。IaCの構築後に接続設定が反映されます。'); return; }
  try { await callback(); if (await window.SecondBrainAuth.token()) { window.SecondBrainPersonaCache?.open(await window.SecondBrainAuth.token());
    const cached = window.SecondBrainPersonaCache?.items() || [];
    if (cached.length) { state.personas = cached; renderPersonaCards(); renderPersonaGenres(); filterList('personas', 'persona-search'); }
    $('workspace').hidden = false; $('login-panel').hidden = true; $('logout').hidden = false;
    // ホームと人物は独立に取得し、管理用の全履歴取得を初期表示の前提にしない。
    workspaceBootstrapping = false;
    const primary = window.SecondBrainWorkspace?.refreshIfActive();
    const personaDisplay = loadPersonaDisplay().then(() => true, error => { showWorkspaceLoadError(error); return false; });
    await primary;
    const reusePersonas = await personaDisplay;
    // 人物情報より先に直接プロフィールURLへ到達しても、情報到着後に描画を補う。
    if (reusePersonas && location.hash.startsWith('#/ai/')) await window.SecondBrainWorkspace?.refreshIfActive();
    window.SecondBrainReading?.resume(); window.SecondBrainLearning?.resume();
    await load({reusePersonas}); } }
  catch (error) { showWorkspaceLoadError(error); }
  finally { workspaceBootstrapping = false; window.SecondBrainReading?.resume(); window.SecondBrainLearning?.resume(); }
})();

// 表示切替と絞り込みは端末内のみで行い、設定を送信しない。
function filterList(listId, inputId) {
  const query = $(inputId).value.trim().toLocaleLowerCase('ja');
  const genre = listId === 'personas' ? $('persona-genre')?.value || '' : '';
  const followingOnly=Boolean(listId==='personas' && $('persona-following-only')?.checked);
  for (const row of $(listId).children) {
    row.hidden = !((row.dataset.search || '') + ' ' + row.textContent).toLocaleLowerCase('ja').includes(query) || (Boolean(genre) && !JSON.parse(row.dataset.genres || '[]').includes(genre)) || (followingOnly && !state.personas.find(p=>p.id===row.dataset.personaId)?.followerCount);
  }
  if (listId === 'personas' && $('persona-visible-count')) $('persona-visible-count').textContent = '表示 ' + [...$(listId).children].filter(r => !r.hidden).length + '人 ／ 全 ' + state.personas.length + '人';
}
const panelDescriptions = {
  letters: ['AIレター', ''],
  learn: ['学習', ''],
  blog: ['AIブログ', ''],
  workspace: ['ホーム', ''],
  overview: ['稼働状況・設定', ''],
  people: ['AI', ''],
  usage: ['統計', ''],
  library: ['参照資料', ''],
  timeline: ['投稿管理', ''],
  history: ['実行・変更履歴', ''],
  architecture: ['システム構成', '']
};
function showWorkspacePanel(panelName) {
  if ($('persona-dialog').open && !closePersona()) return false;
  document.querySelectorAll('.operation-result').forEach(notice => notice.textContent = '');
  message(''); latestOperation++;
  const [title, description] = panelDescriptions[panelName];
  $('page-title').textContent = title;
  $('page-description').textContent = description; $('page-description').hidden = !description;
  const eyebrow=document.querySelector?.('.intro .eyebrow');if(eyebrow)eyebrow.hidden=true;
  document.title = title + ' · SecondBrain';
  for (const panel of document.querySelectorAll('.workspace-panel')) panel.hidden = panel.id !== 'panel-' + panelName;
  for (const control of document.querySelectorAll('[data-panel]')) {
    if (control.dataset.panel === panelName) control.setAttribute('aria-current', 'page');
    else control.removeAttribute('aria-current');
  }
}
window.SecondBrainPanels = {show: showWorkspacePanel, canLeave: () => closePersona() && (window.SecondBrainLearning?.canLeave() ?? true)};
$('persona-search').addEventListener('input', changePersonaListFilters);
$('persona-filter-reset').addEventListener('click',resetPersonaListFilters);
$('document-search').addEventListener('input', renderDocumentFolders);

$('upgrade-groups').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  const result = await api('/v1/setup/persona-groups', 'PUT', {});
  await load();
  $('upgrade-groups').textContent = result.changed ? '引き継ぎ完了（個人' + result.created + '人追加）' : '引き継ぎ済み';
}));
$('news-toggle').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  await api('/v1/news/settings', 'PUT', {enabled: !state.news.enabled, revision: state.news.revision});
  await load();
}));
$('news-refresh').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  await api('/v1/news/refresh', 'PUT', {});
  await load();
}));

function renderCosts(costs) {
  window.SecondBrainOperationalLogs?.costs(costs);
  $('cost-value').textContent = costs.amount && costs.state === 'ok' ? costAmount(costs.amount) : costs.state === 'notFetched' ? 'まだ取得していません' : '費用データを取得できません';
  $('cost-details').textContent = (costs.month || '') + ' · AWSアカウント全体（他用途を含む）・外部AI APIを除く。' +
    (costs.checkedAt ? '取得 ' + date(costs.checkedAt) + '。' : '') + '請求確定額ではなく、反映に24時間以上かかる場合があります。保存済みの情報です。費用取得ボタンを押したときだけ照会します。';
  (globalThis.window?.SecondBrainViews?.clear($('cost-services')), $('cost-services').replaceChildren());
  for (const item of costs.services || []) article($('cost-services'), item.name, costAmount(item.amount));
  if (costs.state !== 'ok' && costs.state !== 'notFetched') $('cost-details').textContent += ' Cost Explorerの有効化・請求閲覧権限を確認してください。過去の内訳は最新値ではありません。';
}

$('cost-refresh').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  renderCosts(await api('/v1/costs/refresh', 'PUT', {}));
}));

$('close-persona').addEventListener('click', closePersona);
$('persona-dialog').addEventListener('cancel', event => { event.preventDefault(); closePersona(); });
window.addEventListener('beforeunload', event => {
  if (pendingScopes.has($('document-import-form')) || personaDrafts.size || documentImportPlan.some(item => item.status !== 'saved') || $('persona-dialog').open && (personaBaseline !== personaEditSnapshot() || pendingScopes.has($('persona-form')) || pendingScopes.has($('delete-persona')))) { event.preventDefault(); event.returnValue = ''; }
});
$('delete-persona').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  const p = state.personas.find(item => item.id === $('persona-id').value);
  if (!p) return '削除するAIが見つかりません。一覧を更新して確認してください。';
  if (!confirm(p.name + 'の設定を削除しますか？\n停止だけなら「自動投稿の担当にする」をOFFにして保存してください。\n\n過去の投稿・記事・画像・実行履歴・フォローは残ります。iPhone内のAIは自動で削除されません。同じIDで再登録すると、残っている履歴・フォローが使われます。')) return '削除を取り消しました。';
  await api('/v1/personas/' + p.id, 'DELETE', {revision: p.revision});
  personaDrafts.delete(p.id);
  $('persona-dialog').close(); $('persona-id').value = ''; personaBaseline = null;
  try { await load(); return 'AIの設定を削除しました。過去の投稿・履歴は保持しています。'; }
  catch { return 'AIの設定は削除しましたが、一覧を更新できませんでした。再削除せず「最新に更新」で確認してください。'; }
}));

$('refresh-operations').addEventListener('click', event => runFrom(event.currentTarget, refreshOperations));
$('open-operation-history').addEventListener('click', () => document.querySelector('[data-panel="usage"]').click());

$('job-persona').addEventListener('change', renderJobs);
$('job-result').addEventListener('change', renderJobs);
$('refresh-jobs').addEventListener('click', event => runFrom(event.currentTarget, () => loadJobs()));
$('more-jobs').addEventListener('click', event => runFrom(event.currentTarget, () => loadJobs(true)));
$('persona-history').addEventListener('click', () => {
  const id = $('persona-id').value;
  if (!closePersona()) return;
  document.querySelector('[data-panel="usage"]').click();
  $('job-persona').value = id; $('job-result').value = ''; renderJobs();
});

$('persona-images-enabled').addEventListener('change', () => {
  $('persona-image-count').disabled = !$('persona-images-enabled').checked;
});

$('post-persona').addEventListener('change', renderPosts);
$('close-post').addEventListener('click', () => $('post-dialog').close());
$('post-dialog').addEventListener('close', () => { postRequest++; (globalThis.window?.SecondBrainViews?.clear($('post-images')), $('post-images').replaceChildren()); });

$('persona-document-search').addEventListener('input', filterSourceDocuments);
$('persona-documents-selected-only').addEventListener('change', filterSourceDocuments);

$('public-feed-refresh').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  await api('/v1/public-feeds/refresh', 'PUT', {}); await loadPublicFeeds();
}));
$('public-feed-toggle').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  if (!publicFeedSettings) return;
  await api('/v1/public-feeds/settings', 'PUT', {enabled: !publicFeedSettings.enabled, revision: publicFeedSettings.revision});
  await loadPublicFeeds();
}));

// 復元用ファイルは内容確認までローカルで保持し、確認時に管理APIで検証する。
let selectedPersonaBackup = null, personaRestorePreview = null, backupFileGeneration = 0;
function invalidatePersonaRestore() {
  personaRestorePreview = null; $('restore-preview').hidden = true; (globalThis.window?.SecondBrainViews?.clear($('restore-changes')), $('restore-changes').replaceChildren());
  $('restore-confirm').checked = false; $('restore-personas').disabled = true;
}
async function exportPersonas() {
  const backup = await api('/v1/persona-settings/export');
  const url = URL.createObjectURL(new Blob([JSON.stringify(backup)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url;
  link.download = 'SecondBrain-persona-settings-' + new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}) + '.json';
  document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const backupFieldLabels = {id:'人物ID', name:'名前', instructions:'人物像・口調', topics:'関心・検索語', enabled:'自動投稿の担当',
  displayTitle:'肩書き', introduction:'紹介文', generateImages:'通常投稿の画像生成', imageCount:'生成枚数',
  documentIds:'参照を許可する資料ID', externalSearchEnabled:'外部検索', externalSearchTopics:'公開の検索テーマ',
  imageSelectionPolicy:'記事画像の選び方', imageSelectionInstructions:'記事画像の選別指示', externalSearchDomains:'検索先ドメイン', externalSearchMode:'外部情報の取得方法', youtubeSettings:'YouTube選別設定', accountRole:'アカウントの役割', groupId:'所属グループID',
  newsEntities:'公式ニュース対象', publicFeedSourceIds:'公開情報の参照先', archive:'詳細設定・アイコン'};
function parsePersonaBackup(raw) {
  let backup;
  try { backup = JSON.parse(raw); }
  catch { throw new Error('JSONを読み込めませんでした。ファイルの内容を確認してください。'); }
  if (!backup || backup.format !== 'secondbrain-persona-settings' || backup.version !== 1 || !Array.isArray(backup.personas)) throw new Error('管理画面から書き出したJSONを指定してください。');
  return backup;
}
function backupValue(value) {
  if (value === undefined || value === null) return '未設定';
  if (typeof value === 'boolean') return value ? 'ON' : 'OFF';
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}
function renderPersonaRestore(preview) {
  $('restore-summary').textContent = '新規追加 ' + preview.created + '人 ／ 上書き ' + preview.updated + '人 ／ 変更なし ' + preview.unchanged + '人。復元後は全 ' + preview.totalAfter + '人です。ファイルにない人物は保持します。';
  (globalThis.window?.SecondBrainViews?.clear($('restore-changes')), $('restore-changes').replaceChildren());
  if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.restore($('restore-changes'),{rows:preview.rows,labels:backupFieldLabels,value:backupValue});
  const actions = {create:'新規追加',update:'上書き',unchanged:'変更なし'};
  for (const row of (globalThis.window?.SecondBrainViews?[]:preview.rows)) {
    const details = document.createElement('details'); details.className = 'restore-persona';
    const heading = document.createElement('summary'); heading.textContent = actions[row.action] + '：' + row.name + '（' + row.changes.length + '項目）'; details.append(heading);
    const identity = document.createElement('p'); identity.className = 'meta'; identity.textContent = '人物ID：' + row.id; details.append(identity);
    for (const change of row.changes) {
      const title = document.createElement('h4'); title.textContent = backupFieldLabels[change.field] || change.field; details.append(title);
      const comparison = document.createElement('div'); comparison.className = 'restore-comparison';
      for (const [label, value] of [['現在',change.before],['復元後',change.after]]) {
        const column = document.createElement('div'), name = document.createElement('strong'), pre = document.createElement('pre');
        name.textContent = label; pre.textContent = backupValue(value); column.append(name, pre); comparison.append(column);
      }
      details.append(comparison);
    }
    $('restore-changes').append(details);
  }
  $('restore-preview').hidden = false; $('restore-confirm').checked = false; $('restore-personas').disabled = true;
}
$('export-personas').addEventListener('click', event => runFrom(event.currentTarget, exportPersonas));
$('restore-personas-file').addEventListener('change', async () => {
  const generation = ++backupFileGeneration;
  selectedPersonaBackup = null; invalidatePersonaRestore(); $('preview-personas').disabled = true;
  const file = $('restore-personas-file').files[0];
  if (!file) { $('restore-file-status').textContent = 'JSONを選択してください。'; return; }
  try {
    if (file.size > 3000000) throw new Error('ファイルは3MB以下にしてください。');
    const backup = parsePersonaBackup(await file.text());
    if (generation !== backupFileGeneration) return;
    selectedPersonaBackup = backup; $('preview-personas').disabled = false;
    $('restore-file-status').textContent = file.name + ' · ' + backup.personas.length + '人。まだ復元していません。';
  } catch (error) { if (generation === backupFileGeneration) $('restore-file-status').textContent = error.message; }
});
$('preview-personas').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  const backup = selectedPersonaBackup;
  if (!backup) throw new Error('JSONを選択してください。');
  invalidatePersonaRestore();
  const preview = await api('/v1/persona-settings/preview','POST',{backup});
  if (selectedPersonaBackup !== backup) return;
  personaRestorePreview = {backup, confirmation:{digest:preview.digest,revisions:preview.revisions}, changes:preview.created+preview.updated};
  renderPersonaRestore(preview);
}));
$('restore-confirm').addEventListener('change', () => {
  $('restore-personas').disabled = !$('restore-confirm').checked || !personaRestorePreview?.changes;
});
$('restore-personas').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  const pending = personaRestorePreview;
  if (!pending || !$('restore-confirm').checked || !pending.changes) throw new Error('変更内容を確認してください。');
  try {
    const result = await api('/v1/persona-settings/restore','POST',{backup:pending.backup,confirmation:pending.confirmation});
    invalidatePersonaRestore();
    $('restore-file-status').textContent = '復元しました。新規 ' + result.created + '人・上書き ' + result.updated + '人・変更なし ' + result.unchanged + '人。';
    await load();
  } catch (error) {
    invalidatePersonaRestore();
    throw error;
  }
}));

$('load-personas-text').addEventListener('click', event => runFrom(event.currentTarget, async () => {
  ++backupFileGeneration; selectedPersonaBackup = null; invalidatePersonaRestore();
  const raw = $('restore-personas-text').value;
  if (new TextEncoder().encode(raw).length > 3000000) throw new Error('JSONは3MB以下にしてください。');
  const backup = parsePersonaBackup(raw);
  selectedPersonaBackup = backup;
  $('restore-file-status').textContent = '貼り付けたJSON · ' + backup.personas.length + '人。まだ復元していません。';
}));

let usageSnapshot = null;
let usageRequest = 0;
function usageTotals(rows) {
  return rows.reduce((sum, row) => {
    for (const key of ['generations', 'images', 'inputTokens', 'outputTokens', 'searchInputTokens', 'searchOutputTokens', 'missing', 'searchMissing']) sum[key] = (sum[key] || 0) + row[key];
    return sum;
  }, {generations:0, images:0, inputTokens:0, outputTokens:0, searchInputTokens:0, searchOutputTokens:0, missing:0, searchMissing:0});
}
function usageEstimate(rows, category = null) {
  const total = {nanoUsd:0, priced:0, unpriced:0, cacheAssumed:0, models:new Map()};
  for (const row of rows) {
    const estimate = category ? row.costBreakdown?.[category] : row.estimate;
    if (!estimate) continue;
    for (const key of ['nanoUsd', 'priced', 'unpriced', 'cacheAssumed']) total[key] += estimate[key];
    for (const item of estimate.models) {
      const model = total.models.get(item.model) || {model:item.model, calls:0, inputTokens:0, outputTokens:0, cachedInputTokens:0, nanoUsd:0, priced:0, unpriced:0, cacheAssumed:0};
      for (const key of ['calls', 'inputTokens', 'outputTokens', 'cachedInputTokens', 'nanoUsd', 'priced', 'unpriced', 'cacheAssumed']) model[key] += item[key];
      total.models.set(item.model, model);
    }
  }
  return total;
}
function usageEstimateAmount(estimate) {
  if (!estimate || (!estimate.priced && !estimate.unpriced)) return '—';
  if (!estimate.priced) return '未計算';
  const amount = estimate.nanoUsd > 0 && estimate.nanoUsd < 1000 ? '<$0.000001' : '$' + (estimate.nanoUsd / 1e9).toFixed(6);
  return amount + (estimate.unpriced ? '（一部）' : '');
}
function renderUsage() {
  if (!usageSnapshot) return;
  const selected = $('usage-persona').value;
  const rows = usageSnapshot.items.filter(row => !selected || row.personaId === selected);
  const totals = usageTotals(rows), estimate = usageEstimate(rows), number = value => value.toLocaleString('ja-JP');
  $('usage-range').textContent = date(usageSnapshot.startAt) + ' 〜 ' + date(usageSnapshot.endAt) + '（日本時間） · 更新 ' + date(usageSnapshot.checkedAt) + '。' + usageSnapshot.coverage.map(c => (c.kind === 'POSTS' ? '投稿' : '記事') + number(c.count) + '件' + (c.truncated ? '：取得上限のため一部のみ（最古 ' + date(c.oldestAt) + '）' : '：期間内取得済み')).join(' ／ ');
  (globalThis.window?.SecondBrainViews?.clear($('usage-totals')), $('usage-totals').replaceChildren());
  for (const [label, value] of [['生成成功', totals.generations + '回'], ['本文トークン', number(totals.inputTokens + totals.outputTokens)], ['検索トークン', number(totals.searchInputTokens + totals.searchOutputTokens)], ['保存画像', totals.images + '枚'], ['概算合計 USD', usageEstimateAmount(estimate)]]) article($('usage-totals'), label, value);
  (globalThis.window?.SecondBrainViews?.clear($('usage-rows')), $('usage-rows').replaceChildren());
  if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.table($('usage-rows'),rows.map(row=>[row.personaName, number(row.generations) + '回', row.posts + ' / ' + row.articles, number(row.images) + '枚', number(row.inputTokens) + ' / ' + number(row.outputTokens), number(row.searchInputTokens) + ' / ' + number(row.searchOutputTokens) + (row.searchMissing ? '（未記録 ' + row.searchMissing + '件）' : ''), number(row.missing) + '件', (row.estimate?.models || []).map(m => m.model).join(' / ') || '—']),8);
  for (const row of (globalThis.window?.SecondBrainViews?[]:rows)) {
    const tr = document.createElement('tr');
    for (const value of [row.personaName, number(row.generations) + '回', row.posts + ' / ' + row.articles, number(row.images) + '枚', number(row.inputTokens) + ' / ' + number(row.outputTokens), number(row.searchInputTokens) + ' / ' + number(row.searchOutputTokens) + (row.searchMissing ? '（未記録 ' + row.searchMissing + '件）' : ''), number(row.missing) + '件', (row.estimate?.models || []).map(m => m.model).join(' / ') || '—']) {
      const cell = document.createElement('td'); cell.textContent = value; tr.append(cell);
    }
    $('usage-rows').append(tr);
  }
  if (!globalThis.window?.SecondBrainViews && !rows.length) { const tr = document.createElement('tr'), td = document.createElement('td'); td.colSpan = 8; td.textContent = '対象の記録はありません。'; tr.append(td); $('usage-rows').append(tr); }
  const bodyCost = usageEstimate(rows, 'body'), imageCost = usageEstimate(rows, 'images'), searchCost = usageEstimate(rows, 'search');
  $('usage-cost-summary').textContent = '本文 ' + usageEstimateAmount(bodyCost) + ' ／ 画像 ' + usageEstimateAmount(imageCost) + ' ／ 検索 ' + usageEstimateAmount(searchCost) + '（トークン＋ツール利用料）。すべて概算USD、—は対象記録なしです。';
  (globalThis.window?.SecondBrainViews?.clear($('usage-cost-rows')), $('usage-cost-rows').replaceChildren());
  if (globalThis.window?.SecondBrainViews) globalThis.window?.SecondBrainViews.table($('usage-cost-rows'),rows.map(row=>[row.personaName, usageEstimateAmount(row.costBreakdown?.body), usageEstimateAmount(row.costBreakdown?.images), usageEstimateAmount(row.costBreakdown?.search), usageEstimateAmount(row.estimate)]),5);
  for (const row of (globalThis.window?.SecondBrainViews?[]:rows)) {
    const tr = document.createElement('tr');
    for (const value of [row.personaName, usageEstimateAmount(row.costBreakdown?.body), usageEstimateAmount(row.costBreakdown?.images), usageEstimateAmount(row.costBreakdown?.search), usageEstimateAmount(row.estimate)]) {
      const cell = document.createElement('td'); cell.textContent = value; tr.append(cell);
    }
    $('usage-cost-rows').append(tr);
  }
  if (!globalThis.window?.SecondBrainViews && !rows.length) { const tr = document.createElement('tr'), td = document.createElement('td'); td.colSpan = 5; td.textContent = '対象の記録はありません。'; tr.append(td); $('usage-cost-rows').append(tr); }
  const legacy = rows.reduce((sum, r) => sum + (r.costBreakdown?.images?.legacyAssumed || 0), 0);
  $('usage-estimate-note').textContent = '計算済み ' + estimate.priced + ' / 未計算 ' + estimate.unpriced + '項目。キャッシュ内訳なし ' + estimate.cacheAssumed + '記録は通常入力単価。旧画像 ' + legacy + 'バッチは当時の固定モデルFlareで推定。未計算は0料金を意味せず、合計に含みません。' + (usageSnapshot.imageLookupsTruncated ? '旧画像の追加取得上限に達したため未確認分があります。' : '');
  (globalThis.window?.SecondBrainViews?.clear($('usage-estimate-models')), $('usage-estimate-models').replaceChildren());
  for (const [category, label] of [['body', '本文'], ['images', '画像'], ['search', '検索']]) {
    const part = usageEstimate(rows, category);
    for (const model of part.models.values()) article($('usage-estimate-models'), label + ' · ' + model.model + ' · ' + usageEstimateAmount(model) + ' USD', model.model === 'Web検索ツール' ? '記録された請求対象 ' + model.calls + '回 · 計算済み ' + model.priced + ' / 未計算 ' + model.unpriced + '記録' : '入力 ' + number(model.inputTokens) + '（キャッシュ記録 ' + number(model.cachedInputTokens) + '） / 出力 ' + number(model.outputTokens) + ' · 計算済み ' + model.priced + ' / 未計算 ' + model.unpriced + '記録');
  }
  $('usage-pricing-date').textContent = '単価確認日：' + (usageSnapshot.pricing?.checkedAt || '未確認') + ' · Standard · USD / 100万トークン。本文・検索の入力272,000超は呼出ごとに入力2倍・出力1.5倍。画像はバッチusageを1回だけ計上します。';
  (globalThis.window?.SecondBrainViews?.clear($('usage-pricing-rates')), $('usage-pricing-rates').replaceChildren());
  for (const rate of usageSnapshot.pricing?.rates || []) article($('usage-pricing-rates'), rate.model, '入力 $' + rate.input + ' / キャッシュ入力 $' + rate.cachedInput + ' / 出力 $' + rate.output);
  const ir = usageSnapshot.pricing?.imageRates;
  if (ir) article($('usage-pricing-rates'), usageSnapshot.pricing.imageModel, 'テキスト入力 $' + ir.textInput + '（キャッシュ $' + ir.cachedTextInput + '） / 画像入力 $' + ir.imageInput + '（キャッシュ $' + ir.cachedImageInput + '） / 画像出力 $' + ir.imageOutput);
  if (usageSnapshot.pricing?.webSearchPer1000) article($('usage-pricing-rates'), 'Web検索ツール', '$' + usageSnapshot.pricing.webSearchPer1000 + ' / 請求対象1,000回。回数未記録は未計算。出典数やツール出力件数から回数を推測しません。');


}
async function loadUsage() {
  const request = ++usageRequest;
  $('usage-range').textContent = '使用量を集計中';
  try {
    const result = await api('/v1/usage?period=' + encodeURIComponent($('usage-period').value));
    if (request !== usageRequest) return;
    const selected = $('usage-persona').value;
    usageSnapshot = result;
    (globalThis.window?.SecondBrainViews?.clear($('usage-persona')), $('usage-persona').replaceChildren(new Option('すべてのAI', '')));
    for (const row of result.items) $('usage-persona').append(new Option(row.personaName, row.personaId));
    $('usage-persona').value = result.items.some(r => r.personaId === selected) ? selected : '';
    renderUsage();
  } catch (error) {
    if (request !== usageRequest) return;
    usageSnapshot = null; (globalThis.window?.SecondBrainViews?.clear($('usage-rows')), $('usage-rows').replaceChildren()); (globalThis.window?.SecondBrainViews?.clear($('usage-totals')), $('usage-totals').replaceChildren());
    for (const id of ['usage-estimate-note', 'usage-estimate-models', 'usage-pricing-date', 'usage-pricing-rates', 'usage-cost-summary', 'usage-cost-rows']) (globalThis.window?.SecondBrainViews?.clear($(id)), $(id).replaceChildren());
    $('usage-range').textContent = '使用量を取得できませんでした。「使用量を更新」で再試行してください。';
    throw error;
  }
}
$('usage-refresh').addEventListener('click', event => runFrom(event.currentTarget, async () => { await Promise.all([loadUsage(), loadMonthlyBudget()]); }));
$('usage-period').addEventListener('change', event => runFrom(event.currentTarget, loadUsage));
$('usage-persona').addEventListener('change', renderUsage);

let monthlyBudgetState = null;
function budgetReason(reason) {
  return ({monthly_budget_reached:'月額の概算予算に到達したため生成を停止しています。', monthly_budget_incomplete:'過去の集計を完了できないため、予算制限中の生成を停止しています。', monthly_budget_unconfirmed:'実行中または料金未確認の呼び出しがあるため、次の生成を停止しています。', monthly_budget_unknown_model:'単価を確認できないモデルのため生成を停止しました。', monthly_budget_changed:'予算設定や実行状態が変わったため生成を停止しました。'})[reason] || '月額予算により生成を停止しました。';
}
function budgetMoney(nano) { return '$' + (nano / 1e9).toFixed(6) + ' USD'; }
function renderMonthlyBudget(view) {
  monthlyBudgetState = view;
  $('budget-enabled').checked = view.settings.enabled;
  $('budget-limit').value = view.settings.limitUsd;
  $('budget-warning').value = view.settings.warningPercent;
  $('budget-status').textContent = view.stopped ? budgetReason(view.reason) : !view.settings.enabled ? (view.configured ? '予算制限はOFFです。' : '予算は未設定です。金額を指定してONにすると適用します。') : view.warning ? '月額予算の' + view.settings.warningPercent + '%以上を使用しています。' : '予算内です。';
  $('budget-status').dataset.level = view.stopped ? 'stopped' : view.warning ? 'warning' : 'normal';
  const ratio = view.limitNanoUsd ? view.spentNanoUsd / view.limitNanoUsd * 100 : 0;
  $('budget-amount').textContent = view.month + '（日本時間） · 予算判定用の概算 ' + budgetMoney(view.spentNanoUsd) + ' / 上限 $' + view.settings.limitUsd + ' USD · ' + ratio.toFixed(1) + '%';
  $('budget-progress').value = Math.min(100, ratio);
  $('budget-coverage').textContent = '導入前の未計算 ' + view.baselineUnpriced + '項目は金額に含みません。導入後は保存に至らなかった生成も利用記録から加算するため、下の保存済み成果物の合計と異なる場合があります。料金未確認 ' + view.unknownCalls + '回。' + (view.pending ? '実行中の利用料を確認しています。' : '') + ' 更新 ' + date(view.checkedAt);
}
async function loadMonthlyBudget() {
  try { renderMonthlyBudget(await api('/v1/monthly-budget')); }
  catch(error) { monthlyBudgetState = null; $('budget-status').textContent = '予算状況を取得できません。更新して再確認してください。'; $('budget-amount').textContent = ''; $('budget-coverage').textContent = ''; $('budget-progress').value = 0; throw error; }
}
$('budget-refresh').addEventListener('click', event => runFrom(event.currentTarget, loadMonthlyBudget));
$('budget-form').addEventListener('submit', event => {
  event.preventDefault();
  runFrom(event.currentTarget, async () => {
    if (!monthlyBudgetState) throw new Error('予算を再取得してから保存してください。');
    try {
      renderMonthlyBudget(await api('/v1/monthly-budget', 'PUT', {enabled:$('budget-enabled').checked, limitUsd:$('budget-limit').value, warningPercent:Number($('budget-warning').value), revision:monthlyBudgetState.settings.revision}));
      await refreshOperations();
    } catch(error) { await loadMonthlyBudget().catch(() => {}); throw error; }
  });
});

$('persona-genre')?.addEventListener('change', changePersonaListFilters);
$('persona-following-only')?.addEventListener('change',changePersonaListFilters);

$('public-feed-search').addEventListener('input', renderPublicFeeds);
$('public-feed-issues-only').addEventListener('change', renderPublicFeeds);

function renderHeaderSettings(person = {}) {
  const catalog = window.SecondBrainPersonaHeaders;
  const select = $('persona-header-template'), choices = $('persona-header-choices');
  select.replaceChildren(); choices.replaceChildren();
  for (const template of [{id:'', name:'標準の背景'}, ...(catalog?.templates || [])]) {
    const option = document.createElement('option'); option.value = template.id; option.textContent = template.name; select.append(option);
    if (!template.id) continue;
    const button = document.createElement('button'); button.type = 'button'; button.dataset.template = template.id;
    const image = document.createElement('img'); image.src = catalog.url(template.id); image.alt = ''; image.loading = 'lazy';
    const label = document.createElement('span'); label.textContent = template.name; button.append(image, label);
    button.addEventListener('click', () => { select.value = template.id; updateHeaderPreview(); }); choices.append(button);
  }
  select.value = catalog?.find(person.headerTemplateId) ? person.headerTemplateId : '';
  select.onchange = updateHeaderPreview; updateHeaderPreview();
}
function updateHeaderPreview() {
  const id = $('persona-header-template').value, preview = $('persona-header-preview');
  const src = window.SecondBrainPersonaHeaders?.url(id);
  preview.hidden = !src; if (src) preview.src = src; else preview.removeAttribute('src');
  for (const button of $('persona-header-choices').querySelectorAll('button')) button.setAttribute('aria-pressed', String(button.dataset.template === id));
}

$('assign-persona-headers').addEventListener('click', () => run(async () => {
  const result = await api('/v1/persona-headers/assign', 'POST', {});
  await load();
  return 'ヘッダー画像を' + result.assigned + '人に設定しました。設定済みの' + result.preserved + '人は保持しました。';
}));

// 編集中の入力と、保存済みのデータを区別する共通操作面。
(() => {
  const form=$('persona-form'), actions=document.createElement('div'); actions.className='editor-actions';
  const save=form.querySelector('button[type="submit"]') || [...form.querySelectorAll('button')].find(b => b.type==='submit');
  if(save) { save.type='submit'; save.textContent='変更を保存'; actions.append(save); }
  const close=document.createElement('button');close.type='button';close.textContent='保存せず閉じる';close.addEventListener('click',closePersona);actions.append(close);
  const discard=document.createElement('button');discard.type='button';discard.className='quiet';discard.textContent='変更を破棄';discard.addEventListener('click',discardPersonaDraft);actions.append(discard);
  form.append(actions);$('close-persona').textContent='閉じる';
  const note=document.createElement('p');note.className='editor-draft-note';note.textContent='閉じても、このタブ内で編集を再開できます。再読み込み・移動時は未保存の変更を確認します。';form.querySelector('h3').after(note); note.after(actions); actions.classList.add('editor-actions-top');
  const header=$('persona-header-template').closest('fieldset'), options=document.createElement('details'), summary=document.createElement('summary');summary.textContent='ヘッダー画像を変更';options.append(summary);header.before(options);options.append(header);
  $('document-import-cancel').textContent='ファイル選択を取り消す';
  $('document-import-confirm').classList.add('primary');
  $('document-import-form').prepend($('documents-input').closest('label'));
  const importHelp=$('document-import-form').closest('details')?.querySelector('p');if(importHelp)importHelp.textContent='Markdown・テキスト（1件150KBまで）。選択後に保存内容を確認できます。'; 
})();
