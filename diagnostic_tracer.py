import re
import json
from collections import Counter
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np
from scipy.sparse import csr_matrix


def build_diagnostic_trace(
    book_name: str,
    chapters: list[str],
    raw_opening: str,
    report: dict
) -> dict:
    """Generates an evidence-backed reasoning trace for LLM rule-tuning."""
    # 1. Top 15 most distinctive TF-IDF words in this book
    vec = TfidfVectorizer(
        lowercase=True, stop_words="english", max_df=0.80, token_pattern=r"(?u)\b[a-zA-Z]{4,}\b", max_features=5000
    )
    mat = csr_matrix(vec.fit_transform(chapters))
    scores = np.asarray(mat.sum(axis=0)).ravel()
    terms = vec.get_feature_names_out()
    top_idx = scores.argsort()[::-1][:18]
    distinctive_vocab = [
        {"word": str(terms[i]), "tfidf_sum": round(float(scores[i]), 2)}
        for i in top_idx
    ]


    # 2. Character & Alias Evidence + Same-Sentence Collision Check
    struct = report.get("structural_analysis", {})
    top_chars = struct.get("top_characters", [])
    full_sample = "\n".join(chapters[:15] + chapters[-5:])
    sentences = re.split(r"(?<=[.!?])\s+", full_sample)

    cast_evidence = []
    for c_obj in top_chars[:8]:
        main_n = c_obj.get("name", "")
        aliases = c_obj.get("aliases", [])
        sample_sents = []
        alias_collisions = {}

        for al in aliases:
            same_sent_hits = 0
            ev_sents = []
            for s in sentences:
                has_main = bool(re.search(rf"\b{re.escape(main_n)}\b", s))
                has_al = bool(re.search(rf"\b{re.escape(al)}\b", s))
                if has_main and has_al:
                    same_sent_hits += 1
                    if len(ev_sents) < 2:
                        ev_sents.append(s[:220])
            alias_collisions[al] = {
                "same_sentence_cooccurrence": same_sent_hits,
                "sample_evidence": ev_sents
            }

        for s in sentences:
            if re.search(rf"\b{re.escape(main_n)}\b", s) and 40 <= len(s) <= 220:
                sample_sents.append(s.strip())
                if len(sample_sents) >= 2:
                    break

        cast_evidence.append({
            "character": main_n,
            "role": c_obj.get("role", ""),
            "aliases_assigned": aliases,
            "alias_audit": alias_collisions,
            "context_samples": sample_sents
        })

    # 3. Borderline capitalized words (potential missed nicknames)
    known_names = {c.get("name", "").lower() for c in top_chars}
    for c in top_chars:
        for a in c.get("aliases", []):
            known_names.add(a.lower())

    cap_counts = Counter()
    cap_samples = {}
    for s in sentences[:1200]:
        for m in re.finditer(r"(?<=[a-z,;:\s])\b([A-Z][a-z]{2,16})\b", s):
            w = m.group(1)
            if w.lower() not in known_names:
                cap_counts[w] += 1
                if w not in cap_samples and 35 <= len(s) <= 200:
                    cap_samples[w] = s.strip()

    unassigned_caps = [
        {"token": tok, "hits": cnt, "sample": cap_samples.get(tok, "")}
        for tok, cnt in cap_counts.most_common(12)
        if cnt >= 4
    ]
    # 4. POV & Quote Detection Sample (checks single vs double quotes)
    first_chap = chapters[0] if chapters else ""
    double_quotes = len(re.findall(r'["“][^"”]+["”]', first_chap))
    single_quotes = len(re.findall(r"(?:^|\s)['‘][^'’]{6,}['’]", first_chap))
    narration_snips = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", first_chap[:2500])
        if 40 <= len(s) <= 200
    ][:3]

    # 5. Ending Evidence Snippet
    last_words = chapters[-1].split() if chapters else []
    ending_tail = " ".join(last_words[-220:])

    # 6. Top Genres & Subgenres Summary
    genres = report.get("prescribed_genres", [])
    subgenres = report.get("prescribed_subgenres", [])[:6]
    orig = report.get("origin_and_ip", {})
    uni = report.get("unicorn_diagnostics", {})

    # Near-miss genres & rejected capitalized reasons
    all_g = report.get("all_genre_scores", {})
    near_miss_g = [
        {"genre": g, **m} for g, m in list(all_g.items())[3:7]
    ]

    return {
        "book_file": book_name,
        "chapters_scanned": report.get("total_chapters_scanned", 0),
        "total_chapters_in_book": report.get("total_chapters_in_book", 0),
        "distinctive_book_vocabulary": distinctive_vocab,
        "ip_and_frontmatter_trace": {
            "classification": orig.get("ip_classification"),
            "series_status": orig.get("series_status"),
            "detected_franchises": orig.get("detected_franchises", []),
            "beginning_tags_found": orig.get("beginning_tags_found", []),
            "raw_header_preview": raw_opening[:550]
        },
        "genre_and_subgenre_trace": {
            "prescribed_genres": genres,
            "near_miss_genres": near_miss_g,
            "prescribed_subgenres": subgenres,
            "prescribed_tropes": report.get("prescribed_tropes", [])[:10],
            "heat_level": report.get("heat_level")
        },
        "pov_and_quote_trace": {
            "detected_pov": struct.get("pov_and_tense", {}),
            "ch1_double_quote_blocks": double_quotes,
            "ch1_single_quote_blocks": single_quotes,
            "ch1_narration_samples": narration_snips
        },
        "cast_and_alias_trace": cast_evidence,
        "unassigned_capitalized_candidates": unassigned_caps,
        "dynamic_intelligence_trace": report.get("dynamic_intelligence", {}),
        "ending_and_arc_trace": {
            "ending_type": uni.get("ending_type"),
            "ending_scores": uni.get("ending_scores", {}),
            "final_220_words_snippet": ending_tail,
            "relationship_arcs": uni.get("relationship_arcs", [])
        }
    }


