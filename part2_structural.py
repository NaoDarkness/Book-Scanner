import re
from collections import Counter, defaultdict
import numpy as np
import spacy
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

NON_NAMES = {
    "the", "and", "but", "for", "nor", "yet", "so", "if", "then", "when",
    "he", "him", "his", "himself", "she", "her", "hers", "herself",
    "they", "them", "their", "theirs", "you", "your", "yours", "yourself",
    "we", "us", "our", "ours", "it", "its", "itself", "voting", "voters",
    "addendum", "dice", "rolls", "posting", "closed", "summary", "words",
    "he", "him", "his", "himself", "she", "her", "hers", "herself",
    "they", "them", "their", "theirs", "you", "your", "yours", "yourself",
    "we", "us", "our", "ours", "it", "its", "itself", "voting", "voters",
    "he", "him", "his", "himself", "she", "her", "hers", "herself",
    "they", "them", "their", "theirs", "you", "your", "yours", "yourself",
    "we", "us", "our", "ours", "it", "its", "itself", "voting", "voters",
    "where", "while", "after", "before", "until", "unless", "since",
    "although", "though", "because", "however", "therefore", "moreover",
    "meanwhile", "suddenly", "finally", "perhaps", "maybe", "chapter",
    "part", "prologue", "epilogue", "book", "monday", "tuesday",
    "wednesday", "thursday", "friday", "saturday", "sunday", "january",
    "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "yes", "no", "oh",
    "ah", "hey", "well", "now", "here", "there", "this", "that", "these",
    "those", "what", "who", "whom", "whose", "which", "why", "how",
    "god", "gods", "lord", "lady", "king", "queen", "prince", "princess",
    "duke", "sir", "madam", "master", "elder", "captain", "doctor",
    "professor", "sergeant", "general", "emperor", "empress", "system",
    "status", "level", "skill", "quest", "mana", "earth", "north",
    "south", "east", "west", "hell", "damn", "fuck", "shit", "okay"
}

