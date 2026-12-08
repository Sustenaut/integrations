"""What the CronJobs run: `integrations ci-usage jobs` and `integrations ci-usage cluster`.
Settings come from the environment, the reader app's id, key and installation id from
files in a mounted Secret, never the command line.

CI_USAGE_STORAGE_URL         storage (https://storage.sustenaut.eu)
CI_USAGE_STORAGE_TOKEN_FILE  the pod's projected token for it
CI_JOBS_APP_DIR              the reader app's app-id, app-key and installation-id files
CI_JOBS_STATE                OWNER/REPO:PATH of the state.json whose board --except-board leaves out
CI_JOBS_LOOKBACK_DAYS        how many days a pass lists again, for re-runs of older runs (3)
CI_USAGE_CGROUPS             where the node's /sys/fs/cgroup is mounted

With CALL_LOG_METRIC_SECONDS, `jobs` writes its heartbeat metric (integrations.heartbeat) once
a pass has finished, as the sender `ci-jobs` of the project integrations: so a poller that
fails or stops goes silent. Its credential is CALL_LOG_METRIC_CREDENTIAL_FILE's. A CronJob's
process runs once, so the library's own thread never beats in it.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from typing import Callable

from ..calls import Caller, Network, StdoutSink

BUFFER_TENANT = "ci-usage"
STATE_TENANT = "ci-jobs"
# The poller's sender, as release-state's SLA block names it: the CronJob's name, not its
# pods', whose names carry a schedule number heartbeat.sender_of would keep.
SENDER = "ci-jobs"
OWN_DATASET = "calls_integrations"


def beat_after(work: Callable[[], int], heartbeat: Callable[[], object]) -> int:
    """`work`, then one heartbeat if there is one (CALL_LOG_METRIC_SECONDS) and the work
    finished: a pass that fails leaves no beat. The heartbeat is made only then, so a
    heartbeat set up wrong (a credential that can't be read) never stops a pass: it is a
    missed beat, said in the log, as a beat that doesn't go is."""
    code = work()
    if code != 0:
        return code
    try:
        metric = heartbeat()
    except ValueError as e:
        print(f"integrations: the heartbeat of {SENDER} didn't go: {e}", file=sys.stderr, flush=True)
        return code
    if metric is not None:
        metric.beat()
    return code


def _storage(caller: Caller, tenant: str):
    from ..clients.storage import Storage  # noqa: PLC0415

    return Storage(caller, tenant, base_url=os.environ.get("CI_USAGE_STORAGE_URL", "https://storage.sustenaut.eu"),
                   token_file=Path(os.environ.get("CI_USAGE_STORAGE_TOKEN_FILE",
                                                  "/var/run/secrets/storage.sustenaut.eu/token")))


def jobs(since_days: int | None, except_board: bool = False) -> int:  # pragma: no cover - the pod's wiring, with real keys
    from ..clients.github_app_token import AppToken  # noqa: PLC0415
    from .jobs import GitHub, Poller, board, installed, lookback_days  # noqa: PLC0415

    caller = Caller("integrations", "ci-jobs", sink=StdoutSink())
    app = Path(os.environ.get("CI_JOBS_APP_DIR", "/etc/ci-jobs-app"))

    def read(name: str) -> str:
        return (app / name).read_text(encoding="utf-8").strip()

    github = GitHub(caller, AppToken(caller, read("app-id"), read("app-key"), read("installation-id")))
    repositories = installed(github)
    if except_board:
        # A backfill of the repositories an earlier one, which read the board's alone, missed.
        repository, _, path = os.environ.get("CI_JOBS_STATE", "Sustenaut/release-state:state.json").partition(":")
        on_board = set(board(json.loads(github.file(repository, path))))
        repositories = [r for r in repositories if r not in on_board]
    storage = _storage(caller, BUFFER_TENANT)
    from ..heartbeat import from_environment  # noqa: PLC0415

    def work() -> int:
        Poller(github, storage.for_tenant(STATE_TENANT), storage, repositories,
               lookback_days=lookback_days(os.environ)).poll(since_days)
        return 0
    return beat_after(work, lambda: from_environment([OWN_DATASET], SENDER, Network(), start=False))


def cluster() -> int:  # pragma: no cover - the pod's wiring, in the cluster
    from .cluster import Cgroups, Kube, Sampler  # noqa: PLC0415

    caller = Caller("integrations", "ci-usage", sink=StdoutSink())
    cgroups = Cgroups(Path(os.environ.get("CI_USAGE_CGROUPS", "/host/sys/fs/cgroup")))
    Sampler(Kube(), cgroups, _storage(caller, BUFFER_TENANT)).sample()
    return 0
