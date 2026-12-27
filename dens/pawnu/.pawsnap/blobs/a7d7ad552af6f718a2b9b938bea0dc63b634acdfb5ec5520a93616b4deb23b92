#!/bin/sh
# PawNU test suite. Uses only the freshly built ./pawnu binary
# (plus POSIX sh itself) inside a throwaway directory.
set -u
cd "$(dirname "$0")/.." || exit 1
PAWNU="$PWD/pawnu"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT INT TERM
cd "$TMP" || exit 1

pass=0
fail=0
check() { # check NAME EXPECTED ACTUAL
    if [ "$2" = "$3" ]; then
        pass=$((pass + 1))
    else
        fail=$((fail + 1))
        printf 'FAIL: %s\n  expected: [%s]\n  actual:   [%s]\n' "$1" "$2" "$3"
    fi
}
check_rc() { # check_rc NAME EXPECTED_RC ACTUAL_RC
    check "$1 (exit code)" "$2" "$3"
}

# echo / pwd
check "echo plain" "hello world" "$("$PAWNU" echo hello world)"
check "echo -n" "nonl" "$("$PAWNU" echo -n nonl)"
check "echo -e" "a	b" "$("$PAWNU" echo -e 'a\tb')"
check "echo flag-like arg" "-x" "$("$PAWNU" echo -x)"
check "pwd" "$TMP" "$("$PAWNU" pwd -P)"

# mkdir / touch / cat / ls
"$PAWNU" mkdir -p a/b/c; check_rc "mkdir -p" 0 $?
"$PAWNU" mkdir a 2>/dev/null; check_rc "mkdir existing fails" 1 $?
"$PAWNU" touch a/one.txt a/two.txt
check "ls sorted" "b
one.txt
two.txt" "$("$PAWNU" ls a)"
"$PAWNU" touch .hidden
check "ls hides dotfiles" "a" "$("$PAWNU" ls)"
check "ls -a shows dotfiles" ".hidden
a" "$("$PAWNU" ls -a | grep -v '^\.$' | grep -v '^\.\.$')"
check "ls -F marks dirs" "a/" "$("$PAWNU" ls -F | grep '^a')"
printf 'alpha\nbeta\ngamma\ndelta\n' > lines.txt
check "cat file" "alpha
beta
gamma
delta" "$("$PAWNU" cat lines.txt)"
check "cat stdin" "piped" "$(printf 'piped\n' | "$PAWNU" cat)"
check "cat dash stdin" "dash" "$(printf 'dash\n' | "$PAWNU" cat -)"
"$PAWNU" cat missing.txt 2>/dev/null; check_rc "cat missing fails" 1 $?
check "cat binary safe" "3" "$(printf 'a\0b' > bin.dat; "$PAWNU" cat bin.dat | wc -c | tr -d ' ')"

# head / tail
check "head -n 2" "alpha
beta" "$("$PAWNU" head -n 2 lines.txt)"
check "head -2" "alpha
beta" "$("$PAWNU" head -2 lines.txt)"
check "head -n -1" "alpha
beta
gamma" "$("$PAWNU" head -n -1 lines.txt)"
check "head -c 5" "alpha" "$("$PAWNU" head -c 5 lines.txt)"
check "tail -n 2" "gamma
delta" "$("$PAWNU" tail -n 2 lines.txt)"
check "tail -n +3" "gamma
delta" "$("$PAWNU" tail -n +3 lines.txt)"
check "tail -c 6" "delta" "$("$PAWNU" tail -c 6 lines.txt | tr -d '\n')"
check "head stdin" "alpha" "$("$PAWNU" head -n 1 < lines.txt)"
check "head two files has headers" "==> lines.txt <==
alpha

==> lines.txt <==
alpha" "$("$PAWNU" head -n 1 lines.txt lines.txt)"
printf 'no-newline' > partial.txt
check "tail partial last line" "no-newline" "$("$PAWNU" tail -n 1 partial.txt)"

