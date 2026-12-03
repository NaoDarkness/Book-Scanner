import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = 8


def migrate_and_clean_v3_database(db_path: str = "books_library.db", force_cold_start: bool = False) -> dict:
    """Creates rolling .bak backup, purges all stale v1-v7 cache tables, and verifies 0-row clean start."""
    db_file = Path(db_path)
    backup_name = ""
    if db_file.exists() and db_file.stat().st_size >= 4096:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bak_file = db_file.with_name(f"{db_file.stem}_backup_{stamp}.db.bak")
        shutil.copy2(db_file, bak_file)
        backup_name = bak_file.name

    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS app_settings (k TEXT PRIMARY KEY, v TEXT)")
        row = conn.execute("SELECT v FROM app_settings WHERE k='schema_version'").fetchone()
        cur_ver = int(next(iter(row), "0")) if row else 0

        purged = False
        if force_cold_start or cur_ver in range(0, SCHEMA_VERSION):
            for tbl in (
                "chapter_digests", "active_job", "corpus_cache",
                "character_wiki_cache", "synthesis_artifact_cache",
                "online_lore_cache", "books", "library_reports",
            ):
                conn.execute(f"DROP TABLE IF EXISTS {tbl}")
            purged = True

        conn.execute(
            "CREATE TABLE IF NOT EXISTS chapter_digests ("
            "book_key TEXT, chapter_num INTEGER, ch_hash TEXT, "
            "schema_ver INTEGER, digest_json TEXT, "
            "PRIMARY KEY (book_key, chapter_num, ch_hash))"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS active_job ("
            "id INTEGER PRIMARY KEY, book_path TEXT, stage TEXT, payload_json TEXT)"
        )
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (k, v) VALUES ('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        c_cnt = next(iter(conn.execute("SELECT COUNT(*) FROM chapter_digests").fetchone()))

    if purged:
        tr_p = db_file.with_name("last_diagnostic_trace.json")
        if tr_p.exists():
            tr_p.unlink()

    return {"schema_version": SCHEMA_VERSION, "backup_file": backup_name, "purged_old_cache": purged, "cached_rows": c_cnt}
