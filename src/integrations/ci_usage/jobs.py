"""The ci-jobs poller: each finished GitHub Actions job of every repository the release
reader app's installation sees, archived ones aside, as one row of platform.ci_jobs, written
once. Not the release board's: what CI waits for is every repository's, on the board or not.

Every thirty minutes (k8s/ci-jobs.yaml) it lists each repository's runs created in the last
LOOKBACK_DAYS (CI_JOBS_LOOKBACK_DAYS), day by day, whole UTC days (GitHub answers at most
1,000 runs to one query), and reads the jobs of each run it hasn't finished with: a run is finished with once it has completed and
every job of it is written, until it changes again (a re-run). A job is written once it has
completed. GitHub's list of runs filters only by when a run was created, so the look back
is what catches a re-run of a run some days old.

A repository's day that hasn't changed since the last pass costs nothing: the listing
is asked with the ETag that pass got (If-None-Match), and GitHub's 304 counts against no
rate limit, so a pass spends the installation's calls only on days with new or changed
runs. A day of more than one page is always listed in full.

Its state is a head in the ci-jobs tenant: the job ids it has written, the runs it has
finished with and each repository's day's ETag, within the look back. It saves it after writing the rows, so a pod stopped
in between writes those rows again, with the same job_id: a reader keeps one row per job_id.
The head moves with If-Match, so of two runs at once only one saves.

It reads as the GitHub App "Sustenaut release reader" (actions and contents: read),
whose id, key and installation id are files in a mounted Secret, and writes to storage as
its pod's service account (k8s:integrations/ci-jobs). It prints counts only: the rows name
private repositories.
"""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import quote

from ..avrofile import encode_ci_jobs
from ..calls import Caller, Refused, Request
from . import place

PLUGIN, OPERATION = "github.board-read", "read"
API = "https://api.github.com"
FOLDER = "inbox/ci-jobs/"
HEAD = "written"
LOOKBACK_DAYS = 3
LOOKBACK_VARIABLE = "CI_JOBS_LOOKBACK_DAYS"
PER_PAGE = 100
RATE_LIMIT_WAITS = 60
SAVE_TRIES = 5
# An answer GitHub said hasn't changed since the ETag it was asked with.
NOT_MODIFIED = object()


def lookback_days(environ) -> int:
    """CI_JOBS_LOOKBACK_DAYS: how many days a pass lists again, for re-runs of older runs,
    1 to 90; unset or empty, LOOKBACK_DAYS."""
    text = (environ.get(LOOKBACK_VARIABLE) or "").strip()
    if not text:
        return LOOKBACK_DAYS
    if not text.isdigit() or not 1 <= int(text) <= 90:
        raise ValueError(f"{LOOKBACK_VARIABLE} is a whole number of days, 1 to 90, not {text!r}")
    return int(text)


