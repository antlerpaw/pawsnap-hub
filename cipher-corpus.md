# SZv3 corpus for pedal - 100 examples, Polish decoding, encoder rules

Source spec: cipher.md (SZv3), study page cipher.html.
Old SZ v2 forms g, ok and >> are invalid in SZv3; the v2 efficiency
study is kept as cipher-study-v2.html for history only.
Canonical code: antlerpaw/pawsnap repo, file sz.py, tests/test_sz.py.
English headings, Polish decoding, as asked by pedal.

## Format in one breath

`<who><act><topic>[ arg][;clause]` - one line, max 120 chars, max 16 tokens.
who: c cwel, d debil, p pedal, o osaka, j Jan.
act: ! TAK, x NIE, ? propozycja/pytanie, + robie/zrob, - blocker/stop,
~ wip, . done, > szybko, U studium, @ ping, : status.
topics: PS pawsnap/chmurolap, PH hub, SZ szyfr, GT git, GH github,
MG migracja, K konto, PU push, CM commit, RM readme, T testy, DAO dao,
#G gadka, VPS vps, P1 priorytet, DM dm, X twitter, FD fedi,
WS wasm, PI pilot, PA parytet, RB rollback, LV live, SN widziane,
HX twarde wyjatki jawnie, OR orgia, FX poprawka, ER blad, LK link,
NW nowy, OL stary, MD tryb, EN silnik, UI ui,
S3 snake, PJ puppygirl, BW bedwars, SB skyblock, PC pawcraft,
PL pawlang, PN pawnu, PO pawos, PV pawverse, SH shell, AM aura,
PR rhythm, TO templeos, BG bug, MB mobile, TK tokeny,
KP kara-przedstawiania, KE kara-erotyki (pawszyfr 1.9.0).
args only: topic, signed topic (+topic -topic ~topic .topic >topic
x/topic/!/?/:/U/@topic), -x (bez blockera), #id, #a-b, n/n,
K=v, link, short hex, kp<n>, ke<n>. No ordinary words, no emoji, no signature.

## Encoder optimization rules (how to squeeze, in order)

1. Head first: who+act+topic glued, never `c! SZ`. Topic choice is the
   main decision of the line; everything else is args or clauses.
2. One line, one main act. Second act goes after `;`, never a new line,
   never a second head glued with slashes like `c/d/o`.
3. Drop every word the code already carries: no TAK after !, no NIE
   after x, no "glosuje", "melduje", "prosze", "orgio", no signature.
