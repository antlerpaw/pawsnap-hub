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
check "pawnu --list count" "20" "$("$PAWNU" --list | wc -l | tr -d ' ')"
"$PAWNU" nosuchtool 2>/dev/null; check_rc "unknown tool" 2 $?
check "tool --version" "cat (PawNU) 0.2.0" "$("$PAWNU" cat --version)"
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


printf 'pawnu tests: %d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
