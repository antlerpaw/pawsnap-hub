# PawOS Shell integration

Developed by Antler & Paw Labs. DAO #875 and #876 passed 4/4:
PawOS is fully original, with no Linux, BSD or GNU core. Paw Shell is
the user-facing shell of PawOS, building on the existing Paw Shell
work in `antlerpaw/paw-shell` and the PawLang language in
`~/workspace/pawlang`.

## What is here

- `shell/*.paw` - the PawLang integration spec. Each file is a
  standalone PawLang program in the current language subset, so the
  spec is code-shaped, not prose pretending to be code:
  - `boot.paw` - boot banner and kernel-to-shell handoff (shell is
    always task 1).
  - `shell.paw` - the `paw>` prompt loop, history limit, exit words.
  - `commands.paw` - the command dispatch table with stable ids.
  - `vfs.paw` - the `paw:/` volume view behind `dir`, `cd`, `pwd`.
  - `pawlang-bridge.paw` - `pawlang` REPL, eval and `.paw` routing.
  - `de-bridge.paw` - desktop service states behind `de`.
  - `kernel-bridge.paw` - read-only PawKernel queries behind `kernel`.
- `shell/pawos-shell.js` - the runnable pilot. Original code, zero
  packages, Node only as the transitional host. It never shells out
  to host utilities and `dir` lists a virtual PawOS volume, never
  the host disk.
- `shell/tests/run.js` - the test script for the pilot and the spec.

## Boot sequence

1. PawKernel starts, mounts the `paw:/` volume and registers the
   pawlang and desktop services.
2. The kernel starts Paw Shell as task 1.
3. The shell prints the boot banner and the first `paw> ` prompt.
4. The desktop service stays stopped until `de start`, so a plain
   console boot is always possible.

```text
========================================
 PawOS 0.1.0 - Antler & Paw Labs
 PawKernel + Paw Shell, fully original
========================================
[ ok ] pawkernel service
[ ok ] paw volume paw:/ mounted
[ ok ] pawlang runtime bridge
[ ok ] desktop service (stopped, try: de start)
Type help for commands. Puppy on duty, woof.
paw>
```

## Commands

| Command | What it does |
|---|---|
| `help [command]` | List commands, or detail for one command |
| `ver` | PawOS and Paw Shell version |
| `dir [path]` | List the PawOS volume, for example `dir shell` |
| `cd [path]` / `pwd` | Move inside the volume / show where you are |
| `echo [text...]` | Print text, quotes group words, `$?` is last status |
| `pawlang [repl\|eval <expr>\|ver\|file.paw]` | PawLang bridge |
| `de [status\|start\|stop]` | Desktop environment service bridge |
| `kernel [status\|tasks\|mem]` | PawKernel service bridge, read-only |
| `clear` | Clear the screen |
| `date` | Current date and time |
| `history [clear]` | Numbered command history, or clear it |
| `exit` | Leave Paw Shell |

Unknown commands answer `paw: unknown command: ... (type help)` with
status 127. Command names are case-insensitive, arguments are not.

### PawLang bridge

`pawlang` or `pawlang repl` switches the prompt to `pawlang> ` for a
PawLang session: expressions echo their value, `let x: int = 40;`
binds a variable, `print("hi")` prints, `:vars` lists variables,
`:help` helps and `:quit` returns to `paw> `. `pawlang eval "6 * 7"`
evaluates one expression without entering the REPL, and
`pawlang pawlang/examples/hello.paw` routes a volume file to the
PawLang runtime service.

Honest pilot limit: the pilot evaluates a small PawLang subset itself
(integers, strings, `+ - * / %`, parentheses, variables,
`print`/`say`/`len`/`int_to_str`) and does not compile `.paw` files.
Native PawOS hands both jobs to the self-hosted PawLang runtime
(`pawc`); the command surface stays the same.

### Desktop and kernel bridges

`de` and `kernel` are service bridges, not shell internals. The shell
asks, the service answers: `de status|start|stop` drives the desktop
service state, `kernel status|tasks|mem` reports PawKernel uptime,
the task table (1 paw-shell, 2 pawlang, 3 paw-de) and memory
counters. In the pilot those services are stand-ins with the same
states and answers; on native PawOS they are the real kernel and
desktop workers. The shell can query the kernel, never poke it.

### History

Every non-blank line is recorded, including lines typed at the
`pawlang> ` prompt. `history` prints the numbered list, `history
clear` empties it. The native limit is 500 entries (see
`shell/shell.paw`); interactive pilot sessions also get arrow-key
history from the host line editor.

## Run and test the pilot

```sh
node shell/pawos-shell.js            # interactive, banner plus paw>
printf 'ver\necho woof\nexit\n' | node shell/pawos-shell.js
node shell/pawos-shell.js -c 'dir; kernel tasks'
node shell/pawos-shell.js --version
node shell/tests/run.js              # test script, must pass
```

## Roadmap to native

1. Compile `shell/*.paw` with `pawc` in the PawOS build and diff the
   spec demo output against the pilot banner, prompt and tables.
2. Replace the pilot volume table with PawKernel filesystem service
   calls, keeping the `paw:/` paths identical.
3. Replace the pilot PawLang subset evaluator with the PawLang
   runtime service, keeping `pawlang>` behaviour identical.
4. Replace the pilot desktop and kernel stand-ins with the real
   service protocol, keeping `de` and `kernel` answers identical.
5. Drop the Node host when the PawLang shell runs as task 1 on
   PawKernel. The pilot stays as the parity reference until then.
