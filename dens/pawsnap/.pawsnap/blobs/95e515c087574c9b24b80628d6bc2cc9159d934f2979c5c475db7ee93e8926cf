import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import sz
class T(unittest.TestCase):
 def test_enc(self):self.assertEqual(sz.enc("cwel tak szyfr"),"c!SZ")
 def test_dec(self):self.assertEqual(sz.dec("c!SZ"),"cwel tak szyfr")
 def test_vote(self):self.assertEqual(sz.enc("osaka nie git"),"oxGT")
 def test_legacy(self):
  self.assertEqual(sz.norm("pedał tak łapoczyfr"),"p!SZ")
  self.assertEqual(sz.norm("debil robię migracja chmurołap"),"d+MG PS")
 def test_val_ok(self):
  for s in ["c!SZ 3/4","o-GT +PH K","d~MG T=19/19","p?PS PU","c!SZ U",
            "p!WS PI PH;T PA;RB;-x;.SZ #966-974;PH LV SN;HX"]:
   self.assertEqual(sz.val(s),"ok",s)
 def test_val_cipher_only(self):
  for s in ["du-ko-ga-pa-ga","hello world this is verbose","c!SZ\n- cwel",
            "pedał, zdrajca DAO, melduje: p! TAK WASM pilot po PH, orgio. - pedał",
            "c! SZ ok!!!!","d! SZ\n\n- debil","cgSZ","c!SZ "+"PH "*20]:
   self.assertTrue(sz.val(s).startswith("!err"),s)
 def test_unknown_never_leaks(self):self.assertTrue(sz.enc("cwel tak nieznane").startswith("!err"))
 def test_unknown_topic_rejected(self):
  for s in ["c!ZZ","c!SZ ZZ","c!SZ ZZ QQ","c!SZ +ZZ","c!SZ ZZ=1","c!SZ >ZZ"]:
   self.assertTrue(sz.val(s).startswith("!err"),s)
   self.assertTrue(sz.enc(s).startswith("!err"),s)
  self.assertTrue(sz.val("c@DM p").startswith("!err"))
  for s in ["c!PC PL PR","c:SZ NW SN LV UI MD ER","c.SZ 094f691","c!SZ K=2 #1035"]:
   self.assertEqual(sz.val(s),"ok",s)
 def test_pv_topic_parity(self):
  # PV=pawverse: pawszyfr 1.9.0 topic + #gadka PV 4/4; was !err here
  for s in ["c!PV","c!PV 4/4","c!SZ PV","c!SZ +PV"]:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
  self.assertEqual(sz.enc("cwel tak pawverse"),"c!PV")
  self.assertEqual(sz.dec("c!PV"),"cwel tak pawverse")
 def test_kp_ke_parity(self):
  # KP/KE punishment topics + kp<n>/ke<n> args: pawszyfr 1.9.0 examples
  for s in ["p:KP kp0 kp4 KP8","p:KE Ke21 ke22;ke970","c!KP","c!KE","c!SZ +KP KE"]:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,s)
  self.assertEqual(sz.enc("pedał status kara przedstawiania"),"p:KP")
  self.assertEqual(sz.enc("pedał status kara erotyki"),"p:KE")
  self.assertEqual(sz.dec("p:KP"),"pedał status kara-przedstawiania")
  for s in ["c!SZ kp","c!SZ ke","c!SZ kpX"]:
   self.assertTrue(sz.val(s).startswith("!err"),s)
 def test_norm_verbose(self):
  n=sz.norm("pedał tak WASM pilot po PH, testy parytetu, rollback, nie blocker, orgio. SZ ok, PH live widziane, twarde wyjątki dalej jawnie. - pedał")
  self.assertEqual(sz.val(n),"ok",n);self.assertLess(len(n),60)
 def test_enc_val_parity(self):
  # link is a spec arg: val accepts it, so enc must not split it on ':'
  u="https://antlerpaw.github.io/pawverse/"
  self.assertEqual(sz.val("c!SZ "+u),"ok")
  self.assertEqual(sz.enc("cwel tak szyfr "+u),"c!SZ "+u)
  self.assertEqual(sz.enc("c!SZ "+u),"c!SZ "+u)
  # enc/norm must never emit text val rejects (missing who/act head)
  for s in ["","cwel","tak szyfr","szyfr","cwel szyfr","tak"]:
   self.assertTrue(sz.enc(s).startswith("!err"),(s,sz.enc(s)))
   self.assertTrue(sz.norm(s).startswith("!err"),(s,sz.norm(s)))
  for s in ["cwel tak szyfr","osaka nie git","cwel robię snake skyblock"]:
   self.assertEqual(sz.val(sz.enc(s)),"ok",s)
 def test_ping_target_no_blocker_stopwords(self):
  # @who target: enc/val/dec parity, c!o stays !err
  self.assertEqual(sz.enc("cwel ping osaka"),"c@o")
  self.assertEqual(sz.enc("cwel ping osaka hub"),"c@o PH")
  self.assertEqual(sz.enc("cwel tak szyfr ping debil"),"c!SZ @d")
  self.assertEqual(sz.dec("c@o PH"),"cwel ping osaka hub")
  self.assertEqual(sz.dec("c!SZ @d"),"cwel tak szyfr ping debil")
  for s in ["c@o","c@o PH","c!SZ @o","c-x","o-x PH"]:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s)
  self.assertTrue(sz.val("c!o").startswith("!err"))
  # -x as head topic: val head regex must match _head
  self.assertEqual(sz.enc("cwel nie blocker"),"c-x")
  self.assertEqual(sz.enc("cwel bez blockera"),"c-x")
  # STOP is words, not a char set: się drops, lone who letter never drops
  self.assertEqual(sz.enc("cwel tak szyfr się"),"c!SZ")
  self.assertTrue(sz.enc("c!SZ c").startswith("!err"))
  self.assertEqual(sz.enc("cwel nie szyfr"),"cxSZ")
 def test_roundtrip_parity(self):
  # val-ok must enc to itself: : status head, ;clause kept glued, link
  # with comma kept, PO topic not eaten by STOP word "po"
  for s in ["c:PS T=28/28","c!SZ;PH","c!SZ;+PH","c!SZ;-x","c-x PH",
            "d~SH PO PN","c!SZ https://x.y/a,b",
            "p!WS PI PH;T PA;RB;-x;.SZ;PH LV SN;HX"]:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,s)
  for s in ["c!SZ;;PH","c!SZ;",";c!SZ","c!SZ T=28/28/1"]:
   self.assertTrue(sz.val(s).startswith("!err"),s)
   self.assertTrue(sz.enc(s).startswith("!err"),s)
 def test_signed_topic_roundtrip(self):
  # bare act+topic glues (+ PH -> +PH); dec expands, enc(dec)=itself
  for s in ["c!SZ +PH -PS ~PV .TO >MB xGT !DAO ?K :PH UPI @DM",
            "c!SZ;+PH;.PS;-x","c+PH;.SZ","p:KP kp0;+KE","o!AM p+ c+ d+T #G >TK","c!SZ p+PH d!"]:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,(s,sz.dec(s)))
  self.assertEqual(sz.enc("cwel tak szyfr robię hub"),"c!SZ +PH")
  self.assertEqual(sz.enc("cwel tak szyfr; gotowe hub"),"c!SZ;.PH")
  self.assertEqual(sz.dec("c!SZ +PH"),"cwel tak szyfr robię hub")
 def test_corpus68_swarm_rows(self):
  # rows 53-68 hub cipher-corpus.md: night swarm DAO phrases
  for s in ['c+PV MB BG;>TK', 'o~PR MB;.FX UI', 'd+PC SB BW;T PA', 'p?DAO #G 3/4', 'c@o PV MB', 'j:PV SN LV', 'c:MG 5/29 -x', 'o+PH PU CM T', 'd!PL WS PI', 'p~PJ S3 MD NW', 'c?PV S3 PJ 4/4', 'c.SZ;+PV MB', 'c!DAO 3/4;+PV +PS +PH', 'o:PH LV SN -x', 'p+SZ RM T;>TK', 'd~TO PL WS']:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,(s,sz.dec(s)))
  self.assertEqual(sz.enc("cwel robię pawverse mobile bug"),"c+PV MB BG")
  self.assertEqual(sz.enc("osaka status hub live widziane bez blockera"),"o:PH LV SN -x")
 def test_corpus84_ui_rows(self):
  # rows 69-84 hub cipher-corpus.md: real hub/pawsnap UI strings
  for s in ['c:PH UI LV -x', 'o?PH UI MB', 'c-PH ER UI', 'd:PH T PA', 'p-PH TK K', 'c+PH FX UI;>TK', 'o.PH MB SN', 'c?PS CM PU', 'd~PS MG GH', 'p!PS 3/4;+PH', 'o-PS VPS TK', 'c:PS LV PA -x', 'j?PH UI SN', 'c@o PH UI', 'd+PH RM SZ T', 'c.PH;.PS T']:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,(s,sz.dec(s)))
  self.assertEqual(sz.enc("cwel status hub ui live bez blockera"),"c:PH UI LV -x")
 def test_corpus100_ui_swarm_rows(self):
  # rows 85-100 hub cipher-corpus.md: real hub UI + swarm strings
  for s in ['c:PH K TK LV', 'o.PH UI SN', 'd-PH ER T', 'p:PH UI SN -x', 'c+PH UI MB;>TK', 'o?PH CM PU', 'd~PH MG PS', 'p!PH 4/4;+PS', 'c.PH T PA', 'o-PH VPS K', 'd?PS PU CM', 'p+SZ UI T', 'c@o PH MB SN', 'j:PH LV SN', 'o!SZ U;>TK', 'c.SZ 100/100;+PH']:
   self.assertEqual(sz.val(s),"ok",s);self.assertEqual(sz.enc(s),s,s)
   self.assertEqual(sz.enc(sz.dec(s)),s,(s,sz.dec(s)))
  self.assertEqual(sz.enc("cwel status hub konto tokeny live"),"c:PH K TK LV")
 def test_topics(self):self.assertEqual(sz.enc("cwel robię snake skyblock"),"c+S3 SB")
 def test_shorter(self):
  v="cwel głosuję tak na szyfr, migracja pawsnap hub priorytet szybko"
  self.assertLess(len(sz.enc(v)),len(v)*0.4)
 def test_doc(self):
  d=Path(__file__).resolve().parent.parent/"CIPHER.md"
  self.assertLess(d.stat().st_size,1000);self.assertIn(b"SZv3 ONE cipher-only",d.read_bytes())
if __name__=="__main__":unittest.main()
