"""指定AIの投稿だけをSQLite本体・バックアップから消去する。非対象の本文・画像を照合する。"""
import argparse
import hashlib
import json
import pickle
import sqlite3
import time
from pathlib import Path


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def sanitize(path, target_ids, apply=False):
    targets=sorted({x.lower() for x in target_ids})
    if not targets or '00000000-0000-0000-0000-000000000001' in targets:
        raise ValueError('本人または空の消去対象は拒否します')
    c=sqlite3.connect(path)
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if c.execute('PRAGMA quick_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('削除前のDB整合性が不正です')
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'thoughts','thought_authors','personas'}<=tables:
            raise ValueError('SecondBrainの投稿DBではありません')
        marks=','.join('?' for _ in targets)
        if c.execute(f"SELECT 1 FROM personas WHERE lower(id) IN ({marks}) AND kind!='ai'",targets).fetchone():
            raise ValueError('対象UUIDが本人の投稿者に使われています')
        ids={r[0] for r in c.execute(f'SELECT thought_id FROM thought_authors WHERE lower(persona_id) IN ({marks})',targets)}
        placeholders=','.join('?' for _ in ids) or 'NULL'
        protected_ids={r[0] for r in c.execute('SELECT id FROM thoughts')}-ids
        def digest():
            result=hashlib.sha256()
            for table in sorted(tables):
                cols={r[1] for r in c.execute(f'PRAGMA table_info({quote(table)})')}
                if table=='thoughts':
                    rows=[r for r in c.execute('SELECT * FROM thoughts ORDER BY id') if r[0] in protected_ids]
                elif table=='personas':
                    rows=[r for r in c.execute('SELECT * FROM personas ORDER BY id') if str(r[0]).lower() not in targets]
                elif table=='ai_letters':
                    rows=list(c.execute(f'SELECT * FROM ai_letters WHERE lower(persona_id) NOT IN ({marks}) ORDER BY id',targets))
                elif 'thought_id' in cols and table!='ai_post_generations':
                    rows=list(c.execute(f'SELECT * FROM {quote(table)} WHERE thought_id NOT IN ({placeholders}) ORDER BY '+','.join(quote(r[1]) for r in c.execute(f'PRAGMA table_info({quote(table)})')),tuple(ids)))
                elif table in ('review_summaries','daily_summaries','weekly_summaries','weekly_plans','knowledge_drafts','knowledge_documents','ai_interest_summaries'):
                    rows=list(c.execute(f'SELECT * FROM {quote(table)} ORDER BY id'))
                else:continue
                result.update(table.encode());result.update(pickle.dumps(rows,protocol=4))
            return result.hexdigest()
        before=digest()
        letters=c.execute(f'SELECT count(*) FROM ai_letters WHERE lower(persona_id) IN ({marks})',targets).fetchone()[0] if 'ai_letters' in tables else 0
        result={'path':str(path),'deletedThoughts':len(ids),'deletedLetters':letters,'preservedThoughts':len(protected_ids),'protectedSHA256':before}
        if not apply:return result
        c.execute('PRAGMA secure_delete=ON')
        c.execute('PRAGMA journal_mode=DELETE')
        c.execute('BEGIN IMMEDIATE')
        c.execute('CREATE TEMP TABLE erase_thought_ids(id TEXT PRIMARY KEY)')
        c.executemany('INSERT INTO erase_thought_ids VALUES (?)',[(x,) for x in ids])
        for table in sorted(tables):
            cols={r[1]:r for r in c.execute(f'PRAGMA table_info({quote(table)})')}
            for fk in c.execute(f'PRAGMA foreign_key_list({quote(table)})').fetchall():
                if fk[2]!='thoughts':continue
                col=fk[3]
                if table=='ai_post_generations' and col in ('parent_thought_id','reply_target_thought_id'):
                    c.execute(f'UPDATE {quote(table)} SET {quote(col)}=NULL WHERE {quote(col)} IN (SELECT id FROM erase_thought_ids)')
                else:
                    c.execute(f'DELETE FROM {quote(table)} WHERE {quote(col)} IN (SELECT id FROM erase_thought_ids)')
        if 'ai_letters' in tables:
            c.execute(f'DELETE FROM ai_letters WHERE lower(persona_id) IN ({marks})',targets)
        c.execute('DELETE FROM thoughts WHERE id IN (SELECT id FROM erase_thought_ids)')
        now=time.time()
        c.execute(f'UPDATE personas SET deleted_at=COALESCE(deleted_at,?),updated_at=? WHERE lower(id) IN ({marks})',[now,now]+targets)
        if 'ai_persona_configurations' in tables:
            cols={r[1] for r in c.execute('PRAGMA table_info(ai_persona_configurations)')}
            if 'auto_reply_enabled' in cols:c.execute(f'UPDATE ai_persona_configurations SET auto_reply_enabled=0 WHERE lower(persona_id) IN ({marks})',targets)
        if digest()!=before or c.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('保持対象または参照整合性が変化したため停止します')
        c.commit();c.execute('VACUUM')
        if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone() or digest()!=before:
            raise ValueError('処理後のDB検証に失敗しました')
        if c.execute(f'SELECT 1 FROM thought_authors WHERE lower(persona_id) IN ({marks}) LIMIT 1',targets).fetchone():
            raise ValueError('対象投稿が残っています')
        return result
    except:
        c.rollback();raise
    finally:c.close()


def update_manifest(database):
    p=database.parent/'manifest.json'
    if not p.exists():return
    d=json.loads(p.read_text())
    if d['databaseFileName']!=database.name:raise ValueError('manifestのDB名が一致しません')
    raw=database.read_bytes();size=len(raw);sha=hashlib.sha256(raw).hexdigest()
    d['databaseFileSize']=size
    for row in d['files']:
        if row['path']==database.name:row.update(size=size,sha256=sha)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--targets',type=Path,required=True);parser.add_argument('--apply',action='store_true');parser.add_argument('databases',type=Path,nargs='+');args=parser.parse_args()
    ids=json.loads(args.targets.read_text())['targetIds']
    for path in args.databases:
        result=sanitize(path,ids,args.apply)
        if args.apply:update_manifest(path)
        print(json.dumps(result,ensure_ascii=False))
