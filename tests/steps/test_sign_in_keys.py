"""SignIn.keys(), against pubtest's fake services (providers.py)."""

from __future__ import annotations

from pytest_bdd import parsers, scenarios, then, when

from integrations.clients.sign_in import SignIn

from .providers import caller

scenarios("sign-in-keys.feature")


@when("the realm's keys are read")
def keys_read(ctx):
    ctx.attempt(lambda: SignIn(caller(ctx), "storage-cli", "https://auth.sustenaut.eu/realms/team").keys())


@then(parsers.parse('the result\'s "keys" has {count:d} key'))
def has_keys(ctx, count):
    assert len(ctx.result["keys"]) == count, ctx.result
