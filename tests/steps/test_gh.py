"""integrations.clients.gh, with a gh of the scenario's own."""

from __future__ import annotations

import json
import os

from integrations.calls import Caller
from integrations.clients.gh import gh_api, gh_set
from pytest_bdd import given, parsers, scenarios, when

from .providers import records

scenarios("gh.feature")


@given(parsers.parse('a program "{name}" that runs:'))
def a_program(ctx, monkeypatch, name, docstring):
    file = ctx.directory / "bin" / name
    file.parent.mkdir()
    file.write_text(f"#!/bin/sh\n{docstring}\n", encoding="utf-8")
    file.chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([str(file.parent), "/usr/bin:/bin"]))
    monkeypatch.chdir(ctx.directory)


def caller(ctx) -> Caller:
    return Caller("a-repo", "web", sink=records(ctx), sleep=lambda _: None)


@when(parsers.parse('gh_api asks "{method}" "{path}"'))
def asks(ctx, method, path):
    ctx.attempt(lambda: gh_api(caller(ctx), method, path))


@when(parsers.parse('gh_api asks "{method}" "{path}" with the body {body}'))
def asks_with_body(ctx, method, path, body):
    ctx.attempt(lambda: gh_api(caller(ctx), method, path, json.loads(body)))


@when(parsers.re(r'gh_set sets the (?P<kind>\w+) "(?P<name>\w+)" of "(?P<repo>[^"]+)" to "(?P<value>[^"]+)" '
                 r'in "(?P<env>[^"]*)"'))
def sets(ctx, kind, name, repo, value, env):
    ctx.attempt(lambda: gh_set(caller(ctx), kind, name, repo, value, env or None))


@when(parsers.parse('gh_api asks "{method}" "{path}" as "{operation}"'))
def asks_as(ctx, method, path, operation):
    ctx.attempt(lambda: gh_api(caller(ctx), method, path, operation=operation))


@when(parsers.parse('gh_set sets the {kind} "{name}" of the organization "{org}" to "{value}"'))
def sets_org(ctx, kind, name, org, value):
    ctx.attempt(lambda: gh_set(caller(ctx), kind, name, None, value, org=org))


@when(parsers.parse('gh_set seals the secret "{name}" of the organization "{org}" with "{value}"'))
def seals(ctx, name, org, value):
    ctx.attempt(lambda: gh_set(caller(ctx), "secret", name, None, value, org=org, store=False))


@when(parsers.parse("gh_set is given {given}"))
def given_to_set(ctx, given):
    ctx.attempt(lambda: gh_set(caller(ctx), name="A", value="hunter2hunter2", **json.loads(given)))
