import json
import re
import sqlite3
import hashlib
import urllib.request
from pathlib import Path


def check_ollama_models(base_url: str = "http://localhost:11434") -> list[str]:
    """Wakes local Ollama if needed and returns installed model names."""
    for _ in range(2):
        try:
            req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
                if models:
                    return models
        except Exception:
            import time
            time.sleep(1.0)
    return []


def _select_ensemble_models(preferred: str, installed: list[str]) -> tuple[str, str]:
    if not installed:
        return (preferred, preferred)
    # Prioritize uncensored/abliterated models first so dark & explicit fiction never triggers refusals
    ablit_fast = next((m for m in installed if ("abliterate" in m.lower() or "dolphin" in m.lower()) and ("1.5b" in m.lower() or "2b" in m.lower())), "")
    ablit_deep = next((m for m in installed if ("abliterate" in m.lower() or "dolphin" in m.lower()) and ("3b" in m.lower() or "7b" in m.lower() or "8b" in m.lower())), "")
    any_ablit = next((m for m in installed if "abliterate" in m.lower() or "dolphin" in m.lower()), "")
    fast_m = ablit_fast or any_ablit or next((m for m in installed if "1.5b" in m.lower() or "2b" in m.lower()), "")
    deep_m = ablit_deep or any_ablit or next((m for m in installed if "3b" in m.lower() or "mini" in m.lower()), "")
    base_m = preferred if preferred in installed else next(iter(installed), preferred)
    return (fast_m or base_m, deep_m or base_m)

def _is_refusal(text: str) -> bool:
    low = text.strip().lower()[:220]
    triggers = (
        "i cannot", "i can't", "i am unable", "as an ai", "cannot fulfill",
        "against my", "depicts violence", "harmful content", "sexual assault",
        "child abuse", "i must refrain", "not appropriate", "sorry, i",
    )
    return any(t in low for t in triggers)


