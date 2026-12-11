"""Recording against the GitHub test org: GitHub's test steps
(integrations.testing.github), against a stand-in for the org, and the janitor."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from integrations import cli
from integrations.calls import Caller, Request
from integrations.testing import github
from integrations.testing.github import commit, hold, push, repositories, token
from integrations.transports import NAMES, Cassette, Recorder, names_from, use, use_clock
from pubtest.core import dig, same, show
from pytest_bdd import given, parsers, scenarios, then, when

# "is now" and "holds now", as a suite that loads integrations.testing.github gets them.
from integrations.testing.github import organisation_holds_now, repository_is_now  # noqa: F401

from .github_standin import StandInGitHub
from .providers import records

scenarios("github-recording.feature")

REPOSITORY = Path(__file__).resolve().parents[2]

# GitHub's test steps, as a suite that loads integrations.testing.github gets them.
globals().update({k: v for k, v in vars(github).items() if k.startswith("pytestbdd_")})


def standin(ctx) -> StandInGitHub:
    return ctx.standin


@given("a stand-in GitHub test org")
def a_standin(ctx):
    a_named_standin(ctx, "SustenautTest")


@given(parsers.parse('a stand-in GitHub test org "{org}"'))
def a_named_standin(ctx, org):
    ctx.standin = StandInGitHub(org, tokens=("ghs_recorder",))
    github.network = ctx.standin
    ctx.cleanup(lambda: setattr(github, "network", None))


@given(parsers.parse('the stand-in test org holds "{name}", made {hours:d} hours ago'))
def standin_holds(ctx, name, hours):
    made = datetime.now(timezone.utc) - timedelta(hours=hours)
    standin(ctx).add_repo(name, made.strftime("%Y-%m-%dT%H:%M:%SZ"))


@given(parsers.parse('the stand-in test org holds {count:d} repositories "{pattern}", made {hours:d} hours ago'))
def standin_holds_many(ctx, count, pattern, hours):
    for n in range(1, count + 1):
        standin_holds(ctx, pattern.replace("N", str(n)), hours)


@given("the stand-in test org says the first name it is asked for is taken")
def first_name_taken(ctx):
    standin(ctx).taken = 1


@given(parsers.parse('the stand-in test org answers "{rule}" with {status:d}'))
def standin_refuses(ctx, rule, status):
    standin(ctx).refuse[rule] = status


@given(parsers.parse('the stand-in test org answers "{rule}" that it is not accessible {count:d} times'))
def standin_inaccessible(ctx, rule, count):
    standin(ctx).inaccessible[rule] = count


@given(parsers.parse('the stand-in test org answers "{rule}" that the app needs "{wants}"'))
def standin_wants(ctx, rule, wants):
    standin(ctx).wants[rule] = wants


@given(parsers.parse('the stand-in test org answers "{rule}" that an earlier operation is still in progress '
                     '{count:d} times'))
def standin_busy(ctx, rule, count):
    standin(ctx).busy[rule] = count


@given(parsers.parse('the stand-in test org answers "{rule}" that the name\'s lock could not be acquired {count:d} times'))
def standin_locked(ctx, rule, count):
    standin(ctx).locked[rule] = count


@given(parsers.parse('the stand-in test org answers "{rule}" that a conflicting repository operation is still '
                     'in progress {count:d} times'))
def standin_conflicting(ctx, rule, count):
    standin(ctx).conflicting[rule] = count


@given(parsers.parse('the stand-in test org answers "{rule}" that the repository has been locked {count:d} times'))
def standin_repo_locked(ctx, rule, count):
    standin(ctx).repo_locked[rule] = count


@given(parsers.parse('the stand-in test org answers "{rule}" with 500 {count:d} times'))
def standin_failing(ctx, rule, count):
    standin(ctx).failing[rule] = count


@given(parsers.parse('the recorder app\'s client id "{client_id}", installation id "{installation}" and a key of '
                     'its own are in the environment'))
def app_credentials(ctx, monkeypatch, client_id, installation):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    monkeypatch.setenv("GITHUB_TEST_RECORDER_CLIENT_ID", client_id)
    monkeypatch.setenv("GITHUB_TEST_RECORDER_INSTALLATION_ID", installation)
    monkeypatch.setenv("GITHUB_TEST_RECORDER_APP_KEY", pem)
    standin(ctx).public_key, standin(ctx).client_id = key.public_key(), client_id


@then(parsers.parse('the refusal does not show "{value}"'))
def refusal_hides(ctx, value):
    assert ctx.refused is not None, "it was not refused"
    assert value not in ctx.refused.message, f"the refusal shows {value!r}: {ctx.refused.message!r}"


def shown(ctx, value):
    """`value` with each repository's real name as the scenario's: `<r>` for its own
    name in the org, so a scenario need not know the run's number."""
    text = json.dumps(value)
    for repository in repositories(ctx).values():
        if repository.recorded != repository.name:
            text = text.replace(repository.recorded.split("/", 1)[1], "<r>")
        for label, sha in repository.commits.items():
            text = text.replace(sha, f"<sha of {label}>")
    return json.loads(text)


