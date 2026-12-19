// Generated from src/integrations/plugins/*.json and clients/js/src/transports.js by
// clients/js/generate.mjs: do not edit.

// Each record block in the registry, by file: a plugin's, or a shared _name.json's that
// plugins extend. record(pluginId) merges them as registry.record does.
export const RECORD = Object.freeze({
  "_github": {"keep_headers":["Content-Type","ETag","Location","Link","Retry-After","X-RateLimit-Remaining"],"volatile":{"headers":["Date","ETag","Last-Modified","X-GitHub-Request-Id","X-RateLimit-Reset"],"json":["$..created_at","$..updated_at","$..pushed_at","$..closed_at","$..merged_at","$..expires_at","$..node_id","$..id","$..verification.signature","$..verification.payload","$..verification.verified_at"],"values":{"sha":"\\b[0-9a-f]{40}\\b","raw-token":"(?<=[?&]token=)[A-Za-z0-9._~%-]{8,}"}},"secret":{"headers":["Authorization"],"json":["$.token","$..private_key","$..client_secret","$..temp_clone_token"],"query":["access_token"]},"match":{"url":"scheme+host+path+sorted-query","body":"json","graphql":"query-name+variables"},"narrow":{"repositories":["/orgs/{org}/repos","/installation/repositories"],"names":["/orgs/{org}/actions/(variables|secrets)","/repos/{org}/*/actions/(variables|secrets|organization-variables|organization-secrets)","/repos/{org}/*/environments/*/(variables|secrets)"]},"customers":"github.test"},
  "auth.sign-in": {"keep_headers":["Content-Type","Retry-After"],"secret":{"headers":["Authorization"],"json":["$.access_token","$.refresh_token","$.id_token","$.device_code","$.user_code","$.verification_uri_complete"],"form":["code","code_verifier","refresh_token","device_code","token"]}},
  "bitwarden.secrets": {"volatile":{"json":["$..creationDate","$..revisionDate","$..id","$..organizationId","$..projectId"]},"secret":{"env":["BWS_ACCESS_TOKEN"],"json":["$..value"]}},
  "github.app-token": {"extends":"_github"},
  "github.board-read": {"extends":"_github"},
  "github.edit-pr": {"extends":"_github"},
  "github.repo-ops": {"extends":"_github","env":["GH_REPO","GH_HOST"],"secret":{"env":["GH_TOKEN","GITHUB_TOKEN"]}},
  "google.cloud": {"volatile":{"json":["$..createTime","$..updateTime","$..etag","$..uniqueId","$..validAfterTime"],"values":{"token":"\\bya29\\.[A-Za-z0-9._-]{8,}"}},"env":["CLOUDSDK_CORE_PROJECT"],"secret":{"env":["CLOUDSDK_AUTH_ACCESS_TOKEN"],"json":["$..private_key","$..privateKeyData"]}},
  "google.kms": {"keep_headers":["Content-Type"],"volatile":{"json":["$..expireTime"],"values":{"token":"\\bya29\\.[A-Za-z0-9._-]{8,}"}},"secret":{"form":["subject_token"],"json":["$.access_token","$.accessToken"]}},
  "k8s.cluster": {"volatile":{"json":["$..creationTimestamp","$..uid","$..resourceVersion","$..generation"]},"secret":{"json":["$..data","$..stringData","$..token"]}},
  "local.tools": {"volatile":{"values":{"sha":"\\b[0-9a-f]{40}\\b"}},"secret":{"env":["GH_TOKEN","GITHUB_TOKEN","CARGO_REGISTRY_TOKEN","NODE_AUTH_TOKEN","NPM_TOKEN","UV_PUBLISH_TOKEN"]}},
});

// Each program a plugin declares, by name, its rows with their operation's repeatable,
// local and timeout: registry.programs.
export const PROGRAMS = Object.freeze({
  "bws": {"plugin":"bitwarden.secrets","name":"bws","options":["--color *","--output *"],"transient":{"stderr":"error sending request|connection reset|timed out"},"unreachable":{"exit":1,"stderr":"Error: error sending request"},"operations":[{"timeout":null,"argv":["(project|secret) (list|get) *"],"operation":"read","repeatable":true,"local":false},{"timeout":null,"argv":["(project|secret) (create|edit|delete) *"],"operation":"write","repeatable":false,"local":false}]},
  "dig": {"plugin":"dns.lookup","name":"dig","transient":{"exits":[9]},"unreachable":{"exit":9,"stdout":";; connection timed out; no servers could be reached\n","stderr":""},"operations":[{"timeout":20,"argv":["*"],"operation":"lookup","repeatable":true,"local":false}]},
  "gh": {"plugin":"github.repo-ops","name":"gh","transient":{"stderr":"HTTP 5\\d\\d|connection reset"},"unreachable":{"exit":1,"stderr":"error connecting to api.github.com"},"operations":[{"timeout":null,"argv":["api -X GET *"],"operation":"settings-read","repeatable":true,"local":false,"also":[{"timeout":null,"argv":["api -X GET *"],"operation":"release-read","repeatable":true,"local":false},{"timeout":null,"argv":["api -X GET *"],"operation":"repo-read","repeatable":true,"local":false}]},{"timeout":null,"argv":["api -X (PUT|PATCH|POST|DELETE) *"],"operation":"settings-write","repeatable":false,"local":false},{"timeout":null,"argv":["secret set *"],"operation":"secret-set","secret_input":true,"method":"PUT","repeatable":false,"local":false},{"timeout":null,"argv":["variable set *"],"operation":"secret-set","input":true,"method":"POST","repeatable":false,"local":false},{"timeout":null,"argv":["release view *"],"operation":"release-read","method":"GET","repeatable":true,"local":false},{"timeout":null,"argv":["(repo|pr) view *"],"operation":"repo-read","method":"GET","repeatable":true,"local":false}]},
  "gcloud": {"plugin":"google.cloud","name":"gcloud","options":["--project *","--project=*","--quiet"],"transient":{"stderr":"HTTPError 5\\d\\d|connection reset|Internal error encountered"},"unreachable":{"exit":1,"stderr":"ERROR: gcloud crashed (TransportError): unable to reach the server"},"operations":[{"timeout":null,"argv":["** (list|describe|get-iam-policy) *"],"operation":"read","repeatable":true,"local":false},{"timeout":null,"argv":["** (create|delete|update|enable|disable|deploy|submit|add-iam-policy-binding|remove-iam-policy-binding|set-iam-policy) *"],"operation":"write","repeatable":false,"local":false}]},
  "kubectl": {"plugin":"k8s.cluster","name":"kubectl","options":["-n *","--namespace *","--namespace=*","--context *","--context=*","--kubeconfig *","--kubeconfig=*"],"transient":{"stderr":"connection refused|connection reset|TLS handshake timeout|ServiceUnavailable|i/o timeout"},"unreachable":{"exit":1,"stderr":"The connection to the server 127.0.0.1:6443 was refused - did you specify the right host or port?"},"operations":[{"timeout":null,"argv":["kustomize *"],"operation":"render","repeatable":false,"local":true},{"timeout":null,"argv":["(get|describe|logs|top|version|api-resources|api-versions|cluster-info|explain|diff) *"],"operation":"read","input":["diff ** -f- *"],"repeatable":true,"local":false},{"timeout":900,"argv":["wait *","rollout status *"],"operation":"wait","repeatable":false,"local":false},{"timeout":null,"argv":["(apply|create|delete|patch|replace|scale|annotate|label|rollout|set|exec|cp|run|expose) *"],"operation":"write","input":["** -f- *","(exec|run) ** (-i|-it|-ti|--stdin|--stdin=true) *"],"repeatable":false,"local":false}]},
  "k3s": {"plugin":"k8s.cluster","name":"k3s","options":["kubectl","-n *","--namespace *","--namespace=*","--context *","--context=*","--kubeconfig *","--kubeconfig=*"],"transient":{"stderr":"connection refused|connection reset|TLS handshake timeout|ServiceUnavailable|i/o timeout"},"unreachable":{"exit":1,"stderr":"The connection to the server 127.0.0.1:6443 was refused - did you specify the right host or port?"},"operations":[{"timeout":null,"argv":["kustomize *"],"operation":"render","repeatable":false,"local":true},{"timeout":null,"argv":["(get|describe|logs|top|version|api-resources|api-versions|cluster-info|explain|diff) *"],"operation":"read","input":["diff ** -f- *"],"repeatable":true,"local":false},{"timeout":900,"argv":["wait *","rollout status *"],"operation":"wait","repeatable":false,"local":false},{"timeout":null,"argv":["(apply|create|delete|patch|replace|scale|annotate|label|rollout|set|exec|cp|run|expose) *"],"operation":"write","input":["** -f- *","(exec|run) ** (-i|-it|-ti|--stdin|--stdin=true) *"],"repeatable":false,"local":false}]},
  "ssh": {"plugin":"k8s.cluster","name":"ssh","transient":{"exits":[255]},"unreachable":{"exit":255,"stderr":"ssh: connect to host: Connection timed out"},"operations":[{"timeout":null,"argv":["*"],"operation":"remote-run","input":true,"repeatable":false,"local":false}]},
  "git": {"plugin":"local.tools","name":"git","options":["-C *","-c *","--no-pager","--git-dir=*","--work-tree=*"],"transient":{"stderr":"Could not resolve host|Connection reset|early EOF|HTTP 5\\d\\d|returned error: 5\\d\\d"},"unreachable":{"exit":128,"stderr":"fatal: unable to access the remote: Could not resolve host"},"operations":[{"timeout":null,"argv":["ls-remote *"],"operation":"git-ls-remote","repeatable":true,"local":false},{"timeout":null,"argv":["push *"],"operation":"git-push","repeatable":false,"local":false},{"timeout":null,"argv":["(fetch|pull|clone) *","submodule update *","remote (update|show) *"],"operation":"git-fetch","input":["fetch ** --stdin *"],"repeatable":true,"local":false},{"timeout":null,"argv":["(--version|add|apply|archive|blame|branch|cat-file|check-ignore|checkout|cherry-pick|clean|commit|config|describe|diff|diff-tree|for-each-ref|grep|hash-object|init|log|ls-files|ls-tree|merge|merge-base|mv|name-rev|read-tree|rebase|reset|restore|rev-list|rev-parse|rm|show|show-ref|stash|status|switch|symbolic-ref|tag|update-index|update-ref|worktree|write-tree) *","remote","remote (-v|add|get-url|remove|rename|set-url) *"],"operation":"git-local","input":["** (--stdin|--stdin-paths|--stdin-packs|--annotate-stdin|--index-info|--batch*|--pathspec-from-file=-) *","apply *"],"repeatable":false,"local":true}]},
  "cargo": {"plugin":"local.tools","name":"cargo","options":["+*"],"transient":{"stderr":"ECONNRESET|ETIMEDOUT|Connection reset|timed out|5\\d\\d (Bad Gateway|Service Unavailable|Gateway Time)"},"unreachable":{"exit":101,"stderr":"error: failed to get the registry index: Could not resolve host"},"operations":[{"timeout":600,"argv":["(update|search|fetch|add|install|publish|vet|deny|audit|generate-lockfile|info) *"],"operation":"cargo-resolve","repeatable":false,"local":false},{"timeout":1800,"argv":["metadata ** (--locked|--frozen|--offline|--no-deps) *","(--version|bench|build|check|clean|clippy|doc|fmt|locate-project|package|pkgid|public-api|run|semver-checks|test|tree|verify-project) *"],"operation":"cargo-local","input":["(run|test|bench) *"],"repeatable":false,"local":true},{"timeout":600,"argv":["metadata *"],"operation":"cargo-resolve","repeatable":false,"local":false}]},
  "npm": {"plugin":"local.tools","name":"npm","options":["--prefix *","--silent"],"transient":{"stderr":"ECONNRESET|ETIMEDOUT|Connection reset|timed out|5\\d\\d (Bad Gateway|Service Unavailable|Gateway Time)"},"unreachable":{"exit":1,"stderr":"npm error code ENOTFOUND"},"operations":[{"timeout":1800,"argv":["(--version|config|explain|ls|pack|pkg|prefix|root|run|run-script|start|test|version) *"],"operation":"npm-local","input":["(run|run-script|start|test) *"],"repeatable":false,"local":true},{"timeout":600,"argv":["(audit|ci|exec|install|outdated|publish|search|update|view) *"],"operation":"npm-resolve","input":["exec *"],"repeatable":false,"local":false}]},
  "pip": {"plugin":"local.tools","name":"pip","options":["--quiet","-q"],"transient":{"stderr":"ECONNRESET|ETIMEDOUT|Connection reset|timed out|5\\d\\d (Bad Gateway|Service Unavailable|Gateway Time)"},"unreachable":{"exit":1,"stderr":"ERROR: Could not find a version that satisfies the requirement"},"operations":[{"timeout":null,"argv":["(--version|cache|check|config|debug|freeze|hash|inspect|list|show|uninstall) *","(install|download|wheel) ** --no-index *"],"operation":"pip-local","repeatable":false,"local":true},{"timeout":600,"argv":["(download|index|install|wheel) *"],"operation":"pip-resolve","repeatable":false,"local":false}]},
  "uv": {"plugin":"local.tools","name":"uv","options":["--quiet","-q","--directory *","--project *"],"transient":{"stderr":"ECONNRESET|ETIMEDOUT|Connection reset|timed out|5\\d\\d (Bad Gateway|Service Unavailable|Gateway Time)"},"unreachable":{"exit":2,"stderr":"error: Failed to fetch: no route to the index"},"operations":[{"timeout":null,"argv":["** (--offline|--no-index) *","(--version|venv|version|cache|export) *","pip (check|freeze|list|show|tree|uninstall) *"],"operation":"uv-local","repeatable":false,"local":true},{"timeout":600,"argv":["pip (compile|install|sync) *","(add|build|lock|publish|remove|run|sync|tool|tree) *"],"operation":"uv-resolve","input":["run *","tool run *"],"repeatable":false,"local":false}]},
  "kustomize": {"plugin":"local.tools","name":"kustomize","operations":[{"timeout":null,"argv":["** (http://*|https://*|git@*|github.com/*) *"],"operation":"kustomize-remote","repeatable":false,"local":false},{"timeout":null,"argv":["(build|cfg|create|edit|version) *"],"operation":"kustomize-local","repeatable":false,"local":true}]},
  "codespell": {"plugin":"local.tools","name":"codespell","operations":[{"timeout":null,"argv":["*"],"operation":"codespell-local","repeatable":false,"local":true}]},
  "tailscale": {"plugin":"net.exit","name":"tailscale","operations":[{"timeout":null,"argv":["status --json"],"operation":"status","repeatable":true,"local":true}]},
});

