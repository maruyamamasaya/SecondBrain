const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
function postContext() {
  const source = fs.readFileSync(path.join(__dirname, '../admin/app.js'), 'utf8');
  const c = {state:{posts:[],postCursor:null}, Map, URL, $: () => ({textContent:""})};
  vm.createContext(c);
  vm.runInContext(source.slice(source.indexOf('function renderPosts('), source.indexOf('function jobResult(')), c);
  c.renderPosts = () => {};
  return c;
}
test('source links allow HTTPS but reject executable URLs and embedded credentials', () => {
  const c = postContext();
  assert.equal(c.safeSourceURL('https://example.com/news'), 'https://example.com/news');
  for (const url of ['javascript:alert(1)', 'data:text/html,test', 'http://example.com', 'https://user:secret@example.com', 'bad']) {
    assert.equal(c.safeSourceURL(url), null);
  }
});
test('post totals fetch every page, deduplicate and replace only after completion', async () => {
  const c=postContext(), calls=[];
  c.api=async path=>{calls.push(path);return path.includes('cursor=') ? {items:[{id:'b'},{id:'c'}],cursor:null} : {items:[{id:'a'},{id:'b'}],cursor:'next'};};
  await c.loadPosts();
  assert.equal(calls.length,2);assert.match(calls[1],/cursor=next/);
  assert.deepEqual(Array.from(c.state.posts,p=>p.id),['a','b','c']);assert.equal(c.state.postCursor,null);
  c.api=async()=>({items:[{id:'d'}],cursor:null});await c.loadPosts();
  assert.deepEqual(Array.from(c.state.posts,p=>p.id),['d']);
});
test('failed additional post fetch keeps the snapshot and cursor for retry', async () => {
  const c=postContext();
  c.state.posts=[{id:'a'}];c.state.postCursor='next';
  c.api=async()=>{throw Error('network');};
  await assert.rejects(c.loadPosts(true),/network/);
  assert.equal(c.state.postCursor,'next');
  assert.equal(c.state.posts[0].id,'a');
});

test('post details prefer referenced images and hide failed image without requesting S3', async () => {
 const c=postContext(), els=new Map();
 const element=()=>({children:[],append(...items){for(const x of items)x.parent=this;this.children.push(...items);},replaceChildren(){this.children=[];},remove(){this.parent.children=this.parent.children.filter(x=>x!==this);},showModal(){this.open=true;}});
 c.$=id=>{if(!els.has(id))els.set(id,element());return els.get(id);};
 c.document={createElement:element};c.date=x=>x;c.article=()=>element();
 c.api=async()=>{throw Error('S3 images must not be fetched');};
 await c.openPost({id:'n',body:'本文',imageState:'source_only',images:[{index:0}],sources:[{id:'web-one',title:'記事',url:'https://example.com/news',imageURL:'https://cdn.example.com/a.jpg'}]});
 assert.equal(c.$('post-body').textContent,'本文');
 const img=c.$('post-images').children[0].children[0];assert.equal(img.src,'https://cdn.example.com/a.jpg');
 img.onerror();assert.equal(c.$('post-images').children.length,0);assert.equal(c.$('post-image-status').textContent,'画像なし（本文のみ）');
});

test('incomplete pages and repeated cursors never replace the previous total',async()=>{
 const c=postContext();c.state.posts=[{id:'saved'}];
 c.api=async path=>{if(path.includes('cursor='))throw Error('offline');return {items:[{id:'new'}],cursor:'next'};};
 await assert.rejects(c.loadPosts(),/offline/);assert.equal(c.state.posts[0].id,'saved');
 c.api=async()=>({items:[{id:'new'}],cursor:'same'});
 await assert.rejects(c.loadPosts(),/完了できません/);assert.equal(c.state.posts[0].id,'saved');
});
test('full statistics preserve anonymous audit records and encode page cursors',async()=>{
 const c=postContext(),calls=[];
 c.api=async path=>{calls.push(path);return calls.length===1?{items:[{action:'a'},{action:'a'}],cursor:'a+/='}:{items:[{action:'b'}],cursor:null};};
 const result=await c.fetchAllStatistics('/v1/audit');assert.equal(result.items.length,3);assert.match(calls[1],/a%2B%2F%3D/);
 const html=fs.readFileSync(path.join(__dirname,'../admin/index.html'),'utf8').replace(/<svg\b[^>]*>[\s\S]*?<\/svg>/g,'');
 assert.match(html,/<details><summary>AI別の投稿件数<\/summary>/);
 assert.match(html,/<details><summary>AI別の概算費用<\/summary>/);
});
