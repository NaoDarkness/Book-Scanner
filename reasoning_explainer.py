from scene_pov_tracker import segment_chapter_povs
import re


def generate_reasoning_report(
    chapters: list[str], report: dict
) -> str:
    """Builds a comprehensive Who / What / When / Where / Why audit report."""
    lines = []
    lines.append("=" * 68)
    lines.append("BOOK INTELLIGENCE ENGINE - IN-DEPTH LOGIC & REASONING AUDIT")
    lines.append("=" * 68)

    # 1. WHERE & ORIGIN (IP, Universe, World Setting, Power & Lore Lexicon)
    orig = report.get("origin_and_ip", {})
    dyn = report.get("dynamic_intelligence", {})
    lines.append("\n WHERE & ORIGIN (IP, Universe & World Architecture)")
    lines.append("-" * 68)
    lines.append(f"IP Classification: {orig.get('ip_classification', 'Unknown')}")
    lines.append(f"Series Status:     {orig.get('series_status', 'Standalone')}")

    franchises = orig.get("detected_franchises", [])
    if franchises:
        for f in franchises:
            lines.append(
                f"  -> WHY IP MATCHED: '{f.get('ip')}' matched "
                f"{f.get('distinct_markers')} unique Tier-1 markers "
                f"({f.get('total_hits')} total mentions across book)."
            )
    else:
        lines.append("  -> WHY ORIGINAL IP: Fewer than 2 Tier-1 markers from known franchises.")

    beg_tags = orig.get("beginning_tags_found", [])
    if beg_tags:
        lines.append(f"Front-Matter Tags ({len(beg_tags)}): {', '.join(beg_tags[:15])}")

    lines.append(f"Setting Architecture: {dyn.get('setting_architecture', 'N/A')}")
    w_scores = dyn.get("setting_scores", {})
    if w_scores:
        ranked_w = sorted(w_scores.items(), key=lambda x: x[-1], reverse=True)[:3]
        comp_w = " | ".join(f"{k}: {v}" for k, v in ranked_w)
        lines.append(f"  -> WHY SETTING: {comp_w}")

    lines.append(f"Power / Magic Tier:   {dyn.get('power_system_tier', 'N/A')}")
    p_scores = dyn.get("power_scores", {})
    if p_scores:
        ranked_p = sorted(p_scores.items(), key=lambda x: x[-1], reverse=True)[:2]
        comp_p = " | ".join(f"{k}: {v}" for k, v in ranked_p)
        lines.append(f"  -> WHY POWER TIER: {comp_p}")

    lex = dyn.get("worldbuilding_lexicon", [])
    if lex:
        lex_str = ", ".join(f"{x.get('term')} ({x.get('mentions')}x)" for x in lex[:10])
        lines.append(f"Discovered World Lexicon: {lex_str}")

    # 2. WHAT & WHY (Genres, Subgenres, Tropes, Heat, Warnings & Themes)
    lines.append("\n WHAT & WHY (Genre, Subgenre, Trope, Heat & Warning Logic)")
    lines.append("-" * 68)
    for g in report.get("prescribed_genres", []):
        lines.append(
            f"Primary Genre: {g.get('genre')} (Score: {g.get('score')}, "
            f"Active in {g.get('chapter_coverage_pct')}% of chapters)"
        )
    all_g = report.get("all_genre_scores", {})
    if all_g:
        win_set = {g.get("genre") for g in report.get("prescribed_genres", [])}
        rejected = [(k, v) for k, v in all_g.items() if k not in win_set][:3]
        if rejected:
            rej_str = ", ".join(f"{k} ({v.get('score')})" for k, v in rejected)
            lines.append(f"  -> WHY OTHERS EXCLUDED: {rej_str}")

    lines.append("\nTop Subgenres (Dynamic Z-Score Filtered):")
    for s in report.get("prescribed_subgenres", [])[:6]:
        lines.append(
            f"  - {s.get('subgenre')} [{s.get('genre')}]: Score {s.get('score')} "
            f"({s.get('chapter_coverage_pct')}% coverage) | BISAC: {s.get('bisac')}"
        )

    lines.append("\nTop Tropes & Narrative Signals:")
    for t in report.get("prescribed_tropes", [])[:8]:
        lines.append(
            f"  - {t.get('tag')}: Score {t.get('score')} "
            f"(Detected in {t.get('coverage_pct')}% of chapters)"
        )

    lines.append(f"\nHeat / Spice Level: {report.get('heat_level', 'N/A')}")
    warnings = report.get("content_warnings", [])
    if warnings:
        w_str = ", ".join(f"{w.get('tag')} ({w.get('score')})" for w in warnings[:6])
        lines.append(f"Content Warnings Triggered: {w_str}")
    else:
        lines.append("Content Warnings Triggered: None above threshold")

    themes = dyn.get("discovered_themes", [])
    if themes:
        t_str = ", ".join(f"{x.get('concept')} ({x.get('salience')})" for x in themes[:5])
        lines.append(f"Semantic Themes Ranked: {t_str}")

    # 3. WHO (Cast Graph Roles, Aliases, Relationships & POV Timeline)
    st = report.get("structural_analysis", {})
    pt = st.get("pov_and_tense", {})
    uni = report.get("unicorn_diagnostics", {})
    lines.append("\n WHO (Character Graph Roles, Aliases, Relationships & POV)")
    lines.append("-" * 68)
    lines.append(
        f"Narrative POV & Tense: {pt.get('pov')} | {pt.get('tense')} "
        f"(1st: {pt.get('first_person_pct', 0)}%, 2nd: {pt.get('second_person_pct', 0)}%, "
        f"3rd: {pt.get('third_person_pct', 0)}%)"
    )
    lines.append(f"Cast Structure:        {st.get('cast_structure')}")

    top_chars = st.get("top_characters", [])[:8]
    char_names = [c.get("name", "") for c in top_chars if c.get("name")]
    for c in top_chars:
        aliases = c.get("aliases", [])
        al_note = f"Merged aliases {aliases} (0 same-sentence collisions)" if aliases else "No aliases merged"
        lines.append(
            f"  - {c.get('name')} -> Role: [{c.get('role')}] | "
            f"Mentions: {c.get('mentions')} | Span: {c.get('active_span', 'N/A')} "
            f"({c.get('chapter_presence_pct', 0)}% chaps) | Centrality: {c.get('graph_centrality', 0)}"
        )
        lines.append(f"    WHY: {al_note}")

    arcs = uni.get("relationship_arcs", [])
    if arcs:
        lines.append("\nRelationship Dynamics & Act 1 -> Act 3 Sentiment Shifts:")
        for a in arcs[:6]:
            lines.append(
                f"  - {a.get('pair')}: {a.get('arc_type')} "
                f"(Act 1 sentiment: {a.get('act1_sentiment')} -> Act 3: {a.get('act3_sentiment')})"
            )

    # Scene-by-Scene POV & Mid-Chapter Switch Timeline
    lead_n = next(iter(char_names), "Protagonist")
    book_2nd = "Second-Person" in pt.get("pov", "")
    switch_logs = []
    for idx, ch in enumerate(chapters, start=1):
        segs = segment_chapter_povs(ch, lead_n, char_names, book_is_2nd=book_2nd)
        seq = []
        for sg in segs:
            tag = f"{sg.get('speaker')} ({sg.get('mode')})"
            if not seq or seq[-1] != tag:
                seq.append(tag)
        if len(seq) > 1:
            switch_logs.append(f"Ch {idx} [Mid-Chapter Shift: {' -> '.join(seq)}]")
        elif seq and book_2nd and "(1st)" in seq:
            switch_logs.append(f"Ch {idx} [Full Guest POV: {seq}]")
    if switch_logs:
        lines.append(f"\nScene-Level POV Switches Detected ({len(switch_logs)} chapters):")
        for sw in switch_logs[:12]:
            lines.append(f"  - {sw}")

    act_events = dyn.get("character_action_events", [])
    if act_events:
        lines.append(f"\nCharacter Action Events Extracted ({len(act_events)}): {', '.join(act_events[:8])}")

    loc_arcs = dyn.get("localized_story_arcs", [])
    if loc_arcs:
        lines.append(f"Localized Contiguous Story Arcs: {', '.join(loc_arcs)}")

    dossier = dyn.get("arc_by_arc_dossier", [])
    if dossier:
        lines.append("\n ARC-BY-ARC NARRATIVE DOSSIER (CAST, ACTIONS & OUTCOMES)")
        lines.append("-" * 68)
        for arc in dossier:
            lines.append(f"• {arc.get('arc_title')}")
            lines.append(f"  - Active Cast: {', '.join(arc.get('active_cast', []))}")
            lines.append(f"  - Key Actions: {'; '.join(arc.get('key_actions', []))}")
            lines.append(f"  - Arc Outcome: {arc.get('arc_outcome')}")

    # 4. WHEN & HOW (Plot Turning Points, Pacing & Ending Logic)
    lines.append("\n WHEN & HOW (Plot Turning Points, Pacing & Ending Resolution)")
    lines.append("-" * 68)
    pf = st.get("prose_fingerprint", {})
    if pf:
        lines.append(
            f"Author Voice & Prose: {pf.get('prose_style')} | {pf.get('sentence_rhythm')} "
            f"(Modifiers: {pf.get('modifier_density_pct')}%, Vocab Richness: {pf.get('vocabulary_richness_index')})"
        )
    lines.append(
        f"Pacing & Readability: {st.get('pacing_summary')} | "
        f"Dialogue: {st.get('dialogue_ratio_pct')}% | Grade: {st.get('flesch_kincaid_grade')} ({st.get('target_age_band')})"
    )
    for b in dyn.get("plot_turning_points", []):
        lines.append(
            f"  - {b.get('beat_label')} (Chapter {b.get('chapter')}): "
            f"Impact {b.get('impact_score')} (Semantic Shift: {b.get('semantic_shift')})"
        )
        lines.append(f"    SCENE EVIDENCE: \"{b.get('hook_snippet', '')[:140]}...\"")

    lines.append(
        f"\nEnding Classification: {uni.get('ending_type')} "
        f"(Final scene sentiment: {uni.get('final_sentiment')})"
    )
    e_scores = uni.get("ending_scores", {})
    if e_scores:
        e_str = " | ".join(f"{k}: {v}" for k, v in e_scores.items())
        lines.append(f"  -> WHY ENDING: {e_str}")

    sf = report.get("story_forensics", {})
    if sf:
        lines.append("\n DEEP STORY FORENSICS (WORLD RULES, POWER TOLL, SENSORY & JOURNEY)")
        lines.append("-" * 68)
        pc = sf.get("power_cost_profile", {})
        if pc:
            lines.append(f"Power Cost & Consequences: {pc.get('classification')} ({pc.get('toll_instances', 0)} cost cues)")
        cr = sf.get("conflict_resolution_style", {})
        if cr:
            lines.append(f"Primary Conflict Resolution: {cr.get('primary_style')}")
        tw = sf.get("tone_whiplash_profile", {})
        if tw:
            lines.append(f"Tonal Contrast & Whiplash: {tw.get('rating')} (Swing Index: {tw.get('swing_index', 0)})")
        cc = sf.get("cultural_institutional_clash", {})
        if cc and cc.get("detected"):
            lines.append(f"Cultural Clash: {cc.get('summary')}")
        sp = sf.get("visceral_sensory_palette", {})
        if sp:
            lines.append(f"Crisis Sensory Palette: {', '.join(sp.get('crisis_atmosphere', []))}")
            lines.append(f"Sanctuary Sensory Palette: {', '.join(sp.get('sanctuary_atmosphere', []))}")
        loc_j = sf.get("location_journey_map", [])
        if loc_j:
            j_str = " -> ".join(f"Ch {x.get('chapter')}: {x.get('location')}" for x in loc_j[:10])
            lines.append(f"Location & Planet Journey: {j_str}")
        facs = sf.get("faction_alignment_matrix", [])
        if facs:
            f_str = " | ".join(f"{f.get('faction')} ({f.get('standing')}, {f.get('mentions')}x)" for f in facs[:6])
            lines.append(f"Faction Standing: {f_str}")
        w_rules = sf.get("metaphysical_world_rules", [])
        if w_rules:
            lines.append("Metaphysical World Laws:")
            for wr in w_rules[:4]:
                lines.append(f"  * {wr}")

    if report.get("ai_story_and_world_guide"):
        lines.append("\n AI-SYNTHESIZED STORY & WORLD ENCYCLOPEDIA\n" + "-" * 68 + "\n" + report["ai_story_and_world_guide"])
    if report.get("llm_pacing_chronicle"):
        lines.append("\n LLM PACING & ARC CHRONICLE\n" + "-" * 68 + "\n" + report["llm_pacing_chronicle"])
    if report.get("llm_trope_explanations"):
        lines.append("\n LLM TROPE CONTEXT\n" + "-" * 68 + "\n" + report["llm_trope_explanations"])
    ch_chron = report.get("chapter_by_chapter_chronicle", [])
    if ch_chron:
        lines.append("\n CHAPTER-BY-CHAPTER CHRONICLE (ALL CHAPTERS)")
        lines.append("-" * 68)
        for c_line in ch_chron:
            lines.append(f"  • {c_line}")
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])
    if any(d.get("llm_synthesized_wiki") for d in dossiers):
        lines.append("\n SYNTHESIZED CHARACTER PROFILES (DUAL-MODEL ENSEMBLE)")
        lines.append("-" * 68)
        for d in dossiers:
            if d.get("llm_synthesized_wiki"):
                lines.append(f"\n*** {d.get('name')} [{d.get('role')}] ***")
                lines.append(d["llm_synthesized_wiki"])
    caud = report.get("continuity_and_chekhovs_gun_audit", {})
    if caud:
        lines.append("\n CONTINUITY, CHEKHOV'S GUN & QUEST AUDIT (12-POINT CHECK)")
        lines.append("-" * 68)
        for cg in caud.get("chekhovs_guns", []):
            lines.append(f"  [Chekhov's Gun] {cg}")
        for op in caud.get("open_promises", []):
            lines.append(f"  [Open Promise]  {op}")
        for vc in caud.get("vanished_cast", []):
            lines.append(f"  [Vanished Cast] {vc}")
    rsb = report.get("reader_story_breakdown", {})
    exp = report.get("expressive_and_meta", {})
    gs = report.get("graph_and_signal_analytics", {})
    if rsb or exp or gs:
        lines.append("\n READER STORY BREAKDOWN & META-LITERARY SIGNALS")
        lines.append("-" * 68)
        for para in rsb.get("paragraphs", []):
            lines.append(f"  {para}")
        rec_t = rsb.get("cast_recruitment_timeline", [])
        if rec_t:
            lines.append(f"Cast Recruitment Timeline: {' -> '.join(rec_t)}")
        if exp:
            lines.append(f"Narrative Meta-Register: {exp.get('meta_classification', '')}")
            if exp.get("visceral_sfx_onomatopoeia"):
                lines.append(f"Visceral SFX / Onomatopoeia: {', '.join(exp['visceral_sfx_onomatopoeia'])}")
            if exp.get("elongated_emotional_words"):
                lines.append(f"Elongated Emotional Cues: {', '.join(exp['elongated_emotional_words'])}")
            if exp.get("colloquial_slang_markers"):
                lines.append(f"Colloquial / Slang Register: {', '.join(exp['colloquial_slang_markers'])}")
        if gs:
            if gs.get("cast_cliques"):
                lines.append(f"Cast Inner Circles / Cliques: {' | '.join(gs['cast_cliques'])}")
            if gs.get("tension_waveform"):
                lines.append(f"Macro Tension Waveform: {gs['tension_waveform']}")
            if gs.get("speech_accommodation"):
                lines.append("Character Speech Accommodation:")
                for sa in gs["speech_accommodation"][:4]:
                    lines.append(f"  * {sa}")

    dna = report.get("canonical_book_dna", "")
    c_logs = report.get("consensus_refinement_logs", [])
    if dna or c_logs:
        lines.append("\n CROSS-MODULE CONSENSUS REFINEMENTS (BLACKBOARD REFEREE)")
        lines.append("-" * 68)
        if dna:
            lines.append(f"Canonical Book DNA: {dna}")
        for lg in c_logs:
            lines.append(f"  * {lg}")

    return "\n".join(lines)
