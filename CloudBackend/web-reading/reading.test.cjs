const { test } = require("node:test");
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");
const fs = require("node:fs");
const bundle = fs.readFileSync(__dirname + "/../admin/reading.js", "utf8");
const tick = () => new Promise((r) => setTimeout(r, 35));
function setup(api) {
  const dom = new JSDOM(
    '<div id="blog-root"></div><div id="letters-root"></div>',
    { runScripts: "outside-only", url: "https://example.test" },
  );
  dom.window.api = api;
  dom.window.eval(bundle);
  return dom;
}
test("blog keeps page on failure, retries cursor and renders only safe article text", async () => {
  let calls = [],
    fail = true;
  const dom = setup(async (path) => {
    calls.push(path);
    if (path.includes("?")) {
      if (fail) {
        fail = false;
        throw Error();
      }
      return { items: [], after: "cursor", hasMore: false };
    }
    return {
      items: [
        {
          id: "a",
          title: "記事",
          personaName: "AI",
          createdAt: "2026-11-22T00:00:00Z",
          html: '<article><h1>題名</h1><script>evil()</script><p onclick="evil()">本文<img src="https://evil.test"></p><iframe></iframe></article>',
        },
      ],
      after: "cursor",
      hasMore: true,
    };
  });
  dom.window.SecondBrainReading.show("blog");
  await tick();
  await tick();
  const buttons = () => [...dom.window.document.querySelectorAll("button")];
  buttons()
    .find((b) => b.textContent === "さらに読み込む")
    .click();
  await tick();
  assert.match(dom.window.document.body.textContent, /取得できません/);
  assert.match(dom.window.document.body.textContent, /記事/);
  buttons()
    .find((b) => b.textContent === "再試行")
    .click();
  await tick();
  assert.equal(calls.at(-1), "/v1/articles?after=cursor");
  buttons()
    .find((b) => b.textContent === "記事")
    .click();
  await tick();
  assert.match(dom.window.document.body.textContent, /本文/);
  assert.equal(
    dom.window.document.querySelectorAll("script,img,iframe,[onclick]").length,
    0,
  );
  dom.window.close();
});
test("letter read receipt and logout dispose private content and pending requests", async () => {
  let resolve;
  const dom = setup(async (path, method) =>
    method === "PUT"
      ? { readAt: "2026-11-22T00:00:00Z" }
      : {
          items: [
            {
              id: "l",
              senderName: "差出人",
              body: "秘密のレター",
              matchReason: "理由",
              createdAt: "2026-11-22T00:00:00Z",
            },
          ],
          after: "",
          hasMore: false,
        },
  );
  dom.window.SecondBrainReading.show("letters");
  await tick();
  await tick();
  [...dom.window.document.querySelectorAll("button")]
    .find((b) => b.textContent.includes("未読"))
    .click();
  await tick();
  assert.match(dom.window.document.body.textContent, /秘密のレター/);
  dom.window.SecondBrainReading.reset();
  await tick();
  assert.doesNotMatch(dom.window.document.body.textContent, /秘密/);
  dom.window.api = () => new Promise((r) => (resolve = r));
  dom.window.SecondBrainReading.show("letters");
  await tick();
  dom.window.SecondBrainReading.reset();
  resolve({
    items: [{ id: "late", senderName: "漏洩", createdAt: "2026-11-22" }],
    hasMore: false,
  });
  await tick();
  assert.equal(dom.window.document.body.textContent, "");
  dom.window.close();
});