# wc
check "wc default" "      4       4      23 lines.txt" "$("$PAWNU" wc lines.txt)"
check "wc -l" "      4 lines.txt" "$("$PAWNU" wc -l lines.txt)"
check "wc stdin" "      1       2       8" "$(printf 'one two\n' | "$PAWNU" wc)"
check "wc total" "     33 total" "$("$PAWNU" wc -c lines.txt partial.txt | tail -n 1)"
"$PAWNU" wc missing.txt 2>/dev/null; check_rc "wc missing fails" 1 $?

# cp / mv / rm
"$PAWNU" cp lines.txt copy.txt
check "cp file" "alpha" "$("$PAWNU" head -n 1 copy.txt)"
"$PAWNU" cp lines.txt copy.txt; check_rc "cp onto other file ok" 0 $?
"$PAWNU" cp copy.txt copy.txt 2>/dev/null; check_rc "cp onto itself fails" 1 $?
"$PAWNU" cp a a-copy 2>/dev/null; check_rc "cp dir without -r fails" 1 $?
"$PAWNU" cp -r a a-copy; check_rc "cp -r" 0 $?
check "cp -r contents" "one.txt" "$("$PAWNU" ls a-copy | grep one)"
"$PAWNU" cp -r a a/inside 2>/dev/null; check_rc "cp dir into itself fails" 1 $?
"$PAWNU" cp lines.txt partial.txt a; check_rc "cp many into dir" 0 $?
check "cp many landed" "lines.txt" "$("$PAWNU" ls a | grep '^lines')"
ln -s lines.txt link.txt
"$PAWNU" cp link.txt link-copy.txt
check "cp symlink stays symlink" "lines.txt" "$(readlink link-copy.txt)"
"$PAWNU" mv copy.txt moved.txt
check "mv file" "alpha" "$("$PAWNU" head -n 1 moved.txt)"
"$PAWNU" mv moved.txt a
check "mv into dir" "moved.txt" "$("$PAWNU" ls a | grep moved)"
"$PAWNU" mv moved.txt moved.txt 2>/dev/null; check_rc "mv missing fails" 1 $?
"$PAWNU" touch keep.txt
"$PAWNU" mv -n lines.txt keep.txt
check "mv -n keeps target" "" "$("$PAWNU" cat keep.txt)"
"$PAWNU" rm keep.txt; check_rc "rm file" 0 $?
"$PAWNU" rm keep.txt 2>/dev/null; check_rc "rm missing fails" 1 $?
"$PAWNU" rm -f keep.txt; check_rc "rm -f missing ok" 0 $?
"$PAWNU" rm a-copy 2>/dev/null; check_rc "rm dir without -r fails" 1 $?
"$PAWNU" rm -rf a-copy; check_rc "rm -rf dir" 0 $?
"$PAWNU" rm -rf / 2>/dev/null; check_rc "rm -rf / refused" 1 $?
"$PAWNU" rm -rf . 2>/dev/null; check_rc "rm -rf . refused" 1 $?

# touch -c and timestamps
"$PAWNU" touch -c never.txt
check "touch -c does not create" "missing" "$([ -e never.txt ] && echo present || echo missing)"
"$PAWNU" touch -t 200001010000 old.txt 2>/dev/null; check_rc "touch -t unsupported" 2 $?

# multicall dispatch via symlink names
mkdir bin
for t in cat ls cp mv rm mkdir echo pwd touch head tail wc grep sed awk find sort uniq cut tr; do
    ln -s "$PAWNU" "bin/$t"
done
check "symlink echo" "via symlink" "$(./bin/echo via symlink)"
check "symlink cat" "alpha" "$(./bin/cat lines.txt | ./bin/head -n 1)"
check "pawnu --list count" "85" "$("$PAWNU" --list | wc -l | tr -d ' ')"
"$PAWNU" nosuchtool 2>/dev/null; check_rc "unknown tool" 2 $?
check "tool --version" "cat (PawNU) 0.3.0" "$("$PAWNU" cat --version)"
"$PAWNU" cat --help >/dev/null; check_rc "tool --help" 0 $?
"$PAWNU" cp only-one 2>/dev/null; check_rc "cp needs two operands" 2 $?

