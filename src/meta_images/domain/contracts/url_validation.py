"""Platform detection + per-platform post-URL shape validation.

The URL contract lives in the domain: it rejects malformed URLs before
any HTTP request is spent. Shape rules only — existence/removal is
still discovered by fetching. ``detect_platform`` moved here from the
registry so this module is self-contained (no infrastructure imports).
"""

import re

from meta_images.domain.exceptions import ValidationError

PATTERNS = {
    "threads": re.compile(
        r"^https?://(?:www\.|m\.)?threads\.com/"
        r"(?:share/[A-Za-z0-9_-]+|@[A-Za-z0-9._]+/post/[A-Za-z0-9_-]+)/?"
        r"(?:[?#].*)?$"
    ),
    "instagram": re.compile(
        r"^https?://(?:www\.|m\.)?instagram\.com/"
        r"(?:p|reel|reels)/[A-Za-z0-9_-]+/?(?:\?.*)?$"
    ),
    "facebook": re.compile(
        r"^https?://(?:web\.|m\.|www\.)?facebook\.com/"
        r"(?:share/(?:p|photo)/[A-Za-z0-9_-]+/?|"
        r"photo\.php(?:\?.*)?|"
        r"[A-Za-z0-9._%-]+/(?:posts|photos)/[^/?#]+.*|"
        r"story\.php\?.*story_fbid=.*|"
        r"media/set/\?.*set=pcb\..*)"
        r"|^https?://(?:www\.)?fb\.me/[A-Za-z0-9._-]+/?$"
    ),
    "pinterest": re.compile(
        r"^https?://(?:[a-z]{2,3}\.)?pinterest\.[a-z.]+/pin/(?:[^/?#]+/)?\d+/?"
        r"(?:\?.*)?$"
        r"|^https?://pin\.it/[A-Za-z0-9_-]+/?$"
    ),
}

EXAMPLES = {
    "threads": "https://www.threads.com/@user/post/ABC123 or https://www.threads.com/share/ABC123",
    "instagram": "https://www.instagram.com/p/ABC123/",
    "facebook": "https://www.facebook.com/share/p/ABC123/ or "
    "https://www.facebook.com/user/posts/pfbidXYZ",
    "pinterest": "https://www.pinterest.com/pin/1234567890/ or https://pin.it/ABC12xy",
}


def detect_platform(url: str) -> str | None:
    if re.search(r"threads\.com", url, re.I):
        return "threads"
    if re.search(r"instagram\.com", url, re.I):
        return "instagram"
    if re.search(r"pinterest\.[a-z.]+|pin\.it", url, re.I):
        return "pinterest"
    if re.search(r"facebook\.com|fb\.me", url, re.I):
        return "facebook"
    return None


def validate_url(url: str, platform: str | None = None) -> str:
    """Return the platform if `url` looks like a real post link, else raise."""
    platform = platform or detect_platform(url)
    if not platform:
        raise ValidationError(
            "Unsupported URL: only Facebook, Threads, Instagram and "
            "Pinterest post links are accepted — " + url
        )
    if not PATTERNS[platform].match(url):
        raise ValidationError(
            f"Not a valid {platform} post URL: {url} (expected: {EXAMPLES[platform]})"
        )
    return platform
