// Programs through the Caller, and integrations-shim: tests/features/programs.feature, which
// tests/steps/test_programs.py runs too.
import { After, Given, Then, When } from "@cucumber/cucumber";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Caller, MemorySink } from "../caller.js";
import { Cassette, Faulty, ProgramResult, Recorder, childReports, programHttp, programRequest, readsInput, runProgram, use } from "../transports.js";

const SHIM = fileURLToPath(new URL("../integrations-shim.js", import.meta.url));
const SYSTEM = ["/usr/bin", "/bin", path.dirname(process.execPath)].join(path.delimiter);
const directory = (world) => world.pubtest.directory;
const inside = (world, ...parts) => path.join(directory(world), ...parts);

function setEnv(world, name, value) {
  world.programsEnv ??= { was: {}, cwd: process.cwd() };
  if (!(name in world.programsEnv.was)) world.programsEnv.was[name] = process.env[name];
  process.env[name] = value;
}

After(function () {
  if (!this.programsEnv) return;
  process.chdir(this.programsEnv.cwd);
  for (const [name, value] of Object.entries(this.programsEnv.was)) {
    if (value === undefined) delete process.env[name];
    else process.env[name] = value;
  }
});

// PATH: the shims, when there are some, the scenario's programs, then the system's.
function setPath(world) {
  const shims = inside(world, "shims");
  setEnv(world, "PATH", [...(fs.existsSync(shims) ? [shims] : []), inside(world, "bin"), SYSTEM].join(path.delimiter));
  process.chdir(directory(world));
}

Given("a program {string} that runs:", function (name, text) {
  fs.mkdirSync(inside(this, "bin"), { recursive: true });
  fs.writeFileSync(inside(this, "bin", name), `#!/bin/sh\n${text}\n`, { mode: 0o755 });
  setPath(this);
});

Given("no program is installed", function () {
  fs.mkdirSync(inside(this, "bin"));
  setEnv(this, "PATH", inside(this, "bin"));
});

// As a harness links them: integrations-shim, under each program's name.
Given("the shims of {string} are first on PATH", function (names) {
  fs.mkdirSync(inside(this, "shims"));
  for (const name of [...names.split(","), "integrations-shim"]) fs.symlinkSync(SHIM, inside(this, "shims", name));
  setPath(this);
});

Given("the scenario's processes share the directory {string}", function (name) {
  fs.mkdirSync(inside(this, name));
  setEnv(this, "INTEGRATIONS_SHARED", inside(this, name));
});

Given("the faults of the scenario's processes are:", function (text) {
  setEnv(this, "INTEGRATIONS_FAULTS", text);
});

function writeCassette(world, name, calls) {
  fs.writeFileSync(inside(world, name), JSON.stringify({ format: "integrations.cassette/1", scenario: "programs", baseline: null, current: { recorded: {}, volatile: {}, calls } }));
}

Given("a cassette {string} of no calls", function (name) {
  writeCassette(this, name, []);
});

Given("a cassette {string} of the calls:", function (name, table) {
  writeCassette(this, name, table.hashes().map((row) => ({
    kind: "program", plugin: "github.repo-ops", operation: row.operation, elapsed_ms: 1,
    request: { argv: row.argv.split(" "), input: null, env: {} },
    result: { exit: Number(row.exit), stdout: { text: row.stdout && `${row.stdout}\n` }, stderr: { text: row.stderr && `${row.stderr}\n` } },
  })));
});

Given("a program that never finishes, each try taking all the time it is given", function () {
  this.stuck = { now: 0, given: [] };
});

function callerOf(world, extra = {}) {
  world.sink ??= new MemorySink();
  const { stuck } = world;
  const run = stuck ? async (request, timeout) => {
    stuck.given.push(timeout);
    stuck.now += timeout * 1000;
    return new ProgramResult(null, undefined, undefined, "timeout");
  } : null;
  return new Caller("a-repo", "web", { sink: world.sink, sleep: async () => {}, newId: () => "id-1", random: () => 0, run, ...(stuck ? { clock: () => stuck.now } : {}), ...extra });
}

const shown = (r) => ({ exit: r.exit, stdout: r.text().trim(), stderr: r.errorText().trim(), error: r.error });

When("a caller runs {string} {string} as {string}", async function (plugin, operation, argv) {
  await this.attempt(async () => shown(await callerOf(this).run(plugin, operation, argv.split(" "))));
});

When("a caller runs {string} {string} as {string}, with the input {string}", async function (plugin, operation, argv, input) {
  await this.attempt(async () => shown(await callerOf(this).run(plugin, operation, argv.split(" "), { input })));
});

