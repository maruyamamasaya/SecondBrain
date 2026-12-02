#!/usr/bin/env python3
"""取得済みの公式SVGをHTMLへ埋め込む。外部通信や依存パッケージは使わない。"""
import argparse
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets' / 'icons'
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)
NAV = {'workspace':'house','people':'users','blog':'notebook-pen','letters':'mail','library':'book-open','overview':'activity','usage':'chart-no-axes-combined','timeline':'messages-square','history':'history','architecture':'network'}
IDS = {
 'logout':'log-out','login':'log-in','refresh-operations':'refresh-cw','open-operation-history':'history','stop':'circle-stop',
 'persona-filter-reset':'rotate-ccw','close-persona':'x','new-persona':'plus','persona-history':'history','delete-persona':'trash-2',
 'export-personas':'download','load-personas-text':'upload','preview-personas':'file-check','restore-personas':'shield-check','upgrade-groups':'users',
 'budget-refresh':'refresh-cw','budget-save':'save','usage-refresh':'refresh-cw','cost-refresh':'cloud',
 'public-feed-toggle':'settings-2','public-feed-refresh':'refresh-cw','news-toggle':'settings-2','news-refresh':'refresh-cw',
 'document-import-confirm':'upload','document-import-cancel':'x','refresh':'refresh-cw','more-posts':'arrow-down','refresh-jobs':'refresh-cw','more-jobs':'arrow-down',
 'home-top':'house','home-profile':'user-round','home-edit-profile':'settings-2','home-switch-profile':'users','home-follow-list':'users','home-compose':'plus',
 'reader-profile-back':'arrow-left','reader-profile-message':'message-circle','reader-edit-profile':'settings-2','reader-switch-profile':'users','reader-profile-more':'arrow-down',
 'shared-refresh':'refresh-cw','shared-more':'arrow-down','shared-new':'plus','shared-thread-more':'arrow-down','shared-retry':'refresh-cw','shared-send':'send','home-reset':'rotate-ccw',
 'close-post':'x','home-profile-close':'x','user-profile-close':'x','user-profile-sun-icon':'palette','user-profile-save':'save','user-profile-retry':'refresh-cw','user-profile-switch':'users','user-profile-create':'plus',
 'post-title':'file-text','persona-editor-title':'settings-2','restore-preview-title':'file-check','document-import-title':'upload','user-profile-title':'user-round','map-title':'network','operation-title':'activity'
}
RULES = [
 ('設定・運用|設定を編集|接続と|生成・費用','settings-2'),('閉じる|キャンセル','x'),('戻る','arrow-left'),
 ('コピー','copy'),('いいね','heart'),('ブックマーク','bookmark'),('閲覧数','eye'),
 ('返信|会話|詳しく聞く','message-circle'),('削除','trash-2'),('書き出|Export','download'),('取り込|アップロード|読み込む','upload'),
 ('再試行|再取得|更新|同期','refresh-cw'),('解除|リセット','rotate-ccw'),('保存','save'),('停止','circle-stop'),
 ('新しい|新規|追加|作成','plus'),('フォロー','users'),('探す|検索','search'),('タグ|ジャンル','list-filter'),
 ('前の|過去の|さらに|もっと|続きを読む','arrow-down'),('AIブログ|記事','notebook-pen'),('AIレター','mail'),('プロフィール|アカウント','user-round'),
 ('参照資料|資料|JSON','book-open'),('画像','image'),('公開情報|公式ニュース|外部情報','rss'),('人物像|^AI$','users'),
 ('予算|費用|使用量|単価|トークン','chart-no-axes-combined'),('履歴|最終保存','history'),('エラー','circle-alert'),
 ('自動|定期|タイミング','calendar-clock'),('API|キー','key-round'),('構成|処理経路','network'),('データ|保存先','database'),
 ('現在の状態|運用|稼働','activity'),('ホーム','house'),('実装定義|しくみ|仕組み','info'),('AWS|クラウド','cloud'),('iPhone','smartphone')
]
AWS = [
 ('CloudFront','cloudfront'),('S3','simple-storage-service'),('Cognito','cognito'),('API Gateway','api-gateway'),('Lambda','lambda'),
 ('EventBridge','eventbridge'),('DynamoDB','dynamodb'),('Secrets Manager','secrets-manager'),('IAM','identity-and-access-management'),
 ('CloudWatch','cloudwatch'),('CloudFormation','cloudformation'),('Cost Explorer','cost-explorer')
]
SKIP_IDS = {'self-profile-avatar','self-profile-name','shared-compose-title'}

def icon_name(text, kind='', identity='', panel=''):
    if identity in SKIP_IDS: return None
    if panel in NAV: return NAV[panel]
    if identity in IDS: return IDS[identity]
    for pattern, name in RULES:
        if re.search(pattern,text): return name
    return 'layers' if kind in ('h1','h2','h3') else 'chevrons-up-down' if kind=='summary' else None

