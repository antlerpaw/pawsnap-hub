#!/usr/bin/env python3
"""PawOS boot pilot tests: image structure + honesty, no QEMU needed.
The live QEMU assertion lives in boot/run-qemu.sh (needs nix/qemu)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"ok - {name}")
    else:
        failed += 1
        print(f"FAIL - {name}")


subprocess.run([sys.executable, str(ROOT / "boot/build.py")], check=True,
               capture_output=True)
sector = (ROOT / "boot/build/pawos-boot.bin").read_bytes()
img = (ROOT / "boot/build/pawos-boot.img").read_bytes()
asm = (ROOT / "boot/boot.asm").read_text()
stub = (ROOT / "boot/kernel-stub.paw").read_text()
script = (ROOT / "boot/run-qemu.sh").read_text()

check("sector is exactly 512 bytes", len(sector) == 512)
check("boot signature 55aa at 510", sector[510:] == b"\x55\xaa")
check("floppy image is 1.44 MiB", len(img) == 1474560)
check("image starts with sector, rest zero",
      img[:512] == sector and set(img[512:]) == {0})
check("starts cli/xor ax,ax (fa 31 c0)", sector[:3] == b"\xfa\x31\xc0")
check("serial COM1 0x3f8 init present", b"\xba\xf8\x03" in sector)
check("BIOS teletype int 10h present", b"\xcd\x10" in sector)
check("hlt present (halted stub, no fake kernel)", b"\xf4" in sector)

phases = ["ColdStart", "ConsoleUp", "MemoryMapped", "SchedulerArmed",
          "SyscallsLive", "Idle"]
pos = [sector.find(f"[boot] {p}".encode()) for p in phases]
check("all 6 phases in sector, in order",
      all(p >= 0 for p in pos) and pos == sorted(pos))
check("banner in sector", b"PawOS 0.1.0-pilot - cold start" in sector)
check("honest OK line, kernel not loaded yet",
      b"PawOS boot stub: OK - halted, PawLang kernel not loaded yet" in sector)
check("stub .paw mirrors same phases in order",
      [stub.find(p) for p in phases] == sorted(stub.find(p) for p in phases))
check("asm states it is bootstrap only, no kernel logic",
      "ONLY assembly" in asm and "no kernel logic" in asm)
check("runner is nix-first, no apt", "nix run nixpkgs#qemu" in script
      and "apt" not in script.replace("never apt", ""))
check("runner asserts serial log lines", "QEMU BOOT OK" in script)
check("no em dashes in boot files",
      all("\u2014" not in t for t in (asm, stub, script)))

# Deterministic rebuild.
before = sector
subprocess.run([sys.executable, str(ROOT / "boot/build.py")], check=True,
               capture_output=True)
check("rebuild is byte-identical",
      (ROOT / "boot/build/pawos-boot.bin").read_bytes() == before)

# Own emulator executes the real sector bytes (not QEMU proof).
emu = subprocess.run([sys.executable, str(ROOT / "boot/emu.py")],
                     capture_output=True, text=True)
check("emu executes sector to halt, all phases",
      emu.returncode == 0 and "EMU BOOT OK" in emu.stdout
      and "not QEMU" in emu.stdout)
serial = (ROOT / "boot/build/serial-emu.log").read_text()
vga = (ROOT / "boot/build/vga-emu.txt").read_text()
check("emu VGA log equals serial log, phases in order",
      vga == serial and [serial.find(p) for p in phases] ==
      sorted(serial.find(p) for p in phases))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
