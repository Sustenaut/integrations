// Generated from src/integrations/classes.json, src/integrations/plugins/*.json and
// clients/js/src/caller.js by clients/js/generate.mjs: do not edit.

// Each class's timeout in seconds and how often a call is tried.
export const POLICIES = Object.freeze({
  "H": {"timeout":10,"tries":1},
  "E": {"timeout":60,"tries":4},
  "S": {"timeout":30,"tries":3},
  "M": {"timeout":30,"tries":1},
});

// Each plugin's operations: its class, how its calls reach the call log, and its own
// timeout and tries where its class's don't fit.
export const OPERATIONS = Object.freeze({
  "anthropic.api": {"draft":{"class":"M","route":"none"}},
  "auth.sign-in": {"token":{"class":"H","route":"routed"},"device":{"class":"H","route":"routed"},"revoke":{"class":"H","route":"routed"},"keys":{"class":"H","route":"routed"}},
  "bitwarden.secrets": {"setup":{"class":"M","route":"none"},"read":{"class":"E","route":"reported","repeatable":true},"write":{"class":"E","route":"reported"}},
  "calcom.booking": {"book":{"class":"H","route":"none"},"check":{"class":"S","route":"routed"}},
  "cloudflare.dns": {"reconcile":{"class":"E","route":"routed"},"check":{"class":"S","route":"routed"}},
  "cloudflare.pages": {"deploy":{"class":"E","route":"reported"}},
  "cloudflare.r2": {"store":{"class":"H","route":"routed"}},
  "cloudflare.workers": {"deploy":{"class":"E","route":"reported"}},
  "crates-io.publish": {"setup":{"class":"M","route":"none"},"publish":{"class":"E","route":"reported"},"versions":{"class":"E","route":"routed","repeatable":true},"release":{"class":"E","route":"routed","repeatable":true},"archive":{"class":"E","route":"routed","repeatable":true}},
  "crossref.lookup": {"lookup":{"class":"H","route":"routed"}},
  "desec.dns": {"reconcile":{"class":"E","route":"routed"}},
  "dns.lookup": {"lookup":{"class":"E","route":"reported","repeatable":true,"timeout":20}},
  "eudi.wallet": {"sign-in":{"class":"H","route":"routed"}},
  "finto.terms": {"import":{"class":"M","route":"none"}},
  "github.actions-oidc": {"identity":{"class":"E","route":"reported"}},
  "github.app-token": {"mint":{"class":"E","route":"reported"},"mint-in-app":{"class":"H","route":"routed"}},
  "github.board-read": {"read":{"class":"S","route":"routed"}},
  "github.edit-pr": {"open-pr":{"class":"H","route":"routed"},"check":{"class":"S","route":"routed"},"read":{"class":"H","route":"routed"},"status":{"class":"S","route":"routed"},"dispatch":{"class":"H","route":"routed"},"service-total":{"class":"H","route":"none"},"client-total":{"class":"H","route":"none"}},
  "github.ghcr": {"push":{"class":"E","route":"reported"},"pull":{"class":"E","route":"reported"}},
  "github.repo-ops": {"settings-read":{"class":"E","route":"reported","repeatable":true},"settings-write":{"class":"E","route":"reported"},"secret-set":{"class":"E","route":"reported"},"release-read":{"class":"E","route":"reported","repeatable":true},"repo-read":{"class":"E","route":"reported","repeatable":true},"check-push":{"class":"H","route":"routed"},"test-assert":{"class":"E","route":"reported","repeatable":true},"test-org":{"class":"E","route":"reported"},"test-org-sweep":{"class":"S","route":"reported"}},
  "google.bigquery": {"load":{"class":"S","route":"routed"},"query":{"class":"H","route":"routed"}},
  "google.calendar": {"read":{"class":"H","route":"routed"}},
  "google.cloud": {"provision":{"class":"M","route":"none"},"deploy":{"class":"E","route":"reported"},"read":{"class":"E","route":"reported","repeatable":true},"write":{"class":"E","route":"reported"}},
  "google.firestore": {"read":{"class":"H","route":"routed"},"write":{"class":"H","route":"routed"}},
  "google.kms": {"sign":{"class":"E","route":"routed","repeatable":true},"public-key":{"class":"E","route":"routed","repeatable":true}},
  "google.monitoring": {"write":{"class":"S","route":"routed"}},
  "google.oss-rebuild": {"statement":{"class":"E","route":"routed","repeatable":true}},
  "ilert.alert": {"alert":{"class":"E","route":"routed"}},
  "inwx.registrar": {"set-ds":{"class":"M","route":"none"}},
  "jsdelivr.purge": {"purge":{"class":"E","route":"routed"}},
  "k8s.cluster": {"read":{"class":"E","route":"reported","repeatable":true},"wait":{"class":"E","route":"reported"},"write":{"class":"E","route":"reported"},"render":{"class":"E","route":"reported","local":true},"remote-run":{"class":"E","route":"reported"}},
  "letsencrypt.certs": {"renew":{"class":"S","route":"reported"}},
  "linear.sync": {"sync":{"class":"S","route":"routed"},"read":{"class":"H","route":"routed"},"check":{"class":"S","route":"routed"}},
  "local.tools": {"git-local":{"class":"E","route":"reported","local":true},"git-ls-remote":{"class":"E","route":"reported","repeatable":true},"git-push":{"class":"E","route":"reported"},"git-fetch":{"class":"E","route":"reported","repeatable":true},"cargo-local":{"class":"E","route":"reported","timeout":1800,"local":true},"cargo-resolve":{"class":"E","route":"reported","timeout":600},"npm-local":{"class":"E","route":"reported","timeout":1800,"local":true},"npm-resolve":{"class":"E","route":"reported","timeout":600},"pip-local":{"class":"E","route":"reported","local":true},"pip-resolve":{"class":"E","route":"reported","timeout":600},"uv-local":{"class":"E","route":"reported","local":true},"uv-resolve":{"class":"E","route":"reported","timeout":600},"kustomize-local":{"class":"E","route":"reported","local":true},"kustomize-remote":{"class":"E","route":"reported"},"codespell-local":{"class":"E","route":"reported","local":true}},
  "mailbox.smtp": {"send":{"class":"E","route":"routed"}},
  "net.exit": {"status":{"class":"E","route":"reported","repeatable":true,"local":true}},
  "netdata.monitor": {"alert":{"class":"E","route":"reported"}},
  "npm.publish": {"setup":{"class":"M","route":"none"},"publish":{"class":"E","route":"reported"},"release":{"class":"E","route":"routed","repeatable":true},"archive":{"class":"E","route":"routed","repeatable":true},"provenance":{"class":"E","route":"routed","repeatable":true}},
  "openssf.scorecard": {"read":{"class":"S","route":"routed"}},
  "osv.audit": {"audit":{"class":"E","route":"reported"},"query":{"class":"E","route":"routed","repeatable":true},"advisory":{"class":"E","route":"routed","repeatable":true}},
  "pypi.publish": {"setup":{"class":"M","route":"none"},"publish":{"class":"E","route":"reported"},"release":{"class":"E","route":"routed","repeatable":true},"archive":{"class":"E","route":"routed","repeatable":true},"provenance":{"class":"E","route":"routed","repeatable":true}},
  "slack.channel-heal": {"list":{"class":"S","route":"routed"},"change":{"class":"S","route":"routed"},"check":{"class":"S","route":"routed"}},
  "slack.post": {"post":{"class":"E","route":"routed"},"check":{"class":"S","route":"routed"}},
  "sonarcloud.read": {"read":{"class":"S","route":"routed"}},
  "sonarcloud.scan": {"scan":{"class":"E","route":"reported"}},
  "storage.api": {"read":{"class":"H","route":"routed"},"write":{"class":"H","route":"routed"},"buffer":{"class":"S","route":"routed"},"sink":{"class":"S","route":"none","timeout":60,"tries":1}},
  "tailscale.tailnet": {"setup":{"class":"M","route":"none"},"join":{"class":"E","route":"reported"}},
  "terraform.cloudflare": {"apply":{"class":"E","route":"reported"}},
  "terraform.desec": {"apply":{"class":"E","route":"reported"}},
  "terraform.google": {"apply":{"class":"E","route":"reported"}},
  "terraform.hetzner": {"provision":{"class":"M","route":"none"},"apply":{"class":"E","route":"reported"}},
  "terraform.tailscale": {"apply":{"class":"E","route":"reported"}},
  "uptime-kuma.monitor": {"check":{"class":"S","route":"reported"}},
  "web.links": {"resolve":{"class":"E","route":"routed","repeatable":true}},
});

