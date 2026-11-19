# Event Arithmetic Isolation Plan

**Spec:** docs/superpowers/specs/2026-11-19-event-arithmetic-design.md
**Files:** analytics/arithmetic.py; catchup.py, weekday.py, reversal.py; event arithmetic
regression tests and development/status documentation.

## Review focus

All context fields pinned; no ambient/default traps or rounding leak. Unsupported ranges
fail without publishing partial results. Normal formulas/schemas and actual stored reports
remain unchanged. Shared boundary applies to exactly the three affected studies.

- [x] Observe three hostile DefaultContext regressions RED; pin context and observe GREEN.
- [x] Verify controlled range failures and retained actual report parity.
- [x] Full PG/lint/types, clean installed package and one fresh review.
- [ ] Current-head CI and authorized merge.
