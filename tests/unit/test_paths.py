"""Path safety: parsed data must never escape the download root (P0.4)."""

from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.extractors.platforms.pinterest import _images
from meta_images.infrastructure.storage import (
    filename_for,
    post_dir,
    resolve_within,
    safe_slug,
    sanitize,
)

HOSTILE = [
    "../../etc/passwd",
    "..\\..\\windows\\system32",
    "C:\\absolute\\evil",
    "/absolute/path",
    "\x00nul",
    "a" * 300,
    "déjà/vu",
    "...",
    "",
    ".",
]


def test_sanitize_never_yields_traversal():
    for name in HOSTILE:
        clean = sanitize(name)
        assert "/" not in clean and "\\" not in clean
        assert ".." not in clean and "\x00" not in clean
        assert clean != "" and len(clean) <= 80


def test_filename_for_sanitizes_image_id():
    image = ImageRef(image_id="../../evil", index=1, uri="x")
    name = filename_for(image, "jpg")
    assert "/" not in name and "\\" not in name
    assert name.endswith("_01.jpg")


def test_resolve_within_blocks_escapes(tmp_path):
    inner = tmp_path / "dir"
    inner.mkdir()
    assert resolve_within(inner, "ok.jpg") == (inner / "ok.jpg").resolve()
    # names that would climb out resolve to None (defense in depth —
    # filename_for already sanitizes)
    assert resolve_within(inner, "../escape.jpg") is None
    assert resolve_within(inner, "sub/../../escape.jpg") is None


def test_post_dir_contains_hostile_metadata(tmp_path):
    post = Post(
        platform="pinterest",
        source_url="",
        canonical_url="",
        author="../../attacker",
        post_id="..\\..\\x",
        images=[],
    )
    directory = post_dir(tmp_path, post)
    resolved = directory.resolve()
    assert tmp_path.resolve() in resolved.parents
    slug = safe_slug(post)
    assert ".." not in slug and "\\" not in slug and "\x00" not in slug


def test_pinterest_rejects_hostile_payload_fields():
    pin = {
        "__typename": "Pin",
        "carouselData": {
            "carouselSlots": [
                {"imageSignature": "../../etc/passwd"},
                {"imageSignature": "ZZZZ-not-hex"},
                {"imageSignature": "f2a1b843b718e927bc19db56635382f0"},
            ]
        },
        "imageSignature": "evil",
        "images_orig": {"url": "https://attacker.example/payload.exe"},
    }
    images = _images(pin)
    assert [i.image_id for i in images] == ["f2a1b843b718e927bc19db56635382f0"]
    assert all(i.uri.startswith("https://i.pinimg.com/originals/") for i in images)


def test_pinterest_orig_url_must_be_pinimg():
    pin = {
        "images_orig": {"url": "https://i.pinimg.com@evil.com/x.jpg"},
        "imageSignature": "f2a1b843b718e927bc19db56635382f0",
    }
    # signature path wins; even without it the hostile url is dropped
    del pin["imageSignature"]
    assert _images(pin) == []