// Every call to an outside service goes through a Caller, which makes it and writes one
// record of it: src/integrations/calls.py, for Node 22 and Cloudflare Workers, with no
// dependencies. A record says who called what, how long it took and how it ended, in the
// same shape as Python's CallRecord. It never holds a body, a full URL or a token.
//
// The operation's class sets its timeout and how often it is tried, so a call a person
// is waiting on is not retried behind their back. A retry is only for a call that is
// safe to repeat, or that says it is. It waits a random time up to 2**n seconds (full
// jitter, so callers that failed together don't retry together), or what the provider's
// Retry-After says, up to the class's timeout. A call never runs past its class's
// timeout times its tries, waits included. POLICIES and OPERATIONS above come from
// classes.json and plugins/*.json, the tables calls.py reads.
//
//   import { Caller, StorageSink } from "@sustenaut/integrations/caller.js";
//   const caller = new Caller("my-repo", "web", { sink: new StorageSink(...) });
//   const answer = await caller.call("github.repo-ops", "check-push",
//     { method: "GET", url: `https://api.github.com/repos/${repo}`, headers });
//
// caller.run(plugin, operation, argv) runs a program a plugin declares, in Node, with the
// same policy, record and transport.
//
// A Caller given no fetch calls through currentTransport() (transports.js): globalThis.fetch,
// unless a test harness says otherwise. caller.fetch(plugin, operation) is a fetch for code
// that takes one, each of its requests a call.

import { checkMode, currentClock, currentTransport, NoSnapshot, programRequest, readRequest, secretsOf, transient, UndeclaredProgram } from "./transports.js";

const IDEMPOTENT = new Set(["GET", "HEAD", "PUT", "DELETE"]);
const RETRY_STATUSES = new Set([429, 502, 503, 504]);
// The statuses whose Retry-After says how long to wait.
const WAIT_STATUSES = new Set([429, 503]);
// Cloudflare refuses some default User-Agents before the request reaches whoever it was for.
const AGENT = "integrations-caller.js";

export class IntegrationError extends Error {
  constructor(plugin, operation, detail) {
    super(`${plugin} ${operation}: ${detail}`);
    this.name = new.target.name;
    Object.assign(this, { plugin, operation, detail });
  }
}

// The provider did not answer, or failed: another try may work. answer is the last
// Answer, if there was one, for a client that reads a failure's body.
export class Unavailable extends IntegrationError {
  constructor(plugin, operation, detail, answer = null) {
    super(plugin, operation, detail);
    this.answer = answer;
  }
}

// The provider answered no: trying again will not change that.
export class Refused extends IntegrationError {}

// What came back: a status and a body, or the error that stopped it. json() of an empty
// body is null, as in Python.
export class Answer {
  constructor(status, body = new Uint8Array(), { error = null, headers = new Headers() } = {}) {
    Object.assign(this, { status, body, error, headers, etag: headers.get("ETag") });
  }

  get ok() {
    return this.status !== null && this.status >= 200 && this.status < 300;
  }

  text() {
    return new TextDecoder().decode(this.body);
  }

  json() {
    const text = this.text();
    return text.trim() ? JSON.parse(text) : null;
  }
}

const utf8 = (text) => new TextEncoder().encode(text);

function byteLength(body) {
  if (body === null || body === undefined) return 0;
  if (typeof body === "string") return utf8(body).length;
  return body.byteLength ?? 0;
}

const now = () => new Date().toISOString().slice(0, 19) + "Z";

// Each plugin's mode in a repository's integrations.json (already read: a Worker has no
// files). A plugin declared both ways counts as required.
export function readModes(data) {
  const pairs = (data.uses ?? []).map((u) => [u.plugin, u.mode ?? "required"]);
  for (const stack of data.terraform ?? []) for (const p of stack.plugins) pairs.push([p, stack.mode ?? "required"]);
  const modes = {};
  for (const [plugin, mode] of pairs) modes[plugin] = mode === "required" || modes[plugin] === "required" ? "required" : mode;
  return modes;
}