# grep / sed / awk / find / sort / uniq / cut / tr
check "grep match" "beta" "$("$PAWNU" grep beta lines.txt)"
check "grep -n" "2:beta" "$("$PAWNU" grep -n beta lines.txt)"
check "grep -v count" "3" "$("$PAWNU" grep -vc beta lines.txt)"
check "grep -i" "beta" "$(printf 'BETA\n' | "$PAWNU" grep -i beta | "$PAWNU" tr A-Z a-z)"
"$PAWNU" grep zzz lines.txt >/dev/null; check_rc "grep no match rc1" 1 $?
"$PAWNU" grep beta missing.txt >/dev/null 2>&1; check_rc "grep missing rc2" 2 $?
check "grep -r" "lines.txt" "$("$PAWNU" grep -rl alpha a | "$PAWNU" head -n 1 | "$PAWNU" cut -d/ -f2)"
check "sed substitute global" "baz baz" "$(printf 'foo foo\n' | "$PAWNU" sed 's/foo/baz/g')"
check "sed -n address" "beta" "$("$PAWNU" sed -n '2p' lines.txt)"
check "sed range delete" "alpha" "$("$PAWNU" sed '2,4d' lines.txt)"
check "sed regex delete" "alpha
gamma
delta" "$("$PAWNU" sed '/beta/d' lines.txt)"
check "sed -E groups" "1a 2b" "$(printf 'a1 b2\n' | "$PAWNU" sed -E 's/([a-z])([0-9])/\2\1/g')"
printf 'edit me\n' > edit.txt
"$PAWNU" sed -i 's/edit/edited/' edit.txt
check "sed -i" "edited me" "$("$PAWNU" cat edit.txt)"
"$PAWNU" sed 'bogus' lines.txt >/dev/null 2>&1; check_rc "sed bad script rc2" 2 $?
check "awk fields" "y 1
q 2" "$(printf 'x y\np q\n' | "$PAWNU" awk '{print $2, NR}')"
check "awk -F sum END" "3" "$(printf 'a:1\nb:2\n' | "$PAWNU" awk -F: '{s+=$2} END {print s}')"
check "awk pattern compare" "bar" "$(printf 'foo 5\nbar 15\n' | "$PAWNU" awk '$2 > 10 {print $1}')"
check "awk regex rule" "2: bar" "$(printf 'foo\nbar\n' | "$PAWNU" awk '/bar/ {print NR": "$0}')"
check "awk BEGIN END" "start
x
end" "$(printf 'x\n' | "$PAWNU" awk 'BEGIN {print "start"} {print} END {print "end"}')"
check "sort" "alpha
beta
delta
gamma" "$("$PAWNU" sort lines.txt | "$PAWNU" tr '\n' ' ' | "$PAWNU" cut -c1-22 | "$PAWNU" tr ' ' '\n')"
check "sort -n" "2 y
10 x" "$(printf '10 x\n2 y\n' | "$PAWNU" sort -n)"
check "sort -ru" "b
a" "$(printf 'a\nb\na\n' | "$PAWNU" sort -ru)"
check "uniq -c" "      2 a
      1 b" "$(printf 'a\na\nb\n' | "$PAWNU" uniq -c)"
check "uniq -d" "a" "$(printf 'a\na\nb\n' | "$PAWNU" uniq -d)"
check "uniq -u" "b" "$(printf 'a\na\nb\n' | "$PAWNU" uniq -u)"
check "cut -f" "b" "$(printf 'a:b:c\n' | "$PAWNU" cut -d: -f2)"
check "cut -f range" "a:c" "$(printf 'a:b:c\n' | "$PAWNU" cut -d: -f1,3)"
check "cut -c" "bcd" "$(printf 'abcdef\n' | "$PAWNU" cut -c2-4)"
check "cut -s suppress" "" "$(printf 'nodelim\n' | "$PAWNU" cut -d: -f1 -s)"
check "tr case" "ABC" "$(printf 'abc\n' | "$PAWNU" tr a-z A-Z)"
check "tr -d digits" "hello" "$(printf 'hello123\n' | "$PAWNU" tr -d '[:digit:]')"
check "tr -s squeeze" "aba" "$(printf 'aabbaa\n' | "$PAWNU" tr -s ab)"
check "find -name" "a/lines.txt" "$("$PAWNU" find a -name 'lines.txt')"
check "find -type d" "a/b" "$("$PAWNU" find a -type d -name b)"
check "find -maxdepth" "a" "$("$PAWNU" find a -maxdepth 0)"
"$PAWNU" find missing-dir >/dev/null 2>&1; check_rc "find missing rc1" 1 $?
check "symlink grep" "beta" "$(./bin/grep beta lines.txt)"
check "symlink awk" "alpha" "$(./bin/awk 'NR==1 {print $1}' lines.txt)"



