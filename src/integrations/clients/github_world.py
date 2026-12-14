"""A GitHub repository as a scenario declares it: one JSON document, made true of the
scenario's repository in the test org while recording, then read back.

`Given the GitHub repository "o/r" is:` (integrations.testing.github) takes it. Every key
is optional:

    {"files": {"PATH": "text"},
     "settings": {"visibility": "public|private", "archived": false, "default_branch": "main",
                  "actions": true},
     "variables": {"NAME": "value"},
     "secrets": ["NAME"],
     "environments": {"ENV": {"variables": {"NAME": "value"}, "secrets": ["NAME"],
                              "branches": "protected" | ["PATTERN"]}},
     "rulesets": [the body POST /repos/{o}/{r}/rulesets takes],
     "checks": [{"ref": "main", "name": "ci / passed", "status": "completed", "conclusion": "success"}],
     "statuses": [{"ref": "main", "context": "X", "state": "success"}],
     "pulls": [{"head": "BRANCH", "base": "main", "title": "T", "files": {"PATH": "text"},
                "state": "open|closed|merged"}],
     "releases": [{"tag": "v1.2.3", "prerelease": false, "assets": {"NAME": "text"}}],
     "tags": [{"name": "v0.1.0", "ref": "main"}]}

An environment's `branches` are the branches it deploys from: "protected" for protected
branches alone, a list of branch name patterns for those alone; without it, any branch.
A commit is named by a ref (a branch or a tag), never a sha. A secret's value is a dummy,
sealed to the repository's (or environment's) public key. A pull's files are committed on
its head branch, made from its base.

`converge` makes it so, in this order: settings but archived; variables, environments and
secrets; rulesets; then activity (pulls, tags, checks, statuses, releases, each on a tag
made first unless `tags` makes it); archived last.
`actions` turns GitHub Actions on (or off) for the repository through the org's list of
repositories Actions may run in, which a ruleset needs before GitHub Actions can be one of
its bypass actors. This assumes the org lets Actions run in selected repositories
(GitHub answers 409 otherwise), as SustenautTest does. A repository that declares rulesets or environments is made public, as GitHub's free plan
has neither on a private one. `verify` then reads it all back with plain GETs of its own,
field by field, trying again briefly for what GitHub has not settled yet, and raises
`NotAsDeclared` naming each difference.

This moves to pubforge's GitHub plugin later: nothing else should build on its internals. The
step's phrase and the document's schema are the contract, and stay the same across the move.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any
from urllib.parse import quote

KEYS = ("files", "settings", "variables", "secrets", "environments", "rulesets", "checks", "statuses", "pulls",
        "releases", "tags")
SETTINGS = ("visibility", "archived", "default_branch", "fork_of", "renamed_from", "allow_auto_merge",
            "security_and_analysis", "vulnerability_alerts", "actions")
SCANNING = ("secret_scanning", "secret_scanning_push_protection")
# What a seeded secret holds: no scenario reads it back, as GitHub shows none.
DUMMY = "a seeded secret's value"
# Tries of the read-back, a second apart, for what GitHub has not settled yet.
TRIES = 5


class NotAsDeclared(AssertionError):
    """The repository, read back, is not what the scenario declared."""


def problems(world: Any) -> list[str]:
    """What is wrong with a declared repository's shape."""
    if not isinstance(world, dict):
        return ["a repository is declared as a JSON object"]
    out = [f"no key {k!r}: a repository has {', '.join(KEYS)}" for k in world if k not in KEYS]

    def texts(key: str, value: Any) -> None:
        if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
            out.append(f"{key} is an object from each name to its text")

    def names(key: str, value: Any) -> None:
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            out.append(f"{key} is a list of names")

    def items(key: str, needs: tuple[str, ...]) -> list[dict]:
        found = world.get(key, [])
        if not isinstance(found, list) or not all(isinstance(e, dict) for e in found):
            out.append(f"{key} is a list of objects")
            return []
        for e in found:
            missing = [n for n in needs if not isinstance(e.get(n), str)]
            if missing:
                out.append(f"each of {key} names its {', '.join(missing)}")
        return found

    if "files" in world:
        texts("files", world["files"])
    settings = world.get("settings", {})
    if not isinstance(settings, dict) or set(settings) - set(SETTINGS):
        out.append(f"settings has {', '.join(SETTINGS)}")
    elif settings.get("visibility") not in (None, "public", "private"):
        out.append("settings' visibility is public or private")
    elif settings.get("visibility") == "private" and (world.get("rulesets") or world.get("environments")):
        out.append("a private repository has no rulesets or environments on GitHub's free plan: make it public")
    if isinstance(settings, dict):
        fork = settings.get("fork_of")
        if fork is not None and not (isinstance(fork, str) and fork.count("/") == 1 and all(fork.split("/"))):
            out.append("settings' fork_of is the public repository OWNER/REPO it is a fork of")
        old = settings.get("renamed_from")
        if old is not None and not (isinstance(old, str) and old.count("/") == 1 and all(old.split("/"))):
            out.append("settings' renamed_from is the name it had, OWNER/OLD")
        if fork and old:
            out.append("a repository is a fork or renamed, not both")
        for key in ("allow_auto_merge", "vulnerability_alerts", "actions"):
            if key in settings and not isinstance(settings[key], bool):
                out.append(f"settings' {key} is true or false")
        scanning = settings.get("security_and_analysis")
        if scanning is not None and not (isinstance(scanning, dict) and set(scanning) <= set(SCANNING)
                                         and all(v in ("enabled", "disabled") for v in scanning.values())):
            out.append(f"settings' security_and_analysis has {', '.join(SCANNING)}, each enabled or disabled")
        if settings.get("visibility") == "private" and scanning:
            out.append("secret scanning on a private repository needs GitHub Advanced Security: make it public")
    if "variables" in world:
        texts("variables", world["variables"])
    if "secrets" in world:
        names("secrets", world["secrets"])
    environments = world.get("environments", {})
    if not isinstance(environments, dict):
        out.append("environments is an object from each environment to its variables and secrets")
    else:
        for env, holds in environments.items():
            if not isinstance(holds, dict) or set(holds) - {"variables", "secrets", "branches"}:
                out.append(f"environment {env} has variables, secrets and branches")
                continue
            branches = holds.get("branches")
            if branches is not None and branches != "protected" and not (
                    isinstance(branches, list) and branches and all(isinstance(b, str) and b for b in branches)):
                out.append(f"environment {env}'s branches are \"protected\" or a list of branch name patterns")
            texts(f"environment {env}'s variables", holds.get("variables", {}))
            names(f"environment {env}'s secrets", holds.get("secrets", []))
    rulesets = world.get("rulesets", [])
    if not isinstance(rulesets, list) or not all(isinstance(r, dict) and isinstance(r.get("name"), str)
                                                 for r in rulesets):
        out.append("rulesets is a list of the bodies the API takes, each with its name")
    items("checks", ("ref", "name"))
    items("statuses", ("ref", "context", "state"))
    pulls = items("pulls", ("head", "base"))
    with_files = {p.get("head") for p in pulls if isinstance(p.get("files"), dict) and p["files"]}
    for pull in pulls:
        if pull.get("state", "open") not in ("open", "closed", "merged"):
            out.append("a pull's state is open, closed or merged")
        if "files" in pull:
            texts("a pull's files", pull["files"])
        if pull.get("head") not in with_files:
            # The step makes its head branch from its base: with no files, it has no commit
            # of its own, and GitHub opens no pull request for it, nor merges one.
            out.append(f"the pull from {pull.get('head')} needs files: GitHub opens no pull request whose head "
                       "branch has no commits of its own")
    for release in items("releases", ("tag",)):
        if "assets" in release:
            texts("a release's assets", release["assets"])
    items("tags", ("name", "ref"))
    return out


