"""Issue #401: no state-changing request from another website's page reaches a route.

The guard is app-wide (``ofo_app.cross_site``), so the sweep below covers every route the app has now and any
added later.
"""
from __future__ import annotations

import re

import pytest
from httpx import ASGITransport, AsyncClient
from ofo.errors import render
from ofo_app import cross_site
from ofo_app.api_models import ApiModel
from ofo_app.main import create_app

MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
REFUSED_BODY = render("user_input_request_not_available").as_dict()
#: create_app's FRONTEND_ORIGIN in the test environment (tests_app/conftest.py sets it when CI has not)
EVIL = "https://evil.example"


class ProbeOut(ApiModel):
    probed: bool


def _probe_app():
    app = create_app()

    async def probe() -> ProbeOut:  # added AFTER create_app: a future route gets the guard too
        return ProbeOut(probed=True)

    app.add_api_route("/api/probe-cross-site", probe, methods=sorted(MUTATING | {"GET"}), response_model=ProbeOut)
    return app


def _mutating_routes(app) -> list[tuple[str, str]]:
    return sorted({(method, re.sub(r"\{[^}]+\}", "1", route.path))
                   for route in app.routes for method in (getattr(route, "methods", None) or ()) if method in MUTATING})


async def _ask(app, method: str, path: str, headers: dict[str, str]):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as ac:
        return await ac.request(method, path, headers=headers)


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
async def test_every_state_changing_route_is_refused_from_another_sites_page(site):
    app = _probe_app()
    routes = _mutating_routes(app)
    assert ("POST", "/api/broker/disconnect") in routes and len(routes) > 20, routes  # noqa: PLR2004
    reached = []
    for method, path in routes:
        response = await _ask(app, method, path, {"Sec-Fetch-Site": site, "Origin": EVIL})
        if response.status_code != 403 or response.json() != REFUSED_BODY:  # noqa: PLR2004
            reached.append((method, path, response.status_code))
    assert reached == [], f"{len(reached)} of {len(routes)} state-changing routes accept a {site} request"


@pytest.mark.parametrize("headers", [
    # the owner's dev app: browser at :5173, Vite's proxy rewrites Host (changeOrigin) and leaves Origin
    {"Sec-Fetch-Site": "same-origin", "Origin": "http://127.0.0.1:5173", "Host": "127.0.0.1:8000"},
    {"Sec-Fetch-Site": "none"},
    # FRONTEND_ORIGIN is the named other site, whatever Sec-Fetch-Site says
    {"Sec-Fetch-Site": "cross-site", "Origin": "http://127.0.0.1:4173"},
    {"Origin": "http://127.0.0.1:4173", "Host": "127.0.0.1:8000"},
    {"Origin": "http://127.0.0.1:8000"},  # no Sec-Fetch, Origin's host:port is the request's Host
    {},  # no browser headers: scripts and tests
])
async def test_the_apps_own_requests_are_let_through(headers, monkeypatch):
    app = _probe_app()
    for method in sorted(MUTATING):
        response = await _ask(app, method, "/api/probe-cross-site", headers)
        assert (response.status_code, response.json()) == (200, {"probed": True}), (method, headers)


@pytest.mark.parametrize("headers", [
    {"Origin": EVIL},
    {"Origin": "null"},
    {"Origin": "http://127.0.0.1:5173", "Host": "127.0.0.1:8000"},  # no Sec-Fetch and not the configured origin
    {"Origin": "http://127.0.0.1:4173.evil.example"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "something-new", "Origin": "http://127.0.0.1:8000"},  # unknown value: refused
])
async def test_other_browser_requests_are_refused(headers):
    app = _probe_app()
    response = await _ask(app, "POST", "/api/probe-cross-site", headers)
    assert (response.status_code, response.json()) == (403, REFUSED_BODY), headers


async def test_reads_are_not_touched():
    headers = {"Sec-Fetch-Site": "cross-site", "Origin": EVIL}
    response = await _ask(_probe_app(), "GET", "/api/probe-cross-site", headers)
    assert response.status_code == 200  # noqa: PLR2004


@pytest.mark.parametrize("headers", [
    {"Origin": "http://[evil"},
    {"Origin": "http://[evil", "Sec-Fetch-Site": "cross-site"},
    {"Origin": "http://127.0.0.1:8000", "Host": "[bad"},
    {"Origin": "http://127.0.0.1:4173", "Host": "[bad"},  # unreadable Host: refused even from the configured origin
    {"Sec-Fetch-Site": "same-origin", "Host": "[bad"},
    {"Host": "[bad"},
])
async def test_a_malformed_origin_or_host_is_refused_not_a_server_error(headers):
    app = _probe_app()
    for method in sorted(MUTATING):
        response = await _ask(app, method, "/api/probe-cross-site", headers)
        assert (response.status_code, response.json()) == (403, REFUSED_BODY), (method, headers)


@pytest.mark.parametrize(("configured", "sent"), [
    ("http://LOCALHOST:4173", "http://localhost:4173"),
    ("HTTP://LocalHost:4173", "http://localhost:4173"),
    ("http://localhost:80", "http://localhost"),
    ("https://app.example:443", "https://app.example"),
    ("https://App.Example", "https://app.example"),
    ("http://[::1]:80", "http://[::1]"),
])
def test_the_configured_origin_matches_what_a_browser_sends(configured, sent):
    headers = {"origin": sent, "sec-fetch-site": "cross-site"}
    assert cross_site.from_another_site(headers, "127.0.0.1:8000", configured) is False


@pytest.mark.parametrize(("configured", "sent"), [
    ("https://app.example:443", "http://app.example"),
    ("https://app.example:80", "https://app.example"),
    ("http://app.example:443", "http://app.example"),
    ("http://localhost:4173", "http://localhost"),
    ("http://localhost:80", "http://localhost:8080"),
    ("https://app.example", "https://app.example."),
    ("https://app.example", "https://app.example/"),
    ("https://app.example", "https://user@app.example"),
    ("https://app.example", "https://app.example.evil.example"),
    ("http://kite.example", "http://\u212aite.example"),  # KELVIN SIGN lower-cases to k: not the same host
])
def test_normalising_the_configured_origin_loosens_nothing_else(configured, sent):
    headers = {"origin": sent, "sec-fetch-site": "cross-site"}
    assert cross_site.from_another_site(headers, "127.0.0.1:8000", configured) is True
