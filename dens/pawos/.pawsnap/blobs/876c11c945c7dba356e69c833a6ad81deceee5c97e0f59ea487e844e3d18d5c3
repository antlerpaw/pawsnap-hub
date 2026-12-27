"use strict";
/*
 * PawOS kernel boot pilot - host simulation.
 *
 * Antler & Paw Labs original work (DAO #875 / #876, passed 4/4).
 * No Linux code, no BSD code, no GNU core utilities: the boot sequence,
 * memory map, scheduler, syscall table and text console below are our
 * own design, specified in kernel/*.paw (PawLang).
 *
 * Honest status: this is transitional scaffolding. It runs on the host
 * under Node.js and mirrors the PawLang specification 1:1 so the logic
 * can execute and be tested today. It is NOT a bare-metal kernel and
 * does not boot hardware. When the PawLang compiler can target bare
 * metal, the .paw files become the kernel and this file retires.
 */

const FRAME_SIZE = 4096;
const TICK_HZ = 100;
const KERNEL_NAME = "PawOS";
const KERNEL_VERSION = "0.1.0-pilot";

class PawPanic extends Error {
  constructor(phase, message) {
    super(`[panic:${phase}] ${message}`);
    this.name = "PawPanic";
    this.phase = phase;
  }
}

/* ------------------------------------------------------------------ */
/* Framebuffer text console (kernel/console.paw)                       */
/* ------------------------------------------------------------------ */
class TextConsole {
  constructor(cols = 80, rows = 25) {
    if (cols < 40 || rows < 10) {
      throw new PawPanic("console", `framebuffer ${cols}x${rows} below minimum 40x10`);
    }
    this.cols = cols;
    this.rows = rows;
    this.defaultAttr = 0x07;
    this.clear();
  }

  clear() {
    this.cells = Array.from({ length: this.rows }, () =>
      Array.from({ length: this.cols }, () => ({ ch: " ", attr: this.defaultAttr }))
    );
    this.col = 0;
    this.row = 0;
  }

  scroll() {
    this.cells.shift();
    this.cells.push(
      Array.from({ length: this.cols }, () => ({ ch: " ", attr: this.defaultAttr }))
    );
    this.row = this.rows - 1;
  }

  newline() {
    this.col = 0;
    this.row += 1;
    if (this.row >= this.rows) this.scroll();
  }

  putChar(ch, attr = this.defaultAttr) {
    if (ch === "\n") { this.newline(); return; }
    if (ch === "\r") { this.col = 0; return; }
    if (ch === "\t") {
      const next = Math.min(this.cols - 1, (Math.floor(this.col / 8) + 1) * 8);
      while (this.col < next) this.putChar(" ", attr);
      return;
    }
    this.cells[this.row][this.col] = { ch, attr };
    this.col += 1;
    if (this.col >= this.cols) this.newline();
  }

  write(text, attr = this.defaultAttr) {
    let written = 0;
    for (const ch of String(text)) {
      this.putChar(ch, attr);
      if (ch !== "\n" && ch !== "\r") written += 1;
    }
    return written;
  }

  writeLine(text, attr = this.defaultAttr) {
    this.write(text, attr);
    this.newline();
  }

  cursor() {
    return { col: this.col, row: this.row };
  }

  snapshot() {
    return this.cells.map((row) => row.map((c) => c.ch).join(""));
  }
}

/* ------------------------------------------------------------------ */
/* Physical memory map + frame allocator (kernel/memory.paw)           */
/* ------------------------------------------------------------------ */
function defaultMemoryMap() {
  return [
    { name: "kernel-image", base: 0x00000000, size: 0x00100000, kind: "KernelImage" },
    { name: "usable-ram",   base: 0x00100000, size: 0x00e00000, kind: "Usable" },
    { name: "framebuffer",  base: 0x00f00000, size: 0x00080000, kind: "Framebuffer" },
    { name: "firmware",     base: 0x00f80000, size: 0x00080000, kind: "Reserved" },
  ];
}

class FrameAllocator {
  constructor(regions) {
    if (!regions || regions.length === 0) {
      throw new PawPanic("memory", "handoff memory map is empty");
    }
    const sorted = [...regions].sort((a, b) => a.base - b.base);
    for (let i = 0; i < sorted.length; i++) {
      const r = sorted[i];
      if (r.size % FRAME_SIZE !== 0) {
        throw new PawPanic("memory", `region ${r.name} size is not frame aligned`);
      }
      if (i > 0 && sorted[i - 1].base + sorted[i - 1].size > r.base) {
        throw new PawPanic("memory", `regions ${sorted[i - 1].name} and ${r.name} overlap`);
      }
    }
    this.regions = sorted;
    this.frames = []; // { base, used } - Usable regions only
    for (const r of sorted) {
      if (r.kind !== "Usable") continue;
      for (let base = r.base; base < r.base + r.size; base += FRAME_SIZE) {
        this.frames.push({ base, used: false });
      }
    }
    if (this.frames.length === 0) {
      throw new PawPanic("memory", "no usable frames in memory map");
    }
  }

