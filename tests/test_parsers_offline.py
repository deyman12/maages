"""Offline parser tests against saved HTML fixtures (reports/fixtures/).

Fixtures are gitignored dev artifacts; the tests skip when absent.
"""

from pathlib import Path

import pytest

from meta_images.core.instagram import parse_html as parse_instagram
from meta_images.core.pinterest import parse_html as parse_pinterest
from meta_images.core.threads import parse_html as parse_threads

FIXTURES = Path(__file__).resolve().parents[1] / "reports" / "fixtures"


def _read(name):
    path = FIXTURES / name
    if not path.is_file():
        pytest.skip("fixture {} missing".format(name))
    return path.read_text(encoding="utf-8", errors="replace")


def test_threads_fixture():
    post = parse_threads(_read("threads.html"),
                         "https://www.threads.com/share/IacmJJkA6", "")
    assert post.platform == "threads"
    assert post.author != "unknown"
    assert len(post.images) == 4
    assert all(i.uri.startswith("https://") for i in post.images)
    assert post.likes is not None
    assert post.caption


def test_instagram_fixture():
    post = parse_instagram(_read("ig_post.html"),
                           "https://www.instagram.com/p/DfLvOH7FD12/", "")
    assert post.platform == "instagram"
    assert post.author == "miee_cos"
    assert len(post.images) == 3
    assert post.images[0].width == 2718
    assert post.likes and post.comments
    assert post.caption


def test_pinterest_fixture():
    post = parse_pinterest(_read("pinterest.html"),
                           "https://id.pinterest.com/pin/807551776975961652/",
                           "https://www.pinterest.com/pin/807551776975961652/")
    assert post.platform == "pinterest"
    assert post.post_id == "807551776975961652"
    assert post.author == "trulyaccursed"
    assert len(post.images) == 5
    assert len({i.image_id for i in post.images}) == 5  # slot dedupe vs main
    for i in post.images:
        parts = i.uri[len("https://i.pinimg.com/originals/"):].split("/")
        assert parts[:3] == [i.image_id[:2], i.image_id[2:4], i.image_id[4:6]]
        assert parts[3] == i.image_id + ".jpg"
    assert post.shares == 1364
    assert post.caption


def test_pinterest_single_image_fallback():
    page = ('<html><head>'
            '<meta property="og:image" content="https://i.pinimg.com/'
            '1200x/aa/bb/cc/aabbcc.jpg">'
            '</head><body>no relay data</body></html>')
    post = parse_pinterest(page, "https://www.pinterest.com/pin/42/", "")
    assert post.platform == "pinterest"
    assert post.post_id == "42"
    assert len(post.images) == 1
    assert post.images[0].uri.endswith("/aabbcc.jpg")
    assert post.warning
