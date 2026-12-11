// A GitHub repository as a scenario declares it, made true of the scenario's repository in
// the test org while recording, then read back: src/integrations/clients/github_world.py in
// Node, the same document and the same order. Secrets are sealed with libsodium-wrappers,
// an optional peer that only this loads, and only when a declared repository has secrets.
// This moves to pubforge's GitHub plugin later: nothing else should build on its internals. The
// step's phrase and the document's schema are the contract, and stay the same across the move.

export const KEYS = ["files", "settings", "variables", "secrets", "environments", "rulesets", "checks", "statuses", "pulls", "releases", "tags"];
const SETTINGS = ["visibility", "archived", "default_branch", "fork_of", "renamed_from", "allow_auto_merge", "security_and_analysis", "vulnerability_alerts"];
const SCANNING = ["secret_scanning", "secret_scanning_push_protection"];
// What a seeded secret holds: no scenario reads it back, as GitHub shows none.
export const DUMMY = "a seeded secret's value";
// Tries of the read-back, a second apart, for what GitHub has not settled yet.
const TRIES = 5;
const enc = encodeURIComponent;

// The repository, read back, is not what the scenario declared.
export class NotAsDeclared extends Error {
  constructor(message) {
    super(message);
    this.name = new.target.name;
  }
}

const isObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const py = (v) => (v === null || v === undefined ? "None" : typeof v === "string" ? `'${v}'` : typeof v === "boolean" ? (v ? "True" : "False") : JSON.stringify(v));

// What is wrong with a declared repository's shape.
export function problems(world) {
  if (!isObject(world)) return ["a repository is declared as a JSON object"];
  const out = Object.keys(world).filter((k) => !KEYS.includes(k)).map((k) => `no key '${k}': a repository has ${KEYS.join(", ")}`);
  const texts = (key, value) => {
    if (!isObject(value) || !Object.values(value).every((v) => typeof v === "string")) out.push(`${key} is an object from each name to its text`);
  };
  const names = (key, value) => {
    if (!Array.isArray(value) || !value.every((v) => typeof v === "string")) out.push(`${key} is a list of names`);
  };
  const items = (key, needs) => {
    const found = world[key] ?? [];
    if (!Array.isArray(found) || !found.every(isObject)) {
      out.push(`${key} is a list of objects`);
      return [];
    }
    for (const e of found) {
      const missing = needs.filter((n) => typeof e[n] !== "string");
      if (missing.length) out.push(`each of ${key} names its ${missing.join(", ")}`);
    }
    return found;
  };
  if ("files" in world) texts("files", world.files);
  const settings = world.settings ?? {};
  if (!isObject(settings) || Object.keys(settings).some((k) => !SETTINGS.includes(k))) out.push(`settings has ${SETTINGS.join(", ")}`);
  else if (![undefined, "public", "private"].includes(settings.visibility)) out.push("settings' visibility is public or private");
  else if (settings.visibility === "private" && (world.rulesets?.length || Object.keys(world.environments ?? {}).length)) out.push("a private repository has no rulesets or environments on GitHub's free plan: make it public");
  if (isObject(settings)) {
    const repoName = (v) => typeof v === "string" && v.split("/").length === 2 && v.split("/").every(Boolean);
    if (settings.fork_of !== undefined && !repoName(settings.fork_of)) out.push("settings' fork_of is the public repository OWNER/REPO it is a fork of");
    if (settings.renamed_from !== undefined && !repoName(settings.renamed_from)) out.push("settings' renamed_from is the name it had, OWNER/OLD");
    if (settings.fork_of && settings.renamed_from) out.push("a repository is a fork or renamed, not both");
    for (const key of ["allow_auto_merge", "vulnerability_alerts"]) if (key in settings && typeof settings[key] !== "boolean") out.push(`settings' ${key} is true or false`);
    const scanning = settings.security_and_analysis;
    if (scanning !== undefined && !(isObject(scanning) && Object.keys(scanning).every((k) => SCANNING.includes(k)) && Object.values(scanning).every((v) => ["enabled", "disabled"].includes(v)))) out.push(`settings' security_and_analysis has ${SCANNING.join(", ")}, each enabled or disabled`);
    if (settings.visibility === "private" && scanning) out.push("secret scanning on a private repository needs GitHub Advanced Security: make it public");
  }
  if ("variables" in world) texts("variables", world.variables);
  if ("secrets" in world) names("secrets", world.secrets);
  const environments = world.environments ?? {};
  if (!isObject(environments)) out.push("environments is an object from each environment to its variables and secrets");
  else {
    for (const [env, holds] of Object.entries(environments)) {
      if (!isObject(holds) || Object.keys(holds).some((k) => !["variables", "secrets", "branches"].includes(k))) {
        out.push(`environment ${env} has variables, secrets and branches`);
        continue;
      }
      const branches = holds.branches;
      if (branches !== undefined && branches !== "protected"
          && !(Array.isArray(branches) && branches.length && branches.every((b) => typeof b === "string" && b))) {
        out.push(`environment ${env}'s branches are "protected" or a list of branch name patterns`);
      }
      texts(`environment ${env}'s variables`, holds.variables ?? {});
      names(`environment ${env}'s secrets`, holds.secrets ?? []);
    }
  }
  const rulesets = world.rulesets ?? [];
  if (!Array.isArray(rulesets) || !rulesets.every((r) => isObject(r) && typeof r.name === "string")) out.push("rulesets is a list of the bodies the API takes, each with its name");
  items("checks", ["ref", "name"]);
  items("statuses", ["ref", "context", "state"]);
  const pulls = items("pulls", ["head", "base"]);
  const withFiles = new Set(pulls.filter((p) => isObject(p.files) && Object.keys(p.files).length).map((p) => p.head));
  for (const pull of pulls) {
    if (!["open", "closed", "merged"].includes(pull.state ?? "open")) out.push("a pull's state is open, closed or merged");
    if ("files" in pull) texts("a pull's files", pull.files);
    // The step makes its head branch from its base: with no files, it has no commit of its
    // own, and GitHub opens no pull request for it, nor merges one.
    if (!withFiles.has(pull.head)) out.push(`the pull from ${pull.head} needs files: GitHub opens no pull request whose head branch has no commits of its own`);
  }
  for (const release of items("releases", ["tag"])) if ("assets" in release) texts("a release's assets", release.assets);
  items("tags", ["name", "ref"]);
  return out;
}

