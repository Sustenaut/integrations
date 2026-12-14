"""GitHub's steps for a suite whose code calls GitHub through integrations: what a
scenario's repositories hold, made in the GitHub test org when recording and read
from the cassette when replaying. pubtest's harness (`pubtest record`) chooses the
mode and the cassette; these steps only say what the world holds.

- `Given the GitHub repository "o/r" holds:` + docstring (a JSON object from each
  file's path to its text). Replaying, it registers the repository under its own
  name: the code under test calls `o/r`, as the cassette does. Recording
  (INTEGRATIONS_MODE=record), it makes the private repository
  `rec-<consumer>-<run>-<process>-<n>` in the test org holding exactly those
  files, in one commit on its default branch (an empty object: an empty
  repository), and the code under test calls that:
  `repositories(ctx)["o/r"].recorded`. That commit is labelled "start" (a later
  repository's, "start-<name>").
- `Given someone else pushes to "BRANCH" of "o/r":` + docstring (each file's path
  to its new text, or null to delete it), or `... of "o/r" as commit "L":` to label
  the commit. Recording, it makes a real commit on BRANCH (made from the default
  branch when there is none), so the code under test meets the race for real;
  replaying, it does nothing, as the cassette holds what the code met.

Commit labels. A labelled commit's real sha goes in INTEGRATIONS_NAMES as
`⟦integrations:commit:L⟧`, so the Recorder writes the label, not an ordinary
`⟦integrations:sha:N⟧`, and a replay hands the code under test the label itself
for it. `commit(ctx, "o/r", "L")` is that commit: its real sha recording, the
placeholder replaying, so a scenario's expectations of it hold in both. A
scenario's labels are its own, one commit each; an unknown one raises, naming the
repository's labels. A short sha is not a label's, and stays as it was.

What the steps themselves call when recording (making, pushing to and deleting the
test org's repositories, the recorder app's token) goes through a Caller of their
own, straight to GitHub (`network`), and is never in the cassette: a replay makes
none of it, and the code under test sees exactly the answers it was given when it
was recorded, the race among them.

Recording, the repositories' real names reach the Recorder through
INTEGRATIONS_NAMES (`integrations.transports`), which every program the scenario
runs inherits: `SustenautTest/rec-pubpr-1a2b-3c4d5e-1` is written `o/r`, the repository
`r` and the org `o`, so the cassette and its replay only ever see the scenario's
names. A scenario's repositories are all in the one org, so they share one owner.
When the scenario ends, passed or failed, its repositories are deleted and
INTEGRATIONS_NAMES is as it was; a run cut short leaves them to the janitor
(`integrations test-org sweep`, the test-org workflow), which deletes `rec-*`
older than a day.

`token(ctx)` is the token the code under test calls GitHub with: recording, the
recorder app's installation token; replaying, a stand-in (a request's
Authorization is never recorded, nor matched).

The org is INTEGRATIONS_TEST_ORG, else SustenautTest; the recorder app's
credentials are GITHUB_TEST_RECORDER_CLIENT_ID, GITHUB_TEST_RECORDER_APP_KEY and
GITHUB_TEST_RECORDER_INSTALLATION_ID (or GITHUB_TEST_RECORDER_TOKEN), which
./with-secrets exports from Bitwarden; the client id (Iv, then letters, digits and .)
is the JWT's issuer. Recording without them stops at the first step, naming them, as
does a client id that is not one. The consumer is the repository under test's name (its origin's,
else its directory's), the run is PUBTEST_RUN, the process six hex digits of its
own (so parallel workers never pick the same name), and n counts the process's
repositories; a name taken all the same takes the next number. Nothing else in the
test org may be named `rec-*`: the janitor deletes those older than a day.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pytest_bdd import given, parsers, then

from ..calls import Caller, IntegrationError, Network, Programs, Transport
from ..clients.github_test_org import ORG_PREFIX, GitHubTestOrg, NameTaken, org_name, token_from_env
from ..transports import LABEL, MARKER, MODE, NAMES, SEEDED, label, names_from

# The transport the steps' own calls go through when recording: the network, unless a
# suite's tests of recording put a stand-in here.
network: Transport | None = None
# A token's stand-in in replay: a request's Authorization is neither recorded nor matched.
REPLAY_TOKEN = "ghs_" + "0" * 36
# This process's part of a repository's name, so parallel workers' and separate runs'
# processes never pick the same one; the number counts within it.
_PROCESS = uuid.uuid4().hex[:6]
_numbers = itertools.count(1)
START = "start"


@dataclass
class Repository:
    """A repository a scenario named (`name`), as the code under test calls it
    (`recorded`: the same name replaying, the test org's recording), its files, and,
    recording, its default branch and the commit its files are in."""

    name: str
    recorded: str
    files: dict[str, str] = field(default_factory=dict)
    branch: str | None = None
    head: str | None = None
    pushes: list[dict] = field(default_factory=list)
    # Each labelled commit: its real sha recording, its placeholder replaying.
    commits: dict[str, str] = field(default_factory=dict)
    # Recording, the name it was made under before it was renamed.
    old: str | None = None


def recording_mode() -> bool:
    return os.environ.get(MODE) == "record"


def repositories(ctx) -> dict[str, Repository]:
    """The scenario's GitHub repositories, by the name its steps give them."""
    if getattr(ctx, "github_repositories", None) is None:
        ctx.github_repositories = {}
    return ctx.github_repositories


def _owner_and_name(name: str) -> tuple[str, str]:
    owner, slash, repo = name.partition("/")
    if not slash or not owner or not repo or "/" in repo:
        raise ValueError(f'"{name}" is no repository: a scenario names one "owner/name", such as "o/r"')
    return owner, repo


def _slug(text: str, limit: int) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit].strip("-") or "x"