def made_names(world: dict) -> list[str]:
    """The variables and secrets it makes: the Recorder keeps them in their listings."""
    found = [*world.get("variables", {}), *world.get("secrets", [])]
    for holds in world.get("environments", {}).values():
        found += [*holds.get("variables", {}), *holds.get("secrets", [])]
    return list(dict.fromkeys(found))


def needs_public(world: dict) -> bool:
    """Whether the step makes it public: GitHub's free plan has rulesets, environments and
    secret scanning only on a public repository."""
    return bool(world.get("rulesets") or world.get("environments")
                or world.get("settings", {}).get("security_and_analysis")) and \
        world.get("settings", {}).get("visibility") is None


def _environment_body(branches: Any) -> dict:
    """PUT /environments/{env}'s body: the branches it deploys from, or none (any branch)."""
    if branches is None:
        return {}
    protected = branches == "protected"
    return {"deployment_branch_policy": {"protected_branches": protected, "custom_branch_policies": not protected}}


def seal(public_key: str, value: str) -> str:
    """`value` sealed to a base64 public key, as GitHub takes a secret (PyNaCl's SealedBox:
    integrations' testing extra)."""
    try:
        from nacl import encoding, public  # noqa: PLC0415
    except ImportError as e:
        raise RuntimeError("a declared secret is sealed with PyNaCl: install integrations[testing]") from e
    box = public.SealedBox(public.PublicKey(public_key.encode("utf-8"), encoding.Base64Encoder()))
    return base64.b64encode(box.encrypt(value.encode("utf-8"))).decode("ascii")


