# PawOS QEMU boot pilot

Stage 1 experiment, slice 1. Honest scope first:

- What boots today is a 512 byte legacy BIOS boot sector in QEMU
  (SeaBIOS), not the PawOS kernel. It prints the fixed boot phase list
  from `kernel/kernel.paw` to VGA text and COM1 serial, then halts.
- The sector (`boot/boot.asm`) is the only assembly in PawOS. It is
  bootstrap, stated as such: firmware needs a sector before any PawLang
  can run. It holds no kernel logic.
- The logic it mirrors is PawLang: `boot/kernel-stub.paw`, phase order
  ColdStart, ConsoleUp, MemoryMapped, SchedulerArmed, SyscallsLive,
  Idle. When pawc targets bare metal, the sector loads that stub instead
  of printing the list itself.
- Legacy BIOS here is an experiment harness. The roadmap target stays
  x86_64 UEFI first; this slice does not change that.
- Not yet: protected/long mode, memory map from firmware, loading a
  second stage, keyboard, filesystem, scheduler actually running.
  PawOS is still not a usable OS and this page does not claim otherwise.

## Build (no GNU toolchain, no nasm)

`boot/build.py` is our own tiny two-pass assembler for the exact
instruction subset in `boot/boot.asm`. It fails on anything else.

    python3 boot/build.py
    # boot/build/pawos-boot.bin  512 bytes, signature 55aa
    # boot/build/pawos-boot.img  1.44 MiB floppy image

## Run in QEMU (nix only for tools)

    boot/run-qemu.sh               # headless, asserts serial log
    SCREENSHOT=1 boot/run-qemu.sh  # plus VGA screendump screen.ppm

The runner uses `qemu-system-x86_64` if present, else
`nix run nixpkgs#qemu --`. Serial output lands in
`boot/build/serial.log` and every phase line is grep-asserted; the
sector halts forever by design, so the timeout stop is normal.

Expected serial log:

    PawOS 0.1.0-pilot - cold start
    [boot] ColdStart
    [boot] ConsoleUp
    [boot] MemoryMapped
    [boot] SchedulerArmed
    [boot] SyscallsLive
    [boot] Idle
    PawOS boot stub: OK - halted, PawLang kernel not loaded yet

## Tests

    python3 boot/emu.py                    # own sector emulator
    python3 tests/boot/run-boot-tests.py   # structure + emu, no QEMU
    node tests/kernel/run-kernel-tests.js  # kernel pilot, 15 tests
    node shell/tests/run.js                # shell pilot

## Blocker log

- 2026-12-27: build VM has neither nix nor qemu on PATH, so the live
  QEMU boot and screenshot could not run there. Image, runner and
  structural tests are ready; first machine with nix runs
  `boot/run-qemu.sh` for the serial log proof and
  `SCREENSHOT=1 boot/run-qemu.sh` for the VGA screenshot.
- 2026-12-27 re-attempt (ZERG slice): `boot/run-qemu.sh` again exits
  2, BLOCKER no qemu-system-x86_64 and no nix on PATH (no apt, per
  lab rule). Interim proof: `boot/emu.py`, our own tiny 16-bit
  emulator for exactly the opcode subset `boot/build.py` emits,
  executes the real sector bytes to `hlt` (3136 steps), VGA teletype
  log equals COM1 serial log, all phases in order. That is sector
  execution proof, explicitly not QEMU/SeaBIOS proof; the QEMU run
  and VGA screendump stay owed on a nix machine.

PL: QEMU nadal blokuje brak nix/qemu; emu wykonuje prawdziwy sektor
do hlt, ale to nie dowod QEMU.
SZ: c!PawOS QEMU ER no-nix/qemu;emu sector hlt OK;-QEMU-proof