def consumer_name(root: Path) -> str:
    """The repository under test's name: its origin's, else its checkout's directory's."""
    def git(*args: str) -> str:
        try:
            done = Caller("integrations", "testing", transport=Programs()).run(
                "local.tools", "git-local", ["git", "-C", str(root), *args])
        except IntegrationError:
            return ""
        return done.text().strip() if done.ok else ""

    origin = git("remote", "get-url", "origin")
    if origin:
        return re.sub(r"\.git$", "", origin.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1])
    top = git("rev-parse", "--show-toplevel")
    return Path(top).name if top else root.name


class Recording:
    """One scenario's repositories in the test org: made as its steps say, their names
    in INTEGRATIONS_NAMES, deleted by `close()`."""

    def __init__(self, org: GitHubTestOrg, consumer: str, run: str):
        self.org, self.consumer, self.run = org, _slug(consumer, 40), _slug(run, 16)
        self.made: list[str] = []
        self.names: dict[str, str] = {}
        self.owner: str | None = None
        self.seeded: list[str] = []
        # The scenario's own org secrets and variables are named this, then their own name.
        self.org_prefix: str | None = None
        self._before = {n: os.environ.get(n) for n in (NAMES, SEEDED)}

    def _name(self) -> str:
        return f"rec-{self.consumer}-{self.run}-{_PROCESS}-{next(_numbers)}"

    def label(self, sha: str, name: str) -> None:
        """A labelled commit's real sha is written as its label, `⟦integrations:commit:L⟧`."""
        self.names[sha] = label("commit", name)
        os.environ[NAMES] = json.dumps({**names_from(), **self.names})

    def _made(self, make: Any) -> tuple[str, tuple[str, str | None]]:
        """A new name in the org, and what `make(name)` made under it."""
        for _ in range(100):
            name = self._name()
            try:
                self.made.append(name)  # deleted when the scenario ends, however far this gets
                return name, make(name)
            except NameTaken:
                self.made.remove(name)  # another process's: the next number
        raise RuntimeError(f"the test org has every name rec-{self.consumer}-{self.run}-{_PROCESS}-N tried")

    def create(self, logical: str, files: dict[str, str], *, fork_of: str | None = None,
               renamed_from: str | None = None) -> Repository:
        """The repository `logical` made in the org holding `files`: a fork of the public
        `fork_of` with them on top, or made under the name `renamed_from` names and then
        renamed, that old name mapped too."""
        owner, repo = _owner_and_name(logical)
        if self.owner is not None and owner != self.owner:
            raise ValueError(f'a scenario\'s repositories are all in the test org, so they share one owner: '
                             f'"{logical}" is not "{self.owner}/…"')
        old = None
        if fork_of:
            name, (branch, head) = self._made(lambda n: self.org.fork(fork_of, n, files))
        elif renamed_from:
            old_owner, old_repo = _owner_and_name(renamed_from)
            if old_owner != owner:
                raise ValueError(f'"{renamed_from}" was renamed to "{logical}", so they share one owner')
            old, (branch, head) = self._made(lambda n: self.org.create(n, files))
            name, _ = self._made(lambda n: (self.org.rename(old, n), None))
            self.names.update({f"{self.org.org}/{old}": renamed_from, old: old_repo})
        else:
            name, (branch, head) = self._made(lambda n: self.org.create(n, files))
        self.owner = owner
        real = f"{self.org.org}/{name}"
        self.names.update({real: logical, name: repo, self.org.org: owner})
        os.environ[NAMES] = json.dumps({**names_from(), **self.names})
        return Repository(logical, real, dict(files), branch, head, old=f"{self.org.org}/{old}" if old else None)

    def seeds(self, names: Any) -> None:
        """The variables and secrets a declared repository makes, for the Recorder's
        narrowing (INTEGRATIONS_SEEDED)."""
        if names:
            self.seeded += [n for n in names if n not in self.seeded]
            os.environ[SEEDED] = json.dumps(self.seeded)

    def push(self, repository: Repository, branch: str, files: dict[str, str | None]) -> str:
        return self.org.push(repository.recorded.split("/", 1)[1], branch, files)

    def own_org(self, owner: str) -> None:
        """The test org is written `owner`, as the scenario's repositories' is."""
        if self.owner is not None and owner != self.owner:
            raise ValueError(f'a scenario\'s repositories and organisation are all the test org, so one owner: '
                             f'"{owner}" is not "{self.owner}"')
        self.owner = owner
        self.names[self.org.org] = owner
        os.environ[NAMES] = json.dumps({**names_from(), **self.names})

    def org_real(self, name: str) -> str:
        """The org secret or variable the scenario calls `name`, as the test org holds it:
        REC_<8 upper-case hex>_<name>, upper case as GitHub keeps every one, so its own
        answers name it exactly so; mapped back in INTEGRATIONS_NAMES."""
        if self.org_prefix is None:
            self.org_prefix = f"{ORG_PREFIX}{uuid.uuid4().hex[:8].upper()}_"
        real = f"{self.org_prefix}{name}"
        if self.names.get(real) != name:
            self.names[real] = name
            os.environ[NAMES] = json.dumps({**names_from(), **self.names})
        return real

    def close(self) -> None:
        """Delete what the scenario made, and put INTEGRATIONS_NAMES back. The deletes
        go to the network in live mode: by now the harness may have put the scenario's
        INTEGRATIONS_CASSETTE back, and a delete is not part of any recording."""
        errors: list[str] = []
        mode = os.environ.get(MODE)
        os.environ[MODE] = "live"
        try:
            if self.org_prefix is not None:
                try:
                    self.org.delete_org_prefixed(self.org_prefix)
                except Exception as e:  # noqa: BLE001 - the repositories are still tried; the janitor takes what is left
                    errors.append(f"{self.org.org}'s {self.org_prefix}*: {e}")
                self.org_prefix = None
            for name in reversed(self.made):
                try:
                    self.org.delete(name)
                except Exception as e:  # noqa: BLE001 - every repository is tried; the janitor takes what is left
                    errors.append(f"{self.org.org}/{name}: {e}")
        finally:
            if mode is None:
                os.environ.pop(MODE, None)
            else:
                os.environ[MODE] = mode
        self.made.clear()
        for variable, was in self._before.items():
            if was is None:
                os.environ.pop(variable, None)
            else:
                os.environ[variable] = was
        if errors:
            raise RuntimeError("the test org's repositories were not all deleted (the janitor will): "
                               + "; ".join(errors))


