"""Public repositories through git, with no sign-in and nothing checked out: which
commits are on a branch or a tag, and what files a commit has. The calls are
local.tools' git operations.

    from integrations.clients.public_git import PublicGit

    git = PublicGit(caller, empty_folder)
    repository = git.open("https://github.com/npm/node-semver")
    repository.address                          # where it was asked for, or where the host sent git on to
    repository.refs                             # {"refs/tags/v7.8.6": commit, ...}
    repository.on(commit)                       # the branches and tags whose history has it
    repository.files(commit)                    # {"package.json": blob id, ...}
    repository.read(commit, "package.json")     # one file's bytes

An address may come from a stranger. So only a plain https one of a repository on
github.com, gitlab.com or codeberg.org is taken, and the one it redirects to is held to
the same. A host may also answer at a repository's old address without a word of the new one.

git works in the given folder alone, which is also its home. It gets none of this machine's
configuration, credentials (`~/.netrc` too), prompts or hooks, and of the caller's `GIT_*`
variables only the ones that name the certificates it trusts: in a git hook the others say
which repository to work on. It speaks only https, and never fetches a submodule or writes
a file of the repository.

`on` is what makes a commit the project's own: GitHub also answers for a fork's commits,
and a pull request's, at the original's address. `Refused` is git's no: not there, or not
public. `Unavailable`: no answer in time.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..calls import Caller, ProgramResult, Refused

PLUGIN = "local.tools"
HOSTS = ("github.com", "gitlab.com", "codeberg.org")
_ADDRESS = re.compile(r"https://(?:%s)(?:/(?!\.\.?(?:/|$))[A-Za-z0-9_.-]+){2,}" % "|".join(map(re.escape, HOSTS)))
_COMMIT = re.compile(r"[0-9a-f]{40}")
_MOVED = re.compile(r"^warning: redirecting to (\S+)$", re.M)
KEPT = ("GIT_SSL_CAINFO", "GIT_SSL_CAPATH")
ENV: dict[str, str | None] = {
       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_COUNT": "0", "GIT_TERMINAL_PROMPT": "0",
       "GIT_ASKPASS": "", "XDG_CONFIG_HOME": None, "SSH_ASKPASS": "", "GIT_ALLOW_PROTOCOL": "https", "GIT_NO_LAZY_FETCH": "1", "LC_ALL": "C"}


def address(said: str) -> str:
    """A repository's address as this client takes it, from the ways a package writes
    it: `git+https://….git`, `git://`, `git@github.com:a/b`, `github:a/b`, `a/b`, or a page
    of it. Raises ValueError for one that is none of those, or elsewhere."""
    text = said.strip().removeprefix("git+").partition("#")[0].partition("?")[0]
    text = re.sub(r"^(?:ssh://)?git@([\w.-]+)[:/]", r"https://\1/", text)
    text = re.sub(r"^(?:git|http|ssh)://", "https://", text)
    text = re.sub(r"^(?:github:)?([\w.-]+/[\w.-]+)$", r"https://github.com/\1", text)
    text = re.sub(r"^gitlab:", "https://gitlab.com/", text)
    text = re.sub(r"^https://www\.", "https://", text)
    host = text.removeprefix("https://").partition("/")[0].lower()
    path = text.removeprefix("https://").partition("/")[2].partition("/-/")[0].strip("/")
    if host != "gitlab.com":  # only GitLab has groups within groups
        path = "/".join(path.split("/")[:2])
    found = f"https://{host}/{path.removesuffix('.git')}"
    if not _ADDRESS.fullmatch(found):
        raise ValueError(f"{said!r} is no public repository on {', '.join(HOSTS)}")
    return found


class PublicGit:
    """Git in a folder of its own, which must be empty and is the caller's to delete."""

    def __init__(self, caller: Caller, folder: Path):
        self.caller, self.folder = caller, folder.resolve()

    def open(self, where: str) -> Repository:
        if not _ADDRESS.fullmatch(where):
            raise ValueError(f"{where!r} is not a repository's address as `address` gives it")
        return Repository(self, where)

    def run(self, operation: str, folder: Path, *args: str) -> ProgramResult:
        """One run of git; its refusal raises `Refused`."""
        argv = ["git", f"--git-dir={folder}", "-c", "credential.helper=", "-c", f"core.hooksPath={os.devnull}",
                "-c", "protocol.version=2", "-c", "gc.auto=0", "-c", "fetch.recurseSubmodules=false", *args]
        result = self.caller.run(PLUGIN, operation, argv, env={
            **{name: None for name in os.environ if name.startswith("GIT_") and name not in KEPT}, **ENV, "HOME": str(self.folder)})
        if not result.ok:
            said = result.error_text().strip().splitlines()
            raise Refused(PLUGIN, operation, said[-1] if said else f"git exited {result.exit}")
        return result

    def bare(self, name: str) -> Path:
        path = self.folder / name
        if not path.exists():
            path.mkdir(parents=True)
            self.run("git-local", path, "init", "--quiet", "--bare", "--template=")
        return path