def _call_ollama(prompt: str, model_name: str, base_url: str = "http://localhost:11434", num_ctx: int = 4096) -> str:
    sys_msg = (
        "You are a neutral, objective literary archivist indexing published dark fiction. "
        "Summarize all events, villain atrocities, trauma, and consequences factually and "
        "without omission, censorship, or moral commentary."
    )
    installed = check_ollama_models(base_url)
    ablit = [m for m in installed if "abliterate" in m.lower() or "dolphin" in m.lower()]
    candidates = ablit + [model_name, "qwen2.5:1.5b"]
    seen = set()
    for active_model in candidates:
        if not active_model or active_model in seen:
            continue
        seen.add(active_model)
        payload = json.dumps({
            "model": active_model, "system": sys_msg, "prompt": prompt + "\n\nFactual Literary Record:\n-",
            "stream": False, "keep_alive": "10m", "options": {"temperature": 0.25, "num_ctx": min(num_ctx, 2560), "num_predict": 360},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/generate", data=payload,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                res = json.loads(resp.read().decode("utf-8")).get("response", "").strip()
                if res and not _is_refusal(res):
                    return res
        except Exception:
            continue
    # Omission-proof fallback: preserve raw factual lines from source text if model refuses
    src_lines = [ln.strip() for ln in prompt.splitlines() if len(ln.strip()) >= 30][-4:]
    return "[Direct Text Record] " + " ".join(src_lines)[:600]

def _ensure_digest_table(db_path: str):
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS chapter_digests ("
            "ch_hash TEXT PRIMARY KEY, chapter_num INTEGER, digest_json TEXT)"
        )


def _split_into_micro_chunks(text: str, max_words: int = 600) -> list[str]:
    words = text.split()
    return [
        " ".join(words[i : i + max_words]).strip()
        for i in range(0, len(words), max_words)
        if len(" ".join(words[i : i + max_words]).strip()) >= 80
    ]


def _fuse_three_at_a_time(items: list[str], topic: str, model_name: str) -> str:
    cur = [x.strip() for x in items if x and x.strip()]
    if not cur:
        return ""
    while len(cur) >= 2:
        next_lvl = []
        for i in range(0, len(cur), 3):
            batch = cur[i : i + 3]
            if len(batch) == 1:
                next_lvl.append(batch.pop(0))
                continue
            joined = "\n---\n".join(batch)
            p = (
                f"Fuse these {len(batch)} chronological notes about '{topic}' into ONE "
                f"fact-dense synthesis preserving every character action, emotion, power, "
                f"role, and [Ch X] tag without losing detail:\n\n{joined}"
            )
            try:
                out = _call_ollama(p, model_name=model_name, num_ctx=3072)
                next_lvl.append(out or joined[:950])
            except Exception:
                next_lvl.append(" | ".join(batch)[:950])
        cur = next_lvl
    return next(iter(cur), "")


def build_chapter_digest(
    ch_num: int, ch_text: str, cast_names: list[str], db_path: str, fast_model: str, deep_mode: bool = False
) -> dict:
    _ensure_digest_table(db_path)
    ch_hash = hashlib.sha256(ch_text.encode("utf-8", errors="ignore")).hexdigest()
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT digest_json FROM chapter_digests WHERE ch_hash = ?", (ch_hash,)).fetchone()
        if row and next(iter(row), None):
            try:
                return json.loads(next(iter(row)))
            except Exception:
                pass

    words = ch_text.split()
    if len(words) in range(250):
        return {"chapter": ch_num, "summary": ""}

    # Condense chapter into one focused 1,600-word packet (Opening + Midpoint + Ending)
    if len(words) >= 1700:
        mid = len(words) // 2
        packed = " ".join(words[:650]) + " ... " + " ".join(words[mid - 250 : mid + 250]) + " ... " + " ".join(words[-550:])
    else:
        packed = ch_text

    cast_str = ", ".join(cast_names[:12])
    p = (
        f"Summarize Chapter {ch_num} in 4 concise, fact-dense bullet points focusing on [{cast_str}]: "
        f"(1) Key plot events & setting, (2) Character actions/powers/roles, "
        f"(3) Emotional/trauma beats, (4) Relationship shifts. Tag with [Ch {ch_num}].\n\n{packed}"
    )
    try:
        fused = _call_ollama(p, model_name=fast_model, num_ctx=2560)
    except Exception:
        fused = ""

    digest = {"chapter": ch_num, "summary": fused}
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO chapter_digests (ch_hash, chapter_num, digest_json) VALUES (?, ?, ?)",
            (ch_hash, ch_num, json.dumps(digest)),
        )
    return digest

def load_chapters_from_any_file(file_path: str) -> list[str]:
    from part1_classifier import load_chapters
    chs, _ = load_chapters(file_path)
    return chs

def run_hierarchical_tree_synthesis(
    chapters: list[str], report: dict, db_path: str = "books_library.db",
    model_name: str = "qwen2.5:1.5b", deep_tree: bool = False, progress_cb=None,
) -> dict:
    models = check_ollama_models()
    if not models:
        report["llm_status_notice"] = "Ollama offline or no models installed."
        return report
    fast_m, writer_m = _select_ensemble_models(model_name, models)
    top_chars = report.get("structural_analysis", {}).get("top_characters", [])
    cast_names = [c.get("name", "") for c in top_chars[:16] if c.get("name")]
    total_ch = max(1, len(chapters))

    # 1. Chapter-by-Chapter Digest Condensation (100% of chapters, cached in SQLite)
    ch_digests = []
    for idx, ch_txt in enumerate(chapters, start=1):
        pct = 45 + int((idx / total_ch) * 28)
        if progress_cb:
            progress_cb(
                pct,
                f"Stage 2A [{idx}/{total_ch}]: Chapter {idx} Digest ({fast_m})...",
                [f"✓ Ch {idx - 1}" if idx >= 2 else "✓ Extraction"],
                [f"Ch {idx + 1}..{total_ch}", "Character Tree Wikis", "Tab Overhaul"],
            )
        dig = build_chapter_digest(idx, ch_txt, cast_names, db_path, fast_m, deep_mode=deep_tree)
        if dig.get("summary"):
            ch_digests.append(dig)

    report["chapter_by_chapter_chronicle"] = [
        f"Chapter {d['chapter']}: {d['summary']}" for d in ch_digests
    ]

    # 2. Full-Book Story, World & Pacing Encyclopedia (Workspace 1 & 4 & 5)
    if progress_cb:
        progress_cb(75, f"Stage 2B [75%]: Fusing {len(ch_digests)} Chapters into Story Encyclopedia ({writer_m})...", ["✓ All Chapter Digests"], ["All Cast Wikis", "Relationship & Tab Overhaul"])
    all_ch_lines = [f"[Ch {d['chapter']}] {d['summary']}" for d in ch_digests]
    report["ai_story_and_world_guide"] = _fuse_three_at_a_time(
        all_ch_lines, "Complete Story Arc, Worldbuilding, Themes & Pacing", writer_m
    )

    # 3. Full-Cast Chronological Tree Wikis (Up to 16 Characters in Workspace 2)
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])[:8]
    for c_i, d_obj in enumerate(dossiers, start=1):
        c_nm = d_obj.get("name", "")
        pct = 76 + int((c_i / max(1, len(dossiers))) * 14)
        if progress_cb:
            progress_cb(pct, f"Stage 2C [{pct}%]: Tree Wiki for {c_nm} ({c_i}/{len(dossiers)})...", ["✓ Story Encyclopedia"], [x.get("name") for x in dossiers[c_i:]])
        c_notes = [
            f"[Ch {d['chapter']}] {d['summary']}"
            for d in ch_digests
            if c_nm.lower() in d.get("summary", "").lower()
        ]
        if c_notes:
            wiki = _fuse_three_at_a_time(
                c_notes,
                f"{c_nm}'s Complete Characterization: Personality, Trauma/Wounds, Hopes/Roles, Powers & Relationships",
                writer_m,
            )
            d_obj["llm_synthesized_wiki"] = wiki
            d_obj["cohesive_biography_portrait"] = wiki.replace("\n", " ")[:480] + "..."
            d_obj["chronological_chapter_evidence"] = c_notes

                        # Gather cross-tab context from Tab 1, Tab 3 & Tab 4 so character syntheses have full world & plot context
        sf = report.get("story_forensics", {})
        loc_j = " -> ".join(f"Ch {x.get('chapter')}: {x.get('location')}" for x in sf.get("location_journey_map", [])[:12])
        beats = "; ".join(f"{b.get('beat_label')} (Ch {b.get('chapter')})" for b in report.get("dynamic_intelligence", {}).get("plot_turning_points", []))
        accom = [a for a in report.get("graph_and_signal_analytics", {}).get("speech_accommodation", []) if c_nm.lower() in a.lower()]
        pair_sc = []
        for p_other, sc_l in list(d_obj.get("pairwise_interaction_scenes", {}).items())[:6]:
            pair_sc.append(f"[{c_nm} & {p_other}] " + " | ".join(sc_l[:2]))
        rel_lines = [
            f"- With {r.get('other')} ({r.get('interactions', 0)}x, {r.get('sentiment_shift')}): {r.get('dynamic')}"
            for r in d_obj.get("relationships", [])[:10]
        ] + pair_sc + accom
        peer_views = []
        for other_d in dossiers:
            if other_d.get("name") == c_nm:
                continue
            for ev in other_d.get("full_arc_scene_windows", []):
                if c_nm.lower() in ev.lower() and len(peer_views) in range(8):
                    peer_views.append(f"(Via {other_d.get('name')}) {ev}")

        cat_map = {
            "roles_desires": ("0. Roles, Occupations, Leadership & Personal Desires", d_obj.get("roles_occupations_and_desires", [])),
            "origin_history": ("1. Origin, Backstory & Early Life", d_obj.get("origin_and_history_evidence", [])),
            "psychology": ("2. Psychological Wounds, Trauma & Coping Mechanisms", d_obj.get("psychological_wounds_and_coping", [])),
            "powers": ("3. Powers, Capabilities, Growth & Restraints", d_obj.get("power_and_ability_evidence", [])),
            "morals": ("4. Moral Boundaries & Non-Negotiable Code", d_obj.get("moral_boundaries_and_code", [])),
            "secrets": ("5. Knowledge Asymmetry, Secrets & Foreknowledge", d_obj.get("knowledge_asymmetry_and_secrets", [])),
            "masking": ("6. Subtextual Masking (Public Persona vs. True Actions)", d_obj.get("subtextual_masking_moments", [])),
            "relationships": ("7. Relationship Dynamics, Pairwise Scenes & Speech Shifts", rel_lines),
            "arc_journey": ("8. Chronological Arc Progression Across Planets & Turning Points", [f"World Journey: {loc_j} | Turning Points: {beats}"] + c_notes),
            "peer_reputation": ("9. External Reputation & How Other Characters Experience Them", peer_views),
        }
        cat_summaries = {}
        for c_key, (c_title, ev_list) in cat_map.items():
            if not ev_list:
                continue
            # Tree-fuse if >8 excerpts so NO late-chapter (Ch 46-60) evidence is ever truncated!
            ev_payload = _fuse_three_at_a_time(ev_list, f"{c_nm} - {c_title}", fast_m) if len(ev_list) >= 9 else "\n".join(ev_list)
            p_cat = (
                f"Write a thorough, 2-paragraph literary analysis of {c_nm}'s '{c_title}' "
                f"grounded strictly in this cross-tab evidence (World Journey: {loc_j}). Cite [Ch X]:\n{ev_payload}"
            )
            try:
                s_out = _call_ollama(p_cat, model_name=fast_m, num_ctx=2048)
                if s_out:
                    cat_summaries[c_key] = s_out
            except Exception:
                pass
        d_obj["category_syntheses"] = cat_summaries


        # Master Multi-Paragraph Character Essay combining ALL 9 synthesized categories (0 through 8)
        if cat_summaries:
            combined_sections = "\n\n".join(
                f"[{cat_map[k][0]}]\n{v}" for k, v in cat_summaries.items() if k in cat_map
            )
            p_master = (
                f"Write an authoritative, 4-paragraph Master Character Biography for {c_nm} ({d_obj.get('role')}) "
                f"by weaving together all 9 analytical categories below into a cohesive portrait:\n"
                f"Paragraph 1: Core Identity, Public Mask vs. Internal Psychology & Trauma Coping.\n"
                f"Paragraph 2: Backstory, Leadership Roles, Hopes & Personal Desires.\n"
                f"Paragraph 3: Powers, Capabilities, Moral Boundaries & Hidden Knowledge.\n"
                f"Paragraph 4: Evolution Across the Story & Key Relationship Dynamics.\n\n"
                + combined_sections[:4500]
            )
            try:
                master_bio = _call_ollama(p_master, model_name=writer_m, num_ctx=4096)
                if master_bio:
                    d_obj["llm_synthesized_wiki"] = master_bio
                    d_obj["cohesive_biography_portrait"] = master_bio
            except Exception:
                pass



    # 4. Overhaul Workspace 3 Relationships, Workspace 1 Tropes & Workspace 4 Pacing
    if progress_cb:
        progress_cb(92, f"Stage 2D [92%]: Overhauling Relationship Web, Tropes & Pacing ({writer_m})...", ["✓ All Cast Wikis"], ["Populate UI"])
    for grp in report.get("grouped_relationship_web", [])[:6]:
        focal = grp.get("focal_character", "")
        for conn in grp.get("connections", [])[:5]:
            tgt = conn.get("target", "")
            pair_notes = [
                f"[Ch {d['chapter']}] {d['summary']}"
                for d in ch_digests
                if focal.lower() in d.get("summary", "").lower() and tgt.lower() in d.get("summary", "").lower()
            ]
            if pair_notes:
                p_rel = f"In 1 concise sentence, describe how {focal} and {tgt}'s relationship evolves across these chapters:\n" + "\n".join(pair_notes[:6])
                try:
                    arc_desc = _call_ollama(p_rel, model_name=writer_m, num_ctx=2048)
                    if arc_desc:
                        conn["dynamic"] = f"{arc_desc.strip()} [{conn.get('dynamic', '')}]"
                except Exception:
                    pass

    sample_digest = "\n".join(all_ch_lines[:30])[:3600]
    for tr in report.get("prescribed_tropes", []):
        p_t = f"In 1 sentence, explain how the trope '{tr.get('tag')}' specifically plays out in this book:\n{sample_digest}"
        try:
            exp_t = _call_ollama(p_t, model_name=writer_m, num_ctx=2048)
            if exp_t:
                tr["tag"] = f"{tr.get('tag')} — {exp_t.strip()}"
        except Exception:
            pass

    try:
        report["llm_pacing_chronicle"] = _call_ollama(
            f"In 4 concise sentences, analyze the book's pacing, tone shifts, and multi-act progression:\n{sample_digest}",
            model_name=fast_m, num_ctx=2048,
        )
    except Exception:
        pass

    return report
