"""Transactional local market registry. Verified updates are additive and dated."""

import json
import sqlite3
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo

from harns.application.snapshots import ArtifactStore
from harns.data.ecb import ECB_CATALOG_URL, ECB_TIMEZONE, ReferenceListing, series_url
from harns.data.listings import ListingError, MarketDirectory, MarketListing, bist_directory
from harns.data.market_reference import ListingUpdate, read_listing_updates
from harns.domain.instruments import AssetClass, InstrumentSpec, SymbolAlias
from harns.domain.reference import DateRange
from harns.storage.sqlite_connection import connect, database_path


def _records(
    connection: sqlite3.Connection, venue: str = "XIST"
) -> Iterable[tuple[MarketListing, date | None]]:
    for row in connection.execute(
        "SELECT * FROM market_listings WHERE venue = ? ORDER BY symbol", (venue,)
    ):
        document = json.loads(row["record"])
        yield (
            MarketListing(
                UUID(row["instrument_id"]),
                row["symbol"],
                document["name"],
                document["sector"],
                InstrumentSpec(
                    row["venue"],
                    AssetClass(document.get("asset_class", "equity")),
                    document.get("quote_asset", "TRY"),
                    isin=row["isin"],
                    base_asset=document.get("base_asset"),
                ),
                document.get("timezone", "Europe/Istanbul"),
                tuple(
                    SymbolAlias(
                        symbol,
                        DateRange(
                            date.fromisoformat(start), date.fromisoformat(end) if end else None
                        ),
                        provider,
                    )
                    for symbol, start, end, provider in document["aliases"]
                ),
                document["status"],
                row["figi"],
                tuple(document.get("observed_tickers", ())),
            ),
            date.fromisoformat(row["effective_on"]) if row["effective_on"] else None,
        )


class SQLiteMarketRegistry:
    def __init__(self, path: Path) -> None:
        self._path = database_path(path)

    def directory(self) -> MarketDirectory:
        bootstrap = bist_directory()
        with connect(self._path) as connection:
            records = {item.identity: item for item, _ in _records(connection)}
            edits = connection.execute(
                "SELECT digest, source, source_date FROM market_registry_sync "
                "WHERE source_date IS NOT NULL ORDER BY digest"
            ).fetchall()
        combined = {item.identity: item for item in bootstrap.listings} | records
        if not records:
            return bootstrap
        return MarketDirectory(
            "xist:"
            + sha256(
                (bootstrap.version + ":" + ":".join(row["digest"] for row in edits)).encode()
            ).hexdigest()
            if edits
            else bootstrap.version,
            max(
                (bootstrap.reviewed_on, *(date.fromisoformat(row["source_date"]) for row in edits))
            ),
            tuple(dict.fromkeys((*bootstrap.sources, *(row["source"] for row in edits)))),
            tuple(sorted(combined.values(), key=lambda item: item.symbol)),
        )

    def sync_export(
        self, raw: bytes, *, source: str, source_date: date, now: datetime, artifacts: ArtifactStore
    ) -> int:
        source = source.strip()
        if not 1 <= len(source) <= 240 or not source.isprintable():
            raise ListingError(
                "Enter the exchange or licensed source and its publication reference."
            )
        if source_date > now.astimezone(ZoneInfo("Europe/Istanbul")).date():
            raise ListingError("Choose a source publication date no later than today.")
        updates = read_listing_updates(raw, source_date)
        reference = artifacts.put(raw)
        artifacts.read(reference)
        return self.sync(
            updates,
            source=source,
            source_date=source_date,
            now=now,
            payload_digest=reference.digest,
        )

    def sync(
        self,
        updates: tuple[ListingUpdate, ...],
        *,
        source: str,
        source_date: date | None,
        now: datetime,
        payload_digest: str,
    ) -> int:
        revision = sha256(
            json.dumps([source, str(source_date), payload_digest]).encode()
        ).hexdigest()
        counts = Counter(item.symbol for item in updates)
        with connect(self._path, write=True) as connection:
            if connection.execute(
                "SELECT 1 FROM market_registry_sync WHERE digest = ?", (revision,)
            ).fetchone():
                connection.execute(
                    "UPDATE market_registry_sync SET synchronized_at = max(synchronized_at, ?) "
                    "WHERE digest = ?",
                    (now.isoformat(), revision),
                )
                return 0
            connection.execute(
                "INSERT INTO market_registry_sync VALUES (?, ?, ?, ?, ?)",
                (
                    revision,
                    payload_digest,
                    source,
                    source_date.isoformat() if source_date else None,
                    now.isoformat(),
                ),
            )
            existing: dict[UUID, tuple[MarketListing, date | None]] = {
                item.identity: (item, None) for item in bist_directory().listings
            }
            existing.update(
                {item.identity: (item, effective) for item, effective in _records(connection)}
            )
            by_isin = {
                item.spec.isin: identity
                for identity, (item, _) in existing.items()
                if item.spec.isin
            }
            by_figi = {item.figi: identity for identity, (item, _) in existing.items() if item.figi}
            by_symbol = _symbols(existing)
            changed = 0
            for update in sorted(updates, key=lambda item: item.effective or date.min):
                stable = by_isin.get(update.isin or ""), by_figi.get(update.figi or "")
                linked = by_symbol.get(update.previous_ticker or "")
                candidates = {identity for identity in (*stable, linked) if identity is not None}
                owner = by_symbol.get(update.symbol)
                if source_date is None and (counts[update.symbol] > 1 or owner or candidates):
                    # Discovery cannot assert a rename, delisting or identity link.
                    continue
                if len(candidates) > 1 or (owner is not None and owner not in candidates):
                    raise ListingError(
                        "The update conflicts with an existing ticker or identifier."
                    )
                if update.previous_ticker is not None and linked is None:
                    raise ListingError("The previous ticker does not match a saved listing.")
                prior = existing.get(next(iter(candidates))) if candidates else None
                if prior is not None:
                    _check_revision(update, *prior)
                listing = update.apply(prior[0] if prior else None)
                if prior is not None and listing == prior[0] and update.effective == prior[1]:
                    continue
                _save(connection, listing, update.effective, revision)
                existing[listing.identity] = listing, update.effective
                if listing.spec.isin:
                    by_isin[listing.spec.isin] = listing.identity
                if listing.figi:
                    by_figi[listing.figi] = listing.identity
                for symbol in listing.lookup_symbols:
                    by_symbol[symbol] = listing.identity
                changed += 1
            return changed

    def latest_sync(self, *, discovery: bool) -> str | None:
        with connect(self._path) as connection:
            predicate = "IS NULL" if discovery else "IS NOT NULL"
            recorded = connection.execute(
                "SELECT max(synchronized_at) FROM market_registry_sync "
                f"WHERE source_date {predicate} AND source <> ?",
                (ECB_CATALOG_URL,),
            ).fetchone()[0]
            return None if recorded is None else str(recorded)

    def fx_directory(self) -> tuple[tuple[tuple[MarketListing, date | None], ...], str | None]:
        with connect(self._path) as connection:
            observed = connection.execute(
                "SELECT max(synchronized_at) FROM market_registry_sync WHERE source = ?",
                (ECB_CATALOG_URL,),
            ).fetchone()[0]
            return tuple(_records(connection, "ECB")), str(observed) if observed else None

    def sync_fx_directory(
        self, listings: tuple[ReferenceListing, ...], *, now: datetime, payload_digest: str
    ) -> None:
        revision = sha256(f"{ECB_CATALOG_URL}:{payload_digest}".encode()).hexdigest()
        newest = max(item.latest for item in listings)
        with connect(self._path, write=True) as connection:
            stamp = now.isoformat()
            previous = connection.execute(
                "SELECT max(synchronized_at) FROM market_registry_sync WHERE source = ?",
                (ECB_CATALOG_URL,),
            ).fetchone()[0]
            if previous and previous > stamp:
                return
            connection.execute(
                "INSERT INTO market_registry_sync VALUES (?, ?, ?, NULL, ?) "
                "ON CONFLICT(digest) DO UPDATE SET synchronized_at=excluded.synchronized_at",
                (revision, payload_digest, ECB_CATALOG_URL, stamp),
            )
            current = {item.symbol: effective for item, effective in _records(connection, "ECB")}
            for entry in listings:
                symbol = f"EUR/{entry.currency}"
                last = current.get(symbol)
                if last is not None and last > entry.latest:
                    continue
                listing = MarketListing(
                    uuid5(NAMESPACE_URL, series_url(entry.currency)),
                    symbol,
                    entry.title,
                    "",
                    InstrumentSpec("ECB", AssetClass.FX, entry.currency, base_asset="EUR"),
                    ECB_TIMEZONE,
                    (),
                    "listed" if entry.latest == newest else "unverified",
                )
                _save(connection, listing, entry.latest, revision)


