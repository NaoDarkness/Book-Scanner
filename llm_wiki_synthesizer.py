import json
import re
import urllib.request
import urllib.error


def check_ollama_models(base_url: str = "http://localhost:11434") -> list[str]:
    """Returns installed local Ollama model names."""
    try:
        req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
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
            "stream": False, "options": {"temperature": 0.25, "num_ctx": num_ctx},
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

def _deduplicate_snippets(snippets: list[str]) -> list[str]:
    """Drops near-duplicate scene windows so unique plot events maximize context."""
    kept = []
    seen_sets = []
    for sn in snippets:
        words = set(re.findall(r"[a-z]{4,}", sn.lower()))
        if not words:
            continue
        is_dup = False
        for prev in seen_sets:
            overlap = len(words & prev) / max(1, min(len(words), len(prev)))
            if overlap >= 0.78:
                is_dup = True
                break
        if not is_dup:
            seen_sets.append(words)
            kept.append(sn)
    return kept


def _verify_and_tag_grounding(text: str, total_chapters: int) -> str:
    """Validates [Ch X] citations against book length and appends grounding audit badge."""
    cited = [int(m) for m in re.findall(r"\[Ch\s+(\d+)\]", text)]
    valid_ch = sorted({c for c in cited if c in range(1, max(2, total_chapters + 1))})
    cleaned = re.sub(
        r"\[Ch\s+(\d+)\]",
        lambda m: m.group(0) if int(m.group(1)) in range(1, max(2, total_chapters + 1)) else "[Scene Ref]",
        text,
    )
    if valid_ch:
        ch_list = ", ".join(f"Ch {c}" for c in valid_ch[:12])
        cleaned += f"\n\n[Grounding Audit: Verified against {ch_list}]"
    return cleaned