@when(parsers.parse('I ask which name "{name}" was made under'))
def made_under(ctx, name):
    ctx.attempt(lambda: repositories(ctx)[name].recorded)


@when("I read the stand-in test org")
def read_standin(ctx):
    def read():
        found = standin(ctx)
        logical = {r.recorded.split("/", 1)[1]: r.name for r in repositories(ctx).values()}
        out = {}
        for name, repo in found.repos.items():
            branches = {b: {"files": found.files(name, b), "commits": len(found.ancestors(sha))}
                        for b, sha in repo["refs"].items()}
            out[logical.get(name, name)] = {"private": repo["private"], "description": repo["description"],
                                            "branches": branches}
        return out
    ctx.attempt(read)


@when("I read INTEGRATIONS_NAMES")
def read_names(ctx):
    ctx.attempt(lambda: shown(ctx, names_from()))


@when(parsers.parse('I push to "{branch}" of "{name}" as someone else'))
def push_unnamed(ctx, request, branch, name):
    ctx.attempt(lambda: push(ctx, name, branch, {}, request))


@when(parsers.parse('I ask how many repositories the stand-in test org was asked to make, and what it holds'))
def asked_to_make(ctx):
    found = standin(ctx)
    ctx.attempt(lambda: {"asked": sum(r["method"] == "POST" and r["path"].endswith("/repos") for r in found.requests),
                         "holds": len(found.repos)})


@when(parsers.parse('I set up the GitHub repository "{name}" holding "{files}"'))
def set_up(ctx, request, name, files):
    ctx.attempt(lambda: hold(ctx, name, json.loads(files), request))


@when("the code under test lists the test org's repositories")
def code_lists(ctx):
    def listed():
        caller = Caller("a-repo", "web", sink=records(ctx), sleep=lambda _: None)
        answer = caller.call("github.edit-pr", "read", Request(
            "GET", "https://api.github.com/orgs/SustenautTest/repos", {"Authorization": f"Bearer {token(ctx)}"}))
        return shown(ctx, [r["name"] for r in answer.json()])
    ctx.attempt(listed)


@when(parsers.parse('I read the stand-in\'s "{name}"'))
def read_world(ctx, name):
    def read():
        found = standin(ctx)
        repo = found.repos[repositories(ctx)[name].recorded.split("/", 1)[1]]
        files = found.trees[found.commits[repo["refs"][repo["default_branch"]]]["tree"]]
        return {"visibility": repo["visibility"], "archived": repo["archived"], "default_branch": repo["default_branch"],
                "files": files, "variables": repo["variables"], "secrets": repo["secrets"],
                "environments": repo["environments"], "rulesets": [r["name"] for r in repo["rulesets"]],
                "tags": sorted(repo["tags"]),
                "pulls": [[p["head"]["ref"], p["state"], p["merged_at"] is not None] for p in repo["pulls"]],
                "checks": [[c["name"], c.get("conclusion")] for c in repo["checks"]],
                "statuses": [[s["context"], s["state"]] for s in repo["statuses"]],
                "releases": [[r["tag_name"], r["prerelease"], [a["name"] for a in r["assets"]]] for r in repo["releases"]]}
    ctx.attempt(read)


