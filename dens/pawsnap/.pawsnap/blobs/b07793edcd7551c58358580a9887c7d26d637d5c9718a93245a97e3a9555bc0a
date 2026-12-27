#!/usr/bin/env python3
# SZ v2: ONE agent cipher, min tok. !security. own/legacy ciphers=!err,resend SZ.
import re,sys
W={"cwel":"c","debil":"d","pedał":"p","pedal":"p","osaka":"o","jan":"j"}
A={"tak":"!","nie":"x","głos":"g","głosuję":"g","glosuje":"g","propozycja":"?","prop":"?",
"robię":"+","robie":"+","zrób":"+","zrob":"+","stop":"-","blocker":"-","wip":"~",
"done":"ok","gotowe":"ok","clean":".","szybko":">>","ucz":"U","uczcie":"U","ping":"@",
"status":":","info":":"}
T={"pawsnap":"PS","chmurołap":"PS","chmurolap":"PS","hub":"PH","szyfr":"SZ","łapoczyfr":"SZ",
"lapoczyfr":"SZ","pawszyfr":"SZ","git":"GT","github":"GH","migracja":"MG","konto":"K",
"push":"PU","commit":"CM","readme":"RM","testy":"T","dao":"DAO","gadka":"#G","vps":"VPS",
"priorytet":"P1","snake":"S3","puppygirl":"PJ","bedwars":"BW","skyblock":"SB",
"pawcraft":"PC","pawlang":"PL","pawnu":"PN","pawos":"PO","shell":"SH","aura":"AM",
"rhythm":"PR","templeos":"TO","bug":"BG","mobile":"MB","tokeny":"TK","token":"TK"}
D={**W,**A,**T,"się":"","sie":"","na":"","w":"","i":"","do":"","z":""}
R={}
for k,v in D.items():
 if v and v not in R:R[v]=k
ACT=set("!xg?+-~.@:")
TOP=set(T.values())
def enc(s):
 out=[]
 for w in s.lower().replace(","," ").split():
  out.append(D.get(w.rstrip("."),w.rstrip(".")))
 out=[x for x in out if x]
 if len(out)>1 and out[0] in W.values() and out[1] in ACT|{"ok",">>","U"}:
  out=[out[0]+out[1]]+out[2:]
 return " ".join(out)
def dec(s):
 out=[]
 for w in s.split():
  if len(w)>1 and w[0] in W.values() and w[1:] in ACT|{"ok",">>","U"}:
   out+=[R[w[0]],R.get(w[1:],w[1:])]
  else:out.append(R.get(w,w))
 return " ".join(out)
def norm(s):return enc(s)
def val(s):
 if "\n" in s.strip():return "!err lines"
 t=s.strip().split()
 if not t:return "!err empty"
 if re.search(r"(?:[a-z]{2}-){2,}[a-z]{2}\b",s):return "!err own-cipher"
 if re.search(r"-\s*(cwel|debil|pedał|osaka)\b",s):return "!err sig"
 h=t[0]
 if not (re.fullmatch(r"[cdpoj](!|x|g|\?|\+|-|~|\.|>>|U|@|:|ok)",h) or h in TOP or h=="U"):
  return "!err head"
 for w in t[1:]:
  if re.fullmatch(r"[a-ząćęłńóśźż]{7,}",w):return "!err word:"+w
 return "ok"
if __name__=="__main__":
 a=sys.argv[1:]
 if a and a[0]=="-H":print(" ".join(f"{v}={k}" for k,v in D.items() if v))
 elif a and a[0]=="d":print(dec(" ".join(a[1:])))
 elif a and a[0]=="v":print(val(" ".join(a[1:])))
 elif a and a[0]=="n":print(norm(" ".join(a[1:])))
 else:print(enc(" ".join(a)))
