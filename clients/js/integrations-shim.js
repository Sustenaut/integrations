#!/usr/bin/env node
// integrations-shim: a program's place on PATH while a harness records or replays, as
// src/integrations/shim.py says. A harness links it, under each program's name, in a
// directory first on PATH. It finds the plugin and operation its name and arguments are,
// and makes the call through currentTransport(): replaying, the cassette answers;
// recording, the real program runs, found on PATH without the shims. Arguments no plugin
// declares fail, without running anything, and so does a shim in live mode.
import fs from "node:fs";
import path from "node:path";
import { POLICIES, OPERATIONS } from "./caller.js";
import { checkMode, currentTransport, ModeError, programRequest, readsInput, secretsOf, writeReport } from "./transports.js";

// What a shell and timeout exit with for a program that is not there, or took too long.
const NOT_INSTALLED = 127;
const TIMED_OUT = 124;
// A call the harness refuses: not declared, not recorded, or no harness at all.
const REFUSED = 70;
const SELF = new Set(["integrations-shim", "integrations-shim.js"]);

// What standard input holds, when this run reads it (readsInput) and it is a pipe or a
// file; a terminal or a device is not waited for. One that reads none leaves a pipe alone,
// which its caller may never close.
function piped(argv) {
  if (!readsInput(argv)) return null;
  try {
    const stat = fs.fstatSync(0);
    if (!stat.isFIFO() && !stat.isFile() && !stat.isSocket()) return null;
    const data = fs.readFileSync(0);
    return data.length ? new Uint8Array(data) : null;
  } catch {
    return null;
  }
}

async function answered(argv) {
  if (checkMode() === "live") throw new ModeError("only a test harness installs the shims, and this process is in no harness's mode");
  const transport = currentTransport();
  const [request, row] = programRequest(argv, { input: piped(argv), known: secretsOf(transport) });
  return transport.run(request, row.timeout ?? POLICIES[OPERATIONS[request.plugin][request.operation].class].timeout);
}

const name = path.basename(process.argv[1]);

async function main() {
  if (SELF.has(name)) {
    console.error("integrations-shim is run under a program's name, which a test harness links it as");
    return REFUSED;
  }
  let result;
  try {
    result = await answered([name, ...process.argv.slice(2)]);
  } catch (err) {
    console.error(`integrations-shim: ${name}: ${err?.message ?? err}`);
    return REFUSED;
  } finally {
    writeReport();
  }
  process.stdout.write(result.stdout);
  process.stderr.write(result.stderr);
  if (result.exit === null) {
    console.error(`${name}: ${result.error}`);
    return result.error === "timeout" ? TIMED_OUT : NOT_INSTALLED;
  }
  return result.exit >= 0 ? result.exit : 128 - result.exit;
}

process.exitCode = await main();
