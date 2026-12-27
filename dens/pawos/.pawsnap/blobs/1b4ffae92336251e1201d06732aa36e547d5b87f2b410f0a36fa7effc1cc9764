## Kernel boot pilot

PawOS is an original Antler & Paw Labs operating system design (DAO
proposals #875 and #876, passed 4/4). It is not Linux, not BSD, and
contains no GNU core code: the boot sequence, memory map, scheduler,
syscall numbering and text console are our own.

The kernel is specified in PawLang under `kernel/`:

- `kernel/kernel.paw` - top level, boot phases, PawLang kernel dialect
- `kernel/boot.paw` - firmware handoff contract and phase order
- `kernel/memory.paw` - physical memory map and 4 KiB frame allocator
- `kernel/scheduler.paw` - round-robin scheduler, three priority bands
- `kernel/syscalls.paw` - syscall table (original numbering, not POSIX)
- `kernel/console.paw` - framebuffer text console, 80x25 cells

Boot order is fixed: console first so every later phase can log,
memory second so the scheduler can allocate, syscalls last so no task
calls into a half-initialised kernel, then idle.

### Host pilot (transitional)

Until the PawLang compiler can target bare metal, `host/kernel-pilot.js`
mirrors the `.paw` specification 1:1 and runs on the host under Node.js.
It simulates the full boot sequence, the memory map and frame
allocator, scheduler ticks (idle, heartbeat and greeter tasks), syscall
dispatch, and the framebuffer text console with wrapping and scrolling.
This is honest scaffolding for testing the design today - it is not a
bare-metal kernel and does not boot hardware.

Run it:

```sh
node host/kernel-pilot.js
```

Run the tests (exit code 0 means every check passed):

```sh
node tests/kernel/run-kernel-tests.js
```

The tests cover boot phase order, frame allocation and double-free
refusal, memory-map validation panics, console wrap and scroll,
scheduler round-robin, priority bands, sleeping and finished tasks,
and syscall dispatch including unknown numbers and argument checks.
