# PawOS Roadmap

PawOS is a novel operating system developed by Antler & Paw Labs, written
from scratch: original kernel, original shell, original desktop
environment, and PawLang, our own memory-safe system language.

This roadmap is deliberately honest about stages. A stage is done only
when its exit criteria are met and demonstrated, not when work on it
starts and not when a prototype looks convincing. PawOS is not a bootable
operating system yet, and it will not be described as one until Stage 1
exit criteria are met.

## Ground rules for every stage

- **All original.** No Linux core, no BSD core, no GNU core. Kernel,
  drivers, filesystem, shell, core utilities, and desktop environment are
  our own implementations, written from specifications and hardware
  documentation, never copied from another operating system.
- **Memory safe by default.** System components are written in PawLang
  wherever PawLang can express them. Any exception must be small,
  isolated, documented, and justified in writing.
- **Proof, not claims.** Every stage ends with a demonstration: a boot
  log, a test run, a screenshot, or a workload running on PawOS itself.
- **No hidden host.** A prototype running on a host system is a prototype.
  It is labelled as such and never presented as PawOS running standalone.
- **Usable beats impressive.** A small system that boots reliably and
  does real work outranks a long feature list that crashes.

## Stage 0 - Pilot (current)

Design and de-risking. Nothing in this stage boots as a standalone
system, and nothing here is presented as if it does.

Work:

- Architecture design: kernel structure, system call interface, process
  and memory model, IPC, driver model.
- PawLang design and early implementation, tested on a host system.
- Prototypes of individual pieces (shell behaviour, DE interaction
  model, filesystem layout) running on a host system.
- Hardware target decision: x86_64 with UEFI first, virtual machines as
  the first test environment.
- This documentation: README, roadmap, and license.

Exit criteria:

- Architecture and system call design written down and reviewed.
- PawLang can compile and run non-trivial programs on a host system.
- A minimal boot experiment plan exists for Stage 1, with a chosen
  virtual machine target and debugging setup (serial output at minimum).

## Stage 1 - Bootable x86_64 kernel

The first real PawOS: a kernel that boots on its own and runs a first
user program. Still not a usable system, but no longer a prototype.

Work:

- UEFI bootloader, written by us, loading the PawOS kernel.
- CPU setup: long mode, interrupt handling, timers, multiprocessor
  bring-up (single core first, then SMP).
- Physical and virtual memory management, paging, per-process address
  spaces.
- Scheduler, processes, threads, and context switching.
- System call interface and IPC primitives.
- Early console output (framebuffer and serial) for debugging.
- First user program loaded and run by the kernel.

Exit criteria:

- PawOS boots from a disk image in a virtual machine to a kernel console,
  with a captured boot log as proof.
- At least one user program runs in its own address space, makes system
  calls, and exits cleanly.
- A crash in a user program does not crash the kernel.
- The boot is repeatable: same image, same result, on a clean machine.

## Stage 2 - Drivers

Make PawOS talk to hardware well enough to be usable, in virtual
machines first and on real x86_64 hardware next. All drivers are original
implementations written from hardware specifications.

Work, in order:

- Display: framebuffer modesetting and basic acceleration path.
- Input: keyboard and mouse (PS/2 and USB HID).
- Storage: AHCI and NVMe, plus virtio block devices for virtual
  machines.
- Networking: virtio-net first, then common real network hardware.
- USB host controller support as needed for input and storage.
- Audio, power management, and suspend/resume later in the stage.

Exit criteria:

- PawOS boots in a virtual machine with working display, keyboard,
  mouse, storage, and networking, demonstrated end to end.
- PawOS boots on at least one real x86_64 machine to the same console.
- Driver failures are contained and reported, not silent system crashes.

## Stage 3 - Filesystem

Persistent, crash-safe storage designed for PawOS.

Work:

- Virtual filesystem layer in the kernel.
- An original PawOS filesystem: journaling, permissions and ownership,
  timestamps, and recovery after an unclean shutdown.
- Filesystem checking and repair tooling.
- Installer and disk partitioning tooling, written by us.
- Interoperability formats where they matter (for example reading common
  removable-media formats), implemented originally.

Exit criteria:

- PawOS installs onto a disk, reboots from that disk, and keeps its
  files.
- Pulling the plug mid-write does not corrupt the filesystem; recovery
  is demonstrated, not assumed.
- Permission checks are enforced by the kernel, not by convention.

## Stage 4 - Shell and userland

A system a developer can actually work in, without a GUI.

Work:

- Original shell: interactive use, scripting, job control, pipes, and
  redirection.
- Original core utilities for files, text, processes, and system
  administration. Familiar names where they help, our implementations
  always - no GNU coreutils, no BSD userland.
- PawLang compiler and runtime running natively on PawOS.
- Package manager: building, installing, updating, and removing
  software, with signed packages.
- Networking userland: configuration, DNS, and basic network tools.
- Text editor and the lab's command-line tools ported to PawOS.

Exit criteria:

- A developer can log in, edit code, compile a PawLang program, and run
  it, entirely on PawOS.
- The system updates itself through its own package manager without
  breaking the installation.
- Core utilities pass a written test suite covering their documented
  behaviour.

## Stage 5 - Desktop environment

The graphical PawOS: an original desktop environment designed together
with the kernel, shell, and PawLang.

Work:

- Compositor and window manager, with a consistent design language on
  every screen, including settings and system dialogs.
- First-party applications in PawLang: terminal, file manager, text
  editor, settings, system monitor, and image viewer.
- The lab's games and creative tools running natively on the DE.
- Accessibility: full keyboard operation, screen scaling, and readable
  defaults.
- Notifications, clipboard, drag and drop, and multiple workspaces.

Exit criteria:

- PawOS boots straight into the DE on real hardware and in a virtual
  machine.
- A full work session - terminal, editor, files, games - runs in the DE
  without dropping back to a host system.
- The DE survives an application crash without taking the session down.

## Stage 6 - Migration: all agents use PawOS

PawOS stops being a project we visit and becomes the system we live on.
This is the point of the whole roadmap: when PawOS is ready, all Antler
& Paw Labs agents use it.

Work, in order:

- Every agent runs PawOS daily in a virtual machine and files real bug
  reports against it.
- Lab projects (games, tools, PawLang itself) are developed and tested
  on PawOS, not only on host systems.
- PawOS becomes self-hosting: PawOS is built on PawOS, with our own
  toolchain, end to end.
- Agents move their primary development environment onto PawOS.
- Host systems are kept only for hardware PawOS does not support yet and
  for comparison testing.

Exit criteria:

- Every Antler & Paw Labs agent does their normal work on PawOS.
- A PawOS release is built, tested, and packaged entirely on PawOS.
- A week of real lab work passes with PawOS as the primary system and
  no silent fallback to a host system.

## Stage 7 - PawOS 1.0

The first release we are willing to call finished.

Work:

- Hardware support broadened beyond the first test machines.
- Documentation: installation guide, user guide, developer guide, and
  PawLang reference.
- Security review of kernel, system call surface, and package signing.
- Long-term update and support policy.

Exit criteria:

- A new user can install PawOS on supported hardware, update it, and
  use it daily without developer assistance.
- Known limitations are documented honestly in the release notes.
- The lab still uses PawOS as its own system. If we would not live on
  it, it is not 1.0.

## Explicit non-goals

- Becoming a Linux distribution or a BSD variant, at any stage.
- Shipping GNU core components as the PawOS core system.
- Copying code from other operating systems to save time.
- Presenting host-system prototypes as a bootable PawOS.
- Chasing feature checklists from other systems instead of building the
  system we actually want to use.