// The variables and secrets it makes: the Recorder keeps them in their listings.
export function madeNames(world) {
  const found = [...Object.keys(world.variables ?? {}), ...(world.secrets ?? [])];
  for (const holds of Object.values(world.environments ?? {})) found.push(...Object.keys(holds.variables ?? {}), ...(holds.secrets ?? []));
  return [...new Set(found)];
}

// PUT /environments/{env}'s body: the branches it deploys from, or none (any branch).
const environmentBody = (branches) => {
  if (branches === undefined) return {};
  const protectedOnly = branches === "protected";
  return { deployment_branch_policy: { protected_branches: protectedOnly, custom_branch_policies: !protectedOnly } };
};

// Whether the step makes it public: GitHub's free plan has rulesets, environments and secret
// scanning only on a public repository.
const needsPublic = (world) => Boolean(world.rulesets?.length || Object.keys(world.environments ?? {}).length || world.settings?.security_and_analysis) && world.settings?.visibility === undefined;

// value with each real name a recording mapped (INTEGRATIONS_NAMES) as the scenario's,
// where it is a whole name: in strings, keys and JSON held in strings.
export function named(value, names = null) {
  if (names === null) {
    let given = {};
    try {
      given = JSON.parse(globalThis.process?.env?.INTEGRATIONS_NAMES || "{}");
    } catch {
      given = {};
    }
    names = Object.fromEntries(Object.entries(given).filter(([, v]) => !String(v).startsWith("⟦")));
  }
  const keys = Object.keys(names).sort((a, b) => b.length - a.length);
  if (!keys.length) return value;
  if (Array.isArray(value)) return value.map((v) => named(v, names));
  if (isObject(value)) return Object.fromEntries(Object.entries(value).map(([k, v]) => [named(k, names), named(v, names)]));
  if (typeof value !== "string") return value;
  const pattern = new RegExp(keys.map((k) => `(?<![\\w.-])${k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\w-])`).join("|"), "g");
  return value.replace(pattern, (m) => names[m]);
}