// Record and replay: the transports a test runs its calls on, and the one a Caller gets
// when it is given no fetch. src/integrations/transports.py, for Node 22 and Cloudflare
// Workers, with no dependencies; the vectors in tests/vectors/cassettes/ run on both.
//
// A transport is an object with a fetch(url, init) that answers a Response, as
// globalThis.fetch does, and a run(request, timeout) that answers a ProgramResult, for a
// program (Node only). A Caller tells it the call's plugin, operation and timeout in
// init.integrations.
//
// - new Cassette(pathOrData) answers from a recording (integrations.cassette/1, or the
//   older { responses } format) and throws NoSnapshot for a call it has none of.
// - new Recorder(inner, path) sends through inner, keeps every call, and save() writes
//   them as a cassette, normalised by each plugin's record rules (RECORD above, from
//   plugins/*.json): only the headers worth keeping, volatile values as placeholders,
//   secrets never.
// - new Faulty(inner, rules) makes calls fail on purpose.
// - currentTransport() is the one use() installed, else the one INTEGRATIONS_MODE picks,
//   under the faults INTEGRATIONS_FAULTS names; cassetteReports() says which recorded
//   calls the cassettes it made answered, for a harness to check at exit.
// - A local operation (its plugin's local) is never recorded: a replay runs it for real,
//   with the network shut. A scenario's processes share its cassette through the directory
//   INTEGRATIONS_SHARED names, as transports.py says.
// - useClock() sets the clock, sleep and jitter a Caller given none of them uses.
//
// Placeholders: a volatile value is written ⟦integrations:KIND:N⟧, the same one wherever
// the same value is; on replay it is answered as a stand-in of its kind made from its
// name, and a stand-in sent back reads as its placeholder again. Real text holding
// "⟦integrations:" is written ⟦integrations:escape⟧, and read back as it was. A
// placeholder first seen in a request is a value the code made itself: on replay it
// matches the first value of its kind the code sends there, and from then on is that
// value, in the answers and in what the code must send again. A value already another
// placeholder's matches none.
//
// Names: a recording against a test org names its repositories for real where a
// scenario says o/r. The Recorder's names, and INTEGRATIONS_NAMES (a JSON object from
// each real name to the scenario's), are written as the scenario's names wherever they
// appear as a whole word, so the cassette, and a replay, only ever see o/r. A name may be
// a label, ⟦integrations:commit:start⟧ for a commit's real sha: names are applied before
// the volatile patterns, so that sha is written as its label (kept in the cassette's map,
// kind commit), and a label is replayed as itself, kept as it is where the map knows it,
// in a URL percent-encoded or not.
//
// Where cassettes go: a cassette is written (save(), promote(), writeCassette()), and a
// cassette the environment names is read, only at a path that resolves, symlinks
// followed, inside the cassettes directory; anything else throws CassettePathError
// before a byte is read or written. The cassettes directory is INTEGRATIONS_CASSETTES
// when it is set, else the directory holding INTEGRATIONS_CASSETTE when that is set,
// else the directory of the path given (to the Recorder when it is made, or to promote()
// and writeCassette()), each resolved.
//
//   import { Cassette, use } from "@sustenaut/integrations/transports.js";
//   const restore = use(new Cassette(data));
//   try { ... } finally { restore(); }

import { pythonJson } from "./caller.js";

export const FORMAT = "integrations.cassette/1";
// A request body over this many bytes is kept as its digest, and matched by it.
export const DIGEST_OVER = 64 * 1024;
export const MODE = "INTEGRATIONS_MODE";
export const CASSETTE = "INTEGRATIONS_CASSETTE";
export const CASSETTES = "INTEGRATIONS_CASSETTES";
export const MARKER = "PUBTEST_RUN";
export const NAMES = "INTEGRATIONS_NAMES";
export const SEEDED = "INTEGRATIONS_SEEDED";
const TEST_ORG = "INTEGRATIONS_TEST_ORG";
const DEFAULT_TEST_ORG = "SustenautTest";
export const FAULTS = "INTEGRATIONS_FAULTS";
export const REPORT = "INTEGRATIONS_CASSETTE_REPORT";
export const SHARED = "INTEGRATIONS_SHARED";
const MODES = ["live", "replay", "record"];

// The port nothing listens on (discard's), where a local operation's proxies point.
const DEAD = "http://127.0.0.1:9";
// What shuts the network for a local operation in replay: one that reaches out fails.
export const OFFLINE = Object.freeze({
  CARGO_NET_OFFLINE: "true", npm_config_offline: "true", UV_OFFLINE: "1", PIP_NO_INDEX: "1",
  ...Object.fromEntries(["http_proxy", "https_proxy", "all_proxy"].flatMap((p) => [[p, DEAD], [p.toUpperCase(), DEAD]])),
  NO_PROXY: "", no_proxy: "", GIT_ALLOW_PROTOCOL: "file", GIT_SSH_COMMAND: "false", GIT_TERMINAL_PROMPT: "0",
});

const RUN = "run"; // a program call's method, in its key: no HTTP method is in lower case
const PREFIX = "⟦integrations:";
const ESCAPE = "⟦integrations:escape⟧";
const SECRET = "⟦integrations:secret⟧";
// A placeholder's name is a number, ? (any value of its kind), or a label a scenario gave a
// value (⟦integrations:commit:start⟧), which is replayed as itself.
const LABEL = "[A-Za-z][A-Za-z0-9_-]*";
const PLACEHOLDER_SOURCE = `⟦integrations:(?:escape|secret|([a-z][a-z0-9-]*):(\\d+|\\?|${LABEL}))⟧`;
const placeholders = () => new RegExp(PLACEHOLDER_SOURCE, "g");
const isPlaceholder = (text) => new RegExp(`^${PLACEHOLDER_SOURCE}$`).exec(text);
// A known value is replaced where it is a whole value or a path segment from this long,
// and inside other text from MIN_INSIDE, so a short one can't hit by chance.
const MIN_WHOLE = 4;
const MIN_INSIDE = 8;
// A secret shorter than this is not looked for in what would be written.
const MIN_SECRET = 4;

