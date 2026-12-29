"""Steps for the reader of which programs a file starts."""

from __future__ import annotations

from pytest_bdd import parsers, scenarios, when

from integrations.program_runs import starts

scenarios("../features/program-starts.feature")


@when(parsers.parse('I read which programs this "{suffix}" text starts:'))
def read_starts(ctx, suffix, docstring):
    text = docstring.replace("\\n", "\n")
    ctx.attempt(lambda: [start.program for start in starts(f"src/a{suffix}", text)])
