/* 表示専用。認証情報・人物像・フォロー状態は保存しない。保存できない環境では通常取得する。 */
'use strict';
window.SecondBrainPersonaCache = (() => {
  const prefix = 'secondbrain.persona-display.v1:', maxChars = 1000000, maxAge = 7 * 86400000;
  let key = null, epoch = 0;
  function open(token) {
    epoch++;
    try {
      const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
      const claims = JSON.parse(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, '=')));
      key = typeof claims.sub === 'string' ? prefix + window.SECONDBRAIN_CONFIG.apiUrl + ':' + claims.sub : null;
    } catch { key = null; }
  }
  function read() {
    try {
      const data = JSON.parse(localStorage.getItem(key) || 'null');
      return key && data && Number.isFinite(data.savedAt) && Date.now() >= data.savedAt && Date.now() - data.savedAt < maxAge && Array.isArray(data.items) && data.items.length <= 200 && data.items.every(p => p && typeof p.id === 'string' && typeof p.name === 'string') ? data : {items: [], icons: {}};
    } catch { return {items: [], icons: {}}; }
  }
  function write(data) {
    if (!key) return;
    try {
      let text = JSON.stringify(data);
      while (text.length > maxChars && Object.keys(data.icons).length) {
        delete data.icons[Object.keys(data.icons)[0]]; text = JSON.stringify(data);
      }
      if (text.length <= maxChars) localStorage.setItem(key, text);
    } catch { /* 容量超過・保存拒否は表示を妨げない。 */ }
  }
  function save(items) {
    const data = read();
    data.items = items.map(p => {
      const item = {};
      for (const field of ['id', 'name', 'headerTemplateId', 'displayTitle', 'introduction', 'role', 'topics', 'accountRole', 'handle', 'archiveHandle', 'updatedAt']) {
        if (typeof p[field] === 'string') item[field] = p[field];
      }
      if (p.icon && /^[a-f0-9]{64}$/.test(p.icon.sha256)) item.icon = {sha256: p.icon.sha256};
      return item;
    });
    const valid = new Set(data.items.filter(p => p.icon).map(p => p.id + ':' + p.icon.sha256));
    data.icons = Object.fromEntries(Object.entries(data.icons || {}).filter(([id]) => valid.has(id)));
    data.savedAt = Date.now(); write(data);
  }
  const pendingImages = new Map();
  const imageCachePrefix = 'secondbrain.verified-images.v1:';
  let trimPending = Promise.resolve();
  async function trimImages(store) {
    const keys = await store.keys(); let size = 0;
    const rows = await Promise.all(keys.map(async request => {
      const response = await store.match(request);
      return {request, size: Number(response?.headers.get('X-Image-Size')) || 0};
    }));
    for (const row of rows) size += row.size;
    while (rows.length && (rows.length > 128 || size > 48 * 1024 * 1024)) {
      const row = rows.shift(); await store.delete(row.request); size -= row.size;
    }
  }
  async function image(id, sha, load) {
    if (!/^[a-f0-9]{64}$/.test(sha) || !key) return load();
    const storageKey = key + ':images', generation = epoch, identity = id + ':' + sha;
    const jobKey = storageKey + ':' + generation + ':' + identity;
    if (pendingImages.has(jobKey)) return pendingImages.get(jobKey);
    const job = (async () => {
      let entries = {};
      try { entries = JSON.parse(localStorage.getItem(storageKey) || '{}') || {}; } catch {}
      let store = null;
      const cacheName = imageCachePrefix + storageKey;
      const request = 'https://secondbrain.invalid/images/' + encodeURIComponent(identity);
      let cached = entries[identity];
      try {
        if (typeof caches !== 'undefined') {
          store = await caches.open(cacheName);
          const response = await store.match(request);
          if (response) cached = await response.json();
        }
      } catch { store = null; }

      let data = cached && Date.now() >= cached.at && Date.now() - cached.at < maxAge ? cached.data : null;
      async function valid(value) {
        if (value?.sha256 !== sha || typeof value.jpeg !== 'string' || value.jpeg.length > 8000000) return false;
        try {
          const bytes = Uint8Array.from(atob(value.jpeg), c => c.charCodeAt(0));
          const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), b => b.toString(16).padStart(2, '0')).join('');
          return digest === sha;
        } catch { return false; }
      }
      if (!await valid(data)) {
        data = await load();
        if (!await valid(data)) throw Error('画像を確認できません');
      }
      if (generation === epoch) {
        try {
          if (store) {
            const text = JSON.stringify({at: Date.now(), data});
            await store.delete(request);
            await store.put(request, new Response(text, {headers: {'Content-Type': 'application/json', 'X-Image-Size': String(new Blob([text]).size)}}));
            if (generation !== epoch) { await caches.delete(cacheName); return data; }
            trimPending = trimPending.catch(() => {}).then(() => trimImages(store));
            await trimPending;
            return data;
          }
          // 並行取得が先に保存した画像も保持する。
          entries = JSON.parse(localStorage.getItem(storageKey) || '{}') || {};
          delete entries[identity]; entries[identity] = {at: Date.now(), data};
          let text = JSON.stringify(entries);
          while (text.length > 3000000 && Object.keys(entries).length) {
            delete entries[Object.keys(entries)[0]]; text = JSON.stringify(entries);
          }
          localStorage.setItem(storageKey, text);
        } catch { /* 保存拒否時も取得済み画像を表示する。 */ }
      }
      return data;
    })();
    pendingImages.set(jobKey, job);
    try { return await job; } finally { pendingImages.delete(jobKey); }
  }
  function clear() {
    epoch++;
    if (typeof caches !== 'undefined') caches.keys().then(names => Promise.all(names.filter(name => name.startsWith(imageCachePrefix)).map(name => caches.delete(name)))).catch(() => {});
    try { for (const k of Object.keys(localStorage)) if (k.startsWith(prefix)) localStorage.removeItem(k); } catch {}
    key = null;
  }
  return {open, clear, image, generation: () => epoch,
    items: () => read().items.map(p => ({...p, cachedDisplayOnly: true})),
    save,
    icon: id => read().icons?.[id],
    removeIcon(id) { const data = read(); if (data.icons) delete data.icons[id]; write(data); },
    saveIcon(id, src, generation) {
      if (generation !== epoch) return;
      const data = read(); data.icons = data.icons || {}; delete data.icons[id]; data.icons[id] = src; write(data);
    }
  };
})();
