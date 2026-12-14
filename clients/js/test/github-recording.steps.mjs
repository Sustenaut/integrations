// The steps of github-recording.feature: testing-github.js's customer, its steps
// defined here as pubtest's register(api, { customers: [github] }) defines them, against
// a stand-in for the test org and a stand-in for pubtest's tape.
import { Given, Then, When } from "@cucumber/cucumber";
import { dig } from "@sustenaut/pubtest";
import { generateKeyPairSync } from "node:crypto";
import path from "node:path";
import { Caller, MemorySink } from "../caller.js";
import { commit, declare, declareOrg, github, hold, now, orgNow, push, repositories, token, useNetwork, useOrgHash } from "../testing-github.js";
import { Cassette, NAMES, Recorder, namesFrom, use, useClock } from "../transports.js";
import { StandInGitHub } from "./github-standin.mjs";

// The customer's steps, each given the scenario's pubtest context, as register() does.
const [holds, pushes, pushesLabelled] = github.steps;
Given(holds[1], function (name, doc) {
  return holds[2](this.pubtest, name, doc);
});
Given(pushes[1], function (branch, name, doc) {
  return pushes[2](this.pubtest, branch, name, doc);
});
Given(pushesLabelled[1], function (branch, name, asCommit, doc) {
  return pushesLabelled[2](this.pubtest, branch, name, asCommit, doc);
});

Given("the stand-in test org holds {string}, made {int} hour(s) ago", function (name, hours) {
  this.standin.addRepo(name, new Date(Date.now() - hours * 3600_000).toISOString().slice(0, 19) + "Z");
});

When("the code under test lists the test org's repositories", async function () {
  await this.attempt(async () => {
    const caller = new Caller("a-repo", "web", { sink: (this.sink ??= new MemorySink()), sleep: async () => {} });
    const headers = { Authorization: `Bearer ${await token(this.pubtest)}` };
    const listed = await caller.call("github.edit-pr", "read", { method: "GET", url: "https://api.github.com/orgs/SustenautTest/repos", headers });
    return shown(this, listed.json().map((r) => r.name));
  });
});

const [, , , declares, nowIs] = github.steps;
Given(declares[1], function (name, doc) {
  return declares[2](this.pubtest, name, doc);
});
Then(nowIs[1], function (name, doc) {
  return nowIs[2](this.pubtest, name, doc);
});

const [, , , , , orgHolds, orgHoldsNow] = github.steps;
Given(orgHolds[1], function (owner, doc) {
  return orgHolds[2](this.pubtest, owner, doc);
});
Then(orgHoldsNow[1], function (owner, doc) {
  return orgHoldsNow[2](this.pubtest, owner, doc);
});

Given("the stand-in test org holds the org {word} {string}, made {int} hour(s) ago", function (kind, name, hours) {
  this.standin.orgItems[`${kind}s`][name] = { value: "x", visibility: "all", ids: [], created_at: new Date(Date.now() - hours * 3600_000).toISOString().slice(0, 19) + "Z" };
});

Given("the scenario's org names are made from the hash {string}", function (digits) {
  this.pubtest.cleanup(useOrgHash(() => digits));
});

When("I read the stand-in's org secrets and variables", async function () {
  await this.attempt(() => {
    const names = namesFrom();
    const byId = Object.fromEntries(Object.values(this.standin.repos).map((r) => [r.id, names[r.name] ?? r.name]));
    return Object.fromEntries(Object.entries(this.standin.orgItems).map(([kind, held]) => [kind, Object.fromEntries(Object.keys(held).sort().map((n) => {
      const item = held[n];
      return [n, { visibility: item.visibility, ...(kind === "variables" ? { value: item.value } : {}), ...(item.ids.length ? { repositories: item.ids.map((i) => byId[i]) } : {}) }];
    }))]));
  });
});

When("I declare the GitHub organisation {string} as {string}", async function (owner, world) {
  await this.attempt(() => declareOrg(this.pubtest, owner, JSON.parse(world)));
});

