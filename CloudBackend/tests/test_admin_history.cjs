const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
function historyContext() {
  const source = fs.readFileSync(path.join(__dirname, '../admin/app.js'), 'utf8');
  const context = {state: {jobs: [], jobCursor: null}, Map, Date, $: () => ({textContent:""})};
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('function jobResult('), source.indexOf('let operationCheckedAt')), context);
  vm.runInContext(source.slice(source.indexOf('async function fetchAllStatistics('), source.indexOf('async function loadPosts(')), context);
  context.renderJobs = () => {};
  return context;
}
test('success, failure and skip filters include every stored result type', () => {
  const c = historyContext();
  for (const state of ['posted', 'article']) assert.equal(c.jobResult({state}), 'success');
  for (const state of ['skipped', 'repeated', 'cancelled']) assert.equal(c.jobResult({state}), 'skipped');
  assert.equal(c.jobResult({state: 'failed'}), 'failed');
  assert.equal(c.jobResult({state: 'running'}), 'running');
});
test('reasons distinguish empty output, repetition, settings changes and failures', () => {
  const c = historyContext();
  assert.match(c.jobReason({state: 'skipped'}), /過去の記録には理由が残っていない/);
  assert.match(c.jobReason({state: 'repeated'}), /類似/);
  assert.match(c.jobReason({state: 'cancelled'}), /設定/);
  assert.match(c.jobReason({state: 'failed', errorCode: 'HTTPError'}), /外部API/);
  assert.match(c.jobReason({state: 'failed', errorCode: 'unknown'}), /記録/);
  assert.match(c.jobReason({state: 'article'}), /ブログ記事/);
});
test('additional pages deduplicate jobs; refresh replaces the loaded snapshot', () => {
  const c = historyContext();
  c.acceptJobs({items: [{id:'a'}, {id:'b'}], cursor:'page-2'});
  c.acceptJobs({items: [{id:'b'}, {id:'c'}], cursor:null}, true);
  assert.deepEqual(Array.from(c.state.jobs, j => j.id), ['a','b','c']);
  assert.equal(c.state.jobCursor, null);
  c.acceptJobs({items: [{id:'d'}], cursor:'new-page'});
  assert.deepEqual(Array.from(c.state.jobs, j => j.id), ['d']);
});
test('failed additional fetch retains jobs and cursor for retry', async () => {
  const c = historyContext();
  c.acceptJobs({items:[{id:'a'}],cursor:'next'});
  c.api = async () => { throw Error('network'); };
  await assert.rejects(c.loadJobs(true), /network/);
  assert.equal(c.state.jobCursor, 'next');
  assert.deepEqual(Array.from(c.state.jobs, j => j.id), ['a']);
});

test('recorded reasons distinguish intentional skips from generation failures', () => {
  const c = historyContext();
  for (const [errorCode, expected] of Object.entries({preflight_unchanged_sources:'呼び出す前', skip_no_new_topic:'新しい話題', skip_insufficient_sources:'根拠', skip_repeated_topic:'同じ話題', skip_empty_body:'具体的な理由'}))
    assert.ok(c.jobReason({state:'skipped', errorCode}).includes(expected));
  for (const [errorCode, expected] of Object.entries({ai_output_limit:'上限', ai_refusal:'拒否', ai_content_filter:'フィルター', ai_empty_response:'生成失敗', ai_incomplete:'完了しません', 'AI接続エラー HTTP 429':'利用制限'}))
    assert.ok(c.jobReason({state:'failed', errorCode}).includes(expected));
});
