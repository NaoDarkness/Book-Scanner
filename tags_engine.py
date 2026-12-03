import re
import json
import numpy as np
from sentence_transformers import SentenceTransformer


class TaggingEngine:
    def __init__(
        self,
        model: SentenceTransformer,
        tags_path: str = "tags_taxonomy.json"
    ):
        self.model = model
        with open(tags_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

        self.anchors = {}
        for category, items in self.data.items():
            self.anchors[category] = {}
            for name, cfg in items.items():
                self.anchors[category][name] = self.model.encode(
                    cfg["anchor"], normalize_embeddings=True
                )

    def analyze_tags(
        self,
        chapters: list[str],
        chapter_vecs: np.ndarray,
        tfidf_matrix,
        vocab: dict
    ) -> dict:
        num_chapters = len(chapters)

        def eval_group(group_name: str, min_cov: float = 0.15) -> list[dict]:
            results = []
            items = self.data[group_name]

            for name, cfg in items.items():
                anchor_vec = self.anchors[group_name][name]
                sem_scores = np.dot(chapter_vecs, anchor_vec)
                sem_norm = np.clip((sem_scores - 0.08) / 0.28, 0.0, 1.0)

                keywords = cfg.get("keywords", [])
                kw_idx = [
                    vocab[k.lower()] for k in keywords if k.lower() in vocab
                ]
                if kw_idx:
                    kw_raw = np.asarray(
                        tfidf_matrix[:, kw_idx].sum(axis=1)
                    ).ravel()
                    kw_norm = np.clip(kw_raw / 0.14, 0.0, 1.0)
                else:
                    kw_norm = np.zeros(num_chapters)

                regex_list = cfg.get("regex", [])
                if regex_list:
                    compiled = [
                        re.compile(p, re.IGNORECASE) for p in regex_list
                    ]
                    rx_hits = np.array([
                        sum(len(rx.findall(c)) for rx in compiled)
                        for c in chapters
                    ])
                    rx_norm = np.clip(rx_hits / 2.0, 0.0, 1.0)
                    comb = (
                        (0.50 * sem_norm)
                        + (0.30 * kw_norm)
                        + (0.20 * rx_norm)
                    )
                else:
                    comb = (0.65 * sem_norm) + (0.35 * kw_norm)

                cov = float(np.mean(comb >= 0.26))
                top_k = max(1, num_chapters // 4)
                top_score = float(np.mean(np.sort(comb)[-top_k:]))

                final = top_score if cov >= min_cov else top_score * 0.70
                results.append({
                    "tag": name,
                    "score": round(final, 3),
                    "coverage_pct": round(cov * 100, 1)
                })

            return sorted(results, key=lambda x: x["score"], reverse=True)
        # 1. Tropes & Micro-Tropes (Top matches >= 0.22)
        tropes = [
            t for t in eval_group("tropes", min_cov=0.15)
            if t["score"] >= 0.22
        ]

        # 2. Mood Pie Breakdown (Always populates 100% pie)
        raw_moods = eval_group("moods", min_cov=0.0)
        weighted = [(m, m["score"] ** 2) for m in raw_moods]
        mood_sum = sum(w for _, w in weighted) or 1.0
        mood_pie = [
            {
                "mood": m["tag"],
                "share_pct": round((w / mood_sum) * 100, 1),
                "raw_score": m["score"]
            }
            for m, w in weighted
        ]

        # 3. Heat / Spice Rating (1 to 5 scale)
        heat_scores = {
            h["tag"]: h for h in eval_group("heat_levels", min_cov=0.05)
        }
        exp_score = heat_scores["Explicit / High Spice"]["score"]
        sen_score = heat_scores["Sensual / Steamy"]["score"]

        if exp_score >= 0.45:
            spice_rating = "5/5 - Explicit / Erotica"
        elif exp_score >= 0.28:
            spice_rating = "4/5 - Open Door / Steamy"
        elif sen_score >= 0.34:
            spice_rating = "3/5 - Moderate / Sensual"
        elif sen_score >= 0.22:
            spice_rating = "2/5 - Mild / Fade to Black"
        else:
            spice_rating = "1/5 - Clean / Sweet"

        # 4. Content Warnings
        warnings = [
            w for w in eval_group("content_warnings", min_cov=0.08)
            if w["score"] >= 0.24
        ]

        return {
            "prescribed_tropes": tropes[:8],
            "mood_pie": mood_pie,
            "heat_level": spice_rating,
            "content_warnings": warnings
        }