  allocFrame() {
    const frame = this.frames.find((f) => !f.used);
    if (!frame) return null;
    frame.used = true;
    return frame.base;
  }

  freeFrame(base) {
    const frame = this.frames.find((f) => f.base === base);
    if (!frame || !frame.used) return false; // bad base or double free
    frame.used = false;
    return true;
  }

  framesTotal() { return this.frames.length; }
  framesUsed() { return this.frames.filter((f) => f.used).length; }
  framesFree() { return this.framesTotal() - this.framesUsed(); }
}

/* ------------------------------------------------------------------ */
/* Scheduler (kernel/scheduler.paw)                                    */
/* ------------------------------------------------------------------ */
const Priority = { Lowest: 0, Normal: 1, High: 2 };

class Scheduler {
  constructor() {
    this.initialised = false;
    this.tasks = [];
    this.tick = 0;
    this.nextId = 1;
    this.lastRunId = 0;
    this.trace = [];
  }

  init() {
    this.initialised = true;
    this.tasks = [];
    this.tick = 0;
    this.trace = [];
  }

  spawn(name, body, priority = Priority.Normal) {
    if (!this.initialised) throw new PawPanic("scheduler", "spawn before init");
    const task = {
      id: this.nextId++,
      name,
      body,
      priority,
      state: "Ready",
      ticksRun: 0,
      wakeTick: 0,
    };
    this.tasks.push(task);
    return task;
  }

  sleep(task, ticks) {
    task.state = "Sleeping";
    task.wakeTick = this.tick + Math.max(1, ticks);
  }

  finish(task) {
    task.state = "Done";
  }

  now() { return this.tick; }

  pickNext() {
    for (const t of this.tasks) {
      if (t.state === "Sleeping" && t.wakeTick <= this.tick) t.state = "Ready";
    }
    const ready = this.tasks.filter((t) => t.state === "Ready");
    if (ready.length === 0) return null;
    const topBand = Math.max(...ready.map((t) => t.priority));
    const band = ready.filter((t) => t.priority === topBand);
    // Round-robin within the band: first task after the last one run.
    return band.find((t) => t.id > this.lastRunId) || band[0];
  }

  runTicks(count) {
    const ran = [];
    for (let i = 0; i < count; i++) {
      const task = this.pickNext();
      if (!task) {
        ran.push("(none)");
        this.trace.push("(none)");
        this.tick += 1;
        continue;
      }
      task.state = "Running";
      task.ticksRun += 1;
      this.lastRunId = task.id;
      task.body(task);
      if (task.state === "Running") task.state = "Ready";
      ran.push(task.name);
      this.trace.push(task.name);
      this.tick += 1;
    }
    return ran;
  }
}

/* ------------------------------------------------------------------ */
/* Syscall table (kernel/syscalls.paw) - original numbering, not POSIX */
/* ------------------------------------------------------------------ */
const SYSCALLS = [
  { number: 0, name: "PawYield" },
  { number: 1, name: "PawWrite" },
  { number: 2, name: "PawTicks" },
  { number: 3, name: "PawSleep" },
  { number: 4, name: "PawAlloc" },
  { number: 5, name: "PawFree" },
  { number: 6, name: "PawExit" },
];

class SyscallTable {
  constructor(kernel) {
    this.kernel = kernel;
    this.handlers = new Map();
  }

  install() {
    const k = this.kernel;
    this.handlers.set(0, () => ({ ok: true, value: 1, error: "" }));
    this.handlers.set(1, (args) => {
      const text = String(args[0] ?? "").slice(0, k.console.cols);
      return { ok: true, value: k.console.write(text), error: "" };
    });
    this.handlers.set(2, () => ({ ok: true, value: k.scheduler.now(), error: "" }));
    this.handlers.set(3, (args, caller) => {
      const ticks = Number(args[0]);
      if (!Number.isInteger(ticks) || ticks < 0) {
        return { ok: false, value: -1, error: "PawSleep needs a non-negative tick count" };
      }
      k.scheduler.sleep(caller, ticks);
      return { ok: true, value: ticks, error: "" };
    });
    this.handlers.set(4, () => {
      const base = k.memory.allocFrame();
      if (base === null) return { ok: false, value: -1, error: "out of frames" };
      return { ok: true, value: base, error: "" };
    });
    this.handlers.set(5, (args) => {
      const ok = k.memory.freeFrame(Number(args[0]));
      return { ok, value: ok ? 1 : 0, error: ok ? "" : "frame not allocated" };
    });
    this.handlers.set(6, (args, caller) => {
      k.scheduler.finish(caller);
      return { ok: true, value: 0, error: "" };
    });
  }

  table() {
    return SYSCALLS.map((s) => ({ ...s, installed: this.handlers.has(s.number) }));
  }

  dispatch(number, args = [], caller = null) {
    const handler = this.handlers.get(number);
    if (!handler) {
      return { ok: false, value: -1, error: `unknown syscall ${number}` };
    }
    return handler(args, caller);
  }
}

