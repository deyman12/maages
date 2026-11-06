"""Named domain failures.

Both subclass the historical exception types, so callers that caught
ValueError/RuntimeError before this split keep working unchanged.
"""


class ValidationError(ValueError):
    """URL rejected by the platform URL contract before any request."""


class ExtractionError(RuntimeError):
    """Upstream could not be fetched or produced no parseable post."""
