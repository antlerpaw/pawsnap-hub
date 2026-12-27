# PawNU

**Developed by Antler & Paw Labs.** Original core utilities for
Paw Shell and Paw OS, written from scratch in C11 on POSIX
syscalls. PawNU is not GNU coreutils and contains no GNU code;
only the familiar command names and POSIX-ish option conventions
are shared, so scripts and muscle memory keep working.

Paw Shell (`antlerpaw/paw-shell`) already ships `pwd` and `echo`
as builtins, plus `cd export unset alias unalias history help
exit jobs fg bg wait type set true false pawlang version`.
Everything else a shell session needs - `cat ls cp mv rm mkdir
touch head tail wc grep sed awk find tr` - lives
here as standalone tools, so they
also work outside Paw Shell. The long road is a PawLang rewrite
with parity tests, piece by piece, never faked.

## Build, test, install

```sh
make pawnu
make test
make install PREFIX=$HOME/.local   # pawnu plus tool symlinks
```

One multicall binary: run `pawnu cat file`, or install the
symlinks and run plain `cat file`. `pawnu --list` prints the
tool catalog.

## Tools

| Tool | Supported |
| --- | --- |
| `cat` | files, `-` for stdin, binary safe, continues past errors |
| `ls` | `-a -l -1 -F`, sorted, one entry per line, file operands first, directory headers |
| `cp` | `-r -R -v`, many sources into a directory, symlinks copied as symlinks, mode bits preserved, refuses copying a file onto itself or a directory into itself |
| `mv` | `-v -n -f`, many sources into a directory, cross-filesystem fallback via copy plus remove, refuses moving a file onto itself |
| `rm` | `-r -R -f -v`, refuses `/`, `.` and `..` |
| `mkdir` | `-p -v` |
| `echo` | `-n -e -E` with `\n \t \r \\ \0` escapes under `-e` |
| `pwd` | `-L` (validated `$PWD`) and `-P` |
| `touch` | `-c -a -m`, creates missing files |
| `head` | `-n N`, `-n -N` (all but last N), `-c N`, `-N`, headers for many files |
| `tail` | `-n N`, `-n +N` (from line N), `-c N`, `-N`, headers for many files |
| `wc` | `-l -w -c -m` (UTF-8 code points), stdin, totals |
| `grep` | `-i -v -n -c -l -q -F -E -w -r`, `-e PATTERN`, exit 1 on no match, 2 on error |
| `sed` | `s///` with `g`/`p` flags and `&`/`\1` replacement, `d`, `p`, `q`, line/`$`/regex addresses and ranges, `-n -E -i` |
| `awk` | original subset: `BEGIN`/`END`, regex and expression patterns, `print`/`printf`, fields `$0..$NF`, `NR`, `NF`, `-F`, `-v`, variables, `+=`, `++`, `length()` |
| `find` | `-name`, `-path`, `-type f|d|l`, `-maxdepth`, `-empty`, `-print0`, sorted walk |
| `sort` | `-r -n -f -u`, files or stdin |
| `uniq` | `-c -d -u -i`, adjacent duplicates |
| `cut` | `-d DELIM -f LIST`, `-c LIST`, ranges, `-s` |
| `tr` | ranges, escapes, `[:classes:]`, `-d`, `-s` |

Every tool takes `--help` and `--version`, `--` ends option
parsing, errors go to stderr as `pawnu: TOOL: PATH: reason`,
and exit codes are 0 on success, 1 on a file error, 2 on a
usage error.

## Honest gaps

- `head` and `tail` read the whole input into memory; fine for
  everyday files, not yet for multi-gigabyte streams. `cat` and
  `wc` stream in fixed chunks.
- `awk` is a subset: no user functions, arrays, `if`/`while`
  statements or `getline` yet. `sed` has no hold space, branching
  or `a`/`c`/`i` text commands yet. `grep` has no context lines.
- No `tail -f`, no `ls` colours or column layout, no `cp -a`
  ownership/timestamp preservation, no `touch -t/-d` dates, no
  interactive `-i` prompts anywhere.
- Missing coreutils, still to write: `arch base32 base64
  basename basenc b2sum chcon chgrp chmod chown chroot cksum
  comm csplit date dd df dir dircolors dirname du env expand
  expr factor false fmt fold groups hostid id install join kill
  link ln logname md5sum mkfifo mknod mktemp nice nl nohup nproc
  numfmt od paste pathchk pinky pr printenv printf ptx readlink
  realpath rmdir runcon seq sha1sum sha224sum sha256sum sha384sum
  sha512sum shred shuf sleep split stat stdbuf stty sum sync
  tac tee test timeout true truncate tsort tty uname unexpand
  unlink uptime users vdir who whoami yes` and `[`.
  (`true` and `false` already exist as Paw Shell builtins.)

## Layout

- `src/pawnu.c` - all twenty tools, original Antler & Paw Labs code.
- `tests/run.sh` - test suite, 99 checks, runs only the built binary.
- `Makefile` - build, test, install with tool symlinks.

## News

- 0.2.0: eight original text tools (`grep sed awk find sort uniq
  cut tr`) join the twelve file tools. Twenty tools in one
  multicall binary, 99 tests. `awk` and `sed` are honest
  subsets, not full POSIX implementations yet.
- 0.1.0: first PawNU. Twelve original tools (`cat ls cp mv rm
  mkdir echo pwd touch head tail wc`) in one multicall C11
  binary, symlink dispatch, 61 tests.
