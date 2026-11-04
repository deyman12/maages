"""Per-platform post-URL shape validation.

Rejects malformed URLs before any HTTP request is spent. Shape rules only —
existence/removal is still discovered by fetching.
"""

import re

PATTERNS = {
    "threads": re.compile(
        r"^https?://(?:www\.|m\.)?threads\.com/"
        r"(?:share/[A-Za-z0-9_-]+|@[A-Za-z0-9._]+/post/[A-Za-z0-9_-]+)/?"
        r"(?:[?#].*)?$"),
    "instagram": re.compile(
        r"^https?://(?:www\.|m\.)?instagram\.com/"
        r"(?:p|reel|reels)/[A-Za-z0-9_-]+/?(?:\?.*)?$"),
    "facebook": re.compile(
        r"^https?://(?:web\.|m\.|www\.)?facebook\.com/"
        r"(?:share/(?:p|photo)/[A-Za-z0-9_-]+/?|"
        r"photo\.php(?:\?.*)?|"
        r"[A-Za-z0-9._%-]+/(?:posts|photos)/[^/?#]+.*|"
        r"story\.php\?.*story_fbid=.*|"
        r"media/set/\?.*set=pcb\..*)"
        r"|^https?://(?:www\.)?fb\.me/[A-Za-z0-9._-]+/?$"),
}

EXAMPLES = {
    "threads": "https://www.threads.com/@user/post/ABC123 or "
               "https://www.threads.com/share/ABC123",
    "instagram": "https://www.instagram.com/p/ABC123/",
    "facebook": "https://www.facebook.com/share/p/ABC123/ or "
                "https://www.facebook.com/user/posts/pfbidXYZ",
}


def validate_url(url: str, platform: str | None = None) -> str:
    """Return the platform if `url` looks like a real post link, else raise."""
    from .registry import detect_platform

    platform = platform or detect_platform(url)
    if not platform:
        raise ValueError(
            "Unsupported URL: only Facebook, Threads and Instagram post "
            "links are accepted — " + url)
    if not PATTERNS[platform].match(url):
        raise ValueError("Not a valid {} post URL: {} (expected: {})".format(
            platform, url, EXAMPLES[platform]))
    return platform