When("I ask whether the GitHub organisation {string} holds now {string}", async function (owner, world) {
  await this.attempt(() => orgNow(this.pubtest, owner, JSON.parse(world)));
});

When("I ask which name the test org holds {string} under", async function (name) {
  await this.attempt(() => Object.entries(namesFrom()).find(([k, v]) => v === name && !k.includes("/") && k !== name)?.[0]);
});

When("pubtest cleans up the scenario's test customer and I read the stand-in's org secrets and variables", async function () {
  await this.attempt(async () => {
    await github.cleanup(this.pubtest.tape, this.pubtest.tape.names[github.name]);
    return Object.fromEntries(Object.entries(this.standin.orgItems).map(([kind, held]) => [kind, Object.keys(held).sort()]));
  });
});

Then("every call recorded is github.repo-ops' test-assert", function () {
  const { calls } = this.recorder.recording();
  if (!calls.length || !calls.every((c) => c.plugin === "github.repo-ops" && c.operation === "test-assert")) throw new Error(JSON.stringify(calls));
});

Then("{int} calls were recorded", function (count) {
  if (this.recorder.calls.length !== count) throw new Error(`${this.recorder.calls.length} calls were recorded`);
});

When("the scenario replays what it recorded", function () {
  const data = { format: "integrations.cassette/1", scenario: "replayed", current: this.recorder.recording() };
  const was = process.env.INTEGRATIONS_MODE;
  process.env.INTEGRATIONS_MODE = "replay";
  this.pubtest.cleanup(() => {
    if (was === undefined) delete process.env.INTEGRATIONS_MODE;
    else process.env.INTEGRATIONS_MODE = was;
  });
  this.cassette = new Cassette(data, { mode: "replay" });
  this.pubtest.cleanup(use(this.cassette));
  this.asked = this.standin.requests.length;
});

Then("the stand-in test org was asked nothing since", function () {
  if (this.standin.requests.length !== this.asked) throw new Error(JSON.stringify(this.standin.requests.slice(this.asked)));
});

When("I ask whether the GitHub repository {string} is now {string}", async function (name, world) {
  await this.attempt(() => now(this.pubtest, name, JSON.parse(world)));
});

Given("the stand-in's public repository {string} holds {string}", function (upstream, file) {
  this.standin.upstreams[upstream] = { [file]: "upstream\n" };
});

Given("the stand-in test org has a fork of {string} already, {string}", function (upstream, name) {
  this.standin.addRepo(name, new Date().toISOString().slice(0, 19) + "Z", { ...this.standin.upstreams[upstream] });
  Object.assign(this.standin.repos[name], { fork: true, parent: upstream, visibility: "public", private: false });
});

Given("the stand-in test org refuses a second fork of a repository, as a name taken", function () {
  this.standin.secondFork = "refused";
});

When("I ask which names INTEGRATIONS_NAMES gives {string} and {string}", async function (old, renamed) {
  await this.attempt(() => {
    const names = namesFrom();
    const realOld = Object.keys(names).find((k) => names[k] === old);
    const realNew = Object.keys(names).find((k) => names[k] === renamed);
    if (realOld === realNew || !realOld.startsWith("SustenautTest/rec-") || !realNew.startsWith("SustenautTest/rec-")) throw new Error(JSON.stringify(names));
    return `${names[realOld.split("/")[1]]} then ${names[realNew.split("/")[1]]}, two names in the org`;
  });
});

When("I read the stand-in's {string}", async function (name) {
  await this.attempt(() => {
    const found = this.standin;
    const repo = found.repos[repositories(this.pubtest)[name].recorded.split("/")[1]];
    return {
      visibility: repo.visibility, archived: repo.archived, default_branch: repo.default_branch,
      files: found.files(repo.name, repo.default_branch), variables: repo.variables, secrets: repo.secrets,
      environments: repo.environments, rulesets: repo.rulesets.map((r) => r.name), tags: Object.keys(repo.tags).sort(),
      pulls: repo.pulls.map((p) => [p.head.ref, p.state, p.merged_at !== null]),
      checks: repo.checks.map((c) => [c.name, c.conclusion ?? null]), statuses: repo.statuses.map((s) => [s.context, s.state]),
      releases: repo.releases.map((r) => [r.tag_name, r.prerelease, r.assets.map((a) => a.name)]),
    };
  });
});

