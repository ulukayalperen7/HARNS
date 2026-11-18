# Local KAP financial disclosure evidence

Build a bounded offline evidence importer before canonical fundamental facts/ratios.
Official KAP REST distribution requires contractual authorization; high-volume website
access is not the course's assumed free API. Public financial-summary pages are not a
point-in-time replacement for individual filing versions. This milestone performs no
network request; input is an explicitly supplied local Turkish public-disclosure HTML
DOM capture after normal browser rendering. Streamed raw HTTP with hidden content is
rejected; the importer does not implement a JavaScript renderer or CSS layout engine.

## Approach and files

`data/kap.py` parses visible HTML with the standard HTMLParser, without evaluating
scripts, hydration payloads or following links. A small internal element tree supports
the observed financial table structure. `application/disclosures.py` preserves exact
source bytes and normalized evidence through existing ArtifactStore, and returns a
hash-verifiable manifest. `interfaces/disclosures.py` composes local files and the
existing LocalArtifacts adapter. Add `harns import-kap --input PATH --disclosure-id INT
--artifacts PATH`; no database, new dependency, SQL migration or model call.

Preserve expected disclosure ID and canonical source URL, issuer page route/labels,
FR kind, declared fiscal year/period label, and displayed Gönderim Tarihi as a naive
source-local timestamp. Do not infer its timezone, public availability or ingestion from
the financial period. The source-time/filing-revision status is unverified; published_at,
known_at and source-capture time remain None, strict eligibility remains false. Actual
import time is separate and timezone-aware.

Bind current ID using visible EN navigation links to the same /en/Bildirim/{id}; conflicting
or missing bindings fail. Preserve other disclosure links as raw references without
claiming they mean corrections. Issuer route/labels are source identity evidence, not
verified HARNS issuer/listing mappings. Require unambiguous visible metadata, FR content,
and at least one supported financial table, with a unique per-table role and its own
adjacent header containing presentation unit and consolidated/unconsolidated label.

Each financial table preserves ordered direct rows and cells, including taxonomy key,
cell classes, Turkish text, cell/descendant title attributes, source row/column positions and
row/column spans (including source zero spans, without expanding a grid). Nested label-table
rows are not mistaken for financial rows. Exclude
entire hidden-English, hidden-attribute and inert template/noscript subtrees, and all
script/style content. Each table uses its own immediately preceding header. Empty cells remain empty,
never zero. Preserve distinct YTD/quarter/prior-period headers and dimensional cells;
do not infer normalized facts, units/scales, accounting basis, metrics or growth rates.

Reject malformed identity/required metadata, ambiguous tables/headers, invalid spans,
missing financial content, unsafe source encoding and oversized input (10 MiB). Output
is evidence, not executable HTML or model instructions. Normalize no external claims.
Source files/full imported evidence remain private artifacts, outside Git. Tests use only
authored synthetic HTML. A changed source wrapper must fail visibly rather than guess.

Archive uses SHA-256 content refs and read verification. Identical source imports with
the same import time produce identical manifests. There is no database snapshot/run or
retention entitlement claim. Future canonical fundamental publication and as-of/revision
selection are separate work; course acceptance of official/free source substitution and
authorized retention/redistribution remain open.