export class Caller {
  // fetch is the only thing that reaches the network, and run(request, timeout) the only
  // thing that runs a program: the one given, else the current
  // transport's, looked up at each call, so a harness's use() reaches a caller made before
  // it. clock() is in milliseconds, sleep() takes seconds, as calls.py's do; random() is
  // the jitter's, from 0 to 1. Each defaults to the current one (currentClock(): the
  // performance clock, a timer and Math.random unless a harness's useClock() says
  // otherwise), looked up at each call.
  #clock;
  #sleep;
  #random;

  constructor(repo, app = "", { sink = new NullSink(), fetch = null, run = null, modes = {}, clock = null, sleep = null, newId = () => crypto.randomUUID().replaceAll("-", ""), random = null } = {}) {
    Object.assign(this, { repo, app, sink, fetcher: fetch, runner: run, modes, newId });
    [this.#clock, this.#sleep, this.#random] = [clock, sleep, random];
  }

  get clock() {
    return this.#clock ?? currentClock().clock;
  }

  set clock(clock) {
    this.#clock = clock;
  }

  get sleep() {
    return this.#sleep ?? currentClock().sleep;
  }

  set sleep(sleep) {
    this.#sleep = sleep;
  }

  get random() {
    return this.#random ?? currentClock().random;
  }

  set random(random) {
    this.#random = random;
  }

  // The same caller, on behalf of a project, so its records are that project's.
  forRepo(repo) {
    const { app, sink, fetcher, runner, modes, newId } = this;
    return new this.constructor(repo, app, { sink, fetch: fetcher, run: runner, modes, clock: this.#clock, sleep: this.#sleep, newId, random: this.#random });
  }

  // A fetch(url, init) for code that takes one in place of making its own requests, such as
  // pubpr's propose({ fetch }): each request is call(plugin, operation, ...), with the
  // policy, retries, record and transport that come with it. It answers a Response (status,
  // ok, headers.get, text(), json(), arrayBuffer()); a refusal is its answer, and no answer
  // throws a TypeError, as fetch does, with the Unavailable as its cause.
  fetch(plugin, operation, { refused, repeatable = false } = {}) {
    registeredOperation(plugin, operation);
    return async (url, init = {}) => {
      const { method, url: target, headers, body } = await readRequest(url, init);
      let answer;
      try {
        answer = await this.call(plugin, operation, { method, url: target, headers, body, repeatable }, { refused });
      } catch (err) {
        if (err instanceof Unavailable) throw new TypeError(`fetch failed: ${err.message}`, { cause: err });
        throw err;
      }
      return new Response(NULL_BODY.has(answer.status) ? null : answer.body, { status: answer.status, headers: answer.headers });
    };
  }

  mode(plugin) {
    return this.modes[plugin] ?? "required";
  }

  // Makes the call and writes its record. A provider's refusal comes back as its Answer,
  // for the client to read. Throws Unavailable when there is no answer, or only a failure,
  // after every try. refused(answer) is for a provider that says no in a successful
  // answer, so the record says so.
  async call(plugin, operation, { method, url, headers = {}, body = null, repeatable = false }, { requestId, refused } = {}) {
    const registered = registeredOperation(plugin, operation);
    checkMode();
    const send = this.fetcher ?? currentTransport().fetch;
    // The class's timeout and tries, or the operation's own where it names them.
    const policy = { ...POLICIES[registered.class], ...registered };
    const request = { method, url, headers, body };
    const tries = repeatable || IDEMPOTENT.has(method) ? policy.tries : 1;
    const started = this.clock();
    const deadline = started + policy.timeout * tries * 1000;
    const route = { send, plugin, operation };
    let answer = await this.#send(route, request, policy.timeout);
    let retries = 0;
    while (retries + 1 < tries && worthRetrying(answer)) {
      const wait = this.#wait(answer, retries, policy.timeout);
      const left = (deadline - this.clock()) / 1000 - wait;
      if (left <= 0) break;
      await this.sleep(wait);
      retries += 1;
      answer = await this.#send(route, request, Math.min(policy.timeout, left));
    }
    const latency = Math.trunc(this.clock() - started);
    const failed = answer.status === null || answer.status >= 500 || answer.status === 429;
    let outcome = "refused";
    if (failed) outcome = "unavailable";
    else if (answer.ok && !saysNo(answer, refused)) outcome = "ok";
    this.#keep(this.#record(plugin, operation, registered, {
      request_id: requestId ?? this.newId(), latency_ms: latency, status: answer.status, outcome, retries,
      bytes_in: answer.body.length, bytes_out: byteLength(body),
    }));
    if (failed) throw new Unavailable(plugin, operation, answer.error ?? `HTTP ${answer.status}`, answer.status === null ? null : answer);
    return answer;
  }

