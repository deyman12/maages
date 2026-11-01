from dataclasses import dataclass, field


@dataclass
class ImageRef:
    photo_id: str
    index: int
    width: int
    height: int
    uri: str


@dataclass
class Post:
    source_url: str
    canonical_url: str
    author: str
    post_id: str
    story_fbid: str
    images: list[ImageRef] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return "{}/{}".format(self.author, self.post_id)
