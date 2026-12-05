"""The net.exit client, with a tailscale of the scenario's own; its fake, in memory."""

from __future__ import annotations

import json
import os
from dataclasses import asdict

from pytest_bdd import given, parsers, scenarios, when

from integrations.calls import Caller, Network, Request
from integrations.clients.exit import Exits, FakeExit

from .providers import records

scenarios("exit.feature")


def _program(ctx, monkeypatch, name, body):
    folder = ctx.directory / "bin"
    folder.mkdir(exist_ok=True)
    file = folder / name
    file.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    file.chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([str(folder), "/usr/bin:/bin"]))


@given(parsers.parse('tailscale says this machine is "{state}" with the peer:'))
def says(ctx, monkeypatch, state, docstring):
    status = {"BackendState": state, "Peer": {"nodekey:1": json.loads(docstring)}}
    (ctx.directory / "status.json").write_text(json.dumps(status), encoding="utf-8")
    _program(ctx, monkeypatch, "tailscale", f'cat "{ctx.directory / "status.json"}"')


@given(parsers.parse('tailscale says this machine is "{state}" with the peers:'))
def says_peers(ctx, monkeypatch, state, docstring):
    peers = {f"nodekey:{i}": p for i, p in enumerate(json.loads(docstring))}
    (ctx.directory / "status.json").write_text(json.dumps({"BackendState": state, "Peer": peers}), encoding="utf-8")
    _program(ctx, monkeypatch, "tailscale", f'cat "{ctx.directory / "status.json"}"')


@given(parsers.parse('a program "{name}" that runs:'))
def a_program(ctx, monkeypatch, name, docstring):
    _program(ctx, monkeypatch, name, docstring)


@given("no program is installed")
def none_installed(ctx, monkeypatch):
    monkeypatch.setenv("PATH", str(ctx.directory / "nothing"))


def caller(ctx) -> Caller:
    return Caller("a-repo", "web", sink=records(ctx), sleep=lambda _: None)


@when(parsers.parse('the egress through "{node}" is asked for'))
def asked(ctx, node):
    ctx.attempt(lambda: asdict(Exits(caller(ctx)).egress(node)))


@when("the plugin is checked")
def checked(ctx):
    ctx.attempt(lambda: asdict(Exits(caller(ctx)).check()))


@when(parsers.parse('a request to "{url}" goes through the proxy "{proxy}"'))
def through_proxy(ctx, url, proxy):
    ctx.attempt(lambda: asdict(Network().send(Request("HEAD", url, proxy=proxy), 5)))


@when(parsers.parse('the fake is asked for the egress through "{node}", which it may use'))
def fake_asked(ctx, node):
    ctx.attempt(lambda: asdict(FakeExit({"home-node": None}).egress(node)))
