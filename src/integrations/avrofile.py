"""Call records as an Avro file. The same records always give the same bytes, so
storing or loading a file twice is harmless. A sender's report for the cycle travels in
the file's metadata, and becomes a row of the status table."""

from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import datetime, timezone

import fastavro

SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "call", "fields": [
        {"name": "at", "type": {"type": "long", "logicalType": "timestamp-micros"}},
        {"name": "repo", "type": "string"},
        {"name": "app", "type": "string"},
        {"name": "plugin", "type": "string"},
        {"name": "operation", "type": "string"},
        {"name": "request_id", "type": "string"},
        {"name": "latency_ms", "type": "long"},
        {"name": "status", "type": ["null", "long"]},
        {"name": "outcome", "type": "string"},
        {"name": "retries", "type": "long"},
        {"name": "bytes_in", "type": "long"},
        {"name": "bytes_out", "type": "long"},
        {"name": "mode", "type": "string"},
        {"name": "route", "type": "string"},
    ]})


_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_STATUS_KEY = "integrations.status"
_TIME = {"type": "long", "logicalType": "timestamp-micros"}


def _optional(name: str, kind: str) -> dict:
    return {"name": name, "type": ["null", kind], "default": None}


STATUS_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "status", "fields": [
        {"name": "at", "type": _TIME},
        {"name": "kind", "type": "string"},
        {"name": "sender", "type": "string"},
        {"name": "version", "type": "string"},
        {"name": "cycle_start", "type": _TIME},
        {"name": "cycle_end", "type": _TIME},
        *[_optional(name, "long") for name in (
            "calls", "drops", "buffer_size", "storage_failures", "loaded_files", "rejected_now", "inbox_files",
            "inbox_bytes", "inbox_oldest_seconds", "rejected_files", "rejected_oldest_seconds", "jobs_today",
            "status_jobs_today", "page_count", "page_ms_low", "page_ms_median", "page_ms_high")],
        *[_optional(name, "boolean") for name in ("storage_ok", "inbox_more", "rejected_more", "cold_start")],
        _optional("problems", "string"),
    ]})


def timestamp(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime(_FORMAT)


def _time(text: str) -> datetime:
    return datetime.strptime(text, _FORMAT).replace(tzinfo=timezone.utc)


def _row(record: dict) -> dict:
    return {**record, "at": _time(record["at"])}


def file_name(seconds: float, sender: str, data: bytes) -> str:
    """Where a file goes in a buffer: named for when, who, and what is in it."""
    moment = datetime.fromtimestamp(seconds, timezone.utc)
    who = re.sub(r"[^A-Za-z0-9.-]", "-", sender)
    return (f"inbox/calls/{moment:%Y-%m-%d}/{moment:%H%M%S}-{who}-"
            f"{hashlib.sha256(data).hexdigest()[:16]}.avro")


def encode(records: list[dict], status: dict | None = None) -> bytes:
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, records))).encode()).digest()[:16]
    fastavro.writer(out, SCHEMA, [_row(r) for r in records], codec="deflate", sync_marker=marker,
                    metadata={"integrations.schema": "call-record",
                              **({_STATUS_KEY: json.dumps(status, sort_keys=True)} if status else {})})
    return out.getvalue()


def encode_status(rows: list[dict]) -> bytes:
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, STATUS_SCHEMA, [
        {**row, "at": _time(row["at"]), "cycle_start": _time(row["cycle_start"]), "cycle_end": _time(row["cycle_end"])}
        for row in rows], codec="deflate", sync_marker=marker)
    return out.getvalue()


def file_status(data: bytes) -> dict | None:
    """The sender's report in a file, if it has one."""
    text = fastavro.reader(io.BytesIO(data)).metadata.get(_STATUS_KEY)
    return json.loads(text) if text else None


