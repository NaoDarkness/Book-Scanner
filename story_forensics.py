import re
from collections import Counter


def run_deep_story_forensics(chapters: list[str], report: dict) -> dict:
    """Extracts all 17 deep story-level narrative & character characterization forensics."""
    st = report.get("structural_analysis", {})
    dyn = report.get("dynamic_intelligence", {})
    uni = report.get("unicorn_diagnostics", {})
    top_chars = st.get("top_characters", [])
    beats = dyn.get("plot_turning_points", [])

    # 1. Book-Wide Story Mechanics (#9-#17)
    power_cost = _analyze_power_cost(chapters)
    conflict_style = _analyze_conflict_resolution(chapters)
    tone_whiplash = _analyze_tone_whiplash(st.get("chapter_pacing_curve", []))
    world_rules = _extract_metaphysical_rules(chapters)
    cultural_clash = _analyze_cultural_clash(chapters)
    catalyst_beats = _classify_turning_point_catalysts(beats)
    sensory_palette = _extract_sensory_palette(chapters)
    location_journey = _extract_location_journey(chapters)
    faction_matrix = _analyze_factions(chapters)

    # 2. Per-Character Deep Characterization Dossiers (#1-#8, #14)
    char_dossiers = _build_character_dossiers(chapters, top_chars, uni.get("relationship_arcs", []))

    return {
        "power_cost_profile": power_cost,
        "conflict_resolution_style": conflict_style,
        "tone_whiplash_profile": tone_whiplash,
        "metaphysical_world_rules": world_rules,
        "cultural_institutional_clash": cultural_clash,
        "turning_point_catalysts": catalyst_beats,
        "visceral_sensory_palette": sensory_palette,
        "location_journey_map": location_journey,
        "faction_alignment_matrix": faction_matrix,
        "character_dossiers": char_dossiers,
    }


def _analyze_power_cost(chapters: list[str]) -> dict:
    cost_rx = re.compile(
        r"\b(?:nosebleed|bleed\w*|exhaust\w*|nausea|strain\w*|numb\w*|collaps\w*|recoil|price|toll|headache|drain\w*|agony)\b",
        re.I,
    )
    power_rx = re.compile(
        r"\b(?:power|psyker|warp|webway|magic|spell|channel\w*|shield\w*|aura|soul|mana|qi|energy|ability)\b",
        re.I,
    )
    cost_hits = 0
    samples = []
    for idx, ch in enumerate(chapters, start=1):
        for sent in re.split(r"(?<=[.!?])\s+", ch[:16000]):
            if power_rx.search(sent) and cost_rx.search(sent):
                cost_hits += 1
                if len(samples) < 4 and 35 <= len(sent) <= 220:
                    samples.append(f"[Ch {idx}] {sent.strip()}")
    label = (
        "High Physical & Psychological Toll" if cost_hits >= 12
        else ("Moderate Strain / Consequences" if cost_hits >= 4 else "Low / Effortless Power Scaling")
    )
    return {"classification": label, "toll_instances": cost_hits, "evidence": samples}


def _analyze_conflict_resolution(chapters: list[str]) -> dict:
    modes = {
        "De-Escalation, Mercy & Emotional Honesty": re.compile(
            r"\b(?:calm\w*|explain\w*|forgiv\w*|tea|lollipop|pat\w*|hug\w*|honest\w*|talk\w*\s+down|lower\w*\s+(?:weapon|gun|blade)|mercy|spare\w*)\b",
            re.I,
        ),
        "Tactical Retreat, Stealth & Subterfuge": re.compile(
            r"\b(?:webway|retreat\w*|stealth|shadow\w*|slip\w*\s+away|escap\w*|illusion|distract\w*|sneak\w*|hide|hiding)\b",
            re.I,
        ),
        "Overwhelming Combat & Lethal Force": re.compile(
            r"\b(?:slaughter\w*|decapitat\w*|crush\w*|obliterat\w*|execute\w*|impale\w*|rip\w*\s+apart|smash\w*|blast\w*)\b",
            re.I,
        ),
        "Negotiation, Trade & Alliance Building": re.compile(
            r"\b(?:deal|truce|bargain|offer\w*|alliance|cooperat\w*|blueprint|fleet|treaty|agree\w*)\b",
            re.I,
        ),
    }
    counts = Counter()
    for ch in chapters:
        txt = ch[:16000]
        for label, rx in modes.items():
            counts[label] += len(rx.findall(txt))
    ranked = [{"style": k, "signals": v} for k, v in counts.most_common()]
    primary = next(iter(ranked), {}).get("style", "Balanced Resolution")
    return {"primary_style": primary, "breakdown": ranked}


