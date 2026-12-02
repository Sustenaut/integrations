"""Programs through the Caller, and integrations-shim: programs.feature, which
clients/js/test/programs.steps.mjs runs too."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from integrations.calls import Caller, ProgramResult, Programs, program_request
from integrations.registry import reads_input
from integrations.transports import Cassette, Faulty, Recorder, child_reports
from pubtest.core import dig, same
from pytest_bdd import given, parsers, scenarios, then, when

from .providers import records

scenarios("programs.feature")

SHIM = "import sys; from integrations.shim import main; sys.exit(main())"
SYSTEM = "/usr/bin:/bin"


def path_of(ctx, monkeypatch) -> None:
    """PATH: the shims, when there are some, the scenario's programs, then the system's."""
    shims, programs = ctx.directory / "shims", ctx.directory / "bin"
    monkeypatch.setenv("PATH", os.pathsep.join([*([str(shims)] if shims.is_dir() else []), str(programs), SYSTEM]))
    monkeypatch.chdir(ctx.directory)


def script(file: Path, text: str) -> None:
    file.parent.mkdir(exist_ok=True)
    file.write_text(text, encoding="utf-8")
    file.chmod(0o755)


@given(parsers.parse('a program "{name}" that runs:'))
def a_program(ctx, monkeypatch, name, docstring):
    script(ctx.directory / "bin" / name, f"#!/bin/sh\n{docstring}\n")
    path_of(ctx, monkeypatch)


@given("no program is installed")
def no_program(ctx, monkeypatch):
    (ctx.directory / "bin").mkdir()
    monkeypatch.setenv("PATH", str(ctx.directory / "bin"))


@given(parsers.parse('the shims of "{names}" are first on PATH'))
def shims_on_path(ctx, monkeypatch, names):
    """As a harness links them: integrations-shim, under each program's name."""
    shim = ctx.directory / "lib" / "integrations-shim"
    script(shim, f"#!{sys.executable}\n{SHIM}\n")
    (ctx.directory / "shims").mkdir()
    for name in [*names.split(","), "integrations-shim"]:
        (ctx.directory / "shims" / name).symlink_to(shim)
    path_of(ctx, monkeypatch)


@given(parsers.parse('the environment sets "{name}" to "{path}" in the scratch directory'))
def environment_path(ctx, monkeypatch, name, path):
    monkeypatch.setenv(name, str(ctx.directory / path))


@given(parsers.parse('the scenario\'s processes share the directory "{path}"'))
def share(ctx, monkeypatch, path):
    (ctx.directory / path).mkdir()
    monkeypatch.setenv("INTEGRATIONS_SHARED", str(ctx.directory / path))


@given("the faults of the scenario's processes are:")
def faults_are(monkeypatch, docstring):
    monkeypatch.setenv("INTEGRATIONS_FAULTS", docstring)


def write_cassette(ctx, path, calls) -> None:
    data = {"format": "integrations.cassette/1", "scenario": "programs", "baseline": None,
            "current": {"recorded": {}, "volatile": {}, "calls": calls}}
    (ctx.directory / path).write_text(json.dumps(data), encoding="utf-8")


@given(parsers.parse('a cassette "{path}" of no calls'))
def empty_cassette(ctx, path):
    write_cassette(ctx, path, [])


@given(parsers.parse('a cassette "{path}" of the calls:'))
def cassette_of(ctx, path, datatable):
    rows = [dict(zip(datatable[0], row, strict=True)) for row in datatable[1:]]
    write_cassette(ctx, path, [
        {"kind": "program", "plugin": "github.repo-ops", "operation": row["operation"], "elapsed_ms": 1,
         "request": {"argv": row["argv"].split(), "input": None, "env": {}},
         "result": {"exit": int(row["exit"]), "stdout": {"text": row["stdout"] and row["stdout"] + "\n"},
                    "stderr": {"text": row["stderr"] and row["stderr"] + "\n"}}} for row in rows])


@given("a program that never finishes, each try taking all the time it is given")
def never_finishes(ctx):
    ctx.now, ctx.given = 0.0, []

    class Stuck:
        def run(self, request, timeout):
            ctx.given.append(timeout)
            ctx.now += timeout
            return ProgramResult(None, error="timeout")

    ctx.transport = Stuck()


def caller_of(ctx, **extra) -> Caller:
    if getattr(ctx, "transport", None) is not None:
        extra = {"transport": ctx.transport, "clock": lambda: ctx.now, **extra}
    return Caller("a-repo", "web", sink=records(ctx), sleep=lambda _: None, new_id=lambda: "id-1",
                  random=lambda: 0.0, **extra)


def shown(result: ProgramResult) -> dict:
    return {"exit": result.exit, "stdout": result.text().strip(), "stderr": result.error_text().strip(),
            "error": result.error}


@when(parsers.parse('a caller runs "{plugin}" "{operation}" as "{argv}"'))
def caller_runs(ctx, plugin, operation, argv):
    ctx.attempt(lambda: shown(caller_of(ctx).run(plugin, operation, argv.split())))


@when(parsers.parse('a caller runs "{plugin}" "{operation}" as "{argv}", with the input "{text}"'))
def caller_runs_input(ctx, plugin, operation, argv, text):
    ctx.attempt(lambda: shown(caller_of(ctx).run(plugin, operation, argv.split(), input=text)))


