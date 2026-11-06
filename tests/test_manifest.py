"""P1.4 — manifest semantics: counts, present flags, dedup consistency."""

import json

from meta_images import downloader
from meta_images.core.models import ImageRef, Post
from meta_images.storage import MANIFEST_NAME


class RoutedSession:
    """Returns per-URI responses built from a {uri: bytes|exception} map."""

    def __init__(self, table):
        self.table = table

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kw):
        entry = self.table[url]
        if isinstance(entry, BaseException):
            raise entry

        class Resp:
            status_code = 200
            headers = {"Content-Type": "image/jpeg"}
            content = entry
        return Resp


def make_post(n, post_id="p1"):
    uris = ["https://i.pinimg.com/originals/a/b/c/{:032x}.jpg".format(i)
            for i in range(n)]
    post = Post(platform="pinterest", source_url="https://pin.it/x",
                canonical_url="https://www.pinterest.com/pin/{}/".format(
                    post_id),
                author="author", post_id=post_id,
                images=[ImageRef(image_id="{:032x}".format(i), index=i + 1,
                                 uri=uri) for i, uri in enumerate(uris)])
    return post, uris


def read_manifest(directory):
    return json.loads((directory / MANIFEST_NAME).read_text(encoding="utf-8"))


def run_download(monkeypatch, tmp_path, post, table):
    monkeypatch.setattr(downloader, "AsyncSession",
                        lambda **kw: RoutedSession(table))
    kept, failed = downloader.download_post(post, tmp_path, 2)
    return kept, failed


def files_on_disk(directory):
    return sorted(p.name for p in directory.iterdir()
                  if p.name != MANIFEST_NAME)


def distinct_table(uris):
    return {uri: bytes([i]) * 2000 for i, uri in enumerate(uris)}


def test_fresh_download_counts_and_presence(monkeypatch, tmp_path):
    post, uris = make_post(3)
    kept, failed = run_download(monkeypatch, tmp_path, post,
                                distinct_table(uris))
    directory = tmp_path / "pinterest" / "author" / "p1"
    manifest = read_manifest(directory)
    assert manifest["manifest_version"] == 2
    assert manifest["counts"] == {"discovered": 3, "attempted": 3,
                                  "downloaded": 3, "skipped_existing": 0,
                                  "duplicates_removed": 0, "failed": 0}
    assert manifest["image_count"] == 3
    assert failed == 0 and len(kept) == 3
    assert len(files_on_disk(directory)) == manifest["image_count"]
    assert all(e["present"] for e in manifest["images"])


def test_duplicate_content_is_marked_not_counted(monkeypatch, tmp_path):
    post, uris = make_post(3)
    table = {uris[0]: b"A" * 2000, uris[1]: b"A" * 2000, uris[2]: b"B" * 2000}
    run_download(monkeypatch, tmp_path, post, table)
    directory = tmp_path / "pinterest" / "author" / "p1"
    manifest = read_manifest(directory)
    assert manifest["image_count"] == 2
    assert manifest["counts"]["duplicates_removed"] == 1
    dups = [e for e in manifest["images"] if e.get("duplicate_of")]
    assert len(dups) == 1 and dups[0]["present"] is False
    assert len(files_on_disk(directory)) == 2


def test_rerun_skips_existing_files(monkeypatch, tmp_path):
    post, uris = make_post(3)
    table = distinct_table(uris)
    run_download(monkeypatch, tmp_path, post, table)
    run_download(monkeypatch, tmp_path, post, table)
    manifest = read_manifest(tmp_path / "pinterest" / "author" / "p1")
    assert manifest["counts"]["downloaded"] == 0
    assert manifest["counts"]["skipped_existing"] == 3
    assert manifest["image_count"] == 3


def test_partial_failure_counted_and_not_written(monkeypatch, tmp_path):
    from curl_cffi.requests import exceptions as cex
    post, uris = make_post(3)
    table = {uris[0]: b"A" * 2000, uris[1]: cex.ConnectionError("dead"),
             uris[2]: b"C" * 2000}
    _kept, failed = run_download(monkeypatch, tmp_path, post, table)
    directory = tmp_path / "pinterest" / "author" / "p1"
    manifest = read_manifest(directory)
    assert manifest["counts"]["failed"] == 1
    assert manifest["counts"]["downloaded"] == 2
    assert manifest["image_count"] == len(files_on_disk(directory)) == 2
    assert failed == 1
    assert uris[1].split("/")[-1].split(".")[0] not in {
        e["id"] for e in manifest["images"]}


def test_deleted_file_redownloads_on_next_run(monkeypatch, tmp_path):
    post, uris = make_post(3)
    table = distinct_table(uris)
    run_download(monkeypatch, tmp_path, post, table)
    directory = tmp_path / "pinterest" / "author" / "p1"
    (directory / files_on_disk(directory)[0]).unlink()
    run_download(monkeypatch, tmp_path, post, table)
    manifest = read_manifest(directory)
    assert manifest["counts"]["downloaded"] == 1
    assert manifest["counts"]["skipped_existing"] == 2
