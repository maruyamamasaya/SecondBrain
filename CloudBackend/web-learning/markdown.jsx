import React from '../web-reading/node_modules/react/index.js';
import {resolveArticle,headingID} from './article-links.mjs';
export function markdown(text,catalog,current,onOpen) {
  const inline=(line,depth=0)=>{
    if(depth>5)return line;
    const pattern=/(`+)([^`]+)\1|!\[([^\]]*)\]\(([^)]+)\)|\[\[([^\]]+)\]\]|\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|\*([^*]+)\*/g;
    const out=[];let start=0,m;
    while((m=pattern.exec(line))) {
      out.push(line.slice(start,m.index));start=pattern.lastIndex;const key=m.index;
      if(m[1]){out.push(<code key={key}>{m[2]}</code>);continue;}
      if(m[3]!==undefined){out.push(<span key={key} className="learning-unavailable">画像：{m[3]||'画像'}（本文の画像配信は未対応）</span>);continue;}
      if(m[8]){out.push(<strong key={key}>{inline(m[8],depth+1)}</strong>);continue;}
      if(m[9]){out.push(<em key={key}>{inline(m[9],depth+1)}</em>);continue;}
      const [wikiTarget,wikiLabel]=m[5]?.split('|')||[],target=wikiTarget||m[7],label=wikiLabel||wikiTarget||m[6];
      const resolved=resolveArticle(target,current,catalog);
      if(resolved?.article) {
        const href='#/learn/articles/'+encodeURIComponent(resolved.article.id);
        out.push(<a key={key} href={href} onClick={e=>{e.preventDefault();onOpen(resolved.article.id,resolved.fragment);}}>{label}</a>);continue;
      }
      if(!m[5]) {
        try {const u=new URL(target);if(u.protocol==='https:'&&!u.username&&!u.password){out.push(<a key={key} href={u.href} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">{label}</a>);continue;}}catch{}
      }
      out.push(<span key={key}>{label}</span>);
    }
    out.push(line.slice(start));return out;
  };
  const lines=text.replace(/^---\n[\s\S]*?\n---(?:\n|$)/,'').split('\n'),out=[],headings=new Map();let i=0;
  const cells=line=>line.trim().replace(/^\||\|$/g,'').split(/(?<!\\)\|/).map(s=>s.trim().replace(/\\\|/g,'|'));
  while(i<lines.length) {
    const line=lines[i],key=i;
    if(!line.trim()){i++;continue;}
    const fence=/^\s*(`{3,}|~{3,})([^\s]*)/.exec(line);
    if(fence){const content=[];i++;while(i<lines.length&&!new RegExp('^\\s*'+fence[1][0]+'{'+fence[1].length+',}\\s*$').test(lines[i]))content.push(lines[i++]);i++;out.push(<pre key={key}><code>{content.join('\n')}</code></pre>);continue;}
    const h=/^(#{1,6})\s+(.+?)\s*#*\s*$/.exec(line);
    if(h){const original=headingID(h[2]),count=headings.get(original)||0;headings.set(original,count+1);out.push(React.createElement('h'+h[1].length,{key,id:original+(count?'-'+count:'')},inline(h[2])));i++;continue;}
    if(/^\s*(?:---+|\*\*\*+|___+)\s*$/.test(line)){out.push(<hr key={key}/>);i++;continue;}
    if(/^\s*>/.test(line)){const content=[];while(i<lines.length&&/^\s*>/.test(lines[i]))content.push(lines[i++].replace(/^\s*>\s?/,''));out.push(<blockquote key={key}>{content.map((s,j)=><p key={j}>{inline(s)}</p>)}</blockquote>);continue;}
    if(line.includes('|') && /^\s*\|?\s*:?-{3,}/.test(lines[i+1]||'')) {
      const header=cells(line),rows=[];i+=2;while(i<lines.length&&lines[i].includes('|')&&lines[i].trim())rows.push(cells(lines[i++]));
      out.push(<div key={key} className="learning-table"><table><thead><tr>{header.map((s,j)=><th key={j} scope="col">{inline(s)}</th>)}</tr></thead><tbody>{rows.map((r,j)=><tr key={j}>{r.map((s,k)=><td key={k}>{inline(s)}</td>)}</tr>)}</tbody></table></div>);continue;
    }
    const list=/^\s*(?:([-+*])|\d+[.)])\s+(.+)$/.exec(line);
    if(list){const ordered=!list[1],items=[];while(i<lines.length){const row=/^\s*(?:([-+*])|\d+[.)])\s+(.+)$/.exec(lines[i]);if(!row||(!row[1])!==ordered)break;items.push(<li key={i}>{inline(row[2])}</li>);i++;}out.push(React.createElement(ordered?'ol':'ul',{key},items));continue;}
    // HTMLは解釈せずテキストにする。危険な属性・外部取得を生成しない。
    out.push(<p key={key}>{inline(line)}</p>);i++;
  }
  return out;
}