@when(parsers.parse('a caller runs "{plugin}" "{operation}" as "{argv}", refused when it says "{key}" is false'))
def caller_runs_refused(ctx, plugin, operation, argv, key):
    ctx.attempt(lambda: shown(caller_of(ctx).run(plugin, operation, argv.split(),
                                                 refused=lambda r: r.json()[key] is False)))


@when(parsers.parse('a caller whose transport runs no programs runs "{plugin}" "{operation}" as "{argv}"'))
def caller_without_run(ctx, plugin, operation, argv):
    class Sends:
        def send(self, request, timeout):
            raise AssertionError("nothing is sent")

    ctx.attempt(lambda: caller_of(ctx, transport=Sends()).run(plugin, operation, argv.split()))


@when(parsers.parse('the program "{argv}" is run for at most {seconds:g} seconds'))
def program_run_for(ctx, argv, seconds):
    ctx.attempt(lambda: shown(Programs().run(program_request(argv.split())[0], seconds)))


@when(parsers.parse('"{first}" and "{second}" are recorded to "{path}"'))
def recorded_to(ctx, first, second, path):
    def record():
        recorder = Recorder(Programs(), ctx.directory / path)
        caller = caller_of(ctx, transport=recorder)
        for argv in (first.split(), second.split()):
            caller.run("local.tools", program_request(argv)[0].operation, argv)
        recorder.save()
    ctx.attempt(record)


@when(parsers.parse('"{value}" is recorded as a secret, then a caller runs "{argv}"'))
def recorded_then(ctx, value, argv):
    def both():
        caller = caller_of(ctx, transport=Faulty(Recorder(Programs(), ctx.directory / "c.json"), []))
        caller.run("github.repo-ops", "secret-set", ["gh", "secret", "set", "A"], input=value)
        return shown(caller.run("github.repo-ops", "release-read", argv.split()))
    ctx.attempt(both)


def in_shell(ctx, command: str, text: str | None = None) -> dict:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run(["/bin/sh", "-c", command], cwd=ctx.directory, env=env, capture_output=True, text=True,
                          input=text, check=False)
    return {"exit": done.returncode, "stdout": done.stdout.strip(), "stderr": done.stderr.strip()}


@when(parsers.parse('the shell runs "{command}"'))
def the_shell_runs(ctx, command):
    ctx.attempt(lambda: in_shell(ctx, command))


@when(parsers.parse('I ask which HTTP call "{argv}" is'))
def ask_http(ctx, argv):
    from integrations.transports import program_http  # noqa: PLC0415

    def which():
        found = program_http(argv.split())
        return "none" if found is None else " ".join(p for p in found if p)
    ctx.attempt(which)


@when(parsers.parse('I ask whether "{argv}" reads standard input'))
def ask_reads(ctx, argv):
    ctx.attempt(lambda: reads_input(argv.split()))


@when(parsers.parse('"{value}" is set as a secret through a quiet shim, then the shell runs "{command}"'))
def secret_then(ctx, value, command):
    def both():
        loud, quiet = ctx.directory / "bin" / "gh", ctx.directory / "bin" / "quiet"
        text = loud.read_text()
        loud.write_text(quiet.read_text())
        first = in_shell(ctx, "gh secret set A", value)
        assert first["exit"] == 0, first
        loud.write_text(text)
        return in_shell(ctx, command)
    ctx.attempt(both)


@when(parsers.parse('I close the cassette "{path}" with its programs\' reports'))
def close_with_reports(ctx, path):
    file = ctx.directory / path
    ctx.attempt(lambda: Cassette(file, mode="replay").close(child_reports(), str(file)))


@then("the program's call records are:")
def program_records(ctx, datatable):
    kept = records(ctx).records
    assert len(kept) == len(datatable) - 1, kept
    for record, row in zip(kept, datatable[1:], strict=True):
        for key, cell in zip(datatable[0], row, strict=True):
            assert same(dig(record, key), cell), f"a record's {key} is {dig(record, key)!r}, not {cell}"


@then(parsers.parse('the tries were given "{seconds:g}" seconds, "{count:d}" at most'))
def tries_given(ctx, seconds, count):
    assert ctx.given and ctx.given[0] == seconds and len(ctx.given) <= count, ctx.given


@then(parsers.parse('the cassette "{path}" has {count:d} calls'))
def cassette_has(ctx, path, count):
    calls = json.loads((ctx.directory / path).read_text(encoding="utf-8"))["current"]["calls"]
    assert len(calls) == count, calls


@then(parsers.parse("the shims reported {sent:d} calls sent and {answered:d} answered"))
def shims_reported(ctx, sent, answered):
    """One report a process, counted once whoever writes it: the shim, or pubtest's own hook."""
    reports = {r["pid"]: r for r in child_reports()}.values()
    assert (sum(r["sent"] for r in reports), sum(r["answered"] for r in reports)) == (sent, answered), list(reports)


@then(parsers.parse('no file in "{path}" holds "{text}"'))
def no_file_holds(ctx, path, text):
    files = list((ctx.directory / path).iterdir())
    assert files and not [f for f in files if text in f.read_text(encoding="utf-8")], files