  // Runs a program a plugin declares and writes its record, whose status is its exit;
  // answers { exit, stdout, stderr }, with text(), errorText() and json(). An exit other
  // than 0 is its answer, for the client to read. Throws Unavailable when it is not
  // installed or ran out of time in every try, UndeclaredProgram when the plugin's program
  // block does not give argv to this operation, and SecretInArgv when an argument is a
  // secret's value. Only an operation the plugin marks repeatable is tried again, and only
  // when it ran out of time or its exit is one the plugin names as transient. secretInput
  // is for an input that is a secret's value; refused(result) as in call.
  async run(plugin, operation, argv, { input = null, env = {}, cwd = null, secretInput = false, refused, requestId } = {}) {
    const registered = registeredOperation(plugin, operation);
    checkMode();
    const transport = this.runner ? { run: this.runner } : currentTransport();
    const [request, row] = programRequest(argv, { input, env, cwd, secretInput, operation, known: secretsOf(transport) });
    if (request.plugin !== plugin || request.operation !== operation) {
      throw new UndeclaredProgram(`${request.argv.join(" ")} is ${request.plugin} ${request.operation}, not ${plugin} ${operation}`);
    }
    const { run } = transport;
    if (!run) throw new TypeError("the transport runs no programs: it needs run() beside fetch()");
    const policy = POLICIES[registered.class];
    const timeout = row.timeout ?? policy.timeout;
    const tries = row.repeatable ? policy.tries : 1;
    const started = this.clock();
    const deadline = started + timeout * tries * 1000;
    let result = await run(request, timeout);
    let retries = 0;
    while (retries + 1 < tries && transient(request, result)) {
      const wait = this.random() * 2 ** retries;
      const left = (deadline - this.clock()) / 1000 - wait;
      if (left <= 0) break;
      await this.sleep(wait);
      retries += 1;
      result = await run(request, Math.min(timeout, left));
    }
    const failed = result.exit === null;
    let outcome = "refused";
    if (failed) outcome = "unavailable";
    else if (result.ok && !saysNo(result, refused)) outcome = "ok";
    this.#keep(this.#record(plugin, operation, registered, {
      request_id: requestId ?? this.newId(), latency_ms: Math.trunc(this.clock() - started), status: result.exit, outcome, retries,
      bytes_in: result.stdout.length + result.stderr.length, bytes_out: request.input?.length ?? 0,
    }));
    if (failed) throw new Unavailable(plugin, operation, `${request.name}: ${result.error ?? "no answer"}`);
    return result;
  }

  // A record of time that wasn't a call to a provider: how long a request took the
  // service, or the app that made it.
  note(plugin, operation, { requestId, latencyMs, status, outcome }) {
    const registered = registeredOperation(plugin, operation);
    this.#keep(this.#record(plugin, operation, registered, {
      request_id: requestId, latency_ms: latencyMs, status, outcome, retries: 0, bytes_in: 0, bytes_out: 0,
    }));
  }

  // Seconds before the next try: the provider's Retry-After, up to the timeout, else a
  // random time up to 2**retries.
  #wait(answer, retries, timeout) {
    const asked = WAIT_STATUSES.has(answer.status) ? retryAfter(answer.headers.get("Retry-After")) : null;
    return asked === null ? this.random() * 2 ** retries : Math.min(asked, timeout);
  }

  #record(plugin, operation, registered, fields) {
    const { request_id, latency_ms, status, outcome, retries, bytes_in, bytes_out } = fields;
    return {
      at: now(), repo: this.repo, app: this.app, plugin, operation, request_id, latency_ms, status, outcome,
      retries, bytes_in, bytes_out, mode: this.mode(plugin), route: registered.route,
    };
  }

  // The call's plugin, operation and timeout go in init.integrations, for a transport that
  // answers by them; fetch ignores it.
  async #send({ send, plugin, operation }, { method, url, headers, body }, timeout) {
    if (!url.startsWith("https://")) return new Answer(null, undefined, { error: "not https" });
    try {
      const response = await send(url, {
        method, headers: { "User-Agent": AGENT, ...headers }, body: body ?? undefined, signal: AbortSignal.timeout(timeout * 1000),
        integrations: { plugin, operation, timeout },
      });
      const bytes = new Uint8Array(await response.arrayBuffer());
      return new Answer(response.status, bytes, { headers: response.headers });
    } catch (err) {
      if (err instanceof NoSnapshot) throw err;
      const why = err?.name === "TimeoutError" ? `timed out after ${timeout} s` : err?.message ?? String(err);
      return new Answer(null, undefined, { error: `no answer: ${why}` });
    }
  }

  // A sink that fails loses the record, not the call.
  #keep(record) {
    const lost = (err) => console.error(`integrations: could not keep a call record: ${err?.message ?? err}`);
    try {
      Promise.resolve(this.sink.write(record)).catch(lost);
    } catch (err) {
      lost(err);
    }
  }
}

function registeredOperation(plugin, operation) {
  const registered = OPERATIONS[plugin]?.[operation];
  if (!registered) throw new RangeError(`${plugin} ${operation} is not a registered operation`);
  return registered;
}

// A body that can't be read isn't a refusal here: the client deals with it.
function saysNo(answer, refused) {
  try {
    return Boolean(refused?.(answer));
  } catch {
    return false;
  }
}

// Retry-After's seconds, from a number of them or an HTTP date; null if it says neither.
function retryAfter(value) {
  if (!value) return null;
  if (/^\s*\d+\s*$/.test(value)) return Number(value);
  const at = Date.parse(value);
  return Number.isNaN(at) ? null : Math.max(0, (at - Date.now()) / 1000);
}

const worthRetrying = (answer) => answer.status === null || RETRY_STATUSES.has(answer.status);

export class NullSink {
  // Keep nothing: the default until the call log exists.
  write() {}
}

export class MemorySink {
  records = [];

  write(record) {
    this.records.push(record);
  }
}

const NULL_BODY = new Set([101, 204, 205, 304]); // a Response with one of these can't have a body