const URL_PARTS = /^([A-Za-z][A-Za-z0-9+.-]*):\/\/([^/?#]*)([^?#]*)(?:\?([^#]*))?(?:#.*)?$/;
const whole = (source) => new RegExp(`^(?:${source})$`);
const SHAPES = [
  ["date", whole("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?(?:Z|[+-]\\d{2}:?\\d{2})?")],
  ["http-date", whole("[A-Z][a-z]{2}, \\d{2} [A-Z][a-z]{2} \\d{4} \\d{2}:\\d{2}:\\d{2} GMT")],
  ["sha", whole("[0-9a-f]{40}")],
  ["token", whole("gh[opsur]_[A-Za-z0-9_]+")],
  ["digits", whole("[0-9]+")],
];
const GRAPHQL_NAME = /^\s*(?:query|mutation|subscription)\s+([A-Za-z_][A-Za-z0-9_]*)/;
const STAND_IN_EPOCH = Date.UTC(2000, 0, 1);

// A call the cassette has no recording of. Its message says which, the nearest recorded
// call and how they differ, and how to record it.
export class NoSnapshot extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// Recorded calls the code never made: the code changed, or the cassette is stale.
export class UnusedCalls extends NoSnapshot {}

// A secret the recorder saw would be written: the recording is not saved.
export class SecretInRecording extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// A cassette path that resolves outside the cassettes directory: nothing is read or
// written there.
export class CassettePathError extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// INTEGRATIONS_MODE asks for something this process may not do.
export class ModeError extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// A program, or an argv of one, no plugin's program block declares.
export class UndeclaredProgram extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// An argument is a secret's value, which any process on the machine can read.
export class SecretInArgv extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// --- record rules -------------------------------------------------------------------

const SECRET_HEADERS = ["Authorization", "Proxy-Authorization", "Cookie", "Set-Cookie"];
const MATCH = { url: "scheme+host+path+sorted-query", body: "json", graphql: null };

// extra over base, shallow per field: lists joined, objects merged, the rest replaced.
function merge(base, extra) {
  const merged = { ...base };
  for (const [key, value] of Object.entries(extra)) {
    if (key === "extends") continue;
    const old = merged[key];
    if (Array.isArray(old) && Array.isArray(value)) merged[key] = [...old, ...value.filter((v) => !old.includes(v))];
    else if (isObject(old) && isObject(value)) merged[key] = merge(old, value);
    else merged[key] = value;
  }
  return merged;
}

const isObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

function recordBlock(name, seen = []) {
  if (seen.includes(name)) throw new Error(`record rules extend themselves: ${[...seen, name].join(" -> ")}`);
  if (!(name in RECORD)) throw new Error(`no plugin or shared record rules ${name}`);
  const block = RECORD[name] ?? {};
  return block.extends ? merge(recordBlock(block.extends, [...seen, name]), block) : block;
}

// The record rules of pluginId, its extends merged, every field there, as registry.record
// gives them; a plugin with no record block, or none, gets the defaults.
export function record(pluginId) {
  let rules = {
    keep_headers: [], volatile: { headers: [], json: [], values: {} },
    secret: { headers: [...SECRET_HEADERS], json: [], query: [], form: [], env: [] }, match: { ...MATCH }, narrow: {}, customers: null, env: [],
  };
  if (pluginId && !pluginId.startsWith("_") && RECORD[pluginId]) rules = merge(rules, recordBlock(pluginId));
  return rules;
}

export const registry = Object.freeze({ record });

// --- programs ------------------------------------------------------------------------

// One word of an argv pattern as a regex for one argument: * is any text in it, (a|b)
// either, each of them a pattern too; anything else is itself.
function wordSource(token) {
  return (token.match(/\([^()]*\)|\*|[^()*]+|[()]/g) ?? []).map((part) => {
    if (part === "*") return "[^\\0]*";
    if (part.startsWith("(") && part.endsWith(")") && part.length > 1) return `(?:${part.slice(1, -1).split("|").map(wordSource).join("|")})`;
    return escapeRegExp(part);
  }).join("");
}

const argvRegexes = new Map();

// An argv pattern, such as "api -X (PUT|POST) *", as a regex for the arguments each
// followed by a NUL. ** is any arguments, and so is a last *. Not whole: a pattern the
// arguments start with, whose last * is one argument.
function argvRegex(pattern, whole = true) {
  const key = `${whole} ${pattern}`;
  if (!argvRegexes.has(key)) {
    const tokens = pattern.split(/\s+/).filter(Boolean);
    const source = tokens.map((token, i) => (token === "**" || (whole && token === "*" && i === tokens.length - 1) ? "(?:[^\\0]*\\0)*" : `${wordSource(token)}\\0`)).join("");
    argvRegexes.set(key, new RegExp(`^${source}${whole ? "$" : ""}`));
  }
  return argvRegexes.get(key);
}

const nulled = (words) => words.map((w) => `${w}\0`).join("");
export const argvMatches = (pattern, words) => argvRegex(pattern).test(nulled(words));

// A program's name, from argv[0] however it was written.
export const programName = (argv0) => argv0.split("/").at(-1);

// Every variable some plugin's record.secret.env names: one plugin's secret is no argument
// of another's program.
export const secretEnv = () => [...new Set(Object.values(RECORD).flatMap((r) => r.secret?.env ?? []))].sort();

// Whether a value is a secret the recording under transport has seen; of one that records
// nothing, never.
export function secretsOf(transport) {
  let at = transport;
  while (at && !at.isSecret) at = at.inner;
  return at ? (value) => at.isSecret(value) : () => false;
}

// An argument that names standard input.
const NAMES_INPUT = /(^|[=@])-$|(^|[=@/])dev\/stdin$/;

// The plugin an argv is a call of, and the first row of its program's operations that
// matches; null when none does: it is undeclared. operation is what the caller says it is,
// taken where the row names it in also.
export function programCall(argv, operation = null) {
  const program = argv.length ? PROGRAMS[programName(argv[0])] : undefined;
  if (!program) return null;
  let text = nulled(argv.slice(1));
  for (let left = true; left;) {
    left = false;
    for (const pattern of program.options ?? []) {
      const m = argvRegex(pattern, false).exec(text);
      if (m?.[0]) {
        text = text.slice(m[0].length);
        left = true;
      }
    }
  }
  const row = program.operations.find((o) => o.argv.some((p) => argvRegex(p).test(text)));
  return row ? [program.plugin, row.also?.find((o) => o.operation === operation) ?? row, text] : null;
}

// Whether a run of argv reads its standard input, as the real program would: its row says
// so (secret_input, input) or an argument names it. One no row matches reads none.
export function readsInput(argv) {
  const called = programCall(argv);
  if (!called) return false;
  const [, row, text] = called;
  if (row.secret_input || row.input === true || argv.slice(1).some((w) => NAMES_INPUT.test(w))) return true;
  return (row.input ?? []).some((p) => argvRegex(p).test(text));
}

// How a program ended: its exit (a signal's number, negative) and what it wrote, or the
// error that stopped it, "timeout" or "not installed".
export class ProgramResult {
  constructor(exit, stdout = new Uint8Array(), stderr = new Uint8Array(), error = null) {
    Object.assign(this, { exit, stdout, stderr, error });
  }

  get ok() {
    return this.exit === 0;
  }

  text() {
    return new TextDecoder().decode(this.stdout);
  }

  errorText() {
    return new TextDecoder().decode(this.stderr);
  }

  json() {
    const text = this.text();
    return text.trim() ? JSON.parse(text) : null;
  }
}

// A run of argv as its plugin's program block declares it, and the block's row for it.
// operation is what the caller says it is, where the row allows it.
// An argument may be no secret's value: of a variable any plugin's record.secret.env names,
// of a secret input, or one known(value) says a recording has seen (secretsOf).
// Throws SecretInArgv, then UndeclaredProgram; neither says a value.
export function programRequest(argv, { input = null, env: vars = {}, cwd = null, secretInput = false, operation = null, known = () => false } = {}) {
  if (!Array.isArray(argv) || !argv.length || !argv.every((a) => typeof a === "string")) throw new TypeError("argv is a program's name and its arguments, each text");
  const name = programName(argv[0]);
  const called = programCall(argv, operation);
  const secret = secretInput || Boolean(called?.[1].secret_input);
  const data = typeof input === "string" ? utf8(input) : input;
  // The caller's own variables, and this process's: a value set over another is still one.
  const secrets = new Set([env(), vars].flatMap((given) => secretEnv().map((n) => given[n])).filter(Boolean));
  if (secret && data?.length) for (const v of [textFrom(data), textFrom(data).trim()]) secrets.add(v);
  argv.forEach((arg, i) => {
    for (const value of [arg, arg.slice(arg.indexOf("=") + 1)]) {
      if (value.length >= MIN_SECRET && (secrets.has(value) || known(value))) throw new SecretInArgv(`argument ${i} of ${name} is a secret's value: pass it on standard input`);
    }
  });
  if (!called) throw new UndeclaredProgram(`no plugin declares the program call: ${argv.join(" ")}`);
  const [plugin, row] = called;
  return [{ argv: [...argv], name, input: data, env: { ...vars }, cwd, secretInput: secret, plugin, operation: row.operation, local: row.local }, row];
}

const textFrom = (bytes) => new TextDecoder().decode(bytes);
const isProgram = (request) => Array.isArray(request.argv);

// Whether a try's end is one another try may not meet: it ran out of time, or its program
// names the exit, or what it said, as transient.
export function transient(request, result) {
  if (result.error === "timeout") return true;
  const rule = PROGRAMS[request.name]?.transient ?? {};
  if (result.exit === null || result.exit === 0) return false;
  return Boolean(rule.exits?.includes(result.exit) || (rule.stderr && new RegExp(rule.stderr).test(result.errorText())));
}

const SHIMS = new Set(["integrations-shim", "integrations-shim.js"]);

function isShim(file) {
  try {
    return SHIMS.has(nodePath().basename(nodeFs().realpathSync(file)));
  } catch {
    return false;
  }
}

function executable(file) {
  const fs = nodeFs();
  try {
    if (!fs.statSync(file).isFile()) return false;
    fs.accessSync(file, fs.constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

// The file argv[0] is, on search (or under cwd, when it names a directory), and search
// without the directories in which it is integrations-shim: what runs is the real program,
// and what that runs is not recorded a second time.
export function findProgram(name, search, cwd = null) {
  const path = nodePath();
  if (name.includes("/")) {
    const file = path.resolve(cwd ?? globalThis.process.cwd(), name);
    return [executable(file) ? file : null, search];
  }
  const kept = search.split(path.delimiter).filter((d) => !isShim(path.join(d || ".", name)));
  const dir = kept.find((d) => executable(path.resolve(d || ".", name)));
  return [dir === undefined ? null : path.resolve(dir || ".", name), kept.join(path.delimiter)];
}

// Runs programs (Node): no shell, the program found on PATH here and nowhere else, its
// environment this process's with the request's variables over it. With no input it reads
// an empty one.
export function runProgram(request, timeout) {
  const vars = { ...env(), ...request.env };
  const [found, search] = findProgram(request.argv[0], vars.PATH ?? "/usr/bin:/bin", request.cwd);
  if (found === null) return new ProgramResult(null, undefined, undefined, "not installed");
  // The argv is a declared program's (programCall), and no shell reads it.
  const done = nodeModule("node:child_process").spawnSync(found, request.argv.slice(1), {
    input: request.input ?? "", cwd: request.cwd ?? undefined, env: { ...vars, PATH: search }, shell: false, maxBuffer: Infinity,
    ...(Number.isFinite(timeout) ? { timeout: Math.max(1, Math.ceil(timeout * 1000)) } : {}), killSignal: "SIGKILL",
  });
  if (done.error?.code === "ETIMEDOUT") return new ProgramResult(null, undefined, undefined, "timeout");
  if (done.error?.code === "EACCES") return new ProgramResult(null, undefined, undefined, "not installed");
  if (done.error && done.error.code !== "EPIPE") throw done.error;
  const exit = done.status ?? -(nodeModule("node:os").constants.signals[done.signal] ?? 1);
  return new ProgramResult(exit, new Uint8Array(done.stdout), new Uint8Array(done.stderr));
}

// --- gh api, and the listings a recording narrows --------------------------------------

// gh api's options that take a value, and those that shape what it prints.
const GH_VALUES = {
  "-X": "method", "--method": "method", "-H": "header", "--header": "header", "-f": "field", "--raw-field": "field", "-F": "field", "--field": "field",
  "--input": "input", "-q": "jq", "--jq": "jq", "-t": "template", "--template": "template", "--hostname": "hostname", "-p": "preview", "--preview": "preview", "--cache": "cache",
};
const GH_FLAGS = { "-i": "include", "--include": "include", "--paginate": "paginate", "--slurp": "slurp", "--silent": "silent", "--verbose": "verbose" };
const SHAPING = new Set(["jq", "template", "paginate", "include", "slurp", "silent", "verbose"]);

// The method, the path (without its query) and the options that shape the output of a
// gh api run; null for another.
export function ghApiCall(argv) {
  if (argv.length < 2 || programName(argv[0]) !== "gh" || argv[1] !== "api") return null;
  let method = null;
  let path = null;
  let body = false;
  const shaped = [];
  for (let i = 2; i < argv.length; i++) {
    const word = argv[i];
    const long = word.startsWith("--");
    const at = long ? word.indexOf("=") : -1;
    let option = at < 0 ? word : word.slice(0, at);
    let value = at < 0 ? null : word.slice(at + 1);
    if (!long && word.length > 2 && word.slice(0, 2) in GH_VALUES) [option, value] = [word.slice(0, 2), word.slice(2)];
    const kind = GH_VALUES[option] ?? GH_FLAGS[option];
    if (option in GH_VALUES && value === null) value = argv[++i] ?? "";
    if (kind === "method") method = value;
    else if (kind === "field" || kind === "input") body = true;
    else if (SHAPING.has(kind)) shaped.push(option);
    else if (kind === undefined && path === null && !word.startsWith("-")) path = word;
  }
  path = (path ?? "").replace(/^https?:\/\/[^/]+/, "").split("?")[0].replace(/^\/+/, "");
  if (path.replace(/\/+$/, "") === "graphql") body = true; // gh posts every GraphQL request, a query too
  return [(method ?? (body ? "POST" : "GET")).toUpperCase(), `/${path}`, shaped];
}

// The HTTP method a program run is, and its path where it has one: a gh api run's METHOD
// PATH, as a fault matches it; another's, the method its program row declares (method).
// null for a run no row declares a method for.
export function programHttp(argv) {
  const asked = ghApiCall(argv);
  if (asked !== null) return [asked[0], asked[1]];
  const method = programCall(argv)?.[1].method;
  return method ? [method, null] : null;
}

// A listing of the test org whose answer cannot be narrowed to the scenario's own, so it
// is not recorded.
export class CannotNarrow extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// A recording's git call that reaches a GitHub repository not of the test org: a name the
// scenario says (o/r) that nothing mapped, or another owner's. It is not made.
export class OutsideTestOrg extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

// The git operations that reach a remote: a recording against a test org makes them of its
// repositories alone.
const GIT_REMOTE = new Set(["git-push", "git-fetch", "git-ls-remote"]);
const GITHUB_REPO = /(?:^|[/@])github\.com[:/]([^/\s]+)\/([^/\s]+?)(?:\.git)?\/?$/i;
const REMOTE_NAME = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;
// The options of git's fetch, pull, push, ls-remote and clone that take the next argument as their value.
const GIT_VALUED = new Set(["-b", "-c", "-j", "-o", "--branch", "--config", "--deepen", "--depth", "--exec", "--filter",
  "--jobs", "--negotiation-tip", "--origin", "--push-option", "--receive-pack", "--reference", "--reference-if-able",
  "--refmap", "--repo", "--separate-git-dir", "--server-option", "--shallow-exclude", "--shallow-since", "--sort",
  "--template", "--upload-pack"]);

// The owners of the real repositories a recording names: the test org.
const testOwners = (names) => new Set(Object.keys(names).filter((k) => k.includes("/") && !isLabel(k)).map((k) => k.split("/")[0].toLowerCase()));

// The URL of the remote a git call reaches: its first argument that is no option, a URL, or
// a remote's name, whose URL run reads from git's configuration; origin's when it names
// none. null where that can't be told.
async function gitRemote(request, run) {
  const called = programCall(request.argv);
  const words = called ? called[2].split("\0").slice(0, -1) : [];
  if (!words.length || words[0] === "remote" || words[0] === "submodule") return null;
  const leading = request.argv.slice(1, request.argv.length - words.length);
  let word = "origin";
  for (let i = 1; i < words.length; i += 1) {
    if (words[i] === "--") {
      word = words[i + 1] ?? word;
      break;
    }
    if (GIT_VALUED.has(words[i])) i += 1;
    else if (!words[i].startsWith("-")) {
      word = words[i];
      break;
    }
  }
  if (word.includes("://") || GITHUB_REPO.test(word)) return word;
  if (!REMOTE_NAME.test(word)) return null;
  const argv = [request.argv[0], ...leading, "config", "--get", `remote.${word}.url`];
  const said = await run({ argv, name: programName(argv[0]), input: null, env: { ...request.env }, cwd: request.cwd, secretInput: false, plugin: request.plugin, operation: "git-local", local: true });
  return said.ok ? said.text().trim() : null;
}

// A fault that has no way to answer the call it matched.
export class FaultCannotApply extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

function pathRegex(pattern, org) {
  const as = { "{org}": escapeRegExp(org), "*": "[^/]+", "(": "(?:", "|": "|", ")": ")" };
  return new RegExp(`^${(pattern.match(/\{org\}|\*|[(|)]|[^{*(|)]+/g) ?? []).map((p) => as[p] ?? escapeRegExp(p)).join("")}$`, "i");
}

const urlPath = (url) => URL_PARTS.exec(url)?.[3] || "/";

// The method, the path and what shapes the answer of an API call, HTTP or gh's.
const askedOf = (request) => (isProgram(request) ? ghApiCall(request.argv) : [request.method.toUpperCase(), urlPath(request.url), []]);

// Which of its plugin's narrowed listings a call is, "repositories" or "names".
export function narrowing(request, rules) {
  const asked = askedOf(request);
  if (asked === null || asked[0] !== "GET") return null;
  const org = env()[TEST_ORG] || DEFAULT_TEST_ORG;
  return Object.entries(rules.narrow ?? {}).find(([, patterns]) => patterns.some((p) => pathRegex(p, org).test(asked[1])))?.[0] ?? null;
}

function jsonOf(data) {
  try {
    return JSON.parse(typeof data === "string" ? data : textFrom(data ?? new Uint8Array()));
  } catch {
    return null;
  }
}

// The variable or secret a call sets, if any.
function namesSet(method, path, body, argv = []) {
  if (argv.length > 3 && ["secret", "variable"].includes(argv[1]) && argv[2] === "set") return [argv[3].toUpperCase()];
  const m = /\/(?:variables|secrets)(?:\/([^/]+))?/.exec(path);
  if (!m || !["PUT", "POST", "PATCH"].includes(method)) return [];
  const name = m[1] ?? body?.name;
  return typeof name === "string" ? [name.toUpperCase()] : [];
}

function setBy(request) {
  const [method, path] = askedOf(request) ?? [null, ""];
  return namesSet(method, path, jsonOf(isProgram(request) ? request.input : request.body), request.argv);
}

// What a call a recording holds sets.
function setByRecorded({ kind, request }) {
  if (kind !== "program") return namesSet(request.method, urlPath(request.url), request.body?.json);
  const [method, path] = ghApiCall(request.argv) ?? [null, ""];
  return namesSet(method, path, request.input?.json, request.argv);
}

// A listing with only the scenario's entries, and how many were left out; an entry is
// told by its full name (repositories) or its name.
export function narrowList(kind, data, kept) {
  if (Array.isArray(data)) {
    if (data.some(Array.isArray)) { // gh's --slurp
      const pages = data.map((page) => narrowList(kind, page, kept));
      return [pages.map(([page]) => page), pages.reduce((n, [, out]) => n + out, 0)];
    }
    const [key, fold] = kind === "repositories" ? ["full_name", (s) => s.toLowerCase()] : ["name", (s) => s.toUpperCase()];
    const keep = new Set([...kept].map(fold));
    const left = data.filter((e) => isObject(e) && keep.has(fold(String(e[key] ?? ""))));
    return [left, data.length - left.length];
  }
  if (isObject(data)) {
    const field = ["repositories", "variables", "secrets"].find((f) => Array.isArray(data[f]));
    if (field) {
      const [left, out] = narrowList(kind, data[field], kept);
      return [{ ...data, [field]: left, ...(Number.isInteger(data.total_count) ? { total_count: Math.max(0, data.total_count - out) } : {}) }, out];
    }
  }
  throw new Error("its answer is no listing");
}

// --- values and placeholders --------------------------------------------------------

// The kind of a volatile value, from its shape; null for one never replaced.
export function kindOf(value, otherwise = "text") {
  if (value === null || value === undefined || typeof value === "boolean") return null;
  if (typeof value === "number") return Number.isInteger(value) ? "id" : "number";
  if (typeof value !== "string" || !value) return null;
  for (const [kind, shape] of SHAPES) if (shape.test(value)) return kind;
  return otherwise;
}

// The value a placeholder is replayed as: made from its name alone, of its kind's shape,
// and different for every name. A labelled one is itself.
export function standIn(kind, n) {
  if (typeof n !== "number") return placeholder(kind, n);
  const seed = sha256Hex(utf8(`integrations:${kind}:${n}`));
  const number = 7_000_000_000 + n * 1000 + (parseInt(seed.slice(0, 6), 16) % 1000);
  const at = new Date(STAND_IN_EPOCH + (n * 86400 + (parseInt(seed.slice(0, 8), 16) % 86400)) * 1000);
  if (kind === "sha") return seed.slice(0, 40);
  if (kind === "token" || kind === "secret") return `ghs_${seed.slice(0, 36)}`;
  if (kind === "date") return at.toISOString().replace(/\.\d{3}Z$/, "Z");
  if (kind === "http-date") return at.toUTCString();
  if (kind === "id") return number;
  if (kind === "number") return number + 0.5;
  if (kind === "digits") return String(number);
  return `${kind}-${seed.slice(0, 12)}`;
}

// A value as it reads inside text: a URL, a header, a string.
const textOf = (value) => (typeof value === "string" ? value : JSON.stringify(value));
const placeholder = (kind, n) => `⟦integrations:${kind}:${n}⟧`;
// Whether name is a labelled placeholder, ⟦integrations:KIND:LABEL⟧.
export function isLabel(name) {
  const m = isPlaceholder(name);
  return Boolean(m && m[2] && m[2] !== "?" && !/^\d+$/.test(m[2]));
}

// The placeholder a scenario's label for a value is: ⟦integrations:commit:start⟧. Throws
// for a label that is not a letter, then letters, digits, _ and -.
export function label(kind, name) {
  if (!new RegExp(`^${LABEL}$`).test(name ?? "") || !/^[a-z][a-z0-9-]*$/.test(kind)) throw new Error(`"${name}" is no label: a letter, then letters, digits, _ and -`);
  return placeholder(kind, name);
}

// Real text holding the prefix, escaped; a label the map knows is kept as it is.
function escapeText(text, labels = new Set()) {
  if (!text.includes(PREFIX)) return text;
  if (!labels.size) return text.split(PREFIX).join(ESCAPE);
  const keep = new RegExp([...labels].sort((a, b) => b.length - a.length).map(escapeRegExp).join("|"), "g");
  let out = "";
  let at = 0;
  for (const m of text.matchAll(keep)) {
    out += text.slice(at, m.index).split(PREFIX).join(ESCAPE) + m[0];
    at = m.index + m[0].length;
  }
  return out + text.slice(at).split(PREFIX).join(ESCAPE);
}
const escapeRegExp = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

// The text split into placeholders (true) and what lies between them.
function pieces(text) {
  const out = [];
  let at = 0;
  for (const m of text.matchAll(placeholders())) {
    if (m.index > at) out.push([false, text.slice(at, m.index)]);
    out.push([true, m[0]]);
    at = m.index + m[0].length;
  }
  if (at < text.length) out.push([false, text.slice(at)]);
  return out;
}

// pattern replaced by fn(match), but never inside a placeholder.
function subOutside(text, pattern, fn) {
  if (!pattern) return text;
  return pieces(text).map(([held, p]) => (held ? p : p.replace(pattern, (m) => fn(m)))).join("");
}

// INTEGRATIONS_NAMES: a JSON object from each real name a recording meets to the name the
// scenario gives it; {} when it is not set. Throws when it is not such an object.
export function namesFrom(vars = env()) {
  const raw = vars[NAMES];
  if (!raw) return {};
  let names = null;
  try {
    names = JSON.parse(raw);
  } catch {
    // reported below
  }
  if (!isObject(names) || !Object.entries(names).every(([k, v]) => k && typeof v === "string")) {
    throw new Error(`${NAMES} is a JSON object from each real name to the scenario's, not ${JSON.stringify(raw)}`);
  }
  return names;
}

// Each real name in names, where it is a whole word (not inside a longer name), as the
// scenario's; the longest first.
// names, and each real repository name's form with "_" for "-" as the scenario's name's,
// as code makes an identifier of a name (a variable's, a JSON key): never a label's, an
// org's or a slug's, nor one another name already says.
function underscored(names) {
  const more = {};
  for (const [real, said] of Object.entries(names)) {
    const repository = Object.keys(names).some((k) => k.includes("/") && k.split("/").slice(1).join("/") === real);
    if (real.includes("-") && !real.includes("/") && !isLabel(said) && repository) {
      const key = real.replaceAll("-", "_");
      if (!(key in more)) more[key] = said.replaceAll("-", "_");
    }
  }
  return { ...more, ...names };
}

function renamer(given) {
  const names = underscored(given);
  const real = Object.keys(names).filter((k) => k !== names[k]).sort((a, b) => b.length - a.length || cmp(a, b));
  if (!real.length) return null;
  const pattern = new RegExp(`(?<![A-Za-z0-9_.-])(?:${real.map(escapeRegExp).join("|")})(?![A-Za-z0-9_-])`, "g");
  return (text) => subOutside(text, pattern, (v) => names[v]);
}

class ValueMap {
  known = new Map(); // a value's text -> its placeholder
  rename = null;
  labels = new Set(); // the labelled placeholders, which text keeps as they are
  #inside;

  knownText(text) {
    return text.length >= MIN_WHOLE ? this.known.get(text) ?? null : null;
  }

  inside() {
    if (this.#inside === undefined) {
      const long = [...this.known.keys()].filter((k) => k.length >= MIN_INSIDE)
        .sort((a, b) => b.length - a.length || (a < b ? -1 : a > b ? 1 : 0));
      this.#inside = long.length ? new RegExp(long.map(escapeRegExp).join("|"), "g") : null;
    }
    return this.#inside;
  }

  learnt() {
    this.#inside = undefined;
  }
}

class Writer extends ValueMap {
  byValue = new Map();
  entries = {};
  counts = {};
  secrets = new Map(); // a secret value -> where it was seen
  salt = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
  hidden = {}; // another process's secret, salted and hashed -> its placeholder
  seen = []; // the secrets other processes saw: length, digest, where

  #hash(text) {
    return sha256Hex(utf8(this.salt + text));
  }

  // What the next process of the scenario needs to go on with this map. It is kept in the
  // harness's own directory, never in a cassette; a secret is in it only as its length and
  // a salted hash.
  state() {
    const values = [];
    const hidden = { ...this.hidden };
    for (const [key, name] of this.byValue) {
      if (this.entries[name].kind === "secret") hidden[this.#hash(canonical(JSON.parse(key)))] = name;
      else values.push([JSON.parse(key), name]);
    }
    const seen = [...this.secrets].map(([v, where]) => ({ length: [...v].length, digest: this.#hash(v), where }));
    const told = new Set(this.seen.map((e) => e.digest));
    return { salt: this.salt, entries: this.entries, counts: this.counts, values, hidden, seen: [...this.seen, ...seen.filter((e) => !told.has(e.digest))] };
  }

  restore(state) {
    Object.assign(this, { salt: state.salt, entries: { ...state.entries }, counts: { ...state.counts }, hidden: { ...state.hidden }, seen: [...state.seen] });
    for (const [value, name] of state.values) {
      this.byValue.set(JSON.stringify(value), name);
      if (!this.known.has(textOf(value))) this.known.set(textOf(value), name);
    }
    this.learnt();
  }

  // Whether value is a secret, one seen here or in another process.
  told(value) {
    return this.secrets.has(value) || this.seen.some((e) => e.digest === this.#hash(value));
  }

  // Where a secret another process saw was seen, if it is in text.
  leaked(text) {
    const chars = [...text];
    for (const length of new Set(this.seen.map((e) => e.length))) {
      const found = new Map(this.seen.filter((e) => e.length === length).map((e) => [e.digest, e.where]));
      for (let at = 0; at + length <= chars.length; at++) {
        const where = found.get(this.#hash(chars.slice(at, at + length).join("")));
        if (where) return where;
      }
    }
    return null;
  }

  constructor(names = {}) {
    super();
    this.rename = renamer(names);
    this.labels = new Set(Object.values(names).filter(isLabel));
  }

  // Each label in text is in the cassette's map, first seen at where.
  labelled(text, where) {
    for (const m of text.matchAll(placeholders())) {
      if (this.labels.has(m[0]) && !(m[0] in this.entries)) this.entries[m[0]] = { kind: m[1], first: where };
    }
  }

  volatile(value, kind, where) {
    const key = JSON.stringify(value);
    if (!this.byValue.has(key) && kind === "secret" && Object.keys(this.hidden).length) {
      const told = this.hidden[this.#hash(canonical(value))];
      if (told) this.byValue.set(key, told);
    }
    if (!this.byValue.has(key)) {
      this.counts[kind] = (this.counts[kind] ?? 0) + 1;
      const name = placeholder(kind, this.counts[kind]);
      this.byValue.set(key, name);
      this.entries[name] = { kind, first: where };
      if (kind !== "secret" && !this.known.has(textOf(value))) this.known.set(textOf(value), name);
      this.learnt();
    }
    return this.byValue.get(key);
  }

  secret(value, side, where) {
    this.sawSecret(value, where);
    if (side === "request" || value === null) return SECRET;
    return this.volatile(["secret", value], "secret", where);
  }

  sawSecret(value, where) {
    if (value !== null && typeof value === "object") {
      for (const v of Object.values(value)) this.sawSecret(v, where);
      return;
    }
    if (value === null || value === undefined || typeof value === "boolean") return;
    const text = textOf(value);
    if (text.length >= MIN_SECRET && !this.secrets.has(text)) this.secrets.set(text, where);
  }
}

class Reader extends ValueMap {
  values = new Map(); // a placeholder -> its stand-in, or the value it was bound to
  raw = false; // true: a volatile value no placeholder stands for is left as it is

  constructor(volatile) {
    super();
    for (const name of Object.keys(volatile ?? {})) {
      const m = isPlaceholder(name);
      if (!m || !m[1] || m[2] === "?") continue;
      if (isLabel(name)) this.labels.add(name);
      const value = standIn(m[1], /^\d+$/.test(m[2]) ? Number(m[2]) : m[2]);
      this.values.set(name, value);
      this.known.set(textOf(value), name);
    }
  }

  volatile(value, kind) {
    return this.known.get(textOf(value)) ?? (this.raw ? value : placeholder(kind, "?"));
  }

  // The same map, leaving a volatile value it does not know as it is.
  rawCopy() {
    const other = new Reader({});
    Object.assign(other, { values: this.values, known: this.known, labels: this.labels, raw: true });
    return other;
  }

  // name is value from now on: its stand-in no longer stands for it.
  bind(name, value) {
    const old = this.values.get(name);
    if (old !== undefined && this.known.get(textOf(old)) === name) this.known.delete(textOf(old));
    this.values.set(name, value);
    this.known.set(textOf(value), name);
    this.learnt();
  }

  secret() {
    return SECRET;
  }

  // Placeholders in recorded text as their stand-ins, the escape as it was.
  fillText(text) {
    return text.replace(placeholders(), (m) => (m === ESCAPE ? PREFIX : textOf(this.standIn(m))));
  }

  standIn(name) {
    if (this.values.has(name)) return this.values.get(name);
    const m = isPlaceholder(name);
    const n = m?.[2] && m[2] !== "?" ? m[2] : "0";
    return standIn(m?.[1] ?? "secret", /^\d+$/.test(n) ? Number(n) : n);
  }

  fill(value) {
    if (Array.isArray(value)) return value.map((v) => this.fill(v));
    if (isObject(value)) return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, this.fill(v)]));
    if (typeof value === "string") return isPlaceholder(value) && value !== ESCAPE ? this.standIn(value) : this.fillText(value);
    return value;
  }
}

// --- JSONPath-lite --------------------------------------------------------------------

// $.a.b, $..key, $.a[*].b, $.a.* as steps: ["child", name], ["any", name] for a name at
// any depth, ["index", "*"].
export function parsePath(text) {
  const rest = text.startsWith("$") ? text.slice(1) : text;
  return [...rest.matchAll(/\.\.([A-Za-z0-9_*-]+)|\.([A-Za-z0-9_*-]+)|\[\*\]/g)]
    .map((m) => (m[1] ? ["any", m[1]] : m[2] ? ["child", m[2]] : ["index", "*"]));
}

export function pathMatches(steps, path) {
  if (!steps.length) return !path.length;
  const [how, name] = steps[0];
  if (how === "index") return path.length > 0 && typeof path[0] === "number" && pathMatches(steps.slice(1), path.slice(1));
  if (how === "child") return path.length > 0 && (name === "*" || path[0] === name) && pathMatches(steps.slice(1), path.slice(1));
  return path.some((p, i) => (name === "*" || p === name) && pathMatches(steps.slice(1), path.slice(i + 1)));
}

const dotted = (path) => path.map(String).join(".");

// --- normalising ------------------------------------------------------------------------

const utf8 = (text) => new TextEncoder().encode(text);
const strictUtf8 = new TextDecoder("utf-8", { fatal: true });

class Normaliser {
  constructor(rules, values) {
    this.rules = rules;
    this.map = values;
    this.volatilePaths = rules.volatile.json.map(parsePath);
    this.secretPaths = rules.secret.json.map(parsePath);
    this.patterns = Object.entries(rules.volatile.values).map(([kind, rx]) => [kind, new RegExp(rx, "g")]);
    this.keep = new Map(rules.keep_headers.map((h) => [h.toLowerCase(), h]));
    this.volatileHeaders = new Set(rules.volatile.headers.map((h) => h.toLowerCase()));
    this.secretHeaders = new Set(rules.secret.headers.map((h) => h.toLowerCase()));
    this.secretQuery = new Set(rules.secret.query);
    this.secretPairs = rules.secret.query.map((n) => new RegExp(`(?<=[?&]${escapeRegExp(n)}=)[^&#]+`, "g"));
    this.secretForm = new Set(rules.secret.form);
  }

  text(text, where) {
    text = escapeText(text, this.map.labels);
    if (this.map.rename) { // before the volatile patterns: a labelled sha is its label
      text = this.map.rename(text);
      if (this.map instanceof Writer && this.map.labels.size) this.map.labelled(text, where);
    }
    const found = this.map.knownText(text);
    if (found) return found;
    text = subOutside(text, this.map.inside(), (v) => this.map.known.get(v));
    for (const [kind, pattern] of this.patterns) text = subOutside(text, pattern, (v) => this.map.volatile(v, kind, where));
    return text;
  }

  url(url, where) {
    for (const token of this.map.labels) { // a label sent back in a URL, percent-encoded or not
      for (const encoded of [encodeURI(token), encodeURIComponent(token)]) url = url.split(encoded).join(token);
    }
    const m = URL_PARTS.exec(url);
    if (!m) return this.text(url, where);
    const scheme = m[1].toLowerCase();
    const host = m[2].toLowerCase();
    const path = (m[3] || "/").split("/").map((segment) => (segment ? this.text(segment, where) : "")).join("/");
    const side = where.split(".")[2] ?? "request";
    const pairs = [];
    for (const pair of (m[4] ?? "").split("&")) {
      if (!pair) continue;
      const at = pair.indexOf("=");
      const [name, eq, value] = at < 0 ? [pair, "", ""] : [pair.slice(0, at), "=", pair.slice(at + 1)];
      pairs.push([name, eq, this.secretQuery.has(name) ? this.map.secret(value, side, where) : this.text(value, where)]);
    }
    pairs.sort((a, b) => cmp(a[0], b[0]) || cmp(a[2], b[2]));
    return `${scheme}://${host}${path}` + (pairs.length ? `?${pairs.map((p) => p.join("")).join("&")}` : "");
  }

  headers(headers, side, where) {
    const lower = new Map(Object.entries(headers).map(([k, v]) => [k.toLowerCase(), v]));
    // By the rules' names, in their order, in both languages.
    for (const name of this.rules.secret.headers) if (lower.has(name.toLowerCase())) this.secretHeader(lower.get(name.toLowerCase()), `${where}.${name}`);
    const kept = {};
    for (const out of this.rules.keep_headers) {
      const low = out.toLowerCase();
      if (this.secretHeaders.has(low) || !lower.has(low) || out in kept) continue;
      const value = lower.get(low);
      kept[out] = this.volatileHeaders.has(low)
        ? this.map.volatile(value, kindOf(value, "header") ?? "header", `${where}.${out}`)
        : this.text(value, `${where}.${out}`);
    }
    return kept;
  }

  secretHeader(value, where) {
    if (!(this.map instanceof Writer)) return;
    this.map.sawSecret(value, where);
    const rest = value.trim().split(/\s+/);
    if (rest.length > 1) this.map.sawSecret(value.trim().slice(rest[0].length).trim(), where);
  }

  json(value, side, where, path) {
    if (path.length && value !== null && this.secretPaths.some((s) => pathMatches(s, path))) {
      return this.map.secret(value, side, `${where}.${dotted(path)}`);
    }
    if (Array.isArray(value)) return value.map((v, i) => this.json(v, side, where, [...path, i]));
    // A key that is a real name (a test repository's, as code keys a map by it) is the
    // scenario's too; the rules' paths still name the keys as they are.
    if (isObject(value)) return Object.fromEntries(Object.entries(value).map(([k, v]) => [this.map.rename ? this.map.rename(k) : k, this.json(v, side, where, [...path, k])]));
    if (path.length && this.volatilePaths.some((s) => pathMatches(s, path))) {
      const kind = kindOf(value);
      if (kind) return this.map.volatile(value, kind, `${where}.${dotted(path)}`);
    }
    if (typeof value === "string") return this.text(value, `${where}.${dotted(path)}`);
    if (typeof value === "number") return this.map.knownText(JSON.stringify(value)) ?? value;
    return value;
  }

  body(raw, side, where, name = "body") {
    if (!raw?.length) return null;
    let text;
    try {
      text = strictUtf8.decode(raw);
    } catch {
      return { base64: toBase64(raw) };
    }
    if ((this.rules.match.body ?? "json") === "json" && ["{", "["].includes(text.trimStart()[0])) {
      try {
        return { json: this.json(JSON.parse(text), side, `${where}.${name}`, []) };
      } catch (err) {
        if (!(err instanceof SyntaxError)) throw err;
      }
    }
    const form = this.form(text, side, `${where}.${name}`);
    return { text: form ?? this.text(text, `${where}.${name}`) };
  }

  // A form body (name=value&...) holding a field secret.form names: those fields' values
  // replaced, as secret query parameters are, in both their sent and their decoded form;
  // the other fields as text. null for a body that is no such form.
  form(text, side, where) {
    if (!this.secretForm.size || !FORM.test(text)) return null;
    const pairs = text.split("&").map((pair) => {
      const at = pair.indexOf("=");
      return at < 0 ? [pair, "", ""] : [pair.slice(0, at), "=", pair.slice(at + 1)];
    });
    if (!pairs.some(([name]) => this.secretForm.has(formDecode(name)))) return null;
    return pairs.map(([name, eq, value]) => {
      if (!this.secretForm.has(formDecode(name))) return name + eq + this.text(value, `${where}.${name}`);
      if (this.map instanceof Writer) this.map.sawSecret(formDecode(value), `${where}.${name}`);
      return name + eq + this.map.secret(value, side, `${where}.${name}`);
    }).join("&");
  }

  // One of a program's arguments: JSON by its paths, else text, and each part of a path
  // that is a known value as its placeholder, as in a URL.
  argument(arg, where) {
    if (arg.startsWith("{") || arg.startsWith("[")) {
      try {
        return canonical(this.json(JSON.parse(arg), "request", where, []));
      } catch (err) {
        if (!(err instanceof SyntaxError)) throw err;
      }
    }
    for (const pattern of this.secretPairs) arg = arg.replace(pattern, (m) => this.map.secret(m, "request", where));
    if (arg.includes(SECRET)) return arg.split(SECRET).map((p) => (p ? this.argument(p, where) : "")).join(SECRET); // the rest is text
    const text = this.text(arg, where);
    if (!text.includes("/")) return text;
    return text.split("/").map((p) => this.map.knownText(p) ?? p).join("/");
  }

  // request.env is what the program saw of the plugin's variables (seenBy).
  programRequest(request, where) {
    const argv = [request.name, ...request.argv.slice(1).map((a, i) => this.argument(a, `${where}.argv.${i + 1}`))];
    const vars = {};
    for (const name of this.rules.env) if (name in request.env) vars[name] = this.text(request.env[name], `${where}.env.${name}`);
    for (const name of this.rules.secret.env) {
      vars[name] = request.env[name] ? "present" : "absent";
      if (this.map instanceof Writer && request.env[name]) this.map.sawSecret(request.env[name], `${where}.env.${name}`);
    }
    let sent = null;
    if (request.input?.length && request.secretInput) {
      sent = { text: SECRET };
      if (this.map instanceof Writer) for (const text of [textFrom(request.input), textFrom(request.input).trim()]) this.map.sawSecret(text, `${where}.input`);
    } else if (request.input?.length) {
      sent = this.body(request.input, "request", where, "input");
      if (request.input.length > DIGEST_OVER) sent = digest(sent);
    }
    return { argv, input: sent, env: vars };
  }

  programResult(result, where) {
    if (result.exit === null) return { exit: null, error: result.error || "no answer" };
    const [stdout, stderr] = [["stdout", result.stdout], ["stderr", result.stderr]].map(([name, raw]) => this.body(raw, "response", where, name) ?? { text: "" });
    return { exit: result.exit, stdout, stderr };
  }

  request(request, where) {
    let body = this.body(request.body, "request", where);
    if (request.body && request.body.length > DIGEST_OVER) body = digest(body);
    return { method: request.method.toUpperCase(), url: this.url(request.url, `${where}.url`), headers: this.headers(request.headers, "request", `${where}.headers`), body };
  }

  response(response, where) {
    if (response.status === null) return { status: null, headers: {}, body: null, error: response.error || "no answer" };
    return { status: response.status, headers: this.headers(response.headers, "response", `${where}.headers`), body: this.body(response.body, "response", where) };
  }
}

// The request, its variables those of the plugin's rules, as the program sees them: its
// own over this process's.
function seenBy(request, rules) {
  const merged = { ...env(), ...request.env };
  return { ...request, env: Object.fromEntries([...rules.env, ...rules.secret.env].filter((n) => n in merged).map((n) => [n, merged[n]])) };
}

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

// JSON with sorted keys and no spaces: what a body's digest and its match read.
export function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (isObject(value)) return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`).join(",")}}`;
  return JSON.stringify(value ?? null);
}

// A normalised request body as its SHA-256 and length.
export function digest(body) {
  if (body === null || "sha256" in body) return body;
  const data = "json" in body ? utf8(canonical(body.json)) : "text" in body ? utf8(body.text) : fromBase64(body.base64);
  return { sha256: sha256Hex(data), length: data.length };
}

// A GraphQL body as its operation's name and variables, when the plugin matches so.
function graphql(body, rules) {
  if (rules.match.graphql !== "query-name+variables" || !body || !("json" in body)) return body;
  const query = isObject(body.json) ? body.json.query : undefined;
  if (typeof query !== "string") return body;
  let name = body.json.operationName;
  if (!name) name = GRAPHQL_NAME.exec(query)?.[1] ?? query.split(/\s+/).filter(Boolean).join(" ");
  return { graphql: { operation: name, variables: body.json.variables ?? null } };
}

// --- requests and answers as fetch has them ---------------------------------------------------

// What a fetch was asked, as a transport reads it: method, url, headers (an object),
// body (bytes or null), and the call's plugin, operation and timeout from a Caller.
export async function readRequest(url, init = {}) {
  const given = typeof Request !== "undefined" && url instanceof Request ? url : null;
  const headers = {};
  new Headers(init.headers ?? given?.headers ?? {}).forEach((v, k) => {
    headers[k] = v;
  });
  let body = init.body ?? null;
  if (body === null && given && given.body) body = new Uint8Array(await given.arrayBuffer());
  if (typeof body === "string") body = utf8(body);
  else if (body instanceof ArrayBuffer) body = new Uint8Array(body);
  else if (ArrayBuffer.isView(body)) body = new Uint8Array(body.buffer, body.byteOffset, body.byteLength);
  else if (typeof URLSearchParams !== "undefined" && body instanceof URLSearchParams) body = utf8(body.toString());
  else if ((typeof FormData !== "undefined" && body instanceof FormData) || (typeof Blob !== "undefined" && body instanceof Blob)) {
    // Encoded as fetch would send it, with the Content-Type (a form's boundary) it would add.
    const encoded = new Request("https://body.invalid/", { method: "POST", body });
    body = new Uint8Array(await encoded.arrayBuffer());
    if (!("content-type" in headers) && encoded.headers.get("content-type")) headers["content-type"] = encoded.headers.get("content-type");
  } else if (body !== null) throw new TypeError("a transport here reads a text, bytes, form or blob body only");
  const { plugin = null, operation = null, timeout = Infinity } = init.integrations ?? {};
  return { method: (init.method ?? given?.method ?? "GET").toUpperCase(), url: given ? given.url : String(url), headers, body, plugin, operation, timeout };
}

const NULL_BODY = new Set([101, 204, 205, 304]);

// A string body would get a Content-Type of its own, which the recording didn't have.
function answer(status, body, headers) {
  return new Response(NULL_BODY.has(status) ? null : typeof body === "string" ? utf8(body) : body, { status, headers });
}

async function readAnswer(response) {
  const headers = {};
  response.headers.forEach((v, k) => {
    headers[k] = v;
  });
  return { status: response.status, headers, body: new Uint8Array(await response.arrayBuffer()), error: null };
}

const asTransport = (t) => (typeof t === "function" ? { fetch: t } : t);
const noAnswer = (error) => new TypeError(String(error ?? "no answer").replace(/^no answer: /, ""));

// --- the cassette ---------------------------------------------------------------

function oldAnswer(found) {
  if ("error" in found) return { status: null, headers: {}, body: null, error: found.error };
  return { status: found.status, headers: { ...(found.headers ?? {}) }, body: "text" in found ? { text: found.text } : { json: found.json ?? null } };
}

function nodeModule(name) {
  const found = globalThis.process?.getBuiltinModule?.(name);
  if (!found) throw new Error("a cassette file needs Node 22.3 or later to be read or written: give its data instead");
  return found;
}

const nodeFs = () => nodeModule("node:fs");
const nodePath = () => nodeModule("node:path");

// p made absolute, without folding its ".." into what comes before, which a symlink may
// change: resolved() follows each part as the file system would.
function absolute(p) {
  const path = nodePath();
  const text = String(p).replace(/[\\/]+$/, "") || path.sep;
  return path.isAbsolute(text) ? text : `${globalThis.process.cwd()}${path.sep}${text}`;
}

// p with every symlink followed and every "." and ".." taken, as Python's Path.resolve()
// gives it: the parts that exist as the file system resolves them, the rest as written.
function resolved(p, hops = 0) {
  const fs = nodeFs();
  const path = nodePath();
  const start = absolute(p);
  let at = path.parse(start).root;
  for (const part of start.slice(at.length).split(/[\\/]+/)) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      at = path.dirname(at);
      continue;
    }
    const next = path.join(at, part);
    let link = null;
    try {
      if (fs.lstatSync(next).isSymbolicLink()) link = fs.readlinkSync(next);
    } catch (err) {
      if (err?.code !== "ENOENT" && err?.code !== "ENOTDIR") throw err;
    }
    if (link === null) {
      at = next;
      continue;
    }
    if (hops >= 40) throw new CassettePathError(`${p}: too many symlinks`);
    at = resolved(path.isAbsolute(link) ? link : `${at}${path.sep}${link}`, hops + 1);
  }
  return at;
}

// The directory cassettes are written in, and an environment-named one read from,
// resolved: INTEGRATIONS_CASSETTES when it is set, else the directory holding
// INTEGRATIONS_CASSETTE, else the directory of given; null with none of them. A
// cassette's own name is not resolved here, so one that is a symlink out of its
// directory still lands outside it.
export function cassettesDir(given = null) {
  const vars = env();
  if (vars[CASSETTES]) return resolved(vars[CASSETTES]);
  const named = vars[CASSETTE] || given;
  if (!named) return null;
  const whole = absolute(named);
  return resolved(whole.slice(0, whole.lastIndexOf(nodePath().sep)) || nodePath().sep);
}

function refused(p, target, root) {
  return new CassettePathError(`the cassette ${p} is at ${target}, outside the cassettes directory ${root}: cassettes go in ${CASSETTES}, else beside ${CASSETTE}`);
}

const within = (target, root) => target.startsWith(root.endsWith(nodePath().sep) ? root : `${root}${nodePath().sep}`);

// p resolved, symlinks followed, when that is inside root (by default cassettesDir(p));
// else CassettePathError.
export function cassettePath(p, root = null) {
  const base = root === null ? cassettesDir(p) : resolved(root);
  const target = resolved(p);
  if (base === null || !within(target, base)) throw refused(p, target, base);
  return target;
}

function load(source) {
  if (typeof source !== "string") return [source, source.scenario || source.description || "a cassette"];
  const data = JSON.parse(nodeFs().readFileSync(source, "utf8"));
  return [data, data.scenario || source.split("/").pop().replace(/\.[^.]*$/, "")];
}

// What the processes of one scenario tell each other, in a harness's directory: a log of
// entries, each a JSON line, under one lock (hold(fn)). As transports.py's Shared, which
// reads and writes the same files.
export class Shared {
  static WAIT_MS = 20_000;

  constructor(directory) {
    this.directory = nodeFs().realpathSync(directory);
    this.readTo = 0;
    this.depth = 0;
  }

  #file(name) {
    return nodePath().join(this.directory, name);
  }

  hold(fn) {
    const fs = nodeFs();
    if (this.depth === 0) {
      const until = Date.now() + Shared.WAIT_MS;
      for (;;) {
        try {
          fs.mkdirSync(this.#file("lock"), { mode: 0o700 });
          break;
        } catch (err) {
          if (err?.code !== "EEXIST") throw err;
          if (Date.now() > until) throw new ModeError(`${SHARED}: another process has held lock for ${Shared.WAIT_MS / 1000} s`);
          Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10);
        }
      }
    }
    this.depth += 1;
    try {
      return fn();
    } finally {
      this.depth -= 1;
      if (this.depth === 0) fs.rmdirSync(this.#file("lock"));
    }
  }

  // The entries since the last time, this process's own among them.
  news() {
    const fs = nodeFs();
    if (!fs.existsSync(this.#file("calls.jsonl"))) return [];
    const all = fs.readFileSync(this.#file("calls.jsonl"));
    const fresh = all.subarray(this.readTo).toString("utf8");
    this.readTo = all.length;
    return fresh.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
  }

  tell(entry) {
    nodeFs().appendFileSync(this.#file("calls.jsonl"), `${JSON.stringify({ pid: globalThis.process.pid, ...entry })}\n`);
  }

  state() {
    const fs = nodeFs();
    return fs.existsSync(this.#file("recording.json")) ? JSON.parse(fs.readFileSync(this.#file("recording.json"), "utf8")) : null;
  }

  keepState(state) {
    nodeFs().writeFileSync(this.#file("recording.json"), JSON.stringify(state));
  }
}

// The scenario's shared directory, INTEGRATIONS_SHARED; null when it is not set.
export const sharedFrom = (vars = env()) => (vars[SHARED] ? new Shared(vars[SHARED]) : null);
const holding = (shared, fn) => (shared ? shared.hold(fn) : fn());
const others = (shared) => (shared ? shared.news().filter((e) => e.pid !== globalThis.process.pid) : []);

const env = () => globalThis.process?.env ?? {};

// A transport that answers from a recording: path (or the data itself), in
// integrations.cassette/1 or the older { responses } format, the shared vectors among
// them. A request finds its recorded call by plugin, operation, method, URL (scheme,
// host, path, the query sorted) and body, each normalised as the plugin's record rules
// say, and is answered with the first such call not answered yet; an old-format list
// answers in turn, its last one for good. With none left, it throws NoSnapshot. mode is
// the INTEGRATIONS_MODE it runs under: in record mode close() only warns.
// A program call finds its by plugin, operation, argv, input and variables, the same way; a
// local one is run by run, the network shut, and never looked for. shared is what it shares
// with the scenario's other processes.
// A form body: name=value pairs joined by &, nothing else.
const FORM = /^[^=&\s{[]+=[^&\s]*(?:&[^=&\s]+=[^&\s]*)*$/;
const formDecode = (text) => {
  try {
    return decodeURIComponent(text.replaceAll("+", " "));
  } catch {
    return text;
  }
};

export class Cassette {
  sent = [];
  missing = null; // what every call is told, when there is no cassette

  constructor(path, { plugins = registry, mode, run = runProgram, shared = null } = {}) {
    const [data, scenario] = load(path);
    Object.assign(this, { runner: run, shared, scenario, plugins, mode: mode ?? env()[MODE] ?? "live" });
    let volatile = {};
    if (data.responses) this.calls = Cassette.#old(data.responses);
    else if (data.format === FORMAT) {
      const current = data.current ?? {};
      volatile = current.volatile ?? {};
      this.calls = (current.calls ?? []).map((c) => ({ plugin: c.plugin ?? null, operation: c.operation ?? null, kind: c.kind ?? "http", request: c.request, response: c.kind === "program" ? c.result : c.response, sticky: false, used: 0, taken: false }));
    } else throw new Error(`${scenario} is not a cassette: no format ${FORMAT} and no responses`);
    this.reader = new Reader(volatile);
    this.loose = new Set(Object.entries(volatile).filter(([n, e]) => (e.first ?? "").split(".")[2] === "request" && !isLabel(n)).map(([n]) => n));
  }

  static #old(responses) {
    const calls = [];
    for (const [key, found] of Object.entries(responses)) {
      const at = key.indexOf(" ");
      const [method, url] = at < 0 ? [key, ""] : [key.slice(0, at), key.slice(at + 1)];
      const answers = Array.isArray(found) ? found : [found];
      answers.forEach((a, i) => calls.push({ plugin: null, operation: null, kind: "http", taken: false, request: { method, url, body: "*" }, response: oldAnswer(a), sticky: i === answers.length - 1, used: 0 }));
    }
    return calls;
  }

  // A placeholder first seen in a request, and not yet bound, is a value the code made
  // itself, which matches any value of its kind.
  #loosen(text) {
    return text.replace(placeholders(), (m, kind) => (this.loose.has(m) ? placeholder(kind, "?") : m));
  }

  #bodyKey(body, rules) {
    if (body !== null && body !== undefined && !("sha256" in body) && this.loose.size) body = JSON.parse(this.#loosen(JSON.stringify(body)));
    return canonical(graphql(body ?? null, rules));
  }

  #recordedKey(call, rules) {
    const { request } = call;
    if (call.kind === "program") return this.#programKey(request, rules);
    if (call.plugin === null) return [request.method.toUpperCase(), new Normaliser(rules, new Reader({})).url(request.url, "url"), "*"];
    return [request.method.toUpperCase(), this.#loosen(request.url), this.#bodyKey(request.body ?? null, rules)];
  }

  // A program call's argv, and its input and variables, as it is matched by.
  #programKey(request, rules) {
    const [argv, rest] = Cassette.#programTexts(request, rules);
    const digested = request.input && "sha256" in request.input;
    return [RUN, this.#loosen(argv), digested ? rest : this.#loosen(rest)];
  }

  static #programTexts(request, rules) {
    const vars = Object.fromEntries(Object.entries(request.env ?? {}).filter(([n]) => rules.env.includes(n)));
    return [canonical(request.argv), canonical({ env: vars, input: request.input ?? null })];
  }

  #liveKey(request, rules) {
    const asked = new Normaliser(rules, this.reader).request(request, "calls.?.request");
    asked.url = this.#loosen(asked.url);
    return [asked.method, asked.url, this.#bodyKey(asked.body, rules)];
  }

  fetch = async (url, init = {}) => {
    const request = await readRequest(url, init);
    this.sent.push(request);
    const rules = this.plugins.record(request.plugin);
    return this.#answer(this.#find(request, this.#liveKey(request, rules), rules).response);
  };

  run = async (request, timeout) => {
    if (request.local) return this.runner({ ...request, env: { ...request.env, ...OFFLINE } }, timeout);
    this.sent.push(request);
    const rules = this.plugins.record(request.plugin);
    const seen = seenBy(request, rules);
    const asked = new Normaliser(rules, this.reader).programRequest(seen, "calls.?.request");
    const recorded = this.#find(seen, this.#programKey(asked, rules), rules).response;
    if (recorded.exit === null || recorded.exit === undefined) return new ProgramResult(null, undefined, undefined, recorded.error || "no answer");
    return new ProgramResult(recorded.exit, this.#bytes(recorded.stdout), this.#bytes(recorded.stderr));
  };

  // The recorded call that answers request, counted as used.
  #find(request, key, rules) {
    if (this.missing !== null) throw new NoSnapshot(this.missing);
    return holding(this.shared, () => {
      this.#hear();
      const [found, bound] = this.#match(request, key, rules);
      if (found === null) throw new NoSnapshot(this.#noSnapshot(request, key, rules));
      this.#bind(bound);
      found.used += 1;
      this.shared?.tell({ cassette: this.scenario, call: this.calls.indexOf(found), bound: Object.fromEntries(bound) });
      return found;
    });
  }

  #match(request, key, rules) {
    let found = null;
    for (const call of this.calls) {
      if (call.plugin !== null && request.plugin && (call.plugin !== request.plugin || call.operation !== request.operation)) continue;
      const want = this.#recordedKey(call, rules);
      if (want[0] !== key[0] || want[1] !== key[1] || (want[2] !== "*" && want[2] !== key[2])) continue;
      if (!call.used && !call.taken) {
        const bound = this.#bindings(call, request, rules);
        if (bound === null) continue;
        return [call, bound];
      }
      if (call.sticky && found === null) found = call;
    }
    return [found, new Map()];
  }

  #bind(bound) {
    for (const [name, value] of bound) {
      this.reader.bind(name, value);
      this.loose.delete(name);
    }
  }

  // What the scenario's other processes answered and bound since the last call.
  #hear() {
    for (const entry of others(this.shared)) {
      if (entry.cassette !== this.scenario) continue;
      this.calls[entry.call].taken = true;
      this.#bind(Object.entries(entry.bound));
    }
  }

  // The values request sends where call's recorded request holds a loose placeholder:
  // each one binds it. Empty when there is none; null when they do not fit the map: one
  // placeholder sent as two values, or a value that is already another placeholder's.
  #bindings(call, request, rules) {
    const found = new Map();
    if (call.plugin === null || !this.loose.size) return found;
    const recorded = call.request;
    const program = call.kind === "program";
    const body = (program ? recorded.input : recorded.body) ?? null;
    if (body !== null && "sha256" in body) return found;
    const texts = program ? Cassette.#programTexts(recorded, rules) : [recorded.url, canonical(graphql(body, rules))];
    if (!texts.some((t) => [...t.matchAll(placeholders())].some((m) => this.loose.has(m[0])))) return found;
    const normaliser = new Normaliser(rules, this.reader.rawCopy());
    const raw = program ? normaliser.programRequest(request, "calls.?.request") : normaliser.request(request, "calls.?.request");
    const sent = program ? Cassette.#programTexts(raw, rules) : [raw.url, canonical(graphql(raw.body, rules))];
    for (const [i, text] of texts.entries()) {
      const [pattern, groups] = bindingPattern(text, this.loose, program || i === 1);
      const m = pattern.exec(sent[i]);
      if (m === null) return new Map();
      for (const [group, [name, how]] of Object.entries(groups)) {
        const value = boundValue(m.groups[group], how);
        if (typeof value === "string" && isPlaceholder(value)) {
          if (value !== name) return null;
          continue;
        }
        if (found.has(name) && textOf(found.get(name)) !== textOf(value)) return null;
        found.set(name, value);
      }
    }
    const seen = new Set();
    for (const [name, value] of found) {
      const known = this.reader.known.get(textOf(value));
      if ((known !== undefined && known !== name) || seen.has(textOf(value))) return null;
      seen.add(textOf(value));
    }
    return found;
  }

  // What was replayed: how many calls the cassette holds, which of them (by index)
  // answered, how many requests were sent and how many were answered.
  report() {
    return { calls: this.calls.length, used: this.calls.flatMap((c, i) => (c.used ? [i] : [])), sent: this.sent.length, answered: this.calls.reduce((n, c) => n + c.used, 0) };
  }

  #answer(recorded) {
    if (recorded.status === null || recorded.status === undefined) throw noAnswer(recorded.error);
    const headers = Object.fromEntries(Object.entries(recorded.headers ?? {}).map(([k, v]) => [k, this.reader.fillText(v)]));
    return answer(recorded.status, this.#bytes(recorded.body), headers);
  }

  #bytes(body) {
    if (body && "json" in body) return utf8(pythonJson(this.reader.fill(body.json)));
    if (body && "text" in body) return utf8(this.reader.fillText(body.text));
    return body && "base64" in body ? fromBase64(body.base64) : new Uint8Array();
  }

  #noSnapshot(request, key, rules) {
    const lines = [`no recorded call in ${this.scenario} for ${describe(request.plugin, request.operation, key)}`];
    let best = null;
    let bestScore = -1;
    this.calls.forEach((call, i) => {
      const want = this.#recordedKey(call, rules);
      const same = [null, request.plugin].includes(call.plugin) && [null, request.operation].includes(call.operation);
      let score = 4 * same + 2 * (want[0] === key[0]) + 3 * (want[1] === key[1]) + (want[2] === "*" || want[2] === key[2]);
      score = 2 * score + (!call.used && !call.taken);
      if (score > bestScore) [best, bestScore] = [[i, call, want], score];
    });
    if (best === null) lines.push("nearest: none, the cassette has no calls");
    else {
      const [i, call, want] = best;
      let used = call.taken ? ", already answered in another process" : "";
      if (call.used) used = `, already answered ${call.used} time${call.used !== 1 ? "s" : ""}`;
      lines.push(`nearest: call ${i}, ${describe(call.plugin, call.operation, want)}${used}`);
      lines.push(...differences(want, key));
    }
    lines.push(`record it: pubtest record "${this.scenario}"`);
    return lines.join("\n");
  }

  // A recorded call as "plugin operation METHOD url", or its argv.
  describe(call) {
    const key = call.kind === "program" ? [RUN, canonical(call.request.argv)] : [call.request.method.toUpperCase(), call.request.url];
    return describe(call.plugin, call.operation, key);
  }

  // The recorded calls never made, here or in a process merge() heard of, each as
  // describe() says it.
  unused() {
    return this.calls.filter((c) => !c.used && !c.taken).map((c) => this.describe(c));
  }

  // Takes in what the programs a scenario ran answered from this cassette, from their
  // reports (cassetteReports(), childReports()): a call one of them used is used. cassette
  // is the INTEGRATIONS_CASSETTE they were given. Answers how many calls they made that no
  // recording answered.
  merge(reports, cassette) {
    let missed = 0;
    for (const report of reports) {
      missed += Math.max(0, (report.sent ?? 0) - (report.answered ?? 0));
      if (report.cassette !== cassette) continue;
      for (const i of report.used ?? []) if (this.calls[i]) this.calls[i].taken = true;
    }
    return missed;
  }

  // Throws UnusedCalls when a recorded call was never made; in record mode it only warns,
  // as the recording being made replaces this one. reports, the scenario's programs' for
  // INTEGRATIONS_CASSETTE cassette, are merged first, and it throws NoSnapshot when one of
  // them made a call with no recording.
  close(reports = [], cassette = "") {
    const missed = this.merge(reports, cassette);
    this.#hear();
    if (missed && this.mode !== "record") throw new NoSnapshot(`${missed} call${missed !== 1 ? "s" : ""} a program made had no recording in ${this.scenario}\nrecord it: pubtest record "${this.scenario}"`);
    const left = this.unused();
    if (!left.length) return;
    const message = [`${left.length} recorded call${left.length !== 1 ? "s" : ""} in ${this.scenario} never made:`, ...left.map((c) => `  ${c}`), `record it: pubtest record "${this.scenario}"`].join("\n");
    if (this.mode === "record") {
      console.warn(message);
      return;
    }
    throw new UnusedCalls(message);
  }
}

// text as a pattern a request's text matches, each loose placeholder in it a group: in
// JSON, a whole value (a string or a number) or a piece of a string.
function bindingPattern(text, loose, jsonText) {
  const out = [];
  const groups = {};
  const parts = pieces(text);
  for (let i = 0; i < parts.length; i++) {
    const [held, piece] = parts[i];
    if (!held || !loose.has(piece)) {
      out.push(escapeRegExp(piece));
      continue;
    }
    const group = `g${Object.keys(groups).length}`;
    const after = parts[i + 1]?.[1] ?? "";
    if (jsonText && out.join("").endsWith('"') && after.startsWith('"')) {
      out[out.length - 1] = out.at(-1).slice(0, -1); // the quote goes into the group: a string, or the number it stood for
      parts[i + 1] = [parts[i + 1][0], after.slice(1)];
      out.push(String.raw`(?<${group}>"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)`);
      groups[group] = [piece, "json"];
    } else if (jsonText) {
      out.push(String.raw`(?<${group}>(?:[^"\\]|\\.)+?)`);
      groups[group] = [piece, "inside"];
    } else {
      out.push(`(?<${group}>.+?)`);
      groups[group] = [piece, "text"];
    }
  }
  return [new RegExp(`^(?:${out.join("")})$`, "s"), groups];
}

function boundValue(text, how) {
  if (how === "json") return JSON.parse(text);
  if (how === "inside") return JSON.parse(`"${text}"`);
  return text;
}

const describe = (plugin, operation, key) => `${plugin || "*"} ${operation || "*"} ${key[0] === RUN ? JSON.parse(key[1]).join(" ") : `${key[0]} ${key[1]}`}`;
const short = (text, limit = 60) => (text.length <= limit ? text : `${text.slice(0, limit - 1)}…`);

function jsonDifferences(want, got, path, out) {
  if (out.length >= 3) return;
  if (isObject(want) && isObject(got)) {
    for (const key of [...new Set([...Object.keys(want), ...Object.keys(got)])].sort()) {
      if (!(key in got)) out.push(`${path}.${key}: recorded ${short(canonical(want[key]))}, not sent`);
      else if (!(key in want)) out.push(`${path}.${key}: sent ${short(canonical(got[key]))}, not recorded`);
      else jsonDifferences(want[key], got[key], `${path}.${key}`, out);
      if (out.length >= 3) return;
    }
  } else if (Array.isArray(want) && Array.isArray(got) && want.length === got.length) {
    want.forEach((w, i) => jsonDifferences(w, got[i], `${path}[${i}]`, out));
  } else if (canonical(want) !== canonical(got)) {
    out.push(`${path}: recorded ${short(canonical(want))}, sent ${short(canonical(got))}`);
  }
}

const sized = (body) => (isObject(body) && "sha256" in body ? `${body.length} bytes, sha256 ${body.sha256.slice(0, 12)}` : short(canonical(body)));

function programDifferences(want, got) {
  const out = [];
  if (want[1] !== got[1]) out.push(`argv: recorded ${short(want[1], 200)}, sent ${short(got[1], 200)}`);
  const w = JSON.parse(want[2]);
  const g = JSON.parse(got[2]);
  for (const part of ["env", "input"]) if (canonical(w[part]) !== canonical(g[part])) out.push(`${part}: recorded ${sized(w[part])}, sent ${sized(g[part])}`);
  return out;
}

function differences(want, got) {
  if (want[0] === RUN && got[0] === RUN) return programDifferences(want, got);
  const out = [];
  if (want[0] !== got[0]) out.push(`method: recorded ${want[0]}, sent ${got[0]}`);
  if (want[1] !== got[1]) out.push(`url: recorded ${want[1]}, sent ${got[1]}`);
  if (want[2] !== "*" && want[2] !== got[2] && want[0] !== RUN && got[0] !== RUN) {
    const w = JSON.parse(want[2]);
    const g = JSON.parse(got[2]);
    if ((isObject(w) && "sha256" in w) || (isObject(g) && "sha256" in g)) return [...out, `body: recorded ${sized(w)}, sent ${sized(g)}`];
    const wk = isObject(w) ? Object.keys(w) : [];
    if (wk.length === 1 && isObject(g) && Object.keys(g).length === 1 && Object.keys(g)[0] === wk[0]) {
      const [kind] = wk;
      if (kind === "json" || kind === "graphql") {
        const found = [];
        jsonDifferences(w[kind], g[kind], "$", found);
        return [...out, ...found.map((line) => `body ${line}`)];
      }
      out.push(`body: recorded ${short(canonical(w[kind]))}, sent ${short(canonical(g[kind]))}`);
    } else out.push(`body: recorded ${short(canonical(w))}, sent ${short(canonical(g))}`);
  }
  return out;
}

// --- the recorder ---------------------------------------------------------------

const timestamp = (date) => date.toISOString().slice(0, 19) + "Z";
const monotonic = globalThis.performance?.now ? () => performance.now() : () => Date.now();

// A transport that sends through inner and keeps every call, in order, with how long it
// took; save() writes them to path as a cassette. What is written follows each plugin's
// record rules: the headers it keeps (of requests and answers), text, JSON and binary
// bodies (base64), a request body over 64 KiB as its digest, volatile values as
// placeholders. A secret is never written: secret headers are dropped, secret JSON paths
// and query parameters replaced, and save() throws SecretInRecording when a secret it saw
// would still be written anywhere. names (from each real name to the scenario's), over
// INTEGRATIONS_NAMES as it is when the recording is written, are written as the
// scenario's names. clock() is in milliseconds. save() writes only inside
// the cassettes directory (cassettesDir()), settled when the recorder is made:
// INTEGRATIONS_CASSETTES, else the directory of INTEGRATIONS_CASSETTE, else that of
// path; a path resolving outside it throws CassettePathError.
export class Recorder {
  calls = [];
  narrowed = new Map(); // a call's place in calls -> the listing it is

  constructor(inner, path = null, { plugins = registry, scenario = null, consumer = null, clock = monotonic, now = () => new Date(), names = {}, shared = null } = {}) {
    Object.assign(this, { inner: asTransport(inner), shared, path, plugins, scenario, consumer, clock, now, names: { ...names } });
    this.root = cassettesDir(path);
  }

  // Refuses a git call to a GitHub repository whose owner is not the test org's, where the
  // recording names the test org's repositories (INTEGRATIONS_NAMES, its own names): one the
  // scenario says as o/r, with nothing to map it, reaches whoever owns o/r on GitHub. A push
  // is refused so with no repository named too, against the test org (INTEGRATIONS_TEST_ORG,
  // else SustenautTest).
  async #onlyTestOrg(request, timeout) {
    let owners = testOwners({ ...namesFrom(), ...this.names });
    if (!owners.size && request.operation === "git-push") owners = new Set([(env()[TEST_ORG] || DEFAULT_TEST_ORG).toLowerCase()]); // no repository declared: a push goes to the test org alone
    if (!owners.size) return;
    const url = await gitRemote(request, (asked) => this.inner.run(asked, timeout));
    const m = GITHUB_REPO.exec(url ?? "");
    if (m && !owners.has(m[1].toLowerCase())) {
      throw new OutsideTestOrg(`${request.operation.replace("-", " ")} reaches github.com/${m[1]}/${m[2]}, which is not the test org's (${[...owners].sort().join(", ")}): a recording reaches only its scenario's repositories, so give the remote from a name a step maps (o/r)`);
    }
  }

  fetch = async (url, init = {}) => {
    const request = await readRequest(url, init);
    const started = this.clock();
    let response;
    try {
      response = await this.inner.fetch(url, init);
    } catch (err) {
      if (err instanceof NoSnapshot) throw err;
      this.calls.push([request, { status: null, headers: {}, body: new Uint8Array(), error: `no answer: ${err?.message ?? err}` }, Math.floor(this.clock() - started + 0.5)]);
      throw err;
    }
    const got = await readAnswer(response);
    if (got.status >= 200 && got.status < 300) got.body = this.#narrow(request, got.body);
    this.calls.push([request, got, Math.floor(this.clock() - started + 0.5)]);
    return answer(got.status, got.body, got.headers);
  };

  // Runs it through inner and keeps it, unless it is local.
  // A git call that reaches a GitHub repository not of the test org throws OutsideTestOrg,
  // and is not made.
  run = async (request, timeout) => {
    if (request.local) return this.inner.run(request, timeout);
    if (GIT_REMOTE.has(request.operation)) await this.#onlyTestOrg(request, timeout);
    const started = this.clock();
    let result = await this.inner.run(request, timeout);
    const seen = seenBy(request, this.plugins.record(request.plugin));
    if (result.ok) result = new ProgramResult(result.exit, this.#narrow(seen, result.stdout), result.stderr);
    this.calls.push([seen, result, Math.floor(this.clock() - started + 0.5)]);
    return result;
  };

  // What a listing of this kind may hold.
  #scenarios(kind) {
    if (kind === "repositories") return new Set(Object.keys({ ...namesFrom(), ...this.names }).filter((n) => n.includes("/")));
    const found = new Set(JSON.parse(env()[SEEDED] || "[]").map((n) => String(n).toUpperCase()));
    for (const [request] of this.calls) for (const n of setBy(request)) found.add(n);
    const state = this.shared?.state() ?? null;
    if (state !== null) for (const call of JSON.parse(nodeFs().readFileSync(state.cassette, "utf8")).current.calls) for (const n of setByRecorded(call)) found.add(n);
    return found;
  }

  // An answer's body, narrowed where the call is a listing that is.
  #narrow(request, data) {
    const kind = narrowing(request, this.plugins.record(request.plugin));
    if (kind === null) return data;
    const [method, path, shaped] = askedOf(request);
    let left;
    let out;
    try {
      if (shaped.some((o) => o !== "--paginate" && o !== "--slurp")) throw new Error(`${shaped.join(", ")} shapes its answer`);
      [left, out] = narrowList(kind, JSON.parse(textFrom(data)), this.#scenarios(kind));
    } catch (err) {
      throw new CannotNarrow(`${method} ${path} lists the test org's ${kind}, and can't be narrowed to the scenario's: ${err.message}`);
    }
    this.narrowed.set(this.calls.length, kind);
    return out ? utf8(JSON.stringify(left)) : data;
  }

  #normalised(values, before) {
    return this.calls.map(([request, response, elapsed], n) => {
      const i = before.length + n;
      const normaliser = new Normaliser(this.plugins.record(request.plugin), values);
      const listing = this.narrowed.get(n);
      const who = { plugin: request.plugin || null, operation: request.operation || null, ...(listing ? { narrowed: listing } : {}) };
      if (isProgram(request)) {
        return {
          kind: "program", ...who, request: normaliser.programRequest(request, `calls.${i}.request`),
          result: normaliser.programResult(response, `calls.${i}.result`), elapsed_ms: elapsed,
        };
      }
      return {
        kind: "http", ...who,
        request: normaliser.request(request, `calls.${i}.request`), response: normaliser.response(response, `calls.${i}.response`), elapsed_ms: elapsed,
      };
    });
  }

  // Whether value is a secret this recording has seen, in this process's calls or in those
  // of the scenario's others.
  isSecret(value) {
    const values = new Writer();
    this.#normalised(values, []);
    if (values.told(value)) return true;
    const state = this.shared?.state() ?? null;
    if (state === null) return false;
    values.restore(state.values);
    return values.told(value);
  }

  // The calls kept so far, normalised: a cassette's current. Throws SecretInRecording
  // when a secret would be in it.
  recording() {
    return this.#recording(new Writer({ ...namesFrom(), ...this.names }), []);
  }

  // The calls kept so far after before, the scenario's other processes'.
  #recording(values, before) {
    let calls = [];
    for (let pass = 0; pass < 2; pass++) { // the second time, every value the first met is known everywhere
      calls = this.#normalised(values, before);
    }
    const current = { recorded: { at: timestamp(this.now()), integrations: "js", consumer: this.consumer }, volatile: values.entries, calls: [...before, ...calls] };
    noSecrets(current, values);
    return current;
  }

  // Writes the recording to path (Node). Into an existing cassette it goes as the
  // candidate, current, and the file's previous current becomes its baseline unless it
  // has one: a baseline is the last accepted recording, which a re-record never
  // overwrites and only promote() moves.
  save(path = this.path) {
    if (!path) throw new Error("a recording needs a path to be saved to");
    const root = this.root ?? cassettesDir(path);
    const target = cassettePath(path, root);
    holding(this.shared, () => {
      const state = this.shared?.state() ?? null;
      this.#save(path, target, root, state?.cassette === target ? state : null);
    });
    return path;
  }

  // state is the scenario's other processes', when one has recorded into the cassette
  // already: this one's calls go after theirs.
  #save(path, target, root, state) {
    const fs = nodeFs();
    const old = fs.existsSync(target) ? JSON.parse(fs.readFileSync(target, "utf8")) : {};
    const values = new Writer({ ...namesFrom(), ...this.names });
    if (state) values.restore(state.values);
    const current = this.#recording(values, state ? old.current.calls : []);
    this.shared?.keepState({ cassette: target, values: values.state() });
    let baseline = null;
    if (state) baseline = old.baseline ?? null;
    else if (old.format === FORMAT) baseline = old.baseline ?? old.current ?? null;
    const scenario = this.scenario || old.scenario || String(path).split(/[\\/]/).pop().replace(/\.[^.]*$/, "");
    writeCassette(target, { format: FORMAT, scenario, current, baseline }, root);
  }
}

function noSecrets(current, values) {
  current.calls.forEach((call, i) => {
    for (const side of ["request", "response", "result"]) {
      if (!(side in call)) continue;
      const written = JSON.stringify(call[side]);
      const seen = [...values.secrets].find(([secret]) => written.includes(secret) || written.includes(JSON.stringify(secret).slice(1, -1)));
      const where = seen ? seen[1] : values.leaked(written);
      if (where) throw new SecretInRecording(`a secret seen at ${where} would be written in calls.${i}.${side}: the recording is not saved`);
    }
  });
}

// Writes data as a cassette at path, resolved, symlinks followed, and only when that is
// inside root (by default cassettesDir(path)): else CassettePathError, and nothing is
// written. Returns where it wrote.
export function writeCassette(path, data, root = null) {
  const fs = nodeFs();
  const base = root === null ? cassettesDir(path) : resolved(root);
  const target = resolved(path);
  if (base === null || !within(target, base)) throw refused(path, target, base);
  fs.mkdirSync(nodePath().dirname(target), { recursive: true });
  fs.writeFileSync(target, JSON.stringify(data, null, 1) + "\n");
  return target;
}

// Accepts the cassette's current recording: it becomes the baseline. The cassette must
// resolve inside cassettesDir(path), else CassettePathError.
export function promote(path) {
  const fs = nodeFs();
  const root = cassettesDir(path);
  const target = cassettePath(path, root);
  const data = JSON.parse(fs.readFileSync(target, "utf8"));
  if (data.format !== FORMAT) throw new Error(`${path} is not an ${FORMAT} cassette`);
  data.baseline = data.current;
  writeCassette(target, data, root);
}

// --- faults ---------------------------------------------------------------

const glob = (pattern) => new RegExp(`^${pattern.split("*").map(escapeRegExp).join(".*")}$`);
const isUpper = (w) => w === w.toUpperCase() && w !== w.toLowerCase();
const EFFECTS = new Set(["no-answer", "status", "slow", "malformed", "then-recorded"]);
const PROGRAM_EFFECTS = new Set(["not-installed", "timeout", "exit"]);

// One rule of Faulty: which calls (match, or program and argv), which of them (nth), what
// happens (effect).
export class Fault {
  seen = 0;

  constructor(rule) {
    this.rule = rule;
    const words = (rule.match ?? "*").split(/\s+/).filter(Boolean);
    this.plugin = words[0] ?? "*";
    let at = 1;
    this.operation = null;
    if (words.length > at && !isUpper(words[at])) this.operation = words[at++];
    this.method = words[at] ?? null;
    this.path = words.length > at + 1 ? glob(words[at + 1]) : null;
    this.program = rule.program ?? null;
    this.argv = rule.argv ?? null;
    this.nth = String(rule.nth ?? "*");
    const effect = String(rule.effect);
    const space = effect.indexOf(" ");
    [this.effect, this.argument] = space < 0 ? [effect, ""] : [effect.slice(0, space), effect.slice(space + 1)];
    if (!EFFECTS.has(this.effect) && !PROGRAM_EFFECTS.has(this.effect)) throw new Error(`no fault "${rule.effect}": no-answer, status N, slow S, malformed or then-recorded, or a program's not-installed, timeout or exit N`);
    if ((PROGRAM_EFFECTS.has(this.effect) || this.argv) && !this.program) throw new Error(`the fault "${rule.effect}" needs the program it is of`);
  }

  // Whether this rule is of request; its path and arguments are read through rename first,
  // when given, so that a rule says the scenario's names (o/r) while recording, when the
  // call holds the test org's.
  matches(request, rename = null) {
    const said = rename ?? ((text) => text);
    const plugin = request.plugin ?? "";
    if (this.plugin !== "*" && plugin !== this.plugin && !plugin.startsWith(`${this.plugin}.`)) return false;
    if (this.operation && this.operation !== request.operation) return false;
    if (isProgram(request)) {
      if (this.method) { // an answer's status, of a call of the API through gh
        const asked = this.program === null && this.effect === "status" ? ghApiCall(request.argv) : null;
        return asked !== null && this.method === asked[0] && (!this.path || this.path.test(said(asked[1])));
      }
      return (this.program === null || this.program === request.name) && (!this.argv || argvMatches(this.argv, request.argv.slice(1).map(said)));
    }
    if (this.program) return false;
    if (this.method && this.method !== request.method.toUpperCase()) return false;
    const m = URL_PARTS.exec(request.url);
    return !this.path || this.path.test(said(m ? m[3] || "/" : request.url));
  }

  applies() {
    if (this.nth === "*") return true;
    if (this.nth === "first") return this.seen === 1;
    if (this.nth.startsWith("after ")) return this.seen > Number(this.nth.slice(6));
    return this.seen === Number(this.nth);
  }
}

// A transport that makes calls through inner fail on purpose, by rules, each an object:
// - match: "PLUGIN[ OPERATION][ METHOD PATH]", PATH a pattern in which * is anything
//   ("github.edit-pr open-pr POST /repos/*/pulls"); "*" is any plugin, and a PLUGIN is
//   also every plugin under it, before a dot (github is every github.* plugin);
// - nth: which of the calls it matches: "*" (every one, the default), "first", N (the
//   Nth, from 1) or "after N";
// - effect: "no-answer"; "status N", with the rule's body (text, or JSON) and headers;
//   "slow S", which advances advance(S), a test's clock, and never sleeps, then answers,
//   or gives no answer when S is past the call's timeout; "malformed", the answer with
//   half its body and then text no parser reads; or "then-recorded", which passes it through.
// A program call meets the rules with no METHOD PATH too: no-answer is its program's
// unreachable answer, status N an exit of 1 saying "HTTP N", malformed half its output. A
// rule of a program alone says program ("gh"), and maybe argv, a pattern of its arguments
// ("api -X PUT *"), in place of METHOD PATH; its effects are those, and "not-installed",
// "timeout" and "exit N", with the rule's stdout and stderr.
// The first rule that matches a call and whose nth it is decides; a call no rule decides
// passes through. Only slow, malformed and then-recorded reach inner. With shared, nth
// counts the calls of every process of the scenario.
// A gh api run meets a status N with a METHOD PATH as well, by the method and path it asks
// for; that is what gh makes of it, an exit of 1 with the body on stdout and
// "gh: MESSAGE (HTTP N)" on stderr, and throws FaultCannotApply for N under 400 or with an
// option that shapes gh's output (--jq, --template, --paginate).
// A rule says the scenario's names (repos/o/r/...) in both modes: a call's path and
// arguments are read with the test org's names as the scenario's (INTEGRATIONS_NAMES, and a
// Recorder's own where inner is one), so a fault holds while recording and the real call is
// never made.
export class Faulty {
  slept = 0;

  constructor(inner, rules, { advance = () => {}, shared = null } = {}) {
    Object.assign(this, { inner: asTransport(inner), rules: rules.map((r) => new Fault(r)), advance, shared });
  }

  // The test org's names as the scenario's, by INTEGRATIONS_NAMES, and the Recorder's own
  // where inner is one: a rule says o/r in both modes, and so holds while recording, before
  // the real call is made, whatever is under it. A replay's calls say o/r already, so
  // nothing changes there.
  #scenarios() {
    return renamer({ ...namesFrom(), ...(this.inner instanceof Recorder ? this.inner.names : {}) });
  }

  #choose(request) {
    const rename = this.#scenarios();
    return holding(this.shared, () => {
      for (const entry of others(this.shared)) if ("fault" in entry) this.rules[entry.fault].seen += 1;
      let chosen = null;
      this.rules.forEach((fault, i) => {
        if (!fault.matches(request, rename)) return;
        fault.seen += 1;
        this.shared?.tell({ fault: i });
        if (chosen === null && fault.applies()) chosen = fault;
      });
      return chosen;
    });
  }

  // The time left after a slow answer's seconds; null when there is none.
  #slow(seconds, timeout) {
    const spent = Math.min(seconds, timeout);
    this.advance(spent);
    this.slept += spent;
    return seconds < timeout ? timeout - seconds : null;
  }

  run = async (request, timeout) => {
    const chosen = this.#choose(request);
    const ended = (exit, stdout = "", stderr = "") => new ProgramResult(exit, utf8(String(stdout)), utf8(String(stderr)));
    const stopped = (error) => new ProgramResult(null, undefined, undefined, error);
    if (chosen === null || chosen.effect === "then-recorded") return this.inner.run(request, timeout);
    if (chosen.effect === "not-installed") return stopped("not installed");
    if (chosen.effect === "timeout") {
      this.#slow(timeout, timeout);
      return stopped("timeout");
    }
    if (chosen.effect === "exit") return ended(Number(chosen.argument), chosen.rule.stdout, chosen.rule.stderr);
    if (chosen.effect === "no-answer") {
      const said = PROGRAMS[request.name]?.unreachable ?? { exit: 1, stderr: "no answer: fault injected" };
      return ended(said.exit, said.stdout, said.stderr);
    }
    if (chosen.effect === "status") {
      const { body = null } = chosen.rule;
      const data = body === null ? "" : typeof body === "string" ? body : pythonJson(body);
      return ended(1, data, refusing(request, Number(chosen.argument), data));
    }
    if (chosen.effect === "slow") {
      const left = this.#slow(Number(chosen.argument), timeout);
      return left === null ? stopped("timeout") : this.inner.run(request, left);
    }
    const got = await this.inner.run(request, timeout); // malformed
    return got.exit === null ? got : new ProgramResult(got.exit, malformed(got.stdout), got.stderr);
  };

  fetch = async (url, init = {}) => {
    const request = await readRequest(url, init);
    const chosen = this.#choose(request);
    if (chosen === null || chosen.effect === "then-recorded") return this.inner.fetch(url, init);
    if (chosen.effect === "no-answer") throw new TypeError("fault injected");
    if (chosen.effect === "status") {
      const { body = null, headers = {} } = chosen.rule;
      return answer(Number(chosen.argument), body === null ? "" : typeof body === "string" ? body : pythonJson(body), headers);
    }
    if (chosen.effect === "slow") {
      const left = this.#slow(Number(chosen.argument), request.timeout);
      if (left === null) throw new TypeError(`timed out after ${request.timeout} s`);
      return this.inner.fetch(url, { ...init, integrations: { ...(init.integrations ?? {}), timeout: left } });
    }
    const got = await readAnswer(await this.inner.fetch(url, init)); // malformed
    return answer(got.status, malformed(got.body), got.headers);
  };
}