def _analyze_tone_whiplash(curve: list[dict]) -> dict:
    if len(curve) < 4:
        return {"rating": "Steady Tone", "swing_index": 0.0}
    jumps = []
    for i in range(1, len(curve)):
        d_diff = abs(curve[i].get("dialogue_pct", 0.0) - curve[i - 1].get("dialogue_pct", 0.0))
        c_diff = abs(curve[i].get("cliffhanger_score", 0.0) - curve[i - 1].get("cliffhanger_score", 0.0))
        jumps.append((d_diff / 100.0) + c_diff)
    avg_swing = round(sum(jumps) / max(1, len(jumps)), 3)
    rating = (
        "High Tone Whiplash (Visceral Dread <-> Domestic Comedy)" if avg_swing >= 0.45
        else ("Dynamic Tonal Shifts" if avg_swing >= 0.30 else "Consistent Atmospheric Tone")
    )
    return {"rating": rating, "swing_index": avg_swing}


def _extract_metaphysical_rules(chapters: list[str]) -> list[str]:
    rule_rx = re.compile(
        r"\b(?:means\s+you\s+fall\s+to|price\s+of|rules?\s+of\s+the|bound\s+by|forbidden\s+to|excess\s+of|feeds?\s+the\s+chaos|warp\s+responds)\b",
        re.I,
    )
    rules = []
    seen = set()
    for idx, ch in enumerate(chapters, start=1):
        for sent in re.split(r"(?<=[.!?])\s+", ch[:16000]):
            if rule_rx.search(sent) and 35 <= len(sent) <= 210:
                clean = sent.strip()
                sig = clean[:45].lower()
                if sig not in seen:
                    seen.add(sig)
                    rules.append(f"[Ch {idx}] {clean}")
                    if len(rules) >= 8:
                        return rules
    return rules


def _analyze_cultural_clash(chapters: list[str]) -> dict:
    empathy_rx = re.compile(r"\b(?:empathy|trauma|heal\w*|gentle|care|safe|comfort|choice|free\w*|kindness|forgiv\w*)\b", re.I)
    dogma_rx = re.compile(r"\b(?:slave\w*|gladiator\w*|legion\w*|purge\w*|heresy|aristocra\w*|bloodline|obedience|execution|pit)\b", re.I)
    emp_hits = sum(len(empathy_rx.findall(c[:15000])) for c in chapters)
    dog_hits = sum(len(dogma_rx.findall(c[:15000])) for c in chapters)
    has_clash = emp_hits >= 15 and dog_hits >= 15
    return {
        "detected": has_clash,
        "summary": (
            f"High Ideological Friction: Empathetic/Trauma-Informed Care ({emp_hits}x) vs. Brutal/Dogmatic Institutions ({dog_hits}x)"
            if has_clash else "Low / Internalized Worldview"
        ),
    }


def _classify_turning_point_catalysts(beats: list[dict]) -> list[dict]:
    choice_rx = re.compile(r"\b(?:chose|chosen|decid\w*|refus\w*|step\w*\s+forward|gotten\s+access|agree\w*|plan\w*)\b", re.I)
    enriched = []
    for b in beats:
        snip = b.get("hook_snippet", "")
        cat = "Proactive Character Choice" if choice_rx.search(snip) else "External Crisis / Environmental Shift"
        enriched.append({**b, "catalyst_type": cat})
    return enriched


