// A stand-in for the GitHub test org, as a fetch: tests/steps/github_standin.py in Node.
// The calls the recording steps make (repositories, refs, trees, commits, the app's
// token), and what the code under test calls in these scenarios; it keeps what it is
// asked, and answers as GitHub does, a ref someone else moved not fast-forwarded.
import { createHash, verify } from "node:crypto";

export const MINTED = "ghs_minted";

const sha = (kind, data) => createHash("sha1").update(`${kind}:${JSON.stringify(data)}`).digest("hex");
const json = (status, data) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });

export class StandInGitHub {
  repos = {};
  trees = {};
  commits = {};
  requests = [];
  taken = 0;
  refuse = {}; // "METHOD /path-pattern" -> status
  unsettled = 0; // a new repository's first branch is not there for this many asks
  upstreams = {}; // public repositories outside the org, by OWNER/REPO
  secondFork = "existing"; // how a fork of a repository the org has one of is answered
  moved = {}; // a renamed repository's old name -> its new one
  forgets = new Set(); // what it answers it made, and then has not
  lag = 0; // a variable it made shows only after this many reads back
  keys = null;
  // The org's own secrets and variables, by kind and name: visibility, repository ids, value, made.
  orgItems = { secrets: {}, variables: {} };
  nextId = 100;
  publicKey = null;
  clientId = null;

  constructor(org = "SustenautTest", tokens = []) {
    this.org = org;
    this.tokens = new Set(tokens);
  }

  tree(files) {
    const at = sha("tree", files);
    this.trees[at] = { ...files };
    return at;
  }

  commit(tree, parents, message = "") {
    const at = sha("commit", [tree, parents, message, Object.keys(this.commits).length]);
    this.commits[at] = { tree, parents: [...parents], message };
    return at;
  }

  addRepo(name, createdAt, files = null) {
    const refs = {};
    if (files !== null) refs.main = this.commit(this.tree(files), [], "first");
    this.repos[name] = { id: (this.nextId += 1), name, created_at: createdAt, private: true, description: "", default_branch: "main", refs, visibility: "private", archived: false, variables: {}, secrets: {}, environments: {}, rulesets: [], tags: {}, checks: [], statuses: [], pulls: [], releases: [] };
  }

  files(name, branch) {
    return { ...this.trees[this.commits[this.repos[name].refs[branch]].tree] };
  }

  ancestors(at) {
    const seen = new Set();
    const todo = [at];
    while (todo.length) {
      const one = todo.pop();
      if (seen.has(one)) continue;
      seen.add(one);
      todo.push(...this.commits[one].parents);
    }
    return seen;
  }

  shown(repo) {
    return { id: repo.id, name: repo.name, full_name: `${this.org}/${repo.name}`, private: repo.private, visibility: repo.visibility ?? "private", archived: repo.archived ?? false, fork: repo.fork ?? false, ...(repo.parent ? { parent: { full_name: repo.parent } } : {}), allow_auto_merge: repo.allow_auto_merge ?? false, security_and_analysis: Object.fromEntries(Object.entries(repo.scanning ?? {}).map(([k, v]) => [k, { status: v }])), default_branch: repo.default_branch, created_at: repo.created_at, owner: { login: this.org }, html_url: `https://github.com/${this.org}/${repo.name}` };
  }