// What a program whose provider answers status says on stderr: of gh api, what gh itself
// makes of it.
function refusing(request, status, data) {
  const asked = ghApiCall(request.argv);
  if (asked === null) return `${request.name}: HTTP ${status}`;
  const [method, path, shaped] = asked;
  if (shaped.length) throw new FaultCannotApply(`the fault cannot apply to gh api ${method} ${path}: ${shaped.join(", ")} shapes what gh prints, which a fault does not`);
  if (status < 400) throw new FaultCannotApply(`the fault cannot apply to gh api ${method} ${path}: an answer of ${status} is GitHub's state, which a scenario seeds and a cassette holds`);
  const said = jsonOf(data)?.message;
  return `gh: ${said ? `${said} (HTTP ${status})` : `HTTP ${status}`}\n`;
}

// Half of it, then text no parser reads.
function malformed(bytes) {
  const half = bytes.slice(0, Math.floor(bytes.length / 2));
  const tail = utf8("⟦malformed");
  const out = new Uint8Array(half.length + tail.length);
  out.set(half);
  out.set(tail, half.length);
  return out;
}

// --- the current transport --------------------------------------------------------

const installed = [];
const byMode = new Map();
const named = new Map(); // each cassette's INTEGRATIONS_CASSETTE, as it was given
const faulty = new Map();
const clocks = [];
export const LIVE = Object.freeze({ fetch: (...a) => globalThis.fetch(...a), run: async (request, timeout) => runProgram(request, timeout) });

