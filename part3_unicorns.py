import re
from collections import Counter, defaultdict
import numpy as np
from sentence_transformers import SentenceTransformer
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


class UnicornEngine:
    def __init__(self, model: SentenceTransformer):
        self.model = model
        self.vader = SentimentIntensityAnalyzer()

        self.ending_anchors = {
            "Happily Ever After (HEA)": self.model.encode(
                "Joyful resolution, reunion, wedding, peace restored, "
                "lovers united, hope and happiness for the future.",
                normalize_embeddings=True
            ),
            "Series Cliffhanger / Unresolved": self.model.encode(
                "Sudden shock, ambush, betrayal revealed, looming war, "
                "abrupt cutoff, unanswered questions, danger approaching.",
                normalize_embeddings=True
            ),
            "Tragic / Bleak Ending": self.model.encode(
                "Death, grief, devastating loss, sacrifice, ruin, "
                "despair, sorrow, and irreversible tragedy.",
                normalize_embeddings=True
            ),
            "Bittersweet / Open Ending": self.model.encode(
                "Quiet farewell, hard-won survival with lingering cost, "
                "reflective departure, mixed sorrow and hope.",
                normalize_embeddings=True
            )
        }

    def _classify_ending(self, chapters: list[str]) -> dict:
        last_chap_words = chapters[-1].split() if chapters else []
        epilogue_text = " ".join(last_chap_words[-450:])
        climax_text = " ".join(last_chap_words[-1100:-450]) or epilogue_text
        v_epi = self.model.encode(epilogue_text, normalize_embeddings=True)
        v_cli = self.model.encode(climax_text, normalize_embeddings=True)
        tail_vec = (0.75 * v_epi) + (0.25 * v_cli)
        tail_vec = tail_vec / max(1e-8, float(np.linalg.norm(tail_vec)))
        tail_text = epilogue_text

        scores = {}
        for label, anchor in self.ending_anchors.items():
            raw_sim = float(np.dot(tail_vec, anchor))
            scores[label] = round(raw_sim, 3)

        best_label, _ = max(scores.items(), key=lambda pair: pair[-1])
        tail_sent = self.vader.polarity_scores(tail_text)["compound"]

        return {
            "ending_type": best_label,
            "final_sentiment": round(tail_sent, 3),
            "ending_scores": scores
        }


    def _detect_timeline_and_format(self, chapters: list[str]) -> dict:
        num_chaps = max(1, len(chapters))
        epistolary_hits = 0
        flashback_chaps = 0
        year_markers = set()

        epist_rx = re.compile(
            r"(?:^|\n)\s*(?:Dear\s+[A-Z]|Journal\s+Entry|Log\s+\d+|"
            r"Transcript|Exhibit\s+[A-Z0-9]|From:\s*|Date:\s*)",
            re.IGNORECASE
        )
        year_rx = re.compile(r"\b(1[0-9]{3}|20[0-2][0-9])\b")
        past_perf_rx = re.compile(
            r"\bhad\s+(?:been|gone|seen|known|done|made|left|taken|said)\b",
            re.IGNORECASE
        )

        for chap in chapters:
            if len(epist_rx.findall(chap)) >= 2:
                epistolary_hits += 1

            years = year_rx.findall(chap[:600])
            for y in years:
                year_markers.add(y)

            words = chap.split()
            w_len = max(1, len(words))
            pp_density = len(past_perf_rx.findall(chap)) / (w_len / 1000.0)
            if pp_density >= 6.5:
                flashback_chaps += 1

        quest_rx = re.compile(
            r"(?:Voting\s+closed|voters|★\s*\d+/\d+|\[X\]\s+[A-Z])",
            re.IGNORECASE
        )
        quest_hits = sum(1 for c in chapters if quest_rx.search(c))
        if quest_hits / num_chaps >= 0.15:
            t_style = "Interactive Quest / Reader-Voted Fiction"
        elif epistolary_hits / num_chaps >= 0.25:
            t_style = "Epistolary / Documents & Logs"
        elif len(year_markers) >= 3:
            t_style = f"Dual / Multi-Timeline ({len(year_markers)} eras)"
        elif flashback_chaps / num_chaps >= 0.30:
            t_style = "Nonlinear / Heavy Flashbacks"
        else:
            t_style = "Linear Chronological Timeline"

        return {
            "timeline_structure": t_style,
            "flashback_chapter_count": flashback_chaps,
            "epistolary_chapter_count": epistolary_hits
        }
    def _analyze_relationships_and_glossary(
        self, chapters: list[str], top_characters: list[dict], is_first_person: bool = False, pov_mode: str = ""
    ) -> tuple[list[dict], list[dict]]:
        num_chaps = len(chapters)
        if num_chaps < 3 or not top_characters:
            return [], []

        names = [c["name"] for c in top_characters[:12]]
        lead_char = next(iter(names), "Protagonist")
        is_2nd_pov = "Second-Person" in pov_mode
        first_intro = {}
        pair_act1 = defaultdict(list)
        pair_act2 = defaultdict(list)
        pair_act3 = defaultdict(list)
        pair_cues = defaultdict(Counter)
        cue_patterns = {
            "hostile": re.compile(r"\b(?:kill|shoot|gun|weapon|aim|threat|hate|attack|fight|blade|hostil|glare|snarl|enemy)\w*\b", re.I),
            "banter": re.compile(r"\b(?:teas|quip|sarcas|smirk|grin|snort|banter|mock|clap|roll\w*\s+eyes|absurd|bicker)\w*\b", re.I),
            "patience": re.compile(r"\b(?:explain|genuine|honest|blunt|patient|calm|understand|reason|listen|quietly|hold\s+back)\w*\b", re.I),
            "comfort": re.compile(r"\b(?:sleep|bed|safe|protect|heal|comfort|hug|pat|gentle|trust|forgiv|care|warm|help|rescue)\w*\b", re.I),
        }

        act1_end = max(1, num_chaps // 3)
        act3_start = max(act1_end + 1, (num_chaps * 2) // 3)

        banter_rx = re.compile(
            r"\b(?:giggl\w*|quip\w*|snicker\w*|teas\w*|coo\w*|grin\w*|snort\w*|jok\w*|absurd|chuckle\w*)\b",
            re.IGNORECASE
        )
        for idx, chap in enumerate(chapters, start=1):
            head_chunk = chap[:350]
            guest_speaker = None
            for cand_n in names[1:]:
                if re.search(
                    rf"(?:From\s+(?:the\s+)?{re.escape(cand_n)}|POV\s*:\s*{re.escape(cand_n)}|{re.escape(cand_n)}.{{0,15}}eyes)",
                    head_chunk,
                    re.IGNORECASE
                ):
                    guest_speaker = cand_n
                    break
            sentences = re.split(r"(?<=[.!?])\s+", chap)
            for sent in sentences:
                present = [
                    n for n in names
                    if re.search(rf"\b{re.escape(n)}\b", sent)
                ]
                if is_2nd_pov:
                    # In 2nd-person quests, "you/your" IS the primary lead (e.g., Atlas),
                    # whereas "I/me/my" belongs to the chapter's guest POV speaker!
                    if re.search(r"\b(?:you|your|yours)\b", sent, re.IGNORECASE):
                        if lead_char not in present:
                            present.append(lead_char)
                    elif guest_speaker and re.search(r"\b(?:I|me|my|mine)\b", sent):
                        if guest_speaker not in present:
                            present.append(guest_speaker)
                elif is_first_person and re.search(r"\b(?:I|me|my)\b", sent):
                    if lead_char not in present:
                        present.append(lead_char)
                if not present:
                    continue

                for n in present:
                    if n not in first_intro and 40 <= len(sent) <= 260 and "Voting closed" not in sent and "★" not in sent:
                        first_intro[n] = sent.strip()

                if len(present) >= 2:
                    comp = self.vader.polarity_scores(sent)["compound"]
                    if comp < -0.10 and banter_rx.search(sent):
                        comp *= 0.35
                    unique_p = sorted(set(present))
                    for i in range(len(unique_p)):
                        for j in range(i + 1, len(unique_p)):
                            pair = (unique_p[i], unique_p[j])
                            if idx <= act1_end:
                                pair_act1[pair].append(comp)
                                if comp <= -0.25:
                                    pair_cues[pair]["early_hostile"] += 1
                            elif idx >= act3_start:
                                pair_act3[pair].append(comp)
                            else:
                                pair_act2[pair].append(comp)
                            for c_key, c_rx in cue_patterns.items():
                                if c_rx.search(sent):
                                    pair_cues[pair][c_key] += 1

        arcs = []
        all_pairs = set(pair_act1.keys()) | set(pair_act2.keys()) | set(pair_act3.keys())
        for pair in all_pairs:
            s1_list = pair_act1.get(pair, [])
            s2_list = pair_act2.get(pair, [])
            s3_list = pair_act3.get(pair, [])
            if len(s1_list) + len(s2_list) + len(s3_list) < 2:
                continue

            avg1 = float(np.mean(s1_list)) if s1_list else 0.0
            avg2 = float(np.mean(s2_list)) if s2_list else avg1
            avg3 = float(np.mean(s3_list)) if s3_list else avg2
            delta = avg3 - avg1
            cues = pair_cues[pair]
            tot = max(1, len(s1_list) + len(s2_list) + len(s3_list))

            h_rate = cues["hostile"] / tot
            b_rate = cues["banter"] / tot
            p_rate = cues["patience"] / tot
            c_rate = cues["comfort"] / tot

            # Nuanced Behavioral & Trajectory Classification
            eh_rate = cues["early_hostile"] / max(1, len(s1_list))
            if cues["early_hostile"] >= 2 and eh_rate >= 0.07 and (p_rate >= 0.06 or c_rate >= 0.10) and avg3 >= -0.05:
                arc_type = "Hostile Friction -> Grudging Mutual Respect & Ceasefire"
            elif cues["early_hostile"] >= 2 and eh_rate >= 0.07 and avg3 < -0.05:
                arc_type = "Antagonistic Rivalry / Guarded Hostility"
            elif h_rate >= 0.12 and c_rate >= 0.12 and avg3 >= 0.05:
                arc_type = "Deflective Front (Harsh Words, Protective Actions)"
            elif b_rate >= 0.12 and (c_rate >= 0.08 or avg3 >= 0.12):
                arc_type = "Playful Sparring & Affectionate Banter"
            elif p_rate >= 0.10 and c_rate >= 0.12:
                arc_type = "Patient Emotional Anchor & Trauma-Informed Trust"
            elif c_rate >= 0.16 and avg3 >= 0.15:
                arc_type = "Protective Caretaker & Trusted Bond"
            elif avg1 <= -0.06 and delta >= 0.12:
                arc_type = "Friction -> Earned Trust & Alliance"
            elif avg1 >= 0.10 and delta <= -0.18 and cues["hostile"] >= 4:
                arc_type = "Fracturing Bond / Growing Rift"
            elif avg1 >= 0.08 and avg3 >= 0.14:
                arc_type = "Ride-or-Die / Loyal Comrades"
            elif p_rate >= 0.08 or b_rate >= 0.08:
                arc_type = "Blunt Honesty & Boundary-Setting Dynamic"
            else:
                arc_type = "Guarded Coexistence / Evolving Dynamic"

            ctx_tags = []
            if cues["early_hostile"] >= 2 and eh_rate >= 0.07:
                ctx_tags.append("Early Lethal Friction")
            if b_rate >= 0.10:
                ctx_tags.append("Banter / Clapback")
            if p_rate >= 0.08:
                ctx_tags.append("Blunt Honesty / Emotional Explanation")
            if c_rate >= 0.10:
                ctx_tags.append("Lowered Guard / Shared Comfort")

            p_a, p_b = pair
            arcs.append({
                "pair": f"{p_a} & {p_b}",
                "char_a": p_a,
                "char_b": p_b,
                "interactions": tot,
                "arc_type": arc_type,
                "context_modifiers": ctx_tags,
                "act1_sentiment": round(avg1, 2),
                "act3_sentiment": round(avg3, 2)
            })

        glossary = [
            {
                "character": n,
                "first_appearance_line": first_intro.get(
                    n, "Appears early in narrative."
                )
            }
            for n in names
        ]

        deduped = []
        seen_pair_keys = set()
        for a in arcs:
            pk = a.get("pair", "")
            if pk and pk not in seen_pair_keys:
                seen_pair_keys.add(pk)
                deduped.append(a)
        return deduped[:45], glossary
    def _detect_filler_and_audio_score(
        self,
        chapters: list[str],
        chapter_vecs: np.ndarray,
        pacing_curve: list[dict]
    ) -> dict:
        filler_chapters = []
        for idx in range(1, len(chapters)):
            sim_prev = float(np.dot(chapter_vecs[idx], chapter_vecs[idx - 1]))
            p_info = pacing_curve[idx] if idx < len(pacing_curve) else {}
            diag = p_info.get("dialogue_pct", 30.0)
            act = p_info.get("action_density_pct", 12.0)

            if sim_prev >= 0.87 and diag < 20.0 and act < 10.5:
                filler_chapters.append(idx + 1)

        # Audiobook readiness: dialogue tags + complex invented words
        full_sample = " ".join(" ".join(chapters[:6]).split()[:12000])
        quote_blocks = len(re.findall(r'["“][^"”]+["”]', full_sample))
        tag_verbs = len(re.findall(
            r"\b(?:said|asked|replied|whispered|shouted|muttered)\b",
            full_sample,
            re.IGNORECASE
        ))
        tag_ratio = tag_verbs / max(1, quote_blocks)

        words = re.findall(r"\b[A-Za-z]{4,}\b", full_sample)
        mid_caps = sum(1 for w in words[1:] if w[0].isupper())
        propn_rate = mid_caps / max(1, len(words))

        audio_score = 75
        if tag_ratio >= 0.35:
            audio_score += 12
        elif tag_ratio < 0.15 and quote_blocks > 30:
            audio_score -= 15

        if propn_rate > 0.085:
            audio_score -= 15
        elif propn_rate < 0.04:
            audio_score += 8

        audio_score = max(10, min(99, audio_score))
        if audio_score >= 80:
            audio_label = f"{audio_score}/100 - Great for Audiobooks"
        elif audio_score >= 60:
            audio_label = f"{audio_score}/100 - Moderate Focus Needed"
        else:
            audio_label = f"{audio_score}/100 - Dense / Better Read in Print"

        return {
            "filler_chapter_count": len(filler_chapters),
            "filler_chapters": filler_chapters[:15],
            "audiobook_readiness": audio_label
        }

    def analyze_unicorns(
        self,
        chapters: list[str],
        chapter_vecs: np.ndarray,
        structural_report: dict
    ) -> dict:
        ending = self._classify_ending(chapters)
        timeline = self._detect_timeline_and_format(chapters)
        top_chars = structural_report.get("top_characters", [])
        pov_val = structural_report.get("pov_and_tense", {}).get("pov", "")
        is_1st = pov_val in {"First-Person POV", "Second-Person POV"}
        arcs, glossary = self._analyze_relationships_and_glossary(
            chapters, top_chars, is_first_person=is_1st, pov_mode=pov_val
        )
        pacing_curve = structural_report.get("chapter_pacing_curve", [])
        filler_audio = self._detect_filler_and_audio_score(
            chapters, chapter_vecs, pacing_curve
        )

        return {
            **ending,
            **timeline,
            "relationship_arcs": arcs,
            "spoiler_free_glossary": glossary,
            **filler_audio
        }
