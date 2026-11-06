"""P1.2 — typed retry policy: deterministic, mocked HTTP only."""

import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest
from curl_cffi.requests import exceptions as cex

from meta_images.domain.models import ImageRef
from meta_images.infrastructure.http import fetch, retries


class Resp:
    def __init__(self, status=200, content=b"z" * 2000, headers=None):
        self.status_code = status
        self.content = content
        self.headers = headers or {"Content-Type": "image/jpeg"}


class ScriptedSession:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    async def get(self, url, **kw):
        self.calls.append(url)
        entry = self.script.pop(0)
        if isinstance(entry, BaseException):
            raise entry
        return entry


IMAGE = ImageRef(
    image_id="a" * 32, index=1, uri="https://i.pinimg.com/originals/a/b/c/" + "a" * 32 + ".jpg"
)


def run(script):
    session = ScriptedSession(script)
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    async def go():
        sem = asyncio.Semaphore(1)
        return await fetch.fetch_bytes(
            session, sem, IMAGE, "https://ref", sleep=sleep, rng=lambda: 0.0
        )

    result = asyncio.run(go())
    return result, session.calls, waits


def test_permanent_404_is_not_retried():
    (content, _ctype, failure), calls, waits = run([Resp(404)])
    assert content is None and len(calls) == 1 and waits == []
    assert (failure.kind, failure.reason) == ("permanent", "status 404")


def test_429_honours_retry_after():
    (content, _ctype, failure), calls, waits = run(
        [Resp(429, headers={"Retry-After": "2"}), Resp(200)]
    )
    assert content == b"z" * 2000 and failure is None
    assert len(calls) == 2
    assert waits == [2.0]


def test_5xx_uses_bounded_backoff_with_jitter():
    (_c, _t, failure), calls, waits = run([Resp(503), Resp(503), Resp(503)])
    assert failure.kind == "transient" and failure.attempts == 3
    assert waits == [0.5, 1.0]  # rng pinned to 0.0


def test_transient_connection_errors_are_retried():
    (_c, _t, failure), calls, _waits = run(
        [cex.ConnectionError("reset"), cex.ReadTimeout("slow"), Resp(200)]
    )
    assert failure is None and len(calls) == 3


def test_transient_exhaustion_reports_typed_failure():
    (_c, _t, failure), calls, _w = run([cex.ConnectTimeout("t")] * 3)
    assert failure.kind == "transient" and failure.attempts == 3


def test_unexpected_exception_fails_fast():
    (_c, _t, failure), calls, waits = run([cex.InvalidURL("garbage")])
    assert failure.kind == "unexpected" and len(calls) == 1 and waits == []


def test_tiny_body_is_payload_failure_not_retry():
    (_c, _t, failure), calls, _w = run([Resp(200, content=b"nope")])
    assert failure.kind == "payload" and len(calls) == 1


def test_failure_dataclass_rejects_unknown_kind():
    with pytest.raises(ValueError):
        retries.FetchFailure("flaky", "x")


@pytest.mark.parametrize(
    "value,expected",
    [
        ("7", 7.0),
        ("0", 0.0),
        ("999999", retries.MAX_RETRY_WAIT_SECONDS),  # clamped
        ("not a date", None),
        ("", None),
    ],
)
def test_retry_after_delta_seconds(value, expected):
    assert retries.retry_after_seconds(value) == expected


def test_retry_after_http_date():
    future = datetime.now(timezone.utc) + timedelta(seconds=10)
    got = retries.retry_after_seconds(format_datetime(future))
    assert got is not None and 5 <= got <= 30


# ---- page transport (client.http_get) — same policy, synchronous side ----


class SyncScriptedSession:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(url)
        entry = self.script.pop(0)
        if isinstance(entry, BaseException):
            raise entry
        return entry


def run_http_get(script):
    from meta_images.infrastructure.http import client

    session = SyncScriptedSession(script)
    waits = []

    def sleep(seconds):
        waits.append(seconds)

    resp = client.http_get(
        session, "https://pinterest.example/pin/1/", sleep=sleep, rng=lambda: 0.0
    )
    return resp, session.calls, waits


def test_http_get_permanent_status_fails_fast():
    resp, calls, waits = run_http_get([Resp(404, content=b"x" * 2000)])
    assert resp is None and len(calls) == 1 and waits == []


def test_http_get_429_honours_retry_after_then_succeeds():
    good = Resp(200, content=b"z" * 5000)
    resp, calls, waits = run_http_get([Resp(429, content=b"t", headers={"Retry-After": "2"}), good])
    assert resp is good and len(calls) == 2 and waits == [2.0]


def test_http_get_5xx_backs_off_exponentially():
    resp, calls, waits = run_http_get([Resp(503, content=b"t")] * 3)
    assert resp is None and len(calls) == 3 and waits == [0.5, 1.0]


def test_http_get_transient_exception_is_retried():
    good = Resp(200, content=b"z" * 5000)
    resp, calls, waits = run_http_get([cex.ConnectTimeout("slow"), good])
    assert resp is good and len(calls) == 2 and waits == [0.5]


def test_http_get_tiny_200_page_retries_then_gives_up():
    resp, calls, waits = run_http_get([Resp(200, content=b"shell")])
    assert resp is None and len(calls) == 3 and waits == [0.5, 1.0]


def test_http_get_unexpected_exception_still_bounded():
    resp, calls, waits = run_http_get([ValueError("weird")] * 3)
    assert resp is None and len(calls) == 3 and waits == [0.5, 1.0]