def icon_markup(name, aws=False):
    kind='aws' if aws else 'ui'
    return f'<svg class="{kind}-icon" data-{kind}-icon="{html.escape(name)}" width="{32 if aws else 20}" height="{32 if aws else 20}" aria-hidden="true" focusable="false"><use href="#{kind}-{html.escape(name)}"></use></svg>'

def symbol(path):
    source=ET.parse(path).getroot()
    allowed={'svg','g','path','rect','circle','ellipse','line','polyline','polygon','defs','linearGradient','radialGradient','stop','clipPath','title'}
    for node in source.iter():
        if node.tag.split('}')[-1] not in allowed: raise ValueError(f'Unsupported SVG: {path}')
        for key,value in node.attrib.items():
            if key.lower().startswith('on') or ('href' in key and not value.startswith('#')): raise ValueError(f'Unsafe SVG: {path}')
    identity=path.stem
    source.tag=f'{{{NS}}}symbol'
    for key in ['width','height','version']: source.attrib.pop(key,None)
    source.set('id',identity)
    ids={node.attrib['id']:identity+'-'+str(i) for i,node in enumerate(source.iter()) if node is not source and 'id' in node.attrib}
    for node in source.iter():
        if node is not source and node.get('id') in ids: node.set('id',ids[node.get('id')])
        for key,value in list(node.attrib.items()):
            for old,new in ids.items(): value=value.replace('url(#'+old+')','url(#'+new+')')
            node.set(key,value)
    for parent in source.iter():
        for node in list(parent):
            if node.tag.split('}')[-1]=='title': parent.remove(node)
    return ET.tostring(source,encoding='unicode').replace(' xmlns="'+NS+'"','')

def decorate_html(source):
    source=re.sub(r'<!-- BEGIN EMBEDDED ICONS -->.*?<!-- END EMBEDDED ICONS -->','',source,flags=re.S)
    def apply(match):
        tag,attrs,content=match.groups()
        identity=re.search(r'\bid="([^"]+)"',attrs);panel=re.search(r'\bdata-panel="([^"]+)"',attrs)
        text=html.unescape(re.sub('<[^>]+>','',content)).strip()
        name=icon_name(text,tag,identity.group(1) if identity else '',panel.group(1) if panel else '')
        if identity and identity.group(1)=='shared-compose-title':
            content=re.sub(r'<svg\b[^>]*data-ui-icon=[\s\S]*?</svg>','',content)
        if name=='plus':
            content=re.sub(r'(^|</svg>)[\s　]*[+＋]+[\s　+＋]*',r'\1',content)
        if re.search(r'data-(?:ui|aws)-icon=',content): return f'<{tag}{attrs}>{content}</{tag}>'
        return f'<{tag}{attrs}>{icon_markup(name) if name else ""}{content}</{tag}>'
    source=re.sub(r'<(button|h1|h2|h3|summary)(\s[^>]*|)>(.*?)</\1>',apply,source,flags=re.S)
    # AWSアイコンは構成図とサービス一覧のラベルへ付ける。
    a=source.index('<div id="panel-architecture"');b=source.find('<dialog id="post-dialog"',a)
    def services(match):
        tag,attrs,content=match.groups()
        if 'data-aws-icon=' in content or 'data-ui-icon=' in content: return match.group(0)
        text=html.unescape(re.sub('<[^>]+>','',content)).strip()
        matches=sorted(((label,name) for label,name in AWS if label in text),key=lambda item:text.index(item[0]))
        names=[name for label,name in matches]
        fallback={'ブラウザ':'monitor','OpenAI API':'sparkles','iPhone / Mac':'smartphone'}.get(text)
        markup=''.join(icon_markup(name,True) for name in names) if names else icon_markup(fallback) if fallback else ''
        return f'<{tag}{attrs}>'+markup+content+f'</{tag}>'
    source=source[:a]+re.sub(r'<(strong|dt)(\s[^>]*|)>(.*?)</\1>',services,source[a:b],flags=re.S)+source[b:]
    symbols=''.join(symbol(path) for path in sorted(ASSETS.glob('*.svg')))
    sprite='<!-- BEGIN EMBEDDED ICONS --><svg xmlns="'+NS+'" class="icon-definitions" aria-hidden="true" focusable="false" width="0" height="0"><defs>'+symbols+'</defs></svg><!-- END EMBEDDED ICONS -->'
    source=source.replace('<body>','<body>'+sprite,1)
    if 'class="icon-credit"' not in source: source=source.replace('</footer>','<a class="icon-credit" href="icon-licenses.txt" target="_blank" rel="noopener noreferrer">アイコンの出典</a></footer>',1)
    if 'src="icons.js"' not in source: source=source.replace('</head>','<script src="icons.js" defer></script></head>',1)
    return source

