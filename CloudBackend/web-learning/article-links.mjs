// 記事の恒久IDはcatalogだけから解決する。曖昧なタイトルは選ばない。
export function resolveArticle(target, current, catalog) {
  let decoded;
  try { decoded=decodeURIComponent(target); } catch { return null; }
  const [name, ...fragment]=decoded.split('#');
  if(!name && fragment.length) return {article:current,fragment:fragment.join('#')};
  if(!name || /[\\:]/.test(name)) return null;
  const normalize=value=>{
    const parts=[];
    for(const p of String(value||'').replace(/\.md$/i,'').split('/')) {
      if(p==='..') {if(!parts.length)return null;parts.pop();}
      else if(p&&p!=='.')parts.push(p);
    }
    return parts.join('/');
  };
  const direct=normalize(name), relative=normalize((current?.path?.split('/').slice(0,-1).join('/')||'')+'/'+name);
  const exact=catalog.filter(a=>a.id===name || normalize(a.path)===direct || normalize(a.path)===relative);
  const matches=exact.length?exact:catalog.filter(a=>a.title===name || (a.aliases||[]).includes(name) || a.path?.split('/').at(-1)?.replace(/\.md$/i,'')===name);
  return matches.length===1?{article:matches[0],fragment:fragment.join('#')}:null;
}
export function headingID(text) {
  return 'learn-heading-'+text.trim().replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g,(_,a,b)=>b||a).replace(/[*`_]/g,'').normalize('NFC').replace(/\s+/g,'-');
}
export function readingFraction(top,height,viewport) {
  return Math.max(0,Math.min(1,-top/Math.max(1,height-viewport)));
}