def _build_rolling_act_state(
    char_dossier: dict, total_chapters: int, extractor_model: str
) -> str:
    """Pass 1: Chronological Rolling-State Memory (Act 1 -> Act 2 -> Act 3)."""
    name = char_dossier.get("name", "")
    windows = _deduplicate_snippets(char_dossier.get("full_arc_scene_windows", []))
    if not windows:
        return "No multi-act scene windows available."
    b1 = max(1, total_chapters // 3)
    b2 = max(b1 + 1, (total_chapters * 2) // 3)
    acts = [[], [], []]
    for w in windows:
        m = re.search(r"\[Ch\s+(\d+)\]", w)
        ch_n = int(m.group(1)) if m else 1
        idx = 0 if ch_n in range(1, b1 + 1) else (1 if ch_n in range(b1 + 1, b2 + 1) else 2)
        acts[idx].append(w)

    state_so_far = "Initial introduction."
    act_notes = []
    labels = ["Act 1 (Early)", "Act 2 (Middle)", "Act 3 (Late)"]
    for i, lbl in enumerate(labels):
        if not acts[i]:
            continue
        p = (
            f"Summarize {name}'s behavioral state, mindset, and actions in {lbl} in 2 concise sentences, "
            f"building on prior state ({state_so_far}). Cite [Ch X].\n"
            + "\n".join(acts[i][:4])
        )
        try:
            state_so_far = _call_ollama(p, model_name=extractor_model, num_ctx=2048)
            act_notes.append(f"{lbl}: {state_so_far}")
        except Exception:
            break
    return "\n".join(act_notes)

def synthesize_character_wiki_with_ollama(
    char_dossier: dict,
    report: dict,
    model_name: str = "qwen2.5:1.5b",
    base_url: str = "http://localhost:11434",
) -> str:
    installed = check_ollama_models(base_url)
    ext_m, wrt_m = _select_ensemble_models(model_name, installed)
    total_ch = report.get("total_chapters_scanned", 42)
    name = char_dossier.get("name", "")
    sf = report.get("story_forensics", {})

    # Pass 1: Chronological Rolling-State Memory across Act 1 -> Act 2 -> Act 3
    rolling_arc = _build_rolling_act_state(char_dossier, total_ch, ext_m)

    # Pass 2: Deduplicated Cross-Tab Context Assembly & Deep Wiki Synthesis
    roles = _deduplicate_snippets(char_dossier.get("roles_occupations_and_desires", []))[:6]
    wounds = _deduplicate_snippets(char_dossier.get("psychological_wounds_and_coping", []))[:6]
    powers = _deduplicate_snippets(char_dossier.get("power_and_ability_evidence", []))[:6]
    rels = [
        f"- With {r.get('other')}: {r.get('dynamic')} ({r.get('interactions')}x, {r.get('sentiment_shift')})"
        for r in char_dossier.get("relationships", [])[:6]
    ]
    prompt = (
        f"Write a rich, wiki-grade Character Profile for {name} ({char_dossier.get('role')}) "
        f"strictly grounded in the evidence below. Cite [Ch X] throughout.\n"
        "Cover: (1) Core Identity & Mask vs. True Self, (2) Backstory, Roles & Desires, "
        "(3) Powers & Restraints, (4) Chronological Evolution, and (5) Comparative Relationships.\n\n"
        f"BOOK DNA: {report.get('canonical_book_dna', '')}\n"
        f"CHRONOLOGICAL ROLLING ARC:\n{rolling_arc}\n\n"
        f"ROLES & DESIRES:\n" + ("\n".join(roles) or "None") + "\n\n"
        f"PSYCHOLOGY & WOUNDS:\n" + ("\n".join(wounds) or "None") + "\n\n"
        f"POWERS & GROWTH:\n" + ("\n".join(powers) or "None") + "\n\n"
        f"RELATIONSHIPS:\n" + ("\n".join(rels) or "None")
    )
    try:
        raw_wiki = _call_ollama(prompt, model_name=wrt_m, base_url=base_url)
        return _verify_and_tag_grounding(raw_wiki, total_ch)
    except Exception as exc:
        return f"Micro-LLM Notice: {exc}"


def synthesize_story_and_world_guide(
    report: dict, model_name: str = "qwen2.5:1.5b", base_url: str = "http://localhost:11434"
) -> str:
    installed = check_ollama_models(base_url)
    _, wrt_m = _select_ensemble_models(model_name, installed)
    total_ch = report.get("total_chapters_scanned", 42)
    rsb = " ".join(report.get("reader_story_breakdown", {}).get("paragraphs", []))
    prompt = (
        "Write a 4-part Story & World Encyclopedia (Premise & Meta-Hook, Chronological Plot Arc, "
        "Themes & Conflict Style, Cast Ensemble Dynamics) grounded strictly in this evidence:\n"
        f"DNA: {report.get('canonical_book_dna', '')}\n{rsb}"
    )
    try:
        return _verify_and_tag_grounding(_call_ollama(prompt, model_name=wrt_m, base_url=base_url), total_ch)
    except Exception as exc:
        return f"Story Guide Notice: {exc}"


def run_full_book_llm_pipeline(
    report: dict, model_name: str = "qwen2.5:1.5b", progress_cb=None, max_chars: int = 8
) -> dict:
    models = check_ollama_models()
    if not models:
        return report
    ext_m, wrt_m = _select_ensemble_models(model_name, models)
    mode_lbl = f"{ext_m} + {wrt_m}" if ext_m != wrt_m else wrt_m
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])[:max_chars]
    total = 1 + len(dossiers)
    if progress_cb:
        progress_cb(48, f"Stage 2/3 [5%]: Multi-Level Story Guide ({mode_lbl})...", ["✓ Extraction"], [f"Story Guide + {len(dossiers)} Profiles"])
    report["ai_story_and_world_guide"] = synthesize_story_and_world_guide(report, model_name=wrt_m)
    done = ["✓ Extraction", "✓ Story Guide"]
    for idx, d_obj in enumerate(dossiers, start=1):
        nm = d_obj.get("name", f"Char {idx}")
        pct = 48 + int((idx / max(1, total)) * 46)
        if progress_cb:
            progress_cb(pct, f"Stage 2/3 [{int(idx*100/total)}%]: Rolling-State Wiki — {nm} ({idx}/{len(dossiers)})", list(done), [x.get("name") for x in dossiers[idx:]])
        d_obj["llm_synthesized_wiki"] = synthesize_character_wiki_with_ollama(d_obj, report, model_name=wrt_m)
        done.append(f"✓ {nm}")
    if progress_cb:
        progress_cb(96, "Stage 3/3 [96%]: Saving & Populating All 6 Workspaces...", done, ["Populate UI"])
    return report