# basename / dirname / realpath / readlink / ln
check "basename" "c.txt" "$("$PAWNU" basename /a/b/c.txt)"
check "basename suffix" "c" "$("$PAWNU" basename /a/b/c.txt .txt)"
check "basename -a" "b
d" "$("$PAWNU" basename -a /a/b /c/d)"
check "basename root" "/" "$("$PAWNU" basename /)"
check "dirname" "/a/b" "$("$PAWNU" dirname /a/b/c)"
check "dirname plain" "." "$("$PAWNU" dirname plain)"
check "dirname root child" "/" "$("$PAWNU" dirname /a)"
check "realpath -m" "/b/c" "$("$PAWNU" realpath -m /a/../b/./c)"
check "realpath cwd" "$TMP" "$("$PAWNU" realpath .)"
"$PAWNU" realpath -e no-such-path-xyz 2>/dev/null; check_rc "realpath -e missing" 1 $?
printf 'link target\n' > target.txt
"$PAWNU" ln -s target.txt slink.txt; check_rc "ln -s" 0 $?
check "readlink" "target.txt" "$("$PAWNU" readlink slink.txt)"
check "readlink -f" "$TMP/target.txt" "$("$PAWNU" readlink -f slink.txt)"
"$PAWNU" ln target.txt hlink.txt
check "ln hard" "link target" "$("$PAWNU" cat hlink.txt)"
"$PAWNU" ln target.txt hlink.txt 2>/dev/null; check_rc "ln existing fails" 1 $?
"$PAWNU" ln -sf target.txt slink.txt; check_rc "ln -sf replaces" 0 $?

# chmod / chown / stat / file
printf 'mode me\n' > mode.txt
"$PAWNU" chmod 640 mode.txt
check "chmod octal" "640" "$("$PAWNU" stat -c %a mode.txt)"
"$PAWNU" chmod u+x,g-w mode.txt
check "chmod symbolic" "740" "$("$PAWNU" stat -c %a mode.txt)"
"$PAWNU" chmod a=r mode.txt
check "chmod symbolic =" "444" "$("$PAWNU" stat -c %a mode.txt)"
"$PAWNU" chmod 644 mode.txt
"$PAWNU" chmod bogus-mode mode.txt 2>/dev/null; check_rc "chmod bad mode" 2 $?
"$PAWNU" chown "$("$PAWNU" id -un)" mode.txt; check_rc "chown self" 0 $?
"$PAWNU" chown no-such-user-xyz mode.txt 2>/dev/null; check_rc "chown bad user" 2 $?
check "stat -c" "mode.txt 8 regular file" "$("$PAWNU" stat -c '%n %s %F' mode.txt)"
check "stat default has Size" "1" "$("$PAWNU" stat mode.txt | grep -c 'Size:')"
"$PAWNU" stat missing-xyz 2>/dev/null; check_rc "stat missing" 1 $?
check "file text" "mode.txt: ASCII text" "$("$PAWNU" file mode.txt)"
check "file -i" "mode.txt: text/plain" "$("$PAWNU" file -i mode.txt)"
check "file dir" "a: directory" "$("$PAWNU" file a)"
check "file symlink" "slink.txt: symbolic link to target.txt" "$("$PAWNU" file slink.txt)"
printf '\211PNG\r\n\032\n' > img.png
check "file png" "img.png: PNG image data" "$("$PAWNU" file img.png)"

# du / df / free
check "du -s path" "a" "$("$PAWNU" du -s a | cut -f2)"
"$PAWNU" du -sh . >/dev/null; check_rc "du -sh" 0 $?
"$PAWNU" du -c a >/dev/null; check_rc "du -c" 0 $?
check "df header" "Filesystem" "$("$PAWNU" df . | head -n 1 | cut -d' ' -f1)"
"$PAWNU" df -h . >/dev/null; check_rc "df -h" 0 $?
check "free has Mem" "1" "$("$PAWNU" free | grep -c '^Mem:')"
check "free -h has Swap" "1" "$("$PAWNU" free -h | grep -c '^Swap:')"

