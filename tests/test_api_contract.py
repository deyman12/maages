"""P0.6 — API input contracts: controlled 4xx, no internal leakage."""

import pytest
from fastapi.testclient import TestClient

from meta_images.api import app as api_app
from meta_images.core import models


@pytest.fixture(scope="module")
def client():
    return TestClient(api_app.create_app())


def test_platform_literal_matches_platforms():
    assert set(models.Platform.__args__) == set(models.PLATFORMS)
    assert set(models.REFERER_BY_PLATFORM) == set(models.PLATFORMS)


def test_image_rejects_unknown_platform(client):
    resp = client.get("/api/image",
                      params={"url": "https://i.pinimg.com/x.jpg",
                              "platform": "tiktok"})
    assert resp.status_code == 422


def test_image_rejects_non_cdn_host_400(client):
    resp = client.get("/api/image",
                      params={"url": "https://evil.com/a.jpg"})
    assert resp.status_code == 400
    assert "host is not an allowed CDN domain" in resp.json()["detail"]


def test_parse_empty_batch_rejected(client):
    assert client.post("/api/parse", json={"urls": []}).status_code == 422


@pytest.mark.parametrize("bad", [
    ["   "],                       # blank after strip
    ["has\nnewline"],              # control characters
    ["https://e.com/" + "x" * 2100],  # over length cap
])
def test_parse_rejects_dirty_entries(client, bad):
    assert client.post("/api/parse", json={"urls": bad}).status_code == 422


def test_parse_rejects_unknown_source(client):
    resp = client.post("/api/parse",
                       json={"urls": ["https://pin.it/abc"],
                             "source": "snapchat"})
    assert resp.status_code == 422


def test_parse_unsupported_host_is_per_post_error(client):
    resp = client.post("/api/parse", json={"urls": ["not-a-url"]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["failures"] == 1
    assert body["posts"][0]["error"].startswith("Unsupported URL")


def test_parse_wrong_source_combo_is_controlled(client):
    resp = client.post("/api/parse",
                       json={"urls": ["https://www.instagram.com/p/abc/"],
                             "source": "facebook"})
    assert resp.status_code == 200
    assert "Not a valid facebook" in resp.json()["posts"][0]["error"]


def test_internal_exception_details_are_collapsed(client, monkeypatch):
    def boom(url, session=None, platform=None):
        raise RuntimeError("<html> secret-ish internals at 10.0.0.5")
    from meta_images import services
    monkeypatch.setattr(services, "parse_post", boom)
    resp = client.post("/api/parse",
                       json={"urls": ["https://pin.it/abc"]})
    error = resp.json()["posts"][0]["error"]
    assert error == "could not process this URL"


def test_zip_rejects_unknown_source(client):
    resp = client.post("/api/zip",
                       json={"urls": ["https://pin.it/abc"],
                             "source": "snapchat"})
    assert resp.status_code == 422


def test_cors_origins_env_config():
    assert api_app.cors_origins({}) == ["*"]
    assert api_app.cors_origins(
        {"MAAGES_CORS_ORIGINS": "https://pages.example, https://x.example"}
    ) == ["https://pages.example", "https://x.example"]
    assert api_app.cors_origins({"MAAGES_CORS_ORIGINS": " ,, "}) == ["*"]


def test_dist_dir_env_override(tmp_path):
    from pathlib import Path
    assert api_app.dist_dir({}) == api_app.DEFAULT_DIST_DIR
    assert api_app.dist_dir({"MAAGES_WEB_DIST": str(tmp_path)}) == Path(
        str(tmp_path))