When("I declare the GitHub repository {string} as {string}", async function (name, world) {
  await this.attempt(() => declare(this.pubtest, name, JSON.parse(world)));
});

Given("the stand-in test org forgets the variables it is given", function () {
  this.standin.forgets.add("variables");
});

Given("the stand-in test org shows what it made only after {int} reads", function (count) {
  this.standin.lag = count;
});

When("I ask how many calls the stand-in test org was asked", async function () {
  await this.attempt(() => this.standin.requests.length);
});

When("I read INTEGRATIONS_SEEDED", async function () {
  await this.attempt(() => JSON.parse(process.env.INTEGRATIONS_SEEDED ?? "null"));
});

Given("a stand-in GitHub test org", function () {
  this.standin = new StandInGitHub("SustenautTest", ["ghs_recorder"]);
  this.pubtest.cleanup(useNetwork(this.standin.fetch));
});

// What pubtest's Tape gives a customer: namesOf(), which marks the customer for its
// cleanup, run when the scenario ends.
Given("the scenario runs under pubtest's harness", function () {
  const tape = {
    names: {},
    async namesOf(customer) {
      return (this.names[customer] ??= {});
    },
    // What pubtest's After asks of a tape: the scenario's own cleanups, and its problems.
    async end(close) {
      try {
        await close();
      } catch (err) {
        return [`a cleanup failed: ${err?.stack ?? err}`];
      }
      return [];
    },
  };
  this.pubtest.tape = tape;
  this.pubtest.cleanup(async () => {
    if (github.name in tape.names) await github.cleanup(tape, tape.names[github.name]);
  });
});

Given("the recorder app's client id {string}, installation id {string} and a key of its own are in the environment", function (clientId, installation) {
  const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  const was = Object.fromEntries(["GITHUB_TEST_RECORDER_CLIENT_ID", "GITHUB_TEST_RECORDER_INSTALLATION_ID", "GITHUB_TEST_RECORDER_APP_KEY"].map((n) => [n, process.env[n]]));
  process.env.GITHUB_TEST_RECORDER_CLIENT_ID = clientId;
  process.env.GITHUB_TEST_RECORDER_INSTALLATION_ID = installation;
  process.env.GITHUB_TEST_RECORDER_APP_KEY = privateKey.export({ type: "pkcs8", format: "pem" });
  Object.assign(this.standin, { publicKey, clientId });
  this.pubtest.cleanup(() => {
    for (const [n, v] of Object.entries(was)) {
      if (v === undefined) delete process.env[n];
      else process.env[n] = v;
    }
  });
});

// The value with each repository's real name in the org as <r>.
function shown(world, value) {
  let text = JSON.stringify(value);
  for (const r of Object.values(repositories(world.pubtest))) {
    if (r.recorded !== r.name) text = text.replaceAll(r.recorded.split("/")[1], "<r>");
    for (const [l, at] of Object.entries(r.commits)) text = text.replaceAll(at, `<sha of ${l}>`);
  }
  return JSON.parse(text);
}

When("I read the stand-in test org", async function () {
  await this.attempt(() => {
    const logical = Object.fromEntries(Object.values(repositories(this.pubtest)).map((r) => [r.recorded.split("/")[1], r.name]));
    return Object.fromEntries(Object.entries(this.standin.repos).map(([name, repo]) => [logical[name] ?? name, {
      private: repo.private, description: repo.description,
      branches: Object.fromEntries(Object.entries(repo.refs).map(([b, at]) => [b, { files: this.standin.files(name, b), commits: this.standin.ancestors(at).size }])),
    }]));
  });
});

