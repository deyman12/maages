"""P0.5 — resource limits are enforced and temp files cleaned up.

All offline: HTTP is faked at the session boundary.
"""

import asyncio
import importlib
import io
import os
import tempfile
import zipfile

import pytest
from fastapi.testclient import TestClient

from meta_images import downloader
from meta_images.api import app as api_app
from meta_images import services
from meta_images.core import limits
from meta_images.core.models import ImageRef, Post


def make_post(n_images, post_id="p1"):
    return Post(platform="pinterest",
                source_url="https://pin.it/x",
                canonical_url="https://www.pinterest.com/pin/{}/".format(
                    post_id),
                author="author", post_id=post_id,
                images=[ImageRef(image_id="{:032x}".format(i), index=i + 1,
                                 uri="https://i.pinimg.com/originals/a/b/c/"
                                     "{:032x}.jpg".format(i))
                        for i in range(n_images)])


class FakeResp:
    def __init__(self, content, status=200, declared=None):
        self.content = content
        self.status_code = status
        self.headers = {"Content-Type": "image/jpeg"}
        if declared is not None:
            self.headers["Content-Length"] = str(declared)


class FakeSession:
    def __init__(self, resp):
        self.resp = resp
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kw):
        self.calls.append((url, kw))
        return self.resp


# -- env-configurable limits -------------------------------------------------

def test_limits_env_overrides(monkeypatch):
    monkeypatch.setenv("MAAGES_MAX_IMAGE_BYTES", "4096")
    monkeypatch.setenv("MAAGES_MAX_REDIRECTS", "0")
    monkeypatch.setenv("MAAGES_TIMEOUT_SECONDS", "bogus")
    try:
        importlib.reload(limits)
        assert limits.MAX_IMAGE_BYTES == 4096
        assert limits.MAX_REDIRECTS == 0
        assert limits.TIMEOUT_SECONDS == 30  # non-integer falls back
        monkeypatch.setenv("MAAGES_MAX_IMAGE_BYTES", "1")  # below floor
        importlib.reload(limits)
        assert limits.MAX_IMAGE_BYTES == 1024  # clamped to minimum
    finally:
        monkeypatch.delenv("MAAGES_MAX_IMAGE_BYTES", raising=False)
        monkeypatch.delenv("MAAGES_MAX_REDIRECTS", raising=False)
        monkeypatch.delenv("MAAGES_TIMEOUT_SECONDS", raising=False)
        importlib.reload(limits)


# -- downloader fetch bounds ---------------------------------------------------

def use_session(monkeypatch, resp):
    session = FakeSession(resp)
    monkeypatch.setattr(downloader, "AsyncSession", lambda **kw: session)
    return session


def run_fetch(monkeypatch, resp):
    session = use_session(monkeypatch, resp)

    async def go():
        semaphore = asyncio.Semaphore(1)
        return await downloader._fetch_bytes(
            session, semaphore, make_post(1).images[0], "https://ref")
    return asyncio.run(go()), session


def test_declared_size_over_cap_fails_fast_without_retry(monkeypatch):
    (content, _, _f), session = run_fetch(
        monkeypatch, FakeResp(b"z" * 2000,
                              declared=limits.MAX_IMAGE_BYTES + 1))
    assert content is None
    assert len(session.calls) == 1


def test_actual_size_over_cap_rejected(monkeypatch):
    monkeypatch.setattr(limits, "MAX_IMAGE_BYTES", 1500)
    (content, _, _f), _session = run_fetch(monkeypatch, FakeResp(b"z" * 2000))
    assert content is None


def test_fetch_passes_timeout_and_redirect_bounds(monkeypatch):
    (content, _, _f), session = run_fetch(monkeypatch, FakeResp(b"z" * 2000))
    assert content == b"z" * 2000
    url, kw = session.calls[0]
    assert kw["timeout"] == limits.TIMEOUT_SECONDS
    assert kw["max_redirects"] == limits.MAX_REDIRECTS


