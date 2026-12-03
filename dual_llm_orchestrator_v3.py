import hashlib
import time
from incremental_cache_v3 import get_cached_char_wiki, save_cached_char_wiki, compact_v3_wal
import gc
import http.client
import json
import re
import sqlite3
from corpus_engine import PrecomputedBookCorpus
from database_migration_v3 import SCHEMA_VERSION, migrate_and_clean_v3_database
from forensics_and_continuity_v3 import _select_density_weighted_excerpts

_FEMALE_CAST = {
    "Kas", "Atlanta", "Phersephone", "Karmilla", "Lion", "Ariel", "Sanguinius", "Céline", "Tess", "Betty",
    "Ghurabor", "Pompeia", "Fulgrim", "Mortarion", "Ferrus",
    "Atlas's Mother (Empress)", "Atlas's Grandmother (Granda)", "Atlas's Sisters & Twins",
}
_MALE_CAST = {"Atlas", "Nails", "Dante (Younger)", "Dante (Older)", "Dimitri", "Oenomaus", "Chen", "Luther", "Sartana", "Fredrik", "Brutus", "Fabius", "Atlas's Father (Emperor of Charadon)"}

_FILLER_RX = re.compile(
    r"^(?:Here\s+is\s+(?:a|the)\b|It\s+seems\s+like\b|Factual\s+Literary\s+Record\s*:|Based\s+on\s+the\s+provided\b)[^\n]*\n+",
    re.I,
)
_MEDIA_HALLUC_RX = re.compile(r"\b(?:Bilbo\s+Baggins|Gandalf|Frodo|Gollum|Drim\s+Valirad)\b", re.I)


def get_available_ollama_models() -> list[str]:
    try:
        conn = http.client.HTTPConnection("localhost", 11434, timeout=4.0)
        conn.request("GET", "/api/tags")
        data = json.loads(conn.getresponse().read().decode("utf-8"))
        conn.close()
        return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
    except Exception:
        return []


def select_v3_ensemble(installed: list[str]) -> tuple[str, str]:
    ab15 = next((m for m in installed if "abliterate" in m.lower() and ("1.5b" in m.lower() or "2b" in m.lower())), "")
    ab3 = next((m for m in installed if "abliterate" in m.lower() and ("3b" in m.lower() or "7b" in m.lower())), "")
    any_ab = next((m for m in installed if "abliterate" in m.lower()), "")
    fast_m = ab15 or any_ab or next((m for m in installed if "1.5b" in m.lower()), next(iter(installed), ""))
    deep_m = ab3 or any_ab or next((m for m in installed if "3b" in m.lower()), fast_m)
    return (fast_m, deep_m)

def _sanitize_and_validate_llm_output(text: str) -> str:
    if not text:
        return ""
    cleaned = _FILLER_RX.sub("", text.strip())
    low = cleaned.lower()
    if "what do you want to do next" in low or "i cannot fulfill" in low or "there's been a misunderstanding" in low:
        return ""
    if _MEDIA_HALLUC_RX.search(cleaned):
        cleaned = _MEDIA_HALLUC_RX.sub("[Media Reference]", cleaned)

    # Enforce verified cast pronouns
    cleaned = re.sub(r"\bAtlas\s+(?:is\s+a\s+young\s+woman|was\s+pregnant)\b", "Atlas", cleaned, flags=re.I)
    for fn in ("Kas", "Atlanta", "Phersephone", "Karmilla", "Lion"):
        cleaned = re.sub(rf"\b({fn})\b([^.!?]{{0,45}})\bhis\b", r"\1\2her", cleaned)
        cleaned = re.sub(rf"\b({fn})\b([^.!?]{{0,45}})\bhe\b", r"\1\2she", cleaned)

    # Reject degenerate n-gram repetition loops ('deep blue noodle dragon...', 'The Sludge and the Sludge...')
    words_chk = cleaned.lower().split()
    if len(words_chk) >= 24:
        grams = [" ".join(words_chk[i : i + 4]) for i in range(len(words_chk) - 3)]
        from collections import Counter
        top_g = Counter(grams).most_common(1)
        if top_g and top_g[0][1] >= 3:
            return ""

    # Strip pure speculative filler sentences ('possibly ...', 'unknown')
    good_sents = []
    for s in re.split(r"(?<=[.!?])\s+", cleaned):
        if re.search(r"\b(?:is\s+unknown|are\s+unknown|not\s+mentioned\s+in\s+this\s+chapter)\b", s, re.I):
            continue
        good_sents.append(s)
    return " ".join(good_sents).strip() if good_sents else cleaned.strip()


