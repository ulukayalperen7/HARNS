# Course report data dictionary

The packaged, machine-readable dictionary is
[`src/harns/data/report_dictionary.json`](../../../src/harns/data/report_dictionary.json).
Every report package pins its exact bytes and exports data_dictionary.json. It explains
field units and interpretation; it does not certify original data semantics.

Price observations preserve quote asset, price unit, volume unit and adjustment basis.
Index points are distinct from share quotes. Unknown observations are null; they are
not filled with zero or another session's value. Scheduled sessions and source labels
are separate inputs. See [price and provenance policy](provenance.md).

[Named event rates](../research/events/outcome-rates.md) expose their completed-sample denominators.
Positive relative movement is distinct from gap closure; a positive weekly total is
distinct from two positive daily moves. The packaged dictionary bytes remain pinned
independently of source-report contract versions.

Return fields use fractions:0.01 means1%. Relative gaps and benchmark/sector differences
are differences of declared returns. They are not an investable peer portfolio or a
fitted causal abnormal-return estimate. Endpoint outcomes differ from favorable-close
movement within the complete window. Unfinished/gapped windows remain unavailable.

Published/known/assumed-available timestamps have distinct meanings. A local reported
publication time, a video-relative cue time or a later retrieval date cannot silently
become verified historical availability. Quarter-end is not the public disclosure time.
Issuer ratios preserve source-specific definitions, period basis and units; comparable
EBITDA/leverage claims require the corresponding issuer evidence.

Net equity includes executed costs. Commissions are summarized without subtracting them
again. Closed-trade PnL/returns exclude open-position profit. Session volatility, Sharpe,
annualization and closing exposure use the explicit [metric conventions](../research/evaluation/strategy-metrics.md).

Snapshot/run UUIDs pin stored records; SHA-256 references pin exact artifact bytes. Source
assessment, analytical state, operational lifecycle and human disposition are separate
concepts. A stored-view export cannot upgrade any of these. See [package semantics](../research/report-packages.md).
