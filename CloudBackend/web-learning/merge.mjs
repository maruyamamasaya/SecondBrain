// Learnleaf CloudRecordMerge / StudyRecordMerge互換。Dateは2001年基準。
export const swiftNow=()=>Date.now()/1000-978307200;
export const emptyBackup=()=>({schemaVersion:1,progress:{},sessions:[],favorites:[],collections:[]});
const copy=x=>JSON.parse(JSON.stringify(x));
const key=x=>x.toUpperCase();
const union=(a,b)=>[...new Set([...(a||[]),...(b||[])])].sort();
const delta=(base,local,remote)=>{base=base||[];local=local||[];remote=remote||[];return union(remote.filter(x=>!base.includes(x)||local.includes(x)),local.filter(x=>!base.includes(x)));};
const choose=(b,l,r)=>JSON.stringify(b)===JSON.stringify(l)?r:l;
export function merge(base,local,remote) {
  if(!remote) return copy(local);
  const out=copy(local), sessions=new Map();
  for(const s of [...local.sessions,...remote.sessions]) {
    const old=sessions.get(key(s.id));
    if(old && ['articleId','startedAt','durationSeconds'].some(k=>old[k]!==s[k])) throw Error('同じ学習区間IDに異なる記録があります。統合を中止しました。');
    if(!old) sessions.set(key(s.id),copy(s));
  }
  out.sessions=[...sessions.values()].sort((a,b)=>a.startedAt-b.startedAt || key(a.id).localeCompare(key(b.id)));
  for(const [id,r] of Object.entries(remote.progress)) {
    const l=out.progress[id];
    if(!l) {out.progress[id]=copy(r);continue;}
    l.completed=l.completed||r.completed;
    if((r.lastViewedAt??-Infinity)>(l.lastViewedAt??-Infinity)) {l.title=r.title;l.lastViewedAt=r.lastViewedAt;}
    if((r.readingPosition?.updatedAt??-Infinity)>(l.readingPosition?.updatedAt??-Infinity)) l.readingPosition=copy(r.readingPosition);
  }
  out.favorites=base?delta(base.favorites,local.favorites,remote.favorites):union(local.favorites,remote.favorites);
  const map=x=>new Map((x?.collections||[]).map(c=>[key(c.id),c])), b=map(base),l=map(local),r=map(remote);
  out.collections=[];
  for(const id of union([...b.keys()],union([...l.keys()],[...r.keys()]))) {
    if(base && b.has(id) && (!l.has(id)||!r.has(id))) continue;
    const here=l.get(id),there=r.get(id),before=b.get(id),v=copy(here||there);
    if(base) {v.name=choose(before?.name,here?.name,there?.name)??v.name;v.articleIDs=delta(before?.articleIDs,here?.articleIDs,there?.articleIDs);}
    else if(here && there) v.articleIDs=union(here.articleIDs,there.articleIDs);
    out.collections.push(v);
  }
  if(base) for(const id of union(Object.keys(base.progress),union(Object.keys(local.progress),Object.keys(remote.progress)))) {
    if(out.progress[id]) out.progress[id].completed=choose(base.progress[id]?.completed,local.progress[id]?.completed,remote.progress[id]?.completed)??false;
  }
  return out;
}
const canonical=value=>JSON.stringify(value,(_,v)=>v && !Array.isArray(v) && typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
export async function saveState(client,base,local) {
  // PUTの成否不明／409は最新GETで照合し、同じUUIDのまま統合。再PUTは利用者の明示操作。
  try {const result=await client.api('/v2/state','PUT',{revision:base.revision,backup:local});return {saved:true,state:{revision:result.revision,backup:copy(local)}};}
  catch(error) {
    const remote=await client.api('/v2/state');
    const combined=merge(base.backup,local,remote.backup);
    if(remote.backup && canonical(combined)===canonical(remote.backup)) return {saved:true,state:remote};
    return {saved:false,state:remote,pending:combined,error};
  }
}