# uname / hostname / whoami / id / arch / nproc / uptime / groups / users / logname
check "uname default is -s" "$("$PAWNU" uname -s)" "$("$PAWNU" uname)"
check "arch is uname -m" "$("$PAWNU" uname -m)" "$("$PAWNU" arch)"
"$PAWNU" uname -a >/dev/null; check_rc "uname -a" 0 $?
"$PAWNU" test -n "$("$PAWNU" hostname)"; check_rc "hostname nonempty" 0 $?
"$PAWNU" test -n "$("$PAWNU" hostname -s)"; check_rc "hostname -s nonempty" 0 $?
check "whoami is id -un" "$("$PAWNU" id -un)" "$("$PAWNU" whoami)"
"$PAWNU" test "$("$PAWNU" id -u)" -ge 0; check_rc "id -u numeric" 0 $?
check "id default has uid=" "1" "$("$PAWNU" id | grep -c 'uid=')"
"$PAWNU" id no-such-user-xyz 2>/dev/null; check_rc "id bad user" 1 $?
"$PAWNU" test "$("$PAWNU" nproc)" -ge 1; check_rc "nproc at least 1" 0 $?
check "uptime load" "1" "$("$PAWNU" uptime | grep -c 'load average')"
check "uptime -p" "up" "$("$PAWNU" uptime -p | cut -d' ' -f1)"
"$PAWNU" test -n "$("$PAWNU" groups)"; check_rc "groups nonempty" 0 $?
"$PAWNU" users >/dev/null; check_rc "users runs" 0 $?
check "logname env" "paw" "$(LOGNAME=paw "$PAWNU" logname)"

# env / printenv / date / sleep / seq / yes / true / false
check "env set and run" "bar" "$("$PAWNU" env FOO=bar "$PAWNU" printenv FOO)"
check "env -i empty" "" "$("$PAWNU" env -i "$PAWNU" printenv)"
"$PAWNU" env -u HOME "$PAWNU" printenv HOME >/dev/null; check_rc "env -u" 1 $?
"$PAWNU" env no-such-command-xyz 2>/dev/null; check_rc "env missing command" 127 $?
check "printenv set" "paw" "$(PAWTEST=paw "$PAWNU" printenv PAWTEST)"
"$PAWNU" printenv NO_SUCH_VAR_XYZ >/dev/null; check_rc "printenv missing" 1 $?
check "date epoch utc" "1970-01-01 00:00" "$("$PAWNU" date -u -d @0 '+%Y-%m-%d %H:%M')"
check "date -d day" "2026-12-27" "$("$PAWNU" date -d 2026-12-27 +%F)"
"$PAWNU" date >/dev/null; check_rc "date default" 0 $?
"$PAWNU" sleep 0; check_rc "sleep 0" 0 $?
"$PAWNU" sleep bogus 2>/dev/null; check_rc "sleep invalid" 2 $?
check "seq" "1
2
3" "$("$PAWNU" seq 3)"
check "seq -w" "08
09
10" "$("$PAWNU" seq -w 8 10)"
check "seq float" "0.0
0.5
1.0" "$("$PAWNU" seq 0 0.5 1)"
check "seq -s" "1,2,3" "$("$PAWNU" seq -s, 3)"
check "seq down" "3
2
1" "$("$PAWNU" seq 3 -1 1)"
check "yes" "paw
paw" "$("$PAWNU" yes paw | head -n 2)"
"$PAWNU" true; check_rc "true" 0 $?
"$PAWNU" false; check_rc "false" 1 $?