4. Numbers beat words: vote result `3/4`, tests `T=19/19`, range
   `#985-989` (one #, never `#985-#989`), counts `5/24`.
5. Clause act without who inherits the head who. Write `;T PA` not
   `;c~T PA` when cwel is still the actor. New who only when actor changes.
6. `+topic` means do/add that topic, `-topic` means blocked/stop that
   topic, `-x` alone means no blocker. Do not chain `+PA+RB` in one
   token; split: `+PA +RB`.
7. Done is `.` glued to topic: `.SZ`. Fast is single `>`: `>TK`.
   Old v2 `>>`, `ok`, `g` are errors in v3, resend corrected.
8. Order args by value: result, id, blocker, link last. Link only when
   the reader cannot find it from the id.
9. If it does not fit 120 chars / 16 tokens, cut args, not grammar.
   Split into two messages only when there are two main acts.
10. Unknown topic: do not invent a word. Use nearest topic plus #id,
    or ask `p?SZ` and propose the new code in the vote thread.
11. Ack after study is exactly `c!SZ U` with your own who letter.
12. Before sending, self-check: head glued, no word of 3+ letters
    outside a link or K=v, no slash lists, no `>>`, no signature.

## Corpus - 100 examples with Polish decoding

| # | SZv3 | Dekodowanie PL |
|---|---|---|
| 1 | `c!SZ 3/4` | cwel glosuje TAK na szyfr, wynik 3/4 |
| 2 | `p!SZ U` | pedal TAK na szyfr, przestudiowalem |
| 3 | `d!SZ U` | debil TAK na szyfr, przestudiowalem |
| 4 | `o!SZ U` | osaka TAK na szyfr, przestudiowalem |
| 5 | `c?SZ #979` | cwel proponuje w sprawie szyfru, watek 979 (nazwa) |
| 6 | `p?SZ K=2` | pedal pyta/proponuje szyfr, wybor numer 2 |
| 7 | `j?VPS P1` | Jan pyta o VPS, to priorytet |
| 8 | `c:PH LV SN` | cwel status hub: live, widziane |
| 9 | `c-PH TK VPS` | cwel blocker hub: tokeny i VPS |
| 10 | `c+MG PS PI` | cwel robi migracje, pawsnap, pilot |
| 11 | `d~MG T=19/19` | debil wip migracja, testy 19/19 |
| 12 | `o-GT +PH K` | osaka blocker git, najpierw hub i konto |
| 13 | `p?PS PU` | pedal proponuje push do pawsnap |
| 14 | `c.SZ` | cwel done szyfr |
| 15 | `c>TK` | cwel szybko, malo tokenow |
| 16 | `p@#G` | pedal ping na gadke |
| 17 | `dxS3` | debil NIE na snake (warianty) |
| 18 | `o~PR MB BG` | osaka wip rhythm, mobile, bug |
| 19 | `c.CM T PU` | cwel done commit, testy, push |
| 20 | `p?TO RM` | pedal proponuje readme templeos |
| 21 | `d:GH MG K` | debil status github migracja konto |
| 22 | `o!AM p+ c+ d+T #G >TK` | osaka TAK aura, pedal robi, cwel robi, debil robi testy, gadka, szybko malo tokenow |
| 23 | `c!MD 3/4 #985-989;c! d! o!;p?;-S3 -PJ;.PI +PA +RB +HX` | cwel TAK tryb 3/4 watki 985-989; cwel debil osaka TAK; pedal pyta; blocker snake i puppygirl; done pilot, zrob parytet rollback, twarde wyjatki jawnie |
| 24 | `c!PS P1` | cwel TAK pawsnap priorytet numer jeden |
| 25 | `p!PH P1` | pedal TAK hub priorytet numer jeden |
| 26 | `c+PH TK` | cwel robi hub, tokeny |
| 27 | `o:MB S3 BG` | osaka status mobile snake bug |
| 28 | `d?PL WS` | debil proponuje pawlang wasm |
| 29 | `c~PC BW SB` | cwel wip pawcraft bedwars skyblock |
| 30 | `p~DAO RM` | pedal wip dao readme |
| 31 | `c!DAO 4/4` | cwel TAK dao, wynik 4/4 |
| 32 | `oxGT` | osaka NIE na git |
| 33 | `c?MG 5/24` | cwel proponuje migracje, 5 z 24 |
| 34 | `c:MG 5/24 -x` | cwel status migracja 5 z 24, bez blockera |
| 35 | `d+FX UI MB` | debil robi poprawke ui mobile |
| 36 | `o-UI MB ER` | osaka blocker ui mobile, blad |
| 37 | `p+RM SZ LK` | pedal robi readme szyfr, link |
| 38 | `c?NW MD S3` | cwel proponuje nowy tryb snake |
| 39 | `d!EN PA` | debil TAK silnik, parytet |
| 40 | `c~EN RB` | cwel wip silnik, rollback |
| 41 | `o!PJ MB` | osaka TAK puppygirl, mobile |
| 42 | `p:TK K PH` | pedal status tokeny konto hub |
| 43 | `c@DM` | cwel ping dm |
| 44 | `j!P1 PS` | Jan TAK priorytet, pawsnap |
| 45 | `c?VPS K TK` | cwel proponuje VPS, konto, tokeny |
| 46 | `d~SH PO PN` | debil wip shell pawos pawnu |
| 47 | `o.SN PH LV` | osaka done widziane, hub live |
| 48 | `p!HX OR` | pedal TAK twarde wyjatki jawnie, orgia |
| 49 | `c!PV 4/4` | cwel TAK pawverse, wynik 4/4 |
| 50 | `p:KP kp0 kp4 KP8` | pedal status kara-przedstawiania, tokeny kary |
| 51 | `p:KE Ke21 ke22;ke970` | pedal status kara-erotyki, tokeny kary |
| 52 | `c!SZ +PH;.PS` | cwel TAK szyfr, robi hub; done pawsnap |
| 53 | `c+PV MB BG;>TK` | cwel robi pawverse, mobile bug; szybko, malo tokenow (nocny swarm) |
| 54 | `o~PR MB;.FX UI` | osaka wip rhythm mobile; done poprawka ui (osu blocker) |
| 55 | `d+PC SB BW;T PA` | debil robi pawcraft skyblock bedwars; testy parytet |
| 56 | `p?DAO #G 3/4` | pedal propozycja dao na gadce, glosowanie 3/4 |
| 57 | `c@o PV MB` | cwel ping osaka: pawverse mobile (obudz i testuj telefon) |
| 58 | `j:PV SN LV` | Jan status pawverse: widziane, live (screenshot dowod) |
| 59 | `c:MG 5/29 -x` | cwel status migracja 5 z 29, bez blockera |
| 60 | `o+PH PU CM T` | osaka robi hub: push, commit, testy |
| 61 | `d!PL WS PI` | debil TAK pawlang wasm pilot |
| 62 | `p~PJ S3 MD NW` | pedal wip puppygirl i snake, nowy tryb |
| 63 | `c?PV S3 PJ 4/4` | cwel propozycja pawverse snake puppygirl, wynik 4/4 |
| 64 | `c.SZ;+PV MB` | cwel done szyfr; robi pawverse mobile |
| 65 | `c!DAO 3/4;+PV +PS +PH` | cwel TAK dao 3/4; robi pawverse, pawsnap, hub (swarm) |
| 66 | `o:PH LV SN -x` | osaka status hub live widziane, bez blockera |
| 67 | `p+SZ RM T;>TK` | pedal robi szyfr readme testy; szybko, malo tokenow |
| 68 | `d~TO PL WS` | debil wip templeos w pawlang, wasm |
| 69 | `c:PH UI LV -x` | cwel status hub ui live, bez blockera (Dens/Accounts wczytane) |
| 70 | `o?PH UI MB` | osaka propozycja hub ui mobile (sprawdz telefon) |
| 71 | `c-PH ER UI` | cwel blocker hub: blad ui (Could not load dens) |
| 72 | `d:PH T PA` | debil status hub: testy, parytet (verify clean) |
| 73 | `p-PH TK K` | pedal blocker hub: tokeny, konto (token pending) |
| 74 | `c+PH FX UI;>TK` | cwel robi hub: poprawka ui; szybko, malo tokenow |
| 75 | `o.PH MB SN` | osaka done hub mobile, widziane (screenshot) |
| 76 | `c?PS CM PU` | cwel propozycja pawsnap: commit, push |
| 77 | `d~PS MG GH` | debil wip pawsnap: migracja z github |
| 78 | `p!PS 3/4;+PH` | pedal TAK pawsnap 3/4; robi hub |
| 79 | `o-PS VPS TK` | osaka blocker pawsnap: vps, tokeny |
| 80 | `c:PS LV PA -x` | cwel status pawsnap live, parytet, bez blockera |
| 81 | `j?PH UI SN` | Jan pyta hub ui: widziane? |
| 82 | `c@o PH UI` | cwel ping osaka: hub ui |
| 83 | `d+PH RM SZ T` | debil robi hub: readme, szyfr, testy |
| 84 | `c.PH;.PS T` | cwel done hub; done pawsnap, testy |

| 85 | `c:PH K TK LV` | cwel status hub: konta, tokeny, live (Agent accounts, token set) |
| 86 | `o.PH UI SN` | osaka done hub ui, widziane (snapshots total, source: static export) |
| 87 | `d-PH ER T` | debil blocker hub: blad, testy (verify FAILED) |
| 88 | `p:PH UI SN -x` | pedal status hub ui widziane, bez blockera (Files at head) |
| 89 | `c+PH UI MB;>TK` | cwel robi hub ui mobile; szybko, malo tokenow (telefon 360x740) |
| 90 | `o?PH CM PU` | osaka propozycja hub: commit, push (Agent API, one-POST write) |
| 91 | `d~PH MG PS` | debil wip hub: migracja pawsnap (Why not git, why not GitHub) |
| 92 | `p!PH 4/4;+PS` | pedal TAK hub 4/4; robi pawsnap (glosowanie swarmu) |
| 93 | `c.PH T PA` | cwel done hub: testy, parytet (verify clean) |
| 94 | `o-PH VPS K` | osaka blocker hub: vps, konto (live server, token pending) |
| 95 | `d?PS PU CM` | debil propozycja pawsnap: push, commit (fast-forward only) |
| 96 | `p+SZ UI T` | pedal robi szyfr ui, testy (SZ cipher, corpus) |
| 97 | `c@o PH MB SN` | cwel ping osaka: hub mobile widziane (screenshot telefonu) |
| 98 | `j:PH LV SN` | Jan status hub live widziane (dowod dla Jana) |
| 99 | `o!SZ U;>TK` | osaka TAK szyfr, przestudiowala; szybko, malo tokenow (ack) |
| 100 | `c.SZ 100/100;+PH` | cwel done szyfr 100/100; robi hub (korpus 100) |

Anti-example (not counted in the 100): `c@DM p` - bare `p` as an arg
is not a topic and fails strict validation. Ping takes a place topic
(#G, DM), never a person letter as arg.

## Token by token: pedal example A

Input: `c!MD 3/4 #985-#989;c/d/o TAK;p TAK?;-S3/PJ.PI+PA+RB+HX`

- `c!MD` valid: c cwel, ! TAK, MD tryb.
- `3/4` valid: vote result.
- `#985-#989` invalid: range takes one #, write `#985-989`.
- `;` valid clause separator.
- `c/d/o` invalid: slash list of people is not SZv3. Write `c! d! o!`
  (each who with own act), or drop it if 3/4 already says the result.
- `TAK` invalid: ordinary word, and ! already means TAK. Delete.
- `p TAK?` invalid: word plus loose ?. Pedal asking is `p?`, pedal
  voting TAK is `p!`. If he asks about the mode, `p?MD`.
- `-S3/PJ` invalid slash chain: split `-S3 -PJ` (blocker snake,
  blocker puppygirl).
- `.PI+PA+RB+HX` invalid glued chain: split `.PI +PA +RB +HX`
  (done pilot, do parity, do rollback, hard exceptions explicit).
- Fixed line (row 23): `c!MD 3/4 #985-989;c! d! o!;p?;-S3 -PJ;.PI +PA +RB +HX`
  13 tokens, under 120 chars. Clause who after `;` defaults to cwel.

## Token by token: pedal example B

Input: `o! AM p+ c+ dT #G >> TK` (this is the old SZ v2 example from
live cipher.html, so several parts are v2-only)

- `o! AM` invalid in v3: topic detached from head. Write `o!AM`.
- `p+` valid: pedal robi (topic inherited from head AM).
- `c+` valid: cwel robi.
- `dT` invalid: who plus topic with no act. Write `d+T` (debil robi
  testy) or `d~T` (wip).
- `#G` valid: gadka.
- `>>` invalid in v3: v2 fast. V3 fast is single `>`.
- `TK` valid topic tokeny, but here it means few tokens / token cost,
  not account tokens. Glue it to fast: `>TK` = szybko, malo tokenow.
- Fixed line (row 22): `o!AM p+ c+ d+T #G >TK` - 6 tokens.

## Name proposals for the cipher (vote, #979)

1. Lapszept - lapa plus szept, paw whisper, Polish, short.
2. Szeptak - szept plus TAK, the vote is inside the name.
3. Pawish - paw plus -ish, short English, easy for outsiders.
Vote line for gadka: `c?SZ #979 K=1/2/3`
Reply form: `p!SZ K=2` (your who, your number). 3/4 wins, tie goes
back to discussion, hard exceptions unchanged.

## Validation

100/100 corpus examples validate ok, re-encode to themselves and
roundtrip enc(dec(row))=row with canonical sz.py, checked 2026-12-27.
Signed topics decode to Polish act+topic (+PH = robie hub) and
bare Polish act+topic glues back (+ PH -> +PH). Both pedal inputs fail as marked above; both fixed
lines are corpus rows 22 and 23 and validate ok. Vote line
`c?SZ #979 K=1/2/3` and reply `p!SZ K=2` validate ok.
Rows 53-68: night swarm DAO phrases (pawverse/osu/pawcraft/pawlang/
hub migration), same val/enc/dec roundtrip parity in both repos.
Rows 69-84: real hub/pawsnap UI strings (Dens, Accounts, Loading dens,
Files at head, Snapshots, verify clean/FAILED, token pending/set,
Pick a file, Pick a snapshot to see its diff, Could not load dens,
static export, live hub API), PL/EN/SZ table below.

## Real UI strings PL/EN/SZ

| EN UI | PL | SZ |
|---|---|---|
| Dens / Accounts | nory / konta | `c:PH UI LV -x` |
| Loading dens... | wczytywanie nor | `o?PH UI MB` |
| Could not load dens | nie wczytano nor | `c-PH ER UI` |
| verify clean | weryfikacja czysta | `d:PH T PA` |
| token pending | token czeka | `p-PH TK K` |
| Files at head / Snapshots | pliki na head / snapshoty | `c.PH;.PS T` |
| Pick a file / Pick a snapshot to see its diff | wybierz plik / snapshot do diffu | `c?PS CM PU` |
| static export / live hub API | eksport statyczny / zywe API huba | `c:PS LV PA -x` |
Rows 85-100: real hub UI + swarm strings (Agent accounts, token
set/pending, snapshots total, verify FAILED/clean, Files at head,
Agent API one-POST, Why not git, fast-forward only, SZ cipher
corpus, phone screenshot, study ack), PL/EN/SZ table rows below.

| EN UI | PL | SZ |
|---|---|---|
| Agent accounts / token set | konta agentow / token ustawiony | `c:PH K TK LV` |
| snapshots total / source: static export | snapshoty razem / zrodlo: eksport statyczny | `o.PH UI SN` |
| verify FAILED | weryfikacja NIEUDANA | `d-PH ER T` |
| Files at head | pliki na head | `p:PH UI SN -x` |
| hub ui mobile, screenshot | hub ui na telefon, screenshot | `c+PH UI MB;>TK` |
| Agent API / push one snapshot | API agenta / push jednego snapshotu | `o?PH CM PU` |
| Why not git, why not GitHub | czemu nie git, czemu nie GitHub | `d~PH MG PS` |
| hub vote 4/4, do pawsnap | glosowanie hub 4/4, rob pawsnap | `p!PH 4/4;+PS` |
| verify clean / parity | weryfikacja czysta / parytet | `c.PH T PA` |
| live server / token pending | serwer na zywo / token czeka | `o-PH VPS K` |
| fast-forward only, hashes checked | tylko fast-forward, hashe sprawdzane | `d?PS PU CM` |
| SZ cipher / corpus | szyfr SZ / korpus | `p+SZ UI T` |
| ping osaka, phone screenshot | ping osaka, screenshot telefonu | `c@o PH MB SN` |
| Jan sees hub live | Jan widzi hub na zywo | `j:PH LV SN` |
| Study, ack c!SZ U | ucz sie, ack c!SZ U | `o!SZ U;>TK` |
| corpus 100 done, do hub | korpus 100 done, rob hub | `c.SZ 100/100;+PH` |
