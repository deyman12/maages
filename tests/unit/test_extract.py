from pathlib import Path

from meta_images.domain.contracts import detect_platform, validate_url
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.extractors.platforms.facebook import extract_images
from meta_images.infrastructure.http.client import deescape
from meta_images.infrastructure.storage import ext_for, filename_for, post_dir, sanitize


def _node(photo_id, height=1372, width=1080):
    uri = f"https://scontent.test.fbcdn.net/v/t39.99422-6/877_{photo_id}_1_n.png?stp=dst-jpg"
    return f'"image":{{"height":{height},"width":{width},"uri":"{uri}"}},"id":"{photo_id}"}}'


def test_extract_images_dedupes_and_orders():
    page = _node("111") + _node("222") + _node("111")
    images = extract_images(page)
    assert [i.image_id for i in images] == ["111", "222"]
    assert [i.index for i in images] == [1, 2]
    assert images[0].width == 1080 and images[0].height == 1372


def test_extract_images_handles_viewer_image_key():
    page = (
        '"viewer_image":{"height":900,"width":600,"uri":'
        '"https://scontent.test.fbcdn.net/a.jpg?b=1"},"id":"42"'
    )
    images = extract_images(deescape(page))
    assert images[0].image_id == "42"


def test_deescape_unifies_escaped_payloads():
    assert '"story_fbid":["9"' in deescape(r"\"story_fbid\":[\"9\"")


def test_content_type_wins_over_url_extension():
    # CDN .png paths actually serve JPEG
    assert ext_for("image/jpeg; charset=binary", "x/a.png?y=1") == "jpg"
    assert ext_for("", "x/a.png") == "png"
    assert ext_for("text/html", "x/a.gif") == "gif"
    assert ext_for("text/html", "x/a.bin") == "jpg"


def test_detect_platform():
    assert detect_platform("https://www.threads.com/share/x") == "threads"
    assert detect_platform("https://www.instagram.com/p/ABC/") == "instagram"
    assert detect_platform("https://web.facebook.com/share/p/x") == "facebook"
    assert detect_platform("https://id.pinterest.com/pin/123/") == "pinterest"
    assert detect_platform("https://pin.it/AbCdEf") == "pinterest"
    assert detect_platform("https://example.com") is None


def test_originals_url_needs_three_hex_segments():
    from meta_images.infrastructure.extractors.platforms.pinterest import _originals_url

    sig = "f2a1b843b718e927bc19db56635382f0"
    assert _originals_url(sig) == ("https://i.pinimg.com/originals/f2/a1/b8/" + sig + ".jpg")


def test_validate_accepts_real_post_urls():
    ok = [
        "https://www.threads.com/share/IacmJJkA6",
        "https://www.threads.com/share/IacmJJkA6/",
        "https://www.threads.com/@eva._00719/post/DfPcVcpH0Y0",
        "https://www.threads.com/@eva._00719/post/DfPcVcpH0Y0?x=1",
        "https://www.instagram.com/p/DfLvOH7FD12/?utm_source=ig_web_copy_link",
        "https://www.instagram.com/reel/DfLvOH7FD12/",
        "https://web.facebook.com/share/p/1J4E7insiY/",
        "https://www.facebook.com/mangakakalot.official/posts/pfbid0ABC",
        "https://www.facebook.com/photo.php?fbid=123",
        "https://www.facebook.com/story.php?story_fbid=122&id=44",
        "https://www.facebook.com/media/set/?set=pcb.122180468162651336",
        "https://fb.me/AbCdEf",
        "https://id.pinterest.com/pin/807551776975961652/",
        "https://www.pinterest.com/pin/807551776975961652",
        "https://pin.it/6b0URWcPT",
    ]
    for url in ok:
        validate_url(url)  # must not raise


def test_validate_rejects_junk_before_any_request():
    bad = [
        ("https://www.threads.com/adbadbasdsa", "threads"),
        ("https://www.threads.com/", "threads"),
        ("https://www.instagram.com/miee_cos/", "instagram"),
        ("https://www.facebook.com/mangakakalot.official/", "facebook"),
        ("https://www.pinterest.com/trulyaccursed/", "pinterest"),
        ("https://i.pinimg.com/originals/f2/a1/b8/x.jpg", "pinterest"),
        ("https://example.com/p/ABC", None),
    ]
    for url, _ in bad:
        try:
            validate_url(url)
        except ValueError:
            continue
        raise AssertionError("should have rejected: " + url)


def test_naming_and_paths():
    post = Post(
        platform="facebook",
        source_url="",
        canonical_url="",
        author="some.page",
        post_id="122180468162651336",
    )
    directory = post_dir(Path("downloads"), post)
    assert (
        str(directory)
        .replace("\\", "/")
        .endswith("downloads/facebook/some.page/122180468162651336")
    )
    assert sanitize("weird/name!!") == "weird_name"


def test_filename_for():
    image = ImageRef(image_id="122180467790651336", index=3, uri="x")
    assert filename_for(image, "jpg") == "122180467790651336_03.jpg"


def test_adapters_satisfy_extractor_contract():
    from meta_images.domain.contracts import Extractor
    from meta_images.infrastructure.extractors.registry import PARSERS

    for key, adapter in PARSERS.items():
        assert isinstance(adapter, Extractor), key
        assert key == adapter.PLATFORM
