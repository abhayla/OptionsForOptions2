"""Refuses requests another website's page makes to this app (issue #401; #129).

One rule for the whole app, checked by the error boundary before any route runs (``errors.install``), so a
route added later is covered without anyone remembering to. It reads only
headers a page cannot set for itself:

- ``Sec-Fetch-Site`` present: only ``same-origin`` and ``none`` (the user's own action) pass, plus a request whose
  ``Origin`` is the configured ``FRONTEND_ORIGIN``;
- else ``Origin`` present: it must be ``FRONTEND_ORIGIN``, or name the same host:port as the request's ``Host``;
- else no browser sent it (a script, a test): it passes.

The dev server's proxy rewrites ``Host`` but leaves ``Origin``, so the app at another port passes on
``Sec-Fetch-Site: same-origin``, not on ``Host``.

A WebSocket handshake follows the same rule, checked by the one socket door (``errors.ClosedWebSocketRoute``, issue
#934). Vite's socket proxies keep the browser's ``Host``, so there the app passes on ``Host`` at any port.

Known limits: it covers state-changing HTTP methods, WebSocket handshakes (and the Zerodha login link, below), not
other reads; it does not stop DNS rebinding (the attacker's name is then both ``Origin`` and ``Host``); it is not an
owner check (there is no platform login yet).
"""
from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import urlsplit

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_OWN_SITE = frozenset({"same-origin", "none"})


def from_another_site(headers: Mapping[str, str], netloc: str, frontend_origin: str) -> bool:
    """``netloc``: the host:port this request was sent to (``request.url.netloc``)."""
    origin = headers.get("origin")
    if origin is not None and origin == frontend_origin:
        return False
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in _OWN_SITE
    if origin is None:
        return False
    return not netloc or urlsplit(origin).netloc != netloc


def refuses_change(method: str, headers: Mapping[str, str], netloc: str, frontend_origin: str) -> bool:
    """The app-wide rule: a state-changing method asked for by another site."""
    return method in MUTATING_METHODS and from_another_site(headers, netloc, frontend_origin)


def refuses_login(headers: Mapping[str, str]) -> bool:
    """The Zerodha login link (#129). It is a GET that issues one of a capped number of login states, so it answers
    only the user's own navigation: refused for another site's page whatever it does with the link (a background load,
    a link, a window it re-navigates), and for a prefetch or prerender, which a browser sends with
    ``Sec-Fetch-Site: none`` although nobody asked for the page. A click in the app, a typed address, a bookmark and a
    client that sends none of these headers pass."""
    purpose = f"{headers.get('sec-purpose', '')} {headers.get('purpose', '')}".lower()
    if "prefetch" in purpose or "prerender" in purpose:
        return True
    return headers.get("sec-fetch-site") in {"cross-site", "same-site"}
