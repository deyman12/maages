"""Shared core: models, HTTP helpers and per-platform extractors.

Used by both the CLI (meta_images.cli) and the web API (meta_images.api).
"""

from .models import ImageRef, Post
from .registry import detect_platform, parse_post, parse_posts

__all__ = ["ImageRef", "Post", "detect_platform", "parse_post", "parse_posts"]