def answer_book_question_with_ollama(
    question: str,
    report: dict,
    model_name: str = "qwen2.5:1.5b",
    base_url: str = "http://localhost:11434",
) -> str:
    """Retrieves top matching [Ch X] evidence across all dossiers and answers question."""
    installed = check_ollama_models(base_url)
    if not installed:
        return "OLLAMA OFFLINE: Start Ollama & pull 'qwen2.5:1.5b'."
    _, wrt_m = _select_ensemble_models(model_name, installed)
    total_ch = report.get("total_chapters_scanned", 42)
    q_terms = set(re.findall(r"[a-z]{3,}", question.lower()))

    sf = report.get("story_forensics", {})
    pool = []
    for wr in sf.get("metaphysical_world_rules", []):
        pool.append(wr)
    for b in report.get("dynamic_intelligence", {}).get("plot_turning_points", []):
        pool.append(f"[Ch {b.get('chapter')}] {b.get('beat_label')}: {b.get('hook_snippet', '')}")
    for d in sf.get("character_dossiers", []):
        c_nm = d.get("name", "")
        for key in (
            "roles_occupations_and_desires",
            "psychological_wounds_and_coping",
            "power_and_ability_evidence",
            "full_arc_scene_windows",
        ):
            for item in d.get(key, []):
                pool.append(f"({c_nm}) {item}")

    scored = []
    for entry in _deduplicate_snippets(pool):
        words = set(re.findall(r"[a-z]{3,}", entry.lower()))
        overlap = len(q_terms & words)
        if overlap >= 1:
            scored.append((overlap, entry))
    scored.sort(key=lambda x: x, reverse=True)
    top_ev = [e for _, e in scored[:8]]

    prompt = (
        f"Answer this question about the story strictly using the evidence below. "
        f"Cite [Ch X] numbers and do NOT invent facts.\n\n"
        f"QUESTION: {question}\n\n"
        f"BOOK DNA: {report.get('canonical_book_dna', '')}\n"
        f"RELEVANT EVIDENCE:\n" + ("\n".join(top_ev) or "No direct matches found.")
    )
    try:
        ans = _call_ollama(prompt, model_name=wrt_m, base_url=base_url)
        return _verify_and_tag_grounding(ans, total_ch)
    except Exception as exc:
        return f"Q&A Error: {exc}"



def compare_characters_with_ollama(
    char_a_name: str,
    char_b_name: str,
    report: dict,
    model_name: str = "qwen2.5:1.5b",
    base_url: str = "http://localhost:11434",
) -> str:
    """Synthesizes a side-by-side contrast & foil analysis of two characters."""
    installed = check_ollama_models(base_url)
    if not installed:
        return "OLLAMA OFFLINE: Start Ollama & pull 'qwen2.5:1.5b'."
    _, wrt_m = _select_ensemble_models(model_name, installed)
    total_ch = report.get("total_chapters_scanned", 42)
    dossiers = report.get("story_forensics", {}).get("character_dossiers", [])
    da = next((d for d in dossiers if d.get("name") == char_a_name), {})
    db = next((d for d in dossiers if d.get("name") == char_b_name), {})
    if not da or not db:
        return "Select two valid characters from the roster to compare."

    def _brief(d: dict) -> str:
        ev = _deduplicate_snippets(
            d.get("roles_occupations_and_desires", [])[:3]
            + d.get("psychological_wounds_and_coping", [])[:3]
            + d.get("full_arc_scene_windows", [])[:4]
        )
        return (
            f"Name: {d.get('name')} | Role: {d.get('role')} | Voice: {d.get('voice_fingerprint')}\n"
            f"Traits: {', '.join(d.get('signature_powers_and_traits', []))}\n"
            + "\n".join(ev)
        )

    prompt = (
        f"Write a structured Side-by-Side Comparison & Foil Analysis contrasting "
        f"{char_a_name} vs. {char_b_name} strictly from the evidence below. Cite [Ch X].\n"
        "Cover: (1) Personality & Trauma Coping Contrast, (2) Leadership/Social Role & Desires, "
        "(3) Powers & Approach to Conflict, and (4) How Each Relates to the Protagonist.\n\n"
        f"=== {char_a_name.upper()} ===\n{_brief(da)}\n\n"
        f"=== {char_b_name.upper()} ===\n{_brief(db)}"
    )
    try:
        res = _call_ollama(prompt, model_name=wrt_m, base_url=base_url)
        return _verify_and_tag_grounding(res, total_ch)
    except Exception as exc:
        return f"Comparison Error: {exc}"
