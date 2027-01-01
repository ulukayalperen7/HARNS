"""Short file-local SQLite transactions and checksum-pinned schema initialization."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from time import monotonic, sleep


def database_path(path: Path) -> Path:
    if not isinstance(path, Path) or str(path) in {".", ":memory:"}:
        raise ValueError("a persistent SQLite file path is required")
    selected = path.expanduser().absolute()
    if selected.is_symlink() or selected.is_dir():
        raise ValueError("a regular SQLite database path is required")
    return selected


def _runtime() -> None:
    version = sqlite3.sqlite_version_info
    if not (
        version >= (3, 51, 3)
        or (3, 50, 7) <= version < (3, 51, 0)
        or (3, 44, 6) <= version < (3, 45, 0)
    ):
        raise ValueError("SQLite with the WAL-reset fix is required")


@contextmanager
def connect(path: Path, *, write: bool = False) -> Iterator[sqlite3.Connection]:
    _runtime()
    selected = database_path(path)
    mode = "rw" if write else "ro"
    with closing(
        sqlite3.connect(
            selected.as_uri() + "?mode=" + mode,
            uri=True,
            timeout=5.0,
            autocommit=True,
        )
    ) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        if write:
            connection.execute("PRAGMA synchronous=FULL")
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield connection
            connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise


def _statements(script: str) -> Iterator[str]:
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            yield statement
            statement = ""
    if statement.strip():
        raise ValueError("incomplete SQLite schema statement")


def _enable_wal(connection: sqlite3.Connection) -> None:
    deadline = monotonic() + 5.0
    # WAL selection can report BUSY immediately; own its wait without multiplying timeouts.
    connection.execute("PRAGMA busy_timeout=0")
    try:
        while True:
            try:
                if connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                    raise ValueError("local SQLite WAL mode required")
                return
            except sqlite3.OperationalError as error:
                code = getattr(error, "sqlite_errorcode", None)
                remaining = deadline - monotonic()
                if (
                    code is None
                    or code & 0xFF not in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}
                    or remaining <= 0
                ):
                    raise
                sleep(min(0.05, remaining))
    finally:
        connection.execute("PRAGMA busy_timeout=5000")


def migrate(path: Path) -> None:
    _runtime()
    selected = database_path(path)
    migrations = []
    schemas = (
        "sqlite.sql",
        "sqlite_operations.sql",
        "sqlite_conversations.sql",
        "sqlite_catchup_operations.sql",
        "sqlite_disclosure_operations.sql",
        "sqlite_fx_context_operations.sql",
        "sqlite_study_evidence.sql",
        "sqlite_study_interpretations.sql",
        "sqlite_study_reviews.sql",
        "sqlite_watchlist.sql",
        "sqlite_market_filters.sql",
        "sqlite_research_portfolio.sql",
        "sqlite_remote_study_chat.sql",
        "sqlite_providers.sql",
        "sqlite_market_registry.sql",
        "sqlite_fx_reference.sql",
    )
    for version, filename in enumerate(schemas, start=1):
        script = files("harns.storage").joinpath(filename).read_text()
        migrations.append((version, sha256(script.encode()).hexdigest(), script))
    with closing(
        sqlite3.connect(
            selected.as_uri() + "?mode=rwc",
            uri=True,
            timeout=5.0,
            autocommit=True,
        )
    ) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        _enable_wal(connection)
        connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
            )
            existing = connection.execute(
                "SELECT version, digest FROM schema_migrations ORDER BY version"
            ).fetchall()
            expected = [(version, digest) for version, digest, _ in migrations]
            if existing != expected[: len(existing)] or len(existing) > len(expected):
                raise ValueError("SQLite migration version or checksum mismatch")
            for version, digest, script in migrations[len(existing) :]:
                for statement in _statements(script):
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations VALUES (?, ?)", (version, digest))
            connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
