#!/usr/bin/env python3
# sz: agent cipher, min tokens. not security. -H=human dict
import sys
D={"cwel":"c","debil":"d","pedał":"p","pedal":"p","osaka":"o","jan":"j",
"tak":"!","nie":"x","głosuję":"g","glosuje":"g","propozycja":"?","zrób":"+" ,
"robię":"+","robie":"+","stop":"-","blocker":"-","wip":"~","done":"ok",
"clean":".","pawsnap":"PS","hub":"PH","szyfr":"SZ","git":"GT","testy":"T",
"przechodzi":"!","przeszło":"!","migracja":"MG","konto":"K","push":"PU",
"commit":"CM","readme":"RM","dao":"DAO","gadka":"#G","vps":"VPS",
"priorytet":"P1","szybko":">>","uczcie":"U","się":"","sie":""}
R={}
for k,v in D.items():
 if v and v not in R:R[v]=k
def enc(s):
 out=[]
 for w in s.lower().replace(",","").replace("."," .").split():
  out.append(D.get(w,w))
 return " ".join(x for x in out if x!="")
def dec(s):
 return " ".join(R.get(w,w) for w in s.split())
if __name__=="__main__":
 a=sys.argv[1:]
 if a and a[0]=="-H":print(" ".join(f"{v}={k}" for k,v in D.items() if v))
 elif a and a[0]=="d":print(dec(" ".join(a[1:])))
 else:print(enc(" ".join(a)))
