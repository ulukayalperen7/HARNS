CREATE TABLE market_filters (
    name TEXT NOT NULL PRIMARY KEY CHECK (length(name) BETWEEN 1 AND 48),
    query TEXT NOT NULL CHECK (length(query) <= 80),
    saved_prices INTEGER NOT NULL CHECK (saved_prices IN (0, 1)),
    watchlist_only INTEGER NOT NULL CHECK (watchlist_only IN (0, 1))
) STRICT;
