/* 静的配信のまま画面URL・履歴・読み込み済み一覧の位置を保持する。 */
'use strict';
(() => {
  const paths = {workspace:'/',people:'/ai',blog:'/blog',letters:'/letters',learn:'/learn',library:'/library',overview:'/settings',usage:'/settings/usage',architecture:'/settings/architecture'};
  const operationsMenu = document.getElementById('operations-menu');
  const destinations = [...document.querySelectorAll('.workspace-nav [data-panel]')];
  let applying = false, version = 0;
  let acceptedLocation = null;
  const positions=new Map();
  let lastHome = history.state?.home || null;
  const tabPositions={...(history.state?.tabs || {})};
  const retainedPanels=new Set(['workspace','people','library','overview','usage','timeline','history','architecture','blog','letters','learn']);
  const id = () => crypto.randomUUID();
  function parse() {
    const path=location.hash.slice(1) || '/';
    if (['/settings/posts','/settings/history'].includes(path)) return {panel:'usage'};
    if(path==='/learn/records')return {panel:'learn',readingId:'@records'};
    const learn=/^\/learn\/articles\/([^/]+)$/.exec(path);
    if(learn) {try{return {panel:'learn',readingId:decodeURIComponent(learn[1])};}catch{}}
    const reading=/^\/(blog|letters)\/([^/]+)$/.exec(path);
    if(reading) {
      try { return {panel:reading[1],readingId:decodeURIComponent(reading[2])}; } catch {}
    }
    if (path==='/profile') return {panel:'workspace',persona:'you'};
    if (/^\/ai\/[^/]+$/.test(path)) {
      try { return {panel:'workspace',persona:decodeURIComponent(path.slice(4))}; } catch {}
    }
    return {panel:Object.keys(paths).find(key=>paths[key]===path) || 'workspace'};
  }
  function url(route) { return '#'+(route.panel==='learn'&&route.readingId==='@records'?'/learn/records':route.persona ? route.persona==='you' ? '/profile' : '/ai/'+encodeURIComponent(route.persona) : route.readingId && ['blog','letters','learn'].includes(route.panel) ? paths[route.panel]+(route.panel==='learn'?'/articles/':'/')+encodeURIComponent(route.readingId) : paths[route.panel] || '/'); }
  function capturePosition() {
    const route=parse();
    const value={scroll:window.scrollY || 0,...(route.panel==='workspace' ? {workspace:window.SecondBrainWorkspace.snapshot()} : {})};
    positions.set(history.state?.entry,value);
    if (!route.persona && !route.readingId && retainedPanels.has(route.panel)) tabPositions[route.panel]=value;
    if (route.panel==='workspace' && !route.persona) lastHome=value;
    return value;
  }
  function save() {
    if (applying) return;
    const previous=history.state || {};
    const value=capturePosition();
    history.replaceState({...previous,secondbrain:true,...value,home:lastHome,tabs:{...tabPositions}},'');
  }
  async function apply() {
    if (window.SecondBrainPanels.canLeave && !window.SecondBrainPanels.canLeave()) {
      if (acceptedLocation) history.replaceState(acceptedLocation.state, '', acceptedLocation.hash);
      return;
    }
    acceptedLocation = {state:history.state, hash:location.hash};
    const token=++version, route=parse(), saved=positions.get(history.state?.entry) || history.state || {}, target=saved.scroll || 0;
    applying=true;
    window.SecondBrainPanels.show(route.panel);
    document.querySelector('.primary-tabs [data-panel="'+route.panel+'"]')?.scrollIntoView?.({block:"nearest",inline:"nearest",behavior:"instant"});
    window.SecondBrainReading?.show(route.panel,route.readingId || null);
    window.SecondBrainLearning?.show(route.panel,route.readingId || null);
    const home=route.panel==='workspace';
    document.body.dataset.workspaceMode=home ? 'app' : 'management';
    document.getElementById('workspace-label').textContent='個人用ワークスペース';
    operationsMenu.open=false;
    try {
      await window.SecondBrainWorkspace.renderRoute(route,saved.workspace);
      if (token!==version) return;
      requestAnimationFrame(()=>requestAnimationFrame(()=>{
        if (token!==version) return;
        document.getElementById(route.readingId ? 'reading-detail-'+route.panel : route.persona ? 'reader-profile-name' : 'page-title')?.focus?.({preventScroll:true});
        window.scrollTo({top:target,behavior:'instant'});
        let remaining=3;
        const settle=()=>{
          if(token!==version) return;
          window.SecondBrainWorkspace.restoreAnchor?.(saved.workspace);
          if(--remaining>0) requestAnimationFrame(settle);else applying=false;
        };
        requestAnimationFrame(settle);
      }));
    } catch (error) {
      if (token===version) { applying=false; document.getElementById('message').textContent=error.message; }
    }
  }
  function navigate(route) {
    const next=url(route);
    if (next===location.hash) return;
    if (window.SecondBrainPanels.canLeave && !window.SecondBrainPanels.canLeave()) return;
    save();
    const previous=history.state?.entry;
    const saved=!route.persona && !route.readingId && retainedPanels.has(route.panel) ? tabPositions[route.panel] || (route.panel==='workspace' ? lastHome : null) : null;
    history.pushState({secondbrain:true,entry:id(),previous,readingParent:!!route.readingId && parse().panel===route.panel && !parse().readingId,...(saved || {scroll:0}),home:lastHome,tabs:{...tabPositions}},'',next);
    apply();
  }
  window.SecondBrainNavigation={
    panel:panel=>navigate({panel}),
    reading:(panel,readingId)=>{if(['blog','letters','learn'].includes(panel) && readingId) navigate({panel,readingId});},
    readingBack:panel=>{if(history.state?.readingParent) history.back();else navigate({panel});},
    profile:persona=>{if(persona) navigate({panel:'workspace',persona});},
    back:()=>{if(history.state?.previous) history.back();else navigate({panel:'workspace'});},
    restore:apply
  };
  history.scrollRestoration='manual';
  document.querySelector('.skip-link')?.addEventListener('click',event=>{event.preventDefault();document.getElementById('page-title').focus();});
  for (const button of destinations) button.addEventListener('click',(event)=>{
    // 共通UIが処理したクリックを重ねて実行せず、別タブ操作はリンクに任せる。
    if (event && (event.defaultPrevented || event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) return;
    operationsMenu.open=false;
    navigate({panel:button.dataset.panel});
  });
  window.addEventListener('click',event=>{
    if (operationsMenu.open && !operationsMenu.contains(event.target)) operationsMenu.open=false;
  });
  window.addEventListener('keydown',event=>{
    if (event.key==='Escape' && operationsMenu.open) {
      operationsMenu.open=false;
      operationsMenu.querySelector('summary').focus();
      event.preventDefault();
    }
  });
  window.addEventListener('scroll',()=>{if(!applying && history.state?.entry) capturePosition();},{passive:true});
  window.addEventListener('pagehide',save);
  window.addEventListener('popstate',()=>{
    if (!history.state?.secondbrain) history.replaceState({secondbrain:true,entry:id(),scroll:0},'');
    apply();
  });
  window.addEventListener('hashchange',()=>{
    if (!history.state?.secondbrain) {history.replaceState({secondbrain:true,entry:id(),scroll:0},'');apply();}
  });
  history.replaceState({secondbrain:true,entry:id(),scroll:0,...history.state},'',url(parse()));
  apply();
})();
