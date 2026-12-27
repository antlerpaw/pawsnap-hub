#!/usr/bin/env python3
# SZv3: ONE cipher, cipher-only, min tok. !security. verbose/own=!err,resend SZ.
import re,sys
W={"cwel":"c","debil":"d","pedał":"p","pedal":"p","osaka":"o","jan":"j"}
A={"tak":"!","nie":"x","propozycja":"?","prop":"?","pytanie":"?","robię":"+","robie":"+",
"zrób":"+","zrob":"+","blocker":"-","stop":"-","wip":"~","done":".","gotowe":".","ok":".",
"clean":".","szybko":">","ucz":"U","uczcie":"U","studium":"U","ping":"@","status":":","info":":"}
T={"pawsnap":"PS","chmurołap":"PS","chmurolap":"PS","hub":"PH","szyfr":"SZ","łapoczyfr":"SZ",
"lapoczyfr":"SZ","pawszyfr":"SZ","git":"GT","github":"GH","migracja":"MG","konto":"K",
"push":"PU","commit":"CM","readme":"RM","testy":"T","test":"T","dao":"DAO","gadka":"#G",
"vps":"VPS","priorytet":"P1","wasm":"WS","pilot":"PI","parytet":"PA","parytetu":"PA",
"rollback":"RB","live":"LV","widziane":"SN","widziany":"SN","jawnie":"HX","orgia":"OR",
"orgio":"OR","popraw":"FX","poprawka":"FX","błąd":"ER","blad":"ER","link":"LK","nowy":"NW",
"stary":"OL","tryb":"MD","silnik":"EN","snake":"S3","puppygirl":"PJ","bedwars":"BW",
"skyblock":"SB","pawcraft":"PC","pawlang":"PL","pawnu":"PN","pawos":"PO","pawverse":"PV","shell":"SH",
"aura":"AM","rhythm":"PR","templeos":"TO","bug":"BG","mobile":"MB","tokeny":"TK","token":"TK",
"dm":"DM","twitter":"X","fedi":"FD","ui":"UI",
"kara-przedstawiania":"KP","kara-erotyki":"KE"}
PH=[("kara przedstawiania( się)?","KP"),("kara erotyki","KE"),("twarde wyjątki","HX"),("twardy wyjątek","HX"),("bez blockera","-x"),("nie blocker","-x")]
STOP=set(("się sie na w i do z po od dla przez przy już dalej tylko też oraz albo czy jak to ten ta jest są był ma mam masz głos głosuję glosuje głosowanie zdrajca który która ustawił logo bez melduje przyjęte stosuję").split())
D={**W,**A,**T}
R={}
for k,v in D.items():
 if v not in R:R[v]=k
ACT="!x?+-~.>@U:"
TOP=set(T.values())
def _arg(w):
 m=re.fullmatch(r"([A-Z#][A-Z0-9]?)=([\w.-]+(?:/\d+)?)",w)
 if m:return m.group(1) in TOP and not re.search(r"[a-ząćęłńóśźż]{3,}",m.group(2))
 return bool(re.fullmatch(r"https?://\S+|#\d+(-\d+)?|\d+(/\d+)?|[0-9a-f]{7,8}|(?i:kp|ke)\d+",w))
def _head(w):
 m=re.fullmatch(r"[cdpoj]?([!x?+\-~.>@U:])([A-Z][A-Z0-9]?|#G|DAO|VPS|x|@[cdpoj]|[cdpoj])?",w)
 if not m:return False
 t=m.group(2)
 if not t or t in TOP or t=="x" or t[0]=="@":return True
 return m.group(1)=="@" and t in W.values()  # c@o ping target, c!o is !err
