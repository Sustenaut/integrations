"""Steps for integrations.clients.public_git: real git, on repositories made here. The
transport hands git the folder in place of the https address it was given, and lets it
read files; all else of each run is as the client made it, and is kept."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import replace

import pytest
from integrations.calls import Caller, Programs, Refused
from integrations.clients.public_git import FakePublicGit, FakeRepository, PublicGit, address, blob_id
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("public_git.feature")

WHERE = "https://github.com/left/pad"
ENV = {**{name: value for name, value in os.environ.items() if not name.startswith("GIT_")}, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com",
       "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com"}


class Here(Programs):
    """git, with each https address read from its folder."""

    def __init__(self, folder):
        self.folder, self.runs, self.moved = folder, [], ""

    def run(self, request, timeout):
        self.runs.append(request)
        argv = [f"file://{self.folder}/{one.removeprefix('https://')}" if one.startswith("https://") else one for one in request.argv]
        result = super().run(replace(request, argv=tuple(argv), env={**request.env, "GIT_ALLOW_PROTOCOL": "file"}), timeout)
        if self.moved and "ls-remote" in argv:
            result = replace(result, stderr=f"warning: redirecting to {self.moved}\n".encode() + result.stderr)
        return result


@pytest.fixture
def git(ctx, tmp_path):
    ctx.here = Here(tmp_path / "served")
    ctx.commits = {"missing": "1" * 40}
    return PublicGit(Caller("a-repo", transport=ctx.here), tmp_path / "work")


def _git(where, *args, **kwargs):
    return subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True, text=True, env=ENV, **kwargs).stdout.strip()


def _serve(ctx):
    where = ctx.here.folder / WHERE.removeprefix("https://")
    where.mkdir(parents=True)
    _git(where, "init", "-q", "--bare", "-b", "main", ".")
    _git(where, "config", "uploadpack.allowAnySHA1InWant", "true")  # as GitHub has it
    _git(where, "config", "uploadpack.allowFilter", "true")
    return where


@given(parsers.parse('the repository "{url}" with the history:'))
def history(ctx, git, url, datatable, tmp_path):
    where, files = _serve(ctx), {}
    for name, parent, file, text, ref in datatable[1:]:
        files[name] = {**files.get(parent, {}), file: _git(where, "hash-object", "-w", "--stdin", input=text)}
        index = {"GIT_INDEX_FILE": str(tmp_path / f"index-{name}")}
        for path, blob in files[name].items():
            subprocess.run(["git", "-C", str(where), "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}"], check=True, env={**ENV, **index})
        tree = subprocess.run(["git", "-C", str(where), "write-tree"], check=True, env={**ENV, **index}, capture_output=True, text=True).stdout.strip()
        ctx.commits[name] = _git(where, "commit-tree", tree, "-m", name, *(["-p", ctx.commits[parent]] if parent else []))
        if ref.startswith("refs/tags/"):  # one with a message, which has an id of its own
            _git(where, "tag", "-a", "-m", name, ref.removeprefix("refs/tags/"), ctx.commits[name])
        elif ref:
            _git(where, "update-ref", ref, ctx.commits[name])


@given(parsers.re("another repository, and (?P<what>.+)"))
def surrounded(ctx, monkeypatch, tmp_path, what):
    ctx.other = tmp_path / "other"
    ctx.other.mkdir()
    _git(ctx.other, "init", "-q", "-b", "main", ".")
    _git(ctx.other, "commit", "-q", "--allow-empty", "-m", "mine")
    ctx.before = _state(ctx.other)
    for name, value in {
        "the caller is a hook that git runs in it": {"GIT_DIR": f"{ctx.other}/.git", "GIT_WORK_TREE": str(ctx.other), "GIT_INDEX_FILE": f"{ctx.other}/.git/index"},
        "the caller's git was given a setting that sends it elsewhere": {"GIT_CONFIG_PARAMETERS": f"'url.file://{ctx.other}#.insteadOf=file://'"},
    }[what].items():
        monkeypatch.setenv(name, value)


def _state(where):
    return _git(where, "for-each-ref"), (where / ".git/config").read_text()


@then("the other repository is as it was")
def untouched(ctx, monkeypatch):
    assert _state(ctx.other) == ctx.before


@given(parsers.parse('the repository "{url}" answers from "{to}"'))
def moved(ctx, git, url, to):
    _serve(ctx)
    ctx.here.moved = to


@when(parsers.parse('the address "{said}" is read'))
def read_address(ctx, said):
    ctx.attempt(lambda: address(said))


@when(parsers.parse('the repository "{url}" is opened'))
def opened(ctx, git, url):
    ctx.attempt(lambda: git.open(url).address)


@when(parsers.parse('the refs that have the commit "{name}" are asked for'))
def refs(ctx, git, name):
    ctx.attempt(lambda: git.open(WHERE).on(ctx.commits[name]))


@when(parsers.parse('the files of the commit "{name}" are asked for'))
def files(ctx, git, name):
    ctx.attempt(lambda: git.open(WHERE).files(ctx.commits[name]))


@when(parsers.parse('"{path}" is read at the commit "{name}"'))
def file(ctx, git, path, name):
    ctx.attempt(lambda: git.open(WHERE).read(ctx.commits[name], path))


@then(parsers.re(r"the result is (?P<said>\[.*\])"))
def result_is(ctx, said):
    assert ctx.result == json.loads(said)


@then(parsers.re("the files are (?P<said>.+)"))
def files_are(ctx, said):
    wanted = {path: blob_id(text.encode()) for one in said.split(" and ") for path, text in [one.removesuffix('"').split(' "')]}
    assert ctx.result == wanted


@then(parsers.re("its bytes are (?P<said>.+)"))
def bytes_are(ctx, said):
    wanted = json.loads(said)
    assert ctx.result == (wanted if wanted is None else wanted.encode())


@then("every git run had an empty credential helper, no hooks and no configuration of this machine")
def bare(ctx):
    assert ctx.here.runs
    for one in ctx.here.runs:
        assert {"credential.helper=", f"core.hooksPath={os.devnull}"} <= set(one.argv)
        assert one.env["GIT_CONFIG_GLOBAL"] == os.devnull and one.env["GIT_CONFIG_NOSYSTEM"] == "1" and one.env["GIT_CONFIG_COUNT"] == "0"


@then("every git run allowed only https")
def only_https(ctx):
    assert {one.env["GIT_ALLOW_PROTOCOL"] for one in ctx.here.runs} == {"https"}


@then("every git run had the client's folder as its home")
def own_home(ctx, git):
    assert {(one.env["HOME"], one.env["XDG_CONFIG_HOME"]) for one in ctx.here.runs} == {(str(git.folder), None)}


@then(parsers.parse('it is at "{url}"'))
def is_at(ctx, url):
    assert ctx.result == url


@given(parsers.parse('a fake repository "{url}" with a commit on "{ref}"'), target_fixture="fake")
def fake(url, ref):
    return FakePublicGit({url: FakeRepository({"a" * 40: {"index.js": b"one"}, "b" * 40: {}}, refs={ref: "a" * 40})})


@when("the fake is asked for its refs, files and one file")
def fake_asked(ctx, fake):
    one = fake.open(WHERE)
    ctx.attempt(lambda: (one.address, one.on("a" * 40), one.on("b" * 40), one.files("a" * 40), one.read("a" * 40, "index.js"), one.read("a" * 40, "b")))


@then("the fake answers as git would, and knows no other repository or commit")
def fake_answers(ctx, fake):
    assert ctx.result == (WHERE, ["refs/tags/v1.0.0"], [], {"index.js": blob_id(b"one")}, b"one", None)
    for asked in (lambda: fake.open("https://github.com/left/other"), lambda: fake.open(WHERE).files("c" * 40)):
        with pytest.raises(Refused):
            asked()
    with pytest.raises(ValueError):
        fake.open("file:///etc")
