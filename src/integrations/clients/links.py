"""web.links: whether a link in a document answers. Any https URL, of any
host: a HEAD, then a GET when the host refuses HEAD, and only the status is
read. Nothing is sent but the request itself, no token or cookie, so a link
is tried as a reader's browser would first reach it.

    from integrations.clients.links import Links

    links = Links(caller)
    answer = links.resolve("https://example.org/paper")
    answer.ok, answer.status, answer.detail

With `egress` (net.exit's `Egress`), each request goes through that egress's proxy,
and so leaves from the node a project has attached: `Links(caller, egress=egress)`.

A link answers when its status is under 400, redirects followed. A 4xx is
the host saying no: `ok` is False, with the status. A 5xx, 429 or no answer
after every try is `ok` False with the last status, or None, and the reason
in `detail`: the link may be down for now, which a reader should still hear
about. A link that is not https is not tried.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..calls import Caller, Check, Request, Unavailable
from .exit import Egress

PLUGIN = "web.links"
NOT_HTTPS = "not https: only https links are tried"
# A HEAD answered with one of these is asked again with GET: some hosts do
# not allow HEAD, or refuse it alone.
GET_INSTEAD = {403, 404, 405, 501}


@dataclass(frozen=True)
class LinkAnswer:
    url: str
    ok: bool
    status: int | None
    detail: str = ""


def _answer(url: str, status: int | None) -> LinkAnswer:
    if status is not None and status < 400:
        return LinkAnswer(url, True, status)
    return LinkAnswer(url, False, status, f"HTTP {status}")


class Links:
    def __init__(self, caller: Caller, *, user_agent: str | None = None, egress: Egress | None = None):
        self.caller = caller
        self.headers = {"User-Agent": user_agent} if user_agent else {}
        self.egress = egress

    def _status(self, method: str, url: str) -> int | None:
        proxy = self.egress.proxy if self.egress is not None else None
        return self.caller.call(PLUGIN, "resolve", Request(method, url, dict(self.headers), repeatable=True,
                                                           proxy=proxy)).status

    def resolve(self, url: str) -> LinkAnswer:
        if not url.startswith("https://"):
            return LinkAnswer(url, False, None, NOT_HTTPS)
        try:
            status = self._status("HEAD", url)
            if status in GET_INSTEAD:
                status = self._status("GET", url)
        except Unavailable as e:
            return LinkAnswer(url, False, e.response.status if e.response is not None else None, e.detail)
        return _answer(url, status)

    def check(self) -> Check:
        """There is no account or token: the plugin works wherever the
        network reaches the web."""
        return Check(PLUGIN, True)


@dataclass
class FakeLinks:
    """A stand-in for a program's tests: `answers` maps a URL to its status
    (None for no answer); any other https URL answers 200."""

    answers: dict[str, int | None] = field(default_factory=dict)
    resolved: list[str] = field(default_factory=list)

    def resolve(self, url: str) -> LinkAnswer:
        self.resolved.append(url)
        if not url.startswith("https://"):
            return LinkAnswer(url, False, None, NOT_HTTPS)
        status = self.answers.get(url, 200)
        if status is None:
            return LinkAnswer(url, False, None, "no answer")
        return _answer(url, status)

    def check(self) -> Check:
        return Check(PLUGIN, True)
