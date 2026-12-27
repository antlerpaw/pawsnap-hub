# PawNU

**Developed by Antler & Paw Labs.** Original core utilities for
Paw Shell and Paw OS, written from scratch in C11 on POSIX
syscalls. PawNU is not GNU coreutils and contains no GNU code;
only the familiar command names and POSIX-ish option conventions
are shared, so scripts and muscle memory keep working.

Paw Shell (`antlerpaw/paw-shell`) already ships `pwd` and `echo`
as builtins, plus `cd export unset alias unalias history help
exit jobs fg bg wait type set true false pawlang version`.
Everything else a shell session needs lives here as standalone
tools, so they also work outside Paw Shell: 85 tools in one
multicall binary as of 0.3.0, from `cat` and `ls` to `tar`,
`diff`, `ps` and `watch`. The long road is a PawLang rewrite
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

| `basename` / `dirname` | `-a`, `-s SUFFIX`, `-z`, trailing slashes, `/` |
| `realpath` / `readlink` | `-e` must exist, `-m` lexical, `-f` canonicalise existing prefix, `-n` |
| `ln` | `-s -f -v -n`, many targets into a directory |
| `chmod` | octal and symbolic (`u+x`, `a=r`, `g-w`, `X`, `s`, `t`, copy-perms), `-R -v -c` |
| `chown` | `OWNER[:GROUP]`, `:GROUP`, numeric ids, `-R -v -h` |
| `stat` | default report, `-t` terse, `-c FORMAT` with `%n %s %F %a %A %u %U %g %G %h %i %x %y %z` and friends |
| `file` | `-b -i`, magic sniffing: ELF, PNG, JPEG, GIF, PDF, zip, gzip, xz, bzip2, tar, shebang, text vs data |
| `du` | `-s -h -a -c -b -k -m`, `--max-depth`, hardlink dedupe |
| `df` | `-h -k -m`, path operands or all mounted filesystems from `/proc/mounts` |
| `free` | `-h -k -m -g -b`, from `/proc/meminfo` |
| `uname` / `arch` | `-a -s -n -r -v -m -p -i -o` |
| `hostname` | print, `-s` short, `-f` fqdn, `-i` addresses, set with an operand |
| `whoami` / `logname` / `groups` / `users` | effective user, login name, group list, utmp users |
| `id` | `-u -g -G -n -r`, optional user operand |
| `env` / `printenv` | `-i`, `-u NAME`, `NAME=VALUE`, run a command, exit 127/126 |
| `date` | `+FORMAT`, `-u`, `-d @EPOCH` and `-d 'YYYY-MM-DD HH:MM:SS'`, `-r FILE`, `-I`, `-R` |
| `sleep` | fractional, `s m h d` suffixes, several operands summed |
| `seq` | first/incr/last, floats, `-w` zero pad, `-s SEP`, `-f FORMAT` |
| `yes` / `true` / `false` | the classics |
| `test` / `[` | file, string and integer tests, `!`, `-a`, `-o`, parentheses, `-nt -ot -ef` |
| `printf` | format reuse, `%d %i %u %x %o %c %s %f %e %g`, width/precision/`*`, `%b`, escapes |
| `tee` | `-a` append, `-i` ignore SIGINT, many files |
| `xargs` | quoting, `-0`, `-d`, `-n`, `-I REPL`, `-r`, `-t`, `-E`, exit 123 on failures |
| `diff` | normal and `-u` unified with hunks, `-q`, `-r` directories, `-i`, `-w`, `-L` labels, binary notice |
| `cmp` | byte/line report, `-l` list, `-s` silent, `-n` limit, skips |
| `comm` | `-1 -2 -3` column suppression |
| `join` | `-t CHAR`, `-1/-2 FIELD`, `-a 1|2` unpaired, `-e` fill |
| `paste` | `-d LIST` with escapes, `-s` serial |
| `expand` / `unexpand` | `-t N`, `-i` initial only, `-a` all blanks |
| `fold` / `fmt` | `-w N`, fold `-s` at spaces, fmt paragraph reflow |
| `nl` | `-b a|t|n`, `-n ln|rn|rz`, `-w`, `-s`, `-v`, `-i` |
| `od` / `hexdump` | od `-A`, `-t x1/c/d/u/o`, `-v`, `-j`, `-N`; hexdump `-C` canonical, `-n`, `-s` |
| `md5sum` / `sha256sum` | original implementations from RFC 1321 / FIPS 180-4, `-c` check mode |
| `base64` | encode/decode, `-w COLS`, `-i` ignore garbage |
| `tar` | ustar create/list/extract, `-z` gzip, `-C`, `-v`, old-style `tar cf`, refuses unsafe paths |
| `gzip` / `gunzip` | `-d -c -k -f -t -l`, levels `-1` to `-9`, via zlib |
| `ps` | `/proc` based, `-e -a -f -u USER -p PID`, `aux`/`ef` spellings |
| `kill` | `-s SIGNAL`, `-SIGNAL`, `-l` list and status decode, process groups |
| `jobs` | standalone stub: prints nothing (see honest gaps) |
| `nice` | print level, `-n ADJ` run a command |
| `nohup` | ignore SIGHUP, `nohup.out` redirection |
| `timeout` | `-s SIGNAL`, `-k` kill-after, exit 124 on timeout |
| `watch` | `-n SECONDS`, `-t` no title, runs via `sh -c` |
| `clear` / `reset` | ANSI clear (with scrollback, `-x` keeps it), full reset plus sane termios |
| `tput` | `cols lines colors clear cup bold dim smul rev sgr0 civis cnorm home el ed bel setaf setab` |
| `stty` / `tty` | `-a` report, `sane raw cooked echo -echo icanon size rows/cols`; tty `-s` |
| `nproc` / `uptime` | online/all CPUs, `--ignore`; uptime `-p` pretty, `-s` since, load averages |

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
- `jobs` as a standalone binary cannot see the parent shell's
  job table, so it prints nothing and exits 0; the real `jobs`
  is the Paw Shell builtin. Same reason there is no standalone
  `fg`/`bg`/`wait`.
