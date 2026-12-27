#!/bin/sh
# PawOS QEMU boot pilot runner. Nix only for tools - never apt.
# Usage:
#   boot/run-qemu.sh              headless, serial log to stdout + file, asserts phases
#   SCREENSHOT=1 boot/run-qemu.sh also screendump VGA to boot/build/screen.ppm
# Exit 2 with exact blocker if neither qemu nor nix is available.
set -eu
cd "$(dirname "$0")/.."
python3 boot/build.py
LOG=boot/build/serial.log
rm -f "$LOG"

if command -v qemu-system-x86_64 >/dev/null 2>&1; then
  QEMU="qemu-system-x86_64"
elif command -v nix >/dev/null 2>&1; then
  QEMU="nix run nixpkgs#qemu --"
else
  echo "BLOCKER: no qemu-system-x86_64 and no nix on PATH." >&2
  echo "Install nix, then this script runs: nix run nixpkgs#qemu -- ..." >&2
  echo "Image is ready at boot/build/pawos-boot.img" >&2
  exit 2
fi

# Boot sector halts forever by design, so timeout is the normal stop.
# timeout exit 124 after a full log is success, checked by grep below.
set +e
if [ "${SCREENSHOT:-0}" = "1" ]; then
  rm -f boot/build/monitor.sock boot/build/screen.ppm
  timeout 15 $QEMU -machine pc -m 64 \
    -drive format=raw,if=floppy,file=boot/build/pawos-boot.img \
    -boot order=a -serial "file:$LOG" -display none \
    -monitor unix:boot/build/monitor.sock,server,nowait &
  QPID=$!
  sleep 3
  python3 - <<'PY'
import socket
s = socket.socket(socket.AF_UNIX)
s.connect("boot/build/monitor.sock")
s.recv(4096)
s.sendall(b"screendump boot/build/screen.ppm\n")
import time; time.sleep(1)
s.sendall(b"quit\n")
PY
  wait $QPID
else
  timeout 10 $QEMU -machine pc -m 64 \
    -drive format=raw,if=floppy,file=boot/build/pawos-boot.img \
    -boot order=a -serial "file:$LOG" -display none
fi
set -e

cat "$LOG"
for line in "PawOS 0.1.0-pilot - cold start" "[boot] ColdStart" \
  "[boot] ConsoleUp" "[boot] MemoryMapped" "[boot] SchedulerArmed" \
  "[boot] SyscallsLive" "[boot] Idle" "PawOS boot stub: OK"; do
  grep -qF "$line" "$LOG" || { echo "FAIL: missing in serial log: $line" >&2; exit 1; }
done
echo "QEMU BOOT OK: all phases in $LOG"
[ "${SCREENSHOT:-0}" = "1" ] && echo "Screenshot: boot/build/screen.ppm"
exit 0
