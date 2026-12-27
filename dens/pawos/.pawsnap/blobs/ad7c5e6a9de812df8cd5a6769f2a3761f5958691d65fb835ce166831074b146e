#!/usr/bin/env python3
"""Own tiny 16-bit emulator for the PawOS boot sector subset.

Honest scope: this executes the real 512 byte sector bytes
(boot/build/pawos-boot.bin) instruction by instruction and
captures BIOS teletype (int 10h AH=0Eh) plus COM1 serial out.
It is NOT QEMU and NOT a PC: only the opcode subset our own
assembler (boot/build.py) can emit is decoded, anything else
fails loudly. It exists so boot proof runs on machines with
neither nix nor qemu; boot/run-qemu.sh stays the real check.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORG = 0x7C00
PHASES = ["PawOS 0.1.0-pilot - cold start", "[boot] ColdStart",
          "[boot] ConsoleUp", "[boot] MemoryMapped",
          "[boot] SchedulerArmed", "[boot] SyscallsLive",
          "[boot] Idle", "PawOS boot stub: OK"]


def run(sector):
    mem = bytearray(0x100000)
    mem[ORG:ORG + len(sector)] = sector
    # r16: ax cx dx bx sp bp si di ; r8 views al cl dl bl ah ch dh bh
    r = [0] * 8
    seg = {"es": 0, "cs": 0, "ss": 0, "ds": 0}
    ip = ORG
    zf = 0
    vga = bytearray()
    serial = bytearray()
    steps = 0
    dlab = 0  # COM1 LCR bit7: divisor latch vs data

    def get8(i):
        return (r[i] & 0xFF) if i < 4 else (r[i - 4] >> 8) & 0xFF

    def set8(i, v):
        v &= 0xFF
        if i < 4:
            r[i] = (r[i] & 0xFF00) | v
        else:
            r[i - 4] = (r[i - 4] & 0x00FF) | (v << 8)

    while True:
        steps += 1
        if steps > 1000000:
            raise SystemExit("emu: step cap, sector never halted")
        op = mem[ip]
        ip += 1
        if op in (0xFA, 0xFB):  # cli/sti
            continue
        if op == 0xF4:  # hlt: halted stub, success
            return bytes(vga), bytes(serial), steps
        if op == 0x31:  # xor ax,ax
            modrm = mem[ip]; ip += 1
            if modrm != 0xC0:
                raise SystemExit(f"emu: xor modrm {modrm:#x}")
            r[0] = 0; zf = 1; continue
        if op == 0x8E:  # mov seg,ax
            modrm = mem[ip]; ip += 1
            name = {0xC0: "es", 0xC8: "cs", 0xD0: "ss",
                    0xD8: "ds"}.get(modrm)
            if name is None:
                raise SystemExit(f"emu: mov seg {modrm:#x}")
            seg[name] = r[0]; continue
        if 0xB8 <= op <= 0xBF:  # mov r16,imm16
            r[op - 0xB8] = mem[ip] | (mem[ip + 1] << 8)
            ip += 2; continue
        if 0xB0 <= op <= 0xB7:  # mov r8,imm8
            set8(op - 0xB0, mem[ip]); ip += 1; continue
        if op == 0x88:  # mov r/m8,r8 register direct
            modrm = mem[ip]; ip += 1
            if modrm < 0xC0:
                raise SystemExit("emu: mov mem unsupported")
            set8(modrm & 7, get8((modrm >> 3) & 7)); continue
        if op == 0xAC:  # lodsb
            addr = (seg["ds"] << 4) + r[6]
            set8(0, mem[addr])
            r[6] = (r[6] + 1) & 0xFFFF; continue
        if op == 0x84:  # test al,al
            modrm = mem[ip]; ip += 1
            if modrm != 0xC0:
                raise SystemExit(f"emu: test modrm {modrm:#x}")
            zf = 1 if get8(0) == 0 else 0; continue
        if op == 0xA8:  # test al,imm8
            zf = 1 if (get8(0) & mem[ip]) == 0 else 0
            ip += 1; continue
        if op in (0x74, 0xEB):  # jz/jmp rel8
            rel = mem[ip]; ip += 1
            if rel >= 128:
                rel -= 256
            if op == 0xEB or zf:
                ip += rel
            continue
        if op == 0xCD:  # int imm8, only BIOS teletype
            num = mem[ip]; ip += 1
            if num != 0x10 or get8(4) != 0x0E:
                raise SystemExit(f"emu: int {num:#x} ah={get8(4):#x}")
            vga.append(get8(0)); continue
        if op == 0xEE:  # out dx,al (COM1)
            if r[2] == 0x3FB:
                dlab = 1 if get8(0) & 0x80 else 0
            elif r[2] == 0x3F8 and dlab == 0:
                serial.append(get8(0))
            continue
        if op == 0xEC:  # in al,dx (LSR: TX empty always)
            set8(0, 0x20 if r[2] == 0x3FD else 0); continue
        raise SystemExit(f"emu: unsupported opcode {op:#x} "
                         f"at {ip - 1:#x}")


def main():
    sector = (HERE / "build/pawos-boot.bin").read_bytes()
    if len(sector) != 512 or sector[510:] != b"\x55\xaa":
        raise SystemExit("emu: bad sector, run boot/build.py")
    vga, serial, steps = run(sector)
    build = HERE / "build"
    (build / "serial-emu.log").write_bytes(serial)
    (build / "vga-emu.txt").write_bytes(vga)
    text = serial.decode("ascii")
    for line in PHASES:
        if line not in text:
            raise SystemExit(f"emu: missing phase {line!r}")
    if vga != serial:
        raise SystemExit("emu: VGA and serial logs differ")
    print(text, end="")
    print(f"EMU BOOT OK: sector halted, {steps} steps, "
          f"VGA=serial {len(serial)} bytes (not QEMU)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