When("I read INTEGRATIONS_NAMES", async function () {
  await this.attempt(() => ({ recorded: repositories(this.pubtest)["o/r"].recorded, names: shown(this, namesFrom()) }));
});

When("I set up the GitHub repository {string} holding {string}", async function (name, files) {
  await this.attempt(() => hold(this.pubtest, name, JSON.parse(files)));
});

When("pubtest cleans up the scenario's test customer", async function () {
  await this.attempt(async () => {
    const { names } = this.pubtest.tape;
    await github.cleanup(this.pubtest.tape, names[github.name]);
    return { left: Object.keys(this.standin.repos).sort(), [NAMES]: process.env[NAMES], names };
  });
});

When("I ask how the stand-in test org was called", async function () {
  await this.attempt(() => this.standin.requests.map((r) => ({ call: `${r.plugin} ${r.operation} ${r.method} ${r.path}`, auth: r.auth.split(".").length === 3 ? "a JWT" : r.auth })));
});

When("I ask for the token the code under test calls GitHub with", async function () {
  await this.attempt(() => token(this.pubtest));
});

When("I list the scenario's GitHub repositories", async function () {
  await this.attempt(() => Object.fromEntries(Object.entries(repositories(this.pubtest)).map(([n, r]) => [n, { recorded: r.recorded, files: r.files, pushes: r.pushes }])));
});

// --- the code under test --------------------------------------------------------------

Given("the code under test records its calls", function () {
  this.recorder = new Recorder(this.standin.fetch);
  this.pubtest.cleanup(use(this.recorder));
});

Given("the code under test replays the cassette in {string}", function (file) {
  this.cassette = new Cassette(path.join(this.pubtest.repository, file), { mode: "replay" });
  this.pubtest.cleanup(use(this.cassette));
});

// What a client of GitHub does, through a Caller given no fetch: the one the harness
// uses, a Recorder or a Cassette.
async function codeUnderTest(world, name) {
  const caller = new Caller("a-repo", "web", { sink: (world.sink ??= new MemorySink()), sleep: async () => {} });
  const base = `https://api.github.com/repos/${repositories(world.pubtest)[name].recorded}`;
  const headers = { Authorization: `Bearer ${await token(world.pubtest)}` };
  return (operation, method, at, body) => caller.call("github.edit-pr", operation, { method, url: base + at, headers, body: body === undefined ? null : JSON.stringify(body) });
}

When("the code under test reads the repository {string}", async function (name) {
  await this.attempt(async () => (await (await codeUnderTest(this, name))("read", "GET", "")).json());
});

Given("the code under test read {string} of {string}", async function (branch, name) {
  const answer = await (await codeUnderTest(this, name))("read", "GET", `/git/ref/heads/${branch}`);
  if (!answer.ok) throw new Error(`reading ${branch} answered ${answer.status}`);
  this.read = { ...this.read, [branch]: answer.json().object.sha };
});

When("the code under test commits {string} as {string} on what it read of {string} of {string}", async function (file, text, branch, name) {
  await this.attempt(async () => {
    const call = await codeUnderTest(this, name);
    const parent = this.read[branch];
    const tree = (await call("read", "GET", `/git/commits/${parent}`)).json().tree.sha;
    const made = (await call("open-pr", "POST", "/git/trees", { base_tree: tree, tree: [{ path: file, mode: "100644", type: "blob", content: text }] })).json().sha;
    const commit = (await call("open-pr", "POST", "/git/commits", { message: "mine", tree: made, parents: [parent] })).json().sha;
    const answer = await call("open-pr", "PATCH", `/git/refs/heads/${branch}`, { sha: commit, force: false });
    return { status: answer.status, message: answer.json().message };
  });
});

