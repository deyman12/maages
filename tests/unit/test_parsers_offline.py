"""Offline parser tests against tracked, sanitized fixtures.

Fixtures live in tests/fixtures/ (git-tracked): instagram/threads are
synthetic payloads with fake identities and unreachable *.invalid.example
hosts; pinterest is a trimmed real relay payload (public pin, 28 KB).
Missing fixtures fail the run — no silent skips (P1.8).
"""

from pathlib import Path

from meta_images.infrastructure.extractors.platforms.instagram import parse_html as parse_instagram
from meta_images.infrastructure.extractors.platforms.pinterest import parse_html as parse_pinterest
from meta_images.infrastructure.extractors.platforms.threads import parse_html as parse_threads

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _read(name):
    path = FIXTURES / name
    assert path.is_file(), f"tracked fixture missing: {path}"
    return path.read_text(encoding="utf-8", errors="replace")


def test_threads_fixture():
    post = parse_threads(
        _read("threads.html"), "https://www.threads.com/@fixture_poster/post/FIXTURETHREAD1", ""
    )
    assert post.platform == "threads"
    assert post.author == "fixture_poster"
    assert len(post.images) == 4
    assert all(i.uri.startswith("https://") for i in post.images)
    assert post.likes == 555
    assert post.shares == 12
    assert post.caption


def test_instagram_fixture():
    post = parse_instagram(_read("instagram.html"), "https://www.instagram.com/p/FIXTURECODE1/", "")
    assert post.platform == "instagram"
    assert post.author == "fixture_artist"
    assert len(post.images) == 3
    assert post.images[0].width == 2718
    assert post.likes == 4242 and post.comments == 17
    assert post.caption


def test_pinterest_fixture():
    post = parse_pinterest(
        _read("pinterest.html"),
        "https://id.pinterest.com/pin/807551776975961652/",
        "https://www.pinterest.com/pin/807551776975961652/",
    )
    assert post.platform == "pinterest"
    assert post.post_id == "807551776975961652"
    assert post.author == "trulyaccursed"
    assert len(post.images) == 5
    assert len({i.image_id for i in post.images}) == 5  # slot dedupe vs main
    for i in post.images:
        parts = i.uri[len("https://i.pinimg.com/originals/") :].split("/")
        assert parts[:3] == [i.image_id[:2], i.image_id[2:4], i.image_id[4:6]]
        assert parts[3] == i.image_id + ".jpg"
    assert post.shares == 1364
    assert post.caption


def test_pinterest_fixture_contains_no_auth_shaped_secrets():
    text = _read("pinterest.html")
    for marker in ("cookie", "csrf", "token"):
        assert marker not in text.lower(), marker


def test_pinterest_single_image_fallback():
    page = (
        "<html><head>"
        '<meta property="og:image" content="https://i.pinimg.com/'
        '1200x/aa/bb/cc/aabbcc.jpg">'
        "</head><body>no relay data</body></html>"
    )
    post = parse_pinterest(page, "https://www.pinterest.com/pin/42/", "")
    assert post.platform == "pinterest"
    assert post.post_id == "42"
    assert len(post.images) == 1
    assert post.images[0].uri.endswith("/aabbcc.jpg")
    assert post.warning
