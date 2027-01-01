"""Bounded local desktop operations backed by the financial application."""

import json
import re
from base64 import b64decode
from collections.abc import Callable
from contextlib import ExitStack, suppress
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Lock, RLock
from time import monotonic
from typing import Any, Protocol
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.application.asset_history import (
    AssetHistoryError,
    inspect_asset_history,
    read_retained_series,
    value_retained_holding,
)
from harns.application.catchup_analysis import inspect_catchup_analysis
from harns.application.catchup_requests import CatchUpRequest
from harns.application.chat_context import ChatSelection, ResolvedChatContext
from harns.application.chat_conversations import (
    ChatGeneration,
    ChatSubmission,
    chat_context,
    chat_model_preference,
    chat_title,
)
from harns.application.chat_sessions import ChatSessions, ChatTask
from harns.application.chat_studies import ChatStudies
from harns.application.context_selection import ContextSelectionConfig
from harns.application.cross_instrument_study import (
    LeadLagEventRequest,
    PairCorrelationRegimeRequest,
    inspect_lead_lag_event_analysis,
    inspect_pair_correlation_regime_analysis,
    start_lead_lag_event_analysis,
    start_pair_correlation_regime_analysis,
)
from harns.application.disclosure_analysis import inspect_disclosure_reaction_analysis
from harns.application.disclosure_requests import (
    BoundedDisclosureArtifacts,
    DisclosureReactionRequest,
)
from harns.application.disclosure_research import read_disclosure_evidence
from harns.application.disclosures import import_disclosure
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.issuer_transcription import load_issuer_transcription
from harns.application.lifecycle import LifecycleEvent, LifecycleService
from harns.application.local_chat import LocalChat
from harns.application.market_prices import (
    MarketDataError,
    acquire_licensed_prices,
    import_daily_prices,
)
from harns.application.market_screener import inspect_market_screener, read_screener_bounds
from harns.application.market_window import (
    measure_market_window,
    replay_market_window,
)
from harns.application.model_inference import ModelUnavailable
from harns.application.price_demo import acquire_selected_price
from harns.application.quarantine import quarantine_snapshot
from harns.application.research import CompletedRun
from harns.application.research_context_catalog import (
    ContextSelectionSource,
    ResearchContextCatalog,
)
from harns.application.retained_measurements import (
    CATALOG_TOOL,
    SUMMARIES_TOOL,
    MeasurementQueryError,
    catalog_request,
    measurement_catalog,
    measurement_summaries,
    summary_request,
)
from harns.application.scenario_recipes import (
    ScenarioRequest,
    inspect_scenario_review,
)
from harns.application.scenario_recipes import (
    review_scenario as run_scenario_review,
)
from harns.application.scenario_sources import read_scenario_source
from harns.application.snapshots import (
    ArtifactRef,
    SnapshotManifest,
    canonical_json,
    publish_acquisition,
)
from harns.application.study_errors import StudyModeMismatchError
from harns.application.study_evidence import ClaimVerificationError, StudyEvidence
from harns.application.study_operations import StudyOperations
from harns.application.study_review import (
    ReviewAuthenticationError,
    ReviewHistoryConflict,
    ReviewRequest,
    StudyReview,
)
from harns.application.technical_analysis import (
    inspect_technical_analysis,
    start_technical_analysis,
)
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import (
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.application.weekday_analysis import inspect_weekday_analysis, start_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_archived_calendar, bist_calendar
from harns.data.ecb import EcbDataError
from harns.data.kap import MAX_BYTES as KAP_MAX_BYTES
from harns.data.listings import ListingError
from harns.data.market_reference import (
    MAX_REGISTRY_BYTES,
    OPENFIGI_SOURCE,
    openfigi_discovery,
)
from harns.data.providers import ProviderError
from harns.data.transcripts import MAX_CONTEXT_BYTES
from harns.data.twelve_data import TWELVE_DATA
from harns.domain.calendar import CalendarCoverageError
from harns.domain.context import ContextSource
from harns.domain.prices import BASIS, UNADJUSTED_BASIS, PriceRequest
from harns.domain.reference import identifier
from harns.interfaces.chat_study_result import weekday_chat_result
from harns.interfaces.desktop_reports import render_scenario_report
from harns.interfaces.fx_markets import FxMarkets
from harns.interfaces.study_evidence import build_study_interpretation
from harns.interfaces.weekday_report import render_weekday_report
from harns.storage.artifacts import LocalArtifacts
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_context_catalog import SQLiteContextCatalog
from harns.storage.sqlite_conversations import SQLiteConversationStore
from harns.storage.sqlite_disclosures import SQLiteDisclosureCatalog
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_market_registry import SQLiteMarketRegistry
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_portfolio import ResearchHolding, SQLiteResearchPortfolio
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_reviews import SQLiteStudyReviews
from harns.storage.sqlite_workspace import (
    ASSET_SNAPSHOT_LIMIT,
    WORKSPACE_RUN_LIMIT,
    MarketFilter,
    MarketFilterError,
    SQLiteWorkspaceCatalog,
    snapshot_projection,
)


def _bounded_json(value: object) -> None:
    def check(item: object) -> None:
        if type(item) is dict:
            for key, child in item.items():
                if type(key) is not str:
                    raise ValueError("JSON keys required")
                check(child)
        elif type(item) is list:
            for child in item:
                check(child)
        elif item is not None and type(item) not in (str, int, float, bool):
            raise ValueError("JSON values required")

    check(value)
    if len(json.dumps(value, allow_nan=False).encode("utf-8")) > 65536:
        raise ValueError("payload size limit")


def _uuid(value: object) -> UUID:
    result = UUID(require_string(value))
    identifier(result)
    return result


def _date(value: object) -> date:
    text = require_string(value)
    result = date.fromisoformat(text)
    if result.isoformat() != text:
        raise ValueError("ISO date required")
    return result


def _context_instant(value: object) -> datetime:
    result = datetime.fromisoformat(require_string(value))
    if result.utcoffset() is None:
        raise ValueError("context timestamp requires a UTC offset")
    return result.astimezone(UTC)


def _error(error: Exception) -> dict[str, Any]:
    if isinstance(error, AssetHistoryError):
        code, message = "invalid_asset_history", str(error)
    elif isinstance(error, MarketDataError):
        code, message = "price_data_unavailable", str(error)
    elif isinstance(error, EcbDataError):
        code, message = "fx_data_unavailable", str(error)
    elif isinstance(error, CalendarCoverageError):
        code, message = "invalid_request", str(error)
    elif isinstance(error, ListingError):
        code, message = "instrument_unavailable", str(error)
    elif isinstance(error, MarketFilterError):
        code, message = "invalid_market_filter", str(error)
    elif isinstance(error, MeasurementQueryError):
        code, message = "invalid_measurement_query", str(error)
    elif isinstance(error, ClaimVerificationError):
        code, message = "claim_verification_failed", str(error)
    elif isinstance(error, ReviewAuthenticationError):
        code, message = "review_authentication_required", str(error)
    elif isinstance(error, ReviewHistoryConflict):
        code, message = "review_history_conflict", str(error)
    elif isinstance(error, StudyModeMismatchError):
        code, message = "study_mode_mismatch", str(error)
    elif isinstance(error, PublicationConflict) or (
        isinstance(error, ValueError) and "conflict" in str(error)
    ):
        code, message = (
            "conflict",
            "This operation identity belongs to a different request. Start a new operation.",
        )
    elif isinstance(error, ProviderError) and str(error) == "rate_limit":
        code, message = "price_rate_limit", "The price source is busy. Wait before trying again."
    elif isinstance(error, ProviderError):
        code, message = (
            "provider_error",
            "Price data could not be acquired. Retry the same request later.",
        )
    elif isinstance(error, KeyError):
        code, message = (
            "not_found",
            "The local record was not found. Refresh the workspace.",
        )
    elif isinstance(error, (ValueError, TypeError, RecursionError, OverflowError)):
        code, message = (
            "invalid_request",
            "The request or retained record is invalid. Check the selected source and parameters.",
        )
    else:
        code, message = (
            "workspace_error",
            "The local operation could not complete. "
            "Retained records remain available; retry the same request.",
        )
    return {"ok": False, "error": {"code": code, "message": message}}


def _operation_error(error: Exception) -> dict[str, Any]:
    result = _error(error)
    if result["error"]["code"] == "conflict":
        result["error"]["message"] = (
            "The operation state changed. Check the same operation identity to reconcile its "
            "outcome; do not create a replacement request."
        )
    return result


class MarketKeyStore(Protocol):
    def has(self, provider: str) -> bool: ...
    def read(self, provider: str) -> str: ...
    def write(self, provider: str, key: str) -> None: ...
    def remove(self, provider: str) -> None: ...


class DesktopAPI:
    def __init__(
        self,
        workspace: Path,
        *,
        mcp_command: tuple[str, ...] | None = None,
        mcp_tools: tuple[str, ...] | None = None,
        study_model_profile: dict[str, str] | None = None,
        generate_study: Callable[[bytes], bytes] | None = None,
        authenticate_review: Callable[[str], str | None] | None = None,
        market_keys: MarketKeyStore | None = None,
    ) -> None:
        self._workspace = workspace.resolve()
        self._workspace.mkdir(parents=True, exist_ok=True)
        self._artifacts = LocalArtifacts(self._workspace / "artifacts")
        database = self._workspace / "harns.sqlite"
        self._research = SQLiteResearchStore(database)
        self._research.migrate()
        self._lifecycle = SQLiteLifecycleStore(database)
        self._catalog = SQLiteWorkspaceCatalog(database)
        self._instruments = SQLiteMarketRegistry(database)
        self._fx = FxMarkets(self._instruments, self._catalog, self._research, self._artifacts)
        self._market_keys = market_keys
        self._portfolio = SQLiteResearchPortfolio(database)
        self._disclosure_catalog = SQLiteDisclosureCatalog(database)
        self._context_catalog = ResearchContextCatalog(
            self._artifacts, SQLiteContextCatalog(database)
        )
        self._calendar = bist_calendar()
        self._study_operations = StudyOperations(
            SQLiteOperationStore(database),
            self._artifacts,
            self._research,
            self._lifecycle,
            self._research,
            calendar=self._calendar,
        )
        self._study_evidence = StudyEvidence(
            self._artifacts,
            SQLiteStudyEvidence(database),
            lambda run_id: self._verified_view(run_id)[0],
        )
        self._study_interpretation = build_study_interpretation(
            self._study_evidence,
            self._artifacts,
            database,
            profile=study_model_profile,
            generate=generate_study,
        )
        self._interpretation_lock = Lock()
        self._study_review = StudyReview(
            self._study_interpretation,
            SQLiteStudyReviews(database),
            authenticate_review,
            self._artifacts,
            self._lifecycle,
        )
        self._review_lock = Lock()
        self._capture_lock = RLock()
        self._price_cooldown = 0.0
        self._licensed_price_cooldown = 0.0
        self._mcp_tools = mcp_tools
        self._mcp_command = mcp_command
        self._model_connected = False
        self._chat = LocalChat(
            self._chat_tool,
            self._resolve_chat_context,
            study_factory=ChatStudies(
                self._study_operations,
                lambda run_id: self._chat_tool("inspect_run", {"run_id": run_id}),
            ),
            market_window=self.measure_market_window,
        )
        self._chat_sessions = ChatSessions(self._chat)
        self._chat_conversations = SQLiteConversationStore(database)

    def _close(self) -> None:
        self._chat_sessions.close()

    def get_research_portfolio(self) -> dict[str, Any]:
        try:
            return {
                "ok": True,
                "data": {"holdings": [asdict(item) for item in self._portfolio.holdings()]},
            }
        except Exception as error:
            return _error(error)

    def add_research_holding(self, payload: object) -> dict[str, Any]:
        try:
            data = require_fields(
                payload, {"holding_id", "symbol", "quantity", "acquired_on", "unit_cost_try"}
            )
            cost = data["unit_cost_try"]
            symbol = require_string(data["symbol"])
            listing = self._instruments.directory().resolve(symbol)
            if listing.symbol != symbol or listing.listing_status != "listed":
                raise ListingError("Select a currently listed equity for a new holding.")
            holding = ResearchHolding(
                require_string(data["holding_id"]),
                require_string(data["symbol"]),
                require_string(data["quantity"]),
                require_string(data["acquired_on"]),
                None if cost is None else require_string(cost),
            )
            self._portfolio.add(holding)
            return {"ok": True, "data": asdict(holding)}
        except Exception as error:
            return _error(error)

    def remove_research_holding(self, payload: object) -> dict[str, Any]:
        try:
            data = require_fields(payload, {"holding_id"})
            holding_id = require_string(data["holding_id"])
            if str(UUID(holding_id)) != holding_id:
                raise ValueError("A canonical holding UUID is required.")
            self._portfolio.remove(holding_id)
            return {"ok": True, "data": {"holding_id": holding_id}}
        except Exception as error:
            return _error(error)

    def value_research_holding(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            data = require_fields(
                payload, {"holding_id", "snapshot_id", "session", "assume_share_basis"}
            )
            if data["assume_share_basis"] is not True:
                raise AssetHistoryError(
                    "Confirm the holding uses the source's adjusted share basis."
                )
            holding_id = str(_uuid(data["holding_id"]))
            holding = next(
                (item for item in self._portfolio.holdings() if item.holding_id == holding_id), None
            )
            if holding is None:
                raise KeyError("holding unavailable")
            session = _date(data["session"])
            if session < _date(holding.acquired_on):
                raise AssetHistoryError(
                    "Choose a session on or after the holding's acquisition date."
                )
            snapshot_id = _uuid(data["snapshot_id"])
            snapshot = self._research.get_snapshot(snapshot_id)
            if snapshot.snapshot_id != snapshot_id:
                raise ValueError("portfolio snapshot identity mismatch")
            bar, value = value_retained_holding(
                snapshot,
                self._instruments.directory().resolve(holding.symbol).stored_symbols,
                Decimal(holding.quantity),
                session,
                self._artifacts,
                calendar=self._calendar,
            )
            return {
                "ok": True,
                "data": {
                    "holding_id": holding_id,
                    "quantity": holding.quantity,
                    "snapshot_id": str(snapshot_id),
                    "session": session.isoformat(),
                    "close_try": str(bar.close),
                    "value_try": str(value),
                    "basis": bar.basis,
                    "point_in_time_eligible": False,
                },
            }
        except Exception as error:
            return _error(error)

    def get_fx_catalog(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            return {"ok": True, "data": self._fx.catalog(payload)}
        except Exception as error:
            return _error(error)

    def get_fx_rates(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            return {"ok": True, "data": self._fx.prices(payload)}
        except Exception as error:
            return _error(error)

    def analyze_fx_reference(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            return {"ok": True, "data": self._fx.analyze(payload)}
        except Exception as error:
            return _error(error)

    def replay_fx_reference(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            return {"ok": True, "data": self._fx.replay(payload)}
        except Exception as error:
            return _error(error)

    def get_fx_reports(self) -> dict[str, Any]:
        try:
            return {"ok": True, "data": self._fx.reports()}
        except Exception as error:
            return _error(error)

    def get_asset_catalog(self) -> dict[str, Any]:
        try:
            directory = self._instruments.directory()
            listings = directory.listings
            prices = self._catalog.price_symbols(
                tuple(alias for listing in listings for alias in listing.stored_symbols)
            )
            watched = self._catalog.watched_symbols()
            today = datetime.now(ZoneInfo(self._calendar.timezone)).date()
            coverage = self._calendar.coverage
            last_session = None
            if coverage.start < today and (coverage.end is None or today <= coverage.end):
                recent = self._calendar.sessions(
                    max(coverage.start, today - timedelta(days=45)), today
                )
                last_session = recent[-1].isoformat() if recent else None
            return {
                "ok": True,
                "data": {
                    "assets": [listing.public() for listing in listings],
                    "selection_semantics": "workspace_market_registry",
                    "directory_version": directory.version,
                    "reviewed_on": directory.reviewed_on.isoformat(),
                    "directory_sources": list(directory.sources),
                    "listing_sync_at": self._instruments.latest_sync(discovery=False),
                    "discovery_sync_at": self._instruments.latest_sync(discovery=True),
                    "last_importable_date": (today - timedelta(days=1)).isoformat(),
                    "latest_scheduled_session": last_session,
                    "calendar_start": self._calendar.coverage.start.isoformat(),
                    "calendar_end_exclusive": self._calendar.coverage.end.isoformat()
                    if self._calendar.coverage.end
                    else None,
                    "symbols_with_prices": [
                        listing.symbol
                        for listing in listings
                        if prices.intersection(listing.stored_symbols)
                    ],
                    "watched_symbols": [
                        listing.symbol
                        for listing in listings
                        if watched.intersection(listing.lookup_symbols)
                    ],
                    "saved_filters": [asdict(item) for item in self._catalog.market_filters()],
                },
            }
        except Exception as error:
            return _error(error)

    def discover_market_instruments(self, payload: object) -> dict[str, Any]:
        try:
            args = require_fields(payload, {"query", "authorized"})
            query = require_string(args["query"]).strip()
            if (
                args["authorized"] is not True
                or not 2 <= len(query) <= 80
                or not query.isprintable()
            ):
                raise ListingError("Choose a public ticker or company name of 2 to 80 characters.")
            digest, updates, has_more = openfigi_discovery(query)
            changed = self._instruments.sync(
                updates,
                source=OPENFIGI_SOURCE,
                source_date=None,
                now=datetime.now(UTC),
                payload_digest=digest,
            )
            return {"ok": True, "data": {"changed": changed, "has_more": has_more}}
        except Exception as error:
            return _error(error)

    def sync_market_registry(self, payload: object) -> dict[str, Any]:
        try:
            args = require_fields(payload, {"source", "source_date", "csv", "authorized"})
            if args["authorized"] is not True:
                raise ListingError("Confirm your permission to retain the listing update.")
            encoded = require_string(args["csv"])
            if len(encoded) > 4 * ((MAX_REGISTRY_BYTES + 2) // 3):
                raise ListingError("Choose a listing CSV up to 512 KiB.")
            try:
                raw = b64decode(encoded, validate=True)
            except ValueError:
                raise ListingError("The listing CSV could not be read.") from None
            changed = self._instruments.sync_export(
                raw,
                source=require_string(args["source"]),
                source_date=_date(args["source_date"]),
                now=datetime.now(UTC),
                artifacts=self._artifacts,
            )
            return {"ok": True, "data": {"changed": changed}}
        except Exception as error:
            return _error(error)

    def get_market_screener(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            args = require_fields(payload, {"session", "bounds"})
            session = _date(args["session"])
            self._calendar.sessions(session, session + timedelta(days=1))
            bounds = read_screener_bounds(args["bounds"])
            aliases = {}
            for listing in self._instruments.directory().listings:
                if listing.listing_status == "listed":
                    with suppress(ListingError):
                        aliases[listing.symbol] = listing.provider_symbol(
                            "yahoo", session, session + timedelta(days=1)
                        )
            snapshots = self._catalog.screener_snapshots(tuple(aliases.values()), session)
            rows = inspect_market_screener(
                session,
                bounds,
                {symbol: snapshots.get(alias) for symbol, alias in aliases.items()},
                self._artifacts,
                calendar=self._calendar,
            )
            return {"ok": True, "data": {"session": session.isoformat(), "rows": rows}}
        except Exception as error:
            return _error(error)

    def set_asset_watched(self, payload: object) -> dict[str, Any]:
        try:
            document = require_fields(payload, {"symbol", "watched"})
            symbol = require_string(document["symbol"])
            listing = self._instruments.directory().resolve(symbol)
            if listing.symbol != symbol:
                raise ListingError("Select the current directory ticker.")
            watched = document["watched"]
            if not isinstance(watched, bool):
                raise ValueError("Watchlist selection must be a boolean.")
            self._catalog.set_watched(symbol, watched, previous=listing.lookup_symbols)
            return {"ok": True, "data": {"symbol": symbol, "watched": watched}}
        except Exception as error:
            return _error(error)

    @staticmethod
    def _market_filter_name(raw: object) -> str:
        name = require_string(raw).strip()
        if not 1 <= len(name) <= 48 or not name.isprintable():
            raise MarketFilterError("Enter a filter name of 1 to 48 printable characters.")
        return name

    def save_market_filter(self, payload: object) -> dict[str, Any]:
        try:
            document = require_fields(payload, {"name", "query", "saved_prices", "watchlist_only"})
            name = self._market_filter_name(document["name"])
            query = require_string(document["query"]).strip()
            if query and (len(query) > 80 or not query.isprintable()):
                raise MarketFilterError("Search filters allow up to 80 printable characters.")
            saved_prices, watchlist_only = document["saved_prices"], document["watchlist_only"]
            if not isinstance(saved_prices, bool) or not isinstance(watchlist_only, bool):
                raise MarketFilterError("Select the filters to save.")
            selected = MarketFilter(name, query, saved_prices, watchlist_only)
            self._catalog.save_market_filter(selected)
            return {"ok": True, "data": asdict(selected)}
        except Exception as error:
            return _error(error)

    def remove_market_filter(self, payload: object) -> dict[str, Any]:
        try:
            document = require_fields(payload, {"name"})
            name = self._market_filter_name(document["name"])
            self._catalog.remove_market_filter(name)
            return {"ok": True, "data": {"name": name}}
        except Exception as error:
            return _error(error)

    def _asset_study_links(self, identities: set[UUID]) -> list[dict[str, object]]:
        links: list[dict[str, object]] = []
        if not identities:
            return links
        for row in self._catalog.runs():
            if row["state"] != "HUMAN_REVIEW_PENDING":
                continue
            try:
                run = self._lifecycle.get(_uuid(row["run_id"]))
                if run.state != "HUMAN_REVIEW_PENDING" or run.configuration.size > 65536:
                    continue
                config = read_json(self._artifacts.read(run.configuration))
                if not isinstance(config, dict) or config.get("workflow") != run.policy.name:
                    continue
                if run.policy.name == "retained_scenario_review":
                    scenario = ScenarioRequest.from_dict(config["request"])
                    source = self._research.get_run(scenario.source_run_id)
                    if source.to_dict() != config["source_run"]:
                        continue
                    snapshots, kind, as_of = source.snapshot_ids, scenario.kind, scenario.as_of
                elif run.policy.name == "weekday_analysis":
                    weekday = WeekdayRequest.from_dict(config["request"])
                    snapshots, kind, as_of = (weekday.snapshot_id,), "weekday", weekday.config.as_of
                elif run.policy.name == "technical_analysis":
                    technical = TechnicalRequest.from_dict(config["request"])
                    snapshots, kind, as_of = (
                        (technical.snapshot_id,),
                        "technical-events",
                        technical.config.as_of,
                    )
                elif run.policy.name == "catchup_analysis":
                    catchup = CatchUpRequest.from_dict(config["request"])
                    snapshots, kind, as_of = catchup.snapshot_ids, "catch-up", catchup.config.as_of
                elif run.policy.name == "disclosure_reaction_analysis":
                    disclosure = DisclosureReactionRequest.from_dict(config["request"])
                    snapshots, kind, as_of = (
                        disclosure.snapshot_ids,
                        "disclosure-reaction",
                        disclosure.as_of,
                    )
                elif run.policy.name == "fx_stock_analysis":
                    fx = FxStockRequest.from_dict(config["request"])
                    snapshots, kind, as_of = (fx.snapshot_id,), "fx-stock", fx.config.as_of
                elif run.policy.name == "lead_lag_event_analysis":
                    ll = LeadLagEventRequest.from_dict(config["request"])
                    snapshots, kind, as_of = ll.snapshot_ids, "lead-lag-event", ll.config.as_of
                elif run.policy.name == "pair_correlation_regime_analysis":
                    pc = PairCorrelationRegimeRequest.from_dict(config["request"])
                    snapshots, kind, as_of = (
                        pc.snapshot_ids,
                        "pair-correlation-regime",
                        pc.config.as_of,
                    )
                else:
                    continue
                for snapshot_id in snapshots:
                    if snapshot_id in identities:
                        links.append(
                            {
                                "run_id": str(run.run_id),
                                "snapshot_id": str(snapshot_id),
                                "kind": kind,
                                "assessment": run.assessment,
                                "as_of": as_of.isoformat(),
                            }
                        )
            except (ValueError, TypeError, KeyError):
                # Missing or inconsistent configurations cannot supply a source link.
                continue
        return links

    def get_asset_sources(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            symbol = require_string(require_fields(payload, {"symbol"})["symbol"])
            if re.fullmatch(r"[A-Z0-9]{2,12}", symbol) is None:
                raise ListingError("Use an exchange ticker to open saved prices.")
            listing = self._instruments.directory().resolve(symbol)
            snapshots = self._catalog.snapshots(provider_symbols=listing.stored_symbols)
            studies = self._asset_study_links({_uuid(item["snapshot_id"]) for item in snapshots})
            return {
                "ok": True,
                "data": {
                    "snapshots": snapshots,
                    "studies": studies,
                    "snapshot_limit": ASSET_SNAPSHOT_LIMIT,
                    "study_scan_limit": WORKSPACE_RUN_LIMIT,
                },
            }
        except Exception as error:
            return _error(error)

    def get_asset_history(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            args = require_fields(payload, {"snapshot_id", "start", "as_of", "compare_snapshot_id"})
            snapshot_id = _uuid(args["snapshot_id"])
            snapshot = self._research.get_snapshot(snapshot_id)
            if snapshot.snapshot_id != snapshot_id:
                raise ValueError("chart snapshot identity mismatch")
            compare = args["compare_snapshot_id"]
            comparison = None
            if compare is not None:
                comparison_id = _uuid(compare)
                comparison = self._research.get_snapshot(comparison_id)
                if comparison.snapshot_id != comparison_id:
                    raise ValueError("chart comparison snapshot identity mismatch")
            directory = self._instruments.directory()
            for retained in (snapshot, comparison):
                if retained is not None:
                    try:
                        listing = directory.resolve(retained.symbol)
                    except ListingError:
                        raise AssetHistoryError(
                            "Select prices for a retained BIST listing."
                        ) from None
                    if retained.symbol not in listing.stored_symbols:
                        raise AssetHistoryError("Select prices for a retained BIST listing.")
            history = inspect_asset_history(
                snapshot,
                _date(args["start"]),
                _date(args["as_of"]),
                comparison,
                self._artifacts,
                calendar=self._calendar,
            )
            return {
                "ok": True,
                "data": history
                | {
                    "snapshot": snapshot_projection(snapshot),
                    "comparison": snapshot_projection(comparison) if comparison else None,
                },
            }
        except Exception as error:
            return _error(error)

    def get_workspace(self) -> dict[str, Any]:
        try:
            studies = []
            kinds = {
                "sector_catchup_price_event_study": "catch-up",
                "weekday_pattern_event_study": "weekday",
                "technical_event_catalog_study": "technical-events",
                "disclosure_price_reaction_event_study": "disclosure-reaction",
                "fx_stock_descriptive_relationship": "fx-stock",
            }
            for source in self._catalog.studies():
                try:
                    report = self._report(source)
                    kind = kinds.get(report.get("workflow", ""))
                    if kind is None:
                        continue
                    raw_cutoff = report["parameters"]["as_of"]
                    cutoff = (
                        date.fromisoformat(raw_cutoff)
                        if kind in {"catch-up", "weekday", "technical-events"}
                        else datetime.fromisoformat(raw_cutoff)
                    )
                    read_scenario_source(
                        kind,
                        source.run_id,
                        cutoff,
                        report["mode"] != "strict",
                        self._artifacts,
                        self._research,
                        calendar=self._calendar,
                    )
                    symbols = ", ".join(
                        self._research.get_snapshot(identity).symbol
                        for identity in source.snapshot_ids
                    )
                except (ValueError, KeyError, TypeError):
                    continue
                studies.append(
                    {
                        "run_id": str(source.run_id),
                        "kind": kind,
                        "symbol": symbols,
                        "as_of": cutoff.isoformat(),
                        "mode": report["mode"],
                    }
                )
            runs = self._catalog.runs()
            for run in runs:
                if run["policy"] == "retained_scenario_review":
                    saved = self._lifecycle.get(_uuid(run["run_id"]))
                    if saved.configuration.size > 65536:
                        raise ValueError("configuration size limit")
                    configuration = read_json(self._artifacts.read(saved.configuration))
                    if not isinstance(configuration, dict):
                        raise ValueError("recipe configuration object required")
                    run["kind"] = ScenarioRequest.from_dict(configuration["request"]).kind
            return {
                "ok": True,
                "data": {
                    "snapshots": self._catalog.snapshots(),
                    "studies": studies,
                    "runs": runs,
                    "runtime": {"local": True, "model_connected": self._model_connected},
                },
            }
        except Exception as error:
            return _error(error)

    def _disclosure_input(self, ref: ArtifactRef) -> dict[str, Any]:
        if ref.size > 16 * 1024 * 1024:
            raise ValueError("disclosure evidence size limit")
        source, _ = read_disclosure_evidence(ref, BoundedDisclosureArtifacts(self._artifacts))
        issuer = ", ".join(source.issuer_labels)
        return {
            "ref": asdict(ref),
            "disclosure_id": source.disclosure_id,
            "issuer_ref": source.issuer_path,
            "title": f"{issuer} · {source.fiscal_year} {source.period_label}",
            "published_at": source.published_at,
            "reported_local_time": source.reported_local_time,
        }

    def verify_disclosure_input(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            ref = artifact_ref(require_fields(payload, {"ref"})["ref"])
            record = self._disclosure_input(ref)
            self._disclosure_catalog.add(ref)
            return {"ok": True, "data": record}
        except Exception as error:
            return _error(error)

    def import_disclosure_input(self, payload: object) -> dict[str, Any]:
        try:
            document = require_fields(payload, {"disclosure_id", "content_base64"})
            identity = document["disclosure_id"]
            content = require_string(document["content_base64"])
            if (
                type(identity) is not int
                or not 0 < identity <= 2147483647
                or len(content) > 4 * ((KAP_MAX_BYTES + 2) // 3)
            ):
                raise ValueError("invalid disclosure ID or file size")
            imported = import_disclosure(
                b64decode(content, validate=True), identity, datetime.now(UTC), self._artifacts
            )
            record = self._disclosure_input(imported.evidence)
            self._disclosure_catalog.add(imported.evidence)
            return {"ok": True, "data": record}
        except Exception as error:
            return _error(error)

    def retain_issuer_manifest(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            manifest = canonical_json(require_fields(payload, {"manifest"})["manifest"])
            load_issuer_transcription(manifest, BoundedDisclosureArtifacts(self._artifacts))
            ref = self._artifacts.put(manifest)
            return {"ok": True, "data": {"ref": asdict(ref)}}
        except Exception as error:
            return _error(error)

    def get_disclosure_catalog(self) -> dict[str, Any]:
        try:
            records: dict[str, dict[str, Any]] = {}
            bundles: list[dict[str, Any]] = []
            seen: set[str] = set()
            saved_requests: set[bytes] = set()
            limit = 64
            report_budget = 32 * 1024 * 1024
            truncated = False

            def add_input(ref: ArtifactRef) -> None:
                nonlocal truncated
                if ref.digest in seen:
                    return
                if len(seen) >= limit:
                    truncated = True
                    return
                seen.add(ref.digest)
                with suppress(ValueError, KeyError, TypeError):
                    records[ref.digest] = self._disclosure_input(ref)

            def add_bundle(identity: str, request: DisclosureReactionRequest, symbol: str) -> None:
                nonlocal truncated
                for ref in request.disclosure_refs:
                    add_input(ref)
                value = request.to_dict()
                key = canonical_json(value)
                if key in saved_requests or any(
                    ref.digest not in records for ref in request.disclosure_refs
                ):
                    return
                if len(bundles) == 8:
                    truncated = True
                    return
                saved_requests.add(key)
                summary = f"{len(request.disclosure_refs)} disclosures"
                if request.issuer_evidence:
                    summary += f" · {len(request.issuer_evidence)} issuer attachments"
                bundles.append(
                    {
                        "run_id": identity,
                        "label": f"{symbol} · {request.as_of.date()} · {summary}",
                        "request": value,
                    }
                )

            for ref in self._disclosure_catalog.recent(limit + 1):
                add_input(ref)
            for row in self._catalog.runs():
                if row["kind"] != "disclosure-reaction" or row["state"] != "HUMAN_REVIEW_PENDING":
                    continue
                with suppress(ValueError, KeyError, TypeError):
                    run = self._lifecycle.get(_uuid(row["run_id"]))
                    if run.configuration.size > 65536:
                        continue
                    config = read_json(self._artifacts.read(run.configuration))
                    if not isinstance(config, dict) or config.get("workflow") != run.policy.name:
                        continue
                    request = DisclosureReactionRequest.from_dict(config["request"])
                    symbol = self._research.get_snapshot(request.snapshot_ids[0]).symbol
                    add_bundle(str(run.run_id), request, symbol)
            studies = self._catalog.studies()
            truncated |= len(studies) == 100
            for source in studies:
                if source.report.size > report_budget:
                    truncated = True
                    continue
                report_budget -= source.report.size
                try:
                    report = self._report(source)
                    if report.get("workflow") != "disclosure_price_reaction_event_study":
                        continue
                    raw_cutoff = report["parameters"]["as_of"]
                    cutoff = datetime.fromisoformat(raw_cutoff)
                    descriptive = report["mode"] != "strict"
                    read_scenario_source(
                        "disclosure-reaction",
                        source.run_id,
                        cutoff,
                        descriptive,
                        self._artifacts,
                        self._research,
                        calendar=self._calendar,
                    )
                    refs = tuple(artifact_ref(row["evidence"]) for row in report["disclosures"])
                    for ref in refs:
                        add_input(ref)
                    request = DisclosureReactionRequest.from_dict(
                        {
                            "snapshot_ids": list(map(str, source.snapshot_ids)),
                            "disclosure_refs": [asdict(ref) for ref in refs],
                            "issuer_evidence": [],
                            "parameters": {
                                "as_of": cutoff.isoformat(),
                                "assumptions": report["assumptions"],
                                "compare_issuer_periods": False,
                            },
                            "descriptive": descriptive,
                        }
                    )
                    add_bundle(str(source.run_id), request, report["parameters"]["symbol"])
                except (ValueError, KeyError, TypeError):
                    # Retained inputs remain selectable when a historical run is ineligible.
                    continue
            return {
                "ok": True,
                "data": {
                    "bundles": bundles,
                    "records": list(records.values()),
                    "truncated": truncated,
                },
            }
        except Exception as error:
            return _error(error)

    @staticmethod
    def _context_record(row: dict[str, Any]) -> dict[str, Any]:
        if row["kind"] == "source_manifest":
            return {**row, "declared_publication_at": row["source"]["declared_publication_at"]}
        return row

    def get_research_context_catalog(self, payload: object = None) -> dict[str, Any]:
        try:
            offset = 0 if payload is None else require_fields(payload, {"offset"})["offset"]
            if type(offset) is not int or not 0 <= offset <= 2147483647:
                raise ValueError("bounded context catalog offset required")
            kinds = {
                "macro_context": "macro_contexts",
                "macro_bundle": "macro_bundles",
                "context_selection": "context_selections",
                "source_manifest": "source_manifests",
            }
            limit = 24
            pages = {
                array: self._context_catalog.list(kind, limit=limit, offset=offset)
                for kind, array in kinds.items()
            }
            lists = {
                array: [self._context_record(row) for row in page.records]
                for array, page in pages.items()
            }
            macro = lists["macro_contexts"]
            seen = {entry["reference"]["digest"] for entry in macro}
            report_budget = 16 * 1024 * 1024
            more_saved = any(page.has_more for page in pages.values())
            truncated = more_saved
            omissions = sum(page.omitted for page in pages.values())
            for study in self._catalog.studies() if offset == 0 else ():
                if len(macro) > limit:
                    truncated = True
                    break
                if study.report.size > report_budget:
                    truncated = True
                    continue
                report_budget -= study.report.size
                with suppress(ValueError, KeyError, TypeError):
                    report = self._report(study)
                    if report.get("workflow") != "fx_stock_descriptive_relationship":
                        continue
                    ref = artifact_ref(report["macro_context"])
                    if ref.digest not in seen:
                        seen.add(ref.digest)
                        macro.append(self._context_catalog.inspect("macro_context", ref))
            return {
                "ok": True,
                "data": {
                    **{name: rows[:limit] for name, rows in lists.items()},
                    "truncated": truncated or len(macro) > limit,
                    "omitted": omissions,
                    "next_offset": offset + limit
                    if more_saved and offset <= 2147483647 - limit
                    else None,
                },
            }
        except Exception as error:
            return _error(error)

    def register_research_context(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            data = require_fields(payload, {"kind", "reference"})
            row = self._context_catalog.register(
                require_string(data["kind"]), artifact_ref(data["reference"])
            )
            return {"ok": True, "data": self._context_record(row)}
        except Exception as error:
            return _error(error)

    def import_observed_context(self, payload: object) -> dict[str, Any]:
        try:
            data = require_fields(payload, {"content_base64", "source", "retrieved_at"})
            encoded = require_string(data["content_base64"])
            if len(encoded) > 4 * ((MAX_CONTEXT_BYTES + 2) // 3):
                raise ValueError("context file size limit")
            source = require_fields(
                data["source"],
                {
                    "kind",
                    "source_url",
                    "title",
                    "declared_publication_at",
                    "speaker",
                    "channel",
                    "media_duration_seconds",
                },
            )
            _bounded_json(source)
            metadata = ContextSource(
                require_string(source["source_url"]),
                require_string(source["kind"]),
                require_string(source["title"]),
                _context_instant(source["declared_publication_at"])
                if source["declared_publication_at"] is not None
                else None,
                require_string(source["speaker"]) if source["speaker"] is not None else None,
                require_string(source["channel"]) if source["channel"] is not None else None,
                require_decimal(source["media_duration_seconds"])
                if source["media_duration_seconds"] is not None
                else None,
            )
            retrieved = (
                _context_instant(data["retrieved_at"])
                if data["retrieved_at"] is not None
                else datetime.now(UTC)
            )
            if retrieved > datetime.now(UTC):
                raise ValueError("local context retrieval cannot be in the future")
            row = self._context_catalog.import_source(
                b64decode(encoded, validate=True), metadata, retrieved
            )
            return {"ok": True, "data": self._context_record(row)}
        except Exception as error:
            return _error(error)

    def select_observed_context(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            data = require_fields(
                payload,
                {
                    "sources",
                    "as_of",
                    "terms",
                    "max_items",
                    "max_text_bytes",
                    "descriptive_observed",
                },
            )
            sources, terms = data["sources"], data["terms"]
            max_items, max_bytes, observed = (
                data["max_items"],
                data["max_text_bytes"],
                data["descriptive_observed"],
            )
            if (
                not isinstance(sources, list)
                or not 1 <= len(sources) <= 32
                or not isinstance(terms, list)
                or not 1 <= len(terms) <= 8
                or type(max_items) is not int
                or type(max_bytes) is not int
                or type(observed) is not bool
            ):
                raise ValueError("bounded context selection required")
            bindings = []
            for item in sources:
                binding = require_fields(item, {"manifest_ref", "assumed_available_at"})
                when = binding["assumed_available_at"]
                bindings.append(
                    ContextSelectionSource(
                        artifact_ref(binding["manifest_ref"]),
                        _context_instant(when) if when is not None else None,
                    )
                )
            config = ContextSelectionConfig(
                _context_instant(data["as_of"]),
                tuple(map(require_string, terms)),
                max_items,
                max_bytes,
            )
            row = self._context_catalog.select(
                tuple(bindings), config, descriptive_observed=observed
            )
            return {"ok": True, "data": row}
        except Exception as error:
            return _error(error)

    def _report(self, source: CompletedRun) -> dict[str, Any]:
        if source.report.size > 16 * 1024 * 1024:
            raise ValueError("source report size limit")
        result = read_json(self._artifacts.read(source.report))
        if not isinstance(result, dict):
            raise ValueError("source report object required")
        return result

    def _verified_view(self, identity: UUID) -> tuple[dict[str, Any], tuple[LifecycleEvent, ...]]:
        run = self._lifecycle.get(identity)
        originated = {
            "weekday_analysis": inspect_weekday_analysis,
            "technical_analysis": inspect_technical_analysis,
            "catchup_analysis": inspect_catchup_analysis,
            "disclosure_reaction_analysis": inspect_disclosure_reaction_analysis,
            "fx_stock_analysis": inspect_fx_stock_analysis,
            "lead_lag_event_analysis": inspect_lead_lag_event_analysis,
            "pair_correlation_regime_analysis": inspect_pair_correlation_regime_analysis,
        }
        if run.policy.name in originated:
            inspect = originated[run.policy.name]
            view = inspect(
                identity, self._artifacts, self._research, self._lifecycle, calendar=self._calendar
            )
        elif run.policy.name == "retained_scenario_review":
            view = inspect_scenario_review(
                identity, self._artifacts, self._research, self._lifecycle, calendar=self._calendar
            )
            if run.configuration.size > 65536:
                raise ValueError("configuration size limit")
            configuration = read_json(self._artifacts.read(run.configuration))
            if not isinstance(configuration, dict):
                raise ValueError("recipe configuration object required")
            request = ScenarioRequest.from_dict(configuration["request"])
            view["request"] = request.to_dict()
            # A failed reproduction must not present its source as verified measurements.
            if run.state == "HUMAN_REVIEW_PENDING":
                _, view["result"] = read_scenario_source(
                    request.kind,
                    request.source_run_id,
                    request.as_of,
                    request.descriptive,
                    self._artifacts,
                    self._research,
                    calendar=self._calendar,
                )
            else:
                view["result"] = None
        else:
            raise ValueError("unsupported desktop recipe")
        current, events = LifecycleService(self._artifacts, self._lifecycle).inspect(identity)
        if current.to_dict() != view["run"] or current != run:
            raise ValueError("run changed during inspection; retry")
        return view, events

    def inspect_run(self, run_id: object) -> dict[str, Any]:
        try:
            _bounded_json(run_id)
            view, events = self._verified_view(_uuid(run_id))
            policy = view["run"]["policy"]["name"]
            if policy == "weekday_analysis":
                html = render_weekday_report(view)
            elif policy == "technical_analysis":
                html = render_scenario_report(view, study_kind="technical-events")
            elif policy == "catchup_analysis":
                html = render_scenario_report(view, study_kind="catch-up")
            elif policy == "disclosure_reaction_analysis":
                html = render_scenario_report(view, study_kind="disclosure-reaction")
            elif policy == "fx_stock_analysis":
                html = render_scenario_report(view, study_kind="fx-stock")
            elif policy in {"lead_lag_event_analysis", "pair_correlation_regime_analysis"}:
                html = ""
            else:
                html = render_scenario_report(view)
            return {
                "ok": True,
                "data": {
                    "view": view,
                    "report_html": html,
                    "events": [event.to_dict() for event in events],
                },
            }
        except Exception as error:
            return _error(error)

    def commit_study_evidence(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id"})
            return {"ok": True, "data": self._study_evidence.commit(_uuid(request["run_id"]))}
        except Exception as error:
            return _error(error)

    def get_study_evidence(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id"})
            return {"ok": True, "data": self._study_evidence.get(_uuid(request["run_id"]))}
        except Exception as error:
            return _error(error)

    def verify_study_claims(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id", "proposal"})
            return {
                "ok": True,
                "data": self._study_evidence.verify(_uuid(request["run_id"]), request["proposal"]),
            }
        except Exception as error:
            return _error(error)

    def get_study_interpretation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id"})
            return {"ok": True, "data": self._study_interpretation.latest(_uuid(request["run_id"]))}
        except Exception as error:
            return _error(error)

    def start_study_interpretation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id", "attempt_id"})
            run_id, attempt_id = _uuid(request["run_id"]), _uuid(request["attempt_id"])
            if not self._interpretation_lock.acquire(blocking=False):
                return {
                    "ok": False,
                    "error": {
                        "code": "interpretation_in_progress",
                        "message": "A study interpretation is running. Refresh its status shortly.",
                    },
                }
            try:
                return {"ok": True, "data": self._study_interpretation.start(run_id, attempt_id)}
            finally:
                self._interpretation_lock.release()
        except ModelUnavailable as error:
            return {"ok": False, "error": {"code": "model_unavailable", "message": str(error)}}
        except Exception as error:
            return _error(error)

    def get_study_reviews(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id"})
            return {"ok": True, "data": self._study_review.recent(_uuid(request["run_id"]))}
        except Exception as error:
            return _error(error)

    def record_study_review(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = ReviewRequest.from_dict(payload)
            if not self._review_lock.acquire(blocking=False):
                raise ReviewAuthenticationError(
                    "A review authentication request is already active."
                )
            try:
                return {"ok": True, "data": self._study_review.record(request)}
            finally:
                self._review_lock.release()
        except Exception as error:
            return _error(error)

    def close_study_run(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            request = require_fields(payload, {"run_id", "review_id"})
            run_id = _uuid(request["run_id"])
            review_id = _uuid(request["review_id"])
            if not self._review_lock.acquire(blocking=False):
                raise ReviewAuthenticationError(
                    "A review authentication request is already active."
                )
            try:
                self._study_review.close(run_id, review_id)
            finally:
                self._review_lock.release()
            return self.inspect_run(str(run_id))
        except Exception as error:
            return _error(error)

    def get_measurement_catalog(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            view, _ = self._verified_view(catalog_request(payload))
            return {"ok": True, "data": measurement_catalog(view)}
        except Exception as error:
            return _error(error)

    def get_measurement_summaries(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            run_id, digest, filters, offset, limit = summary_request(payload)
            view, _ = self._verified_view(run_id)
            return {"ok": True, "data": measurement_summaries(view, digest, filters, offset, limit)}
        except Exception as error:
            return _error(error)

    def review_scenario(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(
                payload, {"attempt_id", "source_run_id", "kind", "as_of", "descriptive"}
            )
            attempt = _uuid(document["attempt_id"])
            request = ScenarioRequest.from_dict(
                {key: value for key, value in document.items() if key != "attempt_id"}
            )
            run = run_scenario_review(
                attempt,
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self.inspect_run(str(run.run_id))
        except Exception as error:
            return _error(error)

    def _require_study_source(self, snapshot_id: UUID, start: date, as_of: date) -> None:
        snapshot = self._research.get_snapshot(snapshot_id)
        if snapshot.prices is None:
            raise ValueError("Rejected sources cannot originate a study.")
        if len(snapshot.details_json.encode()) > 65536:
            raise ValueError("Source metadata exceeded its size limit.")
        details = json.loads(snapshot.details_json)
        if not _date(details["start"]) <= start <= as_of < _date(details["end_exclusive"]):
            raise ValueError("Study dates must remain within the retained source interval.")

    def _operation_view(self, identity: UUID, *, include_report: bool = False) -> dict[str, Any]:
        view = self._study_operations.inspect(identity)
        view["report"] = None
        if include_report and view["run"] is not None and view["error"] is None:
            report = self.inspect_run(view["run"]["run_id"])
            if report["ok"] and report["data"]["view"]["run"] == view["run"]:
                view["report"] = report["data"]
            elif report["ok"]:
                view["status"] = "UNVERIFIED"
                view["error"] = {
                    "code": "operation_changed",
                    "message": "The operation changed during inspection. "
                    "Check the same operation again.",
                }
            else:
                view["status"] = "UNVERIFIED"
                view["error"] = report["error"]
        return view

    def prepare_study_operation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"submission_id", "kind", "request", "origin"})
            operation = self._study_operations.register(
                _uuid(document["submission_id"]),
                require_string(document["kind"]),
                document["request"],
                document["origin"],
            )
            return {"ok": True, "data": self._operation_view(operation.operation_id)}
        except Exception as error:
            return _error(error)

    def prepare_study_followup(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(
                payload, {"submission_id", "parent_run_id", "parent_review_id", "request"}
            )
            operation = self._study_operations.register_followup(
                _uuid(document["submission_id"]),
                _uuid(document["parent_run_id"]),
                _uuid(document["parent_review_id"]),
                document["request"],
            )
            return {"ok": True, "data": self._operation_view(operation.operation_id)}
        except Exception as error:
            return _error(error)

    def execute_study_operation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"operation_id"})
            identity = _uuid(document["operation_id"])
            self._study_operations.execute(identity)
            return {"ok": True, "data": self._operation_view(identity, include_report=True)}
        except Exception as error:
            return _operation_error(error)

    def get_study_operation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"operation_id"})
            return {
                "ok": True,
                "data": self._operation_view(_uuid(document["operation_id"]), include_report=True),
            }
        except Exception as error:
            return _error(error)

    def list_study_operations(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"offset", "limit"})
            offset, limit = document["offset"], document["limit"]
            if type(offset) is not int or not 0 <= offset <= 2147483647:
                raise ValueError("A nonnegative bounded page offset is required.")
            if type(limit) is not int or not 1 <= limit <= 50:
                raise ValueError("Operation pages contain between one and fifty records.")
            page = self._study_operations.list_page(offset, limit)
            return {
                "ok": True,
                "data": {
                    "operations": [{**entry, "report": None} for entry in page["operations"]],
                    "next_offset": page["next_offset"],
                },
            }
        except Exception as error:
            return _error(error)

    def cancel_study_operation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"operation_id"})
            identity = _uuid(document["operation_id"])
            self._study_operations.cancel(identity)
            return {"ok": True, "data": self._operation_view(identity)}
        except Exception as error:
            return _operation_error(error)

    def start_weekday(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            attempt = _uuid(document["attempt_id"])
            request = WeekdayRequest.from_dict(document["request"])
            self._require_study_source(
                request.snapshot_id, request.config.start, request.config.as_of
            )
            run = start_weekday_analysis(
                attempt,
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self.inspect_run(str(run.run_id))
        except Exception as error:
            return _error(error)

    def _market_interval(self, start: object, end: object) -> tuple[date, date]:
        first, last = _date(start), _date(end)
        today = datetime.now(ZoneInfo(self._calendar.timezone)).date()
        if last > today:
            raise MarketDataError("Choose complete dates before today in the exchange timezone.")
        if not self._calendar.sessions(first, last):
            raise MarketDataError("The date range contains no scheduled trading sessions.")
        return first, last

    def get_market_data_access(self) -> dict[str, Any]:
        try:
            return {
                "ok": True,
                "data": {
                    "twelve_data_configured": bool(
                        self._market_keys and self._market_keys.has(TWELVE_DATA)
                    ),
                    "credential_store_available": self._market_keys is not None,
                },
            }
        except Exception:
            return _error(MarketDataError("Unlock the OS credential store and try again."))

    def set_market_data_key(self, payload: object) -> dict[str, Any]:
        try:
            key = require_fields(payload, {"api_key"})["api_key"]
            if self._market_keys is None:
                raise MarketDataError("Market data credentials require the native HARNS app.")
            if key is not None and (
                not isinstance(key, str) or re.fullmatch(r"[A-Za-z0-9_-]{8,128}", key) is None
            ):
                raise MarketDataError("Enter a valid Twelve Data API key.")
            try:
                if key is None:
                    self._market_keys.remove(TWELVE_DATA)
                else:
                    self._market_keys.write(TWELVE_DATA, key)
            except Exception:
                raise MarketDataError("Unlock the OS credential store and try again.") from None
            return self.get_market_data_access()
        except Exception as error:
            return _error(error)

    def retrieve_licensed_market_prices(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            args = require_fields(
                payload, {"attempt_id", "symbol", "start", "end", "basis", "authorized"}
            )
            if args["authorized"] is not True:
                raise MarketDataError(
                    "Confirm your entitlement to retrieve and retain these prices."
                )
            keys = self._market_keys
            if keys is None or not keys.has(TWELVE_DATA):
                raise MarketDataError(
                    "Connect a Twelve Data account with BIST access or import a licensed file."
                )
            attempt = _uuid(args["attempt_id"])
            first, last = self._market_interval(args["start"], args["end"])
            basis = require_string(args["basis"])
            if basis not in {BASIS, UNADJUSTED_BASIS}:
                raise MarketDataError("Choose a supported price adjustment.")
            directory = self._instruments.directory()
            listing = directory.resolve(require_string(args["symbol"]))
            symbol = f"{listing.provider_symbol(None, first, last)}.IS"
            with self._capture_lock:
                saved = self._catalog.capture_attempt(attempt)
                if saved is not None:
                    projection = snapshot_projection(saved)
                    if (
                        saved.instrument_id,
                        saved.symbol,
                        projection["start"],
                        projection["end_exclusive"],
                        projection["basis"],
                        projection["provider"],
                    ) != (
                        listing.identity,
                        symbol,
                        first.isoformat(),
                        last.isoformat(),
                        basis,
                        TWELVE_DATA,
                    ):
                        raise PublicationConflict("licensed capture attempt conflict")
                    return {"ok": True, "data": {"snapshot": projection, "reused": True}}
                candidate = self._complete_recent_prices(
                    symbol,
                    first,
                    last,
                    basis,
                    provider=TWELVE_DATA,
                    instrument_id=listing.identity,
                )
                if candidate is not None:
                    return {
                        "ok": True,
                        "data": {"snapshot": snapshot_projection(candidate), "reused": True},
                    }
                if monotonic() < self._licensed_price_cooldown:
                    raise ProviderError("rate_limit")

                def read_key() -> str:
                    try:
                        return keys.read(TWELVE_DATA)
                    except Exception:
                        raise MarketDataError(
                            "Unlock the OS credential store and try again."
                        ) from None

                result = acquire_licensed_prices(
                    listing,
                    PriceRequest(listing.identity, first, last, basis=basis),
                    self._calendar,
                    key=read_key,
                    now=datetime.now(UTC),
                    registry_edition=directory.version,
                )
                if result.capture is None and not any(item.capture for item in result.attempts):
                    failures = {item.outcome for item in result.attempts}
                    if "rate_limit" in failures:
                        self._licensed_price_cooldown = monotonic() + 60
                        raise ProviderError("rate_limit")
                    for code, message in (
                        (
                            "market_entitlement",
                            "Twelve Data refused access. Check the key and BIST entitlement.",
                        ),
                        (
                            "market_symbol_unavailable",
                            "Twelve Data has no prices for this listing and date range.",
                        ),
                        (
                            "market_timeout",
                            "Twelve Data timed out. Retry later or open saved prices.",
                        ),
                        (
                            "market_invalid_response",
                            "Twelve Data returned incompatible price metadata.",
                        ),
                    ):
                        if code in failures:
                            raise MarketDataError(message)
                    raise MarketDataError(
                        "Twelve Data could not be reached. Saved prices are still available."
                    )
                saved = publish_acquisition(attempt, result, self._artifacts, self._research)
                return {
                    "ok": True,
                    "data": {"snapshot": snapshot_projection(saved), "reused": False},
                }
        except Exception as error:
            return _error(error)

    def _complete_recent_prices(
        self,
        symbol: str,
        start: date,
        end: date,
        basis: str,
        *,
        provider: str = "yahoo",
        instrument_id: UUID | None = None,
    ) -> SnapshotManifest | None:
        fetched_since = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        candidate = self._catalog.reusable_price_range(
            symbol,
            start,
            end,
            fetched_since,
            basis,
            provider=provider,
            instrument_id=instrument_id,
        )
        if candidate is not None:
            with suppress(AssetHistoryError, ValueError, OSError):
                series = read_retained_series(
                    candidate, start, end - timedelta(days=1), self._artifacts, self._calendar
                )
                sessions = self._calendar.sessions(start, end)
                if tuple(day for day in series.sessions if day >= start) == sessions and all(
                    day in series.bars for day in sessions
                ):
                    return candidate
        return None

    def retrieve_market_prices(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            args = require_fields(payload, {"attempt_id", "symbol", "start", "end", "authorized"})
            attempt = _uuid(args["attempt_id"])
            if args["authorized"] is not True:
                raise MarketDataError(
                    "Confirm your authorization to retrieve and store provider data."
                )
            first, last = self._market_interval(args["start"], args["end"])
            listing = self._instruments.directory().resolve(require_string(args["symbol"]))
            alias = listing.provider_symbol("yahoo", first, last)
            request = {
                "attempt_id": str(attempt),
                "symbol": alias,
                "start": first.isoformat(),
                "end": last.isoformat(),
            }
            with self._capture_lock:
                if self._catalog.capture_attempt(attempt) is None:
                    candidate = self._complete_recent_prices(alias, first, last, BASIS)
                    if candidate is not None:
                        return {
                            "ok": True,
                            "data": {"snapshot": snapshot_projection(candidate), "reused": True},
                        }
                result = self.capture_prices(request)
                if result["ok"]:
                    result["data"]["reused"] = False
                return result
        except Exception as error:
            return _error(error)

    def import_market_prices(self, payload: object) -> dict[str, Any]:
        try:
            args = require_fields(
                payload,
                {"attempt_id", "symbol", "start", "end", "basis", "source", "csv", "authorized"},
            )
            if args["authorized"] is not True:
                raise MarketDataError(
                    "Confirm your authorization to import and retain these prices."
                )
            attempt = _uuid(args["attempt_id"])
            first, last = self._market_interval(args["start"], args["end"])
            directory = self._instruments.directory()
            listing = directory.resolve(require_string(args["symbol"]))
            # Both imports and network captures use the exact dated storage ticker.
            alias = listing.provider_symbol("yahoo", first, last)
            source = require_string(args["source"]).strip()
            encoded = require_string(args["csv"])
            if not 1 <= len(source) <= 100 or not source.isprintable():
                raise MarketDataError("Enter a source name of 1 to 100 printable characters.")
            if not 1 <= len(encoded) <= 4 * 65536:
                raise MarketDataError("Select a CSV file up to 192 KiB.")
            try:
                raw = b64decode(encoded, validate=True)
            except ValueError:
                raise MarketDataError("The selected file could not be read.") from None
            basis = require_string(args["basis"])
            if basis not in {BASIS, UNADJUSTED_BASIS}:
                raise MarketDataError("Choose the price basis documented by your source.")
            request = PriceRequest(listing.identity, first, last, basis=basis)
            result = import_daily_prices(
                raw,
                request,
                self._calendar,
                symbol=alias,
                currency=listing.spec.quote_asset,
                source=source,
                retrieved_at=datetime.now(UTC),
                listing_version=directory.version,
            )
            with self._capture_lock:
                snapshot = self._catalog.capture_attempt(attempt)
                if snapshot is not None:
                    capture = result.capture
                    assert capture is not None
                    wanted = (
                        alias,
                        first.isoformat(),
                        last.isoformat(),
                        basis,
                        source,
                        capture.digest,
                    )
                    details = snapshot_projection(snapshot)
                    retained = (
                        snapshot.symbol,
                        details["start"],
                        details["end_exclusive"],
                        details["basis"],
                        details["source"],
                        snapshot.capture.digest,
                    )
                    if details["provider"] != "local-csv" or wanted != retained:
                        raise PublicationConflict("price import attempt conflict")
                else:
                    snapshot = publish_acquisition(attempt, result, self._artifacts, self._research)
            return {"ok": True, "data": {"snapshot": snapshot_projection(snapshot)}}
        except Exception as error:
            return _error(error)

    def capture_prices(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "symbol", "start", "end"})
            attempt = _uuid(document["attempt_id"])
            symbol = require_string(document["symbol"])
            if re.fullmatch(r"[A-Z0-9]{2,12}\.IS", symbol) is None:
                raise ValueError("BIST price alias required")
            start, end = _date(document["start"]), _date(document["end"])
            self._calendar.sessions(start, end)
            with self._capture_lock:
                saved = self._catalog.capture_attempt(attempt)
                if saved is not None:
                    projection = snapshot_projection(saved)
                    if (
                        (saved.symbol, projection["start"], projection["end_exclusive"])
                        != (symbol, start.isoformat(), end.isoformat())
                        or (symbol == "XU100.IS" and projection["price_unit"] != "index-points")
                        or projection["provider"] in {TWELVE_DATA, "local-csv"}
                    ):
                        raise PublicationConflict("capture attempt conflict")
                else:
                    if monotonic() < self._price_cooldown:
                        raise ProviderError("rate_limit", retryable=True)
                    _, result = acquire_selected_price(
                        symbol,
                        start,
                        end,
                        index=symbol == "XU100.IS",
                        calendar=self._calendar,
                        directory=self._instruments.directory(),
                    )
                    if result.capture is None and not any(a.capture for a in result.attempts):
                        if any(item.outcome == "rate_limit" for item in result.attempts):
                            self._price_cooldown = monotonic() + 60
                            raise ProviderError("rate_limit", retryable=True)
                        raise ProviderError("no source capture", retryable=True)
                    saved = publish_acquisition(attempt, result, self._artifacts, self._research)
                    projection = snapshot_projection(saved)
            return {"ok": True, "data": {"snapshot": projection}}
        except Exception as error:
            return _error(error)

    def quarantine_prices(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "snapshot_id"})
            attempt, parent = _uuid(document["attempt_id"]), _uuid(document["snapshot_id"])
            saved = quarantine_snapshot(
                parent, attempt, self._artifacts, self._research, calendar=self._calendar
            )
            return {"ok": True, "data": {"snapshot": snapshot_projection(saved)}}
        except Exception as error:
            return _error(error)

    def start_technical(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            request = TechnicalRequest.from_dict(document["request"])
            self._require_study_source(
                request.snapshot_id, request.config.start, request.config.as_of
            )
            run = start_technical_analysis(
                _uuid(document["attempt_id"]),
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self.inspect_run(str(run.run_id))
        except Exception as error:
            return _error(error)

    def start_catchup(self, payload: object) -> dict[str, Any]:
        return self._start_durable_study(payload, "catch-up")

    def start_disclosure_reaction(self, payload: object) -> dict[str, Any]:
        return self._start_durable_study(payload, "disclosure-reaction")

    def start_fx_stock(self, payload: object) -> dict[str, Any]:
        return self._start_durable_study(payload, "fx-stock")

    def start_lead_lag_event(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            request = LeadLagEventRequest.from_dict(document["request"])
            for snap_id in request.snapshot_ids:
                self._require_study_source(snap_id, request.config.start, request.config.as_of)
            run = start_lead_lag_event_analysis(
                _uuid(document["attempt_id"]),
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self.inspect_run(str(run.run_id))
        except Exception as error:
            return _error(error)

    def start_pair_correlation_regime(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            request = PairCorrelationRegimeRequest.from_dict(document["request"])
            for snap_id in request.snapshot_ids:
                self._require_study_source(snap_id, request.config.start, request.config.as_of)
            run = start_pair_correlation_regime_analysis(
                _uuid(document["attempt_id"]),
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self.inspect_run(str(run.run_id))
        except Exception as error:
            return _error(error)

    def _start_durable_study(self, payload: object, kind: str) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            operation = self._study_operations.register(
                _uuid(document["attempt_id"]), kind, document["request"], None
            )
            run = self._study_operations.execute(operation.operation_id)
            response = self.inspect_run(str(run.run_id))
            if response["ok"]:
                response["data"]["operation_id"] = str(operation.operation_id)
            return response
        except Exception as error:
            return _operation_error(error)

    def measure_market_window(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            calendar = self._calendar
            if isinstance(payload, dict) and all(
                isinstance(payload.get(key), str) for key in ("start", "end")
            ):
                start, end = (date.fromisoformat(payload[key]) for key in ("start", "end"))
                if not any(calendar.coverage.contains(day) for day in (start, end)):
                    archived = bist_archived_calendar()
                    if archived.coverage.contains(start) and archived.coverage.contains(end):
                        calendar = archived
            return {
                "ok": True,
                "data": measure_market_window(payload, self._artifacts, self._research, calendar),
            }
        except Exception as error:
            return _error(error)

    def replay_market_window(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            data = require_fields(payload, {"receipt_id"})
            return {
                "ok": True,
                "data": replay_market_window(
                    _uuid(data["receipt_id"]), self._artifacts, self._research
                ),
            }
        except Exception as error:
            return _error(error)

    def _chat_tool(self, name: str, arguments: dict[str, object]) -> dict[str, Any]:
        if name == "get_workspace" and not arguments:
            response = self.get_workspace()
        elif name == "inspect_run" and set(arguments) == {"run_id"}:
            response = self.inspect_run(arguments["run_id"])
        elif name == CATALOG_TOOL:
            return self._measurement_tool_result(self.get_measurement_catalog(arguments))
        elif name == SUMMARIES_TOOL:
            return self._measurement_tool_result(self.get_measurement_summaries(arguments))
        else:
            raise ValueError("Unsupported conversation tool.")
        if not response["ok"]:
            raise ValueError("The requested research record could not be verified.")
        data = response["data"]
        if name == "inspect_run":
            return self._chat_run_projection(data)
        return {
            "loaded_counts": {
                "price_snapshots": len(data["snapshots"]),
                "stored_calculations": len(data["studies"]),
                "harness_runs": len(data["runs"]),
            },
            "snapshots": data["snapshots"][:10],
            "runs": data["runs"][:10],
            "studies": data["studies"][:10],
            "catalog_preview_limit": 10,
        }

    @staticmethod
    def _measurement_tool_result(response: dict[str, Any]) -> dict[str, Any]:
        if not response["ok"]:
            return {"error": response["error"]}
        result: dict[str, Any] = response["data"]
        return result

    def _chat_run_projection(
        self, data: dict[str, Any], *, summary_limit: int = 12
    ) -> dict[str, Any]:
        view = data["view"]
        result = view.get("result")
        context = {
            key: view.get(key)
            for key in (
                "run",
                "request",
                "source_run",
                "analytical_state",
                "point_in_time_eligible",
                "verification_scope",
            )
        }
        if isinstance(result, dict):
            context["result"] = {
                key: result.get(key)
                for key in (
                    "workflow",
                    "symbol",
                    "mode",
                    "parameters",
                    "assessment",
                    "analytical_state",
                    "blocked_reasons",
                    "warnings",
                )
            }
            measurements = result.get("measurements")
            if isinstance(measurements, dict):
                summaries = measurements.get("summaries")
                if isinstance(summaries, list):
                    context["summary_preview"] = summaries[:summary_limit]
                    context["summary_count"] = len(summaries)
                    context["summary_preview_limit"] = summary_limit
                if result.get("workflow") == "sector_catchup_price_event_study":
                    periods = measurements.get("periods")
                    if isinstance(periods, list) and periods:
                        limit_per_period = summary_limit // len(periods)
                        context["measurement_periods"] = [
                            {
                                "period": period["period"],
                                "summary_preview": period["result"]["summaries"][:limit_per_period],
                                "summary_count": len(period["result"]["summaries"]),
                                "summary_preview_limit": limit_per_period,
                            }
                            for period in periods
                        ]
            if result.get("workflow") == "sector_catchup_price_event_study":
                context["result"]["reference_definition"] = result.get("reference_definition")
                context["adjudication"] = view.get("adjudication")
            if result.get("workflow") == "disclosure_price_reaction_event_study":
                context["result"]["horizon_summaries"] = result.get("horizon_summaries")
                context["result"]["disclosure_count"] = len(result["disclosures"])
                context["adjudication"] = view.get("adjudication")
            if result.get("workflow") == "fx_stock_descriptive_relationship":
                context["result"]["last_completed_session"] = result["last_completed_session"]
                if isinstance(measurements, dict):
                    context["result"]["pair_summary"] = {
                        key: measurements[key]
                        for key in ("pair_count", "correlation", "reason", "quadrant_counts")
                    } | {"excluded_count": len(measurements["exclusions"])}
        return context

    def _resolve_chat_context(self, selection: ChatSelection) -> ResolvedChatContext:
        """Resolve selected evidence by repository identity, never a catalog preview."""
        snapshots = [self._snapshot_entry(snapshot_id) for snapshot_id in selection.snapshot_ids]
        runs: list[dict[str, Any]] = []
        verified: list[str] = []
        for run_id in selection.run_ids:
            entry = self._run_entry(run_id)
            runs.append(entry)
            if entry["status"] == "resolved":
                verified.append(run_id)
        return ResolvedChatContext(
            selection, {"snapshots": snapshots, "runs": runs}, tuple(verified)
        )

    def _snapshot_entry(self, snapshot_id: str) -> dict[str, Any]:
        try:
            record = self._research.get_snapshot(UUID(snapshot_id))
            if len(record.details_json.encode()) > 65536:
                raise ValueError("Source metadata exceeded its size limit.")
            for artifact in (record.capture, record.prices):
                if artifact is not None:
                    if artifact.size > 16 * 1024 * 1024:
                        raise ValueError("Source artifact exceeded its size limit.")
                    self._artifacts.read(artifact)
            projection = snapshot_projection(record)
        except KeyError:
            return {
                "snapshot_id": snapshot_id,
                "status": "missing",
                "message": "The snapshot is not present in the local workspace.",
            }
        except Exception as error:
            failure = _error(error)["error"]
            return {
                "snapshot_id": snapshot_id,
                "status": "unverified",
                "code": failure["code"],
                "message": failure["message"],
            }
        entry: dict[str, Any] = {
            "snapshot_id": snapshot_id,
            "status": "resolved",
            "record": projection,
        }
        if record.prices is None:
            # A rejected snapshot stays discussable for diagnostics without study eligibility.
            entry["study_eligibility"] = "rejected_snapshot_diagnostics_only"
        return entry

    def _run_entry(self, run_id: str) -> dict[str, Any]:
        response = self.inspect_run(run_id)
        if response["ok"]:
            return {
                "run_id": run_id,
                "status": "resolved",
                "record": self._chat_run_projection(response["data"], summary_limit=0),
            }
        failure = response["error"]
        return {
            "run_id": run_id,
            "status": "missing" if failure["code"] == "not_found" else "unverified",
            "code": failure["code"],
            "message": failure["message"],
        }

    def get_chat_status(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            status = self._chat.runtime_status(payload)
            self._model_connected = status["connected"] is True
            return {"ok": True, "data": status}
        except Exception as error:
            return _error(error)

    def chat(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            result = self._chat.chat(payload)
            self._model_connected = True
            return {"ok": True, "data": result}
        except Exception as error:
            return _error(error)

    def list_chat_conversations(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"offset", "limit"})
            offset, limit = document["offset"], document["limit"]
            if type(offset) is not int or not 0 <= offset <= 2147483647:
                raise ValueError("A nonnegative bounded page offset is required.")
            if type(limit) is not int or not 1 <= limit <= 50:
                raise ValueError("Conversation pages contain between one and fifty records.")
            self._chat_conversations.recover()
            return {"ok": True, "data": self._chat_conversations.list_page(offset, limit)}
        except Exception as error:
            return _error(error)

    def _chat_conversation_detail(
        self, conversation_id: UUID, before: int | None
    ) -> dict[str, Any]:
        detail = self._chat_conversations.open(conversation_id, before)
        for turn in detail["turns"]:
            with suppress(KeyError, ValueError, TypeError, OSError, ArithmeticError):
                result = weekday_chat_result(turn, self._research, self._artifacts)
                if result:
                    turn["study_result"] = result
        snapshots = [
            self._snapshot_entry(snapshot_id) for snapshot_id in detail["context"]["snapshot_ids"]
        ]
        detail["snapshots"] = [
            entry["record"] for entry in snapshots if entry["status"] == "resolved"
        ]
        return detail

    def create_chat_conversation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            require_fields(payload, set())
            identity = uuid4()
            self._chat_conversations.create(identity)
            return {"ok": True, "data": self._chat_conversation_detail(identity, None)}
        except Exception as error:
            return _error(error)

    def get_chat_conversation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            if (
                not isinstance(payload, dict)
                or "conversation_id" not in payload
                or payload.keys() - {"conversation_id", "before_turn"}
            ):
                raise ValueError("Invalid conversation detail fields.")
            identity = _uuid(payload["conversation_id"])
            before = payload.get("before_turn")
            if before is not None and (type(before) is not int or not 1 <= before <= 2147483647):
                raise ValueError("A positive bounded turn cursor is required.")
            self._chat_conversations.recover()
            return {"ok": True, "data": self._chat_conversation_detail(identity, before)}
        except Exception as error:
            return _error(error)

    def rename_chat_conversation(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"conversation_id", "title"})
            summary = self._chat_conversations.rename(
                _uuid(document["conversation_id"]), chat_title(document["title"])
            )
            return {"ok": True, "data": summary}
        except Exception as error:
            return _error(error)

    def set_chat_conversation_context(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"conversation_id", "context"})
            summary = self._chat_conversations.set_context(
                _uuid(document["conversation_id"]), chat_context(document["context"])
            )
            return {"ok": True, "data": summary}
        except Exception as error:
            return _error(error)

    def get_chat_model_preference(self) -> dict[str, Any]:
        try:
            preference = self._chat_conversations.model_preference()
            return {
                "ok": True,
                "data": preference if preference and preference["runtime"] == "ollama" else None,
            }
        except Exception as error:
            return _error(error)

    def set_chat_model_preference(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            runtime, model = chat_model_preference(payload)
            self._chat_conversations.set_model_preference(runtime, model)
            return {"ok": True, "data": {"runtime": runtime, "model": model}}
        except Exception as error:
            return _error(error)

    def start_chat_stream(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"conversation_id", "request"})
            identity = _uuid(document["conversation_id"])
            submission = ChatSubmission.parse(document["request"])
            return {"ok": True, "data": self._start_conversation_stream(identity, submission)}
        except Exception as error:
            return _error(error)

    def _start_conversation_stream(
        self, identity: UUID, submission: ChatSubmission, *, task: ChatTask | None = None
    ) -> dict[str, object]:
        turn_id, stream_id = uuid4(), uuid4()
        with ExitStack() as lock:
            if not lock.enter_context(self._chat_conversations.generation()):
                raise ValueError("A model response is already active.")
            self._chat_conversations.interrupt_active()
            context, history = self._chat_conversations.begin(
                identity,
                turn_id,
                submission.prompt,
                submission.runtime,
                submission.model,
                submission.context,
            )
            worker_lock = lock.pop_all()
            generation = ChatGeneration(
                lambda status, answer, run_ids, receipt: self._chat_conversations.finish(
                    turn_id,
                    status,
                    answer=answer,
                    cited_run_ids=run_ids,
                    routing_receipt_id=receipt,
                ),
                worker_lock.close,
            )
            try:
                request = (
                    submission.model_request(identity, turn_id, context, history)
                    if task is None
                    else None
                )
                result = self._chat_sessions.start(
                    stream_id,
                    request,
                    generation=generation,
                    task=task,
                )
            except Exception:
                try:
                    generation.finish("failed")
                finally:
                    generation.release()
                raise
        return {**result, "turn_id": str(turn_id)}

    def read_chat_stream(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"stream_id"})
            return {"ok": True, "data": self._chat_sessions.read(_uuid(document["stream_id"]))}
        except Exception as error:
            return _error(error)

    def cancel_chat_stream(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"stream_id"})
            return {"ok": True, "data": self._chat_sessions.cancel(_uuid(document["stream_id"]))}
        except Exception as error:
            return _error(error)

    def get_client_config(self) -> dict[str, Any]:
        if not self._mcp_command:
            return _error(ValueError("MCP host configuration is unavailable"))
        return {
            "ok": True,
            "data": {
                "transport": "stdio",
                "command": self._mcp_command[0],
                "args": list(self._mcp_command[1:]),
                "tools": list(self._mcp_tools)
                if self._mcp_tools is not None
                else [
                    "get_workspace",
                    "capture_prices",
                    "quarantine_prices",
                    "start_weekday",
                    "start_technical",
                    "review_scenario",
                    "inspect_run",
                    CATALOG_TOOL,
                    SUMMARIES_TOOL,
                ],
            },
        }