  fetch = async (url, init = {}) => {
    const target = new URL(String(url));
    const path = target.pathname;
    const method = init.method ?? "GET";
    const text = init.body === undefined || init.body === null ? "" : typeof init.body === "string" ? init.body : new TextDecoder().decode(init.body);
    let body = null;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      body = { bytes: text };
    }
    const auth = new Headers(init.headers ?? {}).get("authorization") ?? "";
    this.requests.push({ method, path, auth, body, plugin: init.integrations?.plugin, operation: init.integrations?.operation });
    for (const [rule, status] of Object.entries(this.refuse)) {
      const [m, pattern] = rule.split(" ");
      if (m === method && new RegExp(`^${pattern.replaceAll("*", "[^/]+")}$`).test(path)) return json(status, { message: "refused by the stand-in" });
    }
    if (!["api.github.com", "uploads.github.com"].includes(target.host)) return json(404, { message: "Not Found" });
    if (/^\/app\/installations\/\d+\/access_tokens$/.test(path) && method === "POST") return this.#mint(auth);
    if (!this.tokens.has(auth.replace(/^Bearer /, ""))) return json(401, { message: "Bad credentials" });
    let m = /^\/orgs\/([^/]+)\/repos$/.exec(path);
    if (m) {
      if (decodeURIComponent(m[1]) !== this.org) return json(404, { message: "Not Found" });
      return method === "GET" ? this.#list(target.searchParams) : this.#create(body);
    }
    if ((m = /^\/orgs\/([^/]+)\/actions\/(secrets|variables)(?:\/([^/]+))?(\/repositories)?$/.exec(path)) && decodeURIComponent(m[1]) === this.org) {
      return this.#orgItem(method, m[2], m[3] ? decodeURIComponent(m[3]) : null, Boolean(m[4]), body, target.searchParams);
    }
    if ((m = /^\/repos\/([^/]+)\/([^/]+)\/forks$/.exec(path)) && method === "POST") return this.#fork(`${decodeURIComponent(m[1])}/${decodeURIComponent(m[2])}`, body);
    m = /^\/repos\/([^/]+)\/([^/]+)(\/.*)?$/.exec(path);
    // GitHub's redirect from a renamed repository's old name, followed.
    if (m && decodeURIComponent(m[1]) === this.org && decodeURIComponent(m[2]) in this.moved) m = /^\/repos\/([^/]+)\/([^/]+)(\/.*)?$/.exec(`/repos/${this.org}/${this.moved[decodeURIComponent(m[2])]}${m[3] ?? ""}`);
    if (!m || decodeURIComponent(m[1]) !== this.org || !(decodeURIComponent(m[2]) in this.repos)) return json(404, { message: "Not Found" });
    const name = decodeURIComponent(m[2]);
    const rest = m[3] ?? "";
    const repo = this.repos[name];
    if (rest === "" && method === "GET") return json(200, this.shown(repo));
    if (rest === "" && method === "DELETE") {
      delete this.repos[name];
      return new Response(null, { status: 204 });
    }
    if ((m = /^\/git\/ref\/heads\/(.+)$/.exec(rest)) && method === "GET") {
      if (this.unsettled > 0) {
        this.unsettled -= 1;
        return json(404, { message: "Not Found" });
      }
      if (!Object.keys(repo.refs).length) return json(409, { message: "Git Repository is empty." });
      const at = repo.refs[decodeURIComponent(m[1])];
      return at ? json(200, { object: { sha: at, type: "commit" } }) : json(404, { message: "Not Found" });
    }
    if ((m = /^\/git\/refs\/heads\/(.+)$/.exec(rest)) && method === "PATCH") {
      const branch = decodeURIComponent(m[1]);
      if (!(branch in repo.refs)) return json(422, { message: "Reference does not exist" });
      if (!body.force && !this.ancestors(body.sha).has(repo.refs[branch])) return json(422, { message: "Update is not a fast forward" });
      repo.refs[branch] = body.sha;
      return json(200, { object: { sha: body.sha } });
    }
    const world = await this.#world(repo, method, rest, target.searchParams, body);
    if (world) return world;
    if (rest === "/git/refs" && method === "POST") {
      const branch = body.ref.replace(/^refs\/heads\//, "");
      if (branch in repo.refs) return json(422, { message: "Reference already exists" });
      repo.refs[branch] = body.sha;
      return json(201, { object: { sha: body.sha } });
    }
    if (rest === "/git/trees" && method === "POST") {
      const files = body.base_tree ? { ...this.trees[body.base_tree] } : {};
      for (const entry of body.tree) {
        if (entry.sha === null) delete files[entry.path];
        else files[entry.path] = entry.content;
      }
      return json(201, { sha: this.tree(files) });
    }
    if (rest === "/git/commits" && method === "POST") return json(201, { sha: this.commit(body.tree, body.parents, body.message) });
    if ((m = /^\/git\/commits\/([0-9a-f]{40})$/.exec(rest)) && method === "GET" && this.commits[m[1]]) {
      const found = this.commits[m[1]];
      return json(200, { sha: m[1], tree: { sha: found.tree }, parents: found.parents.map((p) => ({ sha: p })) });
    }
    return json(404, { message: "Not Found" });
  };

  shaOf(repo, ref) {
    return repo.refs[ref] ?? repo.tags[ref] ?? (ref in this.commits ? ref : null);
  }

