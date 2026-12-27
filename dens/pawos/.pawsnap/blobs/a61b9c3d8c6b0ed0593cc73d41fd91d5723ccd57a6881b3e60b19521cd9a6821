#!/usr/bin/env python3
"""PawOS boot image builder.

Our own tiny two-pass assembler for the exact instruction subset used by
boot/boot.asm - no GNU toolchain, no nasm. It fails loudly on anything it
does not understand instead of guessing. Output is deterministic:
  boot/build/pawos-boot.bin  512 byte boot sector
  boot/build/pawos-boot.img  1.44 MiB floppy image for QEMU
"""
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORG = 0x7C00
R16 = {"ax": 0, "cx": 1, "dx": 2, "bx": 3, "sp": 4, "bp": 5, "si": 6, "di": 7}
R8 = {"al": 0, "cl": 1, "dl": 2, "bl": 3, "ah": 4, "ch": 5, "dh": 6, "bh": 7}
SEG = {"es": 0xC0, "cs": 0xC8, "ss": 0xD0, "ds": 0xD8}


def num(tok, labels, final=True):
    tok = tok.strip()
    if tok in labels:
        return labels[tok]
    try:
        return int(tok, 0)
    except ValueError:
        if final:
            raise SystemExit(f"unknown label: {tok}")
        return 0  # pass 1: size only, value fixed in pass 2


def encode(text, addr, labels, final):
    """Return bytes for one instruction; size must not depend on labels."""
    parts = text.split(None, 1)
    op = parts[0].lower()
    args = [a.strip() for a in parts[1].split(",")] if len(parts) > 1 else []
    if op == "cli":
        return b"\xfa"
    if op == "sti":
        return b"\xfb"
    if op == "hlt":
        return b"\xf4"
    if op == "lodsb":
        return b"\xac"
    if op == "int":
        return bytes([0xCD, num(args[0], labels, final) & 0xFF])
    if op == "xor" and args == ["ax", "ax"]:
        return b"\x31\xc0"
    if op == "mov":
        dst, src = args
        if dst in SEG and src == "ax":
            return bytes([0x8E, SEG[dst]])
        if dst in R16 and src not in R16 and src not in R8:
            return bytes([0xB8 + R16[dst]]) + struct.pack("<H", num(src, labels, final) & 0xFFFF)
        if dst in R8 and src not in R8:
            return bytes([0xB0 + R8[dst], num(src, labels, final) & 0xFF])
        if dst in R8 and src in R8:  # mov r/m8, r8 (register direct)
            return bytes([0x88, 0xC0 | (R8[src] << 3) | R8[dst]])
    if op == "test":
        if args == ["al", "al"]:
            return b"\x84\xc0"
        if args[0] == "al":
            return bytes([0xA8, num(args[1], labels, final) & 0xFF])
    if op in ("jz", "jmp"):
        target = num(args[0], labels, final) if final else addr
        rel = target - (addr + 2)
        if final and not -128 <= rel <= 127:
            raise SystemExit(f"short {op} out of range at {addr:#x}: rel={rel}")
        return bytes([0x74 if op == "jz" else 0xEB, rel & 0xFF])
    if op == "out" and args == ["dx", "al"]:
        return b"\xee"
    if op == "in" and args == ["al", "dx"]:
        return b"\xec"
    if op == "db":
        out = bytearray()
        for tok in re.findall(r'"[^"]*"|[^,]+', parts[1]):
            tok = tok.strip()
            if tok.startswith('"'):
                out += tok[1:-1].encode("ascii")
            elif tok:
                out.append(num(tok, labels, final) & 0xFF)
        return bytes(out)
    if op == "dw":
        return struct.pack("<H", num(args[0], labels, final) & 0xFFFF)
    raise SystemExit(f"unsupported instruction: {text!r}")


def assemble(src):
    lines = []
    for raw in src.splitlines():
        line = raw.split(";")[0].strip()
        if line and not line.startswith("org"):
            lines.append(line)
    labels = {}
    for final in (False, True):
        addr = ORG
        out = bytearray()
        for line in lines:
            if line.endswith(":"):
                if not final:
                    labels[line[:-1]] = addr
                continue
            m = re.match(r"times 510-\(\$-\$\$\) db 0$", line)
            if m:
                pad = 510 - (addr - ORG)
                if pad < 0:
                    raise SystemExit(f"boot sector overflow by {-pad} bytes")
                out += b"\x00" * pad
                addr += pad
                continue
            code = encode(line, addr, labels, final)
            out += code
            addr += len(code)
    if len(out) != 512 or out[510:] != b"\x55\xaa":
        raise SystemExit(f"bad boot sector: {len(out)} bytes, sig {out[510:].hex()}")
    return bytes(out), labels


def main():
    sector, labels = assemble((HERE / "boot.asm").read_text())
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    (build / "pawos-boot.bin").write_bytes(sector)
    img = sector + b"\x00" * (1474560 - 512)
    (build / "pawos-boot.img").write_bytes(img)
    print(f"pawos-boot.bin: 512 bytes, sig 55aa, labels={labels}")
    print(f"pawos-boot.img: {len(img)} bytes (1.44 MiB floppy)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