def decode(data: bytes) -> list[dict]:
    rows = []
    for row in fastavro.reader(io.BytesIO(data)):
        rows.append({**row, "at": row["at"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return rows


# Observability's signals, as its evaluator writes them to the signals tenant: the
# columns of observability.signals, evidence a string BigQuery loads as JSON.
SIGNAL_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "signal", "fields": [
        {"name": "rule_id", "type": "string"},
        {"name": "rule_version", "type": "string"},
        {"name": "subject", "type": "string"},
        {"name": "severity", "type": "string"},
        {"name": "started_at", "type": _TIME},
        {"name": "ended_at", "type": ["null", _TIME], "default": None},
        {"name": "evidence", "type": {"type": "string", "sqlType": "JSON"}},
        {"name": "emitted_at", "type": _TIME},
    ]})


def encode_signals(rows: list[dict]) -> bytes:
    """Signals as one file to load; the same signals always give the same bytes."""
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, SIGNAL_SCHEMA, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def decode_signals(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data)))


# The convergence engine's facts, as it writes them to the need-states tenant: one row per
# need per walk, the columns of convergence.need_states, for observability's need_drift rule.
NEED_STATE_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "need_state", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "repository", "type": "string"},
        {"name": "unit", "type": "string"},
        {"name": "need", "type": "string"},
        {"name": "type", "type": "string"},
        {"name": "name", "type": "string"},
        {"name": "grade", "type": "string"},
        {"name": "state", "type": "string"},
        {"name": "walked_from", "type": "string"},
        {"name": "walk_started_at", "type": _TIME},
    ]})


def encode_need_states(rows: list[dict]) -> bytes:
    """Need states as one file to load; the same rows always give the same bytes."""
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, NEED_STATE_SCHEMA, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def decode_need_states(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), NEED_STATE_SCHEMA))


# The convergence engine's fleet runs, as it writes them to the fleet-runs tenant: a `look`
# row per declared run every 30 minutes (the time it will start next, and the fleet-runs.json
# commit it read), and a `start` row each
# time one of its starts changes state (dispatched, not-started, skipped, lost, then GitHub's
# own states), with why; the columns of convergence.fleet_runs, for observability's
# fleet_run_silent and fleet_run_unstarted rules. slot is empty for a change or a person.
FLEET_RUN_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "fleet_run", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "kind", "type": "string"},
        {"name": "run", "type": "string"},
        {"name": "workflow", "type": "string"},
        {"name": "state_repository", "type": "string"},
        {"name": "state_commit", "type": "string"},
        {"name": "slot", "type": ["null", _TIME]},
        {"name": "late_after_minutes", "type": "long"},
        {"name": "start_kind", "type": "string"},
        {"name": "state", "type": "string"},
        {"name": "why", "type": "string"},
        {"name": "github_run", "type": "long"},
        {"name": "by", "type": "string"},
    ]})


def encode_fleet_runs(rows: list[dict]) -> bytes:
    """Fleet runs as one file to load; the same rows always give the same bytes."""
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, FLEET_RUN_SCHEMA, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def decode_fleet_runs(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), FLEET_RUN_SCHEMA))


# The platform's checks of each repository against pubrules, as release-controlplane's nightly
# writes them to the pubrules-checks tenant: one row per repository per check per night,
# passes as well as failures, the columns of platform.pubrules_checks, for observability's
# pubrules_drift rule and for audits.
PUBRULES_CHECK_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "pubrules_check", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "repository", "type": "string"},
        {"name": "check", "type": "string"},
        {"name": "status", "type": "string"},
        {"name": "pinned", "type": "string"},
        {"name": "latest", "type": "string"},
        {"name": "main_commit", "type": "string"},
        {"name": "run_url", "type": "string"},
        {"name": "fix", "type": "string"},
        {"name": "run_started_at", "type": _TIME},
    ]})


def encode_pubrules_checks(rows: list[dict]) -> bytes:
    """pubrules checks as one file to load; the same rows always give the same bytes."""
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, PUBRULES_CHECK_SCHEMA, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def decode_pubrules_checks(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), PUBRULES_CHECK_SCHEMA))


