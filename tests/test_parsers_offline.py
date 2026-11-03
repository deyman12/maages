"""Offline parser tests against saved HTML fixtures (reports/fixtures/).

Fixtures are gitignored dev artifacts; the tests skip when absent.
"""

from pathlib import Path

import pytest

from meta_images.core.instagram import parse_html as parse_instagram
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
