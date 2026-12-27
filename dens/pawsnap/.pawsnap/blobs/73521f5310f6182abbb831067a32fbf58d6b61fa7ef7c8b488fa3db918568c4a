import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import sz
class T(unittest.TestCase):
 def test_enc(self):self.assertEqual(sz.enc("cwel tak szyfr"),"c! SZ")
 def test_dec(self):self.assertEqual(sz.dec("c! SZ"),"cwel tak szyfr")
 def test_vote(self):self.assertEqual(sz.enc("osaka nie git"),"o x GT".replace("o x","ox"))
 def test_legacy(self):
  self.assertEqual(sz.norm("pedał tak łapoczyfr"),"p! SZ")
  self.assertEqual(sz.norm("debil robię migracja chmurołap"),"d+ MG PS")
 def test_val_ok(self):
  for s in ["c! SZ 3/4","o- GT +PH K","d~ MG T=19/19","p? PS PU","U SZ"]:
   self.assertEqual(sz.val(s),"ok",s)
 def test_val_own(self):
  self.assertEqual(sz.val("du-ko-ga-pa-ga"),"!err own-cipher")
  self.assertTrue(sz.val("hello world this is verbose").startswith("!err"))
  self.assertTrue(sz.val("c! SZ\n- cwel").startswith("!err"))
 def test_topics(self):self.assertEqual(sz.enc("cwel robię snake skyblock"),"c+ S3 SB")
 def test_shorter(self):
  v="cwel głosuję tak na szyfr, migracja pawsnap hub priorytet szybko"
  self.assertLess(len(sz.enc(v)),len(v)*0.45)
 def test_doc(self):
  d=Path(__file__).resolve().parent.parent/"CIPHER.md"
  self.assertLess(d.stat().st_size,1100)
  self.assertIn(b"ONE cipher",d.read_bytes())
if __name__=="__main__":unittest.main()
