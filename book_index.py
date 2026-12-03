import re
from collections import Counter, defaultdict
import numpy as np
import networkx as nx
from scipy.signal import find_peaks
from sklearn.feature_extraction.text import TfidfVectorizer


class UnifiedBookIndex:
    """Single-pass coreference-resolved index separating Dialogue, Thought & Narration."""

    def __init__(self, chapters: list[str], top_characters: list[dict], is_second_person: bool = False):
        self.chapters = chapters
        self.top_characters = top_characters
        self.cast_names = [c.get("name", "") for c in top_characters[:12] if c.get("name")]
        self.lead_name = next(iter(self.cast_names), "")
        self.is_second_person = is_second_person
        self.genders = self._infer_genders()
        self.records = []  # List of dicts per sentence with resolved speaker & stream
        self._build_single_pass_index()

    def _infer_genders(self) -> dict:
        gmap = {}
        joined = "\n".join(c[:10000] for c in self.chapters[:20])
        for nm in self.cast_names:
            m_c, f_c = 0, 0
            for m in re.finditer(rf"\b{re.escape(nm)}\b", joined):
                win = joined[max(0, m.start() - 50):min(len(joined), m.end() + 130)].lower()
                m_c += len(re.findall(r"\b(?:he|him|his)\b", win))
                f_c += len(re.findall(r"\b(?:she|her|hers)\b", win))
            if m_c > f_c * 1.4 and m_c >= 2:
                gmap[nm] = "M"
            elif f_c > m_c * 1.4 and f_c >= 2:
                gmap[nm] = "F"
            else:
                gmap[nm] = "U"
        return gmap

    def _build_single_pass_index(self):
        quote_rx = re.compile(r'["“]([^"”]{2,})["”]')
        thought_rx = re.compile(r"(?:^|\s)'([^']{4,})'(?=\s|[,.!?])")
        for ch_idx, ch in enumerate(self.chapters, start=1):
            last_m = ""
            last_f = ""
            last_any = self.lead_name
            for sent in re.split(r"(?<=[.!?])\s+", ch[:18000]):
                s_clean = sent.strip()
                if len(s_clean) < 12:
                    continue
                mentioned = []
                for nm in self.cast_names:
                    if re.search(rf"\b{re.escape(nm)}\b", s_clean):
                        mentioned.append(nm)
                        last_any = nm
                        g = self.genders.get(nm, "U")
                        if g == "M":
                            last_m = nm
                        elif g == "F":
                            last_f = nm

                # Resolve 2nd-person & gender-matched pronouns when no explicit name appears
                resolved = list(mentioned)
                if self.is_second_person and self.lead_name and re.search(r"\b(?:you|your)\b", s_clean, re.I):
                    if self.lead_name not in resolved:
                        resolved.append(self.lead_name)
                if not mentioned:
                    if re.search(r"\b(?:she|her)\b", s_clean, re.I) and last_f:
                        resolved.append(last_f)
                    elif re.search(r"\b(?:he|him)\b", s_clean, re.I) and last_m:
                        resolved.append(last_m)

                spoken = " ".join(quote_rx.findall(s_clean))
                thought = " ".join(thought_rx.findall(s_clean))
                narration = thought_rx.sub("", quote_rx.sub("", s_clean)).strip()

                self.records.append({
                    "chapter": ch_idx,
                    "raw": s_clean,
                    "spoken": spoken,
                    "thought": thought,
                    "narration": narration,
                    "explicit_chars": mentioned,
                    "resolved_chars": resolved,
                    "active_anchor": next(iter(resolved), last_any),
                })

    def compute_cliques_and_accommodation(self) -> dict:
        """Detects cast sub-groups (NetworkX) & per-partner speech accommodation."""
        G = nx.Graph()
        for nm in self.cast_names:
            G.add_node(nm)
        partner_word_lens = defaultdict(list)
        baseline_word_lens = defaultdict(list)

        for rec in self.records:
            chars = rec["resolved_chars"]
            if len(chars) >= 2:
                for i in range(len(chars)):
                    for j in range(i + 1, len(chars)):
                        u, v = sorted((chars[i], chars[j]))
                        if G.has_edge(u, v):
                            G[u][v]["weight"] += 1
                        else:
                            G.add_edge(u, v, weight=1)
            if rec["spoken"] and len(chars) == 1:
                baseline_word_lens[chars.pop(0) if False else next(iter(chars))].append(len(rec["spoken"].split()))
            elif rec["spoken"] and len(chars) >= 2:
                w_len = len(rec["spoken"].split())
                for c_a in chars[:2]:
                    for c_b in chars[:2]:
                        if c_a != c_b:
                            partner_word_lens[(c_a, c_b)].append(w_len)

        cliques = []
        if G.number_of_edges() > 0:
            try:
                comms = nx.community.greedy_modularity_communities(G, weight="weight")
                for idx, cm in enumerate(comms, start=1):
                    members = sorted(list(cm))
                    if len(members) >= 2:
                        cliques.append(f"Circle {idx}: {', '.join(members)}")
            except Exception:
                pass

        accommodation_notes = []
        for (ca, cb), lens in sorted(partner_word_lens.items(), key=lambda x: len(x[-1]), reverse=True):
            if len(lens) >= 6 and len(baseline_word_lens[ca]) >= 4:
                avg_pair = round(sum(lens) / len(lens), 1)
                avg_base = round(sum(baseline_word_lens[ca]) / len(baseline_word_lens[ca]), 1)
                diff = round(avg_pair - avg_base, 1)
                if abs(diff) >= 2.5:
                    shift_lbl = "more expansive/detailed" if diff > 0 else "more concise/blunt"
                    accommodation_notes.append(
                        f"{ca} speaks {shift_lbl} with {cb} ({avg_pair}w vs {avg_base}w baseline)"
                    )
        return {
            "cast_cliques": cliques[:5],
            "speech_accommodation": accommodation_notes[:8],
        }

    def compute_concept_drift_and_waveform(self, pacing_curve: list[dict]) -> dict:
        """Finds temporal TF-IDF concept surges & SciPy tension-release peaks."""
        drift_events = []
        if len(self.chapters) >= 6:
            try:
                vec = TfidfVectorizer(max_features=300, stop_words="english", min_df=2, max_df=0.45)
                mat = vec.fit_transform([c[:12000] for c in self.chapters]).toarray()
                terms = vec.get_feature_names_out()
                # Divide into 4 narrative quarters
                q = max(1, len(self.chapters) // 4)
                for qi in range(4):
                    s_c = qi * q
                    e_c = len(self.chapters) if qi == 3 else (qi + 1) * q
                    sub = mat[s_c:e_c]
                    if len(sub) > 0:
                        top_idx = np.argsort(np.mean(sub, axis=0))[::-1][:4]
                        kw = [str(terms[k]) for k in top_idx]
                        drift_events.append(f"Ch {s_c + 1}-{e_c}: {', '.join(kw)}")
            except Exception:
                pass

        # SciPy peak detection on chapter cliffhanger/tension curve
        waveform_label = "Balanced Narrative Cadence"
        peak_chaps = []
        if len(pacing_curve) >= 6:
            sig = np.array([p.get("cliffhanger_score", 0.5) for p in pacing_curve], dtype=float)
            peaks, _ = find_peaks(sig, distance=3, prominence=0.14)
            peak_chaps = [int(p) + 1 for p in peaks]
            if len(peak_chaps) >= 5:
                waveform_label = f"Episodic Mission-and-Sanctuary Peaks (Ch {', '.join(map(str, peak_chaps[:8]))})"
            elif len(peak_chaps) >= 2:
                waveform_label = f"Multi-Act Rising Escalation (Peaks at Ch {', '.join(map(str, peak_chaps))})"

        return {
            "temporal_concept_drift": drift_events,
            "tension_waveform": waveform_label,
            "tension_peak_chapters": peak_chaps,
        }