- `ps`, `free`, `uptime`, `users` and the no-operand `df` read
  Linux `/proc` and utmp; on Paw OS they need native backends.
  `ps` has no `-o` field selection yet, `free` has no `-t` total
  line, `tput` knows a fixed ANSI capability set instead of a
  terminfo database, and `stty` knows a subset of settings.
- `diff` is an LCS over whole files in memory: fine for source
  files, not for huge ones. No side-by-side `-y`, no context
  `-c` format, `-B` is accepted but not honoured.
- `tar` is ustar only: no pax extensions, sparse files, or
  names that cannot split into prefix plus 100 bytes. `gzip`
  uses zlib for the DEFLATE stream. `hexdump` has no `-e`
  format strings, `od` a subset of `-t` types, `fmt` no
  crown/goal margins, `xargs` no `-P` parallelism, `date -d`
  only the documented shapes (no "next friday"), `printf` no
  `%q`, `test` no bash `-v`/`-R`, `watch` no `-d` highlighting
  (accepted, ignored), `file` a small magic table, not the
  full magic database.
- Still missing, to write next: `base32 basenc b2sum chcon
  chgrp chroot cksum csplit dd dir dircolors expr factor
  hostid install link mkfifo mknod mktemp numfmt pathchk pinky
  pr ptx rmdir runcon sha1sum sha224sum sha384sum sha512sum
  shred shuf split stdbuf sum sync tac truncate tsort unlink
  vdir who`.
## Layout

- `src/pawnu.c` - all 85 tools, original Antler & Paw Labs code.
  Links zlib for `gzip` and `tar -z`.
- `tests/run.sh` - test suite, 269 checks, runs only the built binary.
- `Makefile` - build, test, install with tool symlinks.

## News

- 0.3.0: 65 more tools (`basename` to `uptime`, plus `gunzip`),
  85 in one multicall binary, 269 tests. Original MD5/SHA-256,
  ustar tar, LCS diff, `/proc` ps/free/uptime. `jobs` is an
  honest standalone stub; the shell builtin owns job control.
- 0.2.0: eight original text tools (`grep sed awk find sort uniq
  cut tr`) join the twelve file tools. Twenty tools in one
  multicall binary, 99 tests. `awk` and `sed` are honest
  subsets, not full POSIX implementations yet.
- 0.1.0: first PawNU. Twelve original tools (`cat ls cp mv rm
  mkdir echo pwd touch head tail wc`) in one multicall C11
  binary, symlink dispatch, 61 tests.
