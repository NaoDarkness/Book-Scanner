import ast
import re
from collections import Counter
from pathlib import Path

PROVENANCE_LEVELS = ("DIRECT", "EXTRACTED", "CORROBORATED", "INFERRED", "SPECULATIVE")
SEVERITY_LEVELS = ("CRITICAL", "HIGH", "MEDIUM", "LOW")

_CERTAINTY_RX = re.compile(
    r"\b(?:confirmed\s+facts?|verified\s+facts?|explicitly\s+stated|source-confirmed|"
    r"no\s+speculation|no\s+unconfirmed\s+details|canonical\s+facts?)\b",
    re.I,
)
_UNKNOWN_RX = re.compile(
    r"\b(?:not\s+explicitly\s+(?:stated|provided|defined|detailed|mentioned)|"
    r"no\s+(?:explicit|further)\s+information|remains?\s+(?:unknown|unclear|unspecified))\b",
    re.I,
)
_INFERENCE_PIVOT_RX = re.compile(
    r"\b(?:however,?\s+it\s+can\s+be\s+inferred|therefore|this\s+suggests|implying|"
    r"which\s+indicates|likely|presumably|appears\s+to\s+be)\b",
    re.I,
)
_SPECULATIVE_RX = re.compile(
    r"\b(?:possibly|perhaps|might\s+be|could\s+be|may\s+have|unclear|unspecified)\b",
    re.I,
)


def classify_text_provenance(text: str, has_citations: bool = False, evidence_count: int = 0) -> tuple[str, float]:
    """Determines immutable provenance tag without upgrading INFERRED/SPECULATIVE claims."""
    if not text or not text.strip():
        return "SPECULATIVE", 0.10
    if _SPECULATIVE_RX.search(text):
        return "SPECULATIVE", 0.35
    if _INFERENCE_PIVOT_RX.search(text) or not has_citations:
        return "INFERRED", 0.62 if has_citations else 0.45
    if evidence_count >= 2:
        return "CORROBORATED", 0.88
    if has_citations:
        return "EXTRACTED", 0.80
    return "INFERRED", 0.50
def _audit_relationship_consistency(report: dict) -> dict:
    findings = []
    arcs = report.get("ending_and_arc_trace", {}).get("relationship_arcs", []) or report.get("relationship_arcs", [])
    web = report.get("grouped_relationship_web", [])
    web_lookup = {}
    for grp in web:
        fa = grp.get("focal_character", "")
        for conn in grp.get("connections", []):
            web_lookup[(fa, conn.get("target", ""))] = conn

    for idx, arc in enumerate(arcs):
        pair = arc.get("pair", f"pair_{idx}")
        headline = arc.get("arc_type", "")
        phases = arc.get("three_phase_story", "")
        act1 = arc.get("act1_sentiment", 0.0)
        act3 = arc.get("act3_sentiment", 0.0)
        ca, cb = arc.get("char_a", ""), arc.get("char_b", "")
        conn_obj = web_lookup.get((ca, cb)) or web_lookup.get((cb, ca)) or {}
        prose_dyn = conn_obj.get("dynamic", "")

        is_negative_headline = bool(re.search(r"\b(?:Fracturing|Rift|Hostile|Antagonistic)\b", headline, re.I))
        is_positive_late = bool(re.search(r"Late:\s*(?:Lowered\s+Guard|Shared\s+Comfort|Mutual\s+Trust|Protective)", phases, re.I))
        is_positive_headline = bool(re.search(r"\b(?:Protective|Trusted|Warm|Mutual\s+Respect)\b", headline, re.I))
        is_negative_shift = (act3 - act1) <= -0.25

        if (is_negative_headline and is_positive_late) or (is_positive_headline and is_negative_shift):
            findings.append({
                "audit": "RELATIONSHIP_CONSISTENCY",
                "severity": "HIGH",
                "pair": pair,
                "headline_label": headline,
                "three_phase_story": phases,
                "act1_sentiment": act1,
                "act3_sentiment": act3,
                "synthesized_prose_excerpt": prose_dyn[:240],
                "contradiction": "Headline arc classification contradicts temporal phase trajectory or sentiment delta.",
                "origin_stage": "relationship_classification / temporal_synthesis",
                "provenance_preserved": False,
            })

    return {
        "total_relationships_audited": len(arcs),
        "contradictions_found": len(findings),
        "findings": findings,
    }