def recording(ctx, request) -> Recording:
    """The scenario's recording in the test org, made at its first step that needs it
    and closed when the scenario ends, passed or failed."""
    found = getattr(ctx, "github_recording", None)
    if found is not None:
        return found
    consumer = consumer_name(Path(str(request.config.rootpath)))
    caller = Caller(consumer, "pubtest record", transport=network if network is not None else Network())
    org = GitHubTestOrg(caller, token_from_env(caller), org_name())
    found = Recording(org, consumer, os.environ.get(MARKER) or "run")
    ctx.github_recording = found
    request.addfinalizer(found.close)
    return found


def token(ctx) -> str:
    """The token the code under test calls GitHub with: the recorder app's when
    recording, a stand-in replaying."""
    if not recording_mode():
        return REPLAY_TOKEN
    found = getattr(ctx, "github_recording", None)
    if found is None:
        raise LookupError("recording, the token is the recorder app's: a step says what a GitHub repository "
                          "holds first")
    return found.org.token()


def _files(name: str, files: Any, *, deleting: bool) -> dict:
    allowed = (str, type(None)) if deleting else (str,)
    if not isinstance(files, dict) or not all(isinstance(v, allowed) for v in files.values()):
        what = "its text, or null to delete it" if deleting else "its text"
        raise ValueError(f"{name}'s files are a JSON object from each file's path to {what}")
    return files