class World:
    """Converges and reads back one repository of the test org, through `org`
    (`GitHubTestOrg`), whose calls are never recorded."""

    def __init__(self, org: Any, name: str, world: dict, *, owner: str | None = None, read: Any = None,
                 exists: Any = None, partial: bool = False, old: str | None = None, sleep: Any = None,
                 tries: int = TRIES):
        """`read`, a GET's JSON or None by its path, reads back where `org` does not (a
        Then's reads, through the scenario's transport); `partial` compares only what
        `world` names; `old` is the name it had before it was renamed."""
        self.org, self.name, self.world, self.partial, self.old = org, name, world, partial, old
        self.owner = owner or org.org
        self.repo = f"/repos/{quote(self.owner)}/{quote(name)}"
        self.read = read or (lambda path: self._org_read(path))
        self.exists = exists or (lambda path: org.get(path).status in (200, 204))
        self.sleep, self.tries = sleep or (lambda s: org.sleep(s)), tries

    def _org_read(self, path: str) -> Any:
        response = self.org.get(path)
        return response.json() if response.ok and response.body else None

    # --- calls ----------------------------------------------------------------------------

    def call(self, method: str, path: str, body: Any = None, doing: str = "") -> Any:
        return self.org.api(method, f"{self.repo}{path}", body, f"{doing or method + ' ' + path} of {self.name}")

    def answer(self, path: str) -> Any:
        """A GET's JSON, or None when GitHub has none (404), each real name in it the
        scenario's (INTEGRATIONS_NAMES), as the document says them."""
        return named(self.read(f"{self.repo}{path}"))

    def sha(self, ref: str) -> str:
        return self.call("GET", f"/commits/{quote(ref, safe='')}", doing=f"reading {ref}")["sha"]

    def default_branch(self) -> str:
        return self.call("GET", "", doing="reading")["default_branch"]

    def _secret(self, at: str, secret: str) -> None:
        key = self.call("GET", f"{at}/secrets/public-key", doing="reading the public key")
        self.call("PUT", f"{at}/secrets/{quote(secret, safe='')}",
                  {"encrypted_value": seal(key["key"], DUMMY), "key_id": key["key_id"]}, f"setting the secret {secret}")

    # --- making it so ----------------------------------------------------------------------

    def converge(self) -> None:
        world, settings = self.world, self.world.get("settings", {})
        visibility = settings.get("visibility") or ("public" if needs_public(world) and not settings.get("fork_of")
                                                    else None)
        if visibility:
            self.call("PATCH", "", {"visibility": visibility}, "setting the visibility")
        if "allow_auto_merge" in settings:
            self.call("PATCH", "", {"allow_auto_merge": settings["allow_auto_merge"]}, "setting auto-merge")
        if settings.get("security_and_analysis"):
            self.call("PATCH", "", {"security_and_analysis": {k: {"status": v} for k, v in
                                                              settings["security_and_analysis"].items()}},
                      "setting secret scanning")
        if "vulnerability_alerts" in settings:
            self.call("PUT" if settings["vulnerability_alerts"] else "DELETE", "/vulnerability-alerts", None,
                      "setting vulnerability alerts")
        if "actions" in settings:
            on = settings["actions"]
            where = self.call("GET", "", doing="reading")["id"]
            self.org.api("PUT" if on else "DELETE",
                         f"/orgs/{quote(self.org.org)}/actions/permissions/repositories/{where}", None,
                         f"turning Actions {'on' if on else 'off'} for {self.name}")
        if settings.get("default_branch"):
            branch = settings["default_branch"]
            if self.org.ref(self.name, branch) is None:
                self.call("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": self.sha(self.default_branch())},
                          f"making the branch {branch}")
            self.call("PATCH", "", {"default_branch": branch}, "setting the default branch")
        for variable, value in world.get("variables", {}).items():
            self.call("POST", "/actions/variables", {"name": variable, "value": value}, f"setting the variable {variable}")
        for env, holds in world.get("environments", {}).items():
            at = f"/environments/{quote(env, safe='')}"
            self.call("PUT", at, _environment_body(holds.get("branches")), f"making the environment {env}")
            for pattern in holds.get("branches") if isinstance(holds.get("branches"), list) else []:
                self.call("POST", f"{at}/deployment-branch-policies", {"name": pattern, "type": "branch"},
                          f"letting {env} deploy from {pattern}")
            for variable, value in holds.get("variables", {}).items():
                self.call("POST", f"{at}/variables", {"name": variable, "value": value}, f"setting the variable {variable}")
            for secret in holds.get("secrets", []):
                self._secret(at, secret)
        for secret in world.get("secrets", []):
            self._secret("/actions", secret)
        for ruleset in world.get("rulesets", []):
            self.call("POST", "/rulesets", ruleset, f"making the ruleset {ruleset['name']}")
        self._activity()
        if settings.get("archived"):
            self.call("PATCH", "", {"archived": True}, "archiving")

    def _activity(self) -> None:
        world = self.world
        for pull in world.get("pulls", []):
            head, base = pull["head"], pull["base"]
            if self.org.ref(self.name, head) is None:
                self.call("POST", "/git/refs", {"ref": f"refs/heads/{head}", "sha": self.sha(base)},
                          f"making the branch {head}")
            if pull.get("files"):
                self.org.push(self.name, head, pull["files"])
            number = self.call("POST", "/pulls", {"title": pull.get("title") or head, "head": head, "base": base},
                               f"opening a pull request from {head}")["number"]
            if pull.get("state") == "closed":
                self.call("PATCH", f"/pulls/{number}", {"state": "closed"}, f"closing pull request {number}")
            elif pull.get("state") == "merged":
                self.call("PUT", f"/pulls/{number}/merge", {}, f"merging pull request {number}")
        for tag in world.get("tags", []):
            self.call("POST", "/git/refs", {"ref": f"refs/tags/{tag['name']}", "sha": self.sha(tag["ref"])},
                      f"tagging {tag['name']}")
        for check in world.get("checks", []):
            body = {"name": check["name"], "head_sha": self.sha(check["ref"]), "status": check.get("status", "completed")}
            if body["status"] == "completed":
                body["conclusion"] = check.get("conclusion", "success")
            self.call("POST", "/check-runs", body, f"making the check run {check['name']}")
        for status in world.get("statuses", []):
            self.call("POST", f"/statuses/{self.sha(status['ref'])}",
                      {"state": status["state"], "context": status["context"]}, f"making the status {status['context']}")
        tagged = {tag["name"] for tag in world.get("tags", [])}
        for release in world.get("releases", []):
            # The tag first, then the release on it: GitHub refuses the app a release that
            # makes its own tag in a repository it has just set up (403, though it holds
            # contents write), and takes the same release on a tag already there.
            if release["tag"] not in tagged:
                self.call("POST", "/git/refs", {"ref": f"refs/tags/{release['tag']}",
                                                "sha": self.sha(self.default_branch())}, f"tagging {release['tag']}")
            made = self.call("POST", "/releases", {"tag_name": release["tag"], "name": release["tag"],
                                                   "prerelease": bool(release.get("prerelease", False))},
                             f"releasing {release['tag']}")
            for asset, text in release.get("assets", {}).items():
                self.org.upload(f"{self.repo}/releases/{made['id']}/assets?name={quote(asset, safe='')}",
                                text.encode("utf-8"), f"uploading {asset} to {self.name}")

    # --- reading it back -----------------------------------------------------------------

    def verify(self) -> None:
        """Read the repository back and compare it with what was declared, trying again
        briefly; raises `NotAsDeclared` with every difference left."""
        differences: list[str] = []
        for attempt in range(self.tries):
            differences = self.differences()
            if not differences:
                return
            if attempt < self.tries - 1:
                self.sleep(1)
        raise NotAsDeclared(f"{self.name} is not as the scenario declares it: " + "; ".join(differences))

    def differences(self) -> list[str]:
        world, out = self.world, []
        repo = (self.answer("") or {}) if world.get("files") or world.get("settings") or not self.partial else {}
        branch = repo.get("default_branch")
        for path, text in world.get("files", {}).items():
            found = self.answer(f"/contents/{quote(path)}?ref={quote(branch or '', safe='')}")
            got = base64.b64decode(found["content"]).decode("utf-8") if isinstance(found, dict) and "content" in found \
                else None
            if got != text:
                out.append(f"files.{path} is {got!r}, not {text!r}")
        settings = world.get("settings", {})
        wanted = {**({"visibility": "public"} if needs_public(world) and not self.partial else {}), **settings}
        for key, value in wanted.items():
            if key == "fork_of":
                got = (repo.get("parent") or {}).get("full_name") if repo.get("fork") else None
                if got != value:
                    out.append(f"settings.fork_of is {got!r}, not {value!r}")
            elif key == "renamed_from":
                moved = named(self.read(f"/repos/{quote(self.owner)}/{quote(self.old or '')}")) if self.old else None
                if (moved or {}).get("full_name") != repo.get("full_name"):
                    out.append(f"settings.renamed_from: {value} does not lead to {repo.get('full_name')}")
            elif key == "security_and_analysis":
                for name, status in value.items():
                    got = ((repo.get(key) or {}).get(name) or {}).get("status")
                    if got != status:
                        out.append(f"settings.{key}.{name} is {got!r}, not {status!r}")
            elif key == "vulnerability_alerts":
                got = self.exists(f"{self.repo}/vulnerability-alerts")
                if got != value:
                    out.append(f"settings.vulnerability_alerts is {got!r}, not {value!r}")
            elif key == "actions":
                got = (self.answer("/actions/permissions") or {}).get("enabled", False)
                if got != value:
                    out.append(f"settings.actions is {got!r}, not {value!r}")
            elif repo.get(key) != value:
                out.append(f"settings.{key} is {repo.get(key)!r}, not {value!r}")
        out += self._settings_back("", world.get("variables", {}), world.get("secrets", []))
        for env, holds in world.get("environments", {}).items():
            at = f"/environments/{quote(env, safe='')}"
            if self.answer(at) is None:
                out.append(f"environments.{env} is not there")
                continue
            out += self._settings_back(at, holds.get("variables", {}), holds.get("secrets", []), f"environments.{env}.")
            if "branches" in holds:
                out += self._branches_back(env, at, holds["branches"])
        listed = (self.answer("/rulesets") or []) if world.get("rulesets") else []
        for ruleset in world.get("rulesets", []):
            found = next((r for r in listed if r.get("name") == ruleset["name"]), None)
            full = self.answer(f"/rulesets/{found['id']}") if found else None
            if not full or not subset(ruleset, full):
                out.append(f"rulesets.{ruleset['name']} is {json.dumps(full)}, not {json.dumps(ruleset)}")
        out += self._activity_back(branch)
        return out

    def _branches_back(self, env: str, at: str, branches: Any) -> list[str]:
        """The branches the environment deploys from, read back as declared."""
        policy = (self.answer(at) or {}).get("deployment_branch_policy")
        if branches == "protected":
            got = "protected" if isinstance(policy, dict) and policy.get("protected_branches") else policy
        elif isinstance(policy, dict) and policy.get("custom_branch_policies"):
            listed = self.answer(f"{at}/deployment-branch-policies?per_page=100") or {}
            got = sorted(b.get("name") for b in listed.get("branch_policies", []))
            branches = sorted(branches)
        else:
            got = policy
        return [] if got == branches else [f"environments.{env}.branches is {got!r}, not {branches!r}"]

    def _settings_back(self, at: str, variables: dict, secrets: list, where: str = "") -> list[str]:
        out = []
        base = at or "/actions"
        for variable, value in variables.items():
            found = self.answer(f"{base}/variables/{quote(variable, safe='')}")
            if (found or {}).get("value") != value:
                out.append(f"{where}variables.{variable} is {(found or {}).get('value')!r}, not {value!r}")
        for secret in secrets:
            if self.answer(f"{base}/secrets/{quote(secret, safe='')}") is None:
                out.append(f"{where}secrets.{secret} is not there")
        return out

    def _sha_or_none(self, ref: str) -> str | None:
        found = self.answer(f"/commits/{quote(ref, safe='')}")
        return found.get("sha") if isinstance(found, dict) else None

    def _activity_back(self, branch: str | None) -> list[str]:
        world, out = self.world, []
        for check in world.get("checks", []):
            sha = self._sha_or_none(check["ref"])
            runs = (self.answer(f"/commits/{sha}/check-runs?check_name={quote(check['name'], safe='')}") or {}) \
                .get("check_runs", []) if sha else []
            status = check.get("status", "completed")
            conclusion = check.get("conclusion", "success") if status == "completed" else None
            if not any(r.get("status") == status and r.get("conclusion") == conclusion for r in runs):
                out.append(f"checks.{check['name']} on {check['ref']} is not {status} {conclusion or ''}".rstrip())
        for status in world.get("statuses", []):
            sha = self._sha_or_none(status["ref"])
            found = (self.answer(f"/commits/{sha}/status") or {}).get("statuses", []) if sha else []
            if not any(s.get("context") == status["context"] and s.get("state") == status["state"] for s in found):
                out.append(f"statuses.{status['context']} on {status['ref']} is not {status['state']}")
        pulls = (self.answer("/pulls?state=all&per_page=100") or []) if world.get("pulls") else []
        for pull in world.get("pulls", []):
            found = next((p for p in pulls if (p.get("head") or {}).get("ref") == pull["head"]
                          and (p.get("base") or {}).get("ref") == pull["base"]), None)
            state = pull.get("state", "open")
            got = None if found is None else ("merged" if found.get("merged_at") else found.get("state"))
            if got != state:
                out.append(f"pulls.{pull['head']} is {got}, not {state}")
        for release in world.get("releases", []):
            found = self.answer(f"/releases/tags/{quote(release['tag'], safe='')}")
            if found is None:
                out.append(f"releases.{release['tag']} is not there")
                continue
            if bool(found.get("prerelease")) != bool(release.get("prerelease", False)):
                out.append(f"releases.{release['tag']}.prerelease is {found.get('prerelease')}")
            names = {a.get("name") for a in found.get("assets", [])}
            out += [f"releases.{release['tag']}.assets.{a} is not there" for a in release.get("assets", {})
                    if a not in names]
        for tag in world.get("tags", []):
            found = self.answer(f"/git/ref/tags/{quote(tag['name'], safe='')}")
            want = self._sha_or_none(tag["ref"])
            if not isinstance(found, dict) or (found.get("object") or {}).get("sha") != want:
                out.append(f"tags.{tag['name']} is not on {tag['ref']}")
        return out