// INTEGRATIONS_MODE, checked: live (the default), replay or record. A mode other than
// live needs PUBTEST_RUN, which only a test harness sets, so a process misconfigured into
// answering from cassettes refuses to start; and INTEGRATIONS_CASSETTE, the cassette's file.
export function checkMode(vars = env()) {
  const mode = vars[MODE] || "live";
  if (!MODES.includes(mode)) throw new ModeError(`${MODE} is '${mode}': it is live, replay or record`);
  if (mode !== "live" && !vars[MARKER]) throw new ModeError(`${MODE}=${mode} without ${MARKER}: only a test harness answers from or records cassettes, so this process does not start`);
  if (mode !== "live" && !vars[CASSETTE]) throw new ModeError(`${MODE}=${mode} needs ${CASSETTE}, the cassette's file`);
  return mode;
}

// INTEGRATIONS_FAULTS: a JSON list of Faulty's rules, which a harness sets so the programs
// it runs fail as it does; [] when it is not set. Throws ModeError when it is set without
// PUBTEST_RUN, and an Error when it is no list of rules.
export function faultRules(vars = env()) {
  const raw = vars[FAULTS];
  if (!raw) return [];
  if (!vars[MARKER]) throw new ModeError(`${FAULTS} without ${MARKER}: only a test harness makes calls fail on purpose, so this process does not start`);
  let rules = null;
  try {
    rules = JSON.parse(raw);
  } catch {
    // reported below
  }
  if (!Array.isArray(rules) || !rules.every((r) => isObject(r) && "effect" in r)) throw new Error(`${FAULTS} is a JSON list of Faulty's rules, each with an effect, not ${JSON.stringify(raw)}`);
  for (const rule of rules) new Fault(rule); // an effect that is not one is refused here, not at the call
  return rules;
}