@when(parsers.parse("I declare the GitHub repository \"{name}\" as '{world}'"))
def declare_as(ctx, request, name, world):
    ctx.attempt(lambda: github.declare(ctx, name, json.loads(world), request))


@given("the stand-in test org forgets the variables it is given")
def forgets(ctx):
    standin(ctx).forgets.add("variables")


@given(parsers.parse("the stand-in test org shows what it made only after {count:d} reads"))
def lags(ctx, count):
    standin(ctx).lag = count


@when("I ask how many calls the stand-in test org was asked")
def how_many_calls(ctx):
    ctx.attempt(lambda: len(standin(ctx).requests))


@when("I read INTEGRATIONS_SEEDED")
def read_seeded(ctx):
    ctx.attempt(lambda: json.loads(os.environ.get("INTEGRATIONS_SEEDED", "null")))


@then("every call recorded is github.repo-ops' test-assert")
def all_asserts(ctx):
    calls = ctx.recorder.recording()["calls"]
    assert calls and all((c["plugin"], c["operation"]) == ("github.repo-ops", "test-assert") for c in calls), calls


@then(parsers.parse("{count:d} calls were recorded"))
def calls_recorded(ctx, count):
    assert len(ctx.recorder.calls) == count, len(ctx.recorder.calls)


@when("the scenario replays what it recorded")
def replays_recorded(ctx, monkeypatch):
    data = {"format": "integrations.cassette/1", "scenario": "replayed", "current": ctx.recorder.recording()}
    monkeypatch.setenv("INTEGRATIONS_MODE", "replay")
    ctx.cassette = Cassette(data, mode="replay")
    block = use(ctx.cassette)
    block.__enter__()
    ctx.cleanup(lambda: block.__exit__(None, None, None))
    ctx.asked = len(standin(ctx).requests)


@then("the stand-in test org was asked nothing since")
def asked_nothing(ctx):
    assert len(standin(ctx).requests) == ctx.asked, standin(ctx).requests[ctx.asked:]


@when(parsers.parse("I ask whether the GitHub repository \"{name}\" is now '{world}'"))
def ask_now(ctx, name, world):
    ctx.attempt(lambda: github.now(ctx, name, json.loads(world)))


@given(parsers.parse('the stand-in\'s public repository "{upstream}" holds "{path}"'))
def upstream(ctx, upstream, path):
    standin(ctx).upstreams[upstream] = {path: "upstream\n"}


@given(parsers.parse('the stand-in test org has a fork of "{upstream}" already, "{name}"'))
def had_fork(ctx, upstream, name):
    org = standin(ctx)
    org.add_repo(name, org.now().strftime("%Y-%m-%dT%H:%M:%SZ"), dict(org.upstreams[upstream]))
    org.repos[name].update(fork=True, parent=upstream, visibility="public", private=False)


@given("the stand-in test org refuses a second fork of a repository, as a name taken")
def refuses_second_fork(ctx):
    standin(ctx).second_fork = "refused"


@when(parsers.parse('I ask which names INTEGRATIONS_NAMES gives "{old}" and "{new}"'))
def two_names(ctx, old, new):
    def which():
        names = names_from()
        real_old = next(k for k, v in names.items() if v == old)
        real_new = next(k for k, v in names.items() if v == new)
        assert real_old != real_new and real_old.startswith("SustenautTest/rec-") and real_new.startswith("SustenautTest/rec-")
        return f"{names[real_old.split('/')[1]]} then {names[real_new.split('/')[1]]}, two names in the org"
    ctx.attempt(which)


@when("the scenario's recording ends")
def recording_ends(ctx):
    def end():
        ctx.github_recording.close()
        return {"left": sorted(standin(ctx).repos), NAMES: os.environ.get(NAMES)}
    ctx.attempt(end)


@when("the harness puts INTEGRATIONS_CASSETTE back, and then the scenario's recording ends")
def recording_ends_after_harness(ctx):
    def end():
        os.environ.pop("INTEGRATIONS_CASSETTE")
        ctx.github_recording.close()
        return {"left": sorted(standin(ctx).repos), "INTEGRATIONS_MODE": os.environ.get("INTEGRATIONS_MODE")}
    ctx.attempt(end)


