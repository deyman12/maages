"""Domain contracts: the extractor protocol and the URL rules."""

from meta_images.domain.contracts.extractor import Extractor
from meta_images.domain.contracts.url_validation import detect_platform, validate_url

__all__ = ["Extractor", "detect_platform", "validate_url"]
