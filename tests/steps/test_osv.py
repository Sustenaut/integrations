"""The OSV client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

import json

from pytest_bdd import parsers, scenarios, then, when

from integrations.clients.osv import Advisory, FakeOsv, Osv

from .providers import caller

scenarios("osv.feature")


@when(parsers.re(r'OSV is asked about "(?P<ecosystem>[^"]+)" "(?P<name>[^"]+)" "(?P<version>[^"]+)"'))
def asked(ctx, ecosystem, name, version):
    ctx.attempt(lambda: Osv(caller(ctx)).advisories([(ecosystem, name, version)]))


@when(parsers.parse('OSV is asked about both "{e1}" "{n1}" "{v1}" and "{e2}" "{n2}" "{v2}"'))
def asked_two(ctx, e1, n1, v1, e2, n2, v2):
    ctx.attempt(lambda: Osv(caller(ctx)).advisories([(e1, n1, v1), (e2, n2, v2)]))


@when(parsers.parse('the fake is asked about "{ecosystem}" "{name}" "{version}", knowing {vid} affects it'))
def fake(ctx, ecosystem, name, version, vid):
    known = Advisory(vid, ecosystem, name, ({"introduced": "0", "fixed": "99"},), "ghsa-reviewed")
    ctx.attempt(lambda: FakeOsv([known], {(ecosystem, name): {version}}).advisories([(ecosystem, name, version)]))


@when(parsers.parse('OSV is asked which of "{ids}" were withdrawn'))
def asked_withdrawn(ctx, ids):
    ctx.attempt(lambda: Osv(caller(ctx)).withdrawn([i.strip() for i in ids.split(",")]))


@when(parsers.parse('the fake is asked which of "{ids}" were withdrawn, knowing {vid} was'))
def fake_withdrawn(ctx, ids, vid):
    fake = FakeOsv(gone={vid: "2026-12-12T08:00:00Z"})
    ctx.attempt(lambda: fake.withdrawn([i.strip() for i in ids.split(",")]))


@then("the withdrawn advisories are:")
def withdrawn_are(ctx, docstring):
    assert ctx.refused is None, f"refused: {ctx.refused}"
    assert ctx.result == json.loads(docstring), f"got {json.dumps(ctx.result)}"


@then(parsers.parse('the one advisory was withdrawn at "{when}"'))
def withdrawn_at(ctx, when):
    assert _one(ctx).withdrawn == when, f"withdrawn {_one(ctx).withdrawn!r}"


@then("the one advisory was not withdrawn")
def not_withdrawn(ctx):
    assert _one(ctx).withdrawn == "", f"withdrawn {_one(ctx).withdrawn!r}"


def _found(ctx) -> list[Advisory]:
    assert ctx.refused is None, f"refused: {ctx.refused}"
    return ctx.result


@then("the advisories are:")
def advisories_are(ctx, docstring):
    got = [a.entry() for a in _found(ctx)]
    assert got == json.loads(docstring), f"got {json.dumps(got)}"


@then("there are no advisories")
def no_advisories(ctx):
    assert _found(ctx) == [], f"got {_found(ctx)}"


def _one(ctx) -> Advisory:
    found = _found(ctx)
    assert len(found) == 1, f"got {len(found)} advisories: {found}"
    return found[0]


@then(parsers.parse('the one advisory\'s source is "{source}"'))
def source_is(ctx, source):
    assert _one(ctx).source == source, f"its source is {_one(ctx).source}"


@then(parsers.parse('the one advisory\'s package is "{package}"'))
def package_is(ctx, package):
    assert _one(ctx).package == package, f"its package is {_one(ctx).package}"


@then("the one advisory's ranges are:")
def ranges_are(ctx, docstring):
    got = [dict(r) for r in _one(ctx).affected]
    assert got == json.loads(docstring), f"got {json.dumps(got)}"


@then(parsers.parse('the error is "{kind}"'))
def error_is(ctx, kind):
    raised = ctx.outcome.refused.error if ctx.outcome.refused else None
    ctx.refusal_read = True
    assert type(raised).__name__ == kind, f"it raised {raised!r}"