# Each doc's links, night by night, as a content repository's nightly link check (pubrules'
# job-doc-links, `integrations doc-link-checks`) writes them to the doc-link-checks tenant: one
# row per doc and checker, passes too, unchecked where no home node was there to try them
# through; the columns of platform.doc_link_checks, for observability's link_dead and
# links_unchecked rules. findings and notes are a result's lines, joined by newlines.
DOC_LINK_CHECK_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "doc_link_check", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "repository", "type": "string"},
        {"name": "doc", "type": "string"},
        {"name": "checker", "type": "string"},
        {"name": "version", "type": "string"},
        {"name": "status", "type": "string"},
        {"name": "advisory", "type": "boolean"},
        {"name": "findings", "type": "string"},
        {"name": "notes", "type": "string"},
        {"name": "pubdoc", "type": "string"},
        {"name": "run_url", "type": "string"},
    ]})


def encode_doc_link_checks(rows: list[dict]) -> bytes:
    """Doc link checks as one file to load; the same rows always give the same bytes."""
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, DOC_LINK_CHECK_SCHEMA, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def decode_doc_link_checks(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), DOC_LINK_CHECK_SCHEMA))


def _nullable(avro_type) -> list:
    return ["null", avro_type]


# CI's finished jobs, as the ci-jobs poller writes them to the ci-usage tenant: one row
# per GitHub Actions job of each repository on the board, once it has completed, the
# columns of platform.ci_jobs.
CI_JOB_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "ci_job", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "job_id", "type": "long"},
        {"name": "run_id", "type": "long"},
        {"name": "run_attempt", "type": "long"},
        {"name": "repository", "type": "string"},
        {"name": "workflow", "type": "string"},
        {"name": "job_name", "type": "string"},
        {"name": "event", "type": "string"},
        {"name": "head_branch", "type": _nullable("string"), "default": None},
        {"name": "labels", "type": {"type": "array", "items": "string"}},
        {"name": "runner_name", "type": _nullable("string"), "default": None},
        {"name": "runner_group", "type": _nullable("string"), "default": None},
        {"name": "created_at", "type": _TIME},
        {"name": "started_at", "type": _nullable(_TIME), "default": None},
        {"name": "completed_at", "type": _TIME},
        {"name": "wait_seconds", "type": _nullable("long"), "default": None},
        {"name": "run_seconds", "type": _nullable("long"), "default": None},
        {"name": "conclusion", "type": _nullable("string"), "default": None},
    ]})

_USAGE_NUMBERS = ("cpu_millicores", "memory_bytes", "cpu_capacity_millicores", "memory_capacity_bytes",
                  "cpu_requests_millicores", "memory_requests_bytes", "quota_cpu_used", "quota_cpu_hard",
                  "quota_memory_used", "quota_memory_hard", "runners_running", "runners_pending", "runners_max",
                  "runner_memory_peak_bytes", "dind_memory_peak_bytes")

# The k3s server's usage, as the sampler beside the runners writes it to the ci-usage
# tenant every two minutes: node, namespace, ci and runner rows, the columns of
# platform.cluster_usage.
CLUSTER_USAGE_SCHEMA = fastavro.parse_schema({
    "type": "record", "name": "cluster_usage", "fields": [
        {"name": "observed_at", "type": _TIME},
        {"name": "kind", "type": "string"},
        {"name": "node", "type": _nullable("string"), "default": None},
        {"name": "namespace", "type": _nullable("string"), "default": None},
        {"name": "runner_name", "type": _nullable("string"), "default": None},
        *({"name": name, "type": _nullable("long"), "default": None} for name in _USAGE_NUMBERS),
    ]})


def _encode(schema, rows: list[dict]) -> bytes:
    out = io.BytesIO()
    marker = hashlib.sha256(repr(sorted(map(repr, rows))).encode()).digest()[:16]
    fastavro.writer(out, schema, rows, codec="deflate", sync_marker=marker)
    return out.getvalue()


def encode_ci_jobs(rows: list[dict]) -> bytes:
    """Finished jobs as one file to load; the same rows always give the same bytes."""
    return _encode(CI_JOB_SCHEMA, rows)


def decode_ci_jobs(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), CI_JOB_SCHEMA))


def encode_cluster_usage(rows: list[dict]) -> bytes:
    """One sample as one file to load; the same rows always give the same bytes."""
    return _encode(CLUSTER_USAGE_SCHEMA, rows)


def decode_cluster_usage(data: bytes) -> list[dict]:
    return list(fastavro.reader(io.BytesIO(data), CLUSTER_USAGE_SCHEMA))
