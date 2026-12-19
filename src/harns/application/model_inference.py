"""Shared limits and the retained study prompt protocol."""

COMPACT_STUDY_PROTOCOL = "compact-study"
MAX_INTERPRETATION_RESPONSE_BYTES = 32768
MODEL_UNAVAILABLE = (
    "No study model provider is configured. Run a deterministic study or inspect saved evidence."
)


class ModelUnavailable(ValueError):
    """A model-backed operation could not generate a response."""
