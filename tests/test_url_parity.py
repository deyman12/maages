"""P2.8 — Python/TypeScript URL-validation contract parity.

tests/fixtures/url_cases.json is the shared corpus both languages run
against (web/scripts/test-parity.mjs executes the same file against
web/src/lib/validate.ts). Fixing a shape rule on one side without the
other makes one of the two runners fail. Error-message wording is
intentionally NOT part of the contract; valid + platform are.
"""

import json
from pathlib import Path

import pytest

from meta_images.core.registry import detect_platform
from meta_images.core.validation import validate_url

FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "url_cases.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]


def _classify(url, forced):
    try:
        validate_url(url, forced)
        return True
    except ValueError:
        return False


def _case_id(case):
    return "{}|forced={}".format(case["url"], case.get("forced", "-"))


@pytest.mark.parametrize("case", CASES, ids=[_case_id(c) for c in CASES])
def test_shared_corpus(case):
    url = case["url"]
    forced = case.get("forced")
    assert _classify(url, forced) is case["valid"], url
    if "platform" in case:
        assert detect_platform(url) == case["platform"], url