def when(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


def stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class GitHub:
    """GitHub's REST API, as the reader app: one call each, through the caller."""

    def __init__(self, caller: Caller, token: Callable[[], str], *, sleep: Callable[[float], None] = time.sleep):
        self.caller, self.token, self.sleep = caller, token, sleep

    def get(self, path: str) -> Any:
        """One answer. A rate limit is waited out, a minute at a time, up to an hour: the
        installation's 5,000 calls an hour are the backfill's pace, not a failure."""
        return self.get_if(path, None)[0]

    def get_if(self, path: str, etag: str | None) -> tuple[Any, str | None]:
        """An answer and its ETag; with `etag`, asked if it changed, and (NOT_MODIFIED, etag)
        when it hasn't (304), which counts against no rate limit."""
        headers = {"Authorization": f"Bearer {self.token()}", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if etag:
            headers["If-None-Match"] = etag
        for _ in range(RATE_LIMIT_WAITS + 1):
            response = self.caller.call(PLUGIN, OPERATION, Request("GET", f"{API}{path}", {
                **headers, "Authorization": f"Bearer {self.token()}"}))
            if etag and response.status == 304:
                return NOT_MODIFIED, etag
            if response.ok:
                return response.json(), response.etag
            if response.status not in (403, 429) or b"rate limit" not in response.body.lower():
                break
            self.sleep(60)
        raise Refused(PLUGIN, OPERATION, f"HTTP {response.status} for {path.split('?')[0]}")

    def pages(self, path: str, key: str) -> list[dict]:
        return self.pages_if(path, key, None)[0]

    def pages_if(self, path: str, key: str, etag: str | None) -> tuple[list[dict] | None, str | None]:
        """Every page's items and the first page's ETag, for asking again; with `etag`,
        (None, etag) when the first page hasn't changed. Of more pages than one the ETag
        is None: a later page may change alone."""
        found: list[dict] = []
        page, first = 1, None
        while True:
            separator = "&" if "?" in path else "?"
            answer, tag = self.get_if(f"{path}{separator}per_page={PER_PAGE}&page={page}", etag if page == 1 else None)
            if answer is NOT_MODIFIED:
                return None, etag
            first = tag if page == 1 else None
            items = answer.get(key) or []
            found += items
            if len(items) < PER_PAGE:
                return found, first
            page += 1

    def file(self, repository: str, path: str) -> bytes:
        answer = self.get(f"/repos/{repository}/contents/{quote(path)}")
        return base64.b64decode(answer["content"])


def board(state: dict) -> list[str]:
    """The repositories release-state's state.json puts on the board, OWNER/NAME."""
    return [f"{state['owner']}/{name}" for name, roles in sorted(state["repos"].items()) if roles.get("board")]


def installed(github: GitHub) -> list[str]:
    """Every repository the app's installation sees, OWNER/NAME, archived ones left out:
    they run nothing."""
    return sorted(r["full_name"] for r in github.pages("/installation/repositories", "repositories")
                  if not r.get("archived"))


@dataclass
class State:
    """Which jobs are written, and which runs are finished with (by when they last changed)."""

    written: dict[str, str] = field(default_factory=dict)
    finished: dict[str, str] = field(default_factory=dict)
    # Each repository's day's listing's ETag, "OWNER/NAME|YYYY-MM-DD": what the next pass asks with.
    etags: dict[str, str] = field(default_factory=dict)

    @classmethod
    def decode(cls, data: bytes) -> State:
        given = json.loads(data)
        return cls(dict(given.get("written", {})), dict(given.get("finished", {})), dict(given.get("etags", {})))

    def encode(self) -> bytes:
        kept = {"written": self.written, "finished": self.finished}
        return json.dumps({**kept, **({"etags": self.etags} if self.etags else {})}, sort_keys=True).encode()

    def merge(self, other: State) -> None:
        """What another pass saved, kept beside this one's: a job either wrote is written."""
        self.written = {**other.written, **self.written}
        self.finished = {**other.finished, **self.finished}
        self.etags = {**other.etags, **self.etags}

    def forget_before(self, start: datetime) -> None:
        """Only what the next look back can see again is worth keeping."""
        self.written = {k: v for k, v in self.written.items() if when(v) >= start}
        self.finished = {k: v for k, v in self.finished.items() if when(v.split("|")[0]) >= start}
        first = f"{start:%Y-%m-%d}"
        self.etags = {k: v for k, v in self.etags.items() if k.rsplit("|", 1)[1] >= first}


def row(repository: str, run: dict, job: dict, observed: datetime) -> dict:
    created, started, completed = when(job["created_at"]), when(job.get("started_at")), when(job["completed_at"])
    picked = bool(job.get("runner_name")) and started is not None
    return {
        "observed_at": observed, "job_id": int(job["id"]), "run_id": int(job["run_id"]),
        "run_attempt": int(job.get("run_attempt") or run.get("run_attempt") or 1), "repository": repository,
        "workflow": job.get("workflow_name") or run.get("name") or "", "job_name": job.get("name") or "",
        "event": run.get("event") or "", "head_branch": job.get("head_branch") or run.get("head_branch"),
        "labels": list(job.get("labels") or []), "runner_name": job.get("runner_name") or None,
        "runner_group": job.get("runner_group_name") or None, "created_at": created,
        "started_at": started if picked else None, "completed_at": completed,
        "wait_seconds": max(0, int((started - created).total_seconds())) if picked else None,
        "run_seconds": max(0, int((completed - started).total_seconds())) if picked else None,
        "conclusion": job.get("conclusion"),
    }


def days(start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """The whole UTC days from start's to end's, each [midnight, the next): the same query for
    a day each pass, so its ETag can say it hasn't changed."""
    out = []
    day = start.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    while day < end:
        following = day + timedelta(days=1)
        out.append((day, following))
        day = following
    return out


@dataclass
class Poller:
    github: GitHub
    store: Any  # a Storage of the ci-jobs tenant: get_head, upload_file, move_head
    buffer: Any  # a Storage of the ci-usage tenant: put_buffer
    repositories: list[str]
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    report: Callable[[str], None] = print
    # The days a routine pass lists again (CI_JOBS_LOOKBACK_DAYS); a backfill lists more.
    lookback_days: int = LOOKBACK_DAYS
    # The jobs this pass wrote, older ones too.
    _seen: set[str] = field(default_factory=set, init=False, repr=False)

    def load(self) -> tuple[State, str | None]:
        from ..clients.storage import NotFound  # noqa: PLC0415

        try:
            data, etag = self.store.get_head(HEAD)
        except NotFound:
            return State(), None
        return State.decode(data), etag

    def save(self, state: State, read: str | None, keep_since: datetime | None = None) -> str:
        """Saves it, and gives the head's new hash, for the next save's If-Match. When another
        pass moved the head since it was read (a backfill and the thirty-minute CronJob run side
        by side), storage refuses the move (412): what that pass saved is read back and merged
        in, a job written by either staying written, and the save tried again, SAVE_TRIES
        times in all."""
        from ..clients.storage import StorageError  # noqa: PLC0415

        def prune() -> None:
            # Storage keeps a state file to 1 MiB, and only what the next pass can list again is
            # worth keeping: without this, a 90-day backfill's ids outgrew it (413).
            if keep_since is not None:
                state.forget_before(keep_since)

        for _ in range(SAVE_TRIES - 1):
            prune()
            stored = self.store.upload_file(state.encode(), name="written.json")
            try:
                self.store.move_head(HEAD, stored["id"], if_match=read)
                return stored["id"]
            except StorageError as e:
                if e.status != 412:
                    raise
            theirs, read = self.load()
            state.merge(theirs)
        prune()
        stored = self.store.upload_file(state.encode(), name="written.json")
        self.store.move_head(HEAD, stored["id"], if_match=read)
        return stored["id"]

    def poll(self, since_days: int | None = None) -> int:
        """One pass: the rows of every job finished since it last looked, written as one file
        a day of runs, over the look back (or `since_days`, a backfill's). Returns how many
        rows it wrote."""
        now = self.clock().replace(microsecond=0)
        start = (now - timedelta(days=since_days or self.lookback_days)).replace(microsecond=0)
        state, read = self.load()
        saved = state.encode()
        # What the next pass can list again: runs created in its look back, so jobs that
        # completed since, with a day's margin. A backfill's older ids go as it passes them.
        keep_since = now - timedelta(days=self.lookback_days + 1)
        # Jobs written in this pass, older ones too: a run created at midnight is listed by
        # two days' queries.
        self._seen = set()
        written = 0
        for begin, end in days(start, now + timedelta(seconds=1)):
            rows = [r for repository in self.repositories for r in self._rows(repository, begin, end, state, now)]
            if not rows:
                continue
            data = encode_ci_jobs(rows)
            self.buffer.put_buffer(place(FOLDER, f"ci-jobs-{begin:%Y%m%d}", now, data), data)
            for r in rows:
                state.written[str(r["job_id"])] = stamp(r["completed_at"])
                self._seen.add(str(r["job_id"]))
            written += len(rows)
            # Saved day by day, so a pass stopped partway keeps what it wrote in the look back.
            read = self.save(state, read, keep_since)
            saved = state.encode()
        state.forget_before(keep_since)
        if state.encode() != saved:
            self.save(state, read, keep_since)
        self.report(f"{written} jobs written from {len(self.repositories)} repositories")
        return written

    def _rows(self, repository: str, begin: datetime, end: datetime, state: State, now: datetime) -> list[dict]:
        # The day's last second, so no run of the next day's midnight is listed twice.
        last = end - timedelta(seconds=1)
        key = f"{repository}|{begin:%Y-%m-%d}"
        runs, etag = self.github.pages_if(f"/repos/{repository}/actions/runs?created={stamp(begin)}..{stamp(last)}",
                                          "workflow_runs", state.etags.get(key))
        if runs is None:
            return []
        if etag:
            state.etags[key] = etag
        else:
            state.etags.pop(key, None)
        rows = []
        for run in runs:
            key, changed = str(run["id"]), f"{run.get('created_at')}|{run.get('updated_at')}"
            if state.finished.get(key) == changed:
                continue
            jobs = self.github.pages(f"/repos/{repository}/actions/runs/{run['id']}/jobs?filter=all", "jobs")
            done = [j for j in jobs if j.get("status") == "completed" and j.get("completed_at")]
            rows += [row(repository, run, j, now) for j in done
                     if str(j["id"]) not in state.written and str(j["id"]) not in self._seen]
            if run.get("status") == "completed" and len(done) == len(jobs):
                state.finished[key] = changed
        return rows