def _labels(ctx) -> dict[str, str]:
    """The scenario's commit labels, each to the repository it is in: one map for the
    scenario, as its placeholders are."""
    if getattr(ctx, "github_labels", None) is None:
        ctx.github_labels = {}
    return ctx.github_labels


def _claim(ctx, name: str, wanted: str) -> str:
    if not re.fullmatch(LABEL, wanted):
        raise ValueError(f'"{wanted}" is no commit label: a letter, then letters, digits, _ and -')
    if wanted in _labels(ctx):
        raise ValueError(f'the commit label "{wanted}" is taken already, by {_labels(ctx)[wanted]}: '
                         "a scenario's labels are its own, one commit each")
    _labels(ctx)[wanted] = name
    return wanted


def start_label(ctx, name: str) -> str:
    """The label of the commit a repository's files are in: "start" for the first
    repository a scenario fills, "start-<name>" for each later one."""
    if START not in _labels(ctx):
        return START
    return f"{START}-{re.sub(r'[^A-Za-z0-9_-]+', '-', _owner_and_name(name)[1])}"


def _labelled(ctx, request, repository: Repository, wanted: str, sha: str | None) -> None:
    name = _claim(ctx, repository.name, wanted)
    if recording_mode():
        recording(ctx, request).label(sha, name)
        repository.commits[name] = sha
    else:
        repository.commits[name] = label("commit", name)


def hold(ctx, name: str, files: dict[str, str], request: Any = None, **made: Any) -> Repository:
    """Registers the repository `name` holding `files`: replaying, under its own name;
    recording, made in the test org (which needs pytest's `request`). The commit its
    files are in is labelled (`start_label()`)."""
    _owner_and_name(name)
    files = _files(name, files, deleting=False)
    if recording_mode():
        if request is None:
            raise ValueError("recording a GitHub repository needs the scenario's pytest request")
        repository = recording(ctx, request).create(name, files, **made)
    else:
        repository = Repository(name, name, dict(files))
    if files:
        _labelled(ctx, request, repository, start_label(ctx, name), repository.head)
    repositories(ctx)[name] = repository
    return repository


def push(ctx, name: str, branch: str, files: dict[str, str | None], request: Any = None,
         as_commit: str | None = None) -> Repository:
    """Someone else's commit on `branch` of `name`, labelled `as_commit` if given: made
    for real when recording, nothing more than noted when replaying."""
    repository = repositories(ctx).get(name)
    if repository is None:
        raise LookupError(f'no GitHub repository "{name}": a step says what it holds first')
    files = _files(name, files, deleting=True)
    if as_commit is not None and (not re.fullmatch(LABEL, as_commit) or as_commit in _labels(ctx)):
        _claim(ctx, name, as_commit)  # says why it can't be
    pushed: dict[str, Any] = {"branch": branch, "files": dict(files)}
    if as_commit is not None:
        pushed["label"] = as_commit
    sha = None
    if recording_mode():
        sha = pushed["commit"] = recording(ctx, request).push(repository, branch, files)
    if as_commit is not None:
        _labelled(ctx, request, repository, as_commit, sha)
    repository.pushes.append(pushed)
    return repository