// value sealed to a base64 public key, as GitHub takes a secret.
export async function seal(publicKey, value) {
  let sodium;
  try {
    sodium = (await import("libsodium-wrappers")).default;
  } catch (err) {
    throw new Error(`a declared secret is sealed with libsodium-wrappers, an optional peer of @sustenaut/integrations: install it (${err?.message ?? err})`);
  }
  await sodium.ready;
  const key = sodium.from_base64(publicKey, sodium.base64_variants.ORIGINAL);
  return sodium.to_base64(sodium.crypto_box_seal(sodium.from_string(value), key), sodium.base64_variants.ORIGINAL);
}

// Whether got holds all of want: an object's keys, each list item somewhere in the other
// list, anything else equal.
export function subset(want, got) {
  if (isObject(want)) return isObject(got) && Object.entries(want).every(([k, v]) => k in got && subset(v, got[k]));
  if (Array.isArray(want)) return Array.isArray(got) && want.every((w) => got.some((g) => subset(w, g)));
  return want === got;
}

// Converges and reads back one repository of the test org, through org (TestOrg), whose
// calls are never recorded.
export class World {
  // read, a GET's JSON or null by its path, reads back where org does not (a Then's reads,
  // through the scenario's transport); partial compares only what world names; old is the
  // name it had before it was renamed.
  constructor(org, name, world, { owner = null, read = null, exists = null, partial = false, old = null, sleep = null, tries = TRIES } = {}) {
    const by = owner ?? org.org;
    Object.assign(this, { org, name, world, partial, old, owner: by, tries, repo: `/repos/${enc(by)}/${enc(name)}` });
    this.read = read ?? (async (path) => {
      const got = await org.get(path);
      return got.ok && got.body.length ? got.json() : null;
    });
    this.exists = exists ?? (async (path) => [200, 204].includes((await org.get(path)).status));
    this.sleep = sleep ?? ((s) => org.sleep(s));
  }

  call(method, path, body, doing = "") {
    return this.org.api(method, `${this.repo}${path}`, body, `${doing || `${method} ${path}`} of ${this.name}`);
  }

  // A GET's JSON, or null when GitHub has none.
  // each real name in it the scenario's (INTEGRATIONS_NAMES), as the document says them.
  async answer(path) {
    return named(await this.read(`${this.repo}${path}`));
  }

  async sha(ref) {
    return (await this.call("GET", `/commits/${enc(ref)}`, undefined, `reading ${ref}`)).sha;
  }

  async defaultBranch() {
    return (await this.call("GET", "", undefined, "reading")).default_branch;
  }