def named(value: Any, names: dict[str, str] | None = None) -> Any:
    """`value` with each real name a recording mapped (INTEGRATIONS_NAMES) as the
    scenario's, where it is a whole name: in strings, keys and JSON held in strings."""
    if names is None:
        from ..transports import names_from  # noqa: PLC0415
        names = {k: v for k, v in names_from().items() if not v.startswith("⟦")}
    if not names:
        return value
    if isinstance(value, dict):
        return {named(k, names): named(v, names) for k, v in value.items()}
    if isinstance(value, list):
        return [named(v, names) for v in value]
    if not isinstance(value, str):
        return value
    pattern = re.compile("|".join(rf"(?<![\w.-]){re.escape(k)}(?![\w-])" for k in sorted(names, key=len, reverse=True)))
    return pattern.sub(lambda m: names[m.group(0)], value)


def subset(want: Any, got: Any) -> bool:
    """Whether `got` holds all of `want`: an object's keys, each list item somewhere in the
    other list, anything else equal."""
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and subset(v, got[k]) for k, v in want.items())
    if isinstance(want, list):
        return isinstance(got, list) and all(any(subset(w, g) for g in got) for w in want)
    return want == got


# --- the test org's own secrets and variables -----------------------------------------
#
# `Given the GitHub organisation "o" holds:` takes one JSON document, every key optional:
#
#     {"secrets":   {"NAME": {"visibility": "all|selected", "repositories": ["r"]}},
#      "variables": {"NAME": {"value": "text", "visibility": "all|selected", "repositories": ["r"]}},
#      "absent":    ["NAME"]}
#
# `repositories` goes with "selected" alone, and names repositories the scenario declares
# (`o/r` as `r`). `absent` names what the org does not hold yet and the code under test may
# make, so its name is the scenario's too. A name is upper case (GitHub's own answers are),
# never GITHUB_*. "private" (private repositories alone) is refused: test repositories that
# hold secrets are public on the free plan, so it would be a shape nothing exercises.