# test and [
"$PAWNU" test -f mode.txt; check_rc "test -f" 0 $?
"$PAWNU" test -d a; check_rc "test -d" 0 $?
"$PAWNU" test ! -e missing-xyz; check_rc "test !" 0 $?
"$PAWNU" test abc = abc -a 3 -gt 2; check_rc "test -a" 0 $?
"$PAWNU" test abc = xyz -o 3 -gt 2; check_rc "test -o" 0 $?
"$PAWNU" test -z ""; check_rc "test -z" 0 $?
"$PAWNU" test -n x; check_rc "test -n" 0 $?
"$PAWNU" '[' 5 -eq 5 ']'; check_rc "[ ]" 0 $?
"$PAWNU" '[' 5 -eq 5 2>/dev/null; check_rc "[ missing bracket" 2 $?
"$PAWNU" test; check_rc "test empty" 1 $?

# printf / tee / xargs
check "printf formats" "hi-007-3.14-ff" "$("$PAWNU" printf '%s-%03d-%.2f-%x\n' hi 7 3.14159 255)"
check "printf reuse" "one
two" "$("$PAWNU" printf '%s\n' one two)"
check "printf escapes" "a	b" "$("$PAWNU" printf 'a\tb\n')"
check "printf %b" "x
y" "$("$PAWNU" printf '%b' 'x\ny\n')"
check "printf char number" "65" "$("$PAWNU" printf '%d\n' "'A")"
check "tee" "tee-data" "$(printf 'tee-data\n' | "$PAWNU" tee tee.txt)"
check "tee file" "tee-data" "$("$PAWNU" cat tee.txt)"
printf 'more\n' | "$PAWNU" tee -a tee.txt >/dev/null
check "tee -a" "tee-data
more" "$("$PAWNU" cat tee.txt)"
check "xargs -n1" "item: a
item: b" "$(printf 'a b\n' | "$PAWNU" xargs -n 1 echo item:)"
check "xargs -I" "[x]
[y]" "$(printf 'x\ny\n' | "$PAWNU" xargs -I{} echo '[{}]')"
check "xargs -0" "a b" "$(printf 'a\0b\0' | "$PAWNU" xargs -0 echo)"
check "xargs default echo" "a b c" "$(printf 'a b\nc\n' | "$PAWNU" xargs)"
check "xargs quotes" "a b c" "$(printf "'a b' c\n" | "$PAWNU" xargs echo)"
printf '' | "$PAWNU" xargs -r echo nope; check_rc "xargs -r empty" 0 $?

# diff / cmp / comm / join / paste
printf 'a\nb\nc\n' > d1.txt
printf 'a\nB\nc\nd\n' > d2.txt
check "diff normal" "2c2
< b
---
> B
3a4
> d" "$("$PAWNU" diff d1.txt d2.txt)"
"$PAWNU" diff d1.txt d2.txt >/dev/null; check_rc "diff differ rc" 1 $?
"$PAWNU" diff d1.txt d1.txt >/dev/null; check_rc "diff same rc" 0 $?
check "diff -u header" "--- d1.txt" "$("$PAWNU" diff -u d1.txt d2.txt | head -n 1)"
check "diff -q" "Files d1.txt and d2.txt differ" "$("$PAWNU" diff -q d1.txt d2.txt)"
check "diff -i same" "" "$("$PAWNU" diff -i d1.txt d1.txt)"
mkdir -p dtree1 dtree2
printf 'x\n' > dtree1/f.txt
printf 'y\n' > dtree2/f.txt
check "diff -rq" "Files dtree1/f.txt and dtree2/f.txt differ" "$("$PAWNU" diff -rq dtree1 dtree2)"
check "cmp message" "d1.txt d2.txt differ: byte 3, line 2" "$("$PAWNU" cmp d1.txt d2.txt)"
"$PAWNU" cmp -s d1.txt d1.txt; check_rc "cmp -s same" 0 $?
check "cmp -l" "3 142 102" "$("$PAWNU" cmp -l d1.txt d2.txt | head -n 1)"
printf 'a\nb\nc\n' > c1.txt
printf 'b\nc\nd\n' > c2.txt
check "comm -12" "b
c" "$("$PAWNU" comm -12 c1.txt c2.txt)"
check "comm -23" "a" "$("$PAWNU" comm -23 c1.txt c2.txt)"
printf '1 a\n2 b\n' > j1.txt
printf '1 x\n3 y\n' > j2.txt
check "join" "1 a x" "$("$PAWNU" join j1.txt j2.txt)"
check "join -a1" "1 a x
2 b" "$("$PAWNU" join -a1 j1.txt j2.txt)"
printf '1:a\n2:b\n' > j3.txt
printf '1:x\n' > j4.txt
check "join -t" "1:a:x" "$("$PAWNU" join -t: j3.txt j4.txt)"
printf '1\n2\n' > p1.txt
printf 'a\nb\nc\n' > p2.txt
check "paste" "1	a
2	b
	c" "$("$PAWNU" paste p1.txt p2.txt)"
