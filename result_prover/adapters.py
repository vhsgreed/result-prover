"""Adapters: wrap a real call and return a Verdict instead of a bare result.

Every adapter takes the call it wraps as arguments so it can run live, or take a
recorded result so it can be replayed in a test or an experiment.
"""
from __future__ import annotations

import json
import socket
import sqlite3
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Iterable

from .verdict import Status, Verdict

UA = "Mozilla/5.0 (X11; Linux x86_64) result-prover/0.1"


def _now_ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


# ---------------------------------------------------------------- search

def prove_search(
    query: str,
    results: Iterable[dict] | None = None,
    runner: Callable[[str], Any] | None = None,
    backend_reported: str = "success",
) -> Verdict:
    """A search that returns no hits is EMPTY, which is not the same as broken.

    Many search backends return a success envelope with an empty list when they
    are throttled, misconfigured or blocked. That case must not be read as
    "nothing exists" by the caller.
    """
    t0 = time.monotonic()
    if results is None and runner is not None:
        raw = runner(query)
        if isinstance(raw, dict):
            backend_reported = raw.get("status", backend_reported)
            results = raw.get("results", [])
        else:
            results = raw
    results = list(results or [])
    shaped = [r for r in results if isinstance(r, dict) and r.get("url")]
    ev = {
        "backend_reported": backend_reported,
        "raw_count": len(results),
        "shaped_count": len(shaped),
        "duration_ms": _now_ms(t0),
    }
    if not results:
        return Verdict("search", query, Status.EMPTY,
                       f"backend reported {backend_reported!r} but returned 0 results; "
                       "treat as unknown, not as 'nothing exists'", 0, ev, [])
    if not shaped:
        return Verdict("search", query, Status.SUSPICIOUS,
                       "results present but none carries a url; payload shape is wrong",
                       len(results), ev, results)
    return Verdict("search", query, Status.OK,
                   f"{len(shaped)} results with urls", len(shaped), ev, shaped)


# ---------------------------------------------------------------- http

def prove_http(
    url: str,
    body: bytes | str | None = None,
    status: int | None = None,
    min_bytes: int = 20,
    headers: dict | None = None,
    runner: Callable[[str], tuple] | None = None,
    login_markers: tuple[str, ...] = ("/login", "sign in", "logga in"),
) -> Verdict:
    """A 200 with an empty body, a login page, or a parked page is not success."""
    t0 = time.monotonic()
    if runner is not None and body is None:
        status, headers, body = runner(url)
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    if isinstance(body, str):
        body = body.encode()
    body = body or b""
    ev = {
        "http_status": status,
        "bytes": len(body),
        "content_type": headers.get("content-type"),
        "duration_ms": _now_ms(t0),
    }
    text_head = body[:4000].decode("utf-8", "replace").lower()
    if status is None:
        return Verdict("http", url, Status.ERROR, "no status code captured", None, ev)
    if status >= 500:
        return Verdict("http", url, Status.ERROR, f"server error {status}", None, ev)
    if status >= 400:
        return Verdict("http", url, Status.ERROR, f"client error {status}", None, ev)
    if len(body) < min_bytes:
        return Verdict("http", url, Status.SUSPICIOUS,
                       f"HTTP {status} but only {len(body)} bytes; an empty 200 is not content",
                       len(body), ev)
    if any(m in text_head for m in login_markers) and not any(
            m in url.lower() for m in ("login", "signin")):
        return Verdict("http", url, Status.SUSPICIOUS,
                       "HTTP 200 but the page looks like a login wall, not the requested page",
                       len(body), ev)
    return Verdict("http", url, Status.OK, f"HTTP {status}, {len(body)} bytes", len(body), ev)


# ---------------------------------------------------------------- sql

def prove_sql(
    engine_path: str,
    query: str,
    expect_rows: bool = False,
    params: tuple = (),
) -> Verdict:
    """Zero rows on a filtered query is EMPTY unless the query is an aggregate."""
    t0 = time.monotonic()
    try:
        con = sqlite3.connect(f"file:{engine_path}?mode=ro", uri=True)
        try:
            rows = con.execute(query, params).fetchall()
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001 - the point is to report it
        return Verdict("sql", query[:120], Status.ERROR, f"{type(exc).__name__}: {exc}",
                       None, {"duration_ms": _now_ms(t0)})
    ev = {"rows": len(rows), "duration_ms": _now_ms(t0)}
    if not rows and not expect_rows:
        return Verdict("sql", query[:120], Status.EMPTY,
                       "query ran, matched 0 rows; the data is absent, not the database",
                       0, ev, rows)
    return Verdict("sql", query[:120], Status.OK, f"{len(rows)} rows", len(rows), ev, rows)


