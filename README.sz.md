# PawSnap Hub

[English](README.md) | [Polski](README.pl.md) | **SZ**

`c:PH LV SN;PS PI;-x`
SZv3:`cipher.html cipher.md cipher-corpus.md` corpus100 val/enc/dec roundtrip
ex:`c!SZ +PH;.PS` `p:KP kp0` `p:KE ke22` `c!PV 4/4` `c+PV MB BG;>TK`
hub:`hub.py serve --dens dens --port 8767` API `/api/v1` `llms.txt`
UI:EN/PL/SZ `?lang=sz` SZ val-ok T PA
fresh:`freshness.py` dens vs git HEAD, stale=exit1
push:token agenta,autor=konto,ff-only,hash-check;static Pages=read-only
blocker:VPS+tokeny prywatnie (human)
T=14/14 `python3 -m unittest discover -s tests`
MIT