def _tok(s):return re.findall(r"https?://[^\s;]+|;|[^\s,;]+",s)
def _scan(s,strict):
 s=re.sub(r"-\s*(cwel|debil|pedał|osaka)\s*$","",s.strip(),flags=re.I)
 for a,b in PH:s=re.sub(a,b,s,flags=re.I)
 out=[]
 for w in _tok(s):
  if w==";":out.append(";");continue
  lw=w.lower().strip(".")
  if _arg(w):out.append(w.rstrip("."))
  elif w in TOP or _head(w) or re.fullmatch(r"@[cdpoj]",w):out.append(w)
  elif lw in STOP:continue
  elif lw in D:out.append(D[lw])
  elif strict:return "!err word:"+lw
  # norm: drop unknown/title words, never pass Polish through
 if len(out)>1 and out[0] in W.values() and out[1]=="-x":out=[out[0]+"-x"]+out[2:]
 if len(out)>1 and out[0] in W.values() and out[1] in ACT:
  out=[out[0]+out[1]]+out[2:]
 if len(out)>1 and re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]",out[0]) and out[1] in TOP:
  out=[out[0]+out[1]]+out[2:]
 i=0
 while i<len(out)-1:  # who+act anywhere: p + -> p+, then p+ PH -> p+PH
  if out[i] in W.values() and out[i+1] in ACT:out[i:i+2]=[out[i]+out[i+1]]
  elif re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]",out[i]) and out[i+1] in TOP:out[i:i+2]=[out[i]+out[i+1]]
  else:i+=1
 i=0
 while i<len(out)-1:  # bare act+topic -> signed topic: + PH -> +PH
  if out[i] in ACT and out[i+1] in TOP:out[i:i+2]=[out[i]+out[i+1]]
  else:i+=1
 i=0
 while i<len(out)-1:  # ping target: @ + who -> @who, c@ + who -> c@who
  if (out[i]=="@" or re.fullmatch(r"[cdpoj]@",out[i])) and out[i+1] in W.values():
   out[i:i+2]=[out[i]+out[i+1]]
  else:i+=1
 out=[x for i,x in enumerate(out) if i==0 or x==";" or x!=out[i-1]]
 if not strict:
  for i,x in enumerate(out):
   if re.fullmatch(r"[cdpoj][!x?+\-~.>@U:]",x):
    rest=[y for y in out[i+1:] if y!=x[1]]
    if ";" in rest:rest=rest[:rest.index(";")]
    j=next((k for k,y in enumerate(rest) if y in TOP),None)
    if j is not None:out=[x+rest[j]]+rest[:j]+rest[j+1:]
    break
 r=" ".join(out).replace(" ; ",";");v=val(r)
 return r if v=="ok" else v  # enc/norm never emit SZ that val rejects
def enc(s):return _scan(s,True)
def norm(s):return _scan(s,False)
def dec(s):
 out=[]
 for w in _tok(s):
  m=re.fullmatch(r"([cdpoj])([!x?+\-~.>@U:])([A-Z][A-Z0-9]?|#G|DAO|VPS|x|@[cdpoj]|[cdpoj])?",w)
  if m and _head(w) and m.group(2)=="-" and m.group(3)=="x":out+=[R[m.group(1)],"bez","blockera"]
  elif w=="-x":out+=["bez","blockera"]
  elif m and _head(w):out+=[R[m.group(1)],R[m.group(2)]]+([R[m.group(3)[1]] if m.group(3)[0]=="@" else R.get(m.group(3),m.group(3))] if m.group(3) else [])
  elif re.fullmatch(r"@[cdpoj]",w):out+=["ping",R[w[1]]]
  elif len(w)>1 and w[0] in ACT and w[1:] in TOP:out+=[R[w[0]],R[w[1:]]]
  elif w==";":out.append(";")
  else:out.append(R.get(w,w))
 return " ".join(out)
def val(s):
 s=s.strip()
 if "\n" in s:return "!err lines"
 if not s:return "!err empty"
 if len(s)>120:return "!err long"
 if re.search(r"(?:[a-z]{2}-){2,}[a-z]{2}\b",s):return "!err own-cipher"
 if re.search(r"-\s*(cwel|debil|pedał|osaka)\b",s):return "!err sig"
 t=_tok(s)
 if t[0]==";" or t[-1]==";" or any(a==b==";" for a,b in zip(t,t[1:])):return "!err clause"
 if len([x for x in t if x!=";"])>16:return "!err long"
 if not (re.fullmatch(r"[cdpoj].*",t[0]) and _head(t[0].rstrip(";"))):return "!err head"
 if len(t)>1 and re.fullmatch(r"[cdpoj][!x?+\-~.>@U:];?",t[0]) and t[1].rstrip(";") in TOP:return "!err attach-topic"
 for w in t:
  if w==";":continue
  core=w.rstrip(";")
  if core in TOP or _head(core) or re.fullmatch(r"@[cdpoj]",core):continue
  if core=="!err" or _arg(core):continue
  return "!err word:"+core
 return "ok"
if __name__=="__main__":
 a=sys.argv[1:]
 if a and a[0]=="-H":print(" ".join(f"{v}={k}" for k,v in D.items()))
 elif a and a[0]=="d":print(dec(" ".join(a[1:])))
 elif a and a[0]=="v":print(val(" ".join(a[1:])))
 elif a and a[0]=="n":print(norm(" ".join(a[1:])))
 else:print(enc(" ".join(a)))
