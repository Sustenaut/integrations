# integrations

The registry of every outside service our code calls, and the check that keeps
it true. This is phase 1 of the integrations service: there is no runtime yet.

An integration is a use, not a provider. GitHub has several plugins, one for
each way we use it, because each has its own token scope, limits and class.

## The registry

`src/integrations/plugins/<provider>.<use>.json` holds one plugin:

| Field | Meaning |
|---|---|
| `id` | `provider.use`, and the file's name |
| `provider`, `use` | Who, and what for |
| `operations` | Each with its `class` and `route` |
| `setup` | The manual steps, in order |
| `detect` | The signatures that show the plugin is used |
| `program` | Optional: the program, or programs, it is called through ([programs](#programs)) |
| `record` | Optional: how its calls are recorded and replayed ([the record block](#the-record-block)) |

`class` is `H` (human-driven), `E` (event-driven), `S` (scheduled) or `M`
(manual setup). `src/integrations/classes.json` gives each class's response and
uptime targets, once, so no plugin can disagree with them. `route` says whether
the call goes through the service (`routed`), is made by a vendor's own action
and only reported (`reported`), or has nothing to log (`none`).

`detect` can hold `hosts`, `env`, `commands`, `actions`, `terraform_providers`,
`files`, `json_keys` and `patterns`. `json_keys` entries are `PATH:KEY`: a JSON
file at that path (a pattern, as for `files`) whose top-level object holds the
key is a use, as pubrules.json's `bitwarden` block is of `bitwarden.secrets`.
A plugin with none is set up by hand only, and every
operation it has must be class `M`.

A file whose name starts with `_` (`plugins/_github.json`) is not a plugin: it holds
record rules that plugins share. The registry, the scan and the JS generator skip it.

An operation may be `repeatable` (a program's run may be tried again) and `local` (it
answers from the machine's own files), and name a `timeout` of its own.

The registry names no consumer. Each repository says what it uses, in its own
`integrations.json`, so a private repository's details stay in that repository.

## A repository's integrations.json

```json
{
  "version": 2,
  "uses": [
    { "plugin": "linear.sync", "paths": ["tools/linear_*.py", "planning/"] }
  ],
  "terraform": [
    { "dir": "infra", "plugins": ["terraform.hetzner"], "runs": ["laptop", "actions"] }
  ],
  "own_hosts": ["example.eu"],
  "other_hosts": [
    { "host": "packages.example.org", "reason": "A download at build time; no account or key" }
  ],
  "other_secrets": [
    { "name": "DEPLOY_KEY", "reason": "An SSH key to our own server" }
  ],
  "exclude": [
    { "path": "tests/fixtures/**", "reason": "Recorded responses" }
  ],
  "outside_caller": [
    { "path": "src/tool.py", "program": "gh", "until": "2027-03-31", "reason": "Not moved onto Caller.run yet" }
  ]
}
```

In `paths`, `**` crosses directories, `*` and `?` do not, and a trailing `/`
means everything under that directory.

A use may name the plugin's `operations` it uses, and `"route": "shim"` when its program is
run by code with no `Caller` (a Rust binary) and only ever reaches a recording through
[`integrations-shim`](#integrations-shim).

**Versions.** A file that names no `version` is version 1. Every reader takes a file through
`consumer.upgrade`, one step a version (`TRANSFORMS`), so a scan reads a file written for
any earlier version; `outside_caller` and `route` are version 2's. `integrations migrate`
writes the working directory's file at the newest version, which a repository's nightly runs when it
moves the scan's pin (`--check` only says whether it would). The step from 1 to 2 replaces
`github.repo-ops`' operation `call`, where a use names it, with the five it became. With
`--except-until 2027-03-31` it also adds an `outside_caller` exception for each program the
repository still runs its own way. The last day an exception may name was 2026-12-31 and is
now 2027-03-31: `migrate` moves an exception that ends on the old day to the new one, so a
repository's nightly renews its own when it moves the scan's pin.

## Required or advisory

Each repository chooses, per integration, by giving a use or a Terraform stack a
`mode`. It is `required` unless it says otherwise.

```json
{ "plugin": "linear.sync", "paths": ["tools/linear_api.py"], "mode": "advisory" }
```

An advisory use is a backup, or an integration being built for a version not
released yet. If it is stale or names no paths, the scan warns, as an annotation
in CI, and passes. A required use in that state fails.

A signature hit that no use covers always fails, whatever the modes: code reaching
a provider must be declared, even if only as advisory for those paths.

`mode` will also drive runtime health once the service runs (phase 5): a required
integration being down makes the service unhealthy, and an advisory one being down
only alerts. Nothing reads it for that yet.

## The scan

```sh
bin/integrations scan PATH             # compare PATH with its integrations.json
bin/integrations scan --suggest PATH   # print a first integrations.json
```

It fails, exit code 1, listing `file:line` for each:

- **undeclared:** a signature is found, and no plugin holding it is declared for
  that file. Where several plugins share a signature, any of them will do.
- **stale:** a required use's path holds no signature of its plugin, or a plugin
  that has signatures names no paths.
- **unregistered:** something that may be a provider the registry does not know:
  a URL in code on a host no plugin names, a workflow secret no plugin names, or
  a Terraform provider no plugin names. Register it, or list it in
  `integrations.json` with a reason.

- **outside Caller.run:** a program some plugin declares is run by `subprocess` (or `os`,
  `asyncio`), `child_process` or `Command::new`, not through [`Caller.run`](#programs). It
  passes where a use says `"route": "shim"`; where `outside_caller` excepts that program in
  that file (one file, not a pattern) until a day not yet past, which is 2027-03-31 at the latest; and in the named
  exceptions (`program-exceptions.json`): integrations' own transports, pubtest's stand-ins
  and its record-branch. A suite's own files (`tests/`, `*.steps.*`) are not looked at, and
  neither is an argv the call doesn't write out. An exception that covers nothing is stale.

Exit code 2 means it could not compare: no `integrations.json`, or a bad one.

A call through a `Caller` also counts, by the plugin id it is given: `caller.call`,
`caller.fetch` or `caller.opener` with a registered plugin as a string. This is how a call
made by a library's code is seen, where the repository holds no URL, command or variable.
An id held in a constant is not read.

It reads code and configuration, not prose: Markdown, lock files and comment
lines are skipped.

## Shared packages

An integration is counted in the repository whose code makes the call. A package
or reusable workflow declares its own uses, and the repositories that consume it
do not declare them again. This library's clients are the exception: importing one
is how a repository makes that call, so it declares the plugin. This is also what the scan can see, since it reads
only the repository it is given.

## In CI

```yaml
name: integrations

on:
  pull_request:
  merge_group:
  push: { branches: [main] }

permissions:
  contents: read

jobs:
  integrations:
    uses: Sustenaut/integrations/.github/workflows/scan.yml@<commit of vX.Y.Z> # vX.Y.Z
```

Pin a release, by its tag's commit with the version in a comment, as any other
reusable workflow: the pubrules nightly then moves the pin to each new release,
in the same pull request as the repository's other pins. A pin to a commit of
`main` (`# main`) is moved to the latest release by the next nightly.

The scan runs on GitHub's `ubuntu-latest` unless the caller names other
runners, such as a self-hosted runner scale set, with
`with: { runs-on: my-runners }`; it needs git and Python 3 there.

## The library

A program calls an outside service through a client here. Every client makes
its calls through one `Caller`, which writes one record per call.

```python
from integrations.calls import Caller, read_modes
from integrations.clients.github_app_token import AppToken
from integrations.clients.github_edit_pr import Change, EditPullRequests

caller = Caller("my-repo", "web", modes=read_modes(Path(".")))
token = AppToken(caller, client_id, private_key, installation_id)  # the app's client id, the JWT's issuer
pulls = EditPullRequests(caller, token, "owner/name")
url = pulls.propose(stem="edit/card-", changes=[Change("a.md", old, new)], title=title, body=body)
```

A repository that imports a client declares that plugin in its `integrations.json`,
so its mode and paths are still its own: an import of a client is the plugin's
signature. Each client module has a fake with the same methods, for a program's tests, and a
`check()` that says whether the plugin works now. `health()` turns checks into
what mode means: a required plugin that fails makes a service unhealthy, and an
advisory one only alerts.

A record, described by `schemas/call-record.schema.json`, says who called what,
how long it took and how it ended. It holds no body, full URL, token or personal
data. It goes to the `Caller`'s sink, which keeps nothing by default;
`JsonlSink` writes a file.

A `Caller` given no `transport` calls through `transports.current_transport()`, looked up
at each call: the network, unless a test harness installed a cassette
([record and replay](#record-and-replay)). A transport given to it still wins.

An operation's class sets its timeout and tries. A call is tried again only when
nothing answered or the provider asked for it (429, 502, 503, 504), and only if it
is safe to repeat. Between tries it waits a random time up to 2**n seconds (full
jitter, so callers that failed together don't retry together), or what a 429's or
503's `Retry-After` says (seconds or a date), up to the class's timeout. A call never
runs past its class's timeout times its tries, waits included: a try that wouldn't
fit isn't started, and the last one gets only the time left. A provider's refusal comes back to the client. No answer, or a
failure, raises `Unavailable`, whatever the mode: a failure is never swallowed.

### From JavaScript

`clients/js/caller.js` is the same `Caller` for Node 22 and Cloudflare Workers, with no
dependencies: the same classes, timeouts, retries and records, with `Unavailable`,
`Refused`, `note()` and `forRepo()`. It is generated (`npm run generate` in `clients/js`)
from `clients/js/src/caller.js` and the tables `calls.py` reads, `classes.json` and
`plugins/*.json`, and CI fails when the committed file differs. The JSON vectors in
`tests/vectors/` run on both callers.

```js
import { Caller, StorageSink } from "@sustenaut/integrations/caller.js";

const sink = new StorageSink({ "my-repo": "my_project" }, {
  sender: "my-app", url: "https://storage.sustenaut.eu", tokenFile: "/var/run/secrets/storage/token", start: true,
});
const caller = new Caller("my-repo", "web", { sink });
const answer = await caller.call("github.repo-ops", "check-push",
  { method: "GET", url: `https://api.github.com/repos/${repo}`, headers: { Authorization: `Bearer ${token}` } });
if (!answer.ok || !answer.json().permissions?.push) throw new Error("no push");
```

`StorageSink` writes the same Avro files as `storage_sink.py`, to the storage service
(`url` with `token` or `tokenFile`, read for each request) or, in the storage Worker, to
its R2 binding (`bucket` and `prefix`). A Worker has no background timer, so the write
that finds a file overdue sends it; give it the request's `waitUntil`
(`sink.waitUntil = (p) => ctx.waitUntil(p)`) so the answer doesn't wait on storage. In
Node, `start: true` also sends every two minutes. `MemorySink` and `NullSink` are there
too; a test's recorded answers come from `Cassette` in `transports.js` (below).

`clients/js/storage.js` is the storage service's client on that `Caller`, and
`integrations.clients.storage` the same in Python: one tenant's files (upload, get, and a
list across every page, filtered by `subject`), named heads (get, move with `If-Match`,
log) and buffers (put, get, delete, list). Each call is plugin `storage.api`: `read` and
`write` for an app (class H), `buffer` for scheduled buffer work (S). It takes `baseUrl`,
`tenant`, `token` or `tokenFile` (read for each request), `caller`, `requestId` (sent as
`X-Request-Id`) and `userAgent`. Storage saying no is a `StorageError` (`NotFound` for a
404) with its `status` and `error`; failing or not answering is `StorageUnavailable`.

```js
import { Storage } from "@sustenaut/integrations/storage.js";

const storage = new Storage({ tenant: "my-tenant", tokenFile: "/var/run/secrets/storage/token", caller });
const { id } = await storage.uploadFile(bytes, { name: "offer.pdf", subject: "card-42" });
const files = await storage.listFiles({ subject: "card-42" });
```

Both are generated from Sustenaut/storage's `openapi.json`, vendored in
`openapi/storage.json` at the commit `openapi/storage.lock.json` pins with its SHA-256.
`npm run generate` stops when the file isn't that one, and the `clients` check fails when
`storage.js` or `src/integrations/clients/storage_routes.py` differ from what it gives.
`storage-spec.yml` checks, weekly or by hand, that the vendored file is the pinned commit's
and says when storage's main has a newer one. To move to it: vendor the file, update the
lock's `commit` and `sha256`, and run `npm run generate`. The JSON vectors in
`tests/vectors/storage/` run on both clients.

Code on Cloudflare (a Worker, a Pages Function) has no process that lives two
minutes, so it sends its records to `workers/call-log`, a Durable Object per sender:
`CallLogSink` keeps a request's records and `send()`s them in one call, which the request
hands to `waitUntil`. The object keeps each record in its own durable storage at once, and
on its alarm, every two minutes whether or not anything came, writes the sender's Avro file
(records and report, as `StorageSink`'s) into its buffer tenant in storage's R2 bucket. So
nothing waits in a Worker's memory, and a quiet sender still reports. `SENDERS` in its
`wrangler.toml` is the fixed map from each sender to its dataset; an instance writes only
its own tenant's `inbox/`. A Worker or Pages project binds it with a `durable_objects`
binding naming `script_name = "call-log"`; `.github/workflows/call-log.yml` deploys it.

There is no npm release: depend on a release's tag, as with pubpr.

```json
"dependencies": { "@sustenaut/integrations": "github:Sustenaut/integrations#vX.Y.Z" }
```

A shell script posts to Slack with a command, which takes the token from
`SLACK_TOKEN`, never from the command line:

```sh
integrations slack post --channel "$USER_ID" --text "the nightly finished"
```

A person uploads to storage from their own machine with a token of their own, which this
signs them in for, at auth.sustenaut.eu's team sign-in, and prints alone on standard output:

```sh
export SOURCES_TOKEN="$(integrations storage-token)"
```

The first time it opens a browser (`--device` prints an address to open elsewhere instead, as
over ssh). Until the session ends, a day after signing in, it only refreshes. The token lasts
five minutes and is for storage alone. What is kept is the session's refresh token, in
`$XDG_STATE_HOME/integrations/storage-sign-in.json`, which only its owner may read (a file
anyone else could read is refused); `--sign-out` ends the session and removes it.
`--no-sign-in` fails, with 2, where there is no session. Its calls are plugin `auth.sign-in`.

`integrations engine-token` does the same for the convergence engine, with the sign-in's client
`convergence-cli` and a session of its own (`engine-sign-in.json`): its token carries the person's
roles on sustenaut.eu, and a member of a gate's group reads that gate with it. A program of the
person's (`pubdoc approve`) gets those tokens from `storage_token.access_token(caller, ENGINE)`,
signing them in when needed, without printing them.

A service that is sent a person's token checks it with `integrations.team_realm` (the `team-realm`
extra): `TeamRealm(caller, issuer=…, audience=…, client=…).person(authorization)` is the person,
with their email, their id and their roles (`access`), or raises `TokenRefused`, with the status to
answer and the reason. It reads the realm's public keys, the JWKS at
`<issuer>/protocol/openid-connect/certs`, as operation `keys` of `auth.sign-in`
(`SignIn(caller, client, issuer).keys()` reads them alone) and reuses them for an hour. What it
answers to each kind of token is `tests/vectors/team-realm/tokens.json`.

Install it from PyPI, where its distribution is `pubint` (PyPI's `integrations` is another
project; `import integrations` and the `integrations` command keep their names), pinned by version
and hash:

```
pubint[github-app]==0.20.0
```

Each release also carries the same wheel, `pubint-X.Y.Z-py3-none-any.whl`, for pins by URL.

### Programs

A command-line program is an integration like an HTTP provider: code runs it through the
`Caller`, so the run is recorded, tried again by policy, seen by the scan, and recorded and
replayed in the same cassettes.

```python
result = caller.run("github.repo-ops", "settings-read", ["gh", "api", "-X", "GET", f"repos/{repo}/rulesets"])
result.exit, result.stdout, result.stderr   # bytes; .text(), .error_text() and .json() read them
```

```js
const result = await caller.run("github.repo-ops", "settings-read", ["gh", "api", "-X", "GET", `repos/${repo}/rulesets`]);
```

`run(plugin, operation, argv, *, input=None, env=None, cwd=None, secret_input=False,
refused=None)` (in JS the options are one object, `secretInput` among them) writes one call
record, whose `status` is the exit: `ok` on 0, `refused` on any other, which comes back for
the client to read, and `unavailable` when it is not installed or did not finish in time,
which raises `Unavailable`. It is tried again only when the operation is `repeatable`, and
only when it ran out of time or its exit is one the plugin names as transient. No shell is
used, argv[0] is looked up on PATH in one place (`Programs`), and the environment is the
process's own with `env` over it. An argument that is a secret's value raises
`SecretInArgv`, and runs nothing: the value of a variable any plugin's `record.secret.env`
names (so `gh secret set X --body "$BWS_ACCESS_TOKEN"` is refused), of a secret input, or,
recording, a secret the recorder has seen, in this process or another of the scenario's.

A plugin's `program` says which argv is which operation:

| Field | Meaning |
|---|---|
| `name` | The program. It is one plugin's |
| `options` | Patterns of leading options, skipped before an operation is looked for |
| `operations` | Rows, the first that matches deciding: `argv` (a pattern, or several), `operation`, and maybe `timeout` (in place of the operation's), `secret_input` and `input` (that it reads standard input: `true`, or the argv patterns that do) |
| `transient` | The failures another try may not meet: `exits`, and a pattern for `stderr` |
| `unreachable` | What it answers when its provider can't be reached (`exit`, `stdout`, `stderr`), for [faults](#record-and-replay) |

A pattern is matched an argument at a time: `*` is any text in one, `(a|b)` either, `**` any
arguments, and so is a last `*`. An argv no row matches, or that is another operation than
the one named, raises `UndeclaredProgram` and runs nothing. `gh` is `github.repo-ops`',
`bws` `bitwarden.secrets`', `gcloud` `google.cloud`'s, `kubectl`, `k3s` and `ssh`
`k8s.cluster`'s, `dig` `dns.lookup`'s, and `git`, `cargo`, `npm`, `pip`, `uv`, `kustomize` and `codespell`
`local.tools`'. The last three plugins are found in code by their id (`"local.tools"`), not
by a command's name, so a shell line of `git` is no use to declare.

A row's `also` names other operations a caller may say such an argv is; a shim takes the
row's own.

`integrations.clients.links` is `web.links`': `Links(caller).resolve(url)` says whether a link a
document cites answers, any https host, with a HEAD and then a GET when the host refuses HEAD.
It reads only the status, and sends no token or cookie. `FakeLinks` answers from a map of URL to
status. `codespell` is a local operation of `local.tools`: a replay runs it for real, and
misspellings are its exit 65, which comes back as a refusal to read.

`integrations.clients.crates_io` is `crates-io.publish`'s `versions` operation:
`CratesIo(caller).latest(name)` is a crate's newest stable release on crates.io (its newest
release when it has only pre-releases), read from the public API with a User-Agent and no
token, or None when crates.io has no such crate. No answer, a 429 or a 5xx raises
`Unavailable` after every try, so "no such crate" and "could not ask" stay apart; any other
answer that is not a crate raises `Refused`. `FakeCratesIo` answers from a map of crate to version.

`integrations.clients.registries` is the `release` and `archive` operations of `npm.publish`,
`pypi.publish` and `crates-io.publish`: `Registries(caller).release("npm", name, version)` is what
the registry says of one release (its files with their addresses, hashes and sizes, and the
registry's own JSON), or None when there is no such release; an answer about another release is
`Refused`. `.archive("npm", url, hashes, limit)` is a file's bytes, only from that registry's own
host with no redirect followed, only when they have one of the hashes (a lock's, sha256 or
stronger; of several kinds the strongest decides) and no more of them than `limit`. A User-Agent
and no token; `Unavailable` and `Refused` as for `CratesIo`. `FakeRegistries` answers from a list
of releases and a map of address to bytes, by the same rules.

`Registries.provenance(release, file, data)` is where a file's publisher says it was built from,
as npm and PyPI keep it: a repository and a commit, or None. It must name these bytes. Its
signature is not checked, so hold the files to that commit before believing it.

`integrations.clients.oss_rebuild` is `google.oss-rebuild`: `OssRebuild(caller).of("npm", name,
version, file, data)` is what Google's OSS Rebuild built the same archive from again (a repository,
a commit, and `covers(path)`, false for what the build's definition set aside), or None when it has
no statement of it. One that isn't signed with its published key, or isn't about these bytes, is
`Refused`. Both need `pubint[evidence]`. `FakeOssRebuild` answers from a map.

`integrations.clients.public_git` reads public repositories with git, no sign-in and nothing
checked out: `PublicGit(caller, folder).open(address(text))` has `refs`, `on(commit)` (the branches
and tags whose history has it: GitHub also answers for a fork's commits), `files(commit)` (paths
and blob ids) and `read(commit, path)`. Only https addresses on github.com, gitlab.com and
codeberg.org are taken, a redirect included, and git gets none of this machine's configuration,
credentials or `GIT_*` variables but those that name the certificates it trusts. `FakePublicGit` answers from commits given as files.

`integrations.clients.osv` is `osv.audit`'s `query` and `advisory` operations:
`Osv(caller).advisories([(ecosystem, name, version), ...])` asks OSV's public `querybatch`
which advisories affect each locked version (ecosystems `npm`, `crates`, `pypi`), reads each
advisory once, and returns one `Advisory` per advisory and package asked about, with its
affected ranges, aliases and `source`: `ghsa-reviewed`, `rustsec`, `pysec` or `other`.
`Advisory.entry()` is an entry of pubfleet's `floors --propose` input; which sources may
propose a floor is the caller's rule. A User-Agent and no token. No answer, a 429 or a 5xx
raises `Unavailable` after every try; any other answer OSV does not document raises
`Refused`. An advisory its database withdrew carries OSV's time on `Advisory.withdrawn`,
and `Osv(caller).withdrawn(ids)` says which of these advisories were withdrawn, with when.
`FakeOsv` answers from a list of advisories and the versions they affect. Its
scenarios' answers are hand-written from OSV's documented API until a real exchange is
recorded from a laptop (api.osv.dev is not reachable from cloud sessions).

`integrations.clients.exit` is `net.exit`': `Exits(caller).egress(node)` is the egress
through the exit node a project has attached, so a checker's request leaves from that
node's address and not the runner's (a host that refuses a datacenter's address answers
a home one). Which node is the project's own configuration, never this code's. The job
that uses it joins the tailnet and runs tailscaled in userspace networking with its
outbound HTTP proxy; `egress()` asks the local tailscaled (`tailscale status --json`, a
local operation, never recorded) whether the node is online, offers an exit and is the
exit in use, and raises `ExitUnavailable` with the reason when not. A `Request` with a
`proxy` goes through it: `Links(caller, egress=egress)` sends each request so. `FakeExit`
answers from a map of node to None, or the reason it can't be used.

`integrations.clients.gh` is gh's, every value on standard input, gh set to print the same
wherever it runs. `gh_api(caller, method, path, body=None, *, operation=None)` is
settings-read for a GET, else settings-write, or the operation a caller says a GET is
(`release-read` for a release, `repo-read` for a repository's contents); any other is
refused. `gh_set(caller, kind, name, repo, value, env=None, *, org=None, store=True)` sets a
secret or variable in a repository, its environment, or (`repo` None) an organization; with
`store=False` gh sets nothing, and the secret comes back sealed (`--no-store`).

**Local operations** (`git ls-files`, `cargo metadata --no-deps`) answer from the scenario's
own files. They go through `Caller.run` like any other, and faults apply to them, but no
cassette holds them: a replay runs them for real with the network shut
(`CARGO_NET_OFFLINE`, `npm_config_offline`, `UV_OFFLINE`, `PIP_NO_INDEX`, the proxy variables
at an address nothing listens on, git allowed local paths only), so one that does reach out
fails. What resolves against a registry or a remote (`npm update --package-lock-only`,
`uv pip compile`, `git ls-remote`) is recorded. A recording against the test org pushes,
fetches and lists only its own repositories: a `git push`, `fetch` or `ls-remote` whose remote
(its URL, or a remote's name read from git's configuration) is a GitHub repository of another
owner, such as an `o/r` nothing mapped, raises `OutsideTestOrg` and is not made. With no
repository named, a push is held to the test org (`INTEGRATIONS_TEST_ORG`, else `SustenautTest`).

#### integrations-shim

For a program our code runs without a `Caller` (a Rust binary, a Makefile), a harness links
`integrations-shim` (a console script, and an npm bin) under each program's name in a
directory first on PATH. It finds its operation by its name and arguments and calls
`current_transport()`: replaying, the cassette answers; recording, the real program runs,
found on PATH without the shims. An undeclared argv fails (exit 70), as does a shim in live
mode: production has none. A caller never runs a shim: `Programs` leaves a shim's directory
out of PATH, for what it runs too.

Each shim is a process of its own, so a harness sets `INTEGRATIONS_SHARED` to a directory
it makes for the scenario: its processes, in either language, share there which recorded
calls are answered, the values bound, how often a fault was met and, recording, the calls and
placeholders so far. A secret is in it only as its length and a salted hash, with which the
leak check finds it in what a later process would write. The salt lies beside the hashes, so
the directory is as private as the secrets: a harness makes one for each scenario, a
temporary directory only its user can read (mode 700), removes it when the scenario closes,
and never shares it between scenarios that run in parallel. pubtest does so from 0.6.0. A shim adds what it replayed to
`INTEGRATIONS_CASSETTE_REPORT` (`write_report()`); `child_reports()` reads them, and
`Cassette.close(reports, cassette)` merges them before it looks for calls never made.

### Record and replay

`integrations.transports` (and `clients/js/transports.js`, exported as
`@sustenaut/integrations/transports.js`) holds the transports a test runs its calls on:

- `Cassette(path, plugins=registry)` answers from a recording. A request finds its recorded
  call by plugin, operation, method, URL (scheme and host included, the query sorted) and
  body (by the plugin's `match`), all normalised by the plugin's record rules, and is
  answered by the first such call not answered yet; a program call by plugin, operation, argv,
  input and the variables of `record.env`, and `run()` answers it. A call it has no recording of raises
  `NoSnapshot`, whose message names the scenario, the call, the nearest recorded call and
  how they differ, and ends `record it: pubtest record "<scenario>"`. `unused()` lists the
  recorded calls never made, and `close()` raises `UnusedCalls` for them (only a warning in
  record mode). It reads the old `{"responses": {"METHOD URL": answer}}` files and the shared
  vectors too.
- `Recorder(inner, path, plugins=registry, scenario=..., names=...)` sends through `inner`,
  keeps every call in order with its time, and `save()` writes the cassette. `names`, and
  `INTEGRATIONS_NAMES` as it is when the recording is written (a JSON object from each real
  name to the scenario's), are written as the scenario's names wherever one is a whole word,
  so a recording made in the GitHub test org (`SustenautTest/rec-pubpr-…-1`) says `o/r`.
- `Faulty(inner, rules, advance=...)` makes calls fail on purpose. A rule is
  `{"match": "PLUGIN[ OPERATION][ METHOD PATH]", "nth": "*"|"first"|N|"after N", "effect": ...}`,
  PATH a pattern in which `*` is anything, and the effect `no-answer`, `status N` (with the
  rule's `body` and `headers`), `slow S` (advances the test's clock, `advance(S)`, and never
  sleeps; past the call's timeout it is no answer), `malformed` (half the body, then text
  no parser reads) or `then-recorded` (passes through). The first rule that matches a call
  and whose `nth` it is decides. A rule's PLUGIN is also every plugin under it, before a
  dot: `github` is every `github.*` plugin.
  A program call meets the rules without METHOD PATH: `no-answer` is its program's
  `unreachable` answer, `status N` an exit of 1 saying `HTTP N`, `malformed` half its output. A `gh api` run meets a
  `status N` with a METHOD PATH too, and is what gh makes of it: an exit of 1, the body on stdout and
  `gh: MESSAGE (HTTP N)` on stderr; N under 400, or an option that shapes what gh prints (`--jq`,
  `--template`, `--paginate`), raises `FaultCannotApply`.
  A rule of one program says `"program": "gh"`, and maybe `"argv": "api -X PUT *"`, and may
  have the effects `not-installed`, `timeout` and `exit N` (with the rule's `stdout` and
  `stderr`).
  A rule says the scenario's names (`repos/o/r/...`) in both modes: a call's path and
  arguments are read with the test org's names as the scenario's (INTEGRATIONS_NAMES, and a
  `Recorder`'s own), whatever transport is under `Faulty`, so a fault holds while recording
  and the real call is never made.
- `use(transport)` installs a transport for the code it wraps: a context manager in Python
  (per context, a `ContextVar`), a function returning `restore()` in JS. Only test harnesses
  call it.
- `use_clock(clock=, sleep=, random=)` (`useClock({ clock, sleep, random })` in JS) is the
  clock, sleep and jitter a `Caller` given none of them uses, looked up at each call, so a
  harness reaches a `Caller` made before it; each one not given stays as it was.
- `Cassette.report()` says what was replayed (`calls`, the indices `used`, `sent`,
  `answered`), and `cassette_reports()` (`cassetteReports()`) gives it, with the
  `INTEGRATIONS_CASSETTE` it was given (`cassette`), for every cassette `current_transport()`
  made in this process: what a harness's exit hook writes for the programs it runs.
- `promote(path)` accepts a cassette's recording: it becomes the baseline.

There is no `Replay` or `Recording` any more: `Cassette` and `Recorder` from
`integrations.transports` (or `transports.js`) take their place, and `Cassette` still reads
the old `{"responses": ...}` files.

**Where cassettes go.** A cassette is written (`Recorder.save()`, `promote()`,
`write_cassette()`), and a cassette the environment names is read, only at a path that
resolves, symlinks followed, inside the cassettes directory; anything else raises
`CassettePathError` (a `ValueError`; in JS an `Error` of that name) before a byte is read
or written. The cassettes directory is `INTEGRATIONS_CASSETTES` when it is set, else the
directory holding `INTEGRATIONS_CASSETTE` when that is set, else the directory of the path
given: to the `Recorder` when it is made, or to `promote()` and `write_cassette()`. So
`../outside.json` climbing out of `INTEGRATIONS_CASSETTES`, or a cassette that is a symlink
out of its directory, is refused. `cassettes_dir()` (`cassettesDir()`) says which
directory that is, and `cassette_path(path)` (`cassettePath()`) checks a path against it.

#### Modes and the guard

`current_transport()` (`currentTransport()` in JS) is the transport `use()` installed, else
the one `INTEGRATIONS_MODE` picks:

| `INTEGRATIONS_MODE` | Transport |
|---|---|
| `live`, or unset | `Network()`, which runs programs too; `globalThis.fetch` and `runProgram` in JS |
| `replay` | `Cassette(INTEGRATIONS_CASSETTE)` |
| `record` | `Recorder(Network(), INTEGRATIONS_CASSETTE)`, saved when the process exits |

With `INTEGRATIONS_FAULTS` set, a JSON list of `Faulty`'s rules, that transport is under
`Faulty` with them, so a harness's faults reach the programs it runs; each process counts
its own calls for `nth`. It too needs `PUBTEST_RUN`, and a list that is no list of rules,
or names an effect that is not one, is refused when the transport is made.

`INTEGRATIONS_CASSETTE` is a file path: it is how a child process, a command line a scenario
runs, learns its cassette. `INTEGRATIONS_CASSETTES`, when set, is the directory every
cassette must resolve inside, `INTEGRATIONS_CASSETTE` included. A mode other than `live` needs `PUBTEST_RUN` set, which only a
test harness sets: without it `current_transport()`, and every `Caller.call`, whatever
transport it was given, raise `ModeError`, so a pod misconfigured into replay can't answer
from cassettes. Another mode, or one with no `INTEGRATIONS_CASSETTE`, is refused the same way.

#### The cassette format

One file per scenario, `integrations.cassette/1`:

```json
{
  "format": "integrations.cassette/1",
  "scenario": "<feature file>: <scenario title>[ #<row>]",
  "current": {
    "recorded": {"at": "2026-11-19T09:00:00Z", "integrations": "0.16.0", "consumer": "<repo>@<sha>"},
    "volatile": {"⟦integrations:sha:1⟧": {"kind": "sha", "first": "calls.0.response.body.object.sha"}},
    "calls": [{"kind": "http", "plugin": "github.edit-pr", "operation": "read",
               "request": {"method": "GET", "url": "https://api.github.com/repos/o/r/git/ref/heads/main",
                           "headers": {}, "body": null},
               "response": {"status": 200, "headers": {"ETag": "⟦integrations:header:1⟧"},
                            "body": {"json": {"object": {"sha": "⟦integrations:sha:1⟧"}}}},
               "elapsed_ms": 40}]
  },
  "baseline": null
}
```

A body is `{"json": ...}`, `{"text": ...}`, `{"base64": ...}` or null; a request body over
64 KiB is `{"sha256": ..., "length": N}` and matched by that, while an answer's body is
always kept. An answer that never came is `{"status": null, "error": "no answer: ..."}`.

A program call sits in the same list, in order with the others:

```json
{"kind": "program", "plugin": "github.repo-ops", "operation": "settings-read",
 "request": {"argv": ["gh", "api", "-X", "GET", "repos/o/r/rulesets"], "input": null,
             "env": {"GH_REPO": "o/r", "GH_TOKEN": "present", "GITHUB_TOKEN": "absent"}},
 "result": {"exit": 0, "stdout": {"json": [{"id": "⟦integrations:id:1⟧", "name": "main"}]}, "stderr": {"text": ""}},
 "elapsed_ms": 640}
```

Its names and record rules apply to argv, input and output alike. `env` holds the variables
of `record.env`, which are matched, and those of `record.secret.env` as `present` or
`absent`, which are not. A secret input is `{"text": "⟦integrations:secret⟧"}`, and matches
whatever is sent in its place. A run that was stopped is `{"exit": null, "error": "timeout"}`
or `"not installed"`. The directory it ran in is not recorded.

**Placeholders.** Each cassette has one map from real values to placeholders, applied to
requests and answers alike: a volatile value (by JSON path, header, or a kind's regex) is
written `⟦integrations:KIND:N⟧`, the same placeholder wherever the same value is, and a
different one for every other value. `volatile` lists them, with where each was first seen;
it never holds a real value. On replay each placeholder is answered as a stand-in made from
its name, of its kind's shape: a 40-hex sha, an ISO or HTTP date, a ten-digit id, a
`ghs_` token. A stand-in the code sends back is read as its placeholder again, so a sha one
call answers and the next sends still matches. Replayed stand-in dates are in the year
2000, so one is never mistaken for a real date. A volatile value first seen in a request is
one the code made itself: on replay its placeholder matches the first value of its kind the
code sends there, and from then on is that value, in the answers that echo it and in what
the code must send again, as one map, both ways. A value that is already another
placeholder's matches none. A name the Recorder writes may be a label,
`⟦integrations:commit:L⟧` (GitHub's test steps' commit labels, below): replayed as itself,
never loose, and kept as it is where the cassette's map holds it. Real text holding
`⟦integrations:` is written
`⟦integrations:escape⟧`, and replayed as it was.

**Secrets.** A recording never holds a secret's value: secret headers (and
`Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie` for every plugin) are
dropped, secret query parameters, form fields and JSON paths replaced (`⟦integrations:secret⟧` in a
request, `⟦integrations:secret:N⟧` in an answer, replayed as a token). `save()` then looks
for every secret value it saw, of four characters or more, anywhere in what it would write,
and raises `SecretInRecording` without writing anything when one is there.

**The baseline.** `current` is what replay uses. `baseline` is the last accepted
recording: a re-record never overwrites it, and accepting a recording moves it.
`Recorder.save()` into an existing cassette writes the new recording as the candidate,
`current`, and keeps the file's previous `current` as `baseline` unless it already has
one; `promote(path)` (a later `pubtest record --accept`) makes `current` the baseline.
So when the data repository's pull request with a re-record merges, `baseline` still holds
the recording accepted before it, which is what a drift check compares a live answer with.

#### The record block

A plugin's optional `record` says how its calls are recorded:

| Field | Meaning |
|---|---|
| `extends` | A shared file, `"_github"` for `plugins/_github.json`, whose rules these are merged over: lists joined, objects merged, the rest replaced. Only the record block extends |
| `keep_headers` | The headers kept, of requests and answers; every other is dropped |
| `volatile` | `headers`, `json` (JSONPath-lite: `$.a.b`, `$..key`, `$.a[*].b`, `$.a.*`) and `values` (a regex per kind, for a value anywhere) |
| `secret` | `headers` dropped, `json` paths, `query` parameters and `form` fields (of a form body, `name=value&...`) replaced, `env` variables written as present or absent |
| `env` | The variables a program call's recording keeps, and is matched by |
| `match` | `url` (`scheme+host+path+sorted-query`), `body` (`json`, compared as parsed JSON after normalising, or `text`, exact) and `graphql` (`query-name+variables`: the operation's name and its variables) |
| `customers` | The set of test customers recordings are made with, such as `github.test` |

`registry.record(plugin_id)` gives a plugin's rules merged, every field there; a plugin
without a block gets the defaults. `_github.json` holds GitHub's, which `github.app-token`,
`github.edit-pr`, `github.board-read` and `github.repo-ops` extend. `clients/js/generate.mjs`
writes the record blocks into `clients/js/transports.js`, so both languages record by the
same rules; the vectors in `tests/vectors/cassettes/` run on both.

#### Caller.fetch and Caller.opener

Code that takes a `fetch` in place of making its own requests, such as pubpr's
`propose({ fetch })`, works unchanged through a `Caller`:

```js
const result = await propose({ repo, branch, title, changes, token, fetch: caller.fetch("github.edit-pr", "open-pr") });
```

Each request is `caller.call` with that plugin and operation: its policy, retries, record
and the current transport. It answers a `Response` (`status`, `ok`, `headers.get`, `text()`,
`json()`, `arrayBuffer()`); a refusal is its answer, and no answer throws a `TypeError`, as
`fetch` does, with the `Unavailable` as its `cause`.

`Caller.opener(plugin, operation, *, refused=None, repeatable=False)` is Python's:
`open(method, url, headers=None, body=None) -> Response`, `body` bytes or text. No answer
raises `Unavailable`.

#### GitHub's test steps

`integrations.testing` is an opt-in pytest plugin (the `pytest11` entry point
`integrations.testing`), inert unless a suite sets `integrations_testing = true` in its
pytest.ini or lists `pytest_plugins = ["integrations.testing.github"]`. For Node,
`@sustenaut/integrations/testing/github.js` exports the same steps as a test customer,
`github`, for pubtest's `register(api, { customers: [github] })` (pubtest 0.3 or later).

| Step | Recording (`INTEGRATIONS_MODE=record`) | Replaying |
|---|---|---|
| `Given the GitHub repository "o/r" holds:` + a JSON object from each file's path to its text | Makes the private repository `rec-<consumer>-<run>-<process>-<n>` in the test org holding exactly those files, in one commit on its default branch (`{}`: an empty repository), labelled `start` | Registers `o/r` under its own name, and its commit `start` |
| `Given someone else pushes to "BRANCH" of "o/r":` + each file's path to its new text, or `null` to delete it | A real commit on BRANCH (made from the default branch when there is none), so the code under test meets the race for real | Nothing: the cassette holds what the code met |
| `Given someone else pushes to "BRANCH" of "o/r" as commit "L":` + the same | The same commit, labelled `L` | Registers the label `L` |

| `Given the GitHub repository "o/r" is:` + a JSON document of what the repository is | The repository made with its files, then made to be the rest, and read back: a difference fails the step | Registers `o/r`, and its commit `start`, as `holds:` does |

**A declared repository.** `is:` takes one document, every key optional:

```json
{"files": {"PATH": "text"},
 "settings": {"visibility": "public", "archived": false, "default_branch": "main"},
 "variables": {"NAME": "value"},
 "secrets": ["NAME"],
 "environments": {"ENV": {"variables": {"NAME": "value"}, "secrets": ["NAME"], "branches": ["main"]}},
 "rulesets": [{"name": "main", "target": "branch", "enforcement": "active", "rules": [{"type": "deletion"}]}],
 "checks": [{"ref": "main", "name": "ci / passed", "status": "completed", "conclusion": "success"}],
 "statuses": [{"ref": "main", "context": "deploy", "state": "success"}],
 "pulls": [{"head": "topic", "base": "main", "title": "Topic", "files": {"PATH": "text"}, "state": "open"}],
 "releases": [{"tag": "v1.2.3", "prerelease": false, "assets": {"NAME": "text"}}],
 "tags": [{"name": "v0.1.0", "ref": "main"}]}
```

A ruleset is the body `POST /repos/{o}/{r}/rulesets` takes. An environment's `branches` are
the branches it deploys from: `"protected"` for protected branches alone, or a list of branch
name patterns; without it, any branch. A commit is named by a ref (a
branch or a tag), never a sha. A secret holds a dummy value, sealed to the repository's (or
the environment's) public key: PyNaCl in Python (`integrations[testing]`), libsodium-wrappers
in Node (an optional peer). A pull's files are committed on its head branch, made from its
base, and it needs some: GitHub opens no pull request whose head branch has no commits of
its own. Its state is `open`, `closed` or `merged`.

Recording, the repository is made in this order, through the steps' own calls, none of them
recorded: its files; its settings but `archived`; variables, environments and secrets;
rulesets; then pulls, tags, checks, statuses and releases; and `archived` last. One that
declares rulesets or environments is made public, as GitHub has neither on a private
repository on the free plan (declaring it private as well is refused). Its variables and
secrets go in `INTEGRATIONS_SEEDED`, so a listing of them keeps them (below). Then it is
read back with plain GETs of its own, field by field, tried again a second later up to five
times for what GitHub has not settled, and any difference left fails the step, naming each.
A ruleset's read-back holds what was declared, and may hold more (GitHub's own fields).
`archived` comes last because an archived repository takes no change; deleting one still
works, so the scenario's end and the janitor remove it as any other.
Replaying, nothing is called. A document that is not of this shape is refused in both modes.

`settings` also takes `allow_auto_merge` (true or false), `vulnerability_alerts` (true or
false), `security_and_analysis` (`{"secret_scanning": "enabled", "secret_scanning_push_protection":
"disabled"}`), `fork_of` and `renamed_from`. Secret scanning on a private repository needs
GitHub Advanced Security, so declaring it makes the repository public too, as rulesets and
environments do. `"fork_of": "OWNER/REPO"` makes the repository a fork of that public
repository, outside the test org, under its `rec-*` name, its default branch only, waiting
until GitHub has made it (a fork comes after its 202), with the document's files committed on
top. GitHub makes one fork of a repository in an org, so a fork of one the test org has a
fork of already is refused at once, naming that fork. `"renamed_from": "o/OLD"` makes it under a `rec-*` name of its own first, then renames
it, and maps that old name to `o/OLD` too, so the code under test may call either. A
repository is a fork or renamed, not both. The read-back checks both: the fork's parent, and
the old name leading to the new one.

| Step | Recording | Replaying |
|---|---|---|
| `Then the GitHub repository "o/r" is now:` + a part of the document | The repository read back against only the fields it names, each real name in what is read written as the scenario's | The same reads, answered by the cassette |

`is now:` (and `now(ctx, "o/r", document)` in Python and Node, for a scenario that builds what
it checks in code) reads through the scenario's transport, so its reads are recorded and
replayed. They are `github.repo-ops`' `test-assert` operation, which pubtest's counts of the
code's calls leave out. A ruleset is compared as a subset of what GitHub has, and a secret by
its name alone. While recording, a read that differs is tried again a second later, up to five
times, every try recorded; a replay meets the same tries, on the scenario's clock. It reads
with GETs of the repository (`/repos/O/R`), its contents, variables and secrets (the
repository's and each environment's), environments, rulesets, `vulnerability-alerts`,
commits' check runs and statuses, pulls, releases by tag and tags: what `contents`,
`administration`, `actions`, `checks`, `pull requests`, `secrets`, `variables`,
`environments` and `statuses` read take, which the recorder app has.

**The test org's own secrets and variables.** Code that sets or reads org-level secrets
and variables declares what the org holds, after the repositories it names:

| Step | Recording | Replaying |
|---|---|---|
| `Given the GitHub organisation "o" holds:` + a JSON document | Each secret and variable made in the test org under the scenario's own name, then read back: a difference fails the step | Nothing is called; the document is checked |
| `Then the GitHub organisation "o" holds now:` + a document | Read back through the scenario's transport (`test-assert`), as `is now:` is | The same reads, answered by the cassette |

```json
{"secrets":   {"NAME": {"visibility": "all"}},
 "variables": {"NAME": {"value": "text", "visibility": "selected", "repositories": ["r"]}},
 "absent":    ["NAME"]}
```

A name is upper case (GitHub keeps every one so), never `GITHUB_*`. `repositories` go with
`"selected"` alone and name repositories the scenario declared before (`o/r` as `r`).
`"private"` is refused: test repositories that hold secrets are public on the free plan.
`absent` names what the org does not hold yet and the code under test may make. `o` is the
test org, so it is the scenario's repositories' owner too.

Recording, each name is made as `REC_<8 upper-case hex>_<NAME>`, the hash the scenario's own,
mapped back in `INTEGRATIONS_NAMES` (so scratch files mapped with `pubtest.names.to_real`
name the real one) and seeded in `INTEGRATIONS_SEEDED`, absent names too, so an org listing
keeps them. The scenario's end deletes every org secret and variable under its prefix; the
janitor deletes any `REC_*` older than a day, reading every page. Nothing else in the test
org may be named `REC_*`. The recorder app needs the org's Secrets and Variables (read and
write).

Worlds are made fresh for each scenario, so a world never re-converges what it made: an
environment's custom `branches` are only added, never replaced (a reused world whose
policy changed would need the old ones deleted first).

A program row may declare `method`, the HTTP method a run of it is (`gh secret set`: PUT,
`gh variable set`: POST, `gh repo view` and `gh release view`: GET), and a `gh api` run is its
own METHOD PATH, as a fault matches it (`transports.program_http`, `programHttp`; gh posts
every GraphQL request, a query too), so pubtest can count what a scenario wrote.

TODO: `Given the GitHub repository "o/r" as configured, except:`, which converges what a
repository's own pubrules.json says of its GitHub settings and then the document's
differences, waits for that pubrules.json section to be designed.

The code under test calls `repositories(ctx)["o/r"].recorded`: `o/r` replaying, the test
org's repository recording. `token(ctx)` is the token it calls with: the recorder app's
recording, a stand-in replaying (a request's `Authorization` is neither recorded nor
matched). The repositories' real names reach the Recorder in `INTEGRATIONS_NAMES`, which
every program the scenario runs inherits, so the cassette says `o/r`, `r` and `o`
throughout; a scenario's repositories are all in the test org, so they share one owner.
What the steps call themselves (making, pushing to and deleting repositories, the app's
token) goes through a `Caller` of their own, straight to GitHub, and is never recorded: a
replay makes none of it. When the scenario ends, passed or failed, its repositories are
deleted and `INTEGRATIONS_NAMES` is as it was.

**Listings.** Recording, a listing of the test org is narrowed to the scenario's own, each
page on its own, in the cassette (whose call says `narrowed`) and in what the code under
test is given: its repositories in `/orgs/ORG/repos` and `/installation/repositories`; and,
in a listing of variables or secrets (the org's, a repository's or an environment's), those
`INTEGRATIONS_SEEDED` names (what the scenario's setup made) or the scenario's calls set. A
plugin's `record.narrow` names the listings. One whose answer cannot be narrowed, as with
gh's `--jq`, raises `CannotNarrow`, and is not recorded.

**Commit labels.** The commit a repository's files are in is labelled `start` (a later
repository's in the scenario, `start-<name>`); a push may name its own label. Recording,
each labelled commit's real sha goes in `INTEGRATIONS_NAMES` as `⟦integrations:commit:L⟧`,
which the Recorder writes in place of the sha, before its volatile patterns, so the
cassette says the label, never an ordinary `⟦integrations:sha:N⟧`; replaying, the cassette
hands the code under test the label itself for that commit, and matches it when the code
sends it back. `commit(ctx, "o/r", "L")` (the same export in JS) is the commit: its real
sha recording, `⟦integrations:commit:L⟧` replaying, so a scenario's expectations of it hold
in both. A scenario's labels are its own, one commit each; a label that is taken, not a
word (a letter, then letters, digits, `_` and `-`) or unknown is refused, the last naming
the repository's labels. A short sha is not its commit's label, and stays as it was.

The consumer is the repository under test's name (its origin's), the run `PUBTEST_RUN`,
the process six hex digits of its own, so parallel workers (xdist's, or separate
processes) never pick the same name, and n counts the process's repositories, the next
number when one is taken all the same. Nothing else in the test org may be named `rec-*`:
the janitor deletes every such repository older than a day. The org is
`INTEGRATIONS_TEST_ORG`, else `SustenautTest`. The recorder app's credentials are
`GITHUB_TEST_RECORDER_CLIENT_ID`, `GITHUB_TEST_RECORDER_APP_KEY` and
`GITHUB_TEST_RECORDER_INSTALLATION_ID` (or an installation token in
`GITHUB_TEST_RECORDER_TOKEN`), which `./with-secrets` exports from Bitwarden's
`github-test-recorder-*` items: recording without them stops at the first step, naming
them. The client id (`Iv`, then letters, digits and `.`) is the JWT's issuer, which
GitHub takes in place of the app's id; one of another shape stops it too, without
showing the value. The calls are `github.repo-ops`' `test-org`, the token `github.app-token`'s.

The recorder app (`sustenaut-test-recorder`), installed on the test org's every
repository, may write contents, administration, workflows, actions, checks, pull requests,
issues, secrets, variables, environments and statuses, and read metadata and members: what
making, filling and deleting a scenario's repository takes, and what the code under test
does there. Its installation also holds organization administration, organization secrets
and organization custom properties, which no recording needs. Every program a recording
runs is given its token (gh's `GH_TOKEN`, and git's password for github.com), so they may
do all of that too, in the test org alone.

**Traffic for staging.** The `staging-traffic` workflow, started by hand on main, asks
the staging copy for the newest commit of `SustenautTest/staging-traffic` and for a file at
it, in turn: at most 10 requests a minute for at most 30 minutes
(`scripts/staging_traffic.py`). It is there for a test that unplugs a part of staging. It acts
as the recorder app, with a token that reads that one repository. The run's artifact lists
each request's id, which every call record it made carries as `request_id`. For an id
answered with 200 the call table should hold exactly one `service-total` row: none is a lost
record, two is one loaded twice. For any other answer a missing row proves nothing: the
request may never have reached the service, or was refused before GitHub was asked.

**Unplugging staging.** The `unplug` workflow, started by hand on main, takes one thing away
from the staging copy for at most five minutes, with that traffic beside it, and says whether
staging did what the file in `experiments/` expects. A person approves each run. pubdeploy's
README, "Unplugging things in staging", says how it is cut and always given back, and how to
end one at once.

| Experiment | What should happen |
|---|---|
| `ingest-pod` | a new pod is ready within 30 seconds and sweeps at once |
| `ingest-bigquery-silent`, `-refused` | files wait in the buffer, the pod stays up, and they load once BigQuery is back |
| `ingest-storage-silent`, `-refused` | each pass says storage is down and tries again; the pod stays up |
| `app-storage-silent`, `-refused` | a second pod like the app's still passes on GitHub's answer within 5 seconds |
| `app-github-silent`, `-refused` | that second pod says "GitHub did not answer" within 12 seconds, or 2 |
| `app-pod` | the address is back within 30 seconds; records not yet sent are lost |

The run sees pods, health pages and answers. Whether a record was lost or loaded twice, only
the call table says, by the traffic's ids. And the ingest pod calls itself unhealthy only
after six minutes without a finished pass, longer than any cut, so for `ingest-*-silent` its
log must show at least one pass that ended with a problem during the cut. That pod, and its
log, are gone when the cut ends: keep the log while it lasts, from the moment the new pod
runs, on a machine with an admin's `kubectl`:

```sh
kubectl -n integrations-staging logs deployment/ingest -f | tee ingest-silent.log
```

**The janitor.** `integrations test-org sweep [--org ORG] [--older-than-hours 24]` deletes
the test org's `rec-*` repositories, and its `REC_*` org secrets and variables, made more than that long ago (`github.repo-ops`'
`test-org-sweep`), for a run cut short. The `test-org` workflow runs it daily as the
recorder app, with the token `actions/create-github-app-token` mints from its
`client-id`, the `TEST_RECORDER_APP_CLIENT_ID` variable (a secret of that name wins),
and the `TEST_RECORDER_APP_KEY` secret, which `./with-secrets ./pubsec app-secrets` sends
from pubrules.json's `github_app` block; until the variable is there, it does nothing.

#### Later steps

pubtest 0.3 brings the harness: it installs a cassette per scenario with `use()`, sets
`PUBTEST_RUN`, `INTEGRATIONS_MODE` and `INTEGRATIONS_CASSETTE` for the programs a scenario
runs, puts its failure steps on `Faulty`, and adds `pubtest record "<scenario>"` (and
`--accept`, which calls `promote`). Next, pubtest takes the hooks above in place of what it
reaches into (`cassette_reports()` for its exit report, `INTEGRATIONS_FAULTS` for its
faults, `use_clock()` for its clock); then the consumers, pubpr and release-controlplane
first, moving their tests onto cassettes; and last the production drift check, which
reuses each plugin's `record.volatile` rules to compare what a provider answers now with
the cassette's baseline.

### Releasing

With [pubrel](https://github.com/Sustenaut/pubrel), like the other Sustenaut packages.
A pull request that changes `src/` or `pyproject.toml` records what it changes
(`pubrel add fixed "…"`, or `internal` for no release), and CI checks it. To release,
run `pubrel prepare` on an up-to-date main in a checkout holding the release key
(`corpus/.publet`, gitignored): it sets `version` in `pyproject.toml` (`__version__` reads
it), signs the release and opens its pull request. Merging that tags `vX.Y.Z` and makes
the release, and `wheel.yml` then attaches `integrations-X.Y.Z-py3-none-any.whl`.

### Publishing a signed record: `integrations make-public`

The storage half of publet's `pub make-public`. `pub make-public --verify --json` checks a
project's list of published records from the checkout and writes a plan (`pub.make-public/1`):
each record's files in the order the copy writes them, and the links the list does not
settle, with their addresses in the public tenants. `integrations make-public check PLAN`,
in CI on the pull request, looks each of those up in the public tenants (a file counts only
if its bytes hash to its name) and fails on any found in none; it never reads the private
tenant. `integrations make-public copy PLAN --private TENANT`, in the copy workflow at main,
checks the same, then copies each record's files to the public tenant in order (content,
renders, keys, the record and its signatures, the `published` annotation last), from the
checkout where the pull request carried them and otherwise from the private tenant, found
under their hash. A file already in the public tenant is skipped, so a run that stopped is
finished by running it again. Both call storage with the job's own GitHub OIDC token.

## The service

`integrations.service` is one API per use case, in FastAPI. `openapi/integrations.json`
is generated from it and committed, and a test fails when they differ. From that
spec come the JavaScript clients, the docs and a mock.

| From the spec | How | Where |
|---|---|---|
| A client per use case | `npm run generate` in `clients/js` | `clients/js/github-edit-pr.js`, a dependency-free module |
| Docs | `npm run docs` | `/docs/` on the service |
| A mock | `npm run mock` | for a program's tests |

A browser loads a client from jsDelivr at a release's tag, with its hash:

```js
import { propose, readFiles, snapshot } from "https://cdn.jsdelivr.net/gh/Sustenaut/integrations@v0.12.2/clients/js/github-edit-pr.js";

const { commit, paths, can_push } = await snapshot({ baseUrl, token, repo });
const { files } = await readFiles({ baseUrl, token, repo, commit, paths });
const result = await propose({ baseUrl, token, repo, branch, title, changes });
```

`github.edit-pr` acts as the person whose token comes with the request, so the pull
request is theirs. The token is used for that request and forgotten: never stored
or logged. A deployment names the repositories it serves and the sites that may
call it, in `INTEGRATIONS_EDIT_PR_REPOS` and `INTEGRATIONS_ORIGINS`, and with none
named it serves nothing. `INTEGRATIONS_EDIT_PR_PER_MINUTE` and `INTEGRATIONS_EDIT_PR_READS_PER_MINUTE` limit
its proposals and reads, and `INTEGRATIONS_EDIT_PR_TIMINGS_PER_MINUTE` the timings, which need no
token, so that they can't use up the others.

It runs on the shared k3s server, namespace `integrations`, and "Deploying" below says
how it gets there. The ingest pod needs the variable `INGEST_DATASETS` on this
repository: JSON from each repository to its dataset.
`INGEST_SIGNALS`, when set, also has it load observability's signals:
`{"tenant": "signals", "dataset": "observability"}`, the tenant the evaluator writes
them to and the dataset whose `signals` table they load into. That buffer holds Avro
signals under `inbox/signals/`, loads like a call log's but into its own table, and
gets no reports: the pod's report on it goes to its log. `INGEST_NEED_STATES`, in the
same shape (`{"tenant": "need-states", "dataset": "convergence"}`), loads the
convergence engine's need states the same way, from `inbox/need-states/` into that
dataset's `need_states` table, for observability's `need_drift` rule. A file there that
isn't need states is set aside alone, in `rejected/`. `INGEST_PUBRULES_CHECKS`
(`{"tenant": "pubrules-checks", "dataset": "platform"}`) loads the platform's nightly
checks of each repository against pubrules, passes and failures, from
`inbox/pubrules-checks/` into that dataset's `pubrules_checks` table, for observability's
`pubrules_drift` rule and for audits; it too sets aside what isn't pubrules checks.
`INGEST_BUFFERS` names any number more, as a list of `{"tenant": ..., "dataset": ...,
"table": ...}`, each the buffer whose table it names, so one dataset may hold several:
`[{"tenant": "ci-usage", "dataset": "platform", "table": "ci_jobs"}, {"tenant":
"ci-usage", "dataset": "platform", "table": "cluster_usage"}]` loads CI's wait times and
compute load (below) beside `pubrules_checks`. Buffers that share a tenant keep their
batch records apart, under `batches/<table>-`. The three variables before it work as
they did.

`{"tenant": "doc-link-checks", "dataset": "platform", "table": "doc_link_checks"}` in
`INGEST_BUFFERS` loads each doc's links, night by night, from `inbox/doc-link-checks/`
into `platform.doc_link_checks`, for observability's `link_dead` and `links_unchecked`
rules: one row per doc and checker (passes too, and `unchecked` where no home node was
there to try them through), its status the checker's own, `advisory`, findings and notes.
A content repository's nightly link check writes them with `integrations doc-link-checks
FACTS --repository OWNER/NAME --run-url URL`, from the facts `pubdoc review --json` wrote,
one file a run, with the job's own GitHub OIDC token (`--out FILE` writes the file there
instead).

`{"tenant": "fleet-runs", "dataset": "convergence", "table": "fleet_runs"}` in
`INGEST_BUFFERS` loads the convergence engine's fleet runs from `inbox/fleet-runs/` into
`convergence.fleet_runs`, for observability's `fleet_run_silent` and `fleet_run_unstarted`
rules: a `look` row per declared run every 30 minutes (its next time and the fleet-runs.json
commit it read) and a `start` row each time a start changes state, with why. `slot` is empty
for a start by a change or a person; `by` is `schedule` or the person's email.

`INGEST_NOTIFY_KEY` (the Secret `ingest-notify`, from Bitwarden's `INGEST_NOTIFY_KEY`)
turns on storage's notices, below; without it they are refused. `INGEST_SWEEP_SECONDS`,
`INGEST_REPORT_SECONDS` and `INGEST_BATCH_GAP_SECONDS`, numbers of seconds, set how often
the pod lists every buffer, how often its own reports load when no batch takes them, and
how far apart a notified buffer's batches are; unset, each is 120, as the pod has always run.

### CI's wait times and compute load

`integrations ci-usage` collects them into storage's `ci-usage` buffer, for BigQuery's
`platform.ci_jobs` and `platform.cluster_usage` (shared-infra's `infra/platform.tf`).
Nothing reads them as a rule yet: they are the history a rule will be designed from.

- `integrations ci-usage jobs`, the CronJob `ci-jobs` (`k8s/ci-jobs.yaml`), every thirty
  minutes: each finished GitHub Actions job of every repository the release reader app's
  installation sees, archived ones aside (the board's and the others alike), GitHub's
  runners and `sustenaut-ci` alike, written once, with `wait_seconds` (started minus queued)
  and `run_seconds`. Each pass lists the runs of the last `CI_JOBS_LOOKBACK_DAYS`, there 1 day,
  so about 90 calls a pass, 180 of the app's 5,000 an hour; the CronJob `ci-jobs-daily` looks back 3, once
  a day at 03:15 UTC, for re-runs of older runs. Every pass keeps 3 days of state, so neither
  writes a job twice. It reads as the release reader app, from the Secret `ci-jobs-app`, and
  keeps which jobs it has written in a head of the `ci-jobs` tenant. `--since-days 90`
  backfills, once: the deploy block's `k8s.job-once` need `ci-jobs-backfill` (pubdeploy
  0.4.4) makes that Job from the CronJob's template, and the walk then shows it running,
  completed or failed. A failed one is not run again by itself (`rerun: never`): delete the
  Job and walk with `--fulfil`. A backfill stopped partway goes on where it was. The first
  backfills ran by hand in November 2026, the second with `--except-board` for the
  repositories the first, which read the board alone, missed.
- `integrations ci-usage cluster`, the CronJob beside the runners in shared-infra's
  `infra/ci-runners/`, every two minutes: node, namespace, `ci` (quota and runners) and
  runner rows, each runner pod with its runner's and Docker's cgroup `memory.peak`, its
  `runner_name` the one `ci_jobs` names.

To add a use case: add its route, regenerate the spec, and add it to `USE_CASES` in
`clients/js/generate.mjs`.

### Deploying

`.github/workflows/deploy.yml` builds the image on each merge to main, once CI has
passed, and applies `k8s/` with pubrules's `k8s-deploy.yml`, once `DEPLOY_INTEGRATIONS` is
`on`. The variables become the ConfigMaps `settings` and `ingest-settings`.

What it needs elsewhere: shared-infra's `integrations-ingest` and `sustenaut-heartbeat`
accounts and the call log datasets (`infra/call_log.tf`), storage's `calls-integrations` tenant and the buffers of
the projects it loads, and its variables on this repository.
pubrules.json's `deploy` block lists them with everything else it needs, and pubrules's
deploy walk checks each and makes what it can. To take it live, or bring it back in
step, from a checkout of this repository with Sustenaut/shared-infra checked out beside
it, on a machine on the admin tailnet, signed in to `gh` and `gcloud`:

```sh
./with-secrets ./pubdeploy walk --fulfil --server sustenaut --zones ../shared-infra/pubrules.json
```

It checks every need, prints the plan, and waits for a typed `yes`; then it makes each
missing need it can, over the admin channel (`ssh root@sustenaut`), and checks it again.
Every run can run again: what is ready is left alone. In order:

| Need | What the walk does |
|---|---|
| the namespace `integrations` | the server's `sustenaut-app`, which makes it and its deploy identity |
| `gcp.workload-identity` `ingest` | that the ingest's ServiceAccount may act as `integrations-ingest` (Terraform's, in shared-infra) through the `services` Workload Identity pool: the ingest reads BigQuery with no key, its `INGEST_KEY_FILE` being `k8s/google-credential.yaml`'s external_account credential. The grant is Terraform's (`infra/services-identity.tf`), so a missing one is proposed |
| `gcp.workload-identity` `app` | that the app's ServiceAccount may act as `sustenaut-heartbeat`, which writes the senders' heartbeat metric: the app's `CALL_LOG_METRIC_CREDENTIAL_FILE` is `k8s/heartbeat-credential.yaml`'s. The grant is shared-infra's too |
| `gcp.workload-identity` `ci-jobs-heartbeat` | that the ci-jobs poller's ServiceAccount may act as `sustenaut-heartbeat`, for its heartbeat metric once a pass finishes. The grant is shared-infra's |
| `gcp.workload-identity` `ingest-heartbeat` | that the ingest pod's ServiceAccount may act as `sustenaut-heartbeat` too, for its own heartbeat metric (`CALL_LOG_METRIC_CREDENTIAL_FILE`, `k8s/heartbeat-credential.yaml`), beside `integrations-ingest`, which reads and loads BigQuery. The grant is shared-infra's |
| `k8s.manifests` | `k8s/admin/network-policy.yaml` applied: only the service's pods, and the cluster's Traefik with storage's notices, may reach the ingest pod |
| `bitwarden.secret` `ingest-notify-key` | the Secret `ingest-notify` (key `key`), from Bitwarden's `INGEST_NOTIFY_KEY`: the key storage's notices are signed with. A person makes it in Bitwarden, and sets the same value on storage's Pages project and the call-log Worker |
| the repository's variables | `INGEST_DATASETS`, `INGEST_SIGNALS`, `INGEST_NEED_STATES`, `INGEST_PUBRULES_CHECKS`, `INGEST_BUFFERS`, `INTEGRATIONS_ORIGINS` and `INTEGRATIONS_EDIT_PR_REPOS` must be set (`INGEST_SWEEP_SECONDS`, `INGEST_REPORT_SECONDS` and `INGEST_BATCH_GAP_SECONDS` may be: pubrules.json's variables block gives each its default, `"120"`, the code's constant, so the deploy walk finds them ready unset, and `variable-defaults.feature` holds the two to each other; and `CALL_LOG_METRIC_SECONDS`, which `pubfleet variables` sets from the state's SLA block, may be, its default `null`: no heartbeat; and so may `CALL_LOG_DEADLINE_SECONDS`, also from the SLA block, its default `null`: a call log file every two minutes, where set the app's files go only once a call has waited that long, for every project's records it holds): their values are the owner's state file's, so a missing one is set with `pubfleet variables --apply` |
| `DEPLOY_INTEGRATIONS` and the rollout | the gate on, once everything before it is ready, and `deploy.yml` run and waited for |
| `service.health` | `https://integrations.sustenaut.eu/healthz` answers |

A new key wants a Bitwarden token that may write: the walk asks for it once, at a hidden
prompt, and keeps it only in its process.

Some needs it only checks, and says what a person does:

- **storage's tenant** `calls-integrations` in Sustenaut/storage's `tenants.json`
  (private, an inbox), the service's own call log buffer, which `k8s:integrations/app`
  writes and `k8s:integrations/ingest` reads, writes and deletes. When it is missing,
  the fix is the entry to add there. The other projects' buffers are their own needs.
- **The entries other services need in its variables**: their own deploy blocks check
  them, such as the notifier's `INGEST_DATASETS` entry and observability's
  `INGEST_SIGNALS`.
- **The DNS record** for `integrations.sustenaut.eu`, in shared-infra's hosting block.
- **storage itself** (`upstream`).

`./pubdeploy walk` without `--fulfil` (or `pubdeploy check`) changes nothing, and
`./pubdeploy walk --offline` checks only the files. `.github/workflows/deploy-check.yml`
walks it every 30 minutes, read-only, with the deploy key, and writes the walk to
storage's `plane` tenant; it fails when a need is missing, drift or blocked.

## The call log

`integrations.ingest` is the pod that gets call records into BigQuery. Services don't
send it records: each writes its records, through `integrations.storage_sink.StorageSink`
(the `storage-sink` extra), as an Avro file in its project's buffer in the storage service
(`inbox/calls/`), so nothing is lost while this pod or BigQuery is down. Each project has
its own private tenant, named like its dataset.

Storage tells the pod of each file it takes into a buffer's inbox: `POST /ingest/notify`
on `integrations.sustenaut.eu`, `{"tenant", "name", "size"}`, with `X-Ingest-Timestamp`
(Unix seconds) and `X-Ingest-Signature: sha256=<hex>`, the HMAC-SHA256 under
`INGEST_NOTIFY_KEY` of the timestamp, a dot and the body. One signed more than 300 seconds
from the pod's clock is refused, and so is a body over 4,096 bytes (413), unread. A notice is only a hint: the pod reads the file it names
from a buffer it scans, under that buffer's folder, with its own token. The pod merges the
files it was told of into one load job once the first has waited 5 seconds and the
buffer's last batch is `INGEST_BATCH_GAP_SECONDS` old (120, so a table uses at most 720 of
its 1,500 jobs a day; 62 is the least that stays within the pod's 1,400), and deletes them
once they have loaded, with nothing listed. A sweep lists every buffer at start and every
`INGEST_SWEEP_SECONDS`, for what no notice named, and a buffer whose batch didn't finish is
swept, not taken from its notices. Without notices the sweep alone does it all. A record in
`batches/` names the files first, so a pod that stops partway sends the same job again,
which BigQuery won't load twice. A rejected batch is split until only the bad files are
left, and those move to `rejected/`.

A sender can write only when it has something to say: with `CALL_LOG_DEADLINE_SECONDS`
or `CALL_LOG_HEARTBEAT_SECONDS` in its environment (or `StorageSink`'s `deadline_seconds`
and `heartbeat_seconds`; in JS `deadlineSeconds` and `heartbeatSeconds`; for the call-log
object, its vars), each dataset's file goes once its first unsent call has waited the
deadline. With a deadline alone it writes no report alone: a file only when it has calls,
whose report carries the counters since the last one, its liveness watched elsewhere. With
a heartbeat too, a dataset with no calls also writes its report alone once a heartbeat has
passed since its last file. A heartbeat alone has a deadline of two minutes, and with
neither set the sender writes a file every two minutes, as below. The call-log object, which puts its files into R2
itself, tells the ingest pod of each one, signed with `INGEST_NOTIFY_KEY`, as storage does
for the files it takes.

A sender's liveness can be a metric instead of a file: with `CALL_LOG_METRIC_SECONDS`
(at least 10), `StorageSink` also starts `integrations.heartbeat`, which every that many
seconds writes 1 to the Cloud Monitoring gauge `custom.googleapis.com/sustenaut/heartbeat`
on the resource `global`, with exactly the labels `project` (each dataset's project:
`calls_visit_ee` is `visit_ee`), `sender` (the instance's name without its generated
suffix, as observability names a sender) and `instance` (the pod's or revision's name).
shared-infra's `sla-monitoring.tf` alerts when no instance of a sender has written for its
SLA tier's window. The ingest pod writes it too, as the sender `ingest` of the project
`integrations`, from its scan loop after a sweep, so a scanner that hangs goes silent, and
the ci-jobs poller as the sender `ci-jobs`, once a pass has finished, so one that fails goes silent. A sender that holds other projects' datasets names its own
(`StorageSink`'s `metric_datasets`), so it speaks for no other project: the service does. It
writes through the Caller as `google.monitoring write`, with a Google
token for the account `CALL_LOG_METRIC_CREDENTIAL_FILE` (else `GOOGLE_APPLICATION_CREDENTIALS`)
gives, a key or an external_account credential, which needs `roles/monitoring.metricWriter`.
A beat that fails is counted and logged, never raised. Unset, nothing is written. In JS,
`caller.js`'s `StorageSink` does the same in Node (`metricDatasets` names its own datasets),
except that its credential is an external_account's only, read at the first beat: a file
that can't be read is a failed beat, where Python's sink refuses to start. A sink into a
bucket, as a Worker's is, has no heartbeat.

Every sender writes a file every two minutes, even with no calls in it, and the file's
metadata is its report: who it is, its version, the cycle, its calls, drops, buffer size and
storage failures. Those load into a `status` table next to `calls`, so a quiet service can
be told from one that has stopped. The pod reports too, for each project each pass: what is
waiting and how old it is, what was rejected, and the load jobs used today. Its report goes
with that project's next reports job, or as a job of its own once none has gone for
`INGEST_REPORT_SECONDS`, and is never a file in the buffer. All of this is facts, and it
holds no thresholds or alerts.

A request's calls share one id, given by the app or made by the service, and returned
as `X-Request-Id`. That splits a slow request three ways: each call's `latency_ms` is
the provider's time, `service-total` is the whole request at the service, and
`client-total`, which the generated client sends in batches, is the whole request as the
app saw it.

## Its cublets

pubint's wheel holds `integrations/cublets.json`, [pubdep](https://github.com/Sustenaut/pubdep)'s
record of its modules: what each one uses, starts and promises. With it, a release of
pubint makes only those wait who use a module that changed. The plugins' files count as the
code of `registry`, which reads them. The wheel's build and CI make the record and git
ignores it, so it never conflicts on a merge. `make venv` makes it in a checkout.

## Working here

```sh
make venv
make check
```

`scan` needs only Python, and the package has no dependencies. The JSON schemas
in `src/integrations/schemas/` are for editors and the tests; the tests hold
the loader in `consumer.py` to the same answers as the schema.
