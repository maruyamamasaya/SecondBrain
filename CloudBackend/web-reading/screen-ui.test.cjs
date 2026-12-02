const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const {JSDOM}=require('jsdom');
const pause=()=>new Promise(r=>setTimeout(r,20));
test('learning filters combine folders and saved status, survive list refresh, and clear without changing search',async()=>{
 const dom=new JSDOM('<input id="query" value="RAG"><div id="learn-root"><div class="reading-list"><article><p class="meta">学習/a.md お気に入り</p></article><article><p class="meta">仕事/b.md 読了</p></article><article><p class="meta">学習/c.md</p></article></div></div>',{runScripts:'outside-only'}),w=dom.window,d=w.document;w.requestAnimationFrame=fn=>w.setTimeout(fn,0);w.eval(fs.readFileSync(__dirname+'/../admin/screen-ui.js','utf8'));
 const change=(index,value)=>{const select=d.querySelectorAll('.learning-filters select')[index];select.value=value;select.dispatchEvent(new w.Event('change'));};const shown=()=>[...d.querySelectorAll('article')].filter(el=>!el.hidden).length;
 change(0,'学習');assert.equal(shown(),2);change(1,'favorite');assert.equal(shown(),1);
 const article=d.createElement('article');article.innerHTML='<p class="meta">学習/d.md お気に入り</p>';d.querySelector('.reading-list').append(article);await pause();assert.equal(shown(),2);assert.equal(d.querySelectorAll('.learning-filters').length,1);
 d.querySelector('.learning-filters button').click();assert.equal(shown(),4);assert.equal(d.getElementById('query').value,'RAG');change(1,'completed');assert.equal(shown(),1);change(0,'学習');assert.equal(shown(),0);dom.window.close();
});
test('distribution preserves required IDs while exposing AI creation and search before secondary settings',()=>{
 const html=fs.readFileSync(__dirname+'/../admin/index.html','utf8');const d=new JSDOM(html).window.document;
 for(const id of ['new-persona','persona-dialog','persona-search','personas','documents','document-search','documents-input','settings-form','secret-form','operation-history','operation-title','public-feed-toggle','news-toggle'])assert.equal(d.querySelectorAll('[id="'+id+'"]').length,1,id);
 assert.ok(d.querySelector('#panel-people .section-head #new-persona'));assert.ok(d.querySelector('.document-import-tools #documents-input'));
 assert.equal(d.querySelector('#document-search').closest('label').previousElementSibling.tagName,'H2');assert.equal(d.querySelectorAll('.section-jumps button').length,3);
});
test('loading does not present an unconfirmed zero as a filter result',async()=>{const dom=new JSDOM('<div id="learn-root"><p role="status">学習記事を読み込み中…</p><div class="reading-list"></div></div>',{runScripts:'outside-only'});const w=dom.window;w.requestAnimationFrame=fn=>w.setTimeout(fn,0);w.eval(fs.readFileSync(__dirname+'/../admin/screen-ui.js','utf8'));assert.equal(w.document.querySelector('.learning-filters').hidden,true);w.document.querySelector('[role=status]').remove();await pause();assert.equal(w.document.querySelector('.learning-filters').hidden,false);assert.match(w.document.querySelector('.learning-filter-count').textContent,/表示 0件/);dom.window.close();});
