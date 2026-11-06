"""P1.1 + CLI regression: argument behavior and URL collection."""

import pytest

from meta_images import cli, downloader
from meta_images.core import limits


def parse(argv):
    return cli.build_parser().parse_args(argv)


def test_workers_default():
    assert parse([]).workers == 4


@pytest.mark.parametrize("value", ["1", "4", "32"])
def test_workers_accepts_valid_range(value):
    assert parse(["-w", value]).workers == int(value)


@pytest.mark.parametrize("value", ["0", "-1", "33", "999"])
def test_workers_rejects_out_of_range(value):
    with pytest.raises(SystemExit):
        parse(["-w", value])


@pytest.mark.parametrize("value", ["abc", "2.5", ""])
def test_workers_rejects_non_integer(value):
    with pytest.raises(SystemExit):
        parse(["-w", value])


def test_workers_maximum_follows_limits():
    n = str(limits.MAX_WORKERS)
    assert parse(["-w", n]).workers == limits.MAX_WORKERS
    with pytest.raises(SystemExit):
        parse(["-w", str(limits.MAX_WORKERS + 1)])


def test_download_entry_points_validate_workers(tmp_path):
    for bad in (0, -3, limits.MAX_WORKERS + 1):
        with pytest.raises(ValueError):
            downloader.download_post(_empty_post(), tmp_path, bad)
        with pytest.raises(ValueError):
            downloader.collect_zip_items(_empty_post(), bad)


def _empty_post():
    from meta_images.core.models import Post
    return Post(platform="facebook", source_url="https://fb/x",
                canonical_url="https://fb/x", author="a", post_id="1")


def test_collect_urls_expands_files_dedupes_and_keeps_order(tmp_path):
    listing = tmp_path / "urls.txt"
    listing.write_text("# comment\nhttps://b.example/1\nhttps://a.example/2\n"
                       "not-a-url\n\nhttps://b.example/1\n", encoding="utf-8")
    args = parse([str(listing), "https://c.example/3", "-f", str(listing)])
    assert cli.collect_urls(args) == ["https://b.example/1",
                                      "https://a.example/2",
                                      "https://c.example/3"]


def test_source_choices_are_the_supported_platforms():
    for platform in ("facebook", "threads", "instagram", "pinterest"):
        assert parse(["-s", platform]).source == platform
    with pytest.raises(SystemExit):
        parse(["-s", "tiktok"])