// The cassette at path, or, when there is none, one that says so to any call but a local
// one's.
function cassetteAt(path) {
  const fs = nodeModule("node:fs");
  const { basename, dirname, relative, resolve } = nodePath();
  if (fs.existsSync(path)) return new Cassette(path, { mode: "replay", shared: sharedFrom() });
  // As pubtest names a scenario's cassette: the feature's stem, then the scenario's slug.
  const root = env()[CASSETTES] ? fs.realpathSync(env()[CASSETTES]) : dirname(resolve(path));
  const under = relative(root, resolve(path));
  const scenario = (under.startsWith("..") ? basename(path) : under).replace(/\.json$/, "");
  const cassette = new Cassette({ format: FORMAT, scenario, current: { calls: [] } }, { mode: "replay", shared: sharedFrom() });
  cassette.missing = `no cassette for ${scenario}: record it (\`pubtest record\`)`;
  return cassette;
}

// The transport use() installed, else the one INTEGRATIONS_MODE picks: globalThis.fetch
// (live), new Cassette(INTEGRATIONS_CASSETTE) (replay) or new Recorder(LIVE,
// INTEGRATIONS_CASSETTE) (record), which saves when the process exits; under Faulty with
// INTEGRATIONS_FAULTS's rules when it names some (faultRules()), which count this
// process's calls. Throws CassettePathError when INTEGRATIONS_CASSETTE resolves outside
// the cassettes directory (INTEGRATIONS_CASSETTES, if set).
export function currentTransport() {
  const mode = checkMode();
  if (installed.length) return installed.at(-1);
  const path = mode === "live" ? "" : cassettePath(env()[CASSETTE]);
  const rules = faultRules();
  const key = `${mode} ${path}`;
  if (!byMode.has(key)) {
    if (mode === "live") byMode.set(key, LIVE);
    else if (mode === "replay") {
      byMode.set(key, cassetteAt(path));
      named.set(key, env()[CASSETTE]);
    } else {
      const recorder = new Recorder(LIVE, path, { shared: sharedFrom() });
      globalThis.process?.on?.("exit", () => {
        if (!recorder.calls.length) return;
        try {
          recorder.save();
        } catch (err) {
          console.error(`integrations: the recording was not saved: ${err?.message ?? err}`);
        }
      });
      byMode.set(key, recorder);
    }
  }
  if (!rules.length) return byMode.get(key);
  const faulted = `${key} ${env()[FAULTS]}`;
  if (!faulty.has(faulted)) faulty.set(faulted, new Faulty(byMode.get(key), rules, { shared: sharedFrom() }));
  return faulty.get(faulted);
}

