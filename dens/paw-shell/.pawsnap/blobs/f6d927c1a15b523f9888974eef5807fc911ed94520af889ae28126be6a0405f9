#!/bin/sh
# Paw Shell tests - developed by Antler & Paw Labs.
# The harness is plain sh only to drive the binary; the shell
# under test is ./paw, fully original.
set -u
cd "$(dirname "$0")/.."
PAW=./paw
export PAW_HISTORY=/tmp/paw-test-history
rm -f "$PAW_HISTORY"
pass=0; fail=0
check() {
  name="$1"; expected="$2"; got="$3"
  if [ "$expected" = "$got" ]; then pass=$((pass+1)); echo "ok - $name";
  else fail=$((fail+1)); echo "FAIL - $name: expected [$expected] got [$got]"; fi
}

check "echo builtin" "hello paw" "$($PAW -c 'echo hello paw')"
check "quoting and variables" "hi puppy" "$($PAW -c 'NAME=puppy; echo "hi $NAME"')"
check "single quotes do not expand" 'hi $NAME' "$($PAW -c "NAME=puppy; echo 'hi \$NAME'")"
check "pipe" "one two" "$($PAW -c 'echo one two | cat')"
check "exit code in dollar-question" "1" "$($PAW -c 'false; echo $?')"
check "and-or" "yes" "$($PAW -c 'true && echo yes || echo no')"
check "or branch" "no" "$($PAW -c 'false && echo yes || echo no')"
check "command substitution" "woof" "$($PAW -c 'echo $(echo woof)')"
check "alias" "aliased" "$($PAW -c 'alias hi="echo aliased"; hi')"
check "export" "exported" "$($PAW -c 'export X=exported; echo $X')"
check "glob" "src/paw.c" "$($PAW -c 'echo src/paw.c' )"
check "glob expands" "examples/hello.pawsh" "$($PAW -c 'echo examples/*.pawsh')"
check "script file" "hello puppy from paw shell" "$($PAW examples/hello.pawsh | head -1)"
check "version" "paw shell 0.1.0 - developed by Antler & Paw Labs" "$($PAW --version)"

tmp=$(mktemp -d)
$PAW -c "echo redirected > $tmp/out.txt; echo appended >> $tmp/out.txt"
check "redirect and append" "redirected
appended" "$(cat "$tmp/out.txt")"
check "input redirect" "redirected" "$($PAW -c "cat < $tmp/out.txt" | head -1)"
$PAW -c "echo bgjob > $tmp/bg.txt & wait"
check "background and wait" "bgjob" "$(cat "$tmp/bg.txt")"
check "jobs builtin runs" "0" "$($PAW -c 'jobs >/dev/null; echo $?')"
check "cd and pwd" "$tmp" "$($PAW -c "cd $tmp; pwd")"
check "unknown command code" "127" "$($PAW -c 'definitely-not-a-command-xyz 2>/dev/null; echo $?')"

# PawLang REPL: expressions, let, fn, multiline, errors, :help :quit
repl_out=$(printf 'let x: int = 40;\nx + 2\nfn f(n: int) -> int {\n return n * 2;\n}\nf(21)\nprint("hi " + "paw")\nif (x > 10) { print("big"); } else { print("small"); }\nlet i: int = 0;\nwhile (i < 3) { i = i + 1; }\ni\n:vars\n:help\n:quit\n' | $PAW -c 'pawlang repl')
echo "$repl_out" | grep -qx '42' && check "pawlang repl expression" ok ok || check "pawlang repl expression" ok "$repl_out"
echo "$repl_out" | grep -qx 'fn defined' && check "pawlang repl fn multiline" ok ok || check "pawlang repl fn multiline" ok "$repl_out"
echo "$repl_out" | grep -qx 'hi paw' && check "pawlang repl print string concat" ok ok || check "pawlang repl print string concat" ok "$repl_out"
echo "$repl_out" | grep -qx 'big' && check "pawlang repl if" ok ok || check "pawlang repl if" ok "$repl_out"
echo "$repl_out" | grep -qx '3' && check "pawlang repl while" ok ok || check "pawlang repl while" ok "$repl_out"
check "pawlang eval once" "42" "$($PAW -c 'pawlang eval "6 * 7"')"
err_out=$(printf 'nope + 1\n:quit\n' | $PAW -c 'pawlang repl' 2>&1)
echo "$err_out" | grep -q "pawlang error" && check "pawlang repl error reported" ok ok || check "pawlang repl error reported" ok "$err_out"

check "pawnu catalog fallback" "grep" "$($PAW -c 'pawnu' | grep -o grep | head -1)"
check "help lists pawnu tools" "awk" "$($PAW -c 'help' | grep -o awk | head -1)"
check "type pawnu builtin" "pawnu is a paw shell builtin" "$($PAW -c 'type pawnu')"

rm -rf "$tmp"
echo "passed $pass, failed $fail"
[ "$fail" -eq 0 ]