def _extract_sensory_palette(chapters: list[str]) -> dict:
    threat_rx = re.compile(r"\b(?:blood|cold|freezing|iron|ozone|darkness|stink|rot|ash|rust|scream\w*|shadows?)\b", re.I)
    comfort_rx = re.compile(r"\b(?:warm\w*|tea|sweet|lollipop\w*|feathers?|sunlight|soft|cozy|blanket|smile\w*|headpat\w*)\b", re.I)
    t_counts = Counter()
    c_counts = Counter()
    for ch in chapters:
        txt = ch[:15000].lower()
        t_counts.update(threat_rx.findall(txt))
        c_counts.update(comfort_rx.findall(txt))
    return {
        "crisis_atmosphere": [f"{k} ({v}x)" for k, v in t_counts.most_common(6)],
        "sanctuary_atmosphere": [f"{k} ({v}x)" for k, v in c_counts.most_common(6)],
    }


def _extract_location_journey(chapters: list[str]) -> list[dict]:
    loc_rx = re.compile(
        r"\b(?:Charadon|Nuceria|Caliban|Baal|Olympia|Prospero(?:\s+II)?|Medusa|Terra|Nostramo|Colchis|Macragge|Fenris|Webway|Daxxos|Ultima\s+Segmentum)\b"
    )
    journey = []
    last_loc = ""
    for idx, ch in enumerate(chapters, start=1):
        hits = Counter(loc_rx.findall(ch[:14000]))
        if hits:
            dom_loc, cnt = hits.most_common(1).pop(0)
            if cnt >= 2 and dom_loc != last_loc:
                journey.append({"chapter": idx, "location": dom_loc, "mentions": cnt})
                last_loc = dom_loc
    return journey[:18]


def _analyze_factions(chapters: list[str]) -> list[dict]:
    factions = [
        "Imperium", "Chaos Gods", "Death Guard", "Blood Angels", "Lamenters",
        "Mechanicus", "Eldar", "Necrons", "Amazons", "Dark Angels", "Ultramarines"
    ]
    ally_rx = re.compile(r"\b(?:ally|allies|help\w*|friend\w*|protect\w*|save\w*|trust\w*|blueprints?|fleet)\b", re.I)
    hostile_rx = re.compile(r"\b(?:enemy|enemies|attack\w*|kill\w*|corrupt\w*|daemon\w*|threat\w*|war|slaughter\w*)\b", re.I)
    results = []
    for fac in factions:
        a_score, h_score, total = 0, 0, 0
        for ch in chapters:
            for sent in re.split(r"(?<=[.!?])\s+", ch[:15000]):
                if re.search(rf"\b{re.escape(fac)}\b", sent):
                    total += 1
                    if ally_rx.search(sent):
                        a_score += 1
                    if hostile_rx.search(sent):
                        h_score += 1
        if total >= 3:
            stance = (
                "Allied / Cooperative" if a_score > h_score * 1.3
                else ("Hostile / Existential Threat" if h_score > a_score * 1.3 else "Complex / Contested Faction")
            )
            results.append({"faction": fac, "mentions": total, "standing": stance})
    results.sort(key=lambda x: x.get("mentions", 0), reverse=True)
    return results



