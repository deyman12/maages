"""Result DTO for the archive-creation use case."""

from dataclasses import dataclass, field


@dataclass
class ArchiveResult:
    path: str
    size: int
    errors: list[str] = field(default_factory=list)
    done: list[tuple[str, str, int]] = field(default_factory=list)  # author,post,count
