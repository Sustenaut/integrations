"""The integrations command."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

from . import __version__, registry
from .calls import Caller, IntegrationError
from .clients.slack import SlackPost
from .consumer import FILE, LAST_DAY, BadConsumer, Consumer, parse, read, renew, upgrade
from .scan import Scanner, walk


def print_report(report) -> None:
    for hit in report.undeclared:
        print(f"{hit.path}:{hit.line}: undeclared: {hit.signature} ({', '.join(hit.plugins)})")
    for line in report.stale:
        print(f"{FILE}: stale: {line}")
    for line in report.unregistered:
        print(line)
    for line in report.outside:
        print(line)
    for line in report.advisory_stale:
        warn(f"{FILE}: advisory: stale: {line}")


def warn(line: str) -> None:
    """A finding that does not fail the scan: in a passing job's log nobody
    reads it, so in CI it is also an annotation."""
    print(line)
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning file={FILE}::{line}")


def suggest(scanner: Scanner, root: Path) -> dict:
    """A first integrations.json from what is there. A signature several
    plugins share goes to the first of them and is named on stderr, for a
    person to place."""
    empty = Consumer([], [], [], [], [])
    report = scanner.scan(root, empty)
    paths: dict[str, set[str]] = defaultdict(set)
    for hit in report.hits:
        if len(hit.plugins) > 1:
            print(f"choose: {hit.path}:{hit.line} {hit.signature}: {', '.join(hit.plugins)}", file=sys.stderr)
        paths[hit.plugins[0]].add(hit.path)
    for line in report.unregistered:
        print(f"place: {line}", file=sys.stderr)
    return {"uses": [{"plugin": p, "paths": sorted(paths[p])} for p in sorted(paths)]}


def scan(path: str, draft: bool) -> int:
    root = Path(path)
    if not root.is_dir():
        print(f"integrations: {path} is not a directory", file=sys.stderr)
        return 2
    plugins = registry.plugins()
    scanner = Scanner(plugins, registry.not_providers())
    if draft:
        print(json.dumps(suggest(scanner, root), indent=2))
        return 0
    try:
        consumer = read(root, plugins)
    except BadConsumer as e:
        print(f"integrations: {root / FILE}: {e}", file=sys.stderr)
        return 2
    report = scanner.scan(root, consumer)
    print_report(report)
    if not report.clean:
        print(f"{len(report.undeclared)} undeclared, {len(report.stale)} stale, "
              f"{len(report.unregistered)} unregistered, {len(report.outside)} outside Caller.run", file=sys.stderr)
        return 1
    advisory = len(report.advisory_stale)
    print(f"{len(consumer.uses)} uses declared, {len(report.hits)} signature hits, all accounted for"
          + (f", with {advisory} advisory findings" if advisory else "")
          + (f", {report.excepted} program runs excepted" if report.excepted else ""))
    return 0


def migrate(check: bool, except_until: str | None, reason: str) -> int:
    """Bring the working directory's integrations.json to this version's shape, through each
    version's transformer; with `except_until`, also except every program it runs
    outside Caller.run until that day. An exception that ends on the previous last day is
    given the new one."""
    root = Path.cwd()
    plugins = registry.plugins()
    target = root / FILE
    try:
        before = json.loads(target.read_text(encoding="utf-8"))
        after = upgrade(before) if isinstance(before, dict) else before
        if except_until:
            # A pretend exception, to have its day checked before anything is written.
            entry = {"path": "**", "program": "x", "until": except_until, "reason": reason}
            parse({**after, "outside_caller": [entry]}, plugins)
            after = _except(after, root, Scanner(plugins, registry.not_providers()), except_until, reason)
        if isinstance(after, dict):
            after = renew(after)
        parse(after, plugins)
    except FileNotFoundError:
        print(f"integrations: {target} is missing", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"integrations: {target}: it is not JSON: {e}", file=sys.stderr)
        return 2
    except BadConsumer as e:
        print(f"integrations: {target}: {e}", file=sys.stderr)
        return 2
    if after == before:
        print(f"{FILE}: nothing to change")
        return 0
    if check:
        print(f"{FILE}: run `integrations migrate` to bring it to version {after['version']}", file=sys.stderr)
        return 1
    target.write_text(json.dumps(after, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{FILE}: brought to version {after['version']}")
    return 0


def _except(data: dict, root: Path, scanner: Scanner, until: str, reason: str) -> dict:
    """The file with an exception for each program a file runs outside Caller.run and no
    exception covers."""
    consumer = parse(data, scanner.plugins)
    found = {(run.path, run.program) for path, relative in walk(root, consumer)
             for run in scanner.program_runs(path, relative)}
    failing = {line.split(":", 1)[0] for line in scanner.scan(root, consumer).outside}
    new = [{"path": path, "program": program, "until": until, "reason": reason} for path, program in sorted(found)
           if path in failing and not any(e.covers(path, program) for e in consumer.outside_caller)]
    return {**data, "outside_caller": [*data.get("outside_caller", []), *new]} if new else data


def slack_post(channel: str, text: str) -> int:
    """For a shell script: the token is in SLACK_TOKEN, never on the command line."""
    token = os.environ.get("SLACK_TOKEN")
    if not token:
        print("integrations: SLACK_TOKEN is not set", file=sys.stderr)
        return 2
    caller = Caller(os.environ.get("GITHUB_REPOSITORY", "unknown"), "cli")
    try:
        SlackPost(caller, lambda: token).post(channel, text)
    except IntegrationError as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 1
    return 0


def ci_usage(action: str, since_days: int | None, except_board: bool = False) -> int:  # pragma: no cover - the pods' wiring
    from .ci_usage import main as ci  # noqa: PLC0415
    from .ci_usage.jobs import lookback_days  # noqa: PLC0415

    if action == "cluster":
        return ci.cluster()
    if since_days is not None and not 1 <= since_days <= 90:
        print("integrations: --since-days is 1 to 90", file=sys.stderr)
        return 2
    try:
        lookback_days(os.environ)
    except ValueError as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 2
    return ci.jobs(since_days, except_board)


def test_org_sweep(org: str | None, older_than_hours: float, caller: Caller | None = None) -> int:
    """The test org's janitor: delete the rec-* repositories older than the hours given.
    `caller` is for tests: by default one of its own, to the network."""
    from datetime import timedelta  # noqa: PLC0415

    from .clients.github_test_org import MissingCredentials, sweep_from_env  # noqa: PLC0415

    if older_than_hours <= 0:
        print("integrations: --older-than-hours is more than 0", file=sys.stderr)
        return 2
    try:
        swept = sweep_from_env(timedelta(hours=older_than_hours), org=org, caller=caller)
    except MissingCredentials as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 2
    except IntegrationError as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 1
    for name in swept["deleted"]:
        print(f"deleted {swept['org']}/{name}")
    print(f"{swept['org']}: deleted {len(swept['deleted'])} rec-* repositories older than {older_than_hours:g} h, "
          f"kept {len(swept['kept'])} newer")
    if swept.get("deleted_org") or swept.get("kept_org"):
        for item in swept["deleted_org"]:
            print(f"deleted {swept['org']}'s {item}")
        print(f"{swept['org']}: deleted {len(swept['deleted_org'])} REC_* org secrets and variables older than "
              f"{older_than_hours:g} h, kept {len(swept['kept_org'])} newer")
    return 0


def storage_token(device: bool, sign_in: bool, sign_out: bool, engine: bool = False) -> int:
    from .storage_token import ENGINE, STORAGE, run  # noqa: PLC0415

    return run(Caller(os.environ.get("GITHUB_REPOSITORY", "unknown"), "cli"), device=device, sign_in_here=sign_in,
               sign_out=sign_out, service=ENGINE if engine else STORAGE)


def doc_link_checks(facts: str, repository: str, run_url: str, url: str, tenant: str, out: str | None) -> int:
    from .doc_link_checks import run  # noqa: PLC0415

    return run(Caller(repository, "doc-link-checks"), Path(facts), repository, run_url, url=url, tenant=tenant,
               out=Path(out) if out else None)


def make_public(action: str, plan: str, url: str, private: str | None) -> int:
    from . import make_public as mp  # noqa: PLC0415

    caller = Caller(os.environ.get("GITHUB_REPOSITORY", "unknown"), "make-public")
    if action == "check":
        return mp.check(caller, Path(plan), url=url)
    if not private:
        print("integrations: make-public copy needs --private, the tenant the files are copied from", file=sys.stderr)
        return 2
    return mp.copy(caller, Path(plan), private, url=url)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="integrations", description=__doc__)
    parser.add_argument("--version", action="version", version=f"integrations {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("scan", help="compare a repository's calls to outside services with its integrations.json")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--suggest", action="store_true", help="print a first integrations.json instead of checking")
    p = commands.add_parser("migrate", help="bring the working directory's integrations.json to this version's shape")
    p.add_argument("--check", action="store_true", help="change nothing, and fail when there is something to change")
    p.add_argument("--except-until", metavar="YYYY-MM-DD", default=None,
                   help=f"also except the programs run outside Caller.run until that day, {LAST_DAY} at the latest")
    p.add_argument("--reason", default="Not moved onto Caller.run yet", help="the exceptions' reason")
    p = commands.add_parser("slack", help="post to Slack from a script")
    actions = p.add_subparsers(dest="action", required=True)
    p = actions.add_parser("post", help="post a message as the bot in SLACK_TOKEN")
    p.add_argument("--channel", required=True, help="a channel's or a person's id")
    p.add_argument("--text", required=True)
    p = commands.add_parser("ci-usage", help="collect CI's wait times and compute load into storage's ci-usage buffer")
    actions = p.add_subparsers(dest="action", required=True)
    p = actions.add_parser("jobs", help="write each finished GitHub Actions job of the installation's repositories, once")
    p.add_argument("--since-days", type=int, default=None,
                   help="look back this many days instead of the usual few, for a backfill (at most 90: GitHub keeps no more)")
    p.add_argument("--except-board", action="store_true",
                   help="leave out the release board's repositories (release-state's state.json): a backfill of the others")
    actions.add_parser("cluster", help="write one sample of the k3s server's usage")
    p = commands.add_parser("test-org", help="the GitHub test org recordings make repositories in")
    actions = p.add_subparsers(dest="action", required=True)
    p = actions.add_parser("sweep", help="delete the rec-* repositories a recording left behind (the janitor)")
    p.add_argument("--org", default=None, help="the test org: INTEGRATIONS_TEST_ORG, else SustenautTest")
    p.add_argument("--older-than-hours", type=float, default=24.0,
                   help="delete only those made longer ago than this (24: a day)")
    p = commands.add_parser("storage-token", help="print a five-minute token for storage, for the person at this "
                                                  "machine, signing them in when needed")
    p.add_argument("--device", action="store_true", help="sign in on another machine: print the address to open there")
    p.add_argument("--no-sign-in", action="store_true", help="fail when there is no session, and start none")
    p.add_argument("--sign-out", action="store_true", help="end the session, and print no token")
    p = commands.add_parser("engine-token", help="print a five-minute token for the convergence engine, for the "
                                                 "person at this machine (a member of a gate's group reads it), "
                                                 "signing them in when needed")
    p.add_argument("--device", action="store_true", help="sign in on another machine: print the address to open there")
    p.add_argument("--no-sign-in", action="store_true", help="fail when there is no session, and start none")
    p.add_argument("--sign-out", action="store_true", help="end the session, and print no token")
    p = commands.add_parser("doc-link-checks", help="write the facts of a nightly link check (pubdoc review --json) "
                                                    "to storage's doc-link-checks buffer, for BigQuery")
    p.add_argument("facts", help="pubdoc's facts, one JSON object a line")
    p.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""), help="OWNER/NAME (GITHUB_REPOSITORY)")
    p.add_argument("--run-url", default="", help="the run that checked them")
    p.add_argument("--url", default="https://storage.sustenaut.eu", help="storage's address")
    p.add_argument("--tenant", default="doc-link-checks", help="the buffer's tenant")
    p.add_argument("--out", help="write the file here instead of to storage")
    p = commands.add_parser("make-public", help="look a published record's links up in the public tenants, or copy "
                                                "what a project's list publishes from its private tenant to its public one")
    p.add_argument("action", choices=("check", "copy"))
    p.add_argument("plan", help="pub make-public --verify --json's output")
    p.add_argument("--url", default="https://storage.sustenaut.eu", help="storage's address")
    p.add_argument("--private", help="copy: the private tenant the files are copied from")
    args = parser.parse_args(argv)
    if args.command == "make-public":
        return make_public(args.action, args.plan, args.url, args.private)
    if args.command == "doc-link-checks":
        return doc_link_checks(args.facts, args.repository, args.run_url, args.url, args.tenant, args.out)
    if args.command in ("storage-token", "engine-token"):
        return storage_token(args.device, not args.no_sign_in, args.sign_out, engine=args.command == "engine-token")
    if args.command == "test-org":
        return test_org_sweep(args.org, args.older_than_hours)
    if args.command == "migrate":
        return migrate(args.check, args.except_until, args.reason)
    if args.command == "slack":
        return slack_post(args.channel, args.text)
    if args.command == "ci-usage":
        return ci_usage(args.action, args.since_days if args.action == "jobs" else None,
                        args.except_board if args.action == "jobs" else False)
    return scan(args.path, args.suggest)