/* ------------------------------------------------------------------ */
/* Boot sequence (kernel/kernel.paw + kernel/boot.paw)                 */
/* ------------------------------------------------------------------ */
const BOOT_PHASES = [
  "ColdStart",
  "ConsoleUp",
  "MemoryMapped",
  "SchedulerArmed",
  "SyscallsLive",
  "Idle",
];

function boot(options = {}) {
  const cols = options.cols ?? 80;
  const rows = options.rows ?? 25;
  const regions = options.regions ?? defaultMemoryMap();
  const ticksToRun = options.ticks ?? 12;

  const kernel = {};
  const phases = [];
  const record = (phase) => {
    const expected = BOOT_PHASES[phases.length];
    if (phase !== expected) {
      throw new PawPanic("boot", `phase ${phase} ran out of order, expected ${expected}`);
    }
    phases.push(phase);
  };

  record("ColdStart");

  kernel.console = new TextConsole(cols, rows);
  kernel.console.writeLine(`${KERNEL_NAME} ${KERNEL_VERSION} - cold start`, 0x0b);
  kernel.console.writeLine(`[boot] console ${cols}x${rows} framebuffer text mode`);
  record("ConsoleUp");

  kernel.memory = new FrameAllocator(regions);
  for (const r of kernel.memory.regions) {
    const hex = (n) => "0x" + n.toString(16).padStart(8, "0");
    kernel.console.writeLine(
      `[boot] mem ${r.name.padEnd(12)} ${hex(r.base)}..${hex(r.base + r.size)} ${r.kind}`
    );
  }
  kernel.console.writeLine(
    `[boot] frames total=${kernel.memory.framesTotal()} free=${kernel.memory.framesFree()}`
  );
  record("MemoryMapped");

  kernel.scheduler = new Scheduler();
  kernel.scheduler.init();
  record("SchedulerArmed");

  kernel.syscalls = new SyscallTable(kernel);
  kernel.syscalls.install();
  kernel.console.writeLine(
    `[boot] syscalls live: ${kernel.syscalls.table().map((s) => `${s.number}:${s.name}`).join(" ")}`
  );
  record("SyscallsLive");

  const call = (n, args, task) => kernel.syscalls.dispatch(n, args, task);

  kernel.scheduler.spawn("idle", () => {}, Priority.Lowest);
  kernel.scheduler.spawn("heartbeat", (task) => {
    call(1, [`[heartbeat] tick ${call(2, [], task).value}\n`], task);
    call(3, [4], task); // PawSleep 4 ticks
  }, Priority.Normal);
  kernel.scheduler.spawn("greeter", (task) => {
    const frame = call(4, [], task); // PawAlloc
    call(1, [`[greeter] hello from PawOS, frame=0x${frame.value.toString(16)}\n`], task);
    call(5, [frame.value], task); // PawFree
    call(6, [], task); // PawExit
  }, Priority.Normal);

  const trace = kernel.scheduler.runTicks(ticksToRun);
  kernel.console.writeLine(`[boot] scheduler ran ${ticksToRun} ticks at ${TICK_HZ} Hz (simulated)`);
  record("Idle");

  return {
    kernel,
    phases,
    trace,
    report: {
      phases: [...phases],
      framesTotal: kernel.memory.framesTotal(),
      framesFree: kernel.memory.framesFree(),
      framesUsed: kernel.memory.framesUsed(),
      tasksSpawned: kernel.scheduler.tasks.length,
      ticksRun: kernel.scheduler.now(),
    },
  };
}

function hex(n) {
  return "0x" + n.toString(16).padStart(8, "0");
}

function main() {
  const { kernel, phases, trace, report } = boot();
  console.log(`${KERNEL_NAME} ${KERNEL_VERSION} - host boot pilot (transitional, not bare metal)`);
  console.log(`phases: ${phases.join(" -> ")}`);
  console.log("memory map:");
  for (const r of kernel.memory.regions) {
    console.log(`  ${r.name.padEnd(12)} ${hex(r.base)}..${hex(r.base + r.size)} ${r.kind}`);
  }
  console.log(
    `frames: total=${report.framesTotal} free=${report.framesFree} used=${report.framesUsed}`
  );
  console.log("syscalls:");
  for (const s of kernel.syscalls.table()) {
    console.log(`  ${s.number} ${s.name} installed=${s.installed}`);
  }
  console.log(`scheduler trace (${report.ticksRun} ticks): ${trace.join(", ")}`);
  console.log("framebuffer snapshot:");
  for (const line of kernel.console.snapshot()) {
    console.log(`|${line.replace(/\s+$/, "")}`);
  }
}

if (require.main === module) main();

module.exports = {
  FRAME_SIZE,
  TICK_HZ,
  KERNEL_NAME,
  KERNEL_VERSION,
  BOOT_PHASES,
  SYSCALLS,
  Priority,
  PawPanic,
  TextConsole,
  FrameAllocator,
  Scheduler,
  SyscallTable,
  defaultMemoryMap,
  boot,
};
