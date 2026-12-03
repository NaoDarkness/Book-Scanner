import re
from collections import Counter, defaultdict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sentence_transformers import SentenceTransformer


class DynamicIntelligenceEngine:
    def __init__(self, model: SentenceTransformer):
        self.model = model
        self.world_anchors = {
            "Far-Future Spacefaring / Sci-Fi": self.model.encode(
                "Starships, interstellar travel, alien worlds, orbital stations, "
                "plasma weapons, galactic empires, and advanced sci-fi technology.",
                normalize_embeddings=True
            ),
            "Near-Future Cyberpunk / High-Tech": self.model.encode(
                "Megacorporations, cybernetic implants, hackers, neon cities, "
                "surveillance drones, and virtual reality networks.",
                normalize_embeddings=True
            ),
            "Medieval / Pre-Industrial World": self.model.encode(
                "Castles, swords, horses, torches, feudal kingdoms, taverns, "
                "archers, cobblestone streets, and pre-modern society.",
                normalize_embeddings=True
            ),
            "Modern Contemporary Earth": self.model.encode(
                "Smartphones, cars, apartments, offices, highways, internet, "
                "coffee shops, and modern 21st-century daily life.",
                normalize_embeddings=True
            ),
            "Post-Apocalyptic / Ruined World": self.model.encode(
                "Collapsed civilization, mutated wastelands, scavengers, bunkers, "
                "radiation ruins, and desperate survival after disaster.",
                normalize_embeddings=True
            )
        }
        self.power_anchors = {
            "System / LitRPG / Cultivation Driven": self.model.encode(
                "Leveling up, status windows, mana stats, skill trees, qi "
                "cultivation realms, breakthroughs, and quantified power tiers.",
                normalize_embeddings=True
            ),
            "High Magic / Mythic & Supernatural": self.model.encode(
                "Gods, demons, arcane spells, enchanted relics, monsters, "
                "psionic warp powers, and pervasive supernatural forces.",
                normalize_embeddings=True
            ),
            "Low / Hidden Supernatural": self.model.encode(
                "Subtle curses, rare psychic intuition, secret magic hidden "
                "from ordinary society, and grounded realism.",
                normalize_embeddings=True
            ),
            "Mundane / Zero Supernatural": self.model.encode(
                "Purely realistic physics, ordinary human capabilities, "
                "no magic, no monsters, and no supernatural elements.",
                normalize_embeddings=True
            )
        }

    def dynamic_z_filter(self, items: list[dict], score_key: str = "score", min_keep: int = 1, max_keep: int = 8) -> list[dict]:
        """Adaptively filters items using the book's own statistical distribution."""
        if not items:
            return []
        vals = np.array([float(x.get(score_key, 0.0)) for x in items])
        mean_v = float(np.mean(vals))
        std_v = float(np.std(vals))
        # Dynamic threshold sits 0.65 standard deviations above the book's noise floor
        dyn_cutoff = max(0.24, mean_v + (0.65 * std_v))
        filtered = [x for x in items if float(x.get(score_key, 0.0)) >= dyn_cutoff]
        if len(filtered) < min_keep:
            return items[:min_keep]
        return filtered[:max_keep]

    def _classify_world_and_power(self, chapter_vecs: np.ndarray) -> dict:
        book_vec = np.mean(chapter_vecs, axis=0)
        book_vec = book_vec / max(1e-8, float(np.linalg.norm(book_vec)))

        w_scores = {k: round(float(np.dot(book_vec, v)), 3) for k, v in self.world_anchors.items()}
        p_scores = {k: round(float(np.dot(book_vec, v)), 3) for k, v in self.power_anchors.items()}

        best_world, _ = max(w_scores.items(), key=lambda pair: pair[-1])
        best_power, _ = max(p_scores.items(), key=lambda pair: pair[-1])
        return {
            "setting_architecture": best_world,
            "power_system_tier": best_power,
            "setting_scores": w_scores,
            "power_scores": p_scores
        }

    def _extract_world_lexicon_and_themes(self, chapters: list[str]) -> dict:
        """Discovers book-specific worldbuilding jargon, factions & thematic concepts."""
        vec = TfidfVectorizer(
            lowercase=True, stop_words="english", max_df=0.80, token_pattern=r"(?u)\b[a-zA-Z]{4,}\b", ngram_range=(1, 2), max_features=8000
        )
        mat = vec.fit_transform(chapters)
        scores = np.asarray(mat.sum(axis=0)).ravel()
        terms = vec.get_feature_names_out()

        # Capitalized multi-word world entities (factions, places, tech/magic terms)
        lore_counts = Counter()
        lore_rx = re.compile(r"\b([A-Z][a-z]{2,15}(?:\s+(?:of\s+)?[A-Z][a-z]{2,15}){1,2})\b")
        bad_lore = (
            "chapter ", "part ", "the ", "he ", "she ", "you ",
            "posting ", "voting ", "asks ", "says ", "replied ", "little "
        )
        for ch in chapters[:35]:
            for m in lore_rx.findall(ch):
                if not m.lower().startswith(bad_lore) and not m.lower().endswith((" closed", " voters")):
                    lore_counts[m] += 1

        world_entities = [
            {"term": term, "mentions": cnt}
            for term, cnt in lore_counts.most_common(12)
            if cnt >= 4
        ]

        # Score 12 universal narrative themes semantically via MiniLM
        theme_bank = {
            "Defying Fate & Changing Destiny": "Fighting against doomed prophecy, altering tragic timelines, saving doomed heroes.",
            "Trauma, Healing & Redemption": "Recovering from psychological scars, abuse, guilt, emotional healing, and mercy.",
            "Found Family & Fierce Loyalty": "Protecting chosen siblings, deep comradeship, sacrifice for loved ones, and trust.",
            "Survival in a Hostile World": "Outsmarting lethal threats, grimdark brutality, desperation, and staying alive.",
            "Power, Ambition & Responsibility": "Wielding godlike strength, leadership burdens, ruling empires, and moral restraint.",
            "Identity & Reincarnation": "Past-life memories, hiding true nature, self-discovery, and adapting to a new body.",
            "Mercy vs. Ruthlessness": "Choosing compassion over slaughter, tempering monsters, and moral dilemmas.",
            "Brotherhood & Family Bonds": "Reuniting estranged siblings, parental expectations, rivalry, and familial love."
        }
        book_vec = self.model.encode(" ".join(c[:1200] for c in chapters[:15]), normalize_embeddings=True)
        themes = []
        for t_name, t_desc in theme_bank.items():
            t_vec = self.model.encode(t_desc, normalize_embeddings=True)
            sim = round(float(np.dot(book_vec, t_vec)), 3)
            themes.append({"concept": t_name, "salience": sim})
        themes.sort(key=lambda x: x.get("salience", 0.0), reverse=True)
        themes = themes[:6]

        return {
            "worldbuilding_lexicon": world_entities,
            "discovered_themes": themes
        }

    def _compute_graph_character_roles(
        self, chapters: list[str], top_characters: list[dict], pov: str
    ) -> list[dict]:
        """Assigns character roles using Interaction Graph Centrality & Chapter Span."""
        if not top_characters:
            return []

        num_chaps = max(1, len(chapters))
        names = [c.get("name", "") for c in top_characters]
        chapter_presence = defaultdict(list)
        cooccurrence = Counter()
        dialogue_presence = Counter()

        for ch_idx, ch in enumerate(chapters, start=1):
            present_here = []
            for n in names:
                if re.search(rf"\b{re.escape(n)}\b", ch):
                    chapter_presence[n].append(ch_idx)
                    present_here.append(n)
                    # Check if character actively speaks or acts near quotes
                    if re.search(rf'["“][^"”]+["”]\s*{re.escape(n)}|{re.escape(n)}\s*(?:said|asked|replied|snorted|grinned|warned)', ch):
                        dialogue_presence[n] += 1

            for i in range(len(present_here)):
                for j in range(i + 1, len(present_here)):
                    pair = tuple(sorted((present_here[i], present_here[j])))
                    cooccurrence[pair] += 1

        # Compute network degree centrality per character
        centrality = Counter()
        for (a, b), weight in cooccurrence.items():
            centrality[a] += weight
            centrality[b] += weight

        lead_name = next(iter(names), "")
        non_leads = [n for n in names if n != lead_name]
        best_foil = max(non_leads, key=lambda x: centrality.get(x, 0)) if non_leads else ""
        enriched_cast = []

        for idx, c_obj in enumerate(top_characters):
            n = c_obj.get("name", "")
            ch_list = chapter_presence.get(n, [])
            span_pct = round((len(ch_list) / num_chaps) * 100, 1)
            first_ch = next(iter(ch_list), 1)
            last_ch = ch_list[-1] if ch_list else num_ch
            diag_hits = dialogue_presence.get(n, 0)
            cent_score = centrality.get(n, 0)

            # Edge weight with primary lead
            lead_edge = cooccurrence.get(tuple(sorted((lead_name, n))), 0) if n != lead_name else cent_score

            if idx == 0:
                role = "Protagonist / Primary Lead"
            elif diag_hits <= 1 and c_obj.get("mentions", 0) >= 15:
                role = "Mythic / Mentioned-Only Figure"
            elif span_pct < 32.0 and len(ch_list) >= 2:
                role = f"Arc Character (Ch {first_ch}–{last_ch})"
            elif n == best_foil and lead_edge >= max(3, num_chaps * 0.25):
                role = "Deuteragonist / Primary Foil"
            elif span_pct >= 40.0:
                role = "Major Recurring Cast"
            else:
                role = "Supporting Cast"

            base_disp = c_obj.get("display_name", n).split(" — [").pop(0)
            enriched_cast.append({
                "name": n,
                "display_name": f"{base_disp} — [{role}]",
                "role": role,
                "aliases": c_obj.get("aliases", []),
                "mentions": c_obj.get("mentions", 0),
                "chapter_presence_pct": span_pct,
                "active_span": f"Ch {first_ch}–{last_ch}",
                "graph_centrality": cent_score
            })

        return enriched_cast

    def _detect_plot_turning_points(
        self, chapters: list[str], chapter_vecs: np.ndarray, pacing_curve: list[dict]
    ) -> list[dict]:
        """Finds major narrative turning points via semantic velocity & tension spikes."""
        num_chaps = len(chapters)
        if num_chaps < 4:
            return []

        shifts = []
        for i in range(1, num_chaps):
            vel = 1.0 - float(np.dot(chapter_vecs[i], chapter_vecs[i - 1]))
            cliff = pacing_curve[i].get("cliffhanger_score", 0.0) if i < len(pacing_curve) else 0.0
            impact = (0.65 * vel) + (0.35 * cliff)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chapters[i][:2000]) if 45 <= len(s.strip()) <= 200]
            hook = sents.pop(0) if sents else "Major narrative shift detected."
            shifts.append({
                "chapter": i + 1,
                "impact_score": round(impact, 3),
                "semantic_shift": round(vel, 3),
                "hook_snippet": hook
            })

        # Pick the highest-impact turning point in each quarter (Act 1, 2A, 2B, 3)
        q_size = max(1, len(shifts) // 4)
        quarters = [
            shifts[0:q_size],
            shifts[q_size:q_size * 2],
            shifts[q_size * 2:q_size * 3],
            shifts[q_size * 3:]
        ]
        labels = ["Act 1: Inciting Shift", "Act 2A: Rising Escalation", "Act 2B: Midpoint Twist", "Act 3: Climax Surge"]
        top_beats = []
        for idx, q_slice in enumerate(quarters):
            if q_slice:
                best = max(q_slice, key=lambda x: x.get("impact_score", 0.0))
                best["beat_label"] = labels[idx]
                top_beats.append(best)
        return top_beats


    def _extract_character_actions(
        self, chapters: list[str], top_characters: list[dict]
    ) -> list[str]:
        """Extracts concrete Subject -> Action -> Target plot events between cast members."""
        names = [c.get("name", "") for c in top_characters[:7] if c.get("name")]
        if len(names) < 2:
            return []
        action_verbs = (
            "rescued", "saved", "attacked", "fought", "betrayed", "healed",
            "captured", "defeated", "trained", "protected", "confronted",
            "comforted", "warned", "helped", "teased", "clubbed", "hugged"
        )
        v_pat = "|".join(action_verbs)
        n_pat = "|".join(re.escape(n) for n in names)
        triple_rx = re.compile(
            rf"\b({n_pat})\b[^.!?]{{0,35}}\b({v_pat})\b[^.!?]{{0,35}}\b({n_pat})\b",
            re.IGNORECASE
        )
        events = []
        seen = set()
        for idx, ch in enumerate(chapters, start=1):
            for m in triple_rx.finditer(ch[:15000]):
                subj, verb, obj = m.group(1), m.group(2).lower(), m.group(3)
                if subj.lower() != obj.lower():
                    sig = f"{subj.title()} {verb} {obj.title()}"
                    if sig not in seen:
                        seen.add(sig)
                        events.append(f"Ch {idx}: {sig}")
                        if len(events) >= 12:
                            return events
        return events

    def _detect_localized_subarcs(
        self, chapters: list[str], chapter_vecs: np.ndarray
    ) -> list[str]:
        """Finds intense 2-4 chapter story arcs that get diluted in whole-book averages."""
        if len(chapters) < 6:
            return []
        arc_anchors = {
            "Tournament / Arena Trial Arc": "Gladiator arena duel, tournament bracket, combat trial, champion match.",
            "Rescue / Extraction Mission": "Infiltrating enemy territory to rescue captured allies, prison break, extraction.",
            "Siege / Full-Scale War Arc": "Armies clashing, orbital bombardment, defending fortress walls, battle campaign.",
            "Training & Power Awakening Arc": "Intense combat training, mastering new abilities, forging weapons, breakthrough."
        }
        a_vecs = {k: self.model.encode(v, normalize_embeddings=True) for k, v in arc_anchors.items()}
        found_arcs = []
        win = 3
        for a_name, a_vec in a_vecs.items():
            best_score = 0.0
            best_span = ""
            for start_i in range(0, len(chapter_vecs) - win + 1):
                sub_v = np.mean(chapter_vecs[start_i:start_i + win], axis=0)
                sub_v = sub_v / max(1e-8, float(np.linalg.norm(sub_v)))
                sim = float(np.dot(sub_v, a_vec))
                if sim > best_score:
                    best_score = sim
                    best_span = f"Ch {start_i + 1}-{start_i + win}"
            if best_score >= 0.34:
                found_arcs.append(f"{a_name} ({best_span}, peak {round(best_score, 3)})")
        return found_arcs


    def _build_arc_by_arc_dossier(
        self, chapters: list[str], top_characters: list[dict], actions: list[str], pacing_curve: list[dict]
    ) -> list[dict]:
        """Builds a 4-Arc narrative dossier: Active Cast, Key Actions, and Emotional Outcome per arc."""
        n_ch = len(chapters)
        if n_ch < 4:
            return []
        names = [c.get("name", "") for c in top_characters[:8] if c.get("name")]
        q = max(1, n_ch // 4)
        bounds = [
            (1, q),
            (q + 1, q * 2),
            (q * 2 + 1, q * 3),
            (q * 3 + 1, n_ch)
        ]
        arc_names = ["Arc 1 (Setup & Rescue)", "Arc 2 (Expansion & Bonds)", "Arc 3 (Trials & Escalation)", "Arc 4 (Convergence & Climax)"]
        dossier = []
        for idx, (start_c, end_c) in enumerate(bounds):
            slice_chaps = chapters[start_c - 1:end_c]
            if not slice_chaps:
                continue
            combined = "\n".join(c[:10000] for c in slice_chaps)
            # Active cast in this arc
            cast_counts = {
                nm: len(re.findall(rf"\b{re.escape(nm)}\b", combined))
                for nm in names
            }
            active = [nm for nm, cnt in sorted(cast_counts.items(), key=lambda x: x[-1], reverse=True) if cnt >= 3][:4]

            # Actions occurring in this chapter range
            arc_acts = []
            for ev in actions:
                m = re.match(r"Ch\s+(\d+):\s*(.+)", ev)
                if m and start_c <= int(m.group(1)) <= end_c:
                    arc_acts.append(m.group(2))

            # Emotional trajectory across arc
            sent_vals = [
                pacing_curve[c_i].get("sentiment", 0.0)
                for c_i in range(start_c - 1, min(end_c, len(pacing_curve)))
            ]
            avg_s = round(sum(sent_vals) / max(1, len(sent_vals)), 2) if sent_vals else 0.0
            outcome = (
                "Positive / Hopeful Consolidation" if avg_s >= 0.12
                else ("High Tension / Grim Struggle" if avg_s <= -0.10 else "Mixed / Shifting Stakes")
            )
            dossier.append({
                "arc_title": f"{arc_names[idx]} [Ch {start_c}-{end_c}]",
                "active_cast": active,
                "key_actions": arc_acts[:4] or ["Character development & world exploration"],
                "arc_outcome": f"{outcome} (Net sentiment: {avg_s})"
            })
        return dossier

    def analyze_dynamic(
        self, chapters: list[str], chapter_vecs: np.ndarray, report: dict
    ) -> dict:
        world_info = self._classify_world_and_power(chapter_vecs)
        lex_themes = self._extract_world_lexicon_and_themes(chapters)
        st = report.get("structural_analysis", {})
        pov = st.get("pov_and_tense", {}).get("pov", "")
        graph_cast = self._compute_graph_character_roles(
            chapters, st.get("top_characters", []), pov
        )
        if graph_cast:
            st["top_characters"] = graph_cast

        beats = self._detect_plot_turning_points(
            chapters, chapter_vecs, st.get("chapter_pacing_curve", [])
        )
        actions = self._extract_character_actions(chapters, st.get("top_characters", []))
        sub_arcs = self._detect_localized_subarcs(chapters, chapter_vecs)
        return {
            **world_info,
            **lex_themes,
            "plot_turning_points": beats,
            "character_action_events": actions,
            "localized_story_arcs": sub_arcs
        }
