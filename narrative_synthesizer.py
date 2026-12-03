import re
from collections import Counter


def synthesize_narrative_portraits(chapters: list[str], report: dict) -> dict:
    """Builds cohesive, human-readable character biographies & 3-phase relationship narratives."""
    sf = report.get("story_forensics", {})
    dossiers = sf.get("character_dossiers", [])
    rel_arcs = report.get("unicorn_diagnostics", {}).get("relationship_arcs", [])
    n_ch = max(1, len(chapters))
    b1 = max(1, n_ch // 3)
    b2 = max(b1 + 1, (n_ch * 2) // 3)

    # 1. Enrich every relationship arc with a 3-Phase Evolution Narrative (Early -> Mid -> Late)
    hostile_rx = re.compile(r"\b(?:kill|shoot|gun|weapon|aim|threat|hate|attack|fight|blade|hostil|glare|snarl|enemy)\w*\b", re.I)
    explain_rx = re.compile(r"\b(?:explain|genuine|honest|blunt|patient|calm|understand|reason|listen|quietly|hold\s+back|confus\w*)\b", re.I)
    trust_rx = re.compile(r"\b(?:sleep|bed|safe|protect|heal|comfort|hug|pat|gentle|trust|forgiv|care|warm|help|rescue|tea|smile)\w*\b", re.I)
    banter_rx = re.compile(r"\b(?:teas|quip|sarcas|smirk|grin|snort|banter|mock|clap|roll\w*\s+eyes|absurd|bicker)\w*\b", re.I)

    for r in rel_arcs:
        ca, cb = r.get("char_a", ""), r.get("char_b", "")
        if not ca or not cb:
            continue
        lead_name = next(iter(report.get("structural_analysis", {}).get("top_characters", [])), {}).get("name", "")
        is_2nd = "Second-Person" in report.get("structural_analysis", {}).get("pov_and_tense", {}).get("pov", "")
        rx_a = re.compile(rf"\b(?:{re.escape(ca)}|you|your)\b", re.I) if (is_2nd and ca == lead_name) else re.compile(rf"\b{re.escape(ca)}\b")
        rx_b = re.compile(rf"\b(?:{re.escape(cb)}|you|your)\b", re.I) if (is_2nd and cb == lead_name) else re.compile(rf"\b{re.escape(cb)}\b")

        phases = [Counter(), Counter(), Counter()]
        for ch_i, ch in enumerate(chapters, start=1):
            p_idx = 0 if ch_i <= b1 else (1 if ch_i <= b2 else 2)
            for sent in re.split(r"(?<=[.!?])\s+", ch[:16000]):
                if rx_a.search(sent) and rx_b.search(sent):
                    phases[p_idx]["total"] += 1
                    if hostile_rx.search(sent):
                        phases[p_idx]["hostile"] += 1
                    if explain_rx.search(sent):
                        phases[p_idx]["explain"] += 1
                    if trust_rx.search(sent):
                        phases[p_idx]["trust"] += 1
                    if banter_rx.search(sent):
                        phases[p_idx]["banter"] += 1

        def _describe_phase(cnt: Counter, stage: str) -> str:
            if cnt["total"] == 0:
                return f"{stage}: Minimal direct interaction"
            if cnt["hostile"] >= max(2, cnt["trust"] + 1):
                return f"{stage}: Armed Friction & Guarded Hostility"
            if cnt["explain"] >= 2 and cnt["trust"] >= 2:
                return f"{stage}: Blunt Honesty, Misunderstandings Resolved & Restraint"
            if cnt["banter"] >= max(2, cnt["hostile"]):
                return f"{stage}: Playful Banter & Boundary-Setting Clapbacks"
            if cnt["trust"] >= 2:
                return f"{stage}: Lowered Guard, Shared Comfort & Mutual Trust"
            return f"{stage}: Cautious Coexistence & Observation"

        p1_txt = _describe_phase(phases.pop(0) if False else phases[0], "Early")
        p2_txt = _describe_phase(phases[1], "Mid")
        p3_txt = _describe_phase(phases[2], "Late")
        r["three_phase_story"] = f"{p1_txt}  -->  {p2_txt}  -->  {p3_txt}"

    # 2. Synthesize a cohesive plain-English Biography Portrait for each Character Dossier
    for d in dossiers:
        name = d.get("name", "")
        role = d.get("role", "Cast Member")
        span = d.get("active_span", "")
        cov = d.get("chapter_presence_pct", 0)
        aliases = d.get("aliases_and_epithets", [])
        powers = [p.split(" (")[0] for p in d.get("signature_powers_and_traits", [])[:4]]
        voice = d.get("voice_fingerprint", "").split(" (")[0]
        wounds = d.get("psychological_wounds_and_coping", [])
        morals = d.get("moral_boundaries_and_code", [])
        secrets = d.get("knowledge_asymmetry_and_secrets", [])
        rels = d.get("relationships", [])

        alias_clause = f" (also known as {', '.join(aliases)})" if aliases else ""
        power_clause = (
            f"Their defining capabilities and traits center around {', '.join(powers)}."
            if powers else "They operate primarily through grounded human agency and tactical grit."
        )
        psych_clause = (
            "Internally, their chapters highlight deep survival pressure, past trauma, and deliberate emotional restraint."
            if wounds else "They maintain a steady, pragmatic emotional baseline across their appearances."
        )
        moral_clause = (
            "Their actions are anchored by hard moral boundaries—choosing protection, restraint, and loyalty over cruelty."
            if morals else ""
        )
        secret_clause = (
            "They also carry hidden foreknowledge or concealed identity stakes that shape their decisions."
            if secrets else ""
        )
        top_bonds = [x.get("other", "") for x in rels[:3] if x.get("other")]
        bond_clause = (
            f"Their most consequential narrative dynamics are with {', '.join(top_bonds)}."
            if top_bonds else ""
        )

        portrait = (
            f"{name}{alias_clause} serves as a {role} (active {span}, appearing in {cov}% of chapters) "
            f"with a {voice.lower()} communication style. {power_clause} {psych_clause} "
            f"{moral_clause} {secret_clause} {bond_clause}"
        )
        d["cohesive_biography_portrait"] = " ".join(portrait.split())


    # 3. Add Dual-Perspective (Inside View vs. Outside View) to each Character Dossier
    gs = report.get("graph_and_signal_analytics", {})
    accom_notes = gs.get("speech_accommodation", [])
    for d in dossiers:
        nm = d.get("name", "")
        wounds = d.get("psychological_wounds_and_coping", [])
        secrets = d.get("knowledge_asymmetry_and_secrets", [])
        morals = d.get("moral_boundaries_and_code", [])
        voice = d.get("voice_fingerprint", "")
        rels = d.get("relationships", [])

        inside_parts = []
        if secrets:
            inside_parts.append("Carries private foreknowledge or concealed identity stakes that shape their internal choices.")
        if wounds:
            inside_parts.append("Privately navigates survival pressure, past trauma, or deliberate emotional restraint.")
        if morals:
            inside_parts.append("Guided internally by hard moral boundaries—choosing protection and restraint over cruelty.")
        if not inside_parts:
            inside_parts.append("Maintains a pragmatic, action-oriented internal focus across their scenes.")
        d["inside_perspective"] = " ".join(inside_parts)

        outside_parts = [f"To the rest of the cast, {nm} projects a {voice.lower()} demeanor."]
        nm_accom = [a for a in accom_notes if a.startswith(f"{nm} ") or f" with {nm}" in a]
        if nm_accom:
            outside_parts.append(f"Notable social adaptation: {'; '.join(nm_accom[:2])}.")
        if rels:
            top_r = next(iter(rels), {})
            outside_parts.append(
                f"In their primary bond with {top_r.get('other', '')}, others observe a '{top_r.get('dynamic', '')}' trajectory."
            )
        d["outside_perspective"] = " ".join(outside_parts)

    # 4. Synthesize Cohesive 4-Paragraph Reader Story Breakdown + Cast Recruitment Timeline
    orig_ip = report.get("origin_and_ip", {})
    dyn = report.get("dynamic_intelligence", {})
    uni = report.get("unicorn_diagnostics", {})
    exp = report.get("expressive_and_meta", {})
    st = report.get("structural_analysis", {})
    top_chars = st.get("top_characters", [])

    lead_c = next(iter(top_chars), {}).get("name", "the protagonist")
    ip_lbl = orig_ip.get("ip_classification", "Original Fiction")
    meta_lbl = exp.get("meta_classification", "Standard Immersive Narrative")
    setting_lbl = dyn.get("setting_architecture", "Custom World")
    genres_str = ", ".join(g.get("genre", "") for g in report.get("prescribed_genres", [])[:3])
    locs = [x.get("location", "") for x in sf.get("location_journey_map", [])[:6]]
    loc_str = " -> ".join(locs) if locs else setting_lbl

    p1_premise = (
        f"PREMISE & HOOK: Set within {ip_lbl} ({setting_lbl}), this {genres_str} narrative "
        f"({meta_lbl}) follows {lead_c} as they navigate high-stakes survival, world-altering choices, "
        f"and protective alliances."
    )
    beats = dyn.get("plot_turning_points", [])
    beat_summary = "; ".join(f"{b.get('beat_label')} (Ch {b.get('chapter')})" for b in beats[:4])
    p2_prog = (
        f"NARRATIVE PROGRESSION: The journey unfolds across {loc_str}. "
        f"Key structural turning points occur at: {beat_summary or 'steady multi-act escalation'}."
    )
    res_style = sf.get("conflict_resolution_style", {}).get("primary_style", "Balanced Resolution")
    tw_lbl = sf.get("tone_whiplash_profile", {}).get("rating", "Dynamic Tonal Shifts")
    p3_tone = (
        f"TONE & CONFLICT STYLE: The story balances {tw_lbl.lower()}, resolving major standoffs "
        f"primarily through {res_style.lower()} rather than pure brute force."
    )
    end_lbl = uni.get("ending_type", "Ongoing Arc")
    p4_status = (
        f"CURRENT STATUS & ARC TRAJECTORY: Classified as '{end_lbl}' across "
        f"{report.get('total_chapters_scanned', 0)} analyzed chapters."
    )

    # Cast Recruitment Timeline sorted by first appearance chapter
    def _first_ch(c_dict: dict) -> int:
        sp = c_dict.get("active_span", "")
        m = re.search(r"Ch\s+(\d+)", sp)
        return int(m.group(1)) if m else 999

    ordered_cast = sorted(top_chars[:10], key=_first_ch)
    recruit_timeline = [
        f"Ch {_first_ch(c)}: {c.get('name')} ({c.get('role')})"
        for c in ordered_cast if _first_ch(c) < 999
    ]

    report["reader_story_breakdown"] = {
        "paragraphs": [p1_premise, p2_prog, p3_tone, p4_status],
        "cast_recruitment_timeline": recruit_timeline,
    }
    return report
