"""integrations-shim: a program's place on PATH while a harness records or replays.

For a program our code runs without a `Caller`: a Rust binary's `Command::new("gh")`, a
Makefile, another tool. A harness links this, under each program's name, in a directory
first on PATH. It reads its own name and arguments, finds the plugin and operation whose
program block they are (`registry.program_call`), and makes the call through
`current_transport()`: replaying, the cassette answers; recording, the real program runs,
found on PATH without the shims. Arguments no plugin declares fail, without running
anything, and so does a shim in live mode: production has none.

Each run is a process of its own, so a scenario's shims share its cassette through
INTEGRATIONS_SHARED (`integrations.transports`). What it replayed goes to
INTEGRATIONS_CASSETTE_REPORT as it ends.
"""

from __future__ import annotations

import os
import stat
import sys

from .calls import SHIM, POLICIES, ProgramResult, SecretInArgv, UndeclaredProgram, program_request
from .registry import program_name, programs, reads_input
from .transports import (CannotNarrow, CassettePathError, FaultCannotApply, ModeError, NoSnapshot, OutsideTestOrg,
                         check_mode, current_transport, secrets_of, write_report)

# What a shell and `timeout` exit with for a program that is not there, or took too long.
NOT_INSTALLED, TIMED_OUT = 127, 124
# A call the harness refuses: not declared, not recorded, or no harness at all (sysexits' EX_SOFTWARE).
REFUSED = 70


def piped(argv: list[str]) -> bytes | None:
    """What standard input holds, when this run reads it (`reads_input`) and it is a pipe
    or a file; a terminal or a device (/dev/null) is not waited for. One that reads none
    leaves a pipe alone, which its caller may never close."""
    if not reads_input(argv):
        return None
    try:
        mode = os.fstat(sys.stdin.fileno()).st_mode
    except (AttributeError, OSError, ValueError):
        return None
    if not (stat.S_ISFIFO(mode) or stat.S_ISREG(mode) or stat.S_ISSOCK(mode)):
        return None
    return sys.stdin.buffer.read() or None


def answered(argv: list[str]) -> ProgramResult:
    if check_mode() == "live":
        raise ModeError("only a test harness installs the shims, and this process is in no harness's mode")
    transport = current_transport()
    request, row = program_request(argv, input=piped(argv), known=secrets_of(transport))
    registered = programs()[request.name][1]["registered"][request.operation]
    return transport.run(request, row["timeout"] or POLICIES[registered["class"]].timeout)


def main(argv: list[str] | None = None) -> int:
    argv = [program_name(sys.argv[0]), *sys.argv[1:]] if argv is None else argv
    if argv[0] == SHIM:
        print(f"{SHIM} is run under a program's name, which a test harness links it as", file=sys.stderr)
        return REFUSED
    try:
        result = answered(argv)
    except (UndeclaredProgram, SecretInArgv, NoSnapshot, ModeError, CassettePathError, FaultCannotApply, CannotNarrow,
            OutsideTestOrg, OSError) as e:
        print(f"integrations-shim: {argv[0]}: {e}", file=sys.stderr)
        return REFUSED
    finally:
        write_report()
    sys.stdout.buffer.write(result.stdout)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(result.stderr)
    if result.exit is None:
        print(f"{argv[0]}: {result.error}", file=sys.stderr)
        return TIMED_OUT if result.error == "timeout" else NOT_INSTALLED
    return result.exit if result.exit >= 0 else 128 - result.exit