  async #secret(at, secret) {
    const key = await this.call("GET", `${at}/secrets/public-key`, undefined, "reading the public key");
    await this.call("PUT", `${at}/secrets/${enc(secret)}`, { encrypted_value: await seal(key.key, DUMMY), key_id: key.key_id }, `setting the secret ${secret}`);
  }

  async converge() {
    const { world } = this;
    const settings = world.settings ?? {};
    const visibility = settings.visibility ?? (needsPublic(world) && !settings.fork_of ? "public" : null);
    if (visibility) await this.call("PATCH", "", { visibility }, "setting the visibility");
    if ("allow_auto_merge" in settings) await this.call("PATCH", "", { allow_auto_merge: settings.allow_auto_merge }, "setting auto-merge");
    if (settings.security_and_analysis) await this.call("PATCH", "", { security_and_analysis: Object.fromEntries(Object.entries(settings.security_and_analysis).map(([k, v]) => [k, { status: v }])) }, "setting secret scanning");
    if ("vulnerability_alerts" in settings) await this.call(settings.vulnerability_alerts ? "PUT" : "DELETE", "/vulnerability-alerts", undefined, "setting vulnerability alerts");
    if (settings.default_branch) {
      const branch = settings.default_branch;
      if ((await this.org.ref(this.name, branch)) === null) await this.call("POST", "/git/refs", { ref: `refs/heads/${branch}`, sha: await this.sha(await this.defaultBranch()) }, `making the branch ${branch}`);
      await this.call("PATCH", "", { default_branch: branch }, "setting the default branch");
    }
    for (const [name, value] of Object.entries(world.variables ?? {})) await this.call("POST", "/actions/variables", { name, value }, `setting the variable ${name}`);
    for (const [env, holds] of Object.entries(world.environments ?? {})) {
      const at = `/environments/${enc(env)}`;
      await this.call("PUT", at, environmentBody(holds.branches), `making the environment ${env}`);
      for (const pattern of Array.isArray(holds.branches) ? holds.branches : []) {
        await this.call("POST", `${at}/deployment-branch-policies`, { name: pattern, type: "branch" }, `letting ${env} deploy from ${pattern}`);
      }
      for (const [name, value] of Object.entries(holds.variables ?? {})) await this.call("POST", `${at}/variables`, { name, value }, `setting the variable ${name}`);
      for (const secret of holds.secrets ?? []) await this.#secret(at, secret);
    }
    for (const secret of world.secrets ?? []) await this.#secret("/actions", secret);
    for (const ruleset of world.rulesets ?? []) await this.call("POST", "/rulesets", ruleset, `making the ruleset ${ruleset.name}`);
    await this.#activity();
    if (settings.archived) await this.call("PATCH", "", { archived: true }, "archiving");
  }

  async #activity() {
    const { world } = this;
    for (const pull of world.pulls ?? []) {
      const { head, base } = pull;
      if ((await this.org.ref(this.name, head)) === null) await this.call("POST", "/git/refs", { ref: `refs/heads/${head}`, sha: await this.sha(base) }, `making the branch ${head}`);
      if (pull.files && Object.keys(pull.files).length) await this.org.push(this.name, head, pull.files);
      const { number } = await this.call("POST", "/pulls", { title: pull.title || head, head, base }, `opening a pull request from ${head}`);
      if (pull.state === "closed") await this.call("PATCH", `/pulls/${number}`, { state: "closed" }, `closing pull request ${number}`);
      else if (pull.state === "merged") await this.call("PUT", `/pulls/${number}/merge`, {}, `merging pull request ${number}`);
    }
    for (const tag of world.tags ?? []) await this.call("POST", "/git/refs", { ref: `refs/tags/${tag.name}`, sha: await this.sha(tag.ref) }, `tagging ${tag.name}`);
    for (const check of world.checks ?? []) {
      const status = check.status ?? "completed";
      const body = { name: check.name, head_sha: await this.sha(check.ref), status, ...(status === "completed" ? { conclusion: check.conclusion ?? "success" } : {}) };
      await this.call("POST", "/check-runs", body, `making the check run ${check.name}`);
    }
    for (const status of world.statuses ?? []) await this.call("POST", `/statuses/${await this.sha(status.ref)}`, { state: status.state, context: status.context }, `making the status ${status.context}`);
    for (const release of world.releases ?? []) {
      const made = await this.call("POST", "/releases", { tag_name: release.tag, name: release.tag, target_commitish: await this.defaultBranch(), prerelease: Boolean(release.prerelease) }, `releasing ${release.tag}`);
      for (const [asset, text] of Object.entries(release.assets ?? {})) await this.org.upload(`${this.repo}/releases/${made.id}/assets?name=${enc(asset)}`, new TextEncoder().encode(text), `uploading ${asset} to ${this.name}`);
    }
  }

  // Read the repository back and compare it with what was declared, trying again briefly;
  // throws NotAsDeclared with every difference left.
  async verify() {
    let differences = [];
    for (let attempt = 0; attempt < this.tries; attempt++) {
      differences = await this.differences();
      if (!differences.length) return;
      if (attempt < this.tries - 1) await this.sleep(1);
    }
    throw new NotAsDeclared(`${this.name} is not as the scenario declares it: ${differences.join("; ")}`);
  }

  async differences() {
    const { world } = this;
    const out = [];
    const repo = world.files || world.settings || !this.partial ? ((await this.answer("")) ?? {}) : {};
    const branch = repo.default_branch;
    for (const [path, text] of Object.entries(world.files ?? {})) {
      const found = await this.answer(`/contents/${path.split("/").map(enc).join("/")}?ref=${enc(branch ?? "")}`);
      const got = found?.content !== undefined ? Buffer.from(found.content, "base64").toString("utf8") : null;
      if (got !== text) out.push(`files.${path} is ${py(got)}, not ${py(text)}`);
    }
    const wanted = { ...(needsPublic(world) && !this.partial ? { visibility: "public" } : {}), ...(world.settings ?? {}) };
    for (const [key, value] of Object.entries(wanted)) {
      if (key === "fork_of") {
        const got = repo.fork ? repo.parent?.full_name ?? null : null;
        if (got !== value) out.push(`settings.fork_of is ${py(got)}, not ${py(value)}`);
      } else if (key === "renamed_from") {
        const moved = this.old ? named(await this.read(`/repos/${enc(this.owner)}/${enc(this.old)}`)) : null;
        if (moved?.full_name !== repo.full_name) out.push(`settings.renamed_from: ${value} does not lead to ${repo.full_name}`);
      } else if (key === "security_and_analysis") {
        for (const [name, status] of Object.entries(value)) {
          const got = repo[key]?.[name]?.status ?? null;
          if (got !== status) out.push(`settings.${key}.${name} is ${py(got)}, not ${py(status)}`);
        }
      } else if (key === "vulnerability_alerts") {
        const got = await this.exists(`${this.repo}/vulnerability-alerts`);
        if (got !== value) out.push(`settings.vulnerability_alerts is ${py(got)}, not ${py(value)}`);
      } else if (repo[key] !== value) out.push(`settings.${key} is ${py(repo[key])}, not ${py(value)}`);
    }
    out.push(...(await this.#settingsBack("", world.variables ?? {}, world.secrets ?? [])));
    for (const [env, holds] of Object.entries(world.environments ?? {})) {
      const at = `/environments/${enc(env)}`;
      if ((await this.answer(at)) === null) {
        out.push(`environments.${env} is not there`);
        continue;
      }
      out.push(...(await this.#settingsBack(at, holds.variables ?? {}, holds.secrets ?? [], `environments.${env}.`)));
      if ("branches" in holds) out.push(...(await this.#branchesBack(env, at, holds.branches)));
    }
    const listed = world.rulesets?.length ? ((await this.answer("/rulesets")) ?? []) : [];
    for (const ruleset of world.rulesets ?? []) {
      const found = listed.find((r) => r.name === ruleset.name);
      const full = found ? await this.answer(`/rulesets/${found.id}`) : null;
      if (!full || !subset(ruleset, full)) out.push(`rulesets.${ruleset.name} is ${JSON.stringify(full)}, not ${JSON.stringify(ruleset)}`);
    }
    out.push(...(await this.#activityBack()));
    return out;
  }

  // The branches the environment deploys from, read back as declared.
  async #branchesBack(env, at, branches) {
    const policy = (await this.answer(at))?.deployment_branch_policy ?? null;
    let got;
    let want = branches;
    if (branches === "protected") got = policy?.protected_branches ? "protected" : policy;
    else if (policy?.custom_branch_policies) {
      const listed = (await this.answer(`${at}/deployment-branch-policies?per_page=100`)) ?? {};
      got = (listed.branch_policies ?? []).map((b) => b.name).sort();
      want = [...branches].sort();
    } else got = policy;
    return JSON.stringify(got) === JSON.stringify(want) ? [] : [`environments.${env}.branches is ${JSON.stringify(got)}, not ${JSON.stringify(want)}`];
  }

  async #settingsBack(at, variables, secrets, where = "") {
    const out = [];
    const base = at || "/actions";
    for (const [name, value] of Object.entries(variables)) {
      const found = await this.answer(`${base}/variables/${enc(name)}`);
      if (found?.value !== value) out.push(`${where}variables.${name} is ${py(found?.value)}, not ${py(value)}`);
    }
    for (const secret of secrets) if ((await this.answer(`${base}/secrets/${enc(secret)}`)) === null) out.push(`${where}secrets.${secret} is not there`);
    return out;
  }

  async #shaOrNull(ref) {
    return (await this.answer(`/commits/${enc(ref)}`))?.sha ?? null;
  }

  async #activityBack() {
    const { world } = this;
    const out = [];
    for (const check of world.checks ?? []) {
      const at = await this.#shaOrNull(check.ref);
      const runs = at ? ((await this.answer(`/commits/${at}/check-runs?check_name=${enc(check.name)}`))?.check_runs ?? []) : [];
      const status = check.status ?? "completed";
      const conclusion = status === "completed" ? check.conclusion ?? "success" : null;
      if (!runs.some((r) => r.status === status && (r.conclusion ?? null) === conclusion)) out.push(`checks.${check.name} on ${check.ref} is not ${status} ${conclusion ?? ""}`.trimEnd());
    }
    for (const status of world.statuses ?? []) {
      const at = await this.#shaOrNull(status.ref);
      const found = at ? ((await this.answer(`/commits/${at}/status`))?.statuses ?? []) : [];
      if (!found.some((s) => s.context === status.context && s.state === status.state)) out.push(`statuses.${status.context} on ${status.ref} is not ${status.state}`);
    }
    const pulls = world.pulls?.length ? ((await this.answer("/pulls?state=all&per_page=100")) ?? []) : [];
    for (const pull of world.pulls ?? []) {
      const found = pulls.find((p) => p.head?.ref === pull.head && p.base?.ref === pull.base);
      const state = pull.state ?? "open";
      const got = found ? (found.merged_at ? "merged" : found.state) : null;
      if (got !== state) out.push(`pulls.${pull.head} is ${got}, not ${state}`);
    }
    for (const release of world.releases ?? []) {
      const found = await this.answer(`/releases/tags/${enc(release.tag)}`);
      if (found === null) {
        out.push(`releases.${release.tag} is not there`);
        continue;
      }
      if (Boolean(found.prerelease) !== Boolean(release.prerelease)) out.push(`releases.${release.tag}.prerelease is ${found.prerelease}`);
      const names = new Set((found.assets ?? []).map((a) => a.name));
      for (const asset of Object.keys(release.assets ?? {})) if (!names.has(asset)) out.push(`releases.${release.tag}.assets.${asset} is not there`);
    }
    for (const tag of world.tags ?? []) {
      const found = await this.answer(`/git/ref/tags/${enc(tag.name)}`);
      if (found?.object?.sha !== (await this.#shaOrNull(tag.ref))) out.push(`tags.${tag.name} is not on ${tag.ref}`);
    }
    return out;
  }
}

// --- the test org's own secrets and variables --------------------------------------------
//
// `Given the GitHub organisation "o" holds:` takes one JSON document, every key optional:
//
//     {"secrets":   {"NAME": {"visibility": "all|selected", "repositories": ["r"]}},
//      "variables": {"NAME": {"value": "text", "visibility": "all|selected", "repositories": ["r"]}},
//      "absent":    ["NAME"]}
//
// As github_world.py's: repositories go with "selected" alone and name repositories the
// scenario declares (o/r as r); absent names what the org does not hold yet; a name is upper
// case, never GITHUB_*; "private" is refused.

export const ORG_KEYS = ["secrets", "variables", "absent"];
const ORG_NAME = /^[A-Z_][A-Z0-9_]*$/;

// What is wrong with a declared organisation's shape; with declared (the scenario's
// repositories, by short name), a selected repository it does not declare too.
export function orgProblems(world, declared = null) {
  if (!isObject(world)) return ["an organisation is declared as a JSON object"];
  const out = Object.keys(world).filter((k) => !ORG_KEYS.includes(k)).map((k) => `no key ${py(k)}: an organisation has ${ORG_KEYS.join(", ")}`);
  const seen = new Set();
  const nameOk = (where, name) => {
    if (typeof name !== "string" || !ORG_NAME.test(name) || name.startsWith("GITHUB_")) out.push(`${where} ${py(name)} is no name GitHub takes as it says it: A-Z, 0-9 and _, not GITHUB_`);
    else if (seen.has(name)) out.push(`${name} is named twice`);
    else seen.add(name);
  };
  for (const kind of ["secrets", "variables"]) {
    const held = world[kind] ?? {};
    if (!isObject(held)) {
      out.push(`${kind} is an object from each name to its visibility`);
      continue;
    }
    const allowed = ["visibility", "repositories", ...(kind === "variables" ? ["value"] : [])];
    for (const [name, how] of Object.entries(held)) {
      nameOk(kind, name);
      if (!isObject(how) || Object.keys(how).some((k) => !allowed.includes(k))) {
        out.push(`${kind}.${name} has visibility, repositories${kind === "variables" ? " and value" : ""}`);
        continue;
      }
      if (kind === "variables" && typeof how.value !== "string") out.push(`variables.${name}'s value is text`);
      const { visibility, repositories: repos } = how;
      if (visibility === "private") out.push(`${kind}.${name}: "private" is refused, as test repositories holding secrets are public on the free plan; it waits for a plan with org secrets on private repositories`);
      else if (!["all", "selected"].includes(visibility)) out.push(`${kind}.${name}'s visibility is "all" or "selected"`);
      if (visibility === "selected") {
        if (!Array.isArray(repos) || !repos.every((r) => typeof r === "string" && r)) out.push(`${kind}.${name} is selected: its repositories are a list of names`);
        else if (declared !== null) {
          const missing = repos.filter((r) => !declared.includes(r));
          if (missing.length) out.push(`${kind}.${name} names ${missing.join(", ")}, which the scenario declares no repository as`);
        }
      } else if (repos !== undefined) out.push(`${kind}.${name}'s repositories go with "selected" alone`);
    }
  }
  const absent = world.absent ?? [];
  if (!Array.isArray(absent)) out.push("absent is a list of names");
  else for (const name of absent) nameOk("absent", name);
  return out;
}

// Every name a declared organisation says: what it holds and what it does not yet.
export function orgNames(world) {
  return [...Object.keys(world.secrets ?? {}), ...Object.keys(world.variables ?? {}), ...(world.absent ?? [])];
}

// Converges and reads back the test org's own secrets and variables. real is each name as
// the org holds it; repoId(r) the id of the scenario's repository r; read, a GET's JSON or
// null by its path (org's when not given).
export class OrgWorld {
  constructor(org, owner, world, { real = null, repoId = null, read = null, sleep = null, tries = TRIES } = {}) {
    Object.assign(this, { org, owner, world, tries, repoId });
    this.real = real ?? ((name) => name);
    this.read = read ?? (async (path) => {
      const got = await org.get(path);
      return got.ok && got.body.length ? named(got.json()) : null;
    });
    this.sleep = sleep ?? ((s) => org.sleep(s));
  }

  at(kind, name) {
    return `/orgs/${enc(this.owner)}/actions/${kind}/${enc(this.real(name))}`;
  }

  async #seenBy(how) {
    const body = { visibility: how.visibility };
    if (how.visibility === "selected") body.selected_repository_ids = await Promise.all(how.repositories.map((r) => this.repoId(r)));
    return body;
  }

  async converge() {
    const { world, org } = this;
    let key = null;
    for (const [name, how] of Object.entries(world.secrets ?? {})) {
      key ??= await org.api("GET", `/orgs/${enc(this.owner)}/actions/secrets/public-key`, undefined, "reading the org's public key");
      const body = { encrypted_value: await seal(key.key, `a seeded secret's value (${name})`), key_id: key.key_id, ...(await this.#seenBy(how)) };
      await org.api("PUT", this.at("secrets", name), body, `setting the org's secret ${name}`);
    }
    for (const [name, how] of Object.entries(world.variables ?? {})) {
      await org.api("POST", `/orgs/${enc(this.owner)}/actions/variables`, { name: this.real(name), value: how.value, ...(await this.#seenBy(how)) }, `setting the org's variable ${name}`);
    }
  }

  async verify() {
    let differences = [];
    for (let attempt = 0; attempt < this.tries; attempt++) {
      differences = await this.differences();
      if (!differences.length) return;
      if (attempt < this.tries - 1) await this.sleep(1);
    }
    throw new NotAsDeclared(`the organisation ${this.owner} is not as the scenario declares it: ${differences.join("; ")}`);
  }

  async differences() {
    const out = [];
    for (const kind of ["secrets", "variables"]) {
      for (const [name, how] of Object.entries(this.world[kind] ?? {})) {
        const found = await this.read(this.at(kind, name));
        if (found === null) {
          out.push(`${kind}.${name} is not there`);
          continue;
        }
        if (kind === "variables" && found.value !== how.value) out.push(`variables.${name} is ${py(found.value)}, not ${py(how.value)}`);
        if (found.visibility !== how.visibility) out.push(`${kind}.${name} is visible to ${py(found.visibility)}, not ${py(how.visibility)}`);
        else if (how.visibility === "selected") {
          const listed = (await this.read(`${this.at(kind, name)}/repositories?per_page=100`)) ?? {};
          const got = (listed.repositories ?? []).map((r) => r.name ?? "").sort();
          const want = [...how.repositories].sort();
          if (JSON.stringify(got) !== JSON.stringify(want)) out.push(`${kind}.${name} is visible to ${py(got)}, not ${py(want)}`);
        }
      }
    }
    for (const name of this.world.absent ?? []) {
      for (const kind of ["secrets", "variables"]) {
        if ((await this.read(this.at(kind, name))) !== null) out.push(`${kind}.${name} is there, but the scenario says the org does not hold it`);
      }
    }
    return out;
  }
}
