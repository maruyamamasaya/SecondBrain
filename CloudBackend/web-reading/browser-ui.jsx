import React, {useLayoutEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createPortal, flushSync} from 'react-dom';

// 既存controllerが所有する入力・認証・ルートにはReactをマウントしない。
const $ = id => document.getElementById(id);
const routes = {workspace:'/', people:'/ai', learn:'/learn', letters:'/letters', blog:'/blog', library:'/library', overview:'/settings', usage:'/settings/usage', architecture:'/settings/architecture'};
const editing = target => target instanceof Element && (target.matches('input,textarea,select') || target.isContentEditable);
function searchTarget() {
  const path = location.hash.slice(1).split('/')[1] || '';
  const selectors = {'':'#home-search', ai:'#persona-search', library:'#document-search', learn:'#learn-root input[type="search"]'};
  const target = document.querySelector(selectors[path] || '[data-no-search]');
  return target && !target.closest('[hidden]') ? target : null;
}

function BrowserActions({entries}) {
  const account = useRef(null), menu = useRef(null), summary = useRef(null);
  const dialog = useRef(null), input = useRef(null), results = useRef(null);
  const [name, setName] = useState('アカウント');
  const [query, setQuery] = useState('');
  const [commands, setCommands] = useState([]);
  const closeAccount = () => { account.current.open = false; };
  const compose = () => { if ($('workspace').hidden) return; closeAccount(); window.SecondBrainWorkspace?.compose(); };
  function openCommands() {
    if ($('workspace').hidden || document.querySelector('dialog[open]')) return;
    closeAccount();
    const localSearch = searchTarget() ? [{label:'この画面を検索', keywords:'絞り込み /', run:() => { const target = searchTarget(); target?.focus(); target?.select(); }}] : [];
    setQuery(''); setCommands([...localSearch, ...entries]);
    dialog.current.showModal(); input.current.focus();
  }
  function run(item) {
    dialog.current.close();
    if (!$('workspace').hidden) item.run();
  }
  useLayoutEffect(() => {
    // 同じDOM nodeを移すので、既存のイベント・入力値・プロフィール更新を保持する。
    const adopted = [];
    const adopt = node => {
      if (!node) return;
      const anchor = document.createComment('React移行前の配置');
      node.before(anchor); adopted.push({node, anchor}); menu.current.append(node);
    };
    adopt(document.querySelector('.self-profile'));
    const ids = ['home-profile','home-edit-profile','home-switch-profile','home-follow-list','logout'];
    for (const id of ids) { const node = $(id); adopt(node); node?.addEventListener('click', closeAccount); }
    adopt(document.querySelector('.social-left > .social-note'));
    const updateName = () => setName($('self-profile-name')?.textContent.trim() || 'アカウント');
    updateName();
    const names = new MutationObserver(updateName);
    if ($('self-profile-name')) names.observe($('self-profile-name'), {childList:true, characterData:true, subtree:true});
    const outside = event => { if (account.current.open && !account.current.contains(event.target)) closeAccount(); };
    const keyboard = event => {
      if (event.defaultPrevented || event.isComposing || $('workspace').hidden) return;
      if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault(); if (dialog.current.open) dialog.current.close(); else openCommands(); return;
      }
      if (event.key === 'Escape' && account.current.open) { closeAccount(); summary.current.focus(); event.preventDefault(); return; }
      if (editing(event.target) || document.querySelector('dialog[open]') || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === '/') { const target = searchTarget(); if (target) { event.preventDefault(); target.focus(); } }
      if (event.key.toLowerCase() === 'n') { event.preventDefault(); compose(); }
    };
    const session = new MutationObserver(() => {
      if ($('workspace').hidden) { dialog.current.close(); closeAccount(); setQuery(''); setCommands([]); }
    });
    session.observe($('workspace'), {attributes:true, attributeFilter:['hidden']});
    document.addEventListener('click', outside); document.addEventListener('keydown', keyboard);
    document.body.classList.add('browser-ui');
    return () => {
      names.disconnect(); session.disconnect();
      document.removeEventListener('click', outside); document.removeEventListener('keydown', keyboard);
      for (const id of ids) $(id)?.removeEventListener('click', closeAccount);
      for (const {node, anchor} of adopted) { anchor.replaceWith(node); }
      document.body.classList.remove('browser-ui');
    };
  }, [entries]);
  const filtered = commands.filter(item => (item.label+' '+item.keywords).toLocaleLowerCase('ja').includes(query.trim().toLocaleLowerCase('ja')));
  function commandKeys(event) {
    const rows = [...results.current.children], index = rows.indexOf(document.activeElement);
    if (event.key === 'ArrowDown' && rows.length) { event.preventDefault(); rows[Math.min(index+1, rows.length-1)].focus(); }
    if (event.key === 'ArrowUp' && rows.length) { event.preventDefault(); if (index <= 0) input.current.focus(); else rows[index-1].focus(); }
    if (event.key === 'Enter' && document.activeElement === input.current) { event.preventDefault(); rows[0]?.click(); }
  }
  return <>
    <button type="button" id="open-commands" aria-label="移動・検索" title="移動・操作を検索（⌘K / Ctrl+K）" onClick={openCommands}><span className="desktop-label">移動・検索</span><span className="mobile-label">検索</span></button>
    <button type="button" id="global-compose" className="primary" aria-label="投稿を書く" title="投稿を書く（N）" onClick={compose}><span className="desktop-label">投稿を書く</span><span className="mobile-label">投稿</span></button>
    <details id="account-menu" ref={account}>
      <summary ref={summary} aria-label="アカウントメニュー">{name}</summary>
      <div className="account-items" ref={menu}/>
    </details>
    {createPortal(<dialog id="command-dialog" aria-labelledby="command-title" ref={dialog} onKeyDown={commandKeys}>
      <div className="section-head"><h2 id="command-title">移動・検索</h2><button type="button" onClick={() => dialog.current.close()}>閉じる</button></div>
      <label>画面や操作を探す<input ref={input} type="search" placeholder="例：投稿、AI、資料、統計" autoComplete="off" value={query} onInput={event => setQuery(event.currentTarget.value)}/></label>
      <p className="help" role="status">{filtered.length ? filtered.length+'件の操作' : '該当する操作はありません。'}</p>
      <div className="command-results" ref={results}>{filtered.map(item => <button type="button" key={item.label} onClick={() => run(item)}>{item.label}</button>)}</div>
    </dialog>, document.body)}
  </>;
}