def commit(ctx, name: str, wanted: str) -> str:
    """The commit of `name` a step labelled `wanted`: its real sha recording, its
    placeholder `⟦integrations:commit:L⟧` replaying, which is what the cassette hands
    the code under test for it, so a scenario's expectations are the same in both."""
    repository = repositories(ctx).get(name)
    if repository is None:
        raise LookupError(f'no GitHub repository "{name}": a step says what it holds first')
    if wanted not in repository.commits:
        known = ", ".join(sorted(repository.commits)) or "none"
        raise LookupError(f'{name} has no commit labelled "{wanted}": its labels are {known}')
    return repository.commits[wanted]


def declare(ctx, name: str, world: Any, request: Any = None) -> Repository:
    """The repository `name` as `world` declares it (clients.github_world): replaying,
    registered under its own name, its files' commit labelled; recording, made in the test
    org, converged, and read back, which fails the step on any difference."""
    from ..clients.github_world import World, made_names, problems  # noqa: PLC0415
    if bad := problems(world):
        raise ValueError(f'the GitHub repository "{name}" is declared wrongly: ' + "; ".join(bad))
    settings = world.get("settings", {})
    repository = hold(ctx, name, world.get("files", {}), request, fork_of=settings.get("fork_of"),
                      renamed_from=settings.get("renamed_from"))
    if recording_mode():
        found = recording(ctx, request)
        found.seeds(made_names(world))
        made = World(found.org, repository.recorded.split("/", 1)[1], world,
                     old=repository.old.split("/", 1)[1] if repository.old else None)
        made.converge()
        made.verify()
    return repository


def now(ctx, name: str, world: Any) -> None:
    """The repository `name` read back against `world`, a part of the document `is:` takes:
    only the fields it names. Its GETs go through the scenario's transport, as the code
    under test's do, so they are recorded, and replayed; they are github.repo-ops'
    test-assert operation, which counts of the code's calls leave out. Recording, a read
    that differs is tried again a second later, up to five times, each try recorded, so the
    replay meets the same tries."""
    from ..calls import Caller, Request  # noqa: PLC0415
    from ..clients.github_world import World, problems  # noqa: PLC0415
    if bad := problems(world):
        raise ValueError(f'the GitHub repository "{name}" is described wrongly: ' + "; ".join(bad))
    repository = repositories(ctx).get(name)
    if repository is None:
        raise LookupError(f'no GitHub repository "{name}": a step says what it holds first')
    caller = Caller("integrations", "testing")
    auth = {"Authorization": f"Bearer {token(ctx)}", "Accept": "application/vnd.github+json"}

    def get(path: str) -> Any:
        return caller.call("github.repo-ops", "test-assert", Request("GET", f"https://api.github.com{path}", auth))

    def read(path: str) -> Any:
        answer = get(path)
        return answer.json() if answer.ok and answer.body else None

    old = repository.old if recording_mode() else world.get("settings", {}).get("renamed_from")
    owner, _, real = (repository.recorded if recording_mode() else repository.name).partition("/")
    World(None, real, world, owner=owner, read=read, exists=lambda path: get(path).ok, partial=True, old=old.split("/", 1)[1] if old else None,
          sleep=caller.sleep, tries=5).verify()


def _declared(ctx, owner: str) -> list[str]:
    """The scenario's repositories in `owner`, by their short name."""
    return [n.split("/", 1)[1] for n in repositories(ctx) if n.split("/", 1)[0] == owner]


def _organisation(ctx, owner: str) -> dict:
    if getattr(ctx, "github_organisations", None) is None:
        ctx.github_organisations = {}
    return ctx.github_organisations.setdefault(owner, {})


