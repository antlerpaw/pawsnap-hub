#!/usr/bin/env node
// PawOS Shell pilot tests - Antler & Paw Labs.
// Run: node shell/tests/run.js   (from the pawos directory)
"use strict";

const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const shellDir = path.join(__dirname, "..");
const { createShell, PROMPT } = require(path.join(shellDir, "pawos-shell.js"));

let pass = 0;
let fail = 0;
function check(name, fn) {
  try {
    fn();
    pass++;
    console.log("ok - " + name);
  } catch (err) {
    fail++;
    console.log("FAIL - " + name + ": " + err.message);
  }
}
function fixedShell() {
  return createShell({ now: () => new Date(2026, 11, 26, 23, 30, 5) });
}

check("boot banner", () => {
  const b = fixedShell().banner();
  assert.match(b, /PawOS 0\.1\.0 - Antler & Paw Labs/);
  assert.match(b, /pawkernel service/);
  assert.match(b, /Type help/);
});
check("prompt is paw>", () => {
  assert.strictEqual(PROMPT, "paw> ");
  assert.strictEqual(fixedShell().prompt(), "paw> ");
});
check("help lists every required command", () => {
  const out = fixedShell().execute("help").output;
  for (const cmd of ["help", "ver", "dir", "echo", "pawlang", "de", "kernel", "clear", "date", "history"]) {
    assert.ok(out.includes(cmd), "help missing " + cmd);
  }
});
check("help for one command and unknown help", () => {
  const s = fixedShell();
  assert.match(s.execute("help dir").output, /dir \[path\]/);
  assert.strictEqual(s.execute("help nope").status, 1);
});
check("ver", () => {
  const r = fixedShell().execute("ver");
  assert.strictEqual(r.status, 0);
  assert.match(r.output, /PawOS 0\.1\.0 \/ Paw Shell 0\.1\.0/);
  assert.match(r.output, /no Linux\/BSD\/GNU core/);
});
check("dir lists paw volume root", () => {
  const out = fixedShell().execute("dir").output;
  assert.match(out, /Directory of paw:\//);
  for (const entry of ["kernel", "shell", "de", "pawlang", "docs", "home"]) {
    assert.ok(out.includes(entry), "dir missing " + entry);
  }
});
check("dir subdir, cd, pwd, dir file, bad path", () => {
  const s = fixedShell();
  assert.match(s.execute("dir shell").output, /pawos-shell\.js/);
  assert.strictEqual(s.execute("cd shell").status, 0);
  assert.strictEqual(s.execute("pwd").output, "paw:/shell");
  assert.strictEqual(s.execute("cd ..").status, 0);
  assert.strictEqual(s.execute("pwd").output, "paw:/");
  assert.match(s.execute("dir home/puppy.txt").output, /woof/);
  assert.strictEqual(s.execute("dir nope").status, 1);
  assert.strictEqual(s.execute("cd nope").status, 1);
});
check("echo plain, quoted and status", () => {
  const s = fixedShell();
  assert.strictEqual(s.execute("echo hello paw").output, "hello paw");
  assert.strictEqual(s.execute('echo "hi there" puppy').output, "hi there puppy");
  s.execute("nope-cmd");
  assert.strictEqual(s.execute("echo $?").output, "127");
});
check("pawlang eval arithmetic and strings", () => {
  const s = fixedShell();
  assert.strictEqual(s.execute('pawlang eval "6 * 7"').output, "42");
  assert.strictEqual(s.execute('pawlang eval "(40 + 2) % 10"').output, "2");
  assert.strictEqual(s.execute('pawlang eval "hi " + "paw"').output, "hi paw");
  assert.strictEqual(s.execute('pawlang eval "1 / 0"').status, 1);
  assert.match(s.execute("pawlang ver").output, /PawLang bridge/);
});
check("pawlang repl mode, let, vars, quit back to paw>", () => {
  const s = fixedShell();
  s.execute("pawlang repl");
  assert.strictEqual(s.prompt(), "pawlang> ");
  s.execute("let x: int = 40;");
  assert.strictEqual(s.execute("x + 2").output, "42");
  assert.match(s.execute(":vars").output, /x = 42|x = 40/);
  assert.match(s.execute('print("woof")').output, /woof/);
  assert.match(s.execute("nope + 1").output, /pawlang error/);
  s.execute(":quit");
  assert.strictEqual(s.prompt(), "paw> ");
});
check("pawlang file routing and bad subcommand", () => {
  const s = fixedShell();
  assert.match(s.execute("pawlang pawlang/examples/hello.paw").output, /queued for the PawLang runtime/);
  assert.strictEqual(s.execute("pawlang nope.paw").status, 1);
  assert.strictEqual(s.execute("pawlang frobnicate").status, 1);
});
check("de status start stop", () => {
  const s = fixedShell();
  assert.match(s.execute("de status").output, /stopped/);
  assert.match(s.execute("de start").output, /started/);
  assert.match(s.execute("de").output, /running/);
  assert.match(s.execute("de stop").output, /stopped/);
  assert.strictEqual(s.execute("de nope").status, 1);
});
check("kernel status tasks mem", () => {
  const s = fixedShell();
  assert.match(s.execute("kernel").output, /PawKernel 0\.1\.0/);
  const tasks = s.execute("kernel tasks").output;
  assert.match(tasks, /paw-shell/);
  assert.match(tasks, /paw-de/);
  assert.match(s.execute("kernel mem").output, /paw memory/);
  assert.strictEqual(s.execute("kernel nope").status, 1);
});
check("clear emits ansi clear", () => {
  const r = fixedShell().execute("clear");
  assert.strictEqual(r.clear, true);
  assert.ok(r.output.includes("\x1b[2J"));
});
check("date uses injected clock", () => {
  assert.strictEqual(fixedShell().execute("date").output, "2026-12-26 23:30:05");
});
check("history records, numbers and clears", () => {
  const s = fixedShell();
  s.execute("ver");
  s.execute("echo hi");
  const out = s.execute("history").output;
  assert.match(out, /1 {2}ver/);
  assert.match(out, /2 {2}echo hi/);
  assert.match(out, /3 {2}history/);
  s.execute("history clear");
  assert.deepStrictEqual(s.history(), []);
});
check("unknown command is 127, blank line is quiet, exit flags", () => {
  const s = fixedShell();
  const bad = s.execute("frobnicate");
  assert.strictEqual(bad.status, 127);
  assert.match(bad.output, /unknown command/);
  assert.strictEqual(s.execute("   ").output, "");
  assert.strictEqual(s.execute("exit").exit, true);
});
check("unterminated quote is an error, not a crash", () => {
  assert.strictEqual(fixedShell().execute('echo "oops').status, 2);
});
check("paw spec files exist with main and key declarations", () => {
  const expected = {
    "boot.paw": ["boot_banner", "shell_task_id"],
    "shell.paw": ["paw> ", "history_limit"],
    "commands.paw": ["command_name", "command_id"],
    "vfs.paw": ["paw:/", "root_entry"],
    "pawlang-bridge.paw": ["pawlang> ", "is_paw_file"],
    "de-bridge.paw": ["de_state_name", "de_theme"],
    "kernel-bridge.paw": ["PawKernel", "task_name"],
  };
  for (const [file, needles] of Object.entries(expected)) {
    const text = fs.readFileSync(path.join(shellDir, file), "utf8");
    assert.match(text, /fn main\(\) -> int/, file + " has no main");
    for (const needle of needles) assert.ok(text.includes(needle), file + " missing " + needle);
    const open = (text.match(/\{/g) || []).length;
    const close = (text.match(/\}/g) || []).length;
    assert.strictEqual(open, close, file + " unbalanced braces");
  }
});
check("pilot shells out to nothing and needs no packages", () => {
  const src = fs.readFileSync(path.join(shellDir, "pawos-shell.js"), "utf8");
  assert.ok(!/child_process|execSync|spawnSync/.test(src), "pilot must not run host commands");
  const requires = [...src.matchAll(/require\("([^"]+)"\)/g)].map((m) => m[1]);
  assert.deepStrictEqual(requires, ["node:readline"]);
});
check("cli piped stdin shows banner, prompt and command output", () => {
  const out = execFileSync(process.execPath, [path.join(shellDir, "pawos-shell.js")], {
    input: "ver\necho woof from paw\nexit\n",
    encoding: "utf8",
  });
  assert.match(out, /PawOS 0\.1\.0/);
  assert.ok(out.includes("paw> "), "no paw> prompt in cli output");
  assert.match(out, /woof from paw/);
  assert.match(out, /bye from PawOS/);
});
check("cli -c and --version", () => {
  const oneShot = execFileSync(process.execPath,
    [path.join(shellDir, "pawos-shell.js"), "-c", "echo one; ver"], { encoding: "utf8" });
  assert.match(oneShot, /^one$/m);
  assert.match(oneShot, /Paw Shell 0\.1\.0/);
  const version = execFileSync(process.execPath,
    [path.join(shellDir, "pawos-shell.js"), "--version"], { encoding: "utf8" });
  assert.match(version, /PawOS 0\.1\.0/);
});

check("pawnu catalog lists text tools, no GNU", () => {
  const s = fixedShell();
  const out = s.execute("pawnu --list").output;
  for (const tool of ["grep", "sed", "awk", "find", "sort", "uniq", "cut", "tr"]) {
    assert.ok(out.split("\n").includes(tool), "pawnu missing " + tool);
  }
  assert.match(out, /no GNU/);
  assert.match(s.execute("dir pawnu").output, /grep/);
  assert.strictEqual(s.execute("pawnu grep").status, 0);
  assert.strictEqual(s.execute("pawnu nope").status, 1);
  assert.match(s.execute("help").output, /pawnu/);
});
console.log("passed " + pass + ", failed " + fail);
process.exitCode = fail === 0 ? 0 : 1;