PRONOUN_PATTERN = re.compile(
    r"\b(?:he|him|his|himself|she|her|hers|herself|they|them|their)\b",
    re.IGNORECASE
)
SPEECH_VERB_PATTERN = re.compile(
    r"\b(?:said|asked|replied|muttered|shouted|whispered|snorted|grinned|"
    r"sighed|laughed|frowned|nodded|glared|yelled|growled|smirked)\b",
    re.IGNORECASE
)
class StructuralEngine:
    def __init__(self):
        print("Loading spaCy (en_core_web_sm) & VADER on CPU...")
        self.nlp = spacy.load(
            "en_core_web_sm", disable=["parser", "lemmatizer"]
        )
        self.nlp.add_pipe("sentencizer")
        self.vader = SentimentIntensityAnalyzer()

    def _count_syllables(self, word: str) -> int:
        word = re.sub(r"[^a-z]", "", word.lower())
        if not word:
            return 0
        if len(word) <= 3:
            return 1
        word = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", word)
        word = re.sub(r"^y", "", word)
        vowels = re.findall(r"[aeiouy]{1,2}", word)
        return max(1, len(vowels))

    def _detect_pov_and_tense(self, docs: list) -> dict:
        first_p = 0
        second_p = 0
        third_p = 0
        past_v = 0
        pres_v = 0
        in_quotes = False

        for doc in docs:
            for tok in doc:
                if '"' in tok.text or "“" in tok.text or "”" in tok.text:
                    in_quotes = not in_quotes
                    continue
                if in_quotes:
                    continue

                low = tok.text.lower()
                if tok.pos_ == "PRON":
                    if low in {"i", "me", "my", "mine", "myself", "we", "us"}:
                        first_p += 1
                    elif low in {"you", "your", "yours", "yourself"}:
                        second_p += 1
                    elif low in {"he", "him", "his", "she", "her", "they"}:
                        third_p += 1
                elif tok.tag_ in {"VBD", "VBN"}:
                    past_v += 1
                elif tok.tag_ in {"VBP", "VBZ"}:
                    pres_v += 1

        # Track chapter-level POV switches (e.g., 2nd-person main + 1st-person guest POVs)
        chap_povs = []
        for doc in docs:
            c1 = sum(1 for t in doc if t.pos_ == "PRON" and t.text.lower() in {"i", "me", "my", "mine"})
            c2 = sum(1 for t in doc if t.pos_ == "PRON" and t.text.lower() in {"you", "your", "yours"})
            c3 = sum(1 for t in doc if t.pos_ == "PRON" and t.text.lower() in {"he", "him", "she", "her", "they"})
            if c2 > c1 and c2 >= c3 * 0.65:
                chap_povs.append("2nd")
            elif c1 > c2 and c1 > c3:
                chap_povs.append("1st")
            else:
                chap_povs.append("3rd")

        total_p = max(1, first_p + second_p + third_p)
        if second_p / total_p >= 0.35 or chap_povs.count("2nd") >= len(docs) * 0.4:
            guest_1st = chap_povs.count("1st")
            pov = (
                f"Second-Person POV (+{guest_1st} Guest 1st-Person POV Chapters)"
                if guest_1st >= 2 else "Second-Person POV"
            )
        elif first_p / total_p >= 0.45:
            pov = "First-Person POV"
        else:
            pov = "Third-Person POV"

        total_v = max(1, past_v + pres_v)
        tense = "Past Tense" if (past_v / total_v) >= 0.55 else "Present Tense"

        return {
            "pov": pov,
            "tense": tense,
            "first_person_pct": round((first_p / total_p) * 100, 1),
            "second_person_pct": round((second_p / total_p) * 100, 1),
            "third_person_pct": round((third_p / total_p) * 100, 1),
            "past_tense_pct": round((past_v / total_v) * 100, 1)
        }

    def _extract_characters_and_aliases(
        self, chapters: list[str], docs: list
    ) -> tuple[list[dict], list[str]]:
        """Finds NER names, pronoun-backed nicknames & titles."""
        ner_counts = Counter()
        pronoun_backed = Counter()
        title_counts = Counter()
        alias_links = defaultdict(Counter)
        explicit_nick_pairs = set()
        chapter_leads = []

        cap_word_rx = re.compile(r"\b([A-Z][a-z]{2,18})\b")
        title_rx = re.compile(
            r"\b(?:the|The)\s+([A-Z][a-z]{3,18}(?:\s+(?:of|the)\s+[A-Z][a-z]{3,18}|\s+[A-Z][a-z]{3,18})?)\b"
        )
        nick_quote_rx = re.compile(
            r"\b([A-Z][a-z]{2,16})\s+[\"“]([A-Z][a-z]{2,16})[\"”]\s+[A-Z][a-z]{2,16}\b"
        )
        appos_rx = re.compile(
            r"\b([A-Z][a-z]{2,16}),\s+the\s+([A-Z][a-z]{2,16}(?:\s+(?:of\s+)?[A-Z][a-z]{2,16}){0,3})"
        )
        particle_rx = re.compile(
            r"\b([A-Z][a-z]{2,16})\s+((?:von|van|de|del|di|al-)\s*[A-Z][a-z]{2,16})\b"
        )
        called_rx = re.compile(
            r"\b([A-Z][a-z]{2,16})\s+(?:was\s+)?(?:called|known\s+as|"
            r"named|dubbed)\s+(?:the\s+)?([A-Z][a-z]{3,18})\b"
        )

        for chap, doc in zip(chapters, docs):
            chap_tally = Counter()

            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    clean = re.sub(r"[^A-Za-z\s]", "", ent.text).strip()
                    parts = clean.split()
                    if parts:
                        tok = parts.pop(0)
                        if tok.lower() not in NON_NAMES and 2 <= len(tok) <= 18:
                            ner_counts[tok] += 1
                            chap_tally[tok] += 1

            sents = re.split(r"(?<=[.!?])\s+", chap[:22000])
            for sent in sents:
                has_speech = bool(SPEECH_VERB_PATTERN.search(sent))
                for match in cap_word_rx.finditer(sent):
                    if match.start() <= 1:
                        continue
                    cand = match.group(1)
                    if cand.lower() in NON_NAMES:
                        continue

                    # Check tight 55-char neighborhood for he/she/they/said
                    start_w = max(0, match.start() - 45)
                    end_w = min(len(sent), match.end() + 55)
                    local_ctx = sent[start_w:end_w]

                    if (
                        PRONOUN_PATTERN.search(local_ctx)
                        or SPEECH_VERB_PATTERN.search(local_ctx)
                        or has_speech
                    ):
                        pronoun_backed[cand] += 1
                        chap_tally[cand] += 1

                if PRONOUN_PATTERN.search(sent) or has_speech:
                    for t_cand in title_rx.findall(sent):
                        first_w = t_cand.split().pop(0).lower()
                        if first_w not in {"next", "other", "same", "first", "last", "only", "whole", "entire"}:
                            full_title = f"The {t_cand}"
                            title_counts[full_title] += 1

                for left_n, right_n in appos_rx.findall(sent):
                    if left_n.lower() not in NON_NAMES:
                        alias_links[left_n][f"The {right_n}"] += 2
                for first_n, part_last in particle_rx.findall(sent):
                    if first_n.lower() not in NON_NAMES:
                        alias_links[first_n][part_last] += 4
                for left_n, right_n in called_rx.findall(sent):
                    if left_n.lower() not in NON_NAMES:
                        alias_links[left_n][f"The {right_n}"] += 3
                for real_n, nick_n in nick_quote_rx.findall(sent):
                    if real_n.lower() not in NON_NAMES:
                        alias_links[real_n][nick_n] += 4

            if chap_tally:
                lead_name, _ = chap_tally.most_common(1).pop(0)
                chapter_leads.append(lead_name)


        combined_scores = Counter()
        for name, cnt in ner_counts.items():
            combined_scores[name] += cnt * 2
        for name, cnt in pronoun_backed.items():
            if cnt >= 4:
                combined_scores[name] += cnt

        top_raw = [
            (n, sc) for n, sc in combined_scores.most_common(25)
            if n.lower() not in NON_NAMES
        ]

        top_raw.sort(key=lambda pair: len(pair[-2]), reverse=True)
        merged = {}
        consumed = set()

        # Pre-build sentence list across book for fast collision checks
        all_sents = []
        for ch in chapters:
            all_sents.extend(re.split(r"(?<=[.!?])\s+", ch[:18000]))

        for i, (name_a, score_a) in enumerate(top_raw):
            if name_a in consumed:
                continue
            aliases = set()
            total_sc = score_a

            for j, (name_b, score_b) in enumerate(top_raw):
                if i == j or name_b in consumed:
                    continue
                low_a, low_b = name_a.lower(), name_b.lower()
                if (
                    len(low_a) >= 4
                    and len(low_b) >= 3
                    and low_a[:3] == low_b[:3]
                    and low_a != low_b
                ):
                    rx_a = re.compile(rf"\b{re.escape(name_a)}\b")
                    rx_b = re.compile(rf"\b{re.escape(name_b)}\b")
                    co_hits = sum(
                        1 for s in all_sents
                        if rx_a.search(s) and rx_b.search(s)
                    )
                    # Only merge if they NEVER appear together as two people
                    if co_hits == 0:
                        aliases.add(name_b)
                        total_sc += score_b
                        consumed.add(name_b)

            # Only attach titles with >= 2 direct appositive/called links
            for linked_title, l_cnt in alias_links.get(name_a, {}).items():
                words_in_t = linked_title.split()
                if l_cnt >= 3 and len(words_in_t) >= 3 and linked_title.lower() != f"the {name_a.lower()}":
                    aliases.add(linked_title)

            merged[name_a] = {
                "mentions": total_sc,
                "aliases": sorted(aliases)
            }

        ranked_cast = sorted(
            merged.items(),
            key=lambda item: item[-1].get("mentions", 0),
            reverse=True
        )

        formatted_cast = []
        for main_name, info in ranked_cast[:10]:
            alias_list = info.get("aliases", [])
            display = (
                f"{main_name} (aka {', '.join(alias_list)})"
                if alias_list else main_name
            )
            formatted_cast.append({
                "name": main_name,
                "display_name": display,
                "aliases": alias_list,
                "mentions": info.get("mentions", 0)
            })

        return formatted_cast, chapter_leads

    def _compute_gini(self, counts: list[int]) -> float:
        """Measures cast concentration (1.0 = Solo Lead, 0.0 = Even Ensemble)."""
        if not counts or sum(counts) == 0:
            return 0.0
        arr = np.sort(np.array(counts, dtype=float))
        n = len(arr)
        index = np.arange(1, n + 1)
        return float(
            (np.sum((2 * index - n - 1) * arr)) / (n * np.sum(arr))
        )

    def _analyze_prose_fingerprint(self, docs: list, full_text: str) -> dict:
        """Measures vocabulary richness, adjective/adverb ornamentation, and sentence cadence."""
        words = [w.lower() for w in re.findall(r"\b[a-z]{2,}\b", full_text[:80000])]
        w_count = max(1, len(words))
        # Root Type-Token Ratio (Guiraud's R) is length-invariant across short & mega books
        guiraud_r = round(len(set(words)) / (w_count ** 0.5), 2)

        adj_adv = 0
        tok_total = 0
        sent_lens = []
        for doc in docs[:15]:
            for tok in doc:
                if tok.is_alpha:
                    tok_total += 1
                    if tok.pos_ in {"ADJ", "ADV"}:
                        adj_adv += 1
            for sent in doc.sents:
                s_words = [t for t in sent if t.is_alpha]
                if len(s_words) >= 3:
                    sent_lens.append(len(s_words))

        mod_pct = round((adj_adv / max(1, tok_total)) * 100, 1)
        if mod_pct < 12.5:
            ornament_label = "Sparse / Punchy Action Prose"
        elif mod_pct <= 18.5:
            ornament_label = "Balanced Narrative Prose"
        else:
            ornament_label = "Ornate / Descriptive Prose"

        cadence_std = round(float(np.std(sent_lens)), 1) if sent_lens else 0.0
        if cadence_std >= 11.0:
            rhythm_label = "Dynamic / High-Contrast Cadence"
        elif cadence_std >= 7.0:
            rhythm_label = "Varied Natural Rhythm"
        else:
            rhythm_label = "Uniform / Steady Cadence"

        return {
            "prose_style": ornament_label,
            "sentence_rhythm": rhythm_label,
            "modifier_density_pct": mod_pct,
            "vocabulary_richness_index": guiraud_r,
            "sentence_length_std": cadence_std
        }

    def analyze_structure(self, chapters: list[str]) -> dict:
        num_chapters = len(chapters)
        trimmed = [" ".join(c.split()[:3500]) for c in chapters]
        docs = list(self.nlp.pipe(trimmed, batch_size=8))

        pov_tense = self._detect_pov_and_tense(docs)
        top_cast, chapter_focal_leads = self._extract_characters_and_aliases(
            chapters, docs
        )

        total_words = 0
        total_sentences = 0
        total_syllables = 0
        dialogue_words = 0
        chapter_profiles = []
        cliffhanger_scores = []

        for idx, (raw_chap, doc) in enumerate(zip(chapters, docs), start=1):
            words_list = raw_chap.split()
            w_count = max(1, len(words_list))
            total_words += w_count

            quotes = re.findall(r'["“]([^"”]+)["”]', raw_chap)
            d_words = sum(len(q.split()) for q in quotes)
            dialogue_words += d_words
            diag_ratio = d_words / w_count

            sents = list(doc.sents)
            total_sentences += max(1, len(sents))

            chap_verbs = 0
            chap_propn = 0

            for tok in doc:
                if tok.is_alpha:
                    total_syllables += self._count_syllables(tok.text)
                if tok.pos_ == "VERB":
                    chap_verbs += 1
                elif tok.pos_ == "PROPN":
                    chap_propn += 1

            doc_tokens = max(1, len(doc))
            propn_density = chap_propn / doc_tokens
            verb_density = chap_verbs / doc_tokens
            is_infodump = (propn_density > 0.085 and diag_ratio < 0.18)

            tail_text = " ".join(words_list[-150:])
            tail_sent = self.vader.polarity_scores(tail_text)
            q_exclam = tail_text.count("?") + tail_text.count("!")
            cliff_score = min(
                1.0,
                (abs(tail_sent["compound"]) * 0.6) + (min(q_exclam, 4) * 0.1)
            )
            cliffhanger_scores.append(cliff_score)

            chapter_profiles.append({
                "chapter": idx,
                "dialogue_pct": round(diag_ratio * 100, 1),
                "action_density_pct": round(verb_density * 100, 1),
                "infodump_flag": is_infodump,
                "cliffhanger_score": round(cliff_score, 2)
            })

        avg_sent_len = total_words / max(1, total_sentences)
        avg_syl_per_word = total_syllables / max(1, total_words)
        fk_grade = round(
            (0.39 * avg_sent_len) + (11.8 * avg_syl_per_word) - 15.59, 1
        )
        if fk_grade <= 5.5:
            age_band = "Middle Grade (MG) / Easy Read"
        elif fk_grade <= 8.5:
            age_band = "Young Adult (YA) / Accessible"
        else:
            age_band = "Adult / Complex Prose"

        gini = self._compute_gini([c.get("mentions", 0) for c in top_cast])
        unique_focal_leads = len(set(chapter_focal_leads))
        lead_ratio = unique_focal_leads / max(1, num_chapters)

        if num_chapters >= 5 and lead_ratio >= 0.75 and gini < 0.35:
            cast_style = "Anthology / Short Story Collection"
        elif unique_focal_leads >= 3 and gini < 0.55:
            cast_style = f"Multi-POV / Ensemble ({unique_focal_leads} focal leads)"
        elif gini >= 0.58:
            cast_style = "Solo Protagonist Driven"
        else:
            cast_style = "Core Duo / Small Cast"

        # Assign narrative roles to top cast
        for idx_c, char_obj in enumerate(top_cast):
            if idx_c == 0:
                char_obj["role"] = "Protagonist / Primary Lead"
            elif idx_c == 1:
                char_obj["role"] = "Co-Lead / Primary Foil"
            elif idx_c <= 3:
                char_obj["role"] = "Major Supporting / Rival"
            else:
                char_obj["role"] = "Supporting Cast"
            char_obj["display_name"] = f"{char_obj['display_name']} — [{char_obj['role']}]"

        avg_diag_pct = round((dialogue_words / max(1, total_words)) * 100, 1)
        infodump_chapters = sum(
            1 for c in chapter_profiles if c.get("infodump_flag")
        )
        avg_cliff = round(float(np.mean(cliffhanger_scores)) * 100, 1)

        if avg_diag_pct >= 38.0 and avg_sent_len <= 14.5:
            pacing = "Fast-Paced / Dialogue-Driven"
        elif avg_diag_pct <= 22.0 or infodump_chapters >= (num_chapters * 0.25):
            pacing = "Slow-Burn / Exposition-Heavy"
        else:
            pacing = "Balanced / Steady Pacing"

        prose_fp = self._analyze_prose_fingerprint(docs, " ".join(c[:4000] for c in chapters[:20]))
        return {
            "pov_and_tense": pov_tense,
            "prose_fingerprint": prose_fp,
            "pacing_summary": pacing,
            "dialogue_ratio_pct": avg_diag_pct,
            "avg_sentence_length": round(avg_sent_len, 1),
            "flesch_kincaid_grade": fk_grade,
            "target_age_band": age_band,
            "cast_structure": cast_style,
            "top_characters": top_cast,
            "infodump_chapter_count": infodump_chapters,
            "cliffhanger_index_pct": avg_cliff,
            "chapter_pacing_curve": chapter_profiles
        }