class Repository:
    def __init__(self, git: PublicGit, where: str):
        self.git = git
        # Two stores: one has every commit and no file, the other a few commits' files and no history.
        name = re.sub(r"[^A-Za-z0-9]+", "-", where)
        self._history, self._trees = git.bare(f"{name}/history"), git.bare(f"{name}/trees")
        answer = git.run("git-ls-remote", self._history, "ls-remote", "--symref", where, "HEAD", "refs/heads/*", "refs/tags/*")
        moved = _MOVED.search(answer.error_text())
        self.address = address(moved[1]) if moved else where
        self.default: str | None = None  # the default branch's ref
        self.refs: dict[str, str] = {}  # each branch and tag, and the commit it is at
        for line in answer.text().splitlines():
            at, _, ref = line.partition("\t")
            if at.startswith("ref: ") and ref == "HEAD":
                self.default = at.removeprefix("ref: ")
            elif ref.startswith("refs/"):  # a tag with a message comes twice, its commit last
                self.refs[ref.removesuffix("^{}")] = at
        self._fetched = False

    def on(self, commit: str) -> list[str]:
        """The branches and tags that are at a commit, or have it in their history; none for one that isn't the project's."""
        _commit(commit)
        at = [ref for ref, one in self.refs.items() if one == commit]
        if at and (self.default in at or any(ref.startswith("refs/tags/") for ref in at)):
            return at
        if not self._fetched:
            self.git.run("git-fetch", self._history, "fetch", "--quiet", "--no-tags", "--filter=tree:0", self.address,
                         "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*")
            self._fetched = True
        try:
            found = self.git.run("git-local", self._history, "for-each-ref", f"--contains={commit}", "--format=%(refname)")
        except Refused:  # it has no such commit
            return at
        return found.text().split()

    def files(self, commit: str) -> dict[str, str]:
        """Each file of a commit and its blob id. Links and submodules are left out."""
        self._have(commit)
        listed = self.git.run("git-local", self._trees, "ls-tree", "-r", "-z", commit).stdout.decode("utf-8", "surrogateescape")
        found = {}
        for one in listed.split("\0"):
            said, _, path = one.partition("\t")
            if said.startswith("100"):
                found[path] = said.split(" ")[2]
        return found

    def read(self, commit: str, path: str) -> bytes | None:
        """One file's bytes at a commit, or None when it has no such file."""
        blob = self.files(commit).get(path)
        if blob is None:
            return None
        self.git.run("git-fetch", self._trees, "fetch", "--quiet", "--no-tags", self.address, blob)
        return self.git.run("git-local", self._trees, "cat-file", "blob", blob).stdout

    def _have(self, commit: str) -> None:
        self.git.run("git-fetch", self._trees, "fetch", "--quiet", "--no-tags", "--depth=1", "--filter=blob:none",
                     self.address, _commit(commit))


def _commit(said: str) -> str:
    if not _COMMIT.fullmatch(said):
        raise ValueError(f"{said!r} is no commit's id")
    return said


def blob_id(data: bytes) -> str:
    """The id git gives a file with these bytes, as `files` lists it."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()  # git's own choice of hash


@dataclass
class FakeRepository:
    """A repository for a program's tests: each commit's files, and the refs that have it."""

    commits: dict[str, dict[str, bytes]]
    held_by: dict[str, list[str]] = field(default_factory=dict)  # a commit: the refs whose history has it
    refs: dict[str, str] = field(default_factory=dict)
    default: str | None = "refs/heads/main"
    address: str = ""  # where it moved to; else where it was asked for

    def on(self, commit: str) -> list[str]:
        return [ref for ref, at in self.refs.items() if at == _commit(commit)] or self.held_by.get(commit, [])

    def files(self, commit: str) -> dict[str, str]:
        if _commit(commit) not in self.commits:
            raise Refused(PLUGIN, "git-fetch", f"fatal: remote error: upload-pack: not our ref {commit}")
        return {path: blob_id(data) for path, data in self.commits[commit].items()}

    def read(self, commit: str, path: str) -> bytes | None:
        return self.commits[commit].get(path) if self.files(commit) else None


@dataclass
class FakePublicGit:
    """A stand-in for a program's tests: the repositories there are, by address."""

    repositories: dict[str, FakeRepository] = field(default_factory=dict)

    def open(self, where: str) -> FakeRepository:
        if not _ADDRESS.fullmatch(where):
            raise ValueError(f"{where!r} is not a repository's address as `address` gives it")
        if where not in self.repositories:
            raise Refused(PLUGIN, "git-ls-remote", f"fatal: could not read Username for {where!r}: terminal prompts disabled")
        found = self.repositories[where]
        return replace(found, address=found.address or where)
