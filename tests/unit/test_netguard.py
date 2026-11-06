"""Deterministic tests for the /api/image SSRF boundary (no network)."""

import pytest

from meta_images.infrastructure.http.netguard import (
    FetchError,
    UrlNotAllowed,
    fetch_image,
    validate_image_url,
)


def ok_resolver(host):
    return None


class FakeResponse:
    def __init__(self, status=200, headers=None, content=b"x" * 2048):
        self.status_code = status
        self.headers = headers if headers is not None else {"Content-Type": "image/jpeg"}
        self.content = content


def fake_session(script):
    """script: url -> FakeResponse"""
    calls = []

    def get(url, **kwargs):
        assert kwargs.get("allow_redirects") is False
        calls.append(url)
        if url not in script:
            raise AssertionError("unexpected fetch target: " + url)
        return script[url]

    get.calls = calls
    return get


# ---- hostname boundary ----


@pytest.mark.parametrize(
    "url",
    [
        "https://scontent-lax7-1.xx.fbcdn.net/v/t39.1.jpg",
        "https://cdninstagram.com/a.jpg",
        "https://instagram.com/a.jpg",
        "https://i.pinimg.com/originals/f2/a1/b8/f2a1b843b718e927bc19db56635382f0.jpg",
    ],
)
def test_allied_hosts_pass(url):
    assert validate_image_url(url, resolver=ok_resolver) == url


@pytest.mark.parametrize(
    "url",
    [
        "https://evilinstagram.com/a.jpg",  # lookalike suffix
        "https://fbcdn.net.attacker.example/a.jpg",  # prefix trick
        "https://notinstagram.com.evil.io/x",
        "https://instagram.com@attacker.example/a.jpg",  # credential smuggling
        "http://cdninstagram.com/a.jpg",  # http
        "ftp://cdninstagram.com/a.jpg",  # other scheme
        "https://cdninstagram.com:8443/a.jpg",  # odd port
        "https://127.0.0.1/a.jpg",  # IP literal
        "https://[::1]/a.jpg",
        "https:///a.jpg",  # no host
    ],
)
def test_deceptive_and_disallowed_urls_rejected(url):
    with pytest.raises(UrlNotAllowed):
        validate_image_url(url, resolver=ok_resolver)


# ---- address class rejection (SSRF to internal network) ----


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.0.0.5",
        "192.168.1.1",
        "169.254.169.254",
        "224.0.0.1",
        "::1",
        "0.0.0.0",
        "100.64.0.1",
    ],
)
def test_private_and_special_resolves_rejected(ip, monkeypatch):
    from meta_images.infrastructure.http import netguard

    monkeypatch.setattr(netguard.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", (ip, 443))])
    with pytest.raises(UrlNotAllowed):
        validate_image_url("https://scontent.fbcdn.net/a.jpg")


def test_public_resolve_accepted(monkeypatch):
    from meta_images.infrastructure.http import netguard

    monkeypatch.setattr(
        netguard.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))]
    )
    validate_image_url("https://scontent.fbcdn.net/a.jpg")


def test_unresolvable_host_rejected():
    def resolver(host):
        import socket

        raise socket.gaierror("down")

    with pytest.raises(UrlNotAllowed):
        validate_image_url("https://scontent.fbcdn.net/a.jpg", resolver=resolver)


# ---- redirect validation ----


def test_redirect_to_disallowed_host_blocked_before_fetch():
    script = {
        "https://ok.fbcdn.net/a.jpg": FakeResponse(
            302, {"Location": "https://169.254.169.254/latest/meta-data"}
        ),
    }
    get = fake_session(script)
    with pytest.raises(UrlNotAllowed):
        fetch_image("https://ok.fbcdn.net/a.jpg", "r", get=get, resolver=ok_resolver)
    assert get.calls == ["https://ok.fbcdn.net/a.jpg"]  # evil URL never fetched


def test_relative_redirect_stays_validated():
    script = {
        "https://ok.fbcdn.net/a.jpg": FakeResponse(
            302, {"Location": "https://evilinstagram.com/x.jpg"}
        ),
    }
    with pytest.raises(UrlNotAllowed):
        fetch_image(
            "https://ok.fbcdn.net/a.jpg", "r", get=fake_session(script), resolver=ok_resolver
        )


def test_valid_redirect_chain_returns_bytes():
    script = {
        "https://a.fbcdn.net/1.jpg": FakeResponse(
            301, {"Location": "https://b.cdninstagram.com/2.jpg"}
        ),
        "https://b.cdninstagram.com/2.jpg": FakeResponse(),
    }
    get = fake_session(script)
    content, ctype = fetch_image("https://a.fbcdn.net/1.jpg", "r", get=get, resolver=ok_resolver)
    assert ctype == "image/jpeg" and len(content) == 2048


def test_redirect_loop_bounded():
    def get(url, **kwargs):
        return FakeResponse(302, {"Location": url})

    with pytest.raises(UrlNotAllowed):
        fetch_image("https://a.fbcdn.net/1.jpg", "r", get=get, resolver=ok_resolver)


# ---- content limits ----


def test_oversized_content_length_rejected():
    script = {
        "https://a.fbcdn.net/1.jpg": FakeResponse(
            200, {"Content-Type": "image/jpeg", "Content-Length": "999999999"}
        )
    }
    with pytest.raises(FetchError):
        fetch_image(
            "https://a.fbcdn.net/1.jpg",
            "r",
            get=fake_session(script),
            resolver=ok_resolver,
            max_bytes=1024,
        )


def test_oversized_body_without_header_rejected():
    script = {
        "https://a.fbcdn.net/1.jpg": FakeResponse(
            200, {"Content-Type": "image/jpeg"}, content=b"y" * 4096
        )
    }
    with pytest.raises(FetchError):
        fetch_image(
            "https://a.fbcdn.net/1.jpg",
            "r",
            get=fake_session(script),
            resolver=ok_resolver,
            max_bytes=1024,
        )


def test_non_image_content_type_rejected():
    script = {
        "https://a.fbcdn.net/1.jpg": FakeResponse(
            200, {"Content-Type": "text/html"}, content=b"<html>"
        )
    }
    with pytest.raises(FetchError):
        fetch_image(
            "https://a.fbcdn.net/1.jpg", "r", get=fake_session(script), resolver=ok_resolver
        )


def test_upstream_status_mapped_to_fetcherror():
    script = {"https://a.fbcdn.net/1.jpg": FakeResponse(404)}
    with pytest.raises(FetchError):
        fetch_image(
            "https://a.fbcdn.net/1.jpg", "r", get=fake_session(script), resolver=ok_resolver
        )
