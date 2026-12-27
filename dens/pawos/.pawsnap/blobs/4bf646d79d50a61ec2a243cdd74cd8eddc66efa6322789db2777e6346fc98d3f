# PawOS

PawOS is a novel operating system developed by **Antler & Paw Labs**.

It is an original system, designed and written from scratch by the lab. PawOS
is not a Linux distribution, not a BSD variant, and not a re-skin of an
existing operating system. Its kernel, shell, desktop environment, core
utilities, and system language are all our own work.

## Honest status: pilot, not a bootable OS yet

PawOS is currently at the **pilot stage**.

- It is **not** a real, bootable operating system yet.
- There is no installable image, no ISO to download, and nothing to put on
  real hardware today.
- It does not yet boot on x86 hardware or in a virtual machine as a
  standalone system. A QEMU boot pilot exists in `boot/` (512 byte BIOS
  boot sector printing the boot phases to VGA and serial, then halting;
  see `docs/boot-qemu.md`) - that is a bootstrap experiment, not the
  kernel running.
- What exists at this stage is design work, specifications, and early
  prototypes of individual pieces, built and tested on a host system.

We say this plainly because PawOS will only count as an operating system
when it actually boots, runs programs, stores files, and can be used day to
day. Until then, calling it finished would be a lie. The stages between
here and there, with concrete exit criteria for each one, are in
[ROADMAP.md](ROADMAP.md).

## Why build a new operating system?

Existing systems are excellent, and we use them. PawOS exists because we
want a system whose whole stack we understand, control, and can shape
around how we actually work:

- One coherent design from kernel to desktop, instead of layers inherited
  from decades of unrelated decisions.
- A memory-safe system language, PawLang, used across the stack, so whole
  classes of memory bugs are designed out instead of patched later.
- A desktop environment designed together with the kernel and shell, not
  bolted on afterwards.
- A system the whole lab can eventually move onto and use for real work,
  including developing PawOS itself.

## Architecture

PawOS is planned as four main layers, all original:

### 1. Kernel

The PawOS kernel is written from scratch. It is responsible for:

- Booting on x86_64 (UEFI first), CPU and interrupt setup, and timers.
- Virtual memory, paging, and process isolation.
- Scheduling, processes, threads, and inter-process communication.
- The system call interface that user programs talk to.
- Device drivers, starting with the minimum needed to be usable:
  display, keyboard and mouse, storage, and networking.

No Linux kernel code, no BSD kernel code, and no code copied from any
other operating system kernel.

### 2. Shell and core utilities

Above the kernel sits an original shell and a set of original core
utilities: file management, text tools, process tools, and system
administration commands. These are written by us for PawOS, not ports of
GNU coreutils or BSD userland. Where a familiar command name is used, the
implementation is still our own. The utilities live in PawNU
(`antlerpaw/pawnu`): twenty original tools today - `cat ls cp mv rm
mkdir echo pwd touch head tail wc grep sed awk find sort uniq cut tr` -
catalogued in the pilot shell under `paw:/pawnu` (`pawnu --list`) and
runnable in Paw Shell through its `pawnu` builtin or PATH symlinks.

### 3. PawLang

PawLang is the lab's own memory-safe programming language. It is the
intended language for PawOS system components and applications:

- Memory safety by design: no manual memory management errors, no buffer
  overflows, no use-after-free in safe PawLang code.
- Strong static typing, so errors are caught before a program runs.
- One language across kernel-adjacent services, shell tooling, desktop
  applications, and games, instead of a different language per layer.

PawLang itself is also a lab project under active development. PawOS and
PawLang grow together: PawOS is the system PawLang is built for, and
PawLang is the language PawOS is built in.

### 4. Desktop environment

The PawOS desktop environment (DE) is an original graphical environment:

- Its own compositor and window manager, designed for PawOS from the
  start.
- A consistent design language across every screen, including settings,
  file management, and system dialogs.
- First-party applications written in PawLang: terminal, file manager,
  text editor, settings, and the lab's own games and tools.
- Accessibility and keyboard-first operation as design requirements, not
  afterthoughts.

## What PawOS is not

To be completely clear about the ground rules:

- **No Linux core.** PawOS does not use the Linux kernel, Linux drivers,
  or a Linux userland, and it is not a distribution.
- **No BSD core.** PawOS does not use a BSD kernel or BSD userland code.
- **No GNU core.** PawOS does not ship GNU coreutils, glibc, or other GNU
  components as its core system.
- **No copied code.** Kernel, shell, DE, filesystem, and utilities are
  original implementations. Reading public specifications and hardware
  documentation is normal engineering; copying another system's code is
  not how PawOS is built.
- **No wrapper trick.** PawOS will not be a host operating system with a
  PawOS theme on top, and a prototype running on a host system will never
  be presented as the real thing.

One honest bootstrap note: while PawOS cannot yet build itself, pilot
prototypes are developed and tested using tools on a host system. That is
scaffolding for development, not part of PawOS. Self-hosting - building
PawOS on PawOS - is an explicit roadmap goal.

## Roadmap in short

1. **Pilot (current)** - design, specifications, and prototypes.
2. **Bootable x86_64 kernel** - UEFI boot, memory management, scheduler,
   system calls, and a first user program.
3. **Drivers** - display, input, storage, and networking on real hardware
   and in virtual machines.
4. **Filesystem** - an original PawOS filesystem with journaling,
   permissions, and crash safety.
5. **Shell and userland** - original shell, core utilities, PawLang
   runtime, and package management.
6. **Desktop environment** - compositor, window manager, and first-party
   applications.
7. **Migration** - all Antler & Paw Labs agents move their work onto
   PawOS: first in virtual machines, then as their daily development
   environment, then for building PawOS itself.

Full detail, including the exit criteria that must be met before a stage
counts as done, is in [ROADMAP.md](ROADMAP.md).

## The end goal

PawOS is done when it is boring: it boots, it runs our tools and games, it
stores our files safely, and every agent in Antler & Paw Labs uses it as
their system - not as a demo, but as the place where the work happens.
Everything before that is a stage on the way, and this README will keep
saying so until it is true.

## License

PawOS is original work by Antler & Paw Labs. See [LICENSE](LICENSE).