When("a caller runs {string} {string} as {string}, refused when it says {string} is false", async function (plugin, operation, argv, key) {
  await this.attempt(async () => shown(await callerOf(this).run(plugin, operation, argv.split(" "), { refused: (r) => r.json()[key] === false })));
});

When("a caller whose transport runs no programs runs {string} {string} as {string}", async function (plugin, operation, argv) {
  const restore = use({ fetch: async () => { throw new Error("nothing is sent"); } });
  await this.attempt(() => callerOf(this).run(plugin, operation, argv.split(" ")));
  restore();
});

When("the program {string} is run for at most {float} seconds", async function (argv, seconds) {
  await this.attempt(() => shown(runProgram(programRequest(argv.split(" "))[0], seconds)));
});

When("{string} and {string} are recorded to {string}", async function (first, second, name) {
  await this.attempt(async () => {
    const recorder = new Recorder({ run: async (r, t) => runProgram(r, t) }, inside(this, name));
    const caller = callerOf(this, { run: recorder.run });
    for (const argv of [first.split(" "), second.split(" ")]) await caller.run("local.tools", programRequest(argv)[0].operation, argv);
    recorder.save();
  });
});

When("{string} is recorded as a secret, then a caller runs {string}", async function (value, argv) {
  const restore = use(new Faulty(new Recorder({ run: async (r, t) => runProgram(r, t) }, inside(this, "c.json")), []));
  await this.attempt(async () => {
    const caller = callerOf(this);
    await caller.run("github.repo-ops", "secret-set", ["gh", "secret", "set", "A"], { input: value });
    return shown(await caller.run("github.repo-ops", "release-read", argv.split(" ")));
  });
  restore();
});

function inShell(world, command, input = "") {
  const done = spawnSync("/bin/sh", ["-c", command], { cwd: directory(world), env: process.env, input, encoding: "utf8" });
  return { exit: done.status, stdout: done.stdout.trim(), stderr: done.stderr.trim() };
}

When("the shell runs {string}", async function (command) {
  await this.attempt(() => inShell(this, command));
});

When("I ask which HTTP call {string} is", async function (argv) {
  await this.attempt(() => {
    const found = programHttp(argv.split(" "));
    return found === null ? "none" : found.filter(Boolean).join(" ");
  });
});

When("I ask whether {string} reads standard input", async function (argv) {
  await this.attempt(() => readsInput(argv.split(" ")));
});

When("{string} is set as a secret through a quiet shim, then the shell runs {string}", async function (value, command) {
  await this.attempt(() => {
    const loud = inside(this, "bin", "gh");
    const text = fs.readFileSync(loud);
    fs.writeFileSync(loud, fs.readFileSync(inside(this, "bin", "quiet")));
    const first = inShell(this, "gh secret set A", value);
    if (first.exit !== 0) throw new Error(JSON.stringify(first));
    fs.writeFileSync(loud, text);
    return inShell(this, command);
  });
});

When("I close the cassette {string} with its programs' reports", async function (name) {
  await this.attempt(() => new Cassette(inside(this, name), { mode: "replay" }).close(childReports(), inside(this, name)));
});

Then("the program's call records are:", function (table) {
  const rows = table.hashes();
  const kept = this.sink.records;
  if (kept.length !== rows.length) throw new Error(JSON.stringify(kept));
  rows.forEach((row, i) => {
    for (const [key, cell] of Object.entries(row)) if (String(kept[i][key]) !== cell) throw new Error(`a record's ${key} is ${kept[i][key]}, not ${cell}`);
  });
});

Then("the tries were given {string} seconds, {string} at most", function (seconds, count) {
  const { given } = this.stuck;
  if (!given.length || given[0] !== Number(seconds) || given.length > Number(count)) throw new Error(JSON.stringify(given));
});

Then("the cassette {string} has {int} calls", function (name, count) {
  const { calls } = JSON.parse(fs.readFileSync(inside(this, name), "utf8")).current;
  if (calls.length !== count) throw new Error(JSON.stringify(calls));
});

// One report a process, counted once whoever writes it: the shim, or pubtest's own hook.
Then("the shims reported {int} calls sent and {int} answered", function (sent, answered) {
  const reports = [...new Map(childReports().map((r) => [r.pid, r])).values()];
  const sum = (key) => reports.reduce((n, r) => n + r[key], 0);
  if (sum("sent") !== sent || sum("answered") !== answered) throw new Error(JSON.stringify(reports));
});

Then("no file in {string} holds {string}", function (name, text) {
  const files = fs.readdirSync(inside(this, name));
  const holding = files.filter((f) => fs.readFileSync(inside(this, name, f), "utf8").includes(text));
  if (!files.length || holding.length) throw new Error(`${files}: ${holding}`);
});
