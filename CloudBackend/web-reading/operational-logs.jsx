import React, {useState} from 'react';
import {createRoot} from 'react-dom/client';

export function costWarning(cost, now = new Date()) {
  const checked = Date.parse(cost?.checkedAt || '');
  const yesterday = new Date(now.getTime() - 86400000).toISOString().slice(0, 10);
  const day = cost?.daily?.find(row => row.date === yesterday);
  if (cost?.state !== 'ok' || !Number.isFinite(checked) || !day)
    return 'AWSの日別費用は未確認です。「費用・使用量」で費用を取得してください。';
  const warnings = day.services.filter(row => Number.isFinite(Number(row.amount)) && Number(row.amount) >= 1)
    .map(row => `${Number(row.amount) >= 3 ? '警告' : '注意'}：${row.name} ${Number(row.amount).toFixed(2)} USD`);
  const stale = now.getTime() - checked > 48 * 3600000 || checked > now.getTime();
  return `${day.date}（UTCの1日分）：` + (warnings.join(' ／ ') || '取得値では1 USD以上のサービスはありません。') +
    ' 注意1 USD・警告3 USD。請求反映に遅延があり、リアルタイム予測・自動停止・メール通知はありません。' +
    (stale ? ' 費用情報を再取得してください。' : '');
}

const time = value => value ? new Date(value).toLocaleString('ja-JP', {timeZone:'Asia/Tokyo'}) : '未記録';

function Logs() {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  async function load(save = false) {
    const session = api.sessionVersion || 0;
    setBusy(true); setError('');
    try {
      const result = await api('/v1/operational-logs', save ? 'PUT' : 'GET', save ? {} : undefined);
      if (session === (api.sessionVersion || 0)) setData(result);
    } catch (e) { if (session === (api.sessionVersion || 0)) setError(e.message); }
    finally { if (session === (api.sessionVersion || 0)) setBusy(false); }
  }
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:'application/json'}));
    const link = document.createElement('a'); link.href = url; link.download = 'secondbrain-operations.json'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section className="card" aria-labelledby="operational-log-title">
    <h2 id="operational-log-title">エラーログ・AWS費用警告</h2>
    <p>保存済み実行履歴を確認します。表示だけでは有料の費用照会やAI生成を行いません。</p>
    <button disabled={busy} onClick={() => load()}>ログを確認・更新</button>{' '}
    <button disabled={busy} onClick={() => load(true)}>確認結果をS3にJSON保存</button>{' '}
    {data && <button disabled={busy} onClick={download}>JSONをダウンロード</button>}
    <p role="status">{busy ? '確認中…' : error || (data ? `確認：${time(data.checkedAt)}（日本時間）` : 'まだ確認していません。')}</p>
    {data && <>
      <p>{data.notice}</p><p>{costWarning(data.costs)}</p>
      <p>当月費用：{data.costs?.amount ?? '未取得'} {data.costs?.currency || ''} ／ 取得：{time(data.costs?.checkedAt)}。AWSアカウント全体・OpenAI費用は別です。</p>
      <p>確認範囲：実行履歴{data.historyCount}件、{time(data.historyOldestAt)}以降。{data.historyTruncated ? '取得上限のため、それ以前は未確認です。' : ''}</p>
      <p>JSON保存先：非公開S3（所有者認証が必要）。保存操作時の内容で上書きし、自動更新ではありません。</p>
      <h3>失敗した実行（{data.failures.length}件）</h3>
      {data.failures.length === 0 ? <p>確認範囲内に失敗した実行はありません。</p> : <ul>{data.failures.map((row, i) => <li key={row.id || i}>{time(row.finishedAt || row.createdAt)}：{row.errorCode || '詳細未記録'}（実行ID：{row.id || '未記録'}）</li>)}</ul>}

    </>}
  </section>;
}

export function mountOperationalLogs() {
const host = document.createElement('div');
document.getElementById('panel-overview')?.append(host);
const root = createRoot(host);
let generation = 0;
const render = () => root.render(<Logs key={generation}/>);
window.SecondBrainOperationalLogs = {
  reset() { generation++; render(); },
  costs(value) {
    let note = document.getElementById('aws-cost-warning');
    if (!note) { note = document.createElement('p'); note.id = 'aws-cost-warning'; note.setAttribute('role','status'); document.getElementById('cost-details')?.after(note); }
    note.textContent = costWarning(value);
  }
};
render();

}
