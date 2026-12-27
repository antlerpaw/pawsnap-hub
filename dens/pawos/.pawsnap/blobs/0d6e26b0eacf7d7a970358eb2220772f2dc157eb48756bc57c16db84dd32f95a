"use strict";
/*
 * PawOS kernel pilot tests. Run: node tests/kernel/run-kernel-tests.js
 * Exits 0 when every check passes, 1 otherwise. No test framework,
 * no dependencies - plain Node.js assertions with a tiny runner.
 */
const assert = require("node:assert");
const {
  BOOT_PHASES,
  FRAME_SIZE,
  Priority,
  PawPanic,
  TextConsole,
  FrameAllocator,
  Scheduler,
  defaultMemoryMap,
  boot,
} = require("../../host/kernel-pilot.js");

let passed = 0;
let failed = 0;

function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`ok - ${name}`);
  } catch (err) {
    failed += 1;
    console.log(`FAIL - ${name}: ${err.message}`);
  }
}

test("boot runs every phase in order and reaches Idle", () => {
  const { phases, report } = boot();
  assert.deepStrictEqual(phases, BOOT_PHASES);
  assert.strictEqual(report.tasksSpawned, 3);
  assert.strictEqual(report.ticksRun, 12);
});

test("boot console shows banner, memory map and syscall line", () => {
  const { kernel } = boot();
  const text = kernel.console.snapshot().join("\n");
  assert.match(text, /PawOS 0\.1\.0-pilot - cold start/);
  assert.match(text, /usable-ram/);
  assert.match(text, /0:PawYield/);
  assert.match(text, /greeter.*hello from PawOS/);
});

test("memory map frames come only from the Usable region", () => {
  const mem = new FrameAllocator(defaultMemoryMap());
  // usable-ram is 0xE00000 bytes = 3584 frames of 4 KiB
  assert.strictEqual(mem.framesTotal(), 0xe00000 / FRAME_SIZE);
  assert.strictEqual(mem.framesFree(), mem.framesTotal());
  const base = mem.allocFrame();
  assert.strictEqual(base, 0x00100000);
  assert.strictEqual(mem.framesUsed(), 1);
  assert.strictEqual(mem.framesFree() + mem.framesUsed(), mem.framesTotal());
});

test("frame allocator refuses double free and bad bases, reuses freed frames", () => {
  const mem = new FrameAllocator(defaultMemoryMap());
  const a = mem.allocFrame();
  const b = mem.allocFrame();
  assert.notStrictEqual(a, b);
  assert.strictEqual(mem.freeFrame(a), true);
  assert.strictEqual(mem.freeFrame(a), false); // double free
  assert.strictEqual(mem.freeFrame(0xdead0000), false); // outside map
  assert.strictEqual(mem.freeFrame(0x0), false); // kernel image, not usable
  assert.strictEqual(mem.allocFrame(), a); // freed frame is reused
});

test("frame allocator reports exhaustion instead of inventing frames", () => {
  const mem = new FrameAllocator([
    { name: "tiny", base: 0x1000, size: FRAME_SIZE * 2, kind: "Usable" },
  ]);
  assert.notStrictEqual(mem.allocFrame(), null);
  assert.notStrictEqual(mem.allocFrame(), null);
  assert.strictEqual(mem.allocFrame(), null);
});

test("overlapping or unaligned memory regions panic", () => {
  assert.throws(
    () =>
      new FrameAllocator([
        { name: "a", base: 0, size: FRAME_SIZE * 2, kind: "Usable" },
        { name: "b", base: FRAME_SIZE, size: FRAME_SIZE, kind: "Usable" },
      ]),
    PawPanic
  );
  assert.throws(
    () => new FrameAllocator([{ name: "a", base: 0, size: 123, kind: "Usable" }]),
    PawPanic
  );
  assert.throws(() => new FrameAllocator([]), PawPanic);
});

