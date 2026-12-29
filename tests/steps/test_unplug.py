"""Steps for unplug.feature: the experiments, their workflow and their identity as the
files say them, and the service answering as each experiment on it expects."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from pubtest.core import show
from pubtest.http import asgi
from pytest_bdd import given, parsers, scenarios, then, when

from integrations.calls import Response
from integrations.service.app import create_app
from integrations.service.settings import Settings

from .providers import records

scenarios("unplug.feature")

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = "k8s-staging/admin/unplug.yaml"
EXPERIMENTS = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in (ROOT / "experiments").glob("*.json")}


def workflow(name: str) -> dict:
    # BaseLoader keeps `on` a word: YAML 1.1 reads it as true.
    return yaml.load((ROOT / ".github/workflows" / f"{name}.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)  # noqa: S506


@when("the experiments, their workflow and their identity are read")
def read():
    assert EXPERIMENTS and workflow("unplug")["jobs"] and (ROOT / IDENTITY).is_file()


@then("each experiment that cuts a host cuts one of these:")
def hosts_are_used(datatable):
    named = {(deployment, host): path for deployment, host, path in datatable[1:]}
    cut = {(e["unplug"]["deployment"], e["unplug"]["host"]) for e in EXPERIMENTS.values() if e["unplug"]["what"] == "host"}
    assert cut == set(named)
    for (_, host), path in named.items():
        assert f"https://{host}" in (ROOT / path).read_text(encoding="utf-8"), f"{path} doesn't name {host}"


@then(parsers.parse('each experiment watches "{address}" as {which}'))
def watches(address, which):
    assert {name: e[which] for name, e in EXPERIMENTS.items()} == dict.fromkeys(EXPERIMENTS, address)


@then(parsers.parse('the workflow unplug runs them on "{unit}"'))
def runs_on(unit):
    assert workflow("unplug")["jobs"]["unplug"]["with"]["unit"] == unit


@then("the workflow unplug offers exactly the files in experiments")
def offers():
    asked = workflow("unplug")["on"]["workflow_dispatch"]["inputs"]["experiment"]
    assert sorted(asked["options"]) == sorted(EXPERIMENTS)


@then(parsers.parse('the identity "{name}" is of the namespace "{namespace}" alone'))
def identity(name, namespace):
    made = list(yaml.safe_load_all((ROOT / IDENTITY).read_text(encoding="utf-8")))
    assert [(d["kind"], d["metadata"]["name"], d["metadata"]["namespace"]) for d in made] == [
        (kind, name, namespace) for kind in ("ServiceAccount", "Role", "RoleBinding")]
    assert made[2]["subjects"] == [{"kind": "ServiceAccount", "name": name, "namespace": namespace}]
    needs = json.loads((ROOT / "pubrules.json").read_text(encoding="utf-8"))["deploy"]["needs"]
    assert [n["unit"] for n in needs if n.get("path") == IDENTITY] == [namespace]


@then("it may patch exactly the Deployments the experiments name")
def may_patch():
    role = list(yaml.safe_load_all((ROOT / IDENTITY).read_text(encoding="utf-8")))[1]
    may = [rule for rule in role["rules"] if "patch" in rule["verbs"]]
    assert [rule["resources"] for rule in may] == [["deployments"]]
    assert set(may[0]["resourceNames"]) == {e["unplug"]["deployment"] for e in EXPERIMENTS.values()}


@then(parsers.parse('every job of the workflow unplug waits for approval in "{environment}"'))
def approved(environment):
    jobs = workflow("unplug")["jobs"]
    assert {name: job["with"]["approval"] for name, job in jobs.items()} == dict.fromkeys(jobs, environment)
    assert workflow("staging-traffic")["jobs"]["traffic"]["environment"] == "${{ inputs.approval }}"


@then(parsers.parse('pubrules.json gives the environment "{name}" reviewers, and the branch "{branch}" alone'))
def reviewed(name, branch):
    said = json.loads((ROOT / "pubrules.json").read_text(encoding="utf-8"))["protect"]["environments"][name]
    assert said["reviewers"]
    assert said["branches"] == [branch] and "tags" not in said


@then(parsers.parse("each experiment that sends requests sends at most {most:d}"))
def few_requests(most):
    sent = [e["requests"]["times"] for e in EXPERIMENTS.values() if "requests" in e]
    assert sent and max(sent) <= most


@given(parsers.parse('the service answers for "{repo}", and GitHub {github}'))
def service(pubtest_ctx, repo, github):
    answer = {"refuses the token": Response(401, b'{"message": "Bad credentials"}'),
              "can't be reached": Response(None, error="no answer")}[github]

    class GitHub:
        def send(self, request, timeout):
            assert request.url.startswith("https://api.github.com/")
            return answer

    pubtest_ctx.service = asgi(create_app(Settings(edit_pr_repos=frozenset({repo})), transport=GitHub(),
                                          sink=records(pubtest_ctx)))


@when(parsers.parse('it is asked what the experiment "{name}" asks'))
def asked(pubtest_ctx, name):
    pubtest_ctx.answer = pubtest_ctx.service("GET", EXPERIMENTS[name]["requests"]["path"],
                                             {"Authorization": "Bearer made-up"}, b"")


@then(parsers.parse('it answers as "{name}" expects'))
def as_expected(pubtest_ctx, name):
    status, text = pubtest_ctx.answer.status, show(pubtest_ctx.answer.body)
    assert status in EXPERIMENTS[name]["requests"]["status"], text
    assert EXPERIMENTS[name]["requests"]["says"] in text