def runtime():
    data=json.dumps({'nav':NAV,'ids':IDS,'rules':RULES},ensure_ascii=False)
    return '''/* embed_web_icons.pyで生成。取得済みSVGはHTML内にあり、外部画像を取得しない。 */
'use strict';
(() => {
  const map=DATA;
  const ns='http://www.w3.org/2000/svg';
  function iconName(element) {
    if (element.classList.contains('follow-toggle')) return element.getAttribute('aria-pressed') === 'true' ? 'check' : 'plus';
    if (element.id === 'shared-compose-title') return null;
    if (element.matches('.persona-avatar,.persona-name,.author-profile-link,.topic-chip,.follow-check,.media-slot,#self-profile-name,#self-profile-avatar') || element.closest('svg,.reading-body')) return null;
    if (map.nav[element.dataset.panel]) return map.nav[element.dataset.panel];
    if (map.ids[element.id]) return map.ids[element.id];
    const text=element.getAttribute('aria-label') || element.getAttribute('title') || element.textContent || '';
    for (const [pattern,name] of map.rules) if(new RegExp(pattern).test(text)) return name;
    return /^H[123]$/.test(element.tagName) ? 'layers' : element.tagName==='SUMMARY' ? 'chevrons-up-down' : null;
  }
  function decorate(root=document) {
    for (const element of root.querySelectorAll('button,h1,h2,h3,summary')) {
      const existing=[...element.querySelectorAll(':scope > svg[data-ui-icon]')];
      if(element.id==='shared-compose-title' || element.closest('.reading-body') || (element.closest('.reading-list') && (element.matches('h2,h3') || element.closest('h2,h3')))){existing.forEach(icon=>icon.remove());continue;}
      const name=iconName(element);if(!name)continue;
      if(name==='plus') for(const child of [...element.childNodes]) if(child.nodeType===3) {
        const plain=child.textContent.replace(/^[\\s　]*[+＋]+[\\s　+＋]*/u,'');
        if(plain!==child.textContent)child.textContent=plain;
      }
      let svg=existing.shift();existing.forEach(icon=>icon.remove());
      if(svg?.dataset.uiIcon===name)continue;
      if(svg)svg.remove();
      // 投稿の操作列は従来の記号をSVGへ置換。閲覧数などの数字は保持。
      if(element.closest('.stream-actions') && !element.classList.contains('follow-toggle')) {
        for(const child of [...element.childNodes]) if(child.nodeType===3) {
          const text=child.textContent.replace(/^[◯↩⧉▤♥♡▣♧◉]\\s*/u,'');if(child.textContent!==text)child.textContent=text;
        }
      }
      svg=document.createElementNS(ns,'svg');svg.setAttribute('class','ui-icon');svg.setAttribute('width','20');svg.setAttribute('height','20');svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');svg.dataset.uiIcon=name;
      const use=document.createElementNS(ns,'use');use.setAttribute('href','#ui-'+name);svg.append(use);element.prepend(svg);
    }
  }
  window.SecondBrainIcons={decorate,iconName};
  decorate();
  const nav=document.querySelector('.workspace-nav');
  if(nav) {
    const header=document.querySelector('body > header');
    const measure=()=>{
      const headerHeight=header ? header.getBoundingClientRect().height : 0;
      document.documentElement.style.setProperty('--workspace-header-height',Math.ceil(headerHeight)+'px');
      document.documentElement.style.setProperty('--workspace-nav-height',Math.ceil(headerHeight+nav.getBoundingClientRect().height+16)+'px');
    };
    measure();if(typeof ResizeObserver==='function'){
      const observer=new ResizeObserver(measure);observer.observe(nav);if(header)observer.observe(header);
    }else window.addEventListener('resize',measure);
  }
  let queued=false;
  new MutationObserver(()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;decorate();});}).observe(document.body,{subtree:true,childList:true,characterData:true});
})();
'''.replace('DATA',data)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--admin-dir',type=Path,default=ROOT/'admin');args=parser.parse_args();admin=args.admin_dir
    p=admin/'index.html';p.write_text(decorate_html(p.read_text()))
    (admin/'icons.js').write_text(runtime())
    style=admin/'style.css';css=style.read_text();css=re.sub(r'\n/\* 同梱SVGのアイコン。文字ラベルとフォーカス表示は維持する。 \*/.*?/\* END EMBEDDED ICON STYLES \*/\n?', '', css, flags=re.S);style.write_text(css+(ASSETS/'icon-styles.css').read_text())
    notice='操作アイコン: Lucide Icons (ISC / MIT)\nhttps://lucide.dev/license\nhttps://github.com/lucide-icons/lucide\n\n'+(ASSETS/'LUCIDE-LICENSE.txt').read_text()+'\n\nAWS Architecture Icons\nSource: https://aws.amazon.com/architecture/icons/\nPackage: '+json.loads((ASSETS/'aws-source.json').read_text())['url']+'\nAWSの構成図用公式素材。各サービス名とともに元の配色・形状で使用。\n'
    (admin/'icon-licenses.txt').write_text(notice)
    print(f'Embedded {len(list(ASSETS.glob("ui-*.svg")))} UI / {len(list(ASSETS.glob("aws-*.svg")))} AWS symbols')
if __name__=='__main__': main()