@when(parsers.parse('I set up the GitHub repository "{name}" holding "{files}", and the scenario\'s recording ends'))
def set_up_and_end(ctx, request, name, files):
    def both():
        try:
            hold(ctx, name, json.loads(files), request)
            refused = None
        except Exception as e:  # noqa: BLE001 - what it said is the point
            refused = str(e)
        ctx.github_recording.close()
        return {"refused": refused, "left": sorted(standin(ctx).repos)}
    ctx.attempt(both)


@when("I ask how the stand-in test org was called")
def how_called(ctx):
    def calls():
        out = []
        for r in standin(ctx).requests:
            auth = "a JWT" if r["auth"].count(".") == 2 else r["auth"]
            out.append({"call": f"{r['plugin']} {r['operation']} {r['method']} {r['path']}", "auth": auth})
        return out
    ctx.attempt(calls)


@when("I ask for the token the code under test calls GitHub with")
def the_token(ctx):
    ctx.attempt(lambda: token(ctx))


@when("I list the scenario's GitHub repositories")
def list_repositories(ctx):
    ctx.attempt(lambda: {name: {"recorded": r.recorded, "files": r.files, "pushes": r.pushes}
                         for name, r in repositories(ctx).items()})


# --- the code under test ----------------------------------------------------------------

@given("the code under test records its calls")
def code_records(ctx):
    ctx.recorder = Recorder(standin(ctx))
    block = use(ctx.recorder)
    block.__enter__()
    ctx.cleanup(lambda: block.__exit__(None, None, None))


@given(parsers.parse('the code under test replays the cassette in "{file}"'))
def code_replays(ctx, file):
    ctx.cassette = Cassette(REPOSITORY / file, mode="replay")
    block = use(ctx.cassette)
    block.__enter__()
    ctx.cleanup(lambda: block.__exit__(None, None, None))


class CodeUnderTest:
    """What a client of GitHub does, through a Caller given no transport: the one the
    harness uses, a Recorder or a Cassette."""

    def __init__(self, ctx, name: str):
        self.caller = Caller("a-repo", "web", sink=records(ctx), sleep=lambda _: None)
        self.base = f"https://api.github.com/repos/{repositories(ctx)[name].recorded}"
        self.auth = {"Authorization": f"Bearer {token(ctx)}"}

    def call(self, operation: str, method: str, path: str, body=None):
        data = json.dumps(body).encode() if body is not None else None
        return self.caller.call("github.edit-pr", operation, Request(method, self.base + path, self.auth, data))


@when(parsers.parse('the code under test reads the repository "{name}"'))
def code_reads_repository(ctx, name):
    ctx.attempt(lambda: CodeUnderTest(ctx, name).call("read", "GET", "").json())


@given(parsers.parse('the code under test read "{branch}" of "{name}"'))
def code_read_branch(ctx, branch, name):
    answer = CodeUnderTest(ctx, name).call("read", "GET", f"/git/ref/heads/{branch}")
    assert answer.ok, f"reading {branch} answered {answer.status}"
    ctx.read = {**getattr(ctx, "read", {}), branch: answer.json()["object"]["sha"]}


@when(parsers.parse('the code under test commits "{path}" as "{text}" on what it read of "{branch}" of "{name}"'))
def code_commits(ctx, path, text, branch, name):
    def commit():
        code, parent = CodeUnderTest(ctx, name), ctx.read[branch]
        tree = code.call("read", "GET", f"/git/commits/{parent}").json()["tree"]["sha"]
        made = code.call("open-pr", "POST", "/git/trees",
                         {"base_tree": tree, "tree": [{"path": path, "mode": "100644", "type": "blob",
                                                       "content": text}]}).json()["sha"]
        commit = code.call("open-pr", "POST", "/git/commits",
                           {"message": "mine", "tree": made, "parents": [parent]}).json()["sha"]
        answer = code.call("open-pr", "PATCH", f"/git/refs/heads/{branch}", {"sha": commit, "force": False})
        return {"status": answer.status, "message": answer.json().get("message")}
    ctx.attempt(commit)


