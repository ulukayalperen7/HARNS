CREATE TABLE research_holdings (
    holding_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    quantity TEXT NOT NULL,
    acquired_on TEXT NOT NULL,
    unit_cost_try TEXT,
    removed INTEGER NOT NULL DEFAULT 0 CHECK (removed IN (0, 1))
);
