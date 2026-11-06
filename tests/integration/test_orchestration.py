"""P1.3 — orchestration boundary: async entry points + loop guard."""

import asyncio

import pytest

from meta_images.application.services import archive, downloading
from meta_images.domain.models import ImageRef, Post


class FakeResp:
    def __init__(self, content):
        self.content = content
        self.status_code = 200
        self.headers = {"Content-Type": "image/jpeg"}


class FakeSession:
    def __init__(self, resp):
        self.resp = resp

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kw):
        return self.resp


def make_post(n):
    return Post(
        platform="pinterest",
        source_url="https://pin.it/x",
        canonical_url="https://www.pinterest.com/pin/p1/",
        author="author",
        post_id="p1",
        images=[
            ImageRef(
                image_id=f"{i:032x}",
                index=i + 1,
                uri=f"https://i.pinimg.com/originals/a/b/c/{i:032x}.jpg",
            )
            for i in range(n)
        ],
    )


def test_sync_entrypoints_refuse_to_run_inside_an_event_loop(monkeypatch, tmp_path):
    for mod in (downloading, archive):
        monkeypatch.setattr(mod, "AsyncSession", lambda **kw: FakeSession(FakeResp(b"z" * 2000)))
    post = make_post(1)

    async def main():
        with pytest.raises(RuntimeError):
            downloading.download_post(post, tmp_path, 1)
        with pytest.raises(RuntimeError):
            archive.collect_zip_items(post, 1)

    asyncio.run(main())


def test_async_entrypoints_work_inside_a_loop(monkeypatch):
    for mod in (downloading, archive):
        monkeypatch.setattr(mod, "AsyncSession", lambda **kw: FakeSession(FakeResp(b"z" * 2000)))

    async def main():
        return await archive.collect_zip_items_async(make_post(2), 2)

    items = asyncio.run(main())
    assert len(items) == 2