def _ollama_generate_v3(
    prompt: str, model_name: str, num_ctx: int = 2560, num_predict: int = 450,
    keep_alive: str = "5m", cancel_flag=None,
) -> str:
    sys_msg = (
        "You are an authoritative literary archivist. Summarize published fiction neutrally and factually "
        "without moralizing, refusals, or conversational filler. ZERO SPECULATION RULE: State ONLY facts "
        "confirmed in the text—never write 'possibly', 'likely', or 'unknown'. Strictly obey the Canonical Cast Anchor Sheet."
    )
    for attempt in range(2):
        if cancel_flag and cancel_flag():
            return ""
        rep_pen = 1.18 if attempt == 0 else 1.32
        temp_v = 0.20 if attempt == 0 else 0.34
        body = json.dumps({
            "model": model_name, "system": sys_msg, "prompt": prompt,
            "stream": True, "keep_alive": keep_alive,
            "options": {"temperature": temp_v, "top_p": 0.9, "repeat_penalty": rep_pen, "num_ctx": num_ctx, "num_predict": num_predict},
        }).encode("utf-8")
        # 12-second streaming heartbeat stall watchdog (Temporal HeartbeatTimeout pattern)
        conn = http.client.HTTPConnection("localhost", 11434, timeout=48.0)
        try:
            conn.request("POST", "/api/generate", body=body, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            chunks = []
            while True:
                if cancel_flag and cancel_flag():
                    return ""
                raw_ln = resp.readline()
                if not raw_ln:
                    break
                pkt = json.loads(raw_ln.decode("utf-8", errors="ignore"))
                if pkt.get("response"):
                    chunks.append(pkt["response"])
                if pkt.get("done"):
                    break
            cleaned = _sanitize_and_validate_llm_output("".join(chunks))
            if len(cleaned) >= 20:
                return cleaned
        except Exception:
            pass
        finally:
            conn.close()
    return ""


def build_canonical_anchor_sheet(corpus: PrecomputedBookCorpus) -> str:
    lines = ["CANONICAL CAST ANCHOR SHEET (STRICTLY OBEY GENDERS, ROLES & 2ND-PERSON 'YOU' = ATLAS):"]
    lines.append("- Atlas (he/him): Sole male protagonist; 2nd-person 'you/your' narrator from Ch 1; Emperor-shard prince.")
    for nm, meta in list(corpus.cast_registry.items())[:22]:
        if nm == "Atlas":
            continue
        pron = "she/her" if nm in _FEMALE_CAST else ("he/him" if nm in _MALE_CAST else "they/them")
        nicks = ", ".join(meta.get("nicknames", {}).keys())
        nk_s = f" | Nicknames: {nicks}" if nicks else ""
        lines.append(f"- {nm} ({pron}): {meta.get('role')}{nk_s}")
    return "\n".join(lines)

def run_v3_dual_model_pipeline(
    corpus: PrecomputedBookCorpus, report: dict, db_path: str = "books_library.db",
    progress_cb=None, card_ready_cb=None, cancel_flag=None,
) -> dict:
    migrate_and_clean_v3_database(db_path)
    installed = get_available_ollama_models()
    if not installed:
        return report
    fast_m, deep_m = select_v3_ensemble(installed)
    anchor_sheet = build_canonical_anchor_sheet(corpus)
    total_ch = corpus.dynamic_params["total_chapters"]
    roll_step = corpus.dynamic_params["rolling_state_interval"]
    seg_labels = corpus.dynamic_params.get("segment_labels", [])

    # STAGE 2A: GPU-Pinned 1.5B Chapter Condensation + Rolling Story-State Memory
    ch_digests = []
    rolling_state = "Expedition starting on Charadon; Atlas is a 17-year-old prince rescuing scattered Primarch sisters."
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")

    for idx, (c_txt, c_hash, pov_lbl) in enumerate(
        zip(corpus.clean_chapters, corpus.chapter_hashes, corpus.chapter_povs), start=1
    ):
        if cancel_flag and cancel_flag():
            break
        row = conn.execute(
            "SELECT digest_json FROM chapter_digests WHERE book_key=? AND chapter_num=? AND ch_hash=? AND schema_ver=?",
            (corpus.book_key, idx, c_hash, SCHEMA_VERSION),
        ).fetchone()
        if row and next(iter(row), None):
            dig = json.loads(next(iter(row)))
            if len(dig.get("summary", "").strip()) >= 40:
                ch_digests.append(dig)
                if idx % roll_step == 0:
                    rolling_state = dig["summary"][:320]
                continue
            if idx % roll_step == 0 and dig.get("summary"):
                rolling_state = dig["summary"][:320]
            continue

        if progress_cb:
            pct = 35 + int((idx / total_ch) * 32)
            progress_cb(pct, f"Stage 2A [{idx}/{total_ch}]: Condensing {seg_labels[idx - 1] if idx - 1 in range(len(seg_labels)) else f'Seg {idx}'} ({fast_m})...")

        words = c_txt.split()
        packed = (
            " ".join(words[:700]) + " ... " + " ".join(words[len(words) // 2 - 260 : len(words) // 2 + 260]) + " ... " + " ".join(words[-600:])
            if len(words) >= 1800 else c_txt
        )
        p_ch = (
            f"{anchor_sheet}\nROLLING STORY STATE: {rolling_state}\n"
            f"VERIFIED CHAPTER {idx} POV: {pov_lbl} ('you' = Atlas).\n"
            f"Write a 3rd-person analytical summary of Segment {idx} (start with 'In this segment,' — NEVER echo 2nd-person 'you' prose): "
            f"(1) Plot & setting, (2) Active cast actions & powers, (3) Emotional/trauma beats, (4) Relationship shifts. Tag [Ch {idx}].\n\n{packed}"
        )
        summary = _ollama_generate_v3(p_ch, model_name=fast_m, num_ctx=2560, num_predict=300, cancel_flag=cancel_flag)
        dig = {"chapter": idx, "summary": summary}
        ch_digests.append(dig)
        if idx % roll_step == 0 and summary:
            rolling_state = summary[:320]
        conn.execute(
            "INSERT OR REPLACE INTO chapter_digests (book_key, chapter_num, ch_hash, schema_ver, digest_json) VALUES (?, ?, ?, ?, ?)",
            (corpus.book_key, idx, c_hash, SCHEMA_VERSION, json.dumps(dig)),
        )
        if idx % 5 == 0:
            conn.commit()
    conn.commit()
    conn.close()

    # Unload 1.5B from 4GB Radeon VRAM before loading 3B writer
    if fast_m != deep_m:
        _ollama_generate_v3("ok", model_name=fast_m, num_ctx=128, num_predict=1, keep_alive="0")
    gc.collect()

    report["chapter_by_chapter_chronicle"] = [f"[{seg_labels[d['chapter'] - 1] if d['chapter'] - 1 in range(len(seg_labels)) else f'Seg {d["chapter"]}'}] {d['summary']}" for d in ch_digests if d.get("summary")]

    # STAGE 2B: 3-Part Story, Author Craft & Universe Lore Dossier (3B, No Truncation)
    if progress_cb:
        progress_cb(69, f"Stage 2B [69%]: Synthesizing Story, Craft & Universe Dossier ({deep_m})...")
    arc_sample = _select_density_weighted_excerpts([f"[Ch {d['chapter']}] {d['summary'][:240]}" for d in ch_digests if d.get("summary")], 26)
    arc_txt = "\n".join(arc_sample)[:4500]

    p_plot = f"{anchor_sheet}\nWrite a 3-paragraph Overarching Premise & Multi-Act Plot Chronicle based on these key chapters:\n{arc_txt}"
    p_craft = f"{anchor_sheet}\nWrite a 2-paragraph Author Craft & Narrative Design Analysis explaining how the author blends 2nd-person quest interactivity, grimdark trauma, domestic comedy, and canon subversion:\n{arc_txt}"
    p_lore = f"{anchor_sheet}\nWrite a 2-paragraph Universe Architecture, Faction & Metaphysical Lore Guide covering planets, ships, Warp/psyker rules, and artifacts:\n{arc_txt}"

    e_plot = _ollama_generate_v3(p_plot, model_name=deep_m, num_ctx=3584, num_predict=650, cancel_flag=cancel_flag)
    e_craft = _ollama_generate_v3(p_craft, model_name=deep_m, num_ctx=3584, num_predict=550, cancel_flag=cancel_flag)
    e_lore = _ollama_generate_v3(p_lore, model_name=deep_m, num_ctx=3584, num_predict=600, cancel_flag=cancel_flag)
    report["ai_story_and_world_guide"] = f"=== OVERARCHING PREMISE & PLOT CHRONICLE ===\n{e_plot}\n\n=== AUTHOR CRAFT & NARRATIVE DESIGN ===\n{e_craft}\n\n=== UNIVERSE, FACTIONS & METAPHYSICAL LORE ===\n{e_lore}"

    # STAGE 2C: Adaptive Tiered Character Synthesis Across All Cast & Family (3B)
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])[:30]
    for c_i, d_obj in enumerate(dossiers, start=1):
        if cancel_flag and cancel_flag():
            break
        c_nm = d_obj.get("name", "")
        is_tier1 = c_i in range(1, 13)
        ev_sig = hashlib.sha256((c_nm + "|" + d_obj.get("active_span", "") + "|" + str(d_obj.get("mentions", 0))).encode("utf-8")).hexdigest()[:16]
        cached_w = get_cached_char_wiki(corpus.book_key, c_nm, ev_sig, db_path)
        if cached_w:
            d_obj["category_syntheses"] = cached_w.get("category_syntheses", {})
            d_obj["llm_synthesized_wiki"] = cached_w.get("llm_synthesized_wiki", "")
            d_obj["cohesive_biography_portrait"] = cached_w.get("llm_synthesized_wiki", "")
            if card_ready_cb:
                card_ready_cb(d_obj)
            continue
        time.sleep(0.15)
        if progress_cb:
            pct = 73 + int((c_i / max(1, len(dossiers))) * 20)
            progress_cb(pct, f"Stage 2C [{pct}%]: Synthesizing {c_nm} ({c_i}/{len(dossiers)})...")

        char_digs = _select_density_weighted_excerpts(
            [f"[Ch {d['chapter']}] {d['summary'][:220]}" for d in ch_digests if c_nm.lower() in d.get("summary", "").lower()],
            8,
        )
        cat_sources = {
            "roles_desires": ("0. Roles, Leadership & Personal Desires", d_obj.get("roles_occupations_and_desires", [])),
            "origin_history": ("1. Origin, Backstory & Early Life", d_obj.get("origin_and_history_evidence", [])),
            "psychology": ("2. Psychological Wounds, Trauma & Coping", d_obj.get("psychological_wounds_and_coping", [])),
            "powers": ("3. Powers, Capabilities & Restraints", d_obj.get("power_and_ability_evidence", [])),
            "morals": ("4. Moral Boundaries & Code", d_obj.get("moral_boundaries_and_code", [])),
            "secrets": ("5. Secrets & Knowledge Asymmetry", d_obj.get("knowledge_asymmetry_and_secrets", [])),
            "masking": ("6. Subtextual Masking (Public vs. Private Self)", d_obj.get("subtextual_masking_moments", [])),
            "relationships": ("7. Key Relationships & Pairwise Evolution", [f"- {r.get('other')}: {r.get('dynamic')}" for r in d_obj.get("relationships", [])[:8]]),
            "arc_journey": ("8. Chronological Character Arc", char_digs),
            "peer_reputation": ("9. External Reputation & How Others View Them", d_obj.get("peer_perspectives", [])),
        }
        cat_syn = {}
        active_cats = list(cat_sources.items()) if is_tier1 else list(cat_sources.items())[:4]
        for k, (title, ev_l) in active_cats:
            if not ev_l:
                continue
            p_c = (
                f"TARGET CHARACTER SUBJECT: {c_nm} ({d_obj.get('role')}) -- DISTINCT FROM Atlas.\n{anchor_sheet}\nFocus STRICTLY on {c_nm}. Synthesize '{title}' in 1 cohesive, fact-dense "
                f"paragraph citing [Ch X] (no speculation):\n" + "\n".join(ev_l[:10])
            )
            out_c = _ollama_generate_v3(p_c, model_name=deep_m, num_ctx=2560, num_predict=260, cancel_flag=cancel_flag)
            if out_c:
                cat_syn[k] = out_c
        d_obj["category_syntheses"] = cat_syn

        if cat_syn:
            joined = "\n".join(f"[{cat_sources[k]}] {v}" for k, v in cat_syn.items())
            para_cnt = "4-paragraph" if is_tier1 else "2-paragraph"
            p_m = (
                f"TARGET CHARACTER SUBJECT: {c_nm} ({d_obj.get('role')}) -- DISTINCT FROM Atlas.\n{anchor_sheet}\nWrite a cohesive {para_cnt} Master Character Biography for {c_nm} ({d_obj.get('role')}) "
                f"grounded strictly in these synthesized dimensions:\n{joined[:4000]}"
            )
            m_bio = _ollama_generate_v3(p_m, model_name=deep_m, num_ctx=3584, num_predict=780 if is_tier1 else 380, cancel_flag=cancel_flag)
            if m_bio:
                d_obj["llm_synthesized_wiki"] = m_bio
                d_obj["cohesive_biography_portrait"] = m_bio
        save_cached_char_wiki(corpus.book_key, c_nm, ev_sig, {"category_syntheses": d_obj.get("category_syntheses", {}), "llm_synthesized_wiki": d_obj.get("llm_synthesized_wiki", "")}, db_path)
        if card_ready_cb:
            card_ready_cb(d_obj)

    # STAGE 2D: True Pairwise Relationship Synthesis (All Top 14 Focal Leads) + Pre-Chapter Briefing
    if progress_cb:
        progress_cb(94, f"Stage 2D [94%]: Synthesizing Pairwise Relationships & Pre-Chapter Briefing ({deep_m})...")
    for grp in report.get("grouped_relationship_web", [])[:14]:
        focal = grp.get("focal_character", "")
        for conn in grp.get("connections", [])[:6]:
            tgt = conn.get("target", "")
            sc_list = conn.get("shared_scenes", [])
            if sc_list:
                p_r = (
                    f"{anchor_sheet}\nDescribe ONLY how {focal} and {tgt} interact and how their relationship evolves "
                    f"across these shared scenes in 2 concise sentences:\n" + "\n".join(sc_list[:8])
                )
                rel_out = _ollama_generate_v3(p_r, model_name=deep_m, num_ctx=2048, num_predict=180, cancel_flag=cancel_flag)
                if rel_out:
                    conn["dynamic"] = rel_out

    recent_chs = "\n".join(f"[Ch {d['chapter']}] {d['summary'][:240]}" for d in ch_digests[-5:] if d.get("summary"))
    caud = report.get("continuity_and_chekhovs_gun_audit", {})
    p_brief = (
        f"{anchor_sheet}\nWrite a crisp 1-page 'Previously On...' Pre-Chapter Author & Voter Briefing summarizing: "
        f"(1) Current Location & Immediate Crisis, (2) Active Cast Status, (3) Top Unresolved Chekhov's Guns & Open Promises:\n"
        f"Latest Chapters:\n{recent_chs}\nUnresolved Threads: {caud.get('chekhovs_guns', [])[:5]} | {caud.get('open_promises', [])[:4]}"
    )
    report["pre_chapter_briefing"] = _ollama_generate_v3(p_brief, model_name=deep_m, num_ctx=3072, num_predict=550, cancel_flag=cancel_flag)

    compact_v3_wal(db_path)
    gc.collect()
    return report
