"""P1.1 + CLI regression: argument behavior and URL collection."""

import sys

import pytest

from meta_images import config
from meta_images.application.services import archive, downloading
from meta_images.interfaces.cli.main import (
    build_parser,
    collect_urls,
    resolve_output,
    run_server,
)


def test_run_server_without_extra_is_controlled(monkeypatch, caplog):
    """§2 CLI-only rule: --server fails with guidance, never a traceback."""
    monkeypatch.setitem(sys.modules, "uvicorn", None)
    assert run_server("127.0.0.1", 8765) == 2
    assert "meta-images[server]" in caplog.text


def parse(argv):
    return build_parser().parse_args(argv)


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
    n = str(config.MAX_WORKERS)
    assert parse(["-w", n]).workers == config.MAX_WORKERS
    with pytest.raises(SystemExit):
        parse(["-w", str(config.MAX_WORKERS + 1)])


def test_download_entry_points_validate_workers(tmp_path):
    for bad in (0, -3, config.MAX_WORKERS + 1):
        with pytest.raises(ValueError):
            downloading.download_post(_empty_post(), tmp_path, bad)
        with pytest.raises(ValueError):
            archive.collect_zip_items(_empty_post(), bad)


def _empty_post():
    from meta_images.domain.models import Post

    return Post(
        platform="facebook",
        source_url="https://fb/x",
        canonical_url="https://fb/x",
        author="a",
        post_id="1",
    )


def test_collect_urls_expands_files_dedupes_and_keeps_order(tmp_path):
    listing = tmp_path / "urls.txt"
    listing.write_text(
        "# comment\nhttps://b.example/1\nhttps://a.example/2\nnot-a-url\n\nhttps://b.example/1\n",
        encoding="utf-8",
    )
    args = parse([str(listing), "https://c.example/3", "-f", str(listing)])
    assert collect_urls(args) == [
        "https://b.example/1",
        "https://a.example/2",
        "https://c.example/3",
    ]


def test_source_choices_are_the_supported_platforms():
    for platform in ("facebook", "threads", "instagram", "pinterest"):
        assert parse(["-s", platform]).source == platform
    with pytest.raises(SystemExit):
        parse(["-s", "tiktok"])


# -- P1.5 output path resolution ----------------------------------------------


def test_output_explicit_flag_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("MAAGES_OUTPUT_DIR", str(tmp_path / "env"))
    got = resolve_output(str(tmp_path / "flag"), env="")
    assert got == tmp_path / "flag"


def test_output_env_var_second(tmp_path):
    assert resolve_output(None, env=str(tmp_path / "env")) == (tmp_path / "env")


def test_output_checkout_default(tmp_path, monkeypatch):
    (tmp_path / "main.py").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    got = resolve_output(None, env="", package_root=tmp_path)
    assert got == tmp_path / "downloads"


def test_output_installed_package_uses_cwd(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    package_root = tmp_path / "site-packages" / "meta_images"
    got = resolve_output(None, env="", package_root=package_root)
    assert got == work / "downloads"
    assert "site-packages" not in str(got)
