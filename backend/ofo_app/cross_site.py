"""Refuses requests another website's page makes to this app (issue #401; #129).

One rule for the whole app, checked by the error boundary before any route runs (``errors.install``), so a
route added later is covered without anyone remembering to. It reads only
headers a page cannot set for itself:

- ``Sec-Fetch-Site`` present: only ``same-origin`` and ``none`` (the user's own action) pass, plus a request whose
  ``Origin`` is the configured ``FRONTEND_ORIGIN``;
- else ``Origin`` present: it must be ``FRONTEND_ORIGIN``, or name the same host:port as the request's ``Host``;
- else no browser sent it (a script, a test): it passes.

An ``Origin`` or ``Host`` that cannot be parsed is refused as another site, whatever else the request says.
``FRONTEND_ORIGIN`` is compared as an origin, not as text: scheme and host in lower case, the default port dropped.

The dev server's proxy rewrites ``Host`` but leaves ``Origin``, so the app at another port passes on
``Sec-Fetch-Site: same-origin``, not on ``Host``.

A WebSocket handshake follows the same rule, checked by the one socket door (``errors.ClosedWebSocketRoute``, issue
#934). Vite's socket proxies keep the browser's ``Host``, so there the app passes on ``Host`` at any port.

Known limits: it covers state-changing HTTP methods, WebSocket handshakes (and the Zerodha login link, below), not
other reads; it does not stop DNS rebinding (the attacker's name is then both ``Origin`` and ``Host``); it is not an
owner check (there is no platform login yet).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from urllib.parse import urlsplit

from starlette.datastructures import URL

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_OWN_SITE = frozenset({"same-origin", "none"})
_DEFAULT_PORT = {"http": "80", "https": "443"}
#: ASCII only, so lower-casing can never turn another letter into one of the host's (KELVIN SIGN -> k).
_PLAIN_ORIGIN = re.compile(r"(?P<scheme>[Hh][Tt][Tt][Pp][Ss]?)://(?P<name>\[[0-9A-Fa-f:.]+\]|[A-Za-z0-9._-]+)"
                           r"(?::(?P<port>[0-9]+))?")


def _comparable(origin: str) -> str:
    """scheme://host[:port] with scheme and host in lower case and no default port; any other text unchanged."""
    match = _PLAIN_ORIGIN.fullmatch(origin)
    if match is None:
        return origin
    scheme, port = match["scheme"].lower(), match["port"]
    suffix = "" if port is None or port == _DEFAULT_PORT[scheme] else f":{port}"
    return f"{scheme}://{match['name'].lower()}{suffix}"


def from_another_site(headers: Mapping[str, str], url: URL | str, frontend_origin: str) -> bool:
    """``url``: where this request was sent (``request.url``), or its host:port."""
    origin = headers.get("origin")
    try:  # both are the sender's text: one that cannot be parsed is another site, never a server error
        netloc = url if isinstance(url, str) else url.netloc
        origin_netloc = None if origin is None else urlsplit(origin).netloc
    except ValueError:
        return True
    if origin is not None and _comparable(origin) == _comparable(frontend_origin):
        return False
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in _OWN_SITE
    if origin is None:
        return False
    return not netloc or origin_netloc != netloc


def refuses_change(method: str, headers: Mapping[str, str], url: URL | str, frontend_origin: str) -> bool:
    """The app-wide rule: a state-changing method asked for by another site."""
    return method in MUTATING_METHODS and from_another_site(headers, url, frontend_origin)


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
