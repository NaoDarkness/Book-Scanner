import json
import sqlite3
from pathlib import Path
import numpy as np


class LibraryEngine:
    def __init__(self, db_path: str = "books_library.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT UNIQUE,
                    file_name TEXT,
                    ip_status TEXT,
                    genres_json TEXT,
                    subgenres_json TEXT,
                    tropes_json TEXT,
                    heat_level TEXT,
                    pov_tense TEXT,
                    pacing TEXT,
                    ending_type TEXT,
                    favorite INTEGER DEFAULT 0,
                    book_vec BLOB,
                    full_report_json TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chapter_vectors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER,
                    chapter_num INTEGER,
                    preview_text TEXT,
                    vec BLOB,
                    FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
                )
            """)

    def is_indexed(self, file_path: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM books WHERE file_path = ?",
                (str(Path(file_path).resolve()),)
            ).fetchone()
            return row is not None

    def save_book(
        self,
        file_path: str,
        report: dict,
        chapters: list[str],
        chapter_vecs: np.ndarray
    ):
        abs_path = str(Path(file_path).resolve())
        fname = Path(file_path).name

        mean_v = np.mean(chapter_vecs, axis=0)
        norm = float(np.linalg.norm(mean_v))
        book_vec = (mean_v / max(1e-8, norm)).astype(np.float32)

        orig = report.get("origin_and_ip", {})
        st = report.get("structural_analysis", {})
        pt = st.get("pov_and_tense", {})
        uni = report.get("unicorn_diagnostics", {})

        genres = [g.get("genre", "") for g in report.get("prescribed_genres", [])]
        subs = [s.get("subgenre", "") for s in report.get("prescribed_subgenres", [])]
        tropes = [t.get("tag", "") for t in report.get("prescribed_tropes", [])]
        pov_tense = f"{pt.get('pov', '')} ({pt.get('tense', '')})"

        with sqlite3.connect(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT OR REPLACE INTO books (
                    file_path, file_name, ip_status, genres_json,
                    subgenres_json, tropes_json, heat_level, pov_tense,
                    pacing, ending_type, book_vec, full_report_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                abs_path, fname, orig.get("ip_classification", "Original IP"),
                json.dumps(genres), json.dumps(subs), json.dumps(tropes),
                report.get("heat_level", ""), pov_tense,
                st.get("pacing_summary", ""), uni.get("ending_type", ""),
                book_vec.tobytes(), json.dumps(report)
            ))
            book_id = cur.lastrowid
            cur.execute("DELETE FROM chapter_vectors WHERE book_id = ?", (book_id,))
            for idx, (chap_txt, c_vec) in enumerate(zip(chapters, chapter_vecs), start=1):
                snip = " ".join(chap_txt.split()[:35]) + "..."
                arr = np.asarray(c_vec, dtype=np.float32)
                cur.execute("""
                    INSERT INTO chapter_vectors (book_id, chapter_num, preview_text, vec)
                    VALUES (?, ?, ?, ?)
                """, (book_id, idx, snip, arr.tobytes()))

    def toggle_favorite(self, book_id: int) -> int:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT favorite FROM books WHERE id = ?", (book_id,)).fetchone()
            if not row:
                return 0
            cur_fav = next(iter(row), 0)
            new_val = 0 if cur_fav == 1 else 1
            conn.execute("UPDATE books SET favorite = ? WHERE id = ?", (new_val, book_id))
            return new_val

    def list_books_with_taste_scores(self) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT id, file_name, ip_status, genres_json, tropes_json,
                       heat_level, pov_tense, ending_type, favorite, book_vec
                FROM books ORDER BY id DESC
            """).fetchall()
        if not rows:
            return []
        fav_vecs = []
        parsed = []
        for r in rows:
            bid, fname, ip_st, g_j, t_j, heat, pt, end_t, fav, blob = r
            vec = np.frombuffer(blob, dtype=np.float32)
            if fav == 1:
                fav_vecs.append(vec)
            parsed.append((bid, fname, ip_st, g_j, t_j, heat, pt, end_t, fav, vec))

        taste_centroid = None
        if fav_vecs:
            c = np.mean(fav_vecs, axis=0)
            taste_centroid = c / max(1e-8, float(np.linalg.norm(c)))

        results = []
        for bid, fname, ip_st, g_j, t_j, heat, pt, end_t, fav, vec in parsed:
            if taste_centroid is not None:
                sim = float(np.dot(vec, taste_centroid))
                taste_pct = f"{int(np.clip((sim - 0.15) / 0.70, 0, 1) * 100)}%"
            else:
                taste_pct = "Mark Favs"
            results.append({
                "id": bid,
                "file_name": fname,
                "ip_status": ip_st,
                "genres": ", ".join(json.loads(g_j)[:3]),
                "tropes": ", ".join(json.loads(t_j)[:4]),
                "heat": heat,
                "pov_tense": pt,
                "ending": end_t,
                "favorite": fav,
                "taste_match": taste_pct
            })
        return results

    def search_vibe(self, query_vec: np.ndarray, top_k: int = 12) -> list[dict]:
        q = np.asarray(query_vec, dtype=np.float32)
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT b.file_name, c.chapter_num, c.preview_text, c.vec
                FROM chapter_vectors c JOIN books b ON b.id = c.book_id
            """).fetchall()
        scored = []
        for fname, ch_num, preview, blob in rows:
            c_vec = np.frombuffer(blob, dtype=np.float32)
            sim = float(np.dot(q, c_vec))
            scored.append({
                "file_name": fname,
                "chapter": ch_num,
                "similarity": round(sim, 3),
                "preview": preview
            })
        scored.sort(key=lambda item: item.get("similarity", 0.0), reverse=True)
        return scored[:top_k]

    def find_read_alikes(self, target_book_id: int, top_k: int = 8) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, file_name, genres_json, tropes_json, book_vec FROM books"
            ).fetchall()
        target_vec = None
        target_tags = set()
        others = []
        for bid, fname, g_json, t_json, blob in rows:
            vec = np.frombuffer(blob, dtype=np.float32)
            tags = set(json.loads(g_json)) | set(json.loads(t_json))
            if bid == target_book_id:
                target_vec = vec
                target_tags = tags
            else:
                others.append((fname, tags, vec))
        if target_vec is None:
            return []
        matches = []
        for fname, tags, vec in others:
            sem_sim = float(np.dot(target_vec, vec))
            union = len(target_tags | tags) or 1
            jaccard = len(target_tags & tags) / union
            blend = (0.70 * sem_sim) + (0.30 * jaccard)
            shared = sorted(target_tags & tags)
            matches.append({
                "file_name": fname,
                "match_pct": f"{int(np.clip(blend, 0, 1) * 100)}%",
                "shared_tags": ", ".join(shared[:5]) or "Semantic Style Match"
            })
        matches.sort(key=lambda x: x.get("match_pct", ""), reverse=True)
        return matches[:top_k]


    def compute_chapter_hashes(self, chapters: list[str]) -> list[str]:
        import hashlib
        return [hashlib.sha256(c[:12000].encode("utf-8", errors="ignore")).hexdigest() for c in chapters]

    def find_similar_characters_across_library(self, target_char_dossier: dict, top_k: int = 5) -> list[dict]:
        """Cross-Book Character DNA Matcher (#19) comparing psychological & trope signatures."""
        target_sig = set(
            p.split(" (") for p in target_char_dossier.get("signature_powers_and_traits", [])
        )
        t_role = target_char_dossier.get("role", "")
        matches = []
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT title, full_report_json FROM books WHERE full_report_json != ''").fetchall()
            for b_title, raw_j in rows:
                try:
                    rep = json.loads(raw_j)
                except Exception:
                    continue
                for d in rep.get("story_forensics", {}).get("character_dossiers", []):
                    if d.get("name") == target_char_dossier.get("name") and b_title in rep.get("book_file", ""):
                        continue
                    c_sig = set(p.split(" (") for p in d.get("signature_powers_and_traits", []))
                    inter = len(target_sig & c_sig)
                    union = max(1, len(target_sig | c_sig))
                    sim = round((inter / union) + (0.25 if d.get("role") == t_role else 0.0), 3)
                    if sim >= 0.25:
                        matches.append({
                            "book": b_title,
                            "character": d.get("name", ""),
                            "role": d.get("role", ""),
                            "similarity": sim,
                        })
        matches.sort(key=lambda x: x.get("similarity", 0), reverse=True)
        return matches[:top_k]
