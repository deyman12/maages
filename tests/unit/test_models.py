"""P1.9 — domain model invariants (slug, referer, to_dict)."""

from meta_images.domain.models import REFERER_BY_PLATFORM, ImageRef, Post


def make_post(**kw):
    base = {
        "platform": "facebook",
        "source_url": "https://fb.example/share/p/x",
        "canonical_url": "https://www.facebook.com/share/p/x/?igsh=1",
        "author": "Some Author!",
        "post_id": "123 456",
    }
    base.update(kw)
    return Post(**base)


def test_slug_is_the_raw_identity_path_sanitizing_is_storages_job():
    post = make_post()
    assert post.slug == "facebook/Some Author!/123 456"
    from meta_images.infrastructure.storage import safe_slug

    assert safe_slug(post) == "facebook/Some_Author/123_456"


def test_referer_follows_platform_with_safe_fallback():
    assert make_post().referer == REFERER_BY_PLATFORM["facebook"]
    for platform in REFERER_BY_PLATFORM:
        assert make_post(platform=platform).referer == REFERER_BY_PLATFORM[platform]


def test_to_dict_shape_and_image_entries():
    post = make_post(
        caption="hi",
        likes=3,
        images=[
            ImageRef(image_id="a1", index=1, width=10, height=20, uri="https://cdn.example/a1.jpg")
        ],
    )
    data = post.to_dict()
    assert data["platform"] == "facebook"
    assert data["author"] == "Some Author!"
    assert data["postId"] == "123 456"
    assert data["sourceUrl"].startswith("https://fb.example")
    assert "?" not in data["canonicalUrl"]
    assert data["images"][0]["uri"].endswith("a1.jpg")
    assert data["images"][0]["index"] == 1
    assert "warning" in data


def test_empty_optional_fields_stay_none():
    post = make_post()
    data = post.to_dict()
    for key in ("caption", "likes", "comments", "shares"):
        assert data[key] is None


def test_platforms_and_referers_stay_in_lockstep():
    from meta_images.domain import enums

    assert set(enums.PLATFORMS) == set(REFERER_BY_PLATFORM)
    assert set(enums.Platform.__args__) == set(enums.PLATFORMS)
