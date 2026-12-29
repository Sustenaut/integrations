#!/usr/bin/env python3
"""Steady reading traffic for the staging copy, so that there is something to see
when a part of it is unplugged (.github/workflows/staging-traffic.yml).

It asks for the newest commit of the test repository, then for a file at it, in
turn, and never writes. Each request has an id of its own, which the service keeps
in every record it makes. The ids, with what came back and how long it took, go to
the file named. For an id answered with 200 the call table should hold exactly one
`service-total` row: none is a lost record, two is one loaded twice. For any other
answer a missing row proves nothing, as the service may never have been asked.

A request that fails is what this is here to see, so it never stops the run. The
run fails only when nothing was answered with 200 at all: then there was no traffic.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REPO = "SustenautTest/staging-traffic"
STAGING = "https://integrations-staging.sustenaut.eu"
MOST_MINUTES = 30
MOST_PER_MINUTE = 10  # one snapshot is several calls to GitHub, on the recordings' allowance
PATIENCE = 60.0  # seconds: longer than the service may take, so a slow answer is seen as slow


class _Stay(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, not somewhere to send the token."""

    def redirect_request(self, *_args, **_named):
        return None


def ask(base: str, token: str, path: str, body: dict | None) -> tuple[dict, dict]:
    """One request: its record, and the answer's JSON ({} when it has none)."""
    asked = uuid.uuid4().hex
    request = urllib.request.Request(  # noqa: S310 - the address is ours
        base + path, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "X-Request-Id": asked})
    at, began = datetime.now(timezone.utc), time.monotonic()
    status, answer, problem = None, b"", None
    try:
        with urllib.request.build_opener(_Stay).open(request, timeout=PATIENCE) as got:
            status, answer = got.status, got.read()
    except urllib.error.HTTPError as refused:
        status = refused.code
    except (OSError, http.client.HTTPException) as failed:  # an answer cut short is not an OSError
        problem = type(getattr(failed, "reason", failed)).__name__
    took = round((time.monotonic() - began) * 1000)
    try:
        read = json.loads(answer)
    except ValueError:
        read = {}
    return ({"request_id": asked, "at": at.isoformat(timespec="milliseconds"), "asked": path.split("?")[0].rsplit("/", 1)[-1],
             "status": status, "problem": problem, "latency_ms": took}, read if isinstance(read, dict) else {})


def run(base: str, token: str, out: Path, requests: int, every: float, seconds: float) -> list[dict]:
    """At most `requests`, each `every` seconds or more after the one before it began,
    until `seconds` have passed: an outage means fewer requests, never a burst after it."""
    done, commit = [], ""
    due = time.monotonic()
    end = due + seconds
    with out.open("w", encoding="utf-8") as kept:
        for _ in range(requests):
            time.sleep(max(0.0, due - time.monotonic()))
            began = time.monotonic()
            if began >= end:
                break
            due = began + every
            if commit:
                record, _ = ask(base, token, "/v1/github/edit-pr/files",
                                {"repo": REPO, "commit": commit, "paths": ["README.md"]})
                commit = ""
            else:
                record, answer = ask(base, token, f"/v1/github/edit-pr/snapshot?{urllib.parse.urlencode({'repo': REPO})}", None)
                commit = str(answer.get("commit") or "") if record["status"] == 200 else ""
            done.append(record)
            kept.write(json.dumps(record) + "\n")
            kept.flush()
    return done


def _from_one(most: int):
    def number(text: str) -> int:
        if not text.isdigit() or not 1 <= int(text) <= most:
            raise argparse.ArgumentTypeError(f"{text!r} is not a number from 1 to {most}")
        return int(text)
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description="Read from the test repository through staging, at a steady rate.")
    parser.add_argument("--minutes", type=_from_one(MOST_MINUTES), default=10)
    parser.add_argument("--per-minute", type=_from_one(MOST_PER_MINUTE), default=MOST_PER_MINUTE)
    parser.add_argument("--out", type=Path, default=Path("staging-traffic.jsonl"))
    args = parser.parse_args()
    token = os.environ.get("TRAFFIC_TOKEN", "")
    if not token:
        print("TRAFFIC_TOKEN is not set", file=sys.stderr)
        return 2
    # STAGING_SECONDS_BETWEEN is for the tests, which can't wait minutes.
    every = float(os.environ.get("STAGING_SECONDS_BETWEEN", 60 / args.per_minute))
    done = run(os.environ.get("STAGING_URL", STAGING), token, args.out, args.minutes * args.per_minute, every,
               60 * args.minutes)
    counted = Counter(str(one["status"] or one["problem"]) for one in done)
    print(f"{len(done)} requests: " + ", ".join(f"{n} x {what}" for what, n in sorted(counted.items())))
    print(f"slowest: {max(one['latency_ms'] for one in done)} ms")
    if not counted["200"]:
        print("nothing was answered with 200, so there was no traffic to break", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
