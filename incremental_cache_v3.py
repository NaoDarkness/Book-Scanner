import hashlib
import json
import pickle
import sqlite3
from pathlib import Path
from database_migration_v3 import SCHEMA_VERSION


def get_overrides_signature() -> str:
    ov_p = Path("user_overrides.json")
    raw = ov_p.read_bytes() if ov_p.exists() else b"{}"
    return hashlib.sha256(raw).hexdigest()[:16]


def ensure_v3_incremental_tables(db_path: str = "books_library.db"):
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS corpus_cache (sig TEXT PRIMARY KEY, blob BLOB)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS character_wiki_cache ("
            "book_key TEXT, char_name TEXT, ev_sig TEXT, ov_sig TEXT, schema_ver INTEGER, payload_json TEXT, "
            "PRIMARY KEY (book_key, char_name, ev_sig, ov_sig, schema_ver))"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS synthesis_artifact_cache ("
            "book_key TEXT, artifact_key TEXT, corpus_sig TEXT, ov_sig TEXT, schema_ver INTEGER, payload_json TEXT, "
            "PRIMARY KEY (book_key, artifact_key, corpus_sig, ov_sig, schema_ver))"
        )
        conn.commit()


def load_or_build_corpus_v3(raw_chapters: list[str], file_path: str = "", db_path: str = "books_library.db"):
    from corpus_engine import build_precomputed_corpus
    ensure_v3_incremental_tables(db_path)
    ov_sig = get_overrides_signature()
    sig_src = f"{file_path}|{len(raw_chapters)}|{ov_sig}|" + "".join(c[:100] + c[-100:] for c in raw_chapters)
    full_sig = hashlib.sha256(sig_src.encode("utf-8", errors="ignore")).hexdigest()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT blob FROM corpus_cache WHERE sig = ?", (full_sig,)).fetchone()
        if row and next(iter(row), None):
            try:
                obj = pickle.loads(next(iter(row)))
                if getattr(obj, "clean_chapters", None):
                    print(f"[STAGE 1 CACHE HIT] Loaded {len(obj.clean_chapters)} indexed chapters in <0.15s!")
                    return obj
            except Exception:
                pass

    corpus = build_precomputed_corpus(raw_chapters, file_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("INSERT OR REPLACE INTO corpus_cache (sig, blob) VALUES (?, ?)", (full_sig, pickle.dumps(corpus)))
        conn.commit()
    return corpus


def get_cached_char_wiki(book_key: str, char_name: str, ev_sig: str, db_path: str = "books_library.db") -> dict | None:
    ensure_v3_incremental_tables(db_path)
    ov_sig = get_overrides_signature()
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json FROM character_wiki_cache WHERE book_key=? AND char_name=? AND ev_sig=? AND ov_sig=? AND schema_ver=?",
            (book_key, char_name, ev_sig, ov_sig, SCHEMA_VERSION),
        ).fetchone()
        if row and next(iter(row), None):
            try:
                data = json.loads(next(iter(row)))
                bio = data.get("llm_synthesized_wiki", "")
                if len(bio.strip()) >= 40:
                    return data
            except Exception:
                pass
    return None


def save_cached_char_wiki(book_key: str, char_name: str, ev_sig: str, payload: dict, db_path: str = "books_library.db"):
    if len(payload.get("llm_synthesized_wiki", "").strip()) in range(0, 40):
        return
    ov_sig = get_overrides_signature()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO character_wiki_cache (book_key, char_name, ev_sig, ov_sig, schema_ver, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
            (book_key, char_name, ev_sig, ov_sig, SCHEMA_VERSION, json.dumps(payload)),
        )
        conn.commit()


def compact_v3_wal(db_path: str = "books_library.db"):
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