Then("the recording's answer {int} is:", function (n, doc) {
  const call = this.recorder.recording().calls[n];
  const body = call.response.body.json;
  const got = { url: call.request.url, full_name: body.full_name, html_url: body.html_url, owner: body.owner.login };
  const wanted = JSON.parse(doc);
  if (JSON.stringify(got) !== JSON.stringify(wanted)) throw new Error(`the recording's answer ${n} is ${JSON.stringify(got)}, not ${JSON.stringify(wanted)}`);
});

Then("every call the cassette holds was made", function () {
  const left = this.cassette.unused();
  if (left.length) throw new Error(`never made: ${left.join(", ")}`);
});

// All of text is pattern, in which only * is special, as pubtest's matches.
const matches = (pattern, text) => new RegExp(`^${pattern.split("*").map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join(".*")}$`, "s").test(text);


Then("the result's {string} is:", function (key, doc) {
  if (this.pubtest.refused) throw new Error(`it was refused: ${this.pubtest.refused.message}`);
  const got = dig(this.pubtest.result, key);
  const wanted = JSON.parse(doc);
  const canonical = (v) => JSON.stringify(v, (k, x) => (x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort()) : x));
  if (canonical(got) !== canonical(wanted)) throw new Error(`the result's ${key} is ${JSON.stringify(got)}, not ${doc}`);
});

// --- commit labels ----------------------------------------------------------------------

When("I push to {string} of {string} as someone else, as commit {string}", async function (branch, name, asCommit) {
  await this.attempt(() => push(this.pubtest, name, branch, { "a.txt": "x" }, asCommit));
});

When("I ask for the commit labelled {string} of {string}", async function (wanted, name) {
  await this.attempt(() => commit(this.pubtest, name, wanted));
});

Then("what the code under test read of {string} is the commit labelled {string} of {string}", function (branch, wanted, name) {
  const want = commit(this.pubtest, name, wanted);
  if (this.read[branch] !== want) throw new Error(`it read ${this.read[branch]}, not ${want}`);
});

Then("the commit labelled {string} of {string} is the stand-in's {string} of {string}", function (wanted, name, branch, repo) {
  const real = repositories(this.pubtest)[repo].recorded.split("/")[1];
  const at = this.standin.repos[real].refs[branch];
  if (commit(this.pubtest, name, wanted) !== at) throw new Error(`${commit(this.pubtest, name, wanted)} is not ${at}`);
  if (namesFrom()[at] !== `⟦integrations:commit:${wanted}⟧`) throw new Error(JSON.stringify(namesFrom()));
});

Then("the recording's URLs are:", function (doc) {
  const got = this.recorder.recording().calls.map((c) => `${c.request.method} ${c.request.url} ${c.response.status}`);
  const wanted = doc.split("\n").map((l) => l.trim()).filter(Boolean);
  if (JSON.stringify(got) !== JSON.stringify(wanted)) throw new Error(`the recording's URLs are ${JSON.stringify(got, null, 1)}`);
});

When("the code under test reads {string} at the short sha of its commit labelled {string}", async function (name, wanted) {
  this.short = commit(this.pubtest, name, wanted).slice(0, 7);
  await this.attempt(async () => (await (await codeUnderTest(this, name))("read", "GET", `/git/ref/heads/${this.short}`)).status);
});

Then("the recording's call 0 holds that short sha as it was", function () {
  const { url } = this.recorder.recording().calls[0].request;
  if (!url.endsWith(`/git/ref/heads/${this.short}`)) throw new Error(url);
});

Given("the stand-in test org makes a new repository's first branch only after {int} asks", function (count) {
  this.standin.unsettled = count;
});

Given("the harness's sleep is kept", function () {
  this.slept = [];
  this.pubtest.cleanup(useClock({ sleep: async (s) => { this.slept.push(s); } }));
});

When("I ask how long the harness slept", async function () {
  await this.attempt(() => this.slept);
});

Then("the refusal does not show {string}", function (value) {
  const { refused } = this.pubtest;
  if (!refused) throw new Error("it was not refused");
  if (refused.message.includes(value)) throw new Error(`the refusal shows ${JSON.stringify(value)}: ${JSON.stringify(refused.message)}`);
});
