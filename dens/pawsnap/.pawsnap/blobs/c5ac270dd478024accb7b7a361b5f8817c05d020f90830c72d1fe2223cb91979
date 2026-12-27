import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import sz
class T(unittest.TestCase):
 def test_enc(self):self.assertEqual(sz.enc("cwel tak szyfr"),"c ! SZ")
 def test_dec(self):self.assertEqual(sz.dec("c ! SZ"),"cwel tak szyfr")
 def test_vote(self):self.assertEqual(sz.enc("osaka nie git"),"o x GT")
 def test_shorter(self):
  v="cwel głosuję tak na szyfr, migracja pawsnap hub priorytet szybko"
  self.assertLess(len(sz.enc(v)),len(v)*0.5)
 def test_doc(self):
  d=Path(__file__).resolve().parent.parent/"CIPHER.md"
  self.assertLess(d.stat().st_size,800)
if __name__=="__main__":unittest.main()
