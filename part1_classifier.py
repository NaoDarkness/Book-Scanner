import re
import json
import argparse
from pathlib import Path
import numpy as np
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sentence_transformers import SentenceTransformer

from tags_engine import TaggingEngine
from part2_structural import StructuralEngine
from part3_unicorns import UnicornEngine
from part5_dynamic import DynamicIntelligenceEngine
from narrative_synthesizer import synthesize_narrative_portraits
from story_forensics import run_deep_story_forensics
from expressive_normalizer import normalize_and_extract_expressive_cues
from book_index import UnifiedBookIndex
from consensus_refiner import refine_with_cross_consensus
from ip_and_frontmatter import extract_frontmatter_tags, detect_ip_and_crossover

def _strip_losing_quest_votes(text: str) -> str:
    """Removes unchosen reader poll options in quest fiction while keeping winning ★ choices."""
    lines = text.splitlines()
    cleaned = []
    in_poll = False
    for ln in lines:
        s = ln.strip()
        if "Voting closed" in s or "Posting Closed" in s:
            in_poll = True
            continue
        if in_poll:
            if not s:
                continue
            if "★" in s or s.startswith("Dice:") or re.match(r"^\d+\s*=\s*\d+", s):
                if "★" in s:
                    cleaned.append(s)
                continue
            if len(s) > 140 or s.endswith((".", "!", "?", '"', "”")):
                in_poll = False
                cleaned.append(ln)
            continue
        cleaned.append(ln)
    return "\n".join(cleaned)


def load_chapters(file_path: str) -> tuple[list[str], str]:
    """Returns (narrative_chapters, raw_opening_frontmatter)."""
    path = Path(file_path)
    chapters = []
    opening_chunks = []
    opening_words = 0

    if path.suffix.lower() == ".epub":
        book = epub.read_epub(str(path))
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "html.parser")
            text = soup.get_text(separator="\n", strip=True)
            words = text.split()
            if opening_words < 2500 and words:
                opening_chunks.append(text)
                opening_words += len(words)
            head_low = " ".join(words[:12]).lower()
            is_meta = any(
                k in head_low for k in (
                    "author note", "author's note", "afterword",
                    "acknowledgments", "about the author", "patreon",
                    "appendix:", "omake", "non-canon", "character sheet", "watching a movie", "reacting to"
                )
            )
            if len(words) >= 250 and not is_meta:
                chapters.append(" ".join(words))

    elif path.suffix.lower() == ".txt":
        raw = path.read_text(encoding="utf-8", errors="ignore")
        opening_chunks.append(" ".join(raw.split()[:2500]))
        pattern = r"\n\s*(?:CHAPTER|Chapter|Part)\s+[0-9IVXLCDM]+[^\n]*\n"
        splits = re.split(pattern, raw)
        chapters = [c.strip() for c in splits if len(c.split()) >= 250]
        if len(chapters) < 2:
            words = raw.split()
            chapters = [
                " ".join(words[i:i + 3000])
                for i in range(0, len(words), 3000)
            ]
    elif path.suffix.lower() == ".pdf":
        pages_text = []
        try:
            import fitz  # type: ignore[import-not-found]
            doc = fitz.open(str(path))
            pages_text = [page.get_text("text") for page in doc]
        except ImportError:
            try:
                from pypdf import PdfReader  # type: ignore[import-not-found]
                reader = PdfReader(str(path))
                pages_text = [p.extract_text() or "" for p in reader.pages]
            except ImportError:
                raise RuntimeError("Install 'pymupdf' or 'pypdf' to scan PDF files.")
        full_pdf = "\n".join(pages_text)
        raw_opening = full_pdf[:12000]
        # Group every 8 pages into a chapter block if no explicit Chapter headings exist
        chap_splits = re.split(r"(?:^|\n)\s*(?:Chapter|CHAPTER|Part|PART)\s+[0-9IVXLC]+", full_pdf)
        if len(chap_splits) >= 4:
            for blk in chap_splits:
                w = blk.split()
                if len(w) >= 250:
                    chapters.append(" ".join(w))
        else:
            for i in range(0, len(pages_text), 8):
                blk = " ".join(" ".join(pages_text[i:i + 8]).split())
                if len(blk.split()) >= 200:
                    chapters.append(blk)

    elif path.suffix.lower() in {".html", ".htm", ".md"}:
        raw_html = path.read_text(encoding="utf-8", errors="ignore")
        clean_t = BeautifulSoup(raw_html, "html.parser").get_text(separator=" ") if "htm" in path.suffix.lower() else raw_html
        raw_opening = clean_t[:12000]
        words = clean_t.split()
        for i in range(0, len(words), 3000):
            blk = " ".join(words[i:i + 3000])
            if len(blk.split()) >= 250:
                chapters.append(blk)

    else:
        raise ValueError("Unsupported format. Use an .epub or .txt file.")

    return chapters, "\n".join(opening_chunks)