# ---------------------------------------------------------------- dns

def resolve(name: str, record: str = "A", resolvers: tuple[str, ...] = ()) -> list[str]:
    """Resolve with the system resolver, or a named resolver if given."""
    if resolvers:
        import subprocess
        out = subprocess.run(
            ["dig", "+short", record, name, f"@{resolvers[0]}"],
            capture_output=True, text=True, timeout=10).stdout
        return [l.strip() for l in out.splitlines() if l.strip()]
    try:
        infos = socket.getaddrinfo(name, None)
    except socket.gaierror:
        return []
    return sorted({i[4][0] for i in infos})


def prove_dns(name: str, record: str = "A",
              answer: list[str] | None = None,
              resolver_answers: dict[str, list[str]] | None = None) -> Verdict:
    """NXDOMAIN is EMPTY. Resolvers disagreeing is SUSPICIOUS, not a missing record.

    This is the propagation case: one resolver still holds the old delegation, so
    a single lookup can say "does not exist" about a record that is live.
    """
    if answer is None and resolver_answers is None:
        answer = resolve(name, record)
    answer = list(answer or [])
    ev: dict[str, Any] = {"record": record}
    if resolver_answers:
        distinct = {tuple(sorted(v)) for v in resolver_answers.values()}
        ev["resolvers"] = {k: len(v) for k, v in resolver_answers.items()}
        ev["resolvers_agree"] = len(distinct) == 1
        if len(distinct) > 1:
            return Verdict("dns", f"{record} {name}", Status.SUSPICIOUS,
                           "resolvers disagree; treat as in propagation, not as absent",
                           len(answer), ev, resolver_answers)
        if not any(resolver_answers.values()):
            return Verdict("dns", f"{record} {name}", Status.EMPTY,
                           "all resolvers returned no records", 0, ev, answer)
    if not answer:
        return Verdict("dns", f"{record} {name}", Status.EMPTY,
                       "no records returned", 0, ev, answer)
    return Verdict("dns", f"{record} {name}", Status.OK,
                   f"{len(answer)} records", len(answer), ev, answer)


# ---------------------------------------------------------------- mail

def prove_send(
    to: str,
    accepted: list[str] | None = None,
    refused: dict[str, tuple] | None = None,
    had_message_id: bool | None = None,
) -> Verdict:
    """An SMTP 250 with the recipient in refused, or no Message-ID, is not a send."""
    accepted = list(accepted or [])
    refused = refused or {}
    ev = {"accepted": len(accepted), "refused": len(refused), "message_id": had_message_id}
    if refused:
        return Verdict("mail", to, Status.ERROR,
                       f"server refused {len(refused)} recipient(s): {list(refused)[:3]}",
                       len(accepted), ev)
    if not accepted:
        return Verdict("mail", to, Status.ERROR, "no recipient was accepted", 0, ev)
    if had_message_id is False:
        return Verdict("mail", to, Status.SUSPICIOUS,
                       "accepted but no Message-ID; the message may not have been created",
                       len(accepted), ev)
    return Verdict("mail", to, Status.OK, f"{len(accepted)} recipient(s) accepted",
                   len(accepted), ev)


# ---------------------------------------------------------------- http live helper

def fetch(url: str, timeout: int = 20) -> tuple:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def prove_json(body: bytes | str | dict, path: str, *keys: str) -> Verdict:
    """Did the JSON envelope actually carry the payload, or just a status?"""
    if isinstance(body, (bytes, str)):
        try:
            body = json.loads(body)
        except Exception as exc:  # noqa: BLE001
            return Verdict("json", path, Status.ERROR, f"not JSON: {exc}")
    missing = [k for k in keys if k not in (body or {})]
    ev = {"keys_present": len(keys) - len(missing), "keys_expected": len(keys)}
    if missing:
        return Verdict("json", path, Status.SUSPICIOUS,
                       f"envelope missing {missing}", 0, ev, body)
    return Verdict("json", path, Status.OK, "envelope carries the payload", len(keys), ev, body)
