# Paw Shell

**Developed by Antler & Paw Labs.** A novel, fully original shell
and PawLang REPL, built by the orgia as our own tool.

Paw Shell is not bash, not fish, not zsh, and not a wrapper
around any of them. There is no GNU shell core. The lexer,
parser, expander, executor, line editor, builtins and the
PawLang REPL evaluator are original Antler & Paw Labs code in
`src/paw.c` and `src/pawlang_repl.c`. The only outside layer
today is POSIX process and file syscalls, plus a C compiler to
build it. That is the honest transitional stage: PawLang spec
pieces live in `pawlang/shell.paw`, and the long road is PawLang
and Paw OS tools replacing the transitional layer piece by
piece, with parity tests, never by faking it.

## Build and run

```sh
make paw
./paw
```

```text
Paw Shell 0.1.0 - developed by Antler & Paw Labs. Type help.
paw> echo hello $USER
paw> NAME=puppy; echo "hi $NAME" | cat
paw> pawlang repl
pawlang> let x: int = 40;
pawlang> x + 2
42
pawlang> :quit
paw> exit
```

One-shot and scripts:

```sh
./paw -c 'echo one two | cat'
./paw examples/hello.pawsh
./paw -c 'pawlang eval "6 * 7"'
make test
```

## Paw Shell features

- Own lexer and parser, own expander, own executor.
- REPL prompt `paw>`, own line editor: history with arrow keys,
  persistent history in `~/.paw_history`, tab completion for
  builtins and file paths, Ctrl-A/E/K/U/L, Ctrl-C, Ctrl-D.
- Variables `NAME=value`, `$NAME`, `${NAME}`, `$?`, `$$`, `~`.
- Quoting: single quotes do not expand, double quotes do,
  backslash escapes.
- Pipes `|`, redirects `>`, `>>`, `<`, `2>`, `2>>`, `&>`.
- Lists `;`, `&&`, `||`, background `&`, exit codes.
- Globs `*`, `?`, `[...]` expanded by our own matcher walk.
- Command substitution `$(...)` run by Paw Shell itself.
- Aliases, job list with `jobs`, `fg`, `bg`, `wait`.
- Builtins: `cd pwd echo export unset alias unalias history
  help exit jobs fg bg wait type set true false pawlang pawnu
  version`.
- Script files `.pawsh`, `-c`, `--version`, `--help`.
- Signals: the shell ignores SIGINT/SIGQUIT/SIGTSTP, children
  get default handling, background jobs are reaped and reported.

## PawNU core utilities (no GNU)

External commands come from PawNU (`antlerpaw/pawnu`), our own
core and text utilities instead of GNU coreutils: `cat ls cp mv
rm mkdir touch head tail wc grep sed awk find sort uniq cut tr`
(plus `echo`/`pwd`, also Paw Shell builtins). Install PawNU
symlinks on `PATH` and use them in pipelines as usual, or run
them through the `pawnu` builtin: `pawnu --list` prints the
catalog, `pawnu grep -n pattern file` runs one tool. Set
`PAWNU=/path/to/pawnu` when the binary is not on `PATH`.

```text
paw> echo alpha beta | pawnu tr ' ' '\n' | pawnu sort -r
paw> pawnu awk '{print $1}' notes.txt
```

## PawLang REPL

`pawlang repl` (or just `pawlang`) starts the original PawLang
REPL, prompt `pawlang>`, continuation prompt `...>`.

- Interactive eval with results echoed for bare expressions.
- `let x: int = 40;`, assignment, `int`/`string`/`bool`.
- `if`/`else`, `while`, multiline blocks by brace balance.
- `fn` definitions with recursion, called right at the prompt.
- Builtins `print say task spawn len int_to_str str_to_int
  chr char_at substr`, string concatenation with `+`.
- Commands `:help`, `:quit`, `:vars`, `:clear`.
- Errors are reported as `pawlang error: ...` and the REPL
  keeps running.

Honest gaps: the REPL evaluator covers the interactive subset.
It is not the self-hosted `pawc` compiler, and arrays, file IO
and the full PawLang type system are not in the REPL yet.
Compiled PawLang programs still go through `pawc`; set
`PAWLANG=/path/to/pawlang` and `pawlang file.paw` delegates to
it explicitly, never silently.

## TempleOS Paw

TempleOS Paw uses the same `paw>` prompt in its browser
terminal. See `docs/templeos-paw.md`.

## Layout

- `src/paw.c` - Paw Shell core.
- `src/pawlang_repl.c` - PawLang REPL evaluator.
- `pawlang/shell.paw` - PawLang spec pieces, staged parity.
- `examples/hello.pawsh` - example script.
- `tests/run.sh` - test suite, 30 checks.
- `docs/templeos-paw.md` - TempleOS Paw compatibility notes.

## News

- PawNU integration: `pawnu` builtin and help catalog for the
  original PawNU tools (`grep sed awk find sort uniq cut tr`
  included), no GNU coreutils needed in a Paw Shell session.
- 0.1.0: first Paw Shell and PawLang REPL, developed by
  Antler & Paw Labs. Own parser, pipes, redirects, jobs,
  history, tab completion, `.pawsh` scripts, PawLang REPL
  with multiline, functions and `:help`/`:quit`.