def _build_character_dossiers(
    chapters: list[str], top_chars: list[dict], rel_arcs: list[dict]
) -> list[dict]:
    """Builds rich, chapter-cited character profiles for every major & recurring cast member."""
    dossiers = []
    all_names = [c.get("name", "") for c in top_chars if c.get("name")]

    wound_rx = re.compile(
        r"\b(?:trauma|scar\w*|abus\w*|starv\w*|anxiet\w*|suppress\w*|nightmare\w*|afraid|fear\w*|tortur\w*|alone|darkness|pain|bleed\w*|hit|beat)\b",
        re.I,
    )
    coping_rx = re.compile(
        r"\b(?:mask\w*|pretend\w*|suppress\w*|theatrical|flinch\w*|grip\w*|force\w*\s+a\s+smile|smirk\w*|hide|hiding|quietly|distract\w*|claws)\b",
        re.I,
    )
    power_rx = re.compile(
        r"\b(?:webway|psyker|wings?|feathers?|visions?|nails|claws?|warp|aura|foresight|shark\s+god|witch|geneseed|armor|gauntlets?|sword|spear|telepath\w*)\b",
        re.I,
    )
    moral_rx = re.compile(
        r"\b(?:refus\w*\s+to|would\s+never|won't\s+leave|cannot\s+abandon|protect\w*|forgiv\w*|not\s+like\s+them|draw\s+the\s+line|worth\s+saving)\b",
        re.I,
    )
    secret_rx = re.compile(
        r"\b(?:past\s+life|future|secret\w*|cannot\s+tell|doesn't\s+know|unaware|canon|identity|disguis\w*|shard\s+of)\b",
        re.I,
    )
    masking_nar_rx = re.compile(
        r"\b(?:coos?|petting|headpat\w*|blush\w*|relax\w*|warm\w*|smile\w*|soften\w*|lower\w*\s+her\s+weapon)\b",
        re.I,
    )

    merged_aliases = {al for c in top_chars for al in c.get("aliases", [])}
    for c_obj in top_chars[:16]:
        name = c_obj.get("name", "")
        if not name or name in merged_aliases:
            continue
        aliases = list(c_obj.get("aliases", []))
        name_rx = re.compile(rf"\b{re.escape(name)}\b")

        origin_quotes = []
        wound_quotes = []
        power_terms = Counter()
        power_quotes = []
        moral_quotes = []
        secret_quotes = []
        masking_quotes = []
        epithets = set(aliases)
        dialogue_lens = []
        exclam_cnt = 0
        quest_cnt = 0
        formal_cnt = 0
        chapter_evidence_log = []

        for ch_idx, ch in enumerate(chapters, start=1):
            # Capture appositive epithets ("Ariel, the Shark God Witch")
            for m_ep in re.finditer(
                rf"\b{re.escape(name)}(?:\s+(?:von|van|de)\s+[A-Z][a-z]+)?,\s+the\s+([A-Z][A-Za-z\s'-]{{3,32}}?)(?=[,.!?\"”])",
                ch,
            ):
                ep_cand = m_ep.group(1).strip()
                if re.search(r"\b(?:Queen|King|Witch|Angel|Emperor|Urizen|Aurelian|Haunter|Knight|Lord|Lady|Master|Prince|Princess|God|Goddess|Hunter|Phoenix|Wolf|Titan|Beast|Warrior|General)\b", ep_cand):
                    epithets.add(f"the {ep_cand}")

            sents = re.split(r"(?<=[.!?])\s+", ch[:18000])
            for sent in sents:
                s_clean = sent.strip()
                if len(s_clean) < 28 or len(s_clean) > 260:
                    continue
                if "Voting closed" in s_clean or "★" in s_clean:
                    continue

                is_lead = (name == next(iter(all_names), ""))
                mentioned = bool(name_rx.search(s_clean)) or (
                    is_lead and bool(re.search(r"\b(?:you|your)\b", s_clean, re.I))
                )
                if not mentioned:
                    continue

                # Origin / Backstory evidence (early appearances or explicit background cues)
                if len(origin_quotes) < 3 and (
                    ch_idx <= 12 or re.search(r"\b(?:born|planet|past|rescued|found|past\s+life|given\s+name)\b", s_clean, re.I)
                ):
                    origin_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Psychological Wounds & Coping Tells
                if (wound_rx.search(s_clean) or coping_rx.search(s_clean)) and len(wound_quotes) < 4:
                    wound_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Signature Powers & Physical Traits
                p_found = [w.lower() for w in power_rx.findall(s_clean)]
                if p_found:
                    power_terms.update(p_found)
                    if len(power_quotes) < 3:
                        power_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Moral Boundaries & Agency
                if moral_rx.search(s_clean) and len(moral_quotes) < 3:
                    moral_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Knowledge Asymmetry / Secrets
                if secret_rx.search(s_clean) and len(secret_quotes) < 3:
                    secret_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Subtextual Speech vs. Body Language Masking
                q_m = re.search(r'["“]([^"”]{6,140})["”]', s_clean)
                if q_m:
                    q_txt = q_m.group(1)
                    dialogue_lens.append(len(q_txt.split()))
                    exclam_cnt += q_txt.count("!")
                    quest_cnt += q_txt.count("?")
                    if re.search(r"\b(?:discourteous|sunder|insolent|pathetic|fool|dare|whom|shall)\b", q_txt, re.I):
                        formal_cnt += 1
                    if masking_nar_rx.search(s_clean) and re.search(
                        r"\b(?:hate|kill|sunder|annoying|idiot|dare|shut\s+up|hmph)\b", q_txt, re.I
                    ):
                        if len(masking_quotes) < 3:
                            masking_quotes.append(f"[Ch {ch_idx}] {s_clean}")

                # Chronological Chapter Evidence Log (1 standout quote per active chapter up to 10)
                if len(chapter_evidence_log) < 10 and not any(
                    e.startswith(f"[Ch {ch_idx}]") for e in chapter_evidence_log
                ):
                    if wound_rx.search(s_clean) or power_rx.search(s_clean) or moral_rx.search(s_clean):
                        chapter_evidence_log.append(f"[Ch {ch_idx}] {s_clean}")

        # Classify Dialogue Voice Fingerprint
        avg_d_len = round(sum(dialogue_lens) / max(1, len(dialogue_lens)), 1) if dialogue_lens else 0.0
        if formal_cnt >= 2 or avg_d_len >= 14.0:
            voice_style = "Grandiose / Theatrical & Formal"
        elif quest_cnt > exclam_cnt and avg_d_len > 0:
            voice_style = "Analytical / Blunt & Inquisitive"
        elif exclam_cnt >= 3:
            voice_style = "Expressive / Fiery & Direct"
        else:
            voice_style = "Measured / Grounded & Pragmatic"

        # Directional Relationship Summary for this Character
        rel_summary = []
        for r in rel_arcs:
            ca, cb = r.get("char_a", ""), r.get("char_b", "")
            if name in (ca, cb) and ca not in merged_aliases and cb not in merged_aliases:
                other = cb if ca == name else ca
                mods = ", ".join(r.get("context_modifiers", []))
                rel_summary.append({
                    "other": other,
                    "dynamic": r.get("arc_type", ""),
                    "modifiers": mods,
                    "interactions": r.get("interactions", 0),
                    "sentiment_shift": f"{r.get('act1_sentiment', 0.0)} -> {r.get('act3_sentiment', 0.0)}",
                })
        rel_summary.sort(key=lambda x: x.get("interactions", 0), reverse=True)

        dossiers.append({
            "name": name,
            "role": c_obj.get("role", ""),
            "aliases_and_epithets": sorted(epithets),
            "active_span": c_obj.get("active_span", ""),
            "chapter_presence_pct": c_obj.get("chapter_presence_pct", 0),
            "graph_centrality": c_obj.get("graph_centrality", 0),
            "mentions": c_obj.get("mentions", 0),
            "voice_fingerprint": f"{voice_style} (Avg quote: {avg_d_len} words)",
            "signature_powers_and_traits": [f"{k} ({v}x)" for k, v in power_terms.most_common(6)],
            "origin_and_history_evidence": origin_quotes,
            "psychological_wounds_and_coping": wound_quotes,
            "power_and_ability_evidence": power_quotes,
            "moral_boundaries_and_code": moral_quotes,
            "knowledge_asymmetry_and_secrets": secret_quotes,
            "subtextual_masking_moments": masking_quotes,
            "relationships": rel_summary,
            "chronological_chapter_evidence": chapter_evidence_log,
        })


    # Enrich every character dossier with 3-sentence scene windows across all 4 Acts,
    # roles/occupations/desires, and pairwise comparative interaction scenes
    n_ch = max(1, len(chapters))
    q_size = max(1, n_ch // 4)
    role_desire_rx = re.compile(
        r"\b(?:captain|command\w*|fleet|blueprint\w*|forge\w*|ruler|leader|want\s+to|wish\s+to|hope\s+to|plan\s+to|goal|hobby|tea|farm\w*|build\w*|design\w*)\b",
        re.I,
    )
    fear_threat_rx = re.compile(
        r"\b(?:terra|emperor|chaos\s+gods?|afraid|fear\w*|worr\w*|cautious|careful|suppress\w*|excess|danger\w*|threat\w*)\b",
        re.I,
    )

    for d_item in dossiers:
        c_name = d_item.get("name", "")
        if not c_name:
            continue
        is_lead = (c_name == next(iter(all_names), ""))
        c_rx = re.compile(rf"\b{re.escape(c_name)}\b")
        top_partners = [r.get("other", "") for r in d_item.get("relationships", [])[:5] if r.get("other")]

        act_windows = [[], [], [], []]
        roles_desires = []
        pairwise_scenes = {p_n: [] for p_n in top_partners}

        for ch_i, ch_txt in enumerate(chapters, start=1):
            act_i = min(3, (ch_i - 1) // q_size)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ch_txt[:18000]) if len(s.strip()) >= 20]
            for s_idx, s_cur in enumerate(sents):
                if "Voting closed" in s_cur or "★" in s_cur:
                    continue
                hit = bool(c_rx.search(s_cur)) or (
                    is_lead and bool(re.search(r"\b(?:you|your)\b", s_cur, re.I))
                )
                if not hit:
                    continue

                # Build 3-sentence context window (prev + current + next)
                w_start = max(0, s_idx - 1)
                w_end = min(len(sents), s_idx + 2)
                win_txt = " ".join(sents[w_start:w_end])
                if len(win_txt) > 420:
                    win_txt = win_txt[:417] + "..."
                labeled_win = f"[Ch {ch_i}] {win_txt}"

                # Collect balanced 3-sentence windows across all 4 Acts (up to 3 per Act = 12 full-arc scenes)
                if len(act_windows[act_i]) < 3 and not any(
                    x.startswith(f"[Ch {ch_i}]") for x in act_windows[act_i]
                ):
                    if wound_rx.search(s_cur) or power_rx.search(s_cur) or role_desire_rx.search(s_cur) or fear_threat_rx.search(s_cur):
                        act_windows[act_i].append(labeled_win)

                # Collect Occupations, Leadership Roles, Hobbies & Desires across the whole book
                if role_desire_rx.search(s_cur) and len(roles_desires) < 8:
                    if not any(x.startswith(f"[Ch {ch_i}]") for x in roles_desires):
                        roles_desires.append(labeled_win)

                # Collect Pairwise Comparative Interaction Scenes (e.g. Kas with Atlas vs Kas with Atlanta)
                for p_other in top_partners:
                    if len(pairwise_scenes[p_other]) < 3 and re.search(rf"\b{re.escape(p_other)}\b", win_txt):
                        if not any(x.startswith(f"[Ch {ch_i}]") for x in pairwise_scenes[p_other]):
                            pairwise_scenes[p_other].append(labeled_win)

        d_item["full_arc_scene_windows"] = [w for act_l in act_windows for w in act_l]
        d_item["roles_occupations_and_desires"] = roles_desires
        d_item["pairwise_interaction_scenes"] = {k: v for k, v in pairwise_scenes.items() if v}


    # Deep 3-sentence 4-Act window extraction for ALL 7 character categories (no early cutoffs!)
    cat_patterns = {
        "origin_and_history_evidence": re.compile(
            r"\b(?:born|past\s+life|homeworld|family|sister\w*|father|empire|rescued|captured|prison|slave\w*|forest|gutter\w*|past|origin|childhood)\b",
            re.I,
        ),
        "psychological_wounds_and_coping": re.compile(
            r"\b(?:trauma|scar\w*|tear\w*|cry\w*|bawling|nightmare\w*|panic|anxiet\w*|fear\w*|afraid|trembl\w*|shiver\w*|numb|suppress\w*|mask\w*|flinch\w*|alone|isolated|pain|hurt)\b",
            re.I,
        ),
        "power_and_ability_evidence": re.compile(
            r"\b(?:psyker|warp|webway|lightning|telepath\w*|vision\w*|foresight|armor|sword|gauntlet\w*|shadow\w*|wings?|shield\w*|banish\w*|spit|acid\w*|power\w*|strength)\b",
            re.I,
        ),
        "moral_boundaries_and_code": re.compile(
            r"\b(?:protect\w*|save\w*|saving|spare\w*|forgiv\w*|mercy|refus\w*|never|won't\s+leave|principle\w*|value\w*|honest\w*|shield\w*\s+her|defend\w*)\b",
            re.I,
        ),
        "knowledge_asymmetry_and_secrets": re.compile(
            r"\b(?:canon|past\s+life|future|timeline|secret\w*|unaware|doesn't\s+know|didn't\s+know|conceal\w*|hide|hiding|wiki|lore|prophec\w*)\b",
            re.I,
        ),
    }

    for d_item in dossiers:
        c_name = d_item.get("name", "")
        if not c_name:
            continue
        is_lead = (c_name == next(iter(all_names), ""))
        c_rx = re.compile(rf"\b{re.escape(c_name)}\b")
        act_buckets = {k: [[], [], [], []] for k in cat_patterns}
        mask_buckets = [[], [], [], []]

        for ch_i, ch_txt in enumerate(chapters, start=1):
            act_i = min(3, (ch_i - 1) // q_size)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ch_txt[:20000]) if len(s.strip()) >= 20]
            for s_idx, s_cur in enumerate(sents):
                if "Voting closed" in s_cur or "Posting Closed" in s_cur or "★" in s_cur:
                    continue
                hit = bool(c_rx.search(s_cur)) or (
                    is_lead and bool(re.search(r"\b(?:you|your)\b", s_cur, re.I))
                )
                if not hit:
                    continue

                w_start = max(0, s_idx - 1)
                w_end = min(len(sents), s_idx + 2)
                win_txt = " ".join(sents[w_start:w_end])
                if len(win_txt) > 450:
                    win_txt = win_txt[:447] + "..."
                labeled = f"[Ch {ch_i}] {win_txt}"

                for k, rx in cat_patterns.items():
                    if len(act_buckets[k][act_i]) in range(4) and rx.search(win_txt):
                        if not any(x.startswith(f"[Ch {ch_i}]") for x in act_buckets[k][act_i]):
                            act_buckets[k][act_i].append(labeled)

                # Subtextual masking across 3-sentence window (harsh/teasing quote + protective/soft action)
                if len(mask_buckets[act_i]) in range(4) and '"' in win_txt:
                    if re.search(r"\b(?:bitch|idiot\w*|fool|kill|cut|shut\s+up|hmph|snort\w*|glare\w*|mock\w*|bicker\w*)\b", win_txt, re.I) and re.search(
                        r"\b(?:smile\w*|soft\w*|protect\w*|shield\w*|snuggl\w*|cuddle\w*|pat\w*|warm\w*|care\w*|gentle|thumb\s+up)\b", win_txt, re.I
                    ):
                        if not any(x.startswith(f"[Ch {ch_i}]") for x in mask_buckets[act_i]):
                            mask_buckets[act_i].append(labeled)

        for k, buckets in act_buckets.items():
            merged = [item for sub in buckets for item in sub]
            if merged:
                d_item[k] = merged
        merged_mask = [item for sub in mask_buckets for item in sub]
        if merged_mask:
            d_item["subtextual_masking_moments"] = merged_mask

    return dossiers