class ZeroLLMClassifier:
    def __init__(
        self,
        taxonomy_path: str = "taxonomy.json",
        tags_path: str = "tags_taxonomy.json"
    ):
        with open(taxonomy_path, "r", encoding="utf-8") as f:
            self.taxonomy = json.load(f)

        print("Loading all-MiniLM-L6-v2 embedding model on CPU...")
        self.model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
        self._precompute_taxonomy_embeddings()

        self.tag_engine = None
        if Path(tags_path).exists():
            self.tag_engine = TaggingEngine(self.model, tags_path)

        self.struct_engine = StructuralEngine()
        self.unicorn_engine = UnicornEngine(self.model)
        self.dynamic_engine = DynamicIntelligenceEngine(self.model)


    def _precompute_taxonomy_embeddings(self):
        """Encodes all genre and subgenre anchor descriptions once."""
        self.genre_anchors = {}
        self.subgenre_anchors = {}

        for genre, g_data in self.taxonomy.items():
            self.genre_anchors[genre] = self.model.encode(
                g_data["anchor"], normalize_embeddings=True
            )
            for sub, s_data in g_data["subgenres"].items():
                self.subgenre_anchors[(genre, sub)] = self.model.encode(
                    s_data["anchor"], normalize_embeddings=True
                )

    def _chunk_chapter_embedding(
        self, text: str, chunk_words: int = 250
    ) -> np.ndarray:
        """Averages embeddings across 250-word windows."""
        words = text.split()
        chunks = [
            " ".join(words[i:i + chunk_words])
            for i in range(0, min(len(words), 4000), chunk_words)
        ]
        vecs = self.model.encode(chunks, normalize_embeddings=True)
        mean_vec = np.mean(vecs, axis=0)
        return mean_vec / np.linalg.norm(mean_vec)
        
    def classify_book(
        self, chapters: list[str], file_path: str = "", raw_opening: str = ""
    ) -> dict:
        raw_total = len(chapters)
        if raw_total > 80:
            step = max(1, (raw_total - 35) // 25)
            mid_idx = list(range(20, raw_total - 15, step))[:25]
            keep = sorted(set(list(range(20)) + mid_idx + list(range(raw_total - 15, raw_total))))
            chapters = [chapters[i] for i in keep]
            print(f"Mega-book ({raw_total} ch): Stratified sample of {len(chapters)} chapters...")
        raw_total = len(chapters)
        if raw_total > 80:
            step = max(1, (raw_total - 35) // 25)
            mid_idx = list(range(20, raw_total - 15, step))[:25]
            keep = sorted(set(list(range(20)) + mid_idx + list(range(raw_total - 15, raw_total))))
            chapters = [chapters[i] for i in keep]
            print(f"Mega-book ({raw_total} ch): Stratified sample of {len(chapters)} chapters...")
        num_chapters = len(chapters)
        print(f"Scanning {num_chapters} chapters...")

        # 0. Check beginning tags, Original IP, Fanfiction & Crossovers
        raw_opening = "\n".join(chapters[:2]) if chapters else ""
        for first_chap in chapters[:1]:
            raw_opening = first_chap
        fm_data = extract_frontmatter_tags(file_path, raw_opening)
        ip_data = detect_ip_and_crossover(chapters, fm_data)

        chapter_vecs = np.array(
            [self._chunk_chapter_embedding(c) for c in chapters]
        )
        self.last_chapters = chapters
        self.last_chapter_vecs = chapter_vecs
        self.last_chapters = chapters
        self.last_chapter_vecs = chapter_vecs


        vectorizer = TfidfVectorizer(
            lowercase=True, stop_words="english", max_features=15000
        )
        tfidf_matrix = csr_matrix(vectorizer.fit_transform(chapters))
        vocab = vectorizer.vocabulary_

        def score_node(
            anchor_vec: np.ndarray,
            keywords: list[str],
            regex_list: list[str]
        ) -> dict:
            sem_scores = np.dot(chapter_vecs, anchor_vec)
            sem_norm = np.clip((sem_scores - 0.12) / 0.34, 0.0, 1.0)

            kw_indices = [
                vocab[k.lower()] for k in keywords if k.lower() in vocab
            ]
            if kw_indices:
                kw_raw = np.asarray(
                    tfidf_matrix[:, kw_indices].sum(axis=1)
                ).ravel()
                kw_norm = np.clip(kw_raw / 0.22, 0.0, 1.0)
            else:
                kw_norm = np.zeros(num_chapters)

            if regex_list:
                compiled = [
                    re.compile(pat, re.IGNORECASE) for pat in regex_list
                ]
                rx_hits = np.array([
                    sum(len(rx.findall(chap)) for rx in compiled)
                    for chap in chapters
                ])
                rx_norm = np.clip(rx_hits / 2.0, 0.0, 1.0)
                combined = (
                    (0.55 * sem_norm) + (0.30 * kw_norm) + (0.15 * rx_norm)
                )
            else:
                combined = (0.65 * sem_norm) + (0.35 * kw_norm)

            coverage = float(np.mean(combined >= 0.28))
            top_k = max(1, num_chapters // 4)
            top_score = float(np.mean(np.sort(combined)[-top_k:]))

            final_score = top_score if coverage >= 0.18 else top_score * 0.70

            return {
                "score": round(final_score, 3),
                "chapter_coverage_pct": round(coverage * 100, 1)
            }

        genre_results = {}
        for genre, g_data in self.taxonomy.items():
            genre_results[genre] = score_node(
                self.genre_anchors[genre], g_data["keywords"], []
            )

        subgenre_results = []
        for (genre, sub), anchor_vec in self.subgenre_anchors.items():
            s_data = self.taxonomy[genre]["subgenres"][sub]
            res = score_node(
                anchor_vec, s_data["keywords"], s_data.get("regex", [])
            )
            subgenre_results.append({
                "genre": genre,
                "subgenre": sub,
                "bisac": s_data.get("bisac", ""),
                **res
            })


        spec_max = max(
            genre_results.get("Fantasy", {}).get("score", 0.0),
            genre_results.get("Science Fiction", {}).get("score", 0.0),
            genre_results.get("Horror", {}).get("score", 0.0)
        )
        if spec_max >= 0.36:
            for non_spec in ("Contemporary / Realistic Fiction", "Literary Fiction", "Historical Fiction"):
                if non_spec in genre_results:
                    old_s = genre_results[non_spec]["score"]
                    genre_results[non_spec]["score"] = round(old_s * 0.60, 3)

        ranked_genres = sorted(
            genre_results.items(),
            key=lambda pair: pair[-1].get("score", 0.0),
            reverse=True
        )
        ranked_subgenres = sorted(
            subgenre_results,
            key=lambda sub_item: sub_item.get("score", 0.0),
            reverse=True
        )

        top_g_score = 0.0
        for _, top_metrics in ranked_genres[:1]:
            top_g_score = top_metrics.get("score", 0.0)

        prescribed_genres = [
            {"genre": g, **m}
            for g, m in ranked_genres[:3]
            if m.get("score", 0.0) >= max(0.28, top_g_score * 0.80)
        ]

        prescribed_subgenres = [
            s for s in ranked_subgenres[:10] if s.get("score", 0.0) >= 0.22
        ]

        # Guarantee every prescribed subgenre's parent appears in Genres
        included_parents = {g.get("genre") for g in prescribed_genres}
        for sub_item in prescribed_subgenres:
            parent_g = sub_item.get("genre", "")
            if parent_g and parent_g not in included_parents:
                p_metrics = genre_results.get(parent_g, {})
                if p_metrics.get("score", 0.0) < 0.35:
                    continue
                prescribed_genres.append({
                    "genre": parent_g,
                    **p_metrics
                })
                included_parents.add(parent_g)

        prescribed_genres.sort(
            key=lambda g_item: g_item.get("score", 0.0),
            reverse=True
        )

        report = {
            "total_chapters_in_book": raw_total,
            "total_chapters_in_book": raw_total,
            "total_chapters_scanned": num_chapters,
            "origin_and_ip": {**ip_data, **fm_data},
            "prescribed_genres": prescribed_genres,
            "prescribed_subgenres": prescribed_subgenres,
            "all_genre_scores": dict(ranked_genres)
        }


        if self.tag_engine is not None:
            tag_report = self.tag_engine.analyze_tags(
                chapters, chapter_vecs, tfidf_matrix, vocab
            )
            report.update(tag_report)

        struct_report = self.struct_engine.analyze_structure(chapters)
        report["structural_analysis"] = struct_report

    
        unicorn_report = self.unicorn_engine.analyze_unicorns(
            chapters, chapter_vecs, struct_report
        )
        report["unicorn_diagnostics"] = unicorn_report

        report["prescribed_subgenres"] = self.dynamic_engine.dynamic_z_filter(
            ranked_subgenres, min_keep=2, max_keep=8
        )
        if "prescribed_tropes" in report:
            report["prescribed_tropes"] = self.dynamic_engine.dynamic_z_filter(
                report["prescribed_tropes"], min_keep=3, max_keep=12
            )
        dyn_report = self.dynamic_engine.analyze_dynamic(chapters, chapter_vecs, report)
        report["dynamic_intelligence"] = dyn_report


        exp_cues = normalize_and_extract_expressive_cues(chapters)
        report["expressive_and_meta"] = {k: v for k, v in exp_cues.items() if k != "clean_chapters"}
        is_2nd = "Second-Person" in report.get("structural_analysis", {}).get("pov_and_tense", {}).get("pov", "")
        b_idx = UnifiedBookIndex(exp_cues["clean_chapters"], report.get("structural_analysis", {}).get("top_characters", []), is_second_person=is_2nd)
        report["graph_and_signal_analytics"] = {
            **b_idx.compute_cliques_and_accommodation(),
            **b_idx.compute_concept_drift_and_waveform(report.get("structural_analysis", {}).get("chapter_pacing_curve", [])),
        }
        report = refine_with_cross_consensus(report)
        report["story_forensics"] = run_deep_story_forensics(chapters, report)
        report = synthesize_narrative_portraits(chapters, report)
    

        # --- V3 SINGLE-PASS CORPUS, FULL-BOOK CAST/KINSHIP & 13-POINT CONTINUITY AUDIT ---
        try:
            from incremental_cache_v3 import load_or_build_corpus_v3 as build_precomputed_corpus
            from forensics_and_continuity_v3 import (
                extract_full_book_cast_dossiers,
                build_full_book_relationship_graph,
                build_world_arcs_and_13point_continuity,
            )
            v3_corpus = build_precomputed_corpus(chapters, file_path)
            v3_dossiers = extract_full_book_cast_dossiers(v3_corpus)
            v3_grouped_web, v3_all_arcs = build_full_book_relationship_graph(v3_corpus, v3_dossiers)
            v3_world = build_world_arcs_and_13point_continuity(v3_corpus, v3_dossiers)

            old_d_map = {d.get("name"): d for d in report.get("story_forensics", {}).get("character_dossiers", [])}
            for vd in v3_dossiers:
                od = old_d_map.get(vd["name"], {})
                vd["voice_fingerprint"] = od.get("voice_fingerprint", "Contextual Dialogue & Narration")
                vd["signature_powers_and_traits"] = od.get("signature_powers_and_traits", [])
                vd["inside_perspective"] = od.get("inside_perspective", "")
                vd["outside_perspective"] = od.get("outside_perspective", "")

            sf = report.setdefault("story_forensics", {})
            sf["character_dossiers"] = v3_dossiers
            sf["location_journey_map"] = v3_world["location_itinerary"]
            sf["vessels_and_institutions"] = v3_world["vessels_and_institutions"]
            sf["artifacts_and_lore"] = v3_world["artifacts_and_lore"]

            di = report.setdefault("dynamic_intelligence", {})
            di["character_action_events"] = [f"[Ch {x.get('chapter')}] {x.get('actor')} {x.get('action')} {x.get('target')}: {x.get('evidence')}" for x in v3_world["action_triples"]]
            di["localized_story_arcs"] = v3_world["named_story_arcs"]

            report["grouped_relationship_web"] = v3_grouped_web
            report["relationship_arcs"] = v3_all_arcs
            report["continuity_and_chekhovs_gun_audit"] = v3_world["continuity_audit"]
            report["nicknames_by_speaker"] = v3_corpus.nicknames_by_speaker
            report["_v3_corpus_obj"] = v3_corpus
            from corpus_engine import build_canonical_segment_labels
            hdr_txt = report.get("origin_and_ip", {}).get("raw_header_preview", "")
            m_ch = re.search(r"Chapters:\s*(\d+)", hdr_txt)
            decl_ch = int(m_ch.group(1)) if m_ch else 0
            seg_labels = build_canonical_segment_labels(v3_corpus.clean_chapters, decl_ch)
            report["canonical_chapters_total"] = decl_ch or max(1, round(len(v3_corpus.clean_chapters) / 6.8))
            report["quest_segments_total"] = len(v3_corpus.clean_chapters)
            report["segment_to_canonical_map"] = seg_labels
            v3_corpus.dynamic_params["segment_labels"] = seg_labels

            from ip_and_narratology_v4 import evaluate_ip_and_divergences
            report["ip_canon_and_divergences"] = evaluate_ip_and_divergences(
                v3_corpus.clean_chapters, report.get("origin_and_ip", {}).get("ip_classification", "")
            )

            # Calibrate Frontmatter Tags, Sci-Fi Genre, Heat Level & In-Progress Status
            ip_d = report.get("origin_and_ip", {})
            raw_hdr = ip_d.get("raw_header_preview", "")
            if "Tags:" in raw_hdr:
                tag_seg = raw_hdr.split("Tags:", 1)[1].split("Likes:")[0].split("\n")[0]
                clean_tags = [t.strip() for t in tag_seg.split(",") if t.strip() and len(t.strip()) in range(2, 35)]
                if clean_tags:
                    ip_d["frontmatter_tags"] = clean_tags
                    ip_d["beginning_tags_found"] = clean_tags
                    ip_d["beginning_tags_count"] = len(clean_tags)

            if "Warhammer 40k" in ip_d.get("ip_classification", ""):
                sf_sc = report.get("all_genre_scores", {}).get("Science Fiction", {})
                if sf_sc:
                    sf_sc["score"] = max(0.68, sf_sc.get("score", 0.4))
                    if not any(g.get("genre") == "Science Fiction" for g in report.get("prescribed_genres", [])):
                        report.setdefault("prescribed_genres", []).insert(
                            0, {"genre": "Science Fiction", "score": sf_sc["score"], "chapter_coverage_pct": max(75.0, sf_sc.get("chapter_coverage_pct", 30.0))}
                        )

            if "comedy" in [t.lower() for t in ip_d.get("frontmatter_tags", [])]:
                report["heat_level"] = "1/5 - Non-Erotic / Comedy & Platonic"

            if "Status: In-Progress" in raw_hdr:
                report.setdefault("unicorn_diagnostics", {})["ending_type"] = "Ongoing / In-Progress Serial (Latest Arc Climax)"

        except Exception as _v3_exc:
            print(f"[V3 Corpus Notice] {_v3_exc}")

        try:
            from pipeline_diagnostic_auditor import run_systemic_pipeline_audit
            report["_systemic_pipeline_audit"] = run_systemic_pipeline_audit(report)
        except Exception as _aud_exc:
            report["_systemic_pipeline_audit"] = {"error": str(_aud_exc)}
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Zero-LLM Book Genre, Trope & Structure Classifier"
    )
    parser.add_argument("book_path", help="Path to .epub or .txt file")
    args = parser.parse_args()

    chapters, raw_opening = load_chapters(args.book_path)
    classifier = ZeroLLMClassifier("taxonomy.json", "tags_taxonomy.json")
    report = classifier.classify_book(chapters, args.book_path, raw_opening)

    print(json.dumps(report, indent=2))
