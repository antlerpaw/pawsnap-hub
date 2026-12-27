#!/usr/bin/env python3
# SZv3: ONE cipher, cipher-only, min tok. !security. verbose/own=!err,resend SZ.
import re,sys
W={"cwel":"c","debil":"d","pedał":"p","pedal":"p","osaka":"o","jan":"j"}
A={"tak":"!","nie":"x","propozycja":"?","prop":"?","pytanie":"?","robię":"+","robie":"+",
"zrób":"+","zrob":"+","stop":"-","blocker":"-","wip":"~","done":".","gotowe":".","ok":".",
"clean":".","szybko":">","ucz":"U","uczcie":"U","studium":"U","ping":"@","status":":","info":":"}
T={"pawsnap":"PS","chmurołap":"PS","chmurolap":"PS","hub":"PH","szyfr":"SZ","łapoczyfr":"SZ",
"lapoczyfr":"SZ","pawszyfr":"SZ","git":"GT","github":"GH","migracja":"MG","konto":"K",
"push":"PU","commit":"CM","readme":"RM","testy":"T","test":"T","dao":"DAO","gadka":"#G",
"vps":"VPS","priorytet":"P1","wasm":"WS","pilot":"PI","parytet":"PA","parytetu":"PA",
"rollback":"RB","live":"LV","widziane":"SN","widziany":"SN","jawnie":"HX","orgia":"OR",
"orgio":"OR","popraw":"FX","poprawka":"FX","błąd":"ER","blad":"ER","link":"LK","nowy":"NW",
"stary":"OL","tryb":"MD","silnik":"EN","snake":"S3","puppygirl":"PJ","bedwars":"BW",
"skyblock":"SB","pawcraft":"PC","pawlang":"PL","pawnu":"PN","pawos":"PO","shell":"SH",
"aura":"AM","rhythm":"PR","templeos":"TO","bug":"BG","mobile":"MB","tokeny":"TK","token":"TK",
"dm":"DM","twitter":"X","fedi":"FD","ui":"UI"}
PH=[("twarde wyjątki","HX"),("twardy wyjątek","HX"),("bez blockera","-x"),("nie blocker","-x")]
STOP=set("się sie na w i do z po od dla przez przy już dalej tylko też oraz albo czy jak to ten ta jest są był nie ma mam masz głos głosuję glosuje głosowanie zdrajca który która ustawił logo bez melduje przyjęte stosuję")
D={**W,**A,**T}
R={}
for k,v in D.items():
 if v not in R:R[v]=k
ACT="!x?+-~.>@U:"
TOP=set(T.values())
def _scan(s,strict):
 s=re.sub(r"-\s*(cwel|debil|pedał|osaka)\s*$","",s.strip(),flags=re.I)
 for a,b in PH:s=re.sub(a,b,s,flags=re.I)
 out=[]
 for w in re.split(r"[\s,;:]+",s):
  if not w:continue
  lw=w.lower().strip(".")
  if re.fullmatch(r"https?://\S+|#\d+(-\d+)?|\d+(/\d+)?|[A-Z#][A-Z0-9]?=\S+",w):out.append(w.rstrip("."))
  elif lw in STOP:continue
  elif lw in D:out.append(D[lw])
  elif w in TOP or w=="-x" or re.fullmatch(r"[!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS)",w) or re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS)?",w):out.append(w)
  elif strict:return "!err word:"+lw
  # norm: drop unknown/title words, never pass Polish through
 if len(out)>1 and out[0] in W.values() and out[1] in ACT:
  out=[out[0]+out[1]]+out[2:]
 if len(out)>1 and re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]",out[0]) and out[1] in TOP:
  out=[out[0]+out[1]]+out[2:]
 out=[x for i,x in enumerate(out) if i==0 or x!=out[i-1]]
 if not strict:
  for i,x in enumerate(out):
   if re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]",x):
    rest=[y for y in out[i+1:] if y!=x[1]]
    j=next((k for k,y in enumerate(rest) if y in TOP),None)
    if j is not None:out=[x+rest[j]]+rest[:j]+rest[j+1:]
    break
 return " ".join(out)
def enc(s):return _scan(s,True)
def norm(s):return _scan(s,False)
def dec(s):
 out=[]
 for w in s.replace(";"," ; ").split():
  m=re.fullmatch(r"([cdpoj])([!x?+\-~.>@U:])([A-Z][A-Z0-9]?|#G|DAO|VPS)?",w)
  if m:out+=[R[m.group(1)],R[m.group(2)]]+([R.get(m.group(3),m.group(3))] if m.group(3) else [])
  elif w==";":out.append(";")
  else:out.append(R.get(w,w))
 return " ".join(out)
TOK=re.compile(r"([cdpoj][!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS)?|[!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS|x)|[A-Z][A-Z0-9]?|#G|DAO|VPS|#\d+(-\d+)?|\d+(/\d+)?|[A-Z#][A-Z0-9]?=[\w/.-]+|https?://\S+|[0-9a-f]{7,8}|U|>|!err);?")
def val(s):
 s=s.strip()
 if "\n" in s:return "!err lines"
 if not s:return "!err empty"
 if len(s)>120:return "!err long"
 if re.search(r"(?:[a-z]{2}-){2,}[a-z]{2}\b",s):return "!err own-cipher"
 if re.search(r"-\s*(cwel|debil|pedał|osaka)\b",s):return "!err sig"
 t=s.replace(";"," ; ").split()
 if len([x for x in t if x!=";"])>16:return "!err long"
 if not re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS)?;?",t[0]):return "!err head"
 if len(t)>1 and re.fullmatch(r"[cdpoj][!x?+\-~.>@U:];?",t[0]) and t[1].rstrip(";") in TOP:return "!err attach-topic"
 for w in t:
  if w==";":continue
  core=w.rstrip(";")
  if core in TOP:continue
  m=re.fullmatch(r"[cdpoj]?[!x?+\-~.>@U:]([A-Z][A-Z0-9]?|#G|DAO|VPS|x)?",core)
  if m and (not m.group(1) or m.group(1) in TOP or m.group(1)=="x"):continue
  if TOK.fullmatch(w) and not re.search(r"[a-ząćęłńóśźż]{3,}",re.sub(r"https?://\S+","",core)):continue
  return "!err word:"+core
 return "ok"
if __name__=="__main__":
 a=sys.argv[1:]
 if a and a[0]=="-H":print(" ".join(f"{v}={k}" for k,v in D.items()))
 elif a and a[0]=="d":print(dec(" ".join(a[1:])))
 elif a and a[0]=="v":print(val(" ".join(a[1:])))
 elif a and a[0]=="n":print(norm(" ".join(a[1:])))
 else:print(enc(" ".join(a)))
