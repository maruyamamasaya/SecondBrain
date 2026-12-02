// 実HTML・CSS・bundleを使う、外部通信と保存を行わない共通UI確認用fixture。
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const admin = path.resolve(__dirname, '../admin');
const allowed = new Set(['style.css','browser-ui.js','workspace-modes.js','icons.js']);
const fixture = `
document.getElementById('workspace').hidden=false;
document.getElementById('login-panel').hidden=true;
document.getElementById('logout').hidden=false;
document.getElementById('self-profile-name').textContent='確認用プロフィール';
window.SecondBrainPanels={canLeave:()=>true,show(panel){
 for(const el of document.querySelectorAll('.workspace-panel'))el.hidden=el.id!=='panel-'+panel;
 for(const el of document.querySelectorAll('[data-panel]')){
  if(el.dataset.panel===panel)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
 }
}};
window.SecondBrainWorkspace={snapshot:()=>({}),renderRoute:async()=>{},compose(){window.SecondBrainNavigation?.panel('workspace');document.getElementById('compose-dialog').showModal();}};
document.getElementById('compose-close').onclick=()=>document.getElementById('compose-dialog').close();
document.getElementById('shared-form').onsubmit=event=>event.preventDefault();
document.getElementById('logout').onclick=()=>{document.getElementById('workspace').hidden=true;};
for(const id of ['home-edit-profile','home-switch-profile'])document.getElementById(id).onclick=()=>document.getElementById('user-profile-dialog').showModal();
document.getElementById('user-profile-close').onclick=()=>document.getElementById('user-profile-dialog').close();
`;
http.createServer((req,res)=>{
 const pathname=new URL(req.url,'http://127.0.0.1').pathname;
 res.setHeader('Cache-Control','no-store');
 res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none'; form-action 'none'");
 if(pathname==='/'||pathname==='/index.html'){
  const html=fs.readFileSync(path.join(admin,'index.html'),'utf8').replace(/<script\b[^>]*>[\s\S]*?<\/script>/g,'').replace('</body>',`<script>${fixture}</script><script src="browser-ui.js"></script><script src="workspace-modes.js"></script><script src="icons.js"></script></body>`);
  res.setHeader('Content-Type','text/html; charset=utf-8');res.end(html);return;
 }
 const name=pathname.slice(1);
 if(!allowed.has(name)){res.writeHead(404);res.end();return;}
 res.setHeader('Content-Type',name.endsWith('.css')?'text/css; charset=utf-8':'text/javascript; charset=utf-8');
 res.end(fs.readFileSync(path.join(admin,name)));
}).listen(8774,'127.0.0.1',()=>console.log('確認用fixture: http://127.0.0.1:8774/index.html#/（外部通信・実保存なし）'));