def _symbols(records: dict[UUID, tuple[MarketListing, date | None]]) -> dict[str, UUID]:
    return {
        symbol: identity
        for identity, (item, _) in records.items()
        for symbol in item.lookup_symbols
    }


def _check_revision(update: ListingUpdate, existing: MarketListing, effective: date | None) -> None:
    assert update.effective is not None
    if (update.isin and existing.spec.isin and update.isin != existing.spec.isin) or (
        update.figi and existing.figi and update.figi != existing.figi
    ):
        raise ListingError(
            "The source changes an existing identifier. Resolve that conflict first."
        )
    if effective is not None and (
        update.effective < effective
        or (
            update.effective == effective
            and (update.symbol, update.status) != (existing.symbol, existing.listing_status)
        )
    ):
        raise ListingError("The listing update would replace a newer or conflicting event.")


def _save(
    connection: sqlite3.Connection, listing: MarketListing, effective: date | None, revision: str
) -> None:
    record = {
        "name": listing.name,
        "sector": listing.sector_label,
        "status": listing.listing_status,
        "observed_tickers": listing.observed_tickers,
        "asset_class": listing.spec.asset_class.value,
        "quote_asset": listing.spec.quote_asset,
        "base_asset": listing.spec.base_asset,
        "timezone": listing.timezone,
        "aliases": [
            (
                alias.symbol,
                alias.effective.start.isoformat(),
                alias.effective.end.isoformat() if alias.effective.end else None,
                alias.provider,
            )
            for alias in listing.aliases
        ],
    }
    connection.execute(
        "INSERT INTO market_listings VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(instrument_id) DO UPDATE SET symbol=excluded.symbol, isin=excluded.isin, "
        "figi=excluded.figi, effective_on=excluded.effective_on, "
        "revision=excluded.revision, record=excluded.record",
        (
            str(listing.identity),
            listing.spec.venue,
            listing.symbol,
            listing.spec.isin,
            listing.figi,
            effective.isoformat() if effective else None,
            revision,
            json.dumps(record, ensure_ascii=False),
        ),
    )
