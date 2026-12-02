/* embed_web_icons.pyで生成。取得済みSVGはHTML内にあり、外部画像を取得しない。 */
'use strict';
(() => {
  const map={"nav": {"workspace": "house", "people": "users", "blog": "notebook-pen", "letters": "mail", "library": "book-open", "overview": "activity", "usage": "chart-no-axes-combined", "timeline": "messages-square", "history": "history", "architecture": "network"}, "ids": {"logout": "log-out", "login": "log-in", "refresh-operations": "refresh-cw", "open-operation-history": "history", "stop": "circle-stop", "persona-filter-reset": "rotate-ccw", "close-persona": "x", "new-persona": "plus", "persona-history": "history", "delete-persona": "trash-2", "export-personas": "download", "load-personas-text": "upload", "preview-personas": "file-check", "restore-personas": "shield-check", "upgrade-groups": "users", "budget-refresh": "refresh-cw", "budget-save": "save", "usage-refresh": "refresh-cw", "cost-refresh": "cloud", "public-feed-toggle": "settings-2", "public-feed-refresh": "refresh-cw", "news-toggle": "settings-2", "news-refresh": "refresh-cw", "document-import-confirm": "upload", "document-import-cancel": "x", "refresh": "refresh-cw", "more-posts": "arrow-down", "refresh-jobs": "refresh-cw", "more-jobs": "arrow-down", "home-top": "house", "home-profile": "user-round", "home-edit-profile": "settings-2", "home-switch-profile": "users", "home-follow-list": "users", "home-compose": "plus", "reader-profile-back": "arrow-left", "reader-profile-message": "message-circle", "reader-edit-profile": "settings-2", "reader-switch-profile": "users", "reader-profile-more": "arrow-down", "shared-refresh": "refresh-cw", "shared-more": "arrow-down", "shared-new": "plus", "shared-thread-more": "arrow-down", "shared-retry": "refresh-cw", "shared-send": "send", "home-reset": "rotate-ccw", "close-post": "x", "home-profile-close": "x", "user-profile-close": "x", "user-profile-sun-icon": "palette", "user-profile-save": "save", "user-profile-retry": "refresh-cw", "user-profile-switch": "users", "user-profile-create": "plus", "post-title": "file-text", "persona-editor-title": "settings-2", "restore-preview-title": "file-check", "document-import-title": "upload", "user-profile-title": "user-round", "map-title": "network", "operation-title": "activity"}, "rules": [["設定・運用|設定を編集|接続と|生成・費用", "settings-2"], ["閉じる|キャンセル", "x"], ["戻る", "arrow-left"], ["コピー", "copy"], ["いいね", "heart"], ["ブックマーク", "bookmark"], ["閲覧数", "eye"], ["返信|会話|詳しく聞く", "message-circle"], ["削除", "trash-2"], ["書き出|Export", "download"], ["取り込|アップロード|読み込む", "upload"], ["再試行|再取得|更新|同期", "refresh-cw"], ["解除|リセット", "rotate-ccw"], ["保存", "save"], ["停止", "circle-stop"], ["新しい|新規|追加|作成", "plus"], ["フォロー", "users"], ["探す|検索", "search"], ["タグ|ジャンル", "list-filter"], ["前の|過去の|さらに|もっと|続きを読む", "arrow-down"], ["AIブログ|記事", "notebook-pen"], ["AIレター", "mail"], ["プロフィール|アカウント", "user-round"], ["参照資料|資料|JSON", "book-open"], ["画像", "image"], ["公開情報|公式ニュース|外部情報", "rss"], ["人物像|^AI$", "users"], ["予算|費用|使用量|単価|トークン", "chart-no-axes-combined"], ["履歴|最終保存", "history"], ["エラー", "circle-alert"], ["自動|定期|タイミング", "calendar-clock"], ["API|キー", "key-round"], ["構成|処理経路", "network"], ["データ|保存先", "database"], ["現在の状態|運用|稼働", "activity"], ["ホーム", "house"], ["実装定義|しくみ|仕組み", "info"], ["AWS|クラウド", "cloud"], ["iPhone", "smartphone"]]};
  const ns='http://www.w3.org/2000/svg';
  function iconName(element) {
    if (element.classList.contains('follow-toggle')) return element.getAttribute('aria-pressed') === 'true' ? 'check' : 'plus';
    if (element.id === 'shared-compose-title') return null;
    if (element.matches('.persona-avatar,.persona-name,.author-profile-link,.topic-chip,.follow-check,.media-slot,#self-profile-name,#self-profile-avatar') || element.closest('svg,.reading-body')) return null;
    if (map.nav[element.dataset.panel]) return map.nav[element.dataset.panel];
    if (map.ids[element.id]) return map.ids[element.id];
    const text=element.getAttribute('aria-label') || element.getAttribute('title') || element.textContent || '';
    for (const [pattern,name] of map.rules) if(new RegExp(pattern).test(text)) return name;
    return /^H[123]$/.test(element.tagName) ? 'layers' : element.tagName==='SUMMARY' ? 'chevrons-up-down' : null;
  }
  function decorate(root=document) {
    for (const element of root.querySelectorAll('button,h1,h2,h3,summary')) {
      const existing=[...element.querySelectorAll(':scope > svg[data-ui-icon]')];
      if(element.id==='shared-compose-title' || element.closest('.reading-body') || (element.closest('.reading-list') && (element.matches('h2,h3') || element.closest('h2,h3')))){existing.forEach(icon=>icon.remove());continue;}
      const name=iconName(element);if(!name)continue;
      if(name==='plus') for(const child of [...element.childNodes]) if(child.nodeType===3) {
        const plain=child.textContent.replace(/^[\s　]*[+＋]+[\s　+＋]*/u,'');
        if(plain!==child.textContent)child.textContent=plain;
      }
      let svg=existing.shift();existing.forEach(icon=>icon.remove());
      if(svg?.dataset.uiIcon===name)continue;
      if(svg)svg.remove();
      // 投稿の操作列は従来の記号をSVGへ置換。閲覧数などの数字は保持。
      if(element.closest('.stream-actions') && !element.classList.contains('follow-toggle')) {
        for(const child of [...element.childNodes]) if(child.nodeType===3) {
          const text=child.textContent.replace(/^[◯↩⧉▤♥♡▣♧◉]\s*/u,'');if(child.textContent!==text)child.textContent=text;
        }
      }
      svg=document.createElementNS(ns,'svg');svg.setAttribute('class','ui-icon');svg.setAttribute('width','20');svg.setAttribute('height','20');svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');svg.dataset.uiIcon=name;
      const use=document.createElementNS(ns,'use');use.setAttribute('href','#ui-'+name);svg.append(use);element.prepend(svg);
    }
  }
  window.SecondBrainIcons={decorate,iconName};
  decorate();
  const nav=document.querySelector('.workspace-nav');
  if(nav) {
    const header=document.querySelector('body > header');
    const measure=()=>{
      const headerHeight=header ? header.getBoundingClientRect().height : 0;
      document.documentElement.style.setProperty('--workspace-header-height',Math.ceil(headerHeight)+'px');
      document.documentElement.style.setProperty('--workspace-nav-height',Math.ceil(headerHeight+nav.getBoundingClientRect().height+16)+'px');
    };
    measure();if(typeof ResizeObserver==='function'){
      const observer=new ResizeObserver(measure);observer.observe(nav);if(header)observer.observe(header);
    }else window.addEventListener('resize',measure);
  }
  let queued=false;
  new MutationObserver(()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;decorate();});}).observe(document.body,{subtree:true,childList:true,characterData:true});
})();