@then("the recording's calls are:")
def recording_calls(ctx, datatable):
    calls = ctx.recorder.recording()["calls"]
    keys, rows = datatable[0], datatable[1:]
    got = [{"plugin": c["plugin"], "operation": c["operation"], "method": c["request"]["method"],
            "url": c["request"]["url"], "status": c["response"]["status"]} for c in calls]
    assert len(got) == len(rows), f"{len(got)} calls were recorded: {show(got)}"
    for call, row in zip(got, rows, strict=True):
        for key, cell in zip(keys, row, strict=True):
            assert same(call[key], cell), f"a call's {key} is {call[key]!r}, not {cell}: {show(got)}"


@then(parsers.parse('the recording\'s answer {n:d} has "{key}" equal to "{wanted}"'))
def recording_answer(ctx, n, key, wanted):
    body = ctx.recorder.recording()["calls"][n]["response"]["body"]["json"]
    assert same(dig(body, key), wanted), f"the answer's {key} is {dig(body, key)!r}, not {wanted}"


@then("every call the cassette holds was made")
def cassette_used(ctx):
    assert ctx.cassette.unused() == [], f"never made: {ctx.cassette.unused()}"


@then(parsers.parse('the result\'s "{key}" matches "{pattern}"'))
def result_key_matches(ctx, key, pattern):
    from pubtest.core import matches

    assert ctx.refused is None, f"it was refused: {ctx.refused.message}"
    got = dig(ctx.result, key)
    assert isinstance(got, str) and matches(pattern, got), f"the result's {key} is {got!r}, not {pattern}"


@then(parsers.parse('the result\'s "{key}" is:'))
def result_key_is(ctx, key, docstring):
    assert ctx.refused is None, f"it was refused: {ctx.refused.message}"
    got, wanted = dig(ctx.result, key), json.loads(docstring)
    assert got == wanted, f"the result's {key} is {show(got)}, not {show(wanted)}"


@then(parsers.parse('the result\'s "{key}" includes "{text}"'))
def result_key_includes(ctx, key, text):
    assert ctx.refused is None, f"it was refused: {ctx.refused.message}"
    got = dig(ctx.result, key)
    assert isinstance(got, str) and text in got, f"the result's {key} is {got!r}"


# --- the test org's own secrets and variables ----------------------------------------

@given(parsers.parse('the stand-in test org holds the org {kind} "{name}", made {hours:d} hours ago'))
def standin_holds_item(ctx, kind, name, hours):
    made = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    standin(ctx).org_items[kind + "s"][name] = {"value": "x", "visibility": "all", "ids": [], "created_at": made}


@given(parsers.parse('the stand-in test org holds {count:d} org {kind}s "{pattern}", made {hours:d} hours ago'))
def standin_holds_items(ctx, count, kind, pattern, hours):
    for n in range(1, count + 1):
        standin_holds_item(ctx, kind, pattern.replace("N", str(n)), hours)


@given(parsers.parse('the scenario\'s org names are made from the hash "{digits}"'))
def org_hash(ctx, monkeypatch, digits):
    import uuid
    monkeypatch.setattr(github.uuid, "uuid4", lambda: uuid.UUID(digits.ljust(32, "0")))


@when("I read the stand-in's org secrets and variables")
def read_org_items(ctx):
    org = standin(ctx)
    by_id = {r["id"]: names_from().get(r["name"], r["name"]) for r in org.repos.values()}  # as the scenario names it

    def read():
        return {kind: {name: {"visibility": item["visibility"],
                              **({"value": item["value"]} if kind == "variables" else {}),
                              **({"repositories": [by_id[i] for i in item["ids"]]} if item["ids"] else {})}
                       for name, item in sorted(held.items())}
                for kind, held in org.org_items.items()}
    ctx.attempt(read)


@when(parsers.parse("I declare the GitHub organisation \"{owner}\" as '{world}'"))
def declare_org_as(ctx, request, owner, world):
    ctx.attempt(lambda: github.declare_org(ctx, owner, json.loads(world), request))


