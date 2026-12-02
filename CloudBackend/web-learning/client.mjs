export const scopes = ['learnleaf/article-read', 'learnleaf/state-read', 'learnleaf/state-write'];
export class LearningError extends Error {
  constructor(status, code) {
    super(({401:'ログインを更新できません。再認証してください。',403:'学習権限または本人の紐付けを確認してください。再認証が必要な場合があります。',404:'記事が見つかりません。一覧を更新してください。',409:'記事または記録が更新されています。',429:'アクセスが集中しています。時間をおいて再試行してください。'})[status] || '学習APIに接続できませんでした。');
    this.status=status; this.code=code;
  }
}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
export function createClient(config, auth, request=fetch, timing={wait,interval:650}) {
  const base=new URL(config.apiUrl);
  if(base.protocol!=='https:' || base.username || base.password || base.search || base.hash) throw Error('学習APIのHTTPS URLを確認してください。');
  const clock=timing.now||Date.now;
  const key='secondbrain.learning.nextRequestAt:'+base.origin;
  let queue=Promise.resolve(),nextAt=0;
  const locks=timing.locks||(typeof navigator!=='undefined'?navigator.locks:null);
  const storage=()=>timing.storage||localStorage;
  const locked=work=>locks?.request?locks.request(key,work):work();
  const shared=()=>{if(!locks?.request)return 0;try{const v=Number(storage().getItem(key));return Number.isFinite(v)&&v>clock()&&v<clock()+30000?v:0;}catch{return 0;}};
  const remember=()=>{if(locks?.request)try{nextAt=Math.max(nextAt,shared());storage().setItem(key,String(nextAt));}catch{}};
  async function scheduled(token,work) {
    const turn=queue.then(async()=>{
      while(true){if(await auth.token()!==token)throw new LearningError(401,'session_changed');const delay=await locked(()=>{const now=clock(),next=Math.max(nextAt,shared());if(next>now)return next-now;nextAt=now+timing.interval;remember();return 0;});if(!delay)break;await timing.wait(delay);}
      return {response:work()}; // 通信完了ではなく開始時刻だけを揃える。
    });
    queue=turn.then(()=>{},()=>{});return (await turn).response;
  }
  async function api(path, method='GET', value, refreshed=false, attempt=0) {
    const token=await auth.token();if(!token)throw new LearningError(401);
    const canRetry=method==='GET'||(method==='POST'&&path==='/v2/articles/download');
    let response;
    try {
      response=await scheduled(token,()=>request(base.href.replace(/\/$/,'')+path,{method,credentials:'omit',cache:'no-store',redirect:'error',headers:{Authorization:'Bearer '+token,...(value===undefined?{}:{'Content-Type':'application/json'})},body:value===undefined?undefined:JSON.stringify(value)}));
    }catch(error){
      if(error instanceof LearningError)throw error;
      console.warn('学習API通信失敗',{phase:'api',path,method,attempt:attempt+1});
      // CORSのないGateway混雑応答もtransport失敗になる。GETと読取専用の署名URL発行だけ有限回再取得する。
      if(canRetry&&attempt<2){await timing.wait(1000*(attempt+1));if(await auth.token()!==token)throw new LearningError(401,'session_changed');return api(path,method,value,refreshed,attempt+1);}
      throw new Error('学習APIへの通信に失敗しました（'+method+' '+path+'）。時間をおいて再試行してください。');
    }
    if(response.status===401&&!refreshed){await auth.refreshAfter401(token);if(canRetry)return api(path,method,value,true,attempt);}
    if(response.status===429){const seconds=Number(response.headers?.get('Retry-After'));nextAt=Math.max(nextAt,clock()+(Number.isFinite(seconds)&&seconds>0?Math.min(seconds*1000,15000):1500*(attempt+1)));await locked(remember);}
    if(canRetry&&attempt<2&&[429,502,503,504].includes(response.status)){await timing.wait(1000*(attempt+1));if(await auth.token()!==token)throw new LearningError(401,'session_changed');return api(path,method,value,refreshed,attempt+1);}
    if(!response.ok){console.warn('学習API応答エラー',{phase:'api',path,method,status:response.status});const data=await response.json().catch(()=>({}));throw new LearningError(response.status,data.error);}
    return response.json();
  }
  return {api, async article(item) {
    const signed=await api('/v2/articles/download','POST',{articleId:item.id,contentHash:item.contentHash});
    if(signed.articleId!==item.id || signed.contentHash!==item.contentHash) throw Error('本文の対応を確認できませんでした。');
    const url=new URL(signed.url);
    if(url.protocol!=='https:' || url.username || url.password || !(config.contentOrigins || []).includes(url.origin)) throw Error('本文配信元が許可されていません。');
    let response;
    for(let attempt=0;attempt<3;attempt++){
      try{response=await request(url.href,{credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer'});if(![429,502,503,504].includes(response.status)||attempt===2)break;}
      catch{console.warn('学習本文通信失敗',{phase:'content',origin:url.origin,attempt:attempt+1});if(attempt===2)throw Error('本文ファイルへの通信に失敗しました。時間をおいて再試行してください。');}
      await timing.wait(1000*(attempt+1));
    }
    if(!response.ok)throw new LearningError(response.status);
    const text=new TextDecoder('utf-8',{fatal:true}).decode(await response.arrayBuffer()).replace(/\r\n/g,'\n');
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),x=>x.toString(16).padStart(2,'0')).join('');
    if(hash!==item.contentHash) throw Error('本文hashが一致しません。一覧を更新してください。');
    return text;
  }};
}
