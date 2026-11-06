"""Strict URL validation + bounded fetch for the image proxy boundary.

The /api/image endpoint accepts an arbitrary URL from the client, so it is
the project's SSRF surface. Everything here fails closed with
``UrlNotAllowed`` — a message that is safe to show clients (no internal
addresses or upstream bodies).

Residual risk: DNS rebinding (validator resolves A, the HTTP stack resolves
again later). curl_cffi exposes no connection pinning, so this is mitigated
only by rejecting non-public addresses at validation time.
"""

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

ALLOWED_CDN_SUFFIXES = ("fbcdn.net", "cdninstagram.com", "instagram.com",
                        "pinimg.com")

MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_REDIRECTS = 5
TIMEOUT_SECONDS = 30

REDIRECT_STATUSES = (301, 302, 303, 307, 308)


class UrlNotAllowed(ValueError):
    """URL rejected by policy; message is client-safe."""


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    # Explicit classes: is_global alone is unreliable across Python
    # versions (e.g. 3.10 counts 224/4 as global).
    return not (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_multicast or ip.is_reserved or ip.is_unspecified
                or not ip.is_global)


def _public_ips_only(host: str) -> None:
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise UrlNotAllowed("image host does not resolve")
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            raise UrlNotAllowed("invalid resolved address")
        if not _is_public(ip):
            raise UrlNotAllowed("image host resolves to a forbidden address")


def validate_image_url(url: str, resolver=_public_ips_only) -> str:
    """Return `url` if it is an allowed public CDN image URL, else raise."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise UrlNotAllowed("malformed URL")
    if parts.scheme.lower() != "https":
        raise UrlNotAllowed("only https image URLs are supported")
    if not parts.hostname:
        raise UrlNotAllowed("missing host")
    if parts.username or parts.password:
        raise UrlNotAllowed("credentials in URL are not allowed")
    if port is not None and port != 443:
        raise UrlNotAllowed("non-standard port")
    host = parts.hostname.lower().rstrip(".")
    try:
        ipaddress.ip_address(host)
        raise UrlNotAllowed("IP addresses are not allowed")
    except ValueError as exc:
        if isinstance(exc, UrlNotAllowed):
            raise
    if not any(host == suffix or host.endswith("." + suffix)
               for suffix in ALLOWED_CDN_SUFFIXES):
        raise UrlNotAllowed("host is not an allowed CDN domain")
    try:
        resolver(host)
    except UrlNotAllowed:
        raise
    except OSError:
        raise UrlNotAllowed("image host does not resolve")
    return url


def fetch_image(url: str, referer: str, get=None, max_bytes: int = MAX_IMAGE_BYTES,
                resolver=_public_ips_only):
    """Validate-then-fetch with manual bounded redirects and a size cap.

    `get` is the underlying HTTP callable (injectable for tests); the real
    one is provided by the caller. Returns (content, content_type).
    Raises UrlNotAllowed for policy violations, FetchError for upstream
    problems.
    """
    if get is None:
        import curl_cffi.requests as cr

        def get(target, **kwargs):
            return cr.get(target, impersonate="chrome", **kwargs)

    current = validate_image_url(url, resolver=resolver)
    for _ in range(MAX_REDIRECTS + 1):
        resp = get(current, timeout=TIMEOUT_SECONDS, allow_redirects=False,
                   headers={"Referer": referer})
        if resp.status_code not in REDIRECT_STATUSES:
            break
        location = (resp.headers or {}).get("Location") or ""
        current = validate_image_url(urljoin(current, location),
                                     resolver=resolver)
    else:
        raise UrlNotAllowed("too many redirects")

    if resp.status_code != 200:
        raise FetchError("upstream returned {}".format(resp.status_code))
    declared = (resp.headers or {}).get("Content-Length")
    if declared and declared.isdigit() and int(declared) > max_bytes:
        raise FetchError("image too large")
    content = resp.content
    if len(content) > max_bytes:
        raise FetchError("image too large")
    ctype = ((resp.headers or {}).get("Content-Type")
             or "image/jpeg").split(";")[0].strip().lower()
    if not ctype.startswith("image/"):
        raise FetchError("response is not an image")
    return content, ctype


class FetchError(RuntimeError):
    """Upstream/content failure; message is client-safe."""