test('reader waits for shared bootstrap and retries a failed refresh from the first page', async () => {
  const calls = [];
  let fail = false;
  const dom = setup(async path => {
    calls.push(path);
    if (fail) { fail = false; throw Error(); }
    return {items:[{id:'a',title:'記事',createdAt:'2026-11-22',html:'<article><p>本文</p></article>'}],after:'cursor',hasMore:true};
  });
  dom.window.workspaceBootstrapping = true;
  dom.window.SecondBrainReading.show('blog');
  await tick(); assert.equal(calls.length, 0);
  dom.window.workspaceBootstrapping = false;
  dom.window.SecondBrainReading.resume();
  await tick(); await tick();
  fail = true;
  [...dom.window.document.querySelectorAll('button')].find(b=>b.textContent==='最新に更新').click();
  await tick();
  [...dom.window.document.querySelectorAll('button')].find(b=>b.textContent==='再試行').click();
  await tick();
  assert.equal(calls.at(-1),'/v1/articles');
  dom.window.close();
});
test('quick composer is a keyboard button and delegates without making an API request',async()=>{
 const dom=new JSDOM('<div id="quick-composer-root"></div>',{runScripts:'outside-only',url:'https://example.test'});
 let opened=0,calls=0;dom.window.api=()=>{calls++;};dom.window.SecondBrainWorkspace={compose:()=>opened++};
 dom.window.eval(bundle);await tick();
 const button=dom.window.document.querySelector('button');assert.equal(button.type,'button');assert.equal(button.textContent,'投稿を書く');
 button.click();assert.equal(opened,1);assert.equal(calls,0);dom.window.close();
});

test('direct reading details find later pages, retry the same cursor and handle missing items',async()=>{
 const calls=[];let fail=true;
 const dom=setup(async path=>{
   calls.push(path);
   if(path.includes('?')) { if(fail){fail=false;throw Error('offline');}return{items:[{id:'target',title:'詳細',html:'<p>対象本文</p>',createdAt:'2026-11-22'}],hasMore:false}; }
   return{items:[{id:'first',title:'先頭',html:'<p>先頭本文</p>',createdAt:'2026-11-22'}],after:'next-page',hasMore:true};
 });
 dom.window.SecondBrainNavigation={readingBack(){dom.window.SecondBrainReading.show('blog');}};
 dom.window.SecondBrainReading.show('blog','target');await tick();await tick();await tick();
 assert.match(dom.window.document.body.textContent,/取得できません/);
 [...dom.window.document.querySelectorAll('button')].find(b=>b.textContent==='再試行').click();await tick();await tick();
 assert.equal(calls.at(-1),'/v1/articles?after=next-page');assert.match(dom.window.document.body.textContent,/対象本文/);
 dom.window.SecondBrainReading.show('blog','missing');await tick();assert.match(dom.window.document.body.textContent,/見つかりません/);
 [...dom.window.document.querySelectorAll('button')].find(b=>b.textContent==='一覧へ戻る').click();await tick();
 assert.match(dom.window.document.body.textContent,/詳細/);assert.equal(dom.window.document.querySelector('.reading-detail'),null);dom.window.close();
});
test('reading navigation delegates detail and list routes; failed receipts retry only after reopening',async()=>{
 let receipts=0;const routes=[];
 const dom=setup(async(path,method)=>{
   if(method==='PUT'){receipts++;throw Error('offline');}
   return{items:[{id:'a',senderName:'送信者',body:'本文',createdAt:'2026-11-22'}],hasMore:false};
 });
 dom.window.SecondBrainNavigation={reading(kind,id){routes.push([kind,id]);dom.window.SecondBrainReading.show(kind,id);},readingBack(kind){routes.push([kind,null]);dom.window.SecondBrainReading.show(kind);}};
 dom.window.SecondBrainReading.show('letters');await tick();await tick();
 const open=()=>[...dom.window.document.querySelectorAll('button')].find(b=>b.textContent.includes('未読')).click();
 open();await tick();await tick();assert.equal(receipts,1);assert.match(dom.window.document.body.textContent,/既読を保存できません/);
 [...dom.window.document.querySelectorAll('button')].find(b=>b.textContent==='一覧へ戻る').click();await tick();open();await tick();assert.equal(receipts,2);
 assert.deepEqual(routes,[['letters','a'],['letters',null],['letters','a']]);dom.window.close();
});