@when(parsers.parse("I ask whether the GitHub organisation \"{owner}\" holds now '{world}'"))
def ask_org_now(ctx, owner, world):
    ctx.attempt(lambda: github.org_now(ctx, owner, json.loads(world)))


@when(parsers.parse('I ask which name the test org holds "{name}" under'))
def org_real_name(ctx, name):
    ctx.attempt(lambda: next(k for k, v in names_from().items() if v == name and "/" not in k and k != name))


# --- the janitor ------------------------------------------------------------------------

@when(parsers.parse("I run the janitor on the stand-in test org, for repositories older than {hours:d} hours"))
def run_janitor(ctx, hours):
    def janitor():
        import contextlib
        import io

        out, err = io.StringIO(), io.StringIO()
        caller = Caller("Sustenaut/integrations", "test-org-janitor", sink=records(ctx), transport=standin(ctx))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.test_org_sweep(None, hours, caller=caller)
        return {"code": code, "stdout": out.getvalue().splitlines(), "stderr": err.getvalue(),
                "left": sorted(standin(ctx).repos),
                **({"left_org": sorted(n for held in standin(ctx).org_items.values() for n in held)}
                   if any(standin(ctx).org_items.values()) else {})}
    ctx.attempt(janitor)


# --- commit labels ----------------------------------------------------------------------

@when(parsers.parse('I push to "{branch}" of "{name}" as someone else, as commit "{label}"'))
def push_labelled(ctx, request, branch, name, label):
    ctx.attempt(lambda: push(ctx, name, branch, {"a.txt": "x"}, request, label))


@when(parsers.parse('I ask for the commit labelled "{label}" of "{name}"'))
def ask_commit(ctx, name, label):
    ctx.attempt(lambda: commit(ctx, name, label))


@then(parsers.parse('what the code under test read of "{branch}" is the commit labelled "{label}" of "{name}"'))
def read_is_labelled(ctx, branch, label, name):
    assert ctx.read[branch] == commit(ctx, name, label), f"it read {ctx.read[branch]}, not {commit(ctx, name, label)}"


@then(parsers.parse('the commit labelled "{label}" of "{name}" is the stand-in\'s "{branch}" of "{repo}"'))
def labelled_is_standins(ctx, label, name, branch, repo):
    real = repositories(ctx)[repo].recorded.split("/", 1)[1]
    sha = standin(ctx).repos[real]["refs"][branch]
    assert commit(ctx, name, label) == sha, f"{commit(ctx, name, label)} is not {sha}"
    assert names_from()[sha] == f"⟦integrations:commit:{label}⟧", show(names_from())


@when(parsers.parse('the code under test reads "{name}" at the short sha of its commit labelled "{label}"'))
def read_short(ctx, name, label):
    ctx.short = commit(ctx, name, label)[:7]
    ctx.attempt(lambda: CodeUnderTest(ctx, name).call("read", "GET", f"/git/ref/heads/{ctx.short}").status)


@then("the recording's call 0 holds that short sha as it was")
def short_as_it_was(ctx):
    url = ctx.recorder.recording()["calls"][0]["request"]["url"]
    assert url.endswith(f"/git/ref/heads/{ctx.short}"), url


@given(parsers.parse("the stand-in test org makes a new repository's first branch only after {count:d} asks"))
def unsettled(ctx, count):
    standin(ctx).unsettled = count


@given("the harness's sleep is kept")
def harness_sleep(ctx):
    ctx.slept = []
    block = use_clock(sleep=ctx.slept.append)
    block.__enter__()
    ctx.cleanup(lambda: block.__exit__(None, None, None))


@when("I ask how long the harness slept")
def how_long_slept(ctx):
    ctx.attempt(lambda: ctx.slept)


@then(parsers.parse('the result is "SustenautTest/rec-<consumer>-run1-<this process\'s part>-<n>"'))
def name_has_process(ctx):
    from integrations.testing.github import _PROCESS, consumer_name

    got = ctx.result
    head = f"SustenautTest/rec-{github._slug(consumer_name(REPOSITORY / 'tests'), 40)}-run1-{_PROCESS}-"
    assert got.startswith(head) and got[len(head):].isdigit(), f"{got} is not {head}<n>"
