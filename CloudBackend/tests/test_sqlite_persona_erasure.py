import sys,sqlite3,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sanitize_persona_sqlite import sanitize
A='11111111-1111-1111-1111-111111111111';B='22222222-2222-2222-2222-222222222222'
class SQLiteErasureTests(unittest.TestCase):
 def test_removes_target_content_and_preserves_other_bodies_photos_and_parent_reply(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'thought-timeline.sqlite3';c=sqlite3.connect(p)
   c.executescript('''CREATE TABLE personas(id TEXT PRIMARY KEY,kind TEXT,deleted_at REAL,updated_at REAL); CREATE TABLE thoughts(id TEXT PRIMARY KEY,body TEXT); CREATE TABLE thought_authors(thought_id TEXT PRIMARY KEY REFERENCES thoughts(id),persona_id TEXT REFERENCES personas(id)); CREATE TABLE thought_photos(thought_id TEXT PRIMARY KEY REFERENCES thoughts(id),jpeg BLOB); CREATE TABLE ai_post_generations(thought_id TEXT PRIMARY KEY REFERENCES thoughts(id),parent_thought_id TEXT REFERENCES thoughts(id),user_request TEXT); CREATE TABLE ai_letters(id TEXT PRIMARY KEY,persona_id TEXT,body TEXT);''')
   c.executemany('INSERT INTO personas VALUES (?,\'ai\',NULL,0)',[(A,),(B,)])
   c.executemany('INSERT INTO thoughts VALUES (?,?)',[('a','消す本文'),('b','残す本文')]);c.executemany('INSERT INTO thought_authors VALUES (?,?)',[('a',A),('b',B)])
   c.executemany('INSERT INTO thought_photos VALUES (?,?)',[('a',b'delete-photo'),('b',b'keep-photo')]);c.execute("INSERT INTO ai_post_generations VALUES ('b','a','保持する指示')");c.executemany('INSERT INTO ai_letters VALUES (?,?,?)',[('a',A,'消すレター'),('b',B,'残すレター')]);c.commit();c.close()
   result=sanitize(p,[A],True);self.assertEqual(result['deletedThoughts'],1);self.assertEqual(result['deletedLetters'],1)
   c=sqlite3.connect(p);self.assertEqual(c.execute('SELECT * FROM thoughts').fetchall(),[('b','残す本文')]);self.assertEqual(c.execute('SELECT jpeg FROM thought_photos').fetchall(),[(b'keep-photo',)]);self.assertEqual(c.execute('SELECT parent_thought_id,user_request FROM ai_post_generations').fetchall(),[(None,'保持する指示')]);self.assertEqual(c.execute('SELECT body FROM ai_letters').fetchall(),[('残すレター',)]);self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[]);c.close()
 def test_rejects_human_target(self):
  with self.assertRaises(ValueError):sanitize('unused',['00000000-0000-0000-0000-000000000001'],True)