ORG_KEYS = ("secrets", "variables", "absent")
ORG_NAME = re.compile(r"[A-Z_][A-Z0-9_]*")


def org_problems(world: Any, declared: Any = None) -> list[str]:
    """What is wrong with a declared organisation's shape; with `declared` (the scenario's
    repositories, by short name), a selected repository it does not declare too."""
    if not isinstance(world, dict):
        return ["an organisation is declared as a JSON object"]
    out = [f"no key {k!r}: an organisation has {', '.join(ORG_KEYS)}" for k in world if k not in ORG_KEYS]
    seen: set[str] = set()

    def name_ok(where: str, name: Any) -> None:
        if not isinstance(name, str) or not ORG_NAME.fullmatch(name) or name.startswith("GITHUB_"):
            out.append(f"{where} {name!r} is no name GitHub takes as it says it: A-Z, 0-9 and _, not GITHUB_")
        elif name in seen:
            out.append(f"{name} is named twice")
        else:
            seen.add(name)

    for kind in ("secrets", "variables"):
        held = world.get(kind, {})
        if not isinstance(held, dict):
            out.append(f"{kind} is an object from each name to its visibility")
            continue
        for name, how in held.items():
            name_ok(kind, name)
            if not isinstance(how, dict) or set(how) - {"visibility", "repositories", *(("value",) if kind == "variables" else ())}:
                out.append(f"{kind}.{name} has visibility, repositories" + (" and value" if kind == "variables" else ""))
                continue
            if kind == "variables" and not isinstance(how.get("value"), str):
                out.append(f"variables.{name}'s value is text")
            visibility = how.get("visibility")
            if visibility == "private":
                out.append(f"{kind}.{name}: \"private\" is refused, as test repositories holding secrets are "
                           "public on the free plan; it waits for a plan with org secrets on private repositories")
            elif visibility not in ("all", "selected"):
                out.append(f"{kind}.{name}'s visibility is \"all\" or \"selected\"")
            repos = how.get("repositories")
            if visibility == "selected":
                if not isinstance(repos, list) or not all(isinstance(r, str) and r for r in repos):
                    out.append(f"{kind}.{name} is selected: its repositories are a list of names")
                elif declared is not None and (missing := [r for r in repos if r not in declared]):
                    out.append(f"{kind}.{name} names {', '.join(missing)}, which the scenario declares no repository as")
            elif repos is not None:
                out.append(f"{kind}.{name}'s repositories go with \"selected\" alone")
    absent = world.get("absent", [])
    if not isinstance(absent, list):
        out.append("absent is a list of names")
    else:
        for name in absent:
            name_ok("absent", name)
    return out


