const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');
test('existing SVG plus and literal plus do not accumulate; the composer heading stays plain',()=>{
 const dom=new JSDOM('<button id="home-compose"><svg data-ui-icon="plus"></svg><svg data-ui-icon="plus"></svg>＋　新しい投稿</button><h2 id="shared-compose-title"><svg data-ui-icon="plus"></svg>新しい投稿</h2>',{runScripts:'outside-only'});
 dom.window.MutationObserver=class{observe(){}};dom.window.requestAnimationFrame=fn=>fn();dom.window.eval(fs.readFileSync(__dirname+'/../admin/icons.js','utf8'));
 const button=dom.window.document.getElementById('home-compose');
 for(let i=0;i<5;i++)dom.window.SecondBrainIcons.decorate();
 assert.equal(button.querySelectorAll('svg').length,1);assert.equal(button.textContent,'新しい投稿');
 const heading=dom.window.document.getElementById('shared-compose-title');assert.equal(heading.querySelectorAll('svg').length,0);assert.equal(heading.textContent,'新しい投稿');
 dom.window.close();
});
test('article titles and body headings stay free of automatic UI decoration',()=>{
 const dom=new JSDOM('<div class="reading-list"><h3><svg data-ui-icon="plus"></svg><button><svg data-ui-icon="plus"></svg>新しい記事</button></h3></div><div class="reading-body"><h2><svg data-ui-icon="users"></svg>AIの使い方</h2></div>',{runScripts:'outside-only'});
 dom.window.MutationObserver=class{observe(){}};dom.window.requestAnimationFrame=fn=>fn();
 dom.window.eval(fs.readFileSync(__dirname+'/../admin/icons.js','utf8'));
 assert.equal(dom.window.document.querySelectorAll('svg').length,0);
 assert.equal(dom.window.document.querySelector('h3').textContent,'新しい記事');dom.window.close();
});