check "paste -s -d" "1,2" "$("$PAWNU" paste -s -d, p1.txt)"

# expand / unexpand / fold / fmt / nl / od / hexdump
check "expand" "a   b" "$(printf 'a\tb\n' | "$PAWNU" expand -t 4)"
check "unexpand" "	x" "$(printf '        x\n' | "$PAWNU" unexpand)"
check "fold" "abcd
efgh
ij" "$(printf 'abcdefghij\n' | "$PAWNU" fold -w 4)"
check "fold -s" "one two 
three" "$(printf 'one two three\n' | "$PAWNU" fold -w 8 -s)"
check "fmt" "one two
three four
five" "$(printf 'one two three four five\n' | "$PAWNU" fmt -w 10)"
check "nl" "     1	a
      	
     2	b" "$(printf 'a\n\nb\n' | "$PAWNU" nl)"
check "nl -ba -nrz" "000001	a" "$(printf 'a\n' | "$PAWNU" nl -ba -nrz -w 6)"
check "od hex" " 41 42" "$(printf 'AB' | "$PAWNU" od -An -t x1)"
check "od -c" "0000000   A   B" "$(printf 'AB' | "$PAWNU" od -c | head -n 1 | cut -c1-15)"
check "hexdump -C" "00000000  41 42" "$(printf 'AB' | "$PAWNU" hexdump -C | head -n 1 | cut -c1-15)"
check "hexdump ascii" "|AB|" "$(printf 'AB' | "$PAWNU" hexdump -C | head -n 1 | grep -o '|AB|')"

# md5sum / sha256sum / base64
printf 'abc' > abc.txt
check "md5sum known" "900150983cd24fb0d6963f7d28e17f72  abc.txt" "$("$PAWNU" md5sum abc.txt)"
check "sha256sum known" "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  abc.txt" "$("$PAWNU" sha256sum abc.txt)"
"$PAWNU" md5sum abc.txt > sums.txt
check "md5sum -c" "abc.txt: OK" "$("$PAWNU" md5sum -c sums.txt)"
printf 'hello' > hello.txt
check "base64" "aGVsbG8=" "$("$PAWNU" base64 hello.txt)"
check "base64 -d" "hello" "$(printf 'aGVsbG8=' | "$PAWNU" base64 -d)"
check "base64 wrap off" "aGVsbG8=" "$(printf 'hello' | "$PAWNU" base64 -w 0)"
printf 'not!base64' | "$PAWNU" base64 -d >/dev/null 2>&1; check_rc "base64 -d invalid" 1 $?

# tar / gzip / gunzip
mkdir -p tree/sub
printf 'one\n' > tree/a.txt
printf 'two\n' > tree/sub/b.txt
"$PAWNU" tar -cf out.tar tree; check_rc "tar -cf" 0 $?
check "tar -tf" "tree/
tree/a.txt
tree/sub/
tree/sub/b.txt" "$("$PAWNU" tar -tf out.tar)"
mkdir ext
"$PAWNU" tar -xf out.tar -C ext; check_rc "tar -xf" 0 $?
check "tar extract content" "two" "$("$PAWNU" cat ext/tree/sub/b.txt)"
"$PAWNU" tar -czf out.tgz tree; check_rc "tar -czf" 0 $?
mkdir ext2
"$PAWNU" tar -xzf out.tgz -C ext2; check_rc "tar -xzf" 0 $?
check "tar gz extract" "one" "$("$PAWNU" cat ext2/tree/a.txt)"
check "file tar" "out.tar: POSIX tar archive" "$("$PAWNU" file out.tar)"
printf 'gzip me\n' > g.txt
"$PAWNU" gzip g.txt; check_rc "gzip" 0 $?
"$PAWNU" test -f g.txt.gz; check_rc "gzip made .gz" 0 $?
"$PAWNU" gzip -t g.txt.gz; check_rc "gzip -t" 0 $?
check "gzip -dc" "gzip me" "$("$PAWNU" gzip -dc g.txt.gz)"
"$PAWNU" gunzip g.txt.gz; check_rc "gunzip" 0 $?
check "gunzip content" "gzip me" "$("$PAWNU" cat g.txt)"
check "gzip stdin" "stdin gz" "$(printf 'stdin gz' | "$PAWNU" gzip | "$PAWNU" gzip -d)"

