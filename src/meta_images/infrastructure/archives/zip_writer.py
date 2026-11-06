"""Temp-file ZIP mechanics without batch policy.

Owns the temp file and the zipfile handle; caps, de-duplication of
source URLs and per-post metadata are application-service decisions
(meta_images.application.services.archive).
"""

import os
import tempfile
import zipfile


class ZipArchive:
    def __init__(self, prefix: str = "maages_"):
        fd, self.path = tempfile.mkstemp(prefix=prefix, suffix=".zip")
        os.close(fd)
        self._zf = zipfile.ZipFile(self.path, "w", zipfile.ZIP_STORED)
        self.entries = 0
        self.total_bytes = 0

    def add(self, name: str, content: bytes | str) -> None:
        self._zf.writestr(name, content)
        self.entries += 1
        if isinstance(content, bytes):
            self.total_bytes += len(content)

    def close(self) -> None:
        self._zf.close()

    def size(self) -> int:
        return os.path.getsize(self.path)
