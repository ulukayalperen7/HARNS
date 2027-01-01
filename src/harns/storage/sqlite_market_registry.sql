CREATE TABLE market_registry_sync (
    digest TEXT PRIMARY KEY NOT NULL CHECK(length(digest) = 64),
    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
    source TEXT NOT NULL,
    source_date TEXT,
    synchronized_at TEXT NOT NULL
) STRICT;

CREATE TABLE market_listings (
    instrument_id TEXT PRIMARY KEY NOT NULL,
    venue TEXT NOT NULL,
    symbol TEXT NOT NULL,
    isin TEXT,
    figi TEXT,
    effective_on TEXT,
    revision TEXT NOT NULL REFERENCES market_registry_sync(digest),
    record TEXT NOT NULL CHECK(json_valid(record)),
    UNIQUE (venue, symbol),
    UNIQUE (venue, isin),
    UNIQUE (figi)
) STRICT;

CREATE INDEX market_registry_source_time ON market_registry_sync(source, synchronized_at);

CREATE INDEX market_prices_symbol_time ON snapshots (
    json_extract(manifest, '$.symbol'),
    julianday(json_extract(json_extract(manifest, '$.details_json'), '$.fetched_at'))
) WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type') = 'daily_prices';

CREATE INDEX market_prices_instrument ON snapshots (json_extract(manifest, '$.instrument_id'))
WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type') = 'daily_prices';