// json.dumps(value): ", " and ": " between items, and anything outside ASCII escaped.
export function pythonJson(value) {
  if (Array.isArray(value)) return `[${value.map(pythonJson).join(", ")}]`;
  if (value && typeof value === "object") {
    return `{${Object.entries(value).map(([k, v]) => `${pythonJson(k)}: ${pythonJson(v)}`).join(", ")}}`;
  }
  if (typeof value === "string") {
    return JSON.stringify(value).replace(/[\u0080-\uffff]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, "0")}`);
  }
  return JSON.stringify(value);
}

// ---------------------------------------------------------------------------------------
// Call records into a project's buffer in the storage service, as
// src/integrations/storage_sink.py writes them: one Avro file per dataset every
// everySeconds, even with no calls in it, whose metadata is the sender's report. So a
// quiet service can be told from one that has stopped.
//
// Writing a record never fails. Records wait in memory up to a limit, and past it the
// oldest are dropped and counted. A file storage didn't take is sent again as it was,
// under the same name, so a lost answer can't double its calls.
//
// Where it goes: { url, token } or { url, tokenFile } PUTs to the storage service, the
// file read for each request (Kubernetes renews it); { bucket, prefix } puts into an R2
// bucket binding, for the storage Worker, which can't call itself.
//
// A Worker has no background timer: the write that finds the file overdue sends it, and
// hands that work to waitUntil (set it per request: sink.waitUntil = (p) => ctx.waitUntil(p)),
// so the answer doesn't wait on storage. In Node, start: true also sends on a timer, whose
// first tick comes a random part of a cycle in, so pods started together don't all send
// at once.
//
// With deadlineSeconds or heartbeatSeconds (in Node, else CALL_LOG_DEADLINE_SECONDS and
// CALL_LOG_HEARTBEAT_SECONDS), as storage_sink.py: each dataset's file goes once its first
// unsent call is deadline seconds old, and with a heartbeat, a dataset with no calls writes
// a report alone once heartbeat seconds have passed since its last file (the first a random
// part of one in). With a deadline and no heartbeat it writes no report alone: a file only
// when it has calls. A heartbeat with no deadline has a deadline of everySeconds. A file
// storage didn't take is tried again a deadline later. flushDue() sends what is due; start:
// true looks each second.
//
// With CALL_LOG_METRIC_SECONDS in Node's environment, a sink that isn't a bucket's also has
// the sender's heartbeat metric (Heartbeat, below), for its datasets' projects, as its
// sender; start: true starts it. A sender that holds other projects' datasets names its own
// in metricDatasets: a point says the project's sender is alive, and it can speak only for
// its own.

const EVERY_SECONDS = 120;
const LOOK_MS = 1000;

// A number of seconds above 0 from the environment, where there is one (Node), or undefined.
export function envSeconds(name, env = globalThis.process?.env) {
  const text = (env?.[name] ?? "").trim();
  if (!text) return undefined;
  const value = Number(text);
  if (!(value > 0 && value < Infinity)) throw new TypeError(`${name} is a number of seconds above 0, not ${JSON.stringify(text)}`);
  return value;
}
const PAGE_LIMIT = 10_000;
const PUT_TIMEOUT_SECONDS = 60;

export class StorageSink {
  constructor(datasets, { sender, url, token, tokenFile, bucket, prefix = "", version = "js", everySeconds = EVERY_SECONDS, limit = 10_000, clock = () => Date.now(), fetch = (...a) => globalThis.fetch(...a), readFile, waitUntil, flushOnWrite = true, start = false, random = Math.random, deadlineSeconds = envSeconds("CALL_LOG_DEADLINE_SECONDS"), heartbeatSeconds = envSeconds("CALL_LOG_HEARTBEAT_SECONDS"), metricDatasets, env = globalThis.process?.env } = {}) {
    if (!sender) throw new TypeError("a StorageSink needs a sender");
    if (!bucket && !(url && (token || tokenFile))) throw new TypeError("a StorageSink needs a url and a token or tokenFile, or a bucket");
    Object.assign(this, { datasets, sender, version, everySeconds, limit, clock, fetch, waitUntil, flushOnWrite });
    // null: the cycle. Else when a call must be sent by, and how often a quiet dataset reports.
    this.deadline = deadlineSeconds == null && heartbeatSeconds == null ? null : (deadlineSeconds ?? everySeconds);
    // null: no report alone, a file only when there are calls (with a deadline).
    this.heartbeat = this.deadline === null ? everySeconds : (heartbeatSeconds ?? null);
    this.target = bucket ? { bucket, prefix } : { url: url.replace(/\/+$/, ""), token, tokenFile, readFile };
    const names = [...new Set(Object.values(datasets))].sort();
    this.waiting = Object.fromEntries(names.map((n) => [n, []]));
    this.held = {};
    this.dropped = Object.fromEntries(names.map((n) => [n, 0]));
    this.failures = { ...this.dropped };
    this.peak = { ...this.dropped };
    this.pages = [];
    this.pageCount = 0;
    this.cold = true; // until the first report goes out
    this.started = clock();
    // Each dataset's window: since its last file, when its first unsent call came, and when
    // it next reports with nothing to say.
    this.since = Object.fromEntries(names.map((n) => [n, this.started]));
    this.first = Object.fromEntries(names.map((n) => [n, null]));
    this.beat = Object.fromEntries(names.map((n) => [n, this.heartbeat === null ? Infinity : this.started + random() * this.heartbeat * 1000]));
    this.flushing = null; // one flush at a time, whoever starts it
    // The heartbeat metric in Cloud Monitoring, with CALL_LOG_METRIC_SECONDS.
    this.metric = bucket ? null : heartbeatFromEnvironment(metricDatasets ?? names, sender, { env, fetch, readFile, clock, start });
    if (start && this.deadline !== null) {
      this.timer = setInterval(() => void this.flushDue(), Math.min(LOOK_MS, this.deadline * 1000));
      this.timer.unref?.();
    } else if (start) {
      const every = everySeconds * 1000;
      const tick = () => void this.flush();
      this.timer = setTimeout(() => {
        tick();
        this.timer = setInterval(tick, every);
        this.timer.unref?.();
      }, random() * every);
      this.timer.unref?.();
    }
  }

  write(record) {
    const dataset = this.datasets[record.repo];
    if (dataset === undefined) {
      // On behalf of a project with no buffer: reported, on the first there is.
      const first = Object.keys(this.dropped).sort()[0];
      if (first !== undefined) this.dropped[first] += 1;
      return;
    }
    const waiting = this.waiting[dataset];
    if (waiting.length >= this.limit) {
      waiting.shift();
      this.dropped[dataset] += 1;
    }
    waiting.push({ ...record });
    this.peak[dataset] = Math.max(this.peak[dataset], waiting.length);
    this.first[dataset] ??= this.clock();
    const due = this.flushOnWrite && this.due().length > 0;
    if (due && !this.flushing) {
      const sent = this.flushDue();
      this.waitUntil?.(sent);
    }
  }

  // The datasets whose file is due now: in the cycle, all of them once a cycle is over;
  // with a deadline, those whose first call has waited it, whose file storage didn't take
  // a deadline ago, or whose heartbeat has come.
  due() {
    const now = this.clock();
    const names = Object.keys(this.waiting).sort();
    if (this.deadline === null) return now - this.started >= this.everySeconds * 1000 ? names : [];
    const deadline = this.deadline * 1000;
    return names.filter((n) => (this.first[n] !== null && now - this.first[n] >= deadline)
      || (this.held[n] && now - this.since[n] >= deadline) || now >= this.beat[n]);
  }

  // How long the app took to answer one request, in milliseconds.
  page(ms) {
    this.pageCount += 1;
    if (this.pages.length < PAGE_LIMIT) this.pages.push(ms);
  }

  // One file per project, whatever has happened since the last. Never rejects.
  flush() {
    // With no heartbeat, even a flush that sends everything sends no report alone.
    const every = this.deadline === null || this.heartbeat !== null;
    if (!this.flushing) this.flushing = this.#flushThese(Object.keys(this.waiting).sort(), every).finally(() => (this.flushing = null));
    return this.flushing;
  }

  // The files that are due (due()), and no others. Never rejects.
  flushDue() {
    if (this.flushing) return this.flushing;
    const names = this.due();
    if (!names.length) return Promise.resolve();
    this.flushing = this.#flushThese(names, this.deadline === null).finally(() => (this.flushing = null));
    return this.flushing;
  }

  // Stops the timer and sends what is waiting.
  async close() {
    clearTimeout(this.timer);
    clearInterval(this.timer);
    this.metric?.stop();
    await this.flush();
  }

  #pageReport() {
    const { pages, pageCount: count, cold } = this;
    Object.assign(this, { pages: [], pageCount: 0, cold: false });
    if (!pages.length) return { page_count: count, page_ms_low: null, page_ms_median: null, page_ms_high: null, cold_start: cold };
    return {
      page_count: count, page_ms_low: roundHalfEven(Math.min(...pages)), page_ms_median: roundHalfEven(median(pages)),
      page_ms_high: roundHalfEven(Math.max(...pages)), cold_start: cold,
    };
  }

  // Each dataset's file. Unless every, a dataset whose held file was all that was due
  // sends that, and no report alone before its heartbeat.
  async #flushThese(names, every) {
    const started = this.started;
    const ended = this.clock();
    this.started = ended;
    const pages = this.#pageReport();
    for (const dataset of names) {
      const fresh = every || this.waiting[dataset].length > 0 || ended >= this.beat[dataset];
      // The cycle's window is the sink's; with a deadline, each dataset's own.
      const since = this.deadline === null ? started : this.since[dataset];
      this.since[dataset] = ended;
      if (fresh) {
        this.first[dataset] = null;
        this.beat[dataset] = this.heartbeat === null ? Infinity : ended + this.heartbeat * 1000;
      }
      await this.#flush(dataset, since, ended, pages, fresh);
    }
  }

  async #flush(dataset, started, ended, pages, fresh = true) {
    if (this.held[dataset]) {
      if (!(await this.#put(dataset, ...this.held[dataset]))) return;
      delete this.held[dataset];
    }
    if (!fresh) return;
    const batch = this.waiting[dataset];
    this.waiting[dataset] = [];
    const status = {
      kind: "sender", sender: this.sender, version: this.version, at: timestamp(ended), cycle_start: timestamp(started),
      cycle_end: timestamp(ended), calls: batch.length, drops: this.dropped[dataset], buffer_size: this.peak[dataset],
      storage_failures: this.failures[dataset], ...pages,
    };
    this.dropped[dataset] = this.failures[dataset] = this.peak[dataset] = 0;
    const data = await encode(batch, status);
    const name = await fileName(ended, this.sender, data);
    if (!(await this.#put(dataset, name, data))) this.held[dataset] = [name, data];
  }

  async #put(dataset, name, data) {
    const tenant = dataset.replaceAll("_", "-");
    let why;
    let noToken = "";
    try {
      if (this.target.bucket) {
        await this.target.bucket.put(`${this.target.prefix}${tenant}/${name}`, data);
        return true;
      }
      let token = "";
      try {
        token = await this.#token();
      } catch (err) {
        noToken = `; no token to send: ${err?.message ?? err}`;
      }
      const response = await this.fetch(`${this.target.url}/${tenant}/${name}`, {
        method: "PUT", headers: { Authorization: `Bearer ${token}`, "User-Agent": AGENT }, body: data,
        signal: AbortSignal.timeout(PUT_TIMEOUT_SECONDS * 1000),
      });
      if (response.ok) return true;
      why = `HTTP ${response.status} ${reason(await response.text().catch(() => ""))}`.trimEnd();
    } catch (err) {
      why = err?.name === "TimeoutError" ? `no answer: timed out after ${PUT_TIMEOUT_SECONDS} s` : `no answer: ${err?.message ?? err}`;
    }
    this.failures[dataset] += 1;
    // Counted in the next report, and said here too, for the process's own log, with
    // storage's own reason: it says why a token was refused, never what was in it.
    console.error(`integrations: storage didn't take ${name} for ${tenant}: ${why}${noToken}`);
    return false;
  }

  async #token() {
    const { token, tokenFile, readFile } = this.target;
    if (token) return typeof token === "function" ? await token() : token;
    // Named in a variable so a Worker's bundler doesn't look for node:fs, which only Node has.
    const fs = "node:fs/promises";
    const read = readFile ?? (await import(fs)).readFile;
    return (await read(tokenFile, "utf8")).trim();
  }
}