  // The calls a declared repository's making and reading back make; null for another.
  async #world(repo, method, rest, query, body) {
    const ok = (data, status = 200) => json(status, data);
    const none = () => json(404, { message: "Not Found" });
    let m;
    if (rest === "" && method === "PATCH" && "name" in body) {
      const old = repo.name;
      delete this.repos[old];
      this.repos[body.name] = repo;
      repo.name = body.name;
      this.moved[old] = body.name;
      return ok(this.shown(repo));
    }
    if (rest === "/vulnerability-alerts") {
      if (method === "PUT" || method === "DELETE") repo.alerts = method === "PUT";
      return method !== "GET" || repo.alerts ? new Response(null, { status: 204 }) : none();
    }
    if (rest === "" && method === "PATCH") {
      if (repo.archived) return json(403, { message: "Repository was archived so is read-only." });
      if ("default_branch" in body && !(body.default_branch in repo.refs)) return json(422, { message: "Validation Failed" });
      for (const k of ["visibility", "archived", "default_branch", "allow_auto_merge"]) if (k in body) repo[k] = body[k];
      for (const [k, v] of Object.entries(body.security_and_analysis ?? {})) {
        if (repo.visibility === "private") return json(422, { message: "Secret scanning is not available for this repository" });
        (repo.scanning ??= {})[k] = v.status;
      }
      repo.private = repo.visibility === "private";
      return ok(this.shown(repo));
    }
    if ((m = /^\/commits\/([^/]+)$/.exec(rest)) && method === "GET") {
      const at = this.shaOf(repo, decodeURIComponent(m[1]));
      return at ? ok({ sha: at }) : none();
    }
    if ((m = /^\/contents\/(.+)$/.exec(rest)) && method === "GET") {
      const at = this.shaOf(repo, query.get("ref") ?? repo.default_branch);
      const files = at ? this.trees[this.commits[at].tree] : {};
      const path = decodeURIComponent(m[1]);
      return path in files ? ok({ path, content: `${Buffer.from(files[path]).toString("base64")}\n` }) : none();
    }
    if ((m = /^\/environments\/([^/]+)$/.exec(rest))) {
      const env = decodeURIComponent(m[1]);
      if (method === "PUT") {
        if (repo.visibility === "private") return json(422, { message: "Environments are not available on private repositories" });
        const held = (repo.environments[env] ??= { variables: {}, secrets: {} });
        if (body?.deployment_branch_policy) {
          held.policy = body.deployment_branch_policy;
          held.branches ??= [];
        }
        return ok({ name: env });
      }
      return env in repo.environments ? ok({ name: env, deployment_branch_policy: repo.environments[env].policy ?? null }) : none();
    }
    if ((m = /^\/environments\/([^/]+)\/deployment-branch-policies$/.exec(rest))) {
      const held = repo.environments[decodeURIComponent(m[1])];
      if (!held) return none();
      if (method === "POST") {
        (held.branches ??= []).push(body.name);
        return ok({ name: body.name });
      }
      return ok({ total_count: (held.branches ?? []).length, branch_policies: (held.branches ?? []).map((name) => ({ name })) });
    }
    if ((m = /^(\/environments\/[^/]+)?(?:\/actions)?\/(variables|secrets)(?:\/([^/]+))?$/.exec(rest))) {
      const holds = m[1] ? repo.environments[decodeURIComponent(m[1].split("/")[2])] : repo;
      if (!holds) return none();
      const kind = m[2];
      const name = m[3] ? decodeURIComponent(m[3]) : null;
      if (kind === "secrets" && name === "public-key" && method === "GET") return ok({ key_id: "k1", key: await this.publicKey64() });
      if (kind === "variables" && method === "POST" && name === null) {
        if (!this.forgets.has("variables")) holds.variables[body.name.toUpperCase()] = body.value;
        return ok({}, 201);
      }
      if (kind === "secrets" && method === "PUT" && name) {
        holds.secrets[name.toUpperCase()] = await this.open(body.encrypted_value);
        return ok({}, 201);
      }
      if (method === "GET" && name) {
        if (kind === "variables" && this.lag > 0) {
          this.lag -= 1;
          return none();
        }
        const found = holds[kind][name.toUpperCase()];
        return found === undefined ? none() : ok({ name: name.toUpperCase(), ...(kind === "variables" ? { value: found } : {}) });
      }
      if (method === "GET") {
        const listed = Object.entries(holds[kind]).map(([n, v]) => ({ name: n, ...(kind === "variables" ? { value: v } : {}) }));
        return ok({ total_count: listed.length, [kind]: listed });
      }
      return null;
    }
    if (rest === "/rulesets") {
      if (method === "POST") {
        if (repo.visibility === "private") return json(403, { message: "Upgrade to GitHub Pro or make this repository public" });
        repo.rulesets.push({ id: repo.rulesets.length + 1, ...body });
        return ok(repo.rulesets.at(-1), 201);
      }
      return ok(repo.rulesets.map((r) => ({ id: r.id, name: r.name })));
    }
    if ((m = /^\/rulesets\/(\d+)$/.exec(rest)) && method === "GET") {
      const found = repo.rulesets.find((r) => r.id === Number(m[1]));
      return found ? ok({ ...found, source: `${this.org}/${repo.name}` }) : none();
    }
    if (rest === "/git/refs" && method === "POST" && body.ref.startsWith("refs/tags/")) {
      repo.tags[body.ref.slice("refs/tags/".length)] = body.sha;
      return ok({ ref: body.ref, object: { sha: body.sha } }, 201);
    }
    if ((m = /^\/git\/ref\/tags\/(.+)$/.exec(rest)) && method === "GET") {
      const at = repo.tags[decodeURIComponent(m[1])];
      return at ? ok({ object: { sha: at, type: "commit" } }) : none();
    }
    if (rest === "/check-runs" && method === "POST") {
      repo.checks.push({ ...body });
      return ok({ id: repo.checks.length }, 201);
    }
    if ((m = /^\/commits\/([0-9a-f]{40})\/(check-runs|status)$/.exec(rest)) && method === "GET") {
      if (m[2] === "check-runs") {
        const name = query.get("check_name");
        const runs = repo.checks.filter((c) => c.head_sha === m[1] && (name === null || c.name === name)).map((c) => ({ name: c.name, status: c.status, conclusion: c.conclusion ?? null }));
        return ok({ total_count: runs.length, check_runs: runs });
      }
      return ok({ statuses: repo.statuses.filter((s) => s.sha === m[1]) });
    }
    if ((m = /^\/statuses\/([0-9a-f]{40})$/.exec(rest)) && method === "POST") {
      repo.statuses.unshift({ sha: m[1], ...body });
      return ok({}, 201);
    }
    if (rest === "/pulls") {
      if (method === "POST") {
        repo.pulls.push({ number: repo.pulls.length + 1, state: "open", merged_at: null, title: body.title, head: { ref: body.head }, base: { ref: body.base } });
        return ok({ number: repo.pulls.length }, 201);
      }
      return ok(repo.pulls);
    }
    if ((m = /^\/pulls\/(\d+)(\/merge)?$/.exec(rest))) {
      const pull = repo.pulls[Number(m[1]) - 1];
      if (m[2] && method === "PUT") {
        const head = repo.refs[pull.head.ref];
        const base = pull.base.ref;
        repo.refs[base] = this.commit(this.commits[head].tree, [repo.refs[base], head], "merge");
        Object.assign(pull, { state: "closed", merged_at: "2026-12-02T00:00:00Z" });
        return ok({ merged: true });
      }
      if (method === "PATCH") {
        pull.state = body.state;
        return ok(pull);
      }
    }
    if (rest === "/releases" && method === "POST") {
      repo.tags[body.tag_name] ??= this.shaOf(repo, body.target_commitish);
      repo.releases.push({ id: 70 + repo.releases.length, tag_name: body.tag_name, prerelease: body.prerelease ?? false, assets: [] });
      return ok(repo.releases.at(-1), 201);
    }
    if ((m = /^\/releases\/(\d+)\/assets$/.exec(rest)) && method === "POST") {
      repo.releases.find((r) => r.id === Number(m[1])).assets.push({ name: query.get("name"), text: body.bytes });
      return ok({ name: query.get("name") }, 201);
    }
    if ((m = /^\/releases\/tags\/(.+)$/.exec(rest)) && method === "GET") {
      const found = repo.releases.find((r) => r.tag_name === decodeURIComponent(m[1]));
      return found ? ok(found) : none();
    }
    return null;
  }

  // Each repository's and environment's secrets are sealed to this key pair, as GitHub's.
  async #sodium() {
    const sodium = (await import("libsodium-wrappers")).default;
    await sodium.ready;
    this.keys ??= sodium.crypto_box_keypair();
    return sodium;
  }

  async publicKey64() {
    const sodium = await this.#sodium();
    return sodium.to_base64(this.keys.publicKey, sodium.base64_variants.ORIGINAL);
  }

  async open(sealed) {
    const sodium = await this.#sodium();
    return sodium.to_string(sodium.crypto_box_seal_open(sodium.from_base64(sealed, sodium.base64_variants.ORIGINAL), this.keys.publicKey, this.keys.privateKey));
  }

  // A fork of a public repository outside the org: made at once here, though GitHub answers
  // 202 and makes it after (the unsettled asks stand for that).
  #fork(upstream, body) {
    if (!(upstream in this.upstreams) || body.organization !== this.org) return json(404, { message: "Not Found" });
    const had = Object.values(this.repos).find((r) => r.parent === upstream);
    if (had && this.secondFork === "refused") return json(422, { message: "Repository creation failed: name already exists on this account" });
    if (had) return json(202, this.shown(had)); // GitHub answers with the fork the org has
    if (body.name in this.repos) return json(422, { message: "Repository creation failed: name already exists on this account" });
    this.addRepo(body.name, new Date().toISOString().slice(0, 19) + "Z", { ...this.upstreams[upstream] });
    Object.assign(this.repos[body.name], { fork: true, parent: upstream, visibility: "public", private: false });
    return json(202, this.shown(this.repos[body.name]));
  }

  async #orgItem(method, kind, name, listing, body, params) {
    const held = this.orgItems[kind];
    const made = () => new Date().toISOString().slice(0, 19) + "Z";
    if (kind === "secrets" && name === "public-key" && method === "GET") return json(200, { key_id: "org-k1", key: await this.publicKey64() });
    if (name === null) {
      if (method === "POST" && kind === "variables") {
        held[body.name.toUpperCase()] = { value: body.value, visibility: body.visibility, ids: [...(body.selected_repository_ids ?? [])], created_at: made() };
        return json(201, {});
      }
      const size = Number(params.get("per_page") ?? 30);
      const page = Number(params.get("page") ?? 1);
      const names = Object.keys(held).sort().slice((page - 1) * size, page * size);
      return json(200, { total_count: Object.keys(held).length, [kind]: names.map((n) => ({ name: n, created_at: held[n].created_at })) });
    }
    const upper = name.toUpperCase();
    const there = held[upper];
    if (listing) {
      if (!there) return json(404, { message: "Not Found" });
      const repos = Object.values(this.repos).filter((r) => there.ids.includes(r.id));
      return json(200, { total_count: repos.length, repositories: repos.map((r) => ({ id: r.id, name: r.name })) });
    }
    if (method === "GET") return there ? json(200, { name: upper, visibility: there.visibility, ...(kind === "variables" ? { value: there.value } : {}) }) : json(404, { message: "Not Found" });
    if (method === "DELETE") {
      if (!there) return json(404, { message: "Not Found" });
      delete held[upper];
      return new Response(null, { status: 204 });
    }
    if (method === "PUT" && kind === "secrets") {
      await this.open(body.encrypted_value);
      held[upper] = { visibility: body.visibility, ids: [...(body.selected_repository_ids ?? [])], created_at: there?.created_at ?? made() };
      return new Response(null, { status: there ? 204 : 201 });
    }
    return json(404, { message: "Not Found" });
  }

  #create(body) {
    if (this.taken > 0 || body.name in this.repos) {
      this.taken = Math.max(0, this.taken - 1);
      return json(422, { message: "Repository creation failed.", errors: [{ message: "name already exists on this account" }] });
    }
    this.addRepo(body.name, new Date().toISOString().slice(0, 19) + "Z", body.auto_init ? { "README.md": `# ${body.name}\n` } : null);
    Object.assign(this.repos[body.name], { private: body.private ?? false, description: body.description ?? "", visibility: body.private ? "private" : "public" });
    return json(201, this.shown(this.repos[body.name]));
  }

  #list(params) {
    const page = Number(params.get("page") ?? 1);
    const perPage = Number(params.get("per_page") ?? 30);
    return json(200, Object.keys(this.repos).sort().slice((page - 1) * perPage, page * perPage).map((n) => this.shown(this.repos[n])));
  }

  // A JWT the app's key signed, issued by its client id, is answered with a token.
  #mint(auth) {
    try {
      const [head, claims, signature] = auth.replace(/^Bearer /, "").split(".");
      const good = verify("RSA-SHA256", Buffer.from(`${head}.${claims}`), this.publicKey, Buffer.from(signature, "base64url"));
      if (!good || JSON.parse(Buffer.from(claims, "base64url").toString()).iss !== this.clientId) throw new Error("not the app's");
    } catch {
      return json(401, { message: "A JSON web token could not be decoded" });
    }
    this.tokens.add(MINTED);
    return json(201, { token: MINTED, expires_at: "2099-01-01T00:00:00Z" });
  }
}