// For a harness to check at exit what a process it ran replayed: one entry per cassette
// currentTransport() answered from in this process, its INTEGRATIONS_CASSETTE as the
// process was given it (cassette) and its report().
export function cassetteReports() {
  return [...byMode.entries()].filter(([key, t]) => t instanceof Cassette && named.has(key))
    .map(([key, t]) => ({ cassette: named.get(key), ...t.report() }));
}

// What this process replayed (cassetteReports()), a JSON line each, at the end of the file
// path, by default INTEGRATIONS_CASSETTE_REPORT: a harness's hook for the programs a
// scenario runs. Nothing without either.
export function writeReport(path = env()[REPORT]) {
  if (!path) return;
  for (const report of cassetteReports()) {
    nodeFs().appendFileSync(path, `${JSON.stringify({ pid: globalThis.process.pid, language: "node", ...report })}\n`);
  }
}

// What the programs a scenario ran replayed, from their reports (writeReport()) in path, by
// default INTEGRATIONS_CASSETTE_REPORT; [] when there is none. A harness gives them to the
// scenario's Cassette.close(), so a call only a program made is not taken for one never made.
export function childReports(path = env()[REPORT]) {
  if (!path || !nodeFs().existsSync(path)) return [];
  return nodeFs().readFileSync(path, "utf8").split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
}