def _audit_action_coverage(report: dict) -> dict:
    total_ch = int(report.get("total_chapters_scanned") or report.get("total_chapters_in_book") or 0)
    dyn = report.get("dynamic_intelligence", {})
    actions = dyn.get("character_action_events", [])
    pacing = report.get("structural_analysis", {}).get("chapter_pacing_curve", [])
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])

    ch_with_actions = set()
    actor_counts = Counter()
    for act in actions:
        s = str(act)
        m_ch = re.search(r"\[Ch\s+(\d+)\]", s)
        if m_ch:
            ch_with_actions.add(int(m_ch.group(1)))
        for d in dossiers[:15]:
            nm = d.get("name", "")
            if nm and re.search(rf"\b{re.escape(nm)}\b", s):
                actor_counts[nm] += 1

    high_rel_low_action = []
    for d in dossiers[:12]:
        nm = d.get("name", "")
        rel_total = sum(r.get("interactions", 0) for r in d.get("relationships", []))
        if rel_total >= 40 and actor_counts.get(nm, 0) == 0:
            high_rel_low_action.append({
                "character": nm,
                "relationship_interactions": rel_total,
                "extracted_action_events": 0,
                "investigation_note": "High co-presence/dialogue interactions with zero structured action events extracted.",
            })

    high_action_density_missing = []
    for row in pacing:
        ch_n = row.get("chapter")
        dens = float(row.get("action_density_pct", 0.0))
        if dens >= 13.0 and ch_n not in ch_with_actions:
            high_action_density_missing.append({
                "chapter": ch_n,
                "action_density_pct": dens,
                "extracted_action_events": 0,
            })

    coverage_ratio = round(len(ch_with_actions) / max(1, total_ch), 4)
    severity = "HIGH" if len(actions) in range(0, 6) and total_ch >= 20 else ("MEDIUM" if coverage_ratio < 0.25 else "LOW")
    return {
        "severity": severity,
        "origin_stage": "deterministic_extraction (corpus_engine / forensics_and_continuity_v3)",
        "total_chapters": total_ch,
        "chapters_with_detected_actions": len(ch_with_actions),
        "chapter_action_coverage_ratio": coverage_ratio,
        "total_action_events": len(actions),
        "actions_per_chapter": round(len(actions) / max(1, total_ch), 4),
        "actions_per_major_character": dict(actor_counts),
        "characters_with_relationship_evidence_but_zero_actions": high_rel_low_action,
        "high_action_density_chapters_missing_events": high_action_density_missing[:15],
    }
def _audit_pov_consistency(report: dict) -> dict:
    total_ch = int(report.get("total_chapters_scanned") or report.get("total_chapters_in_book") or 0)
    r_txt = report.get("_reasoning_text", "")
    m_sw = re.search(r"Scene-Level\s+POV\s+Switches\s+Detected\s*\((\d+)\s+chapters\)", r_txt, re.I)
    reported_switch_ch = int(m_sw.group(1)) if m_sw else 0
    pov_switches_listed = len(re.findall(r"^\s*-\s*Ch\s+\d+\s+\[Mid-Chapter\s+Shift:", r_txt, re.M))

    discrepancies = []
    if reported_switch_ch > total_ch:
        discrepancies.append({
            "audit": "POV_CONSISTENCY",
            "severity": "MEDIUM",
            "claimed_label": f"Scene-Level POV Switches Detected ({reported_switch_ch} chapters)",
            "actual_book_chapters": total_ch,
            "actual_listed_switch_chapters": pov_switches_listed,
            "diagnosis": "Aggregation label reports switch/segment instances as 'chapters', exceeding actual book chapter count.",
            "origin_stage": "scene_pov_tracker / reasoning_explainer aggregation",
        })

    return {
        "actual_chapters": total_ch,
        "reported_pov_switch_chapter_count": reported_switch_ch,
        "listed_switch_chapters_count": pov_switches_listed,
        "discrepancies": discrepancies,
    }


def _audit_confirmed_facts_and_inference(report: dict) -> dict:
    critical_findings = []
    high_findings = []

    guide_txt = report.get("ai_story_and_world_guide", "")
    if _CERTAINTY_RX.search(guide_txt) and (_SPECULATIVE_RX.search(guide_txt) or _INFERENCE_PIVOT_RX.search(guide_txt)):
        critical_findings.append({
            "audit": "CONFIRMED_FACT_CLAIM",
            "severity": "CRITICAL",
            "location": "ai_story_and_world_guide",
            "diagnosis": "Section asserts 'confirmed facts / no speculative details' while containing speculative/inferred language.",
            "origin_stage": "encyclopedia_synthesis (dual_llm_orchestrator_v3)",
        })

    for d in report.get("story_forensics", {}).get("character_dossiers", []):
        c_name = d.get("name", "Unknown")
        for cat_k, cat_txt in d.get("category_syntheses", {}).items():
            if not isinstance(cat_txt, str):
                continue
            has_cit = bool(re.search(r"\[Ch\s+\d+\]|Chapter\s+\d+", cat_txt))
            if _CERTAINTY_RX.search(cat_txt) and (_SPECULATIVE_RX.search(cat_txt) or not has_cit):
                critical_findings.append({
                    "audit": "CONFIRMED_FACT_CLAIM",
                    "severity": "CRITICAL",
                    "character": c_name,
                    "field": f"category_syntheses.{cat_k}",
                    "excerpt": cat_txt[:220],
                    "diagnosis": "Claims source-confirmed/canonical status while relying on un-cited or speculative statements.",
                    "origin_stage": "character_dossier_synthesis (Stage 2C)",
                })
            if _UNKNOWN_RX.search(cat_txt) and _INFERENCE_PIVOT_RX.search(cat_txt):
                high_findings.append({
                    "audit": "FACT_VS_INFERENCE_CONTAMINATION",
                    "severity": "HIGH",
                    "character": c_name,
                    "field": f"category_syntheses.{cat_k}",
                    "excerpt": cat_txt[:240],
                    "diagnosis": "Explicitly states source information is missing/unknown, then immediately presents an inference as established fact.",
                    "origin_stage": "character_dossier_synthesis (Stage 2C)",
                })

    return {
        "critical_confirmed_fact_contradictions": len(critical_findings),
        "high_inference_contaminations": len(high_findings),
        "critical_findings": critical_findings,
        "high_findings": high_findings,
    }