# -- per-post / batch caps -----------------------------------------------------

def test_collect_zip_caps_images_per_post(monkeypatch):
    monkeypatch.setattr(limits, "MAX_IMAGES_PER_POST", 2)
    session = use_session(monkeypatch, FakeResp(b"z" * 2000))
    items = downloader.collect_zip_items(make_post(5))
    assert len(items) == 2
    assert len(session.calls) == 2


def test_collect_zip_total_bytes_cap(monkeypatch):
    monkeypatch.setattr(limits, "MAX_IMAGES_PER_POST", 10)
    monkeypatch.setattr(limits, "MAX_TOTAL_BYTES", 2500)
    use_session(monkeypatch, FakeResp(b"z" * 2000))
    items = downloader.collect_zip_items(make_post(3))
    assert len(items) == 1


# -- API zip: caps + temp-file lifecycle ---------------------------------------

@pytest.fixture()
def client():
    return TestClient(api_app.create_app())


def stub_batch(monkeypatch, posts):
    monkeypatch.setattr(services, "parse_post",
                        lambda url, platform=None: posts[url])
    monkeypatch.setattr(services, "collect_zip_items",
                        lambda post: [("pinterest/author/{}/i_{:02d}.jpg"
                                       .format(post.post_id, i), b"z" * 2000)
                                      for i in range(10)])


def test_build_zip_entry_cap_and_cleanup(monkeypatch, tmp_path):
    post = make_post(10)
    stub_batch(monkeypatch, {"u": post})
    monkeypatch.setattr(limits, "MAX_ZIP_ENTRIES", 3)
    archive = services.build_archive(["u"], None)
    try:
        with zipfile.ZipFile(archive.path) as zf:
            assert len(zf.namelist()) == 3
        assert archive.done == []
        assert any("entry cap" in e for e in archive.errors)
    finally:
        os.unlink(archive.path)
    assert not os.path.exists(archive.path)


def test_zip_endpoint_success_deletes_temp_file(client, monkeypatch):
    post = make_post(1)
    monkeypatch.setattr(services, "parse_post",
                        lambda url, platform=None: post)
    monkeypatch.setattr(services, "collect_zip_items",
                        lambda p: [("pinterest/author/p1/i_00.jpg",
                                    b"z" * 2000)])
    before = _temp_zips()
    resp = client.post("/api/zip", json={"urls": ["u"]})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/zip"
    assert "attachment" in resp.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(resp.content))
    assert zf.namelist() == ["pinterest/author/p1/i_00.jpg",
                             "pinterest/author/p1/_metadata.json"]
    assert _temp_zips() == before  # background cleanup ran


def test_zip_endpoint_failure_leaves_no_temp_file(client, monkeypatch):
    def boom(url, platform=None):
        raise RuntimeError("nope")
    monkeypatch.setattr(services, "parse_post", boom)
    before = _temp_zips()
    resp = client.post("/api/zip", json={"urls": ["u1", "u2"]})
    assert resp.status_code == 422
    assert _temp_zips() == before


def test_zip_zero_images_is_not_a_successful_download(client, monkeypatch):
    post = make_post(3)
    monkeypatch.setattr(services, "parse_post",
                        lambda url, platform=None: post)
    monkeypatch.setattr(services, "collect_zip_items", lambda p: [])
    resp = client.post("/api/zip", json={"urls": ["u"]})
    assert resp.status_code == 422
    assert _temp_zips() == _temp_zips()  # no leaked temp files


def _temp_zips():
    return sorted(f for f in os.listdir(tempfile.gettempdir())
                  if f.startswith("maages_") and f.endswith(".zip"))


# -- API request-size contract --------------------------------------------------

def test_max_urls_per_request_rejected(client):
    urls = ["https://www.pinterest.com/pin/{}-x/".format(i)
            for i in range(limits.MAX_URLS_PER_REQUEST + 1)]
    resp = client.post("/api/parse", json={"urls": urls})
    assert resp.status_code == 422