// ---------------------------------------------------------------------------------------
// A sender's heartbeat in Cloud Monitoring, as src/integrations/heartbeat.py writes it, for
// Node: every CALL_LOG_METRIC_SECONDS, each running instance writes 1 to the gauge METRIC on
// the resource `global`, with exactly the labels project (a dataset's name without calls_),
// sender (the instance's name without its generated suffix) and instance. Unset or empty,
// nothing is written.
//
// The account is the external_account credential's (Workload Identity, no key) that
// CALL_LOG_METRIC_CREDENTIAL_FILE names, else GOOGLE_APPLICATION_CREDENTIALS: the pod's
// projected token, traded at Google's STS, then for the account's. It needs
// roles/monitoring.metricWriter. Unlike Python's, a service account's key won't do, and the
// file is read at the first beat, so one that can't be read is a failed beat.
//
// A beat that doesn't go is counted and said in the log, never thrown: a heartbeat that
// fails is a heartbeat missed, which is what the alert is for.

const METRIC = "custom.googleapis.com/sustenaut/heartbeat";
const MONITORING = "https://monitoring.googleapis.com/v3";
const MONITORING_SCOPE = "https://www.googleapis.com/auth/monitoring.write";
const CLOUD_SCOPE = "https://www.googleapis.com/auth/cloud-platform";
const CREDENTIAL_VARIABLES = ["CALL_LOG_METRIC_CREDENTIAL_FILE", "GOOGLE_APPLICATION_CREDENTIALS"];
// Cloud Monitoring takes a point of a series at most once every 5 seconds.
const SHORTEST_METRIC_SECONDS = 10;
const TOKEN_SECONDS = 3600;
// Traded in again well before Google would refuse it.
const TOKEN_MARGIN_SECONDS = 300;
// The generated suffixes heartbeat.py takes off: a Cloud Run revision's, a Deployment
// pod's, another generated pod name's and a StatefulSet pod's.
const SUFFIX = /^(.+?)(?:-[0-9]{5}-[a-z0-9]{3}|-[bcdfghjklmnpqrstvwxz2456789]{6,10}-[bcdfghjklmnpqrstvwxz2456789]{5}|-[bcdfghjklmnpqrstvwxz2456789]{5}|-[0-9]+)?$/;

export const senderOf = (instance) => SUFFIX.exec(instance)?.[1] ?? instance;

const projectOfDataset = (dataset) => dataset.replace(/^calls_/, "").replaceAll("-", "_");

function metricSeconds(env) {
  const text = (env?.CALL_LOG_METRIC_SECONDS ?? "").trim();
  if (!text) return null;
  const value = Number(text);
  if (!(value >= SHORTEST_METRIC_SECONDS && value < Infinity)) throw new TypeError(`CALL_LOG_METRIC_SECONDS is a number of seconds, at least ${SHORTEST_METRIC_SECONDS}, not ${JSON.stringify(text)}`);
  return value;
}

