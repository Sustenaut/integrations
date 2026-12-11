"""A stand-in for the GitHub test org, as a Transport: the calls the recording steps and
the janitor make (repositories, refs, trees, commits, the app's token), and what the
code under test calls in these scenarios. It keeps what it is asked, and answers as
GitHub does, races included: a ref moved by someone else is not fast-forwarded."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from integrations.calls import Request, Response
from nacl.encoding import Base64Encoder
from nacl.public import PrivateKey, SealedBox

MINTED = "ghs_minted"
ACTIONS_APP = 15368  # GitHub Actions, as a ruleset's bypass actor


def _sha(kind: str, data) -> str:
    return hashlib.sha1(f"{kind}:{json.dumps(data, sort_keys=True)}".encode()).hexdigest()


class StandInGitHub:
    def __init__(self, org: str = "SustenautTest", tokens: tuple[str, ...] = ()):
        self.org = org
        self.repos: dict[str, dict] = {}
        self.trees: dict[str, dict[str, str]] = {}
        self.commits: dict[str, dict] = {}
        self.tokens = set(tokens)
        self.public_key = None  # the app's, to check a JWT's signature
        self.client_id: str | None = None
        self.requests: list[dict] = []
        self.taken: int = 0  # this many names are taken, as another process's
        self.refuse: dict[str, int] = {}  # "METHOD /path-pattern" -> status
        self.wants: dict[str, str] = {}  # "METHOD /path-pattern" -> the permissions GitHub says it needs, 403
        self.busy: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered "still in progress"
        self.locked: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered "lock could not be acquired"
        self.failing: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered 500
        self.conflicting: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered 409, still in progress
        self.repo_locked: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered 403, repository locked
        self.inaccessible: dict[str, int] = {}  # "METHOD /path-pattern" -> asks answered 403, not accessible
        self.unsettled = 0  # a new repository's first branch is not there for this many asks
        self.now = lambda: datetime.now(timezone.utc)
        self.upstreams: dict[str, dict[str, str]] = {}  # public repositories outside the org, by OWNER/REPO
        # The org's own secrets and variables, by kind and name: visibility, repository ids, value, made.
        self.org_items: dict[str, dict[str, dict]] = {"secrets": {}, "variables": {}}
        self.second_fork = "existing"  # how a fork of a repository the org has one of is answered
        self.moved: dict[str, str] = {}  # a renamed repository's old name -> its new one
        self.forgets: set[str] = set()  # what it answers it made, and then has not
        self.lag = 0  # what it made shows only after this many reads back
        self.next_id = 1000  # the id the last repository made has
        self.secret_key = PrivateKey.generate()  # each repository's and environment's secrets, as GitHub's

    # --- state ---------------------------------------------------------------------

    def tree(self, files: dict[str, str]) -> str:
        sha = _sha("tree", files)
        self.trees[sha] = dict(files)
        return sha

    def commit(self, tree: str, parents: list[str], message: str = "") -> str:
        sha = _sha("commit", [tree, parents, message, len(self.commits)])
        self.commits[sha] = {"tree": tree, "parents": list(parents), "message": message}
        return sha

    def add_repo(self, name: str, created_at: str, files: dict[str, str] | None = None) -> None:
        refs = {}
        if files is not None:
            refs["main"] = self.commit(self.tree(files), [], "first")
        self.next_id += 1
        self.repos[name] = {"id": self.next_id, "name": name, "created_at": created_at, "private": True,
                            "description": "",
                            "default_branch": "main", "refs": refs, "visibility": "private", "archived": False,
                            "variables": {}, "secrets": {}, "environments": {}, "rulesets": [], "tags": {},
                            "checks": [], "statuses": [], "pulls": [], "releases": []}

    def _org_item(self, method: str, kind: str, name: str | None, repositories: bool, body: Any, query: dict) -> Response:
        held = self.org_items[kind]
        if kind == "secrets" and name == "public-key" and method == "GET":
            return self._json(200, {"key_id": "org-k1", "key": self.secret_key.public_key.encode(Base64Encoder).decode()})
        if name is None:
            if method == "POST" and kind == "variables":
                held[body["name"].upper()] = {"value": body["value"], "visibility": body["visibility"],
                                              "ids": list(body.get("selected_repository_ids", [])),
                                              "created_at": self.now().strftime("%Y-%m-%dT%H:%M:%SZ")}
                return self._json(201, {})
            size, page = int(query.get("per_page", ["30"])[0]), int(query.get("page", ["1"])[0])
            names = sorted(held)[(page - 1) * size:page * size]
            return self._json(200, {"total_count": len(held),
                                    kind: [{"name": n, "created_at": held[n]["created_at"]} for n in names]})
        name = name.upper()
        there = held.get(name)
        if repositories:
            if there is None:
                return self._json(404, {"message": "Not Found"})
            repos = [r for r in self.repos.values() if r["id"] in there["ids"]]
            return self._json(200, {"total_count": len(repos), "repositories": [{"id": r["id"], "name": r["name"]} for r in repos]})
        if method == "GET":
            if there is None:
                return self._json(404, {"message": "Not Found"})
            return self._json(200, {"name": name, "visibility": there["visibility"],
                                    **({"value": there["value"]} if kind == "variables" else {})})
        if method == "DELETE":
            return Response(204) if held.pop(name, None) is not None else self._json(404, {"message": "Not Found"})
        if method == "PUT" and kind == "secrets":
            SealedBox(self.secret_key).decrypt(base64.b64decode(body["encrypted_value"]))
            held[name] = {"visibility": body["visibility"], "ids": list(body.get("selected_repository_ids", [])),
                          "created_at": (there or {}).get("created_at") or self.now().strftime("%Y-%m-%dT%H:%M:%SZ")}
            return Response(201 if there is None else 204)
        return self._json(404, {"message": "Not Found"})

    def files(self, name: str, branch: str) -> dict[str, str]:
        return dict(self.trees[self.commits[self.repos[name]["refs"][branch]]["tree"]])

    def ancestors(self, sha: str) -> set[str]:
        seen, todo = set(), [sha]
        while todo:
            at = todo.pop()
            if at not in seen:
                seen.add(at)
                todo += self.commits[at]["parents"]
        return seen

    # --- the transport -------------------------------------------------------------------

    def send(self, request: Request, timeout: float) -> Response:
        parts = urlsplit(request.url)
        path, query = parts.path, parse_qs(parts.query)
        try:
            body = json.loads(request.body) if request.body else None
        except ValueError:
            body = {"bytes": request.body.decode("utf-8")}
        auth = {k.lower(): v for k, v in request.headers.items()}.get("authorization", "")
        self.requests.append({"method": request.method, "path": path, "query": parts.query, "auth": auth,
                              "body": body, "plugin": request.plugin, "operation": request.operation})
        for rule, left in self.busy.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.busy[rule] = left - 1
                return self._json(422, {"message": "Failed to update visibility. A previous repository "
                                                   "operation is still in progress."})
        for rule, left in self.conflicting.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.conflicting[rule] = left - 1
                return self._json(409, {"message": "A conflicting repository operation is still in progress."})
        for rule, left in self.repo_locked.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.repo_locked[rule] = left - 1
                return self._json(403, {"message": "Repository has been locked."})
        for rule, left in self.inaccessible.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.inaccessible[rule] = left - 1
                return self._json(403, {"message": "Resource not accessible by integration"})
        for rule, left in self.failing.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.failing[rule] = left - 1
                return self._json(500, {"message": "Server Error"})
        for rule, left in self.locked.items():
            method, _, pattern = rule.partition(" ")
            if left and method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                self.locked[rule] = left - 1
                return self._json(422, {"message": "Validation Failed", "errors": [
                    {"resource": "Repository", "code": "custom", "field": "name",
                     "message": "retired namespace lock could not be acquired"}]})
        for rule, wants in self.wants.items():
            method, _, pattern = rule.partition(" ")
            if method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                return Response(403, json.dumps({"message": "Resource not accessible by integration"}).encode(),
                                headers={"Content-Type": "application/json", "X-Accepted-GitHub-Permissions": wants})
        for rule, status in self.refuse.items():
            method, _, pattern = rule.partition(" ")
            if method == request.method and re.fullmatch(pattern.replace("*", "[^/]+"), path):
                return self._json(status, {"message": "refused by the stand-in"})
        if parts.netloc not in ("api.github.com", "uploads.github.com"):
            return self._json(404, {"message": "Not Found"})
        m = re.fullmatch(r"/app/installations/(\d+)/access_tokens", path)
        if m and request.method == "POST":
            return self._mint(auth)
        if auth.removeprefix("Bearer ") not in self.tokens:
            return self._json(401, {"message": "Bad credentials"})
        m = re.fullmatch(r"/orgs/([^/]+)/repos", path)
        if m:
            if unquote(m.group(1)) != self.org:
                return self._json(404, {"message": "Not Found"})
            return self._list(query) if request.method == "GET" else self._create(body)
        m = re.fullmatch(r"/orgs/([^/]+)/actions/(secrets|variables)(?:/([^/]+))?(/repositories)?", path)
        if m and unquote(m.group(1)) == self.org:
            return self._org_item(request.method, m.group(2), unquote(m.group(3)) if m.group(3) else None,
                                  bool(m.group(4)), body, query)
        m = re.fullmatch(r"/orgs/([^/]+)/actions/permissions/repositories/(\d+)", path)
        if m and request.method in ("PUT", "DELETE") and unquote(m.group(1)) == self.org:
            found = next((r for r in self.repos.values() if r["id"] == int(m.group(2))), None)
            if found is None:
                return self._json(404, {"message": "Not Found"})
            found["actions"] = request.method == "PUT"
            return Response(204)
        m = re.fullmatch(r"/repos/([^/]+)/([^/]+)/forks", path)
        if m and request.method == "POST":
            return self._fork(f"{unquote(m.group(1))}/{unquote(m.group(2))}", body)
        m = re.fullmatch(r"/repos/([^/]+)/([^/]+)(/.*)?", path)
        if m and unquote(m.group(1)) == self.org and unquote(m.group(2)) in self.moved:
            m = re.fullmatch(r"/repos/([^/]+)/([^/]+)(/.*)?",  # GitHub's redirect, followed
                             f"/repos/{self.org}/{self.moved[unquote(m.group(2))]}{m.group(3) or ''}")
        if not m or unquote(m.group(1)) != self.org or unquote(m.group(2)) not in self.repos:
            return self._json(404, {"message": "Not Found"})
        name, rest = unquote(m.group(2)), m.group(3) or ""
        repo = self.repos[name]
        if rest == "" and request.method == "GET":
            return self._json(200, self._shown(repo))
        if rest == "" and request.method == "DELETE":
            del self.repos[name]
            return Response(204)
        m = re.fullmatch(r"/git/ref/heads/(.+)", rest)
        if m and request.method == "GET":
            if self.unsettled > 0:
                self.unsettled -= 1
                return self._json(404, {"message": "Not Found"})
            if not repo["refs"]:
                return self._json(409, {"message": "Git Repository is empty."})
            sha = repo["refs"].get(unquote(m.group(1)))
            return self._json(200, {"object": {"sha": sha, "type": "commit"}}) if sha else self._json(
                404, {"message": "Not Found"})
        m = re.fullmatch(r"/git/refs/heads/(.+)", rest)
        if m and request.method == "PATCH":
            branch = unquote(m.group(1))
            if branch not in repo["refs"]:
                return self._json(422, {"message": "Reference does not exist"})
            if not body.get("force") and repo["refs"][branch] not in self.ancestors(body["sha"]):
                return self._json(422, {"message": "Update is not a fast forward"})
            repo["refs"][branch] = body["sha"]
            return self._json(200, {"object": {"sha": body["sha"]}})
        world = self._world(repo, request.method, rest, query, body)
        if world is not None:
            return world
        if rest == "/git/refs" and request.method == "POST":
            branch = body["ref"].removeprefix("refs/heads/")
            if branch in repo["refs"]:
                return self._json(422, {"message": "Reference already exists"})
            repo["refs"][branch] = body["sha"]
            return self._json(201, {"object": {"sha": body["sha"]}})
        if rest == "/git/trees" and request.method == "POST":
            files = dict(self.trees[body["base_tree"]]) if body.get("base_tree") else {}
            for entry in body["tree"]:
                if entry.get("sha", "") is None:
                    files.pop(entry["path"], None)
                else:
                    files[entry["path"]] = entry["content"]
            return self._json(201, {"sha": self.tree(files)})
        if rest == "/git/commits" and request.method == "POST":
            return self._json(201, {"sha": self.commit(body["tree"], body["parents"], body["message"])})
        m = re.fullmatch(r"/git/commits/([0-9a-f]{40})", rest)
        if m and request.method == "GET" and m.group(1) in self.commits:
            found = self.commits[m.group(1)]
            return self._json(200, {"sha": m.group(1), "tree": {"sha": found["tree"]},
                                    "parents": [{"sha": p} for p in found["parents"]]})
        return self._json(404, {"message": "Not Found"})

    # --- the rest of a repository, as a declared one is made and read back --------------------

    def sha_of(self, repo: dict, ref: str) -> str | None:
        return repo["refs"].get(ref) or repo["tags"].get(ref) or (ref if ref in self.commits else None)

    def _world(self, repo: dict, method: str, rest: str, query: dict, body):  # noqa: C901, PLR0911, PLR0912
        """The calls a declared repository's making and reading back make; None for another."""
        ok, none = (lambda data, status=200: self._json(status, data)), self._json(404, {"message": "Not Found"})
        if rest == "" and method == "PATCH" and "name" in body:
            old, new = repo["name"], body["name"]
            self.repos[new] = self.repos.pop(old)
            repo["name"] = new
            self.moved[old] = new
            return ok(self._shown(repo))
        if rest == "" and method == "PATCH":
            if repo["archived"]:
                return self._json(403, {"message": "Repository was archived so is read-only."})
            if "default_branch" in body and body["default_branch"] not in repo["refs"]:
                return self._json(422, {"message": "Validation Failed"})
            repo.update({k: v for k, v in body.items() if k in ("visibility", "archived", "default_branch",
                                                                "allow_auto_merge")})
            for name, status in (body.get("security_and_analysis") or {}).items():
                if repo["visibility"] == "private":
                    return self._json(422, {"message": "Secret scanning is not available for this repository"})
                repo.setdefault("scanning", {})[name] = status["status"]
            repo["private"] = repo["visibility"] == "private"
            return ok(self._shown(repo))
        if method == "GET" and self.lag > 0 and rest.startswith("/actions/variables/"):
            self.lag -= 1
            return none
        if rest == "/actions/permissions" and method == "GET":
            return ok({"enabled": repo.get("actions", False), "allowed_actions": "all"})
        if rest == "/vulnerability-alerts":
            if method in ("PUT", "DELETE"):
                repo["alerts"] = method == "PUT"
            return Response(204) if method != "GET" or repo.get("alerts") else none
        m = re.fullmatch(r"/commits/([^/]+)", rest)
        if m and method == "GET":
            sha = self.sha_of(repo, unquote(m.group(1)))
            return ok({"sha": sha}) if sha else none
        m = re.fullmatch(r"/contents/(.+)", rest)
        if m and method == "GET":
            ref = query.get("ref", [repo["default_branch"]])[0]
            sha = self.sha_of(repo, ref)
            files = self.trees[self.commits[sha]["tree"]] if sha else {}
            path = unquote(m.group(1))
            if path not in files:
                return none
            return ok({"path": path, "content": base64.b64encode(files[path].encode()).decode() + "\n"})
        m = re.fullmatch(r"(/environments/[^/]+)?(?:/actions)?/(variables|secrets)(?:/([^/]+))?", rest)
        if rest.startswith("/environments/") and re.fullmatch(r"/environments/[^/]+", rest):
            env = unquote(rest.split("/")[2])
            if method == "PUT":
                if repo["visibility"] == "private":
                    return self._json(422, {"message": "Environments are not available on private repositories"})
                held = repo["environments"].setdefault(env, {"variables": {}, "secrets": {}})
                if (body or {}).get("deployment_branch_policy"):
                    held["policy"] = body["deployment_branch_policy"]
                    held.setdefault("branches", [])
                return ok({"name": env})
            held = repo["environments"].get(env)
            return ok({"name": env, "deployment_branch_policy": held.get("policy")}) if held is not None else none
        if re.fullmatch(r"/environments/[^/]+/deployment-branch-policies", rest):
            held = repo["environments"].get(unquote(rest.split("/")[2]))
            if held is None:
                return none
            if method == "POST":
                held.setdefault("branches", []).append(body["name"])
                return ok({"name": body["name"]}, 200)
            return ok({"total_count": len(held.get("branches", [])),
                       "branch_policies": [{"name": b} for b in held.get("branches", [])]})
        if m:
            env = unquote(m.group(1).split("/")[2]) if m.group(1) else None
            holds = repo["environments"].get(env) if env else repo
            if holds is None:
                return none
            kind, name = m.group(2), unquote(m.group(3)) if m.group(3) else None
            if kind == "secrets" and name == "public-key" and method == "GET":
                return ok({"key_id": "k1", "key": self.secret_key.public_key.encode(Base64Encoder).decode()})
            if kind == "variables" and method == "POST" and name is None:
                if "variables" not in self.forgets:
                    holds["variables"][body["name"].upper()] = body["value"]
                return ok({}, 201)
            if kind == "secrets" and method == "PUT" and name:
                opened = SealedBox(self.secret_key).decrypt(base64.b64decode(body["encrypted_value"])).decode()
                holds["secrets"][name.upper()] = opened
                return ok({}, 201)
            if method == "GET" and name:
                found = holds[kind].get(name.upper())
                return none if found is None else ok({"name": name.upper(), **({"value": found} if kind == "variables" else {})})
            if method == "GET":
                listed = [{"name": n, **({"value": v} if kind == "variables" else {})} for n, v in holds[kind].items()]
                return ok({"total_count": len(listed), kind: listed})
            return None
        if rest == "/rulesets":
            if method == "POST":
                if repo["visibility"] == "private":
                    return self._json(403, {"message": "Upgrade to GitHub Pro or make this repository public"})
                actions = any(a.get("actor_id") == ACTIONS_APP for a in body.get("bypass_actors", []))
                if actions and not repo.get("actions"):  # as GitHub, while the org lets Actions run in none
                    return self._json(422, {"message": "Validation Failed", "errors": [
                        "Actor GitHub Actions integration must be part of the ruleset source or owner org"]})
                repo["rulesets"].append({"id": len(repo["rulesets"]) + 1, **body})
                return ok(repo["rulesets"][-1], 201)
            return ok([{"id": r["id"], "name": r["name"]} for r in repo["rulesets"]])
        m = re.fullmatch(r"/rulesets/(\d+)", rest)
        if m and method == "GET":
            found = [r for r in repo["rulesets"] if r["id"] == int(m.group(1))]
            return ok({**found[0], "source": f"{self.org}/{repo['name']}"}) if found else none
        if rest == "/git/refs" and method == "POST" and body["ref"].startswith("refs/tags/"):
            repo["tags"][body["ref"].removeprefix("refs/tags/")] = body["sha"]
            return ok({"ref": body["ref"], "object": {"sha": body["sha"]}}, 201)
        m = re.fullmatch(r"/git/ref/tags/(.+)", rest)
        if m and method == "GET":
            sha = repo["tags"].get(unquote(m.group(1)))
            return ok({"object": {"sha": sha, "type": "commit"}}) if sha else none
        if rest == "/check-runs" and method == "POST":
            repo["checks"].append(dict(body))
            return ok({"id": len(repo["checks"])}, 201)
        m = re.fullmatch(r"/commits/([0-9a-f]{40})/(check-runs|status)", rest)
        if m and method == "GET":
            if m.group(2) == "check-runs":
                name = query.get("check_name", [None])[0]
                runs = [{"name": c["name"], "status": c["status"], "conclusion": c.get("conclusion")}
                        for c in repo["checks"] if c["head_sha"] == m.group(1) and name in (None, c["name"])]
                return ok({"total_count": len(runs), "check_runs": runs})
            return ok({"statuses": [s for s in repo["statuses"] if s["sha"] == m.group(1)]})
        m = re.fullmatch(r"/statuses/([0-9a-f]{40})", rest)
        if m and method == "POST":
            repo["statuses"].insert(0, {"sha": m.group(1), **body})
            return ok({}, 201)
        if rest == "/pulls":
            if method == "POST":
                number = len(repo["pulls"]) + 1
                repo["pulls"].append({"number": number, "state": "open", "merged_at": None, "title": body["title"],
                                      "head": {"ref": body["head"]}, "base": {"ref": body["base"]}})
                return ok({"number": number}, 201)
            return ok(repo["pulls"])
        m = re.fullmatch(r"/pulls/(\d+)(/merge)?", rest)
        if m:
            pull = repo["pulls"][int(m.group(1)) - 1]
            if m.group(2) and method == "PUT":
                head, base = repo["refs"][pull["head"]["ref"]], pull["base"]["ref"]
                repo["refs"][base] = self.commit(self.commits[head]["tree"], [repo["refs"][base], head], "merge")
                pull.update(state="closed", merged_at="2026-12-02T00:00:00Z")
                return ok({"merged": True})
            if method == "PATCH":
                pull.update(state=body["state"])
                return ok(pull)
        if rest == "/releases" and method == "POST":
            if body["tag_name"] not in repo["tags"]:  # as GitHub answers the app in a new repository
                return self._json(403, {"message": "Resource not accessible by integration"})
            repo["releases"].append({"id": 70 + len(repo["releases"]), "tag_name": body["tag_name"],
                                     "prerelease": body.get("prerelease", False), "assets": []})
            return ok(repo["releases"][-1], 201)
        m = re.fullmatch(r"/releases/(\d+)/assets", rest)
        if m and method == "POST":
            release = next(r for r in repo["releases"] if r["id"] == int(m.group(1)))
            release["assets"].append({"name": query["name"][0], "text": body["bytes"]})
            return ok({"name": query["name"][0]}, 201)
        m = re.fullmatch(r"/releases/tags/(.+)", rest)
        if m and method == "GET":
            found = [r for r in repo["releases"] if r["tag_name"] == unquote(m.group(1))]
            return ok(found[0]) if found else none
        return None

    @staticmethod
    def _json(status: int, data) -> Response:
        return Response(status, json.dumps(data).encode(), headers={"Content-Type": "application/json"})

    def _shown(self, repo: dict) -> dict:
        return {"id": repo["id"], "name": repo["name"], "full_name": f"{self.org}/{repo['name']}", "private": repo["private"],
                "visibility": repo.get("visibility", "private"), "archived": repo.get("archived", False),
                "fork": repo.get("fork", False), "allow_auto_merge": repo.get("allow_auto_merge", False),
                "security_and_analysis": {k: {"status": v} for k, v in repo.get("scanning", {}).items()},
                **({"parent": {"full_name": repo["parent"]}} if repo.get("parent") else {}),
                "default_branch": repo["default_branch"], "created_at": repo["created_at"],
                "owner": {"login": self.org}, "html_url": f"https://github.com/{self.org}/{repo['name']}"}

    def _fork(self, upstream: str, body: dict) -> Response:
        """A fork of a public repository outside the org: made at once here, though GitHub
        answers 202 and makes it after (the unsettled asks stand for that)."""
        if upstream not in self.upstreams or body.get("organization") != self.org:
            return self._json(404, {"message": "Not Found"})
        name = body["name"]
        had = next((r for r in self.repos.values() if r.get("parent") == upstream), None)
        if had is not None and self.second_fork == "refused":
            return self._json(422, {"message": "Repository creation failed: name already exists on this account"})
        if had is not None:  # GitHub answers with the fork the org has
            return self._json(202, self._shown(had))
        if name in self.repos:
            return self._json(422, {"message": "Repository creation failed: name already exists on this account"})
        self.add_repo(name, self.now().strftime("%Y-%m-%dT%H:%M:%SZ"), dict(self.upstreams[upstream]))
        self.repos[name].update(fork=True, parent=upstream, visibility="public", private=False,
                                forked=body.get("default_branch_only"))
        return self._json(202, self._shown(self.repos[name]))

    def _create(self, body: dict) -> Response:
        name = body["name"]
        if self.taken > 0 or name in self.repos:
            self.taken = max(0, self.taken - 1)
            return self._json(422, {"message": "Repository creation failed.",
                                    "errors": [{"message": "name already exists on this account"}]})
        self.add_repo(name, self.now().strftime("%Y-%m-%dT%H:%M:%SZ"), {"README.md": f"# {name}\n"}
                      if body.get("auto_init") else None)
        self.repos[name].update(private=body.get("private", False), description=body.get("description", ""),
                                visibility="private" if body.get("private", False) else "public")
        return self._json(201, self._shown(self.repos[name]))

    def _list(self, query: dict) -> Response:
        page, per_page = int(query.get("page", ["1"])[0]), int(query.get("per_page", ["30"])[0])
        names = sorted(self.repos)[(page - 1) * per_page:page * per_page]
        return self._json(200, [self._shown(self.repos[n]) for n in names])

    def _mint(self, auth: str) -> Response:
        """A JWT the app's key signed, issued by its client id, is answered with a token."""
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        jwt = auth.removeprefix("Bearer ")
        try:
            head, claims, signature = jwt.split(".")
            pad = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))  # noqa: E731
            self.public_key.verify(pad(signature), f"{head}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
            if json.loads(pad(claims))["iss"] != self.client_id:
                raise ValueError("another app")
        except Exception:  # noqa: BLE001 - any JWT that does not check out is refused, as GitHub does
            return self._json(401, {"message": "A JSON web token could not be decoded"})
        self.tokens.add(MINTED)
        return self._json(201, {"token": MINTED, "expires_at": "2099-01-01T00:00:00Z"})