def compact_trace_for_clipboard(trace: dict, max_chars: int = 8100) -> str:
    """Progressively compacts diagnostic trace JSON to strictly <= max_chars."""
    import copy
    data = copy.deepcopy(trace)

    # Pass 1: Compact JSON without whitespace
    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    if len(out) <= max_chars:
        return out

    # Pass 2: Shorten text snippets & cap secondary lists
    if "distinctive_book_vocabulary" in data:
        data["distinctive_book_vocabulary"] = data["distinctive_book_vocabulary"][:10]
    if "unassigned_capitalized_candidates" in data:
        data["unassigned_capitalized_candidates"] = data["unassigned_capitalized_candidates"][:6]
        for item in data["unassigned_capitalized_candidates"]:
            item["sample"] = item.get("sample", "")[:100]

    ip_t = data.get("ip_and_frontmatter_trace", {})
    if "raw_header_preview" in ip_t:
        ip_t["raw_header_preview"] = ip_t["raw_header_preview"][:240]

    end_t = data.get("ending_and_arc_trace", {})
    if "final_220_words_snippet" in end_t:
        end_t["final_220_words_snippet"] = end_t["final_220_words_snippet"][:420]

    for c_item in data.get("cast_and_alias_trace", []):
        c_item["context_samples"] = [s[:110] for s in c_item.get("context_samples", [])[:1]]
        for al_info in c_item.get("alias_audit", {}).values():
            al_info["sample_evidence"] = [s[:110] for s in al_info.get("sample_evidence", [])[:1]]

    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    if len(out) <= max_chars:
        return out

    # Pass 3: Trim remaining lists to top 5 if still over limit
    data["cast_and_alias_trace"] = data.get("cast_and_alias_trace", [])[:5]
    end_t.pop("ending_scores", None)
    data.get("genre_and_subgenre_trace", {}).pop("near_miss_genres", None)

    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return out[:max_chars]