def declare_org(ctx, owner: str, world: Any, request: Any = None) -> None:
    """The test org's own secrets and variables as `world` declares them
    (clients.github_world, OrgWorld): replaying, only checked; recording, each made under
    the scenario's own REC_<hex>_ prefix, converged and read back, and deleted when the
    scenario ends. A repository it names is one the scenario declared before it."""
    from ..clients.github_world import OrgWorld, org_names, org_problems  # noqa: PLC0415
    if "/" in owner or not owner:
        raise ValueError(f'"{owner}" is no organisation: a scenario names one by itself, such as "o"')
    if bad := org_problems(world, _declared(ctx, owner)):
        raise ValueError(f'the GitHub organisation "{owner}" is declared wrongly: ' + "; ".join(bad))
    _organisation(ctx, owner).update(world)
    if not recording_mode():
        return
    if request is None:
        raise ValueError("recording a GitHub organisation needs the scenario's pytest request")
    found = recording(ctx, request)
    found.own_org(owner)
    real = {name: found.org_real(name) for name in org_names(world)}
    found.seeds(list(real.values()))

    def repo_id(short: str) -> int:
        recorded = repositories(ctx)[f"{owner}/{short}"].recorded
        return int(found.org.api("GET", f"/repos/{recorded}", doing=f"reading {owner}/{short}'s id")["id"])

    made = OrgWorld(found.org, found.org.org, world, real=real.__getitem__, repo_id=repo_id)
    made.converge()
    made.verify()


def org_now(ctx, owner: str, world: Any) -> None:
    """The test org's own secrets and variables read back against `world`, through the
    scenario's transport (github.repo-ops' test-assert), as now() reads a repository."""
    from ..calls import Caller, Request  # noqa: PLC0415
    from ..clients.github_world import OrgWorld, named, org_problems  # noqa: PLC0415
    if bad := org_problems(world, _declared(ctx, owner)):
        raise ValueError(f'the GitHub organisation "{owner}" is described wrongly: ' + "; ".join(bad))
    caller = Caller("integrations", "testing")
    auth = {"Authorization": f"Bearer {token(ctx)}", "Accept": "application/vnd.github+json"}

    def read(path: str) -> Any:
        answer = caller.call("github.repo-ops", "test-assert", Request("GET", f"https://api.github.com{path}", auth))
        return named(answer.json()) if answer.ok and answer.body else None

    if recording_mode():
        found = getattr(ctx, "github_recording", None)
        if found is None:
            raise LookupError(f'recording, a step says what the GitHub organisation "{owner}" or a repository '
                              "of it holds first")
        found.own_org(owner)
        real, org = found.org_real, found.org.org
    else:
        real, org = (lambda name: name), owner
    OrgWorld(None, org, world, real=real, read=read, sleep=caller.sleep, tries=5).verify()


@then(parsers.parse('the GitHub organisation "{owner}" holds now:'))
def organisation_holds_now(ctx, owner, docstring):
    org_now(ctx, owner, json.loads(docstring))


@given(parsers.parse('the GitHub organisation "{owner}" holds:'))
def organisation_holds(ctx, request, owner, docstring):
    declare_org(ctx, owner, json.loads(docstring), request)


@then(parsers.parse('the GitHub repository "{name}" is now:'))
def repository_is_now(ctx, name, docstring):
    now(ctx, name, json.loads(docstring))


@given(parsers.parse('the GitHub repository "{name}" is:'))
def repository_is(ctx, request, name, docstring):
    declare(ctx, name, json.loads(docstring), request)


@given(parsers.parse('the GitHub repository "{name}" holds:'))
def repository_holds(ctx, request, name, docstring):
    hold(ctx, name, json.loads(docstring), request)


@given(parsers.re(r'someone else pushes to "(?P<branch>[^"]+)" of "(?P<name>[^"]+)":'))
def someone_else_pushes(ctx, request, branch, name, docstring):
    push(ctx, name, branch, json.loads(docstring), request)


@given(parsers.re(r'someone else pushes to "(?P<branch>[^"]+)" of "(?P<name>[^"]+)" as commit "(?P<as_commit>[^"]+)":'))
def someone_else_pushes_labelled(ctx, request, branch, name, as_commit, docstring):
    push(ctx, name, branch, json.loads(docstring), request, as_commit)
