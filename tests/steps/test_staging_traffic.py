"""Steps for staging-traffic.feature: the script as its workflow runs it, against a
staging copy of the scenario's own."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

from pubtest.steps.programs import run_command
from pytest_bdd import parsers, scenarios, then, when

scenarios("staging-traffic.feature")

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "staging_traffic.py"


@when(parsers.parse('the traffic runs with "{asked}"'))
def traffic(pubtest_ctx, asked):
    run_command(pubtest_ctx, shlex.join([sys.executable, str(SCRIPT), *asked.split()]), None)


@then("each request kept has an id of its own, which the service was sent")
def ids(pubtest_ctx):
    kept = [json.loads(line)["request_id"]
            for line in (pubtest_ctx.directory / "staging-traffic.jsonl").read_text(encoding="utf-8").splitlines()]
    sent = [{name.lower(): value for name, value in request["headers"].items()}["x-request-id"]
            for request in pubtest_ctx.fakes["STAGING"].requests]
    assert len(set(kept)) == len(kept)
    assert kept == sent