// The heartbeat CALL_LOG_METRIC_SECONDS asks for, of these datasets' projects, or null.
export function heartbeatFromEnvironment(datasets, instance, { env = globalThis.process?.env, ...options } = {}) {
  const everySeconds = metricSeconds(env);
  if (everySeconds === null) return null;
  const credentialFile = CREDENTIAL_VARIABLES.map((name) => env[name]?.trim()).find(Boolean);
  if (!credentialFile) throw new TypeError(`CALL_LOG_METRIC_SECONDS is set, so the heartbeat needs a Google credential: set ${CREDENTIAL_VARIABLES.join(" or ")}`);
  return new Heartbeat(datasets.map(projectOfDataset), instance, { everySeconds, credentialFile, ...options });
}

export class Heartbeat {
  #credential = null;
  #access = { token: "", until: 0 };

  // clock() is in milliseconds, as the sink's. Its own calls are the call log's plumbing, so
  // its Caller keeps no records.
  constructor(projects, instance, { everySeconds, credentialFile, fetch = null, readFile, clock = () => Date.now(), start = false }) {
    Object.assign(this, { projects: [...new Set(projects)].sort(), instance, sender: senderOf(instance), everySeconds, credentialFile, readFile, clock });
    this.caller = new Caller("integrations", `heartbeat:${instance}`, { fetch });
    this.sent = 0;
    this.failures = 0;
    if (start) {
      void this.beat();
      this.timer = setInterval(() => void this.beat(), everySeconds * 1000);
      this.timer.unref?.();
    }
  }

  stop() {
    clearInterval(this.timer);
  }

  // One beat: one point a project, in one request. True when Cloud Monitoring took it;
  // never rejects.
  async beat() {
    if (!this.projects.length) return true;
    try {
      const credential = await this.#read();
      const project = googleProject(credential);
      const token = await this.#token(credential);
      const endTime = `${new Date(this.clock()).toISOString().slice(0, 19)}Z`;
      await this.#post("write", `${MONITORING}/projects/${project}/timeSeries`, token, {
        timeSeries: this.projects.map((name) => ({
          metric: { type: METRIC, labels: { project: name, sender: this.sender, instance: this.instance } },
          resource: { type: "global", labels: { project_id: project } },
          points: [{ interval: { endTime }, value: { int64Value: "1" } }],
        })),
      });
      this.sent += 1;
      return true;
    } catch (err) {
      this.failures += 1;
      console.error(`integrations: the heartbeat of ${this.instance} didn't go: ${err?.message ?? err}`);
      return false;
    }
  }

  async #file(name) {
    // Named in a variable so a Worker's bundler doesn't look for node:fs, which only Node has.
    const fs = "node:fs/promises";
    const read = this.readFile ?? (await import(fs)).readFile;
    return read(name, "utf8");
  }

  async #read() {
    if (this.#credential) return this.#credential;
    let credential;
    try {
      credential = JSON.parse(await this.#file(this.credentialFile));
    } catch (err) {
      // Never the file's text, which JSON.parse's message can quote.
      throw new Error(`${this.credentialFile} isn't a Google credential: ${err?.code ?? err?.name}`);
    }
    if (credential?.type !== "external_account" || !credential.service_account_impersonation_url) {
      throw new Error(`${this.credentialFile} isn't an external_account credential that impersonates a service account`);
    }
    this.#credential = credential;
    return credential;
  }

  // The account's token, good for now: the pod's, traded at STS, then for the account's.
  async #token(credential) {
    if (this.clock() < this.#access.until) return this.#access.token;
    const subject = (await this.#file(credential.credential_source.file)).trim();
    const exchanged = await this.#call("token exchange", credential.token_url ?? "https://sts.googleapis.com/v1/token",
      { "Content-Type": "application/x-www-form-urlencoded" }, new URLSearchParams({
        grant_type: "urn:ietf:params:oauth:grant-type:token-exchange", audience: credential.audience, scope: CLOUD_SCOPE,
        requested_token_type: "urn:ietf:params:oauth:token-type:access_token", subject_token: subject,
        subject_token_type: credential.subject_token_type,
      }).toString(), true);
    const impersonated = await this.#post("impersonation", credential.service_account_impersonation_url,
      exchanged.access_token, { scope: [MONITORING_SCOPE], lifetime: `${TOKEN_SECONDS}s` }, true);
    this.#access = { token: impersonated.accessToken, until: this.clock() + (TOKEN_SECONDS - TOKEN_MARGIN_SECONDS) * 1000 };
    return this.#access.token;
  }

  #post(what, url, token, body, repeatable = false) {
    return this.#call(what, url, { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, JSON.stringify(body), repeatable);
  }

  async #call(what, url, headers, body, repeatable) {
    const answer = await this.caller.call("google.monitoring", "write", { method: "POST", url, headers, body, repeatable });
    if (!answer.ok) throw new Error(`${what}: HTTP ${answer.status}`);
    return answer.json() ?? {};
  }
}

// The Google project of the account a credential acts as.
function googleProject(credential) {
  const account = /\/([^/:]+@[^/:]+\.iam\.gserviceaccount\.com)(?::|$)/.exec(credential.service_account_impersonation_url)?.[1];
  if (!account) throw new Error("the credential names no project");
  return account.split("@")[1].split(".")[0];
}

// The ingest pod's word that a file arrived in a buffer's inbox (integrations.ingest.notify):
// POST {tenant, name, size}, signed with INGEST_NOTIFY_KEY, HMAC-SHA256 over the Unix
// seconds, a dot and the body. Never rejects: a notice that doesn't arrive only leaves the
// file for the pod's sweep, and says why in the log.
export const NOTIFY_URL = "https://integrations.sustenaut.eu/ingest/notify";
const NOTIFY_TIMEOUT_SECONDS = 10;

