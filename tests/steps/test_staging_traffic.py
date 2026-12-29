"""Steps for staging-traffic.feature: the script as its workflow runs it, against a
staging copy of the scenario's own."""

from __future__ import annotations

import importlib.util
import json
import shlex
import socketserver
import sys
import threading
from pathlib import Path

from pubtest.steps.programs import run_command
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("staging-traffic.feature")

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "staging_traffic.py"


@when(parsers.parse('the traffic runs with "{asked}"'))
def traffic(pubtest_ctx, asked):
    run_command(pubtest_ctx, shlex.join([sys.executable, str(SCRIPT), *asked.split()]), None)


@given("a staging copy that closes in the middle of each answer")
def cut_short(pubtest_ctx, monkeypatch):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            while self.rfile.readline().strip():
                pass
            self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n{")

    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    pubtest_ctx.cleanup(server.server_close)
    pubtest_ctx.cleanup(server.shutdown)
    monkeypatch.setenv("STAGING_URL", f"http://127.0.0.1:{server.server_address[1]}")


@when("1 minute of traffic, 10 a minute, meets answers that take 25, 25 and then 0 seconds")
def outage(pubtest_ctx, monkeypatch):
    spec = importlib.util.spec_from_file_location("staging_traffic", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    now, began, takes = [0.0], [], [25, 25]

    class Clock:
        monotonic = staticmethod(lambda: now[0])

        @staticmethod
        def sleep(seconds):
            now[0] += seconds

    def ask(*_args):
        began.append(f"{now[0]:g}")
        now[0] += takes.pop(0) if takes else 0
        return {"status": 503}, {}

    monkeypatch.setattr(script, "time", Clock)
    monkeypatch.setattr(script, "ask", ask)

    def times():
        script.run("", "", pubtest_ctx.directory / "kept.jsonl", 10, 6.0, 60.0)
        return ", ".join(began)
    pubtest_ctx.attempt(times)


@then("each request kept has an id of its own, which the service was sent")
def ids(pubtest_ctx):
    kept = [json.loads(line)["request_id"]
            for line in (pubtest_ctx.directory / "staging-traffic.jsonl").read_text(encoding="utf-8").splitlines()]
    sent = [{name.lower(): value for name, value in request["headers"].items()}["x-request-id"]
            for request in pubtest_ctx.fakes["STAGING"].requests]
    assert len(set(kept)) == len(kept)
    assert kept == sent