const nap = (seconds) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));
const monotonicMs = globalThis.performance?.now ? () => performance.now() : () => Date.now();

// The clock (milliseconds), sleep (seconds) and random a Caller given none of them uses:
// the ones useClock() installed, else performance.now, a timer and Math.random.
export function currentClock() {
  let clock = monotonicMs;
  let sleep = nap;
  let random = Math.random;
  for (const c of clocks) [clock, sleep, random] = [c.clock ?? clock, c.sleep ?? sleep, c.random ?? random];
  return { clock, sleep, random };
}

// Until restore() is called, a Caller given no clock, sleep or random uses these, each
// looked up at each call, so a harness reaches a Caller made before it. Each one not
// given stays as it was. For test harnesses only.
export function useClock({ clock, sleep, random } = {}) {
  const entry = { clock, sleep, random };
  clocks.push(entry);
  return function restore() {
    const at = clocks.lastIndexOf(entry);
    if (at >= 0) clocks.splice(at, 1);
  };
}

// Until restore() is called, currentTransport() is transport (an object with a fetch, or
// a fetch), so a Caller given no fetch calls through it. For test harnesses only.
export function use(transport) {
  const entry = asTransport(transport);
  installed.push(entry);
  return function restore() {
    const at = installed.lastIndexOf(entry);
    if (at >= 0) installed.splice(at, 1);
  };
}

// --- bytes ---------------------------------------------------------------

function toBase64(bytes) {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

function fromBase64(text) {
  const binary = atob(text);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

const K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

// SHA-256, in hex: stand-ins and digests are made synchronously, and a Worker has no
// node:crypto.
export function sha256Hex(bytes) {
  const length = bytes.length;
  const padded = new Uint8Array(((length + 9 + 63) >> 6) << 6);
  padded.set(bytes);
  padded[length] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(padded.length - 8, Math.floor(length / 0x20000000));
  view.setUint32(padded.length - 4, (length << 3) >>> 0);
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  const w = new Uint32Array(64);
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  for (let at = 0; at < padded.length; at += 64) {
    for (let i = 0; i < 16; i++) w[i] = view.getUint32(at + i * 4);
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let [a, b, c, d, e, f, g, k] = h;
    for (let i = 0; i < 64; i++) {
      const t1 = (k + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
      [k, g, f, e, d, c, b, a] = [g, f, e, (d + t1) >>> 0, c, b, a, (t1 + t2) >>> 0];
    }
    [a, b, c, d, e, f, g, k].forEach((v, i) => {
      h[i] = (h[i] + v) >>> 0;
    });
  }
  return [...h].map((v) => v.toString(16).padStart(8, "0")).join("");
}
