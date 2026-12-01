// caller.js's heartbeat, against a stand-in for Google: a fetch that keeps every request
// it is sent and answers as a Given says.
import assert from "node:assert/strict";
import { Given, Then, When } from "@cucumber/cucumber";
import { mock } from "node:test";
import { senderOf, StorageSink } from "../caller.js";
import { bucket } from "./helpers.mjs";

const START = 1_800_000_000_000; // 2027-01-15T08:00:00Z
const CREDENTIAL = "/etc/google/credential.json";
const TOKEN = "/var/run/secrets/google/token";
const GOOD = JSON.stringify({
  type: "external_account", audience: "//iam.example/provider", subject_token_type: "urn:ietf:params:oauth:token-type:jwt",
  token_url: "https://sts.googleapis.com/v1/token", credential_source: { file: TOKEN },
  service_account_impersonation_url: "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/beat@a-project.iam.gserviceaccount.com:generateAccessToken",
});

function google(world) {
  const self = { sent: [], status: { sts: 200, iamcredentials: 200, monitoring: 200 }, down: false };
  self.to = (host) => self.sent.filter((s) => new URL(s.url).host.startsWith(`${host}.`));
  self.fetch = async (url, init) => {
    const host = new URL(url).host.split(".")[0];
    if (host === "storage") return new Response("{}");
    self.sent.push({ url, authorization: init.headers.Authorization ?? null, body: host === "sts" ? init.body : JSON.parse(init.body) });
    if (self.down) throw new TypeError("fetch failed");
    const body = { sts: { access_token: "federated" }, iamcredentials: { accessToken: "account" }, monitoring: {} }[host];
    return new Response(JSON.stringify(body), { status: self.status[host] });
  };
  world.google = self;
}

function set(world, seconds) {
  google(world);
  world.clock = { now: START };
  world.files = { [CREDENTIAL]: GOOD, [TOKEN]: "pod-token\n" };
  world.env = { CALL_LOG_METRIC_SECONDS: seconds, CALL_LOG_METRIC_CREDENTIAL_FILE: CREDENTIAL };
}

// Made when a step first needs it, so a Given after it can still change the world.
function sink(world) {
  if (!world.sink) {
    const { datasets, options } = world.wanted;
    world.sink = new StorageSink(Object.fromEntries(datasets.map((d) => [d, d])), {
      env: world.env, clock: () => world.clock.now, fetch: world.google.fetch, flushOnWrite: false,
      readFile: async (name) => {
        if (world.files[name] === undefined) throw Object.assign(new Error(`ENOENT: no such file, open '${name}'`), { code: "ENOENT" });
        return world.files[name];
      },
      url: "https://storage.example", token: "t", ...options,
    });
  }
  return world.sink;
}

const list = (text) => text.split(",").filter(Boolean);

Given("the heartbeat's environment, every {int} seconds", function (seconds) {
  set(this, String(seconds));
});

Given("the heartbeat's environment, every {string} seconds", function (seconds) {
  set(this, seconds);
});

Given("an environment without the heartbeat", function () {
  set(this, undefined);
});

Given("the credential is named by GOOGLE_APPLICATION_CREDENTIALS", function () {
  this.env = { ...this.env, CALL_LOG_METRIC_CREDENTIAL_FILE: "", GOOGLE_APPLICATION_CREDENTIALS: CREDENTIAL };
});

Given("no credential is named", function () {
  delete this.env.CALL_LOG_METRIC_CREDENTIAL_FILE;
});

Given("a StorageSink of {string} as {string}", function (datasets, sender) {
  this.wanted = { datasets: list(datasets), options: { sender } };
});

Given("a StorageSink of {string} as {string}, whose own is {string}", function (datasets, sender, own) {
  this.wanted = { datasets: list(datasets), options: { sender, metricDatasets: list(own) } };
});

Given("a StorageSink of {string} as {string}, into a bucket", function (datasets, sender) {
  this.wanted = { datasets: list(datasets), options: { sender, bucket: bucket(this) } };
});

Given("a started StorageSink of {string} as {string}", function (datasets, sender) {
  this.wanted = { datasets: list(datasets), options: { sender, start: true } };
});

Given("the timers are the test's", function () {
  mock.timers.enable({ apis: ["setInterval", "setTimeout"] });
});

Given("Monitoring answers {int}", function (status) {
  this.google.status.monitoring = status;
});

Given("the token exchange answers {int}", function (status) {
  this.google.status.sts = status;
});

Given("the impersonation answers {int}", function (status) {
  this.google.status.iamcredentials = status;
});

Given("Google doesn't answer", function () {
  this.google.down = true;
  // Its calls are tried again after a wait, which no test needs to sit through.
  sink(this).metric.caller.sleep = async () => {};
});

Given("the pod's token can't be read", function () {
  delete this.files[TOKEN];
});

Given("the credential file holds {string}", function (text) {
  this.files[CREDENTIAL] = text;
});

When("the credential file is mended", function () {
  this.files[CREDENTIAL] = GOOD;
});

When("it beats {int} time(s)", async function (times) {
  await this.attempt(async () => {
    let went;
    for (let i = 0; i < times; i += 1) went = await sink(this).metric.beat();
    return went;
  });
});

When("{int} seconds go by", function (seconds) {
  this.clock.now += seconds * 1000;
});

When("its heartbeat is read", async function () {
  await this.attempt(async () => sink(this).metric);
});

When("the sender of {string} is read", async function (instance) {
  await this.attempt(async () => senderOf(instance));
});

// The beat a tick starts is all promises, so a few turns of the event loop finish it.
async function settle() {
  for (let i = 0; i < 50; i += 1) await new Promise((resolve) => setImmediate(resolve));
}

When("{int} intervals of {int} seconds tick", async function (times, seconds) {
  sink(this);
  await settle();
  for (let i = 0; i < times; i += 1) {
    this.clock.now += seconds * 1000;
    mock.timers.tick(seconds * 1000);
    await settle();
  }
});

When("the sink is closed", async function () {
  await sink(this).close();
});

Then("Google was sent:", function (doc) {
  assert.deepEqual(this.google.sent, JSON.parse(doc));
});

Then("Google was asked {int} time(s) for a token and {int} time(s) for a write", function (tokens, writes) {
  assert.deepEqual([this.google.to("iamcredentials").length, this.google.to("monitoring").length], [tokens, writes]);
});

Then("Monitoring was written to {int} time(s)", function (writes) {
  assert.equal(this.google.to("monitoring").length, writes);
});

Then("the points are of {string}", function (projects) {
  assert.deepEqual(this.google.to("monitoring").flatMap((s) => s.body.timeSeries.map((t) => t.metric.labels.project)), list(projects));
});

Then("the heartbeat has sent {int} and failed {int}", function (sent, failed) {
  assert.deepEqual([this.sink.metric.sent, this.sink.metric.failures], [sent, failed]);
});
