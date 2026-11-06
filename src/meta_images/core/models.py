from dataclasses import dataclass, field
from typing import Literal

PLATFORMS = ("facebook", "threads", "instagram", "pinterest")

# Mirror of PLATFORMS for API/CLI boundaries; a test asserts consistency.
Platform = Literal["facebook", "threads", "instagram", "pinterest"]

REFERER_BY_PLATFORM = {
    "facebook": "https://www.facebook.com/",
    "threads": "https://www.threads.com/",
    "instagram": "https://www.instagram.com/",
    "pinterest": "https://www.pinterest.com/",
}


@dataclass
class ImageRef:
    image_id: str
    index: int
    width: int = 0
    height: int = 0
    uri: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.image_id,
            "index": self.index,
            "width": self.width,
            "height": self.height,
            "uri": self.uri,
        }


@dataclass
class Post:
    platform: str
    source_url: str
    canonical_url: str
    author: str
    post_id: str
    images: list[ImageRef] = field(default_factory=list)
    caption: str | None = None
    avatar_url: str | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    warning: str | None = None

    @property
    def slug(self) -> str:
        return f"{self.platform}/{self.author}/{self.post_id}"

    @property
    def referer(self) -> str:
        return REFERER_BY_PLATFORM.get(self.platform, "https://www.facebook.com/")

    def to_dict(self) -> dict[str, object]:
        return {
            "platform": self.platform,
            "sourceUrl": self.source_url,
            "canonicalUrl": self.canonical_url.split("?")[0],
            "author": self.author,
            "postId": self.post_id,
            "caption": self.caption,
            "avatarUrl": self.avatar_url,
            "likes": self.likes,
            "comments": self.comments,
            "shares": self.shares,
            "warning": self.warning,
            "images": [i.to_dict() for i in self.images],
        }
