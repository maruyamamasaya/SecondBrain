/* 個人端末のログイン維持。短期access tokenを更新し、ログアウト時はrefresh tokenを失効する。 */
'use strict';
window.SecondBrainAuth = (() => {
  const key = 'secondbrain.admin.refresh';
  let refreshing, sessionVersion = 0;
  function clear() {
    sessionVersion++; refreshing = undefined;
    sessionStorage.removeItem('accessToken'); sessionStorage.removeItem('expiresAt'); localStorage.removeItem(key);
  }
  function save(data) {
    if (typeof data.access_token !== 'string' || !Number.isFinite(data.expires_in)) throw new Error('認証応答を確認できませんでした。');
    sessionVersion++; refreshing = undefined;
    sessionStorage.setItem('accessToken', data.access_token);
    sessionStorage.setItem('expiresAt', String(Date.now() + data.expires_in * 1000 - 30000));
    if (data.refresh_token) localStorage.setItem(key, data.refresh_token);
  }
  async function token() {
    const current = sessionStorage.getItem('accessToken');
    if (current && Date.now() < Number(sessionStorage.getItem('expiresAt') || 0)) return current;
    const refresh = localStorage.getItem(key);
    if (!refresh) return null;
    if (!refreshing) {
      const version = sessionVersion;
      const pending = (async () => {
      const config = window.SECONDBRAIN_CONFIG;
      const response = await fetch(`${config.loginDomain}/oauth2/token`, {method: 'POST', credentials: 'omit',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams({grant_type: 'refresh_token', client_id: config.clientId, refresh_token: refresh})});
      // 成功だけでなくinvalid_grantも、開始時のログインにだけ適用する。
      if (version !== sessionVersion || localStorage.getItem(key) !== refresh) return null;
      if (!response.ok) {
        if (response.status === 400 || response.status === 401) { clear(); return null; }
        throw new Error('認証を更新できません。通信を確認して再試行してください。');
      }
      const data = await response.json();
      // 通信中にログアウトした認証を復活させない。
      if (version !== sessionVersion || localStorage.getItem(key) !== refresh) return null;
      save(data); return data.access_token;
      })().finally(() => { if (refreshing === pending) refreshing = undefined; });
      refreshing = pending;
    }
    return refreshing;
  }
  async function refreshAfter401(rejected) {
    if (sessionStorage.getItem('accessToken') === rejected) sessionStorage.setItem('expiresAt', '0');
    return token();
  }
  async function logout() {
    const refresh = localStorage.getItem(key); clear();
    if (refresh) {
      const config = window.SECONDBRAIN_CONFIG;
      const response = await fetch(`${config.loginDomain}/oauth2/revoke`, {method: 'POST', credentials: 'omit',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams({client_id: config.clientId, token: refresh})});
      if (!response.ok) throw new Error('端末のログイン情報は削除しましたが、サーバーの失効処理は未確認です。');
    }
  }
  return {save, token, clear, logout, refreshAfter401};
})();