test("console wraps, scrolls and keeps cursor inside the grid", () => {
  const con = new TextConsole(40, 10);
  con.write("x".repeat(41)); // wraps to second row
  assert.deepStrictEqual(con.cursor(), { col: 1, row: 1 });
  for (let i = 0; i < 15; i++) con.writeLine(`line ${i}`);
  const snap = con.snapshot();
  assert.strictEqual(snap.length, 10);
  assert.ok(snap.every((row) => row.length === 40));
  assert.match(snap.join("\n"), /line 14/);
  assert.doesNotMatch(snap.join("\n"), /line 0\n/); // scrolled away
  const { col, row } = con.cursor();
  assert.ok(col < 40 && row < 10);
});

test("console rejects a framebuffer below the minimum size", () => {
  assert.throws(() => new TextConsole(20, 5), PawPanic);
});

test("scheduler round-robins ready tasks and idles when all sleep", () => {
  const sched = new Scheduler();
  sched.init();
  sched.spawn("idle", () => {}, Priority.Lowest);
  sched.spawn("a", (t) => sched.sleep(t, 3), Priority.Normal);
  sched.spawn("b", () => {}, Priority.Normal);
  const trace = sched.runTicks(6);
  assert.deepStrictEqual(trace, ["a", "b", "b", "a", "b", "b"]);
});

test("scheduler runs High band before Normal, Done tasks never rerun", () => {
  const sched = new Scheduler();
  sched.init();
  sched.spawn("idle", () => {}, Priority.Lowest);
  sched.spawn("normal", () => {}, Priority.Normal);
  sched.spawn("urgent", (t) => sched.finish(t), Priority.High);
  const trace = sched.runTicks(4);
  assert.deepStrictEqual(trace, ["urgent", "normal", "normal", "normal"]);
});

test("spawn before scheduler init panics", () => {
  const sched = new Scheduler();
  assert.throws(() => sched.spawn("early", () => {}), PawPanic);
});

test("syscalls dispatch, validate and refuse unknown numbers", () => {
  const { kernel } = boot();
  const caller = kernel.scheduler.tasks[0];
  assert.deepStrictEqual(
    kernel.syscalls.table().map((s) => s.name),
    ["PawYield", "PawWrite", "PawTicks", "PawSleep", "PawAlloc", "PawFree", "PawExit"]
  );
  assert.ok(kernel.syscalls.table().every((s) => s.installed));
  const unknown = kernel.syscalls.dispatch(99, [], caller);
  assert.strictEqual(unknown.ok, false);
  assert.match(unknown.error, /unknown syscall 99/);
  const badSleep = kernel.syscalls.dispatch(3, [-5], caller);
  assert.strictEqual(badSleep.ok, false);
  const ticks = kernel.syscalls.dispatch(2, [], caller);
  assert.strictEqual(ticks.value, 12);
});

test("PawAlloc/PawFree round-trip through the syscall table", () => {
  const { kernel } = boot();
  const caller = kernel.scheduler.tasks[0];
  const before = kernel.memory.framesFree();
  const alloc = kernel.syscalls.dispatch(4, [], caller);
  assert.strictEqual(alloc.ok, true);
  assert.strictEqual(kernel.memory.framesFree(), before - 1);
  const free = kernel.syscalls.dispatch(5, [alloc.value], caller);
  assert.strictEqual(free.ok, true);
  assert.strictEqual(kernel.memory.framesFree(), before);
  const doubleFree = kernel.syscalls.dispatch(5, [alloc.value], caller);
  assert.strictEqual(doubleFree.ok, false);
});

test("PawWrite truncates at console width", () => {
  const { kernel } = boot();
  const caller = kernel.scheduler.tasks[0];
  const result = kernel.syscalls.dispatch(1, ["y".repeat(500)], caller);
  assert.strictEqual(result.ok, true);
  assert.strictEqual(result.value, kernel.console.cols);
});

test("boot trace shows heartbeat sleeping, greeter exiting, idle filling gaps", () => {
  const { trace } = boot();
  assert.strictEqual(trace[0], "heartbeat");
  assert.strictEqual(trace[1], "greeter");
  assert.strictEqual(trace[2], "idle");
  assert.strictEqual(trace.filter((n) => n === "greeter").length, 1);
  assert.ok(trace.filter((n) => n === "heartbeat").length >= 3);
  assert.ok(trace.includes("idle"));
});

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed === 0 ? 0 : 1);
