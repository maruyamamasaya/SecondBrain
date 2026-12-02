const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.SECONDBRAIN_API_APP || require('node:path').join(__dirname, '../admin/app.js'), 'utf8');
function setup(responses, options = {}) {
  let calls = 0;
  const clock = options.clock || {now: 0};
  const starts = [];
  const context = {TypeError, Error, Promise, JSON, config: {apiUrl: 'https://api.example'},
    Date: {now: () => clock.now},
    window: {SecondBrainAuth: {token: options.token || (async () => 'test-token'), clear() {}}}, showLogin() {},
    navigator: options.navigator,
    localStorage: options.localStorage,
    setTimeout: (callback, delay) => { options.onTimer?.(delay); return setTimeout(() => { clock.now += delay; callback(); }, 1); },
    fetch: async () => { starts.push(clock.now); const ordinal = calls++; const value = responses[Math.min(ordinal, responses.length - 1)]; if (options.beforeResponse) await options.beforeResponse(ordinal); if (value instanceof Error) throw value; return {status: value, ok: value === 200, json: async () => value === 200 ? {ok:true} : {message:'一時エラー'}}; }};
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('async function api('), source.indexOf('function showLogin()')) + '\nglobalThis.call = api;', context);
  return {call: context.call, calls: () => calls, starts};
}
function sharedBrowser() {
  let tail = Promise.resolve();
  const values = new Map();
  return {clock: {now: 0}, localStorage: {getItem: key => values.get(key), setItem: (key, value) => values.set(key, value)},
    navigator: {locks: {request(name, work) { const next = tail.then(work); tail = next.catch(() => {}); return next; }}}};
}
test('two browser tabs share request spacing instead of each spending the Gateway limit', async () => {
  const browser = sharedBrowser(), first = setup([200], browser), second = setup([200], browser);
  await Promise.all(Array.from({length: 12}, (_, i) => (i % 2 ? first : second).call('/v1/posts/' + i)));
  const starts = [...first.starts, ...second.starts].sort((a,b) => a-b);
  assert.equal(starts.length, 12);
  for (let i = 1; i < starts.length; i++) assert.ok(starts[i] - starts[i-1] >= 350);
});
test('a 429 in one tab delays a subsequent read in another tab', async () => {
  const browser = sharedBrowser(), first = setup([429], browser), second = setup([200], browser);
  await assert.rejects(first.call('/v1/settings', 'PUT', {}));
  await second.call('/v1/personas');
  assert.ok(second.starts[0] - first.starts[0] >= 2000);
});
test('another tab can publish a cooldown while a request is already sleeping', async () => {
  let releaseResponse;
  const response = new Promise(resolve => { releaseResponse = resolve; });
  const browser = sharedBrowser();
  const first = setup([429], {...browser, beforeResponse: () => response});
  const second = setup([200], {...browser, onTimer: () => releaseResponse()});
  await Promise.all([assert.rejects(first.call('/v1/settings', 'PUT', {})), second.call('/v1/personas')]);
  assert.ok(second.starts[0] - first.starts[0] >= 2000);
});
test('blocked browser storage keeps the local request queue usable', async () => {
  const browser = sharedBrowser();
  browser.localStorage = {getItem() {throw Error('denied');}, setItem() {throw Error('denied');}};
  const env = setup([200], browser);
  await Promise.all([env.call('/v1/posts'), env.call('/v1/personas')]);
  assert.ok(env.starts[1] - env.starts[0] >= 350);
});
test('authentication change while waiting cancels old queued requests', async () => {
  let resolveToken;
  const gate = new Promise(resolve => {resolveToken = resolve;});
  const env = setup([200], {token: () => gate});
  const first = assert.rejects(env.call('/v1/posts'), /ログイン状態が変わった/);
  const second = assert.rejects(env.call('/v1/personas'), /ログイン状態が変わった/);
  await Promise.resolve();
  env.call.sessionVersion = 1;
  resolveToken('old-token');
  await Promise.all([first, second]);
  assert.equal(env.calls(), 0);
});
test('slow shared authentication cannot release queued requests as a burst', async () => {
  let resolveToken, tokenCalls = 0;
  const token = new Promise(resolve => { resolveToken = resolve; });
  const env = setup([200], {token: () => { tokenCalls++; return token; }});
  const pending = Promise.all(Array.from({length: 12}, (_, i) => env.call('/v1/posts/' + i)));
  await new Promise(resolve => setTimeout(resolve, 25));
  const waitingTokenCalls = tokenCalls;
  resolveToken('test-token');
  await pending;
  assert.equal(waitingTokenCalls, 1);
  assert.equal(env.calls(), 12);
  for (let i = 1; i < env.starts.length; i++) assert.ok(env.starts[i] - env.starts[i - 1] >= 350);
});
test('a 429 received during another request wait extends that pending wait', async () => {
  const env = setup([429,200]);
  const write = assert.rejects(env.call('/v1/settings', 'PUT', {}), /通信が混み合っています/);
  const read = env.call('/v1/personas');
  await Promise.all([write, read]);
  assert.equal(env.calls(), 2);
  assert.ok(env.starts[1] - env.starts[0] >= 2000);
});
test('concurrent page and image requests share a paced queue', async () => {
  const env = setup([200]);
  await Promise.all(Array.from({length: 12}, (_, i) => env.call('/v1/posts/' + i)));
  assert.equal(env.calls(), 12);
  for (let i = 1; i < env.starts.length; i++) assert.ok(env.starts[i] - env.starts[i - 1] >= 350);
});
test('a throttled write pauses subsequent reads without resending the write', async () => {
  const env = setup([429,200]);
  await assert.rejects(env.call('/v1/settings', 'PUT', {}), /通信が混み合っています/);
  await env.call('/v1/personas');
  assert.equal(env.calls(), 2);
  assert.ok(env.starts[1] - env.starts[0] >= 2000);
});
test('read requests recover from throttle and temporary network failure', async () => {
  const env = setup([429, new TypeError('Failed to fetch'), 200]);
  assert.equal((await env.call('/v1/personas?assets=1')).ok, true);
  assert.equal(env.calls(), 3);
});
test('write requests and authentication errors are never automatically resent', async () => {
  for (const method of ['POST','PUT','DELETE']) {
    const env = setup([429,200]);
    await assert.rejects(env.call('/v1/personas/id', method, {}));
    assert.equal(env.calls(), 1);
  }
  const env = setup([401,200]);
  await assert.rejects(env.call('/v1/personas'));
  assert.equal(env.calls(), 1);
});
test('persistent throttling stops after three read attempts', async () => {
  const env = setup([429]);
  await assert.rejects(env.call('/v1/personas'));
  assert.equal(env.calls(), 3);
});
