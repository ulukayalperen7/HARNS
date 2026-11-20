# Wiki authoring

## Purpose and scope

Maintain small, actionable session context when code, evidence or decisions change.

## Rules

1. Find the subject owner in the [technical index](README.md).
2. Update the authoritative behavior, acceptance result or decision at that owner.
3. Update the owning index when navigation changes. Record durable blockers in the
   [product checklist](project/product-checklist.md).
4. For a new wiki page, use the [page template](_templates/PAGE.md). Add it to
   the owning context index and the [tree](architecture/file-structure.md). Add a
   context to the root index when it earns a distinct boundary.
5. Record a significant accepted decision through the [existing ADR process](decisions/INDEX.md).
   Keep a single ADR index under `wiki/decisions/`.
6. Keep live documentation in this wiki. Preserve superseded plans and
   dated transcripts through Git history.

## Source anchors

[Context quality](architecture/context-quality.md), [technical index](README.md)
and [product checklist](project/product-checklist.md).

## Verification checklist

- Read the source linked by each changed claim. Check links, workflow and scope.
- Remove redundant context if the owning document already answers the same question.
- Refresh the page date after a substantive edit.

## Related docs

[Page template](_templates/PAGE.md) · [ADR template](_templates/ADR.md).

## Last updated

2026-11-20