def org_names(world: dict) -> list[str]:
    """Every name a declared organisation says: what it holds and what it does not yet."""
    return [*world.get("secrets", {}), *world.get("variables", {}), *world.get("absent", [])]


class OrgWorld:
    """Converges and reads back the test org's own secrets and variables. `real` is each
    name as the org holds it (the scenario's own replaying); `repo_id(r)` the id of the
    scenario's repository `r`; `read`, a GET's JSON or None by its path (`org`'s when not
    given); `partial` compares only what `world` names (a Then's)."""

    def __init__(self, org: Any, owner: str, world: dict, *, real: Any = None, repo_id: Any = None,
                 read: Any = None, partial: bool = False, sleep: Any = None, tries: int = TRIES):
        self.org, self.owner, self.world, self.partial = org, owner, world, partial
        self.real = real or (lambda name: name)
        self.repo_id = repo_id
        self.read = read or (lambda path: _org_read(org, path))
        self.sleep, self.tries = sleep or (lambda s: org.sleep(s)), tries

    def _at(self, kind: str, name: str) -> str:
        return f"/orgs/{quote(self.owner)}/actions/{kind}/{quote(self.real(name), safe='')}"

    def converge(self) -> None:
        world, org = self.world, self.org
        key = None
        for name, how in world.get("secrets", {}).items():
            if key is None:
                key = org.api("GET", f"/orgs/{quote(self.owner)}/actions/secrets/public-key", doing="reading the org's public key")
            body = {"encrypted_value": seal(key["key"], f"a seeded secret's value ({name})"), "key_id": key["key_id"],
                    **self._seen_by(how)}
            org.api("PUT", self._at("secrets", name), body, f"setting the org's secret {name}")
        for name, how in world.get("variables", {}).items():
            org.api("POST", f"/orgs/{quote(self.owner)}/actions/variables",
                    {"name": self.real(name), "value": how["value"], **self._seen_by(how)}, f"setting the org's variable {name}")

    def _seen_by(self, how: dict) -> dict:
        body = {"visibility": how["visibility"]}
        if how["visibility"] == "selected":
            body["selected_repository_ids"] = [self.repo_id(r) for r in how["repositories"]]
        return body

    def verify(self) -> None:
        differences: list[str] = []
        for attempt in range(self.tries):
            differences = self.differences()
            if not differences:
                return
            if attempt < self.tries - 1:
                self.sleep(1)
        raise NotAsDeclared(f"the organisation {self.owner} is not as the scenario declares it: " + "; ".join(differences))

    def differences(self) -> list[str]:
        out: list[str] = []
        for kind in ("secrets", "variables"):
            for name, how in self.world.get(kind, {}).items():
                found = self.read(self._at(kind, name))
                if found is None:
                    out.append(f"{kind}.{name} is not there")
                    continue
                if kind == "variables" and found.get("value") != how["value"]:
                    out.append(f"variables.{name} is {found.get('value')!r}, not {how['value']!r}")
                if found.get("visibility") != how["visibility"]:
                    out.append(f"{kind}.{name} is visible to {found.get('visibility')!r}, not {how['visibility']!r}")
                elif how["visibility"] == "selected":
                    listed = self.read(f"{self._at(kind, name)}/repositories?per_page=100") or {}
                    got = sorted(r.get("name", "") for r in listed.get("repositories", []))
                    want = sorted(how["repositories"])
                    if got != want:
                        out.append(f"{kind}.{name} is visible to {got}, not {want}")
        for name in self.world.get("absent", []):
            for kind in ("secrets", "variables"):
                if self.read(self._at(kind, name)) is not None:
                    out.append(f"{kind}.{name} is there, but the scenario says the org does not hold it")
        return out


def _org_read(org: Any, path: str) -> Any:
    response = org.get(path)
    return named(response.json()) if response.ok and response.body else None
