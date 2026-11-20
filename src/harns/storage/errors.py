"""Storage-independent conflicts in immutable publication attempts and identities."""


class PublicationConflict(ValueError):
    """An attempt or immutable identity already refers to different content."""
