"""Back up a quiescent HARNS research workspace and verify a separate restored copy."""

import argparse
import hashlib
import shutil
import sqlite3
from pathlib import Path


def check(database: sqlite3.Connection) -> None:
    if database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("SQLite foreign key check failed")


def backup_restore(source: Path, output: Path) -> Path:
    if source == output or source in output.parents:
        raise ValueError("Choose a new output directory outside the source workspace")
    output.mkdir(parents=True, exist_ok=False)
    backup = output / "backup"
    backup.mkdir()
    with (
        sqlite3.connect((source / "harns.sqlite").as_uri() + "?mode=ro", uri=True) as src,
        sqlite3.connect(backup / "harns.sqlite") as dst,
    ):
        src.backup(dst)
        check(dst)
    shutil.copytree(source / "artifacts", backup / "artifacts", symlinks=True)
    restored = output / "restored"
    shutil.copytree(backup, restored, symlinks=True)
    for path in (restored / "artifacts").iterdir():
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected entry in immutable artifact store")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != path.name:
                raise ValueError("Restored artifact failed digest verification")
    with sqlite3.connect((restored / "harns.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        check(db)
    return restored


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(backup_restore(args.source.resolve(), args.output.resolve()))