const header = document.querySelector('body > header');
if (header && $('workspace') && $('home-compose') && !$('browser-actions-root')) {
  // リンクは既存routerが直接参照するため、引き続きadapterが所有する。
  for (const old of [...document.querySelectorAll('.workspace-nav [data-panel]')]) {
    const panel = old.dataset.panel; if (!routes[panel]) continue;
    const link = document.createElement('a');
    for (const attr of old.attributes) if (attr.name !== 'type') link.setAttribute(attr.name, attr.value);
    link.href = '#'+routes[panel]; link.innerHTML = old.innerHTML;
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault(); window.SecondBrainNavigation?.panel(panel);
    });
    old.replaceWith(link);
  }
  const entries = [{label:'投稿を書く', keywords:'新規 作成 N', run:() => window.SecondBrainWorkspace?.compose()}, ...Object.keys(routes).map(panel => ({label:document.querySelector('.workspace-nav [data-panel="'+panel+'"]').textContent.trim(), keywords:panel, run:() => window.SecondBrainNavigation?.panel(panel)}))];
  const container = document.createElement('div'); container.id = 'browser-actions-root'; container.className = 'browser-actions'; container.setAttribute('aria-label','共通操作'); header.append(container);
  // 後続の既存scriptが移動済みのプロフィールDOMを参照する前に初期化を完了する。
  flushSync(() => createRoot(container).render(<BrowserActions entries={entries}/>));
}
