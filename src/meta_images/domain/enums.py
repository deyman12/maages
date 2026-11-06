"""Canonical platform vocabulary shared by every layer."""

from typing import Literal

PLATFORMS = ("facebook", "threads", "instagram", "pinterest")

# Mirror of PLATFORMS for API/CLI boundaries; a test asserts consistency.
Platform = Literal["facebook", "threads", "instagram", "pinterest"]