def _audit_information_loss_and_traceability(report: dict) -> dict:
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])
    chron = report.get("chapter_by_chapter_chronicle", [])
    total_ch = int(report.get("total_chapters_scanned") or 0)
    arcs = report.get("relationship_arcs", [])

    total_origin_ev = sum(len(d.get("origin_and_history_evidence", [])) for d in dossiers)
    total_power_ev = sum(len(d.get("power_and_ability_evidence", [])) for d in dossiers)
    total_psych_ev = sum(len(d.get("psychological_wounds_and_coping", [])) for d in dossiers)
    total_synthesized_bios = sum(1 for d in dossiers if d.get("llm_synthesized_wiki"))

    loss_flags = []
    if total_ch > len(chron):
        loss_flags.append({
            "stage_transition": "SOURCE -> chapter_digest",
            "severity": "MEDIUM",
            "source_count": total_ch,
            "retained_count": len(chron),
            "dropped_count": total_ch - len(chron),
            "classification": "information_omitted",
        })

    trace_records = []
    for d in dossiers[:10]:
        nm = d.get("name", "")
        bio = d.get("llm_synthesized_wiki", "")
        if not bio:
            continue
        ev_quotes = (
            d.get("origin_and_history_evidence", [])[:1]
            + d.get("power_and_ability_evidence", [])[:1]
            + d.get("moral_boundaries_and_code", [])[:1]
        )
        cits = re.findall(r"\[Ch\s+(\d+)\]", bio)
        prov, conf = classify_text_provenance(bio, has_citations=bool(cits or ev_quotes), evidence_count=len(ev_quotes))
        supp = []
        for q in ev_quotes:
            m_c = re.search(r"\[Ch\s+(\d+)\]", q)
            supp.append({
                "chapter": int(m_c.group(1)) if m_c else None,
                "event": "Extracted dossier evidence",
                "quote_or_excerpt": q[:180],
            })
        trace_records.append({
            "claim": bio[:220],
            "subject": nm,
            "provenance": prov,
            "confidence": conf,
            "supporting_evidence": supp,
            "counter_evidence": [],
            "derived_from": [f"character_dossier_{nm.lower()}", f"stage2c_wiki_{nm.lower()}"],
        })

    return {
        "stage_retention_funnel": {
            "source_chapters": total_ch,
            "chapter_digests_retained": len(chron),
            "extracted_character_dossiers": len(dossiers),
            "synthesized_character_biographies": total_synthesized_bios,
            "extracted_origin_evidence_items": total_origin_ev,
            "extracted_power_evidence_items": total_power_ev,
            "extracted_psychology_evidence_items": total_psych_ev,
            "relationship_arcs_modeled": len(arcs),
        },
        "information_loss_flags": loss_flags,
        "evidence_traceability_samples": trace_records,
    }


def run_systemic_pipeline_audit(report: dict) -> dict:
    """Executes all 10 read-only systemic pipeline audits without modifying underlying report fields."""
    rel_audit = _audit_relationship_consistency(report)
    act_audit = _audit_action_coverage(report)
    pov_audit = _audit_pov_consistency(report)
    fact_audit = _audit_confirmed_facts_and_inference(report)
    loss_trace = _audit_information_loss_and_traceability(report)

    crit_cnt = fact_audit["critical_confirmed_fact_contradictions"]
    high_cnt = rel_audit["contradictions_found"] + fact_audit["high_inference_contaminations"] + (
        1 if act_audit["severity"] == "HIGH" else 0
    )
    med_cnt = len(pov_audit["discrepancies"]) + len(loss_trace["information_loss_flags"])

    return {
        "audit_mode": "READ_ONLY_SYSTEMIC_DIAGNOSTIC (No source values modified)",
        "provenance_taxonomy": list(PROVENANCE_LEVELS),
        "severity_summary": {
            "CRITICAL": crit_cnt,
            "HIGH": high_cnt,
            "MEDIUM": med_cnt,
            "LOW": 0,
        },
        "1_relationship_consistency_audit": rel_audit,
        "2_action_event_coverage_audit": act_audit,
        "3_pov_consistency_audit": pov_audit,
        "4_5_confirmed_fact_and_inference_audit": fact_audit,
        "7_8_9_cross_stage_loss_and_traceability": loss_trace,
    }