export async function noticeSignature(key, seconds, body) {
  const text = new TextEncoder();
  const hmac = await crypto.subtle.importKey("raw", text.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", hmac, text.encode(`${seconds}.${body}`)));
  return `sha256=${[...mac].map((b) => b.toString(16).padStart(2, "0")).join("")}`;
}

export async function notifyIngest({ key, tenant, name, size, url = NOTIFY_URL, now = Date.now(), fetch = (...a) => globalThis.fetch(...a) }) {
  if (!key) return false;
  const body = JSON.stringify({ tenant, name, size });
  const seconds = String(Math.floor(now / 1000));
  try {
    const response = await fetch(url, {
      method: "POST", body, signal: AbortSignal.timeout(NOTIFY_TIMEOUT_SECONDS * 1000),
      headers: { "Content-Type": "application/json", "User-Agent": AGENT, "X-Ingest-Timestamp": seconds,
        "X-Ingest-Signature": await noticeSignature(key, seconds, body) },
    });
    if (response.ok) return true;
    console.error(`integrations: ingest didn't take the notice of ${tenant}/${name}: HTTP ${response.status}`);
  } catch (err) {
    console.error(`integrations: ingest didn't take the notice of ${tenant}/${name}: ${err?.message ?? err}`);
  }
  return false;
}

// Call records into the call-log Durable Object (workers/call-log), for a Worker or a
// Pages Function, where nothing lives long enough to hold them two minutes: write() keeps
// them for the request, and send() posts them to the sender's object in one call, which
// the request hands to waitUntil. namespace is the binding, or a function giving the
// request's. Sending never rejects: records it can't send are said in the log and let go.
export class CallLogSink {
  pending = [];

  constructor({ sender, namespace }) {
    if (!sender || !namespace) throw new TypeError("a CallLogSink needs a sender and a namespace");
    Object.assign(this, { sender, namespace });
  }

  write(record) {
    this.pending.push({ ...record });
  }

  async send() {
    if (!this.pending.length) return;
    const records = this.pending;
    this.pending = [];
    try {
      const namespace = typeof this.namespace === "function" ? this.namespace() : this.namespace;
      const instance = namespace.get(namespace.idFromName(this.sender));
      const answer = await instance.fetch("https://call-log/records", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sender: this.sender, records }),
      });
      if (!answer.ok) throw new Error(`HTTP ${answer.status} ${reason(await answer.text().catch(() => ""))}`.trimEnd());
    } catch (err) {
      console.error(`integrations: the call log didn't take ${records.length} records from ${this.sender}: ${err?.message ?? err}`);
    }
  }
}

// Storage's {"error": ...}, kept short.
function reason(body) {
  try {
    const error = JSON.parse(body).error;
    return error === undefined ? "" : String(error).slice(0, 200);
  } catch {
    return "";
  }
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

// Python's round(): a half goes to the even neighbour.
function roundHalfEven(x) {
  const floor = Math.floor(x);
  const rest = x - floor;
  if (rest !== 0.5) return Math.round(x);
  return floor % 2 === 0 ? floor : floor + 1;
}

// ---------------------------------------------------------------------------------------
// Call records as an Avro object container file, as src/integrations/avrofile.py writes
// them, with the null codec. The same records always give the same bytes. The sender's
// report travels in the file's metadata.

const CALL_SCHEMA = {
  type: "record", name: "call", fields: [
    { name: "at", type: { type: "long", logicalType: "timestamp-micros" } },
    ...["repo", "app", "plugin", "operation", "request_id"].map((name) => ({ name, type: "string" })),
    { name: "latency_ms", type: "long" },
    { name: "status", type: ["null", "long"] },
    { name: "outcome", type: "string" },
    ...["retries", "bytes_in", "bytes_out"].map((name) => ({ name, type: "long" })),
    { name: "mode", type: "string" },
    { name: "route", type: "string" },
  ],
};

export const timestamp = (ms) => new Date(Math.floor(ms / 1000) * 1000).toISOString().slice(0, 19) + "Z";

async function sha256(bytes) {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
}

const hex = (bytes) => [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");

// Where a file goes in a buffer: named for when, who, and what is in it.
export async function fileName(ms, sender, data) {
  const at = timestamp(ms);
  const who = sender.replace(/[^A-Za-z0-9.-]/g, "-");
  return `inbox/calls/${at.slice(0, 10)}/${at.slice(11, 19).replaceAll(":", "")}-${who}-${hex(await sha256(data)).slice(0, 16)}.avro`;
}

// JSON with sorted keys, as json.dumps(..., sort_keys=True) writes it.
const sortedJson = (value) => (value && typeof value === "object" && !Array.isArray(value)
  ? `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}: ${sortedJson(value[k])}`).join(", ")}}`
  : JSON.stringify(value));

class Writer {
  parts = [];

  long(n) {
    let z = BigInt(n);
    z = z >= 0n ? z << 1n : (-z << 1n) - 1n;
    const out = [];
    do {
      let byte = Number(z & 0x7fn);
      z >>= 7n;
      if (z) byte |= 0x80;
      out.push(byte);
    } while (z);
    this.parts.push(Uint8Array.from(out));
  }

  bytes(b) {
    this.long(b.length);
    this.parts.push(b);
  }

  string(s) {
    this.bytes(utf8(s));
  }

  raw(b) {
    this.parts.push(b);
  }

  done() {
    const out = new Uint8Array(this.parts.reduce((n, p) => n + p.length, 0));
    let at = 0;
    for (const p of this.parts) {
      out.set(p, at);
      at += p.length;
    }
    return out;
  }
}

export async function encode(records, status) {
  const marker = (await sha256(utf8(JSON.stringify(records.map((r) => sortedJson(r)).sort())))).slice(0, 16);
  const metadata = [
    ["avro.codec", "null"],
    ["avro.schema", JSON.stringify(CALL_SCHEMA)],
    ["integrations.schema", "call-record"],
    ...(status ? [["integrations.status", sortedJson(status)]] : []),
  ];
  const file = new Writer();
  file.raw(utf8("Obj\x01"));
  file.long(metadata.length);
  for (const [key, value] of metadata) {
    file.string(key);
    file.bytes(utf8(value));
  }
  file.long(0);
  file.raw(marker);
  if (records.length) {
    const block = new Writer();
    for (const r of records) {
      block.long(BigInt(Date.parse(r.at)) * 1000n);
      for (const name of ["repo", "app", "plugin", "operation", "request_id"]) block.string(r[name]);
      block.long(r.latency_ms);
      if (r.status === null) block.long(0);
      else {
        block.long(1);
        block.long(r.status);
      }
      block.string(r.outcome);
      for (const name of ["retries", "bytes_in", "bytes_out"]) block.long(r[name]);
      block.string(r.mode);
      block.string(r.route);
    }
    const data = block.done();
    file.long(records.length);
    file.bytes(data);
    file.raw(marker);
  }
  return file.done();
}