# ps / kill / jobs / nice / nohup / timeout / watch
check "ps header" "PID" "$("$PAWNU" ps -e | head -n 1 | grep -o PID)"
"$PAWNU" ps -ef >/dev/null; check_rc "ps -ef" 0 $?
"$PAWNU" ps -p $$ >/dev/null; check_rc "ps -p self shell" 0 $?
check "kill -l 9" "KILL" "$("$PAWNU" kill -l 9)"
check "kill -l has TERM" "1" "$("$PAWNU" kill -l | grep -c SIGTERM)"
"$PAWNU" sleep 30 &
sleep_pid=$!
"$PAWNU" kill "$sleep_pid"; check_rc "kill sleep" 0 $?
wait "$sleep_pid" 2>/dev/null; check_rc "killed by TERM" 143 $?
check "jobs empty standalone" "" "$("$PAWNU" jobs)"
"$PAWNU" test "$("$PAWNU" nice)" -ge -20; check_rc "nice prints level" 0 $?
check "nice run" "nice-ok" "$("$PAWNU" nice -n 5 "$PAWNU" echo nice-ok)"
check "nohup run" "nohup-ok" "$("$PAWNU" nohup "$PAWNU" echo nohup-ok)"
"$PAWNU" timeout 0.2 "$PAWNU" sleep 5; check_rc "timeout kills" 124 $?
check "timeout fast" "fast" "$("$PAWNU" timeout 5 "$PAWNU" echo fast)"
"$PAWNU" test "$("$PAWNU" timeout 1 "$PAWNU" watch -n 0.2 -t "$PAWNU" echo watched | grep -c watched)" -ge 2
check_rc "watch repeats" 0 $?

# clear / reset / tput / stty / tty
check "clear escapes" "$(printf '\033[H\033[2J\033[3J')" "$("$PAWNU" clear)"
check "reset escapes" "$(printf '\033c')" "$("$PAWNU" reset)"
check "tput cols pipe" "80" "$("$PAWNU" tput cols)"
check "tput bold" "$(printf '\033[1m')" "$("$PAWNU" tput bold)"
check "tput cup" "$(printf '\033[3;5H')" "$("$PAWNU" tput cup 2 4)"
"$PAWNU" tput no-such-cap-xyz 2>/dev/null; check_rc "tput unknown cap" 1 $?
printf 'x\n' | "$PAWNU" tty >/dev/null; check_rc "tty pipe" 1 $?
printf 'x\n' | "$PAWNU" stty -a >/dev/null 2>&1; check_rc "stty pipe" 1 $?

# every new tool answers --help and --version, and works via symlink
for t in basename dirname realpath readlink ln chmod chown stat file du df free uname hostname whoami id env printenv date sleep seq yes true false test printf tee xargs diff cmp comm join paste expand unexpand fold fmt nl od hexdump md5sum sha256sum base64 tar gzip gunzip ps kill jobs nice nohup timeout watch clear reset tput stty tty groups users logname arch nproc uptime; do
    "$PAWNU" "$t" --help >/dev/null 2>&1 || check "help $t" "0" "$?"
    "$PAWNU" "$t" --version >/dev/null 2>&1 || check "version $t" "0" "$?"
    ln -sf "$PAWNU" "bin/$t"
done
ln -sf "$PAWNU" "bin/["
check "symlink basename" "b" "$(./bin/basename /a/b)"
check "symlink [" "0" "$(./bin/'[' 1 -eq 1 ']'; echo $?)"
check "symlink seq" "1
2" "$(./bin/seq 2)"


printf 'pawnu tests: %d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
