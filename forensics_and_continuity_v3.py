import re
from collections import Counter, defaultdict
from corpus_engine import PrecomputedBookCorpus, SentenceRecord

_CAT_PATTERNS = {
    "roles_occupations_and_desires": re.compile(
        r"\b(?:prince|admiral|captain|knight|leader|ruler|command\w*|hope\w*|wish\w*|want\w*|dream\w*|goal\w*|plan\w*|protect\w*|rescue\w*)\b",
        re.I,
    ),
    "origin_and_history_evidence": re.compile(
        r"\b(?:born|past\s+life|homeworld|family|sister\w*|father|mother|grandm\w*|empire|rescued|captured|prison|slave\w*|origin|childhood)\b",
        re.I,
    ),
    "psychological_wounds_and_coping": re.compile(
        r"\b(?:trauma|scar\w*|tear\w*|cry\w*|bawling|nightmare\w*|panic|anxiet\w*|fear\w*|afraid|trembl\w*|numb|suppress\w*|mask\w*|flinch\w*|alone|isolated|pain|hurt)\b",
        re.I,
    ),
    "power_and_ability_evidence": re.compile(
        r"\b(?:psyker|warp|webway|lightning|telepath\w*|vision\w*|foresight|armor|sword|gauntlet\w*|shadow\w*|wings?|shield\w*|banish\w*|acid\w*|power\w*|aura)\b",
        re.I,
    ),
    "moral_boundaries_and_code": re.compile(
        r"\b(?:protect\w*|save\w*|spare\w*|forgiv\w*|mercy|refus\w*|never|won't\s+leave|principle\w*|honest\w*|shield\w*|defend\w*|consent)\b",
        re.I,
    ),
    "knowledge_asymmetry_and_secrets": re.compile(
        r"\b(?:canon|past\s+life|future|timeline|secret\w*|unaware|doesn't\s+know|didn't\s+know|conceal\w*|hide|hiding|wiki|lore|prophec\w*)\b",
        re.I,
    ),
}

_ACTION_VERB_RX = re.compile(
    r"\b(shielded|protected|rescued|saved|hugged|tackled|healed|trained|warned|attacked|struck|comforted|teased|scolded|guided|carried|assisted)\b",
    re.I,
)

_VESSEL_INST_RX = re.compile(
    r"\b(Flagship|Skyfall|The\s+Order|Knights\s+of\s+Lupus|Sisterhood|Death\s+Guard|Lamenters|Blood\s+Angels|Sanguinary\s+Guard|Ordos|Administratum|Mechanicus|Guild)\b",
    re.I,
)
_ARTIFACT_LORE_RX = re.compile(
    r"\b(Nova\s+Cannon|Gellar\s+Field|Pharos|Soulstone\w*|Spirit\s+Stone\w*|STC\s+database|Astronomicon|Gene-?seed|Sea\s+of\s+Souls|Immaterium|Materium|Eye\s+of\s+Terror|Tainted\s+Grimoire)\b",
    re.I,
)

def _expand_scene_beat(ch_sents: list[SentenceRecord], idx: int, target_name: str, max_chars: int) -> str:
    """Expands dynamically across contiguous conversation/action turns without crossing scene_id dividers."""
    anchor = ch_sents[idx]
    cur_scene = anchor.scene_id
    w_s = idx
    while w_s >= 1 and (idx - w_s) in range(1, 4):
        prev_s = ch_sents[w_s - 1]
        if prev_s.scene_id != cur_scene:
            break
        if target_name in prev_s.entities or prev_s.stream == "dialogue":
            w_s -= 1
        else:
            break

    w_e = idx + 1
    while w_e in range(len(ch_sents)) and (w_e - w_s) in range(1, 10):
        nxt_s = ch_sents[w_e]
        if nxt_s.scene_id != cur_scene:
            break
        if target_name in nxt_s.entities or nxt_s.stream == "dialogue":
            w_e += 1
        else:
            break

    text = " ".join(s.text for s in ch_sents[w_s:w_e])
    if len(text) >= max_chars:
        text = text[: max_chars - 3] + "..."
    return f"[Ch {anchor.chapter_idx}] {text}"


def _select_density_weighted_excerpts(items: list[str], k: int) -> list[str]:
    """Selects k excerpts evenly spanning debut, peak-density arcs, and latest chapters."""
    if len(items) in range(0, k + 1):
        return items
    step = len(items) / float(k)
    chosen = []
    for i in range(k):
        pick = items[min(len(items) - 1, int(i * step))]
        if pick not in chosen:
            chosen.append(pick)
    if items[-1] not in chosen:
        chosen[-1] = items[-1]
    return chosen


def extract_full_book_cast_dossiers(corpus: PrecomputedBookCorpus) -> list[dict]:
    """Builds subject-isolated, scene-bounded 10-category dossiers for all cast, family & variants."""
    total_ch = corpus.dynamic_params["total_chapters"]
    sample_k = corpus.dynamic_params["sample_k_per_category"]
    max_chars = corpus.dynamic_params["max_scene_chars"]

    by_ch: dict[int, list[SentenceRecord]] = defaultdict(list)
    for sr in corpus.sentences:
        by_ch[sr.chapter_idx].append(sr)

    dossiers = []
    for name, meta in corpus.cast_registry.items():
        ch_pres = meta.get("chapters_present", [])
        if not ch_pres and not name.startswith("Atlas"):
            continue
        raw_cat_hits: dict[str, list[str]] = defaultdict(list)
        mask_hits: list[str] = []
        peer_views: list[str] = []
        seen_ch_per_cat: dict[str, set[int]] = defaultdict(set)

        for sr in corpus.sentences:
            if sr.is_negated_or_hypothetical or sr.is_media_recap:
                continue
            is_subject = (sr.speaker == name) or (
                name in sr.entities and (sr.entities.index(name) == 0 or name == "Atlas")
            )
            if not is_subject:
                if name in sr.entities and sr.speaker != name and sr.chapter_idx not in seen_ch_per_cat["peer"]:
                    seen_ch_per_cat["peer"].add(sr.chapter_idx)
                    peer_views.append(f"[Ch {sr.chapter_idx}] (Via {sr.speaker}) {sr.text}")
                continue

            ch_list = by_ch[sr.chapter_idx]
            for k, rx in _CAT_PATTERNS.items():
                if sr.chapter_idx not in seen_ch_per_cat[k] and rx.search(sr.text):
                    seen_ch_per_cat[k].add(sr.chapter_idx)
                    raw_cat_hits[k].append(_expand_scene_beat(ch_list, sr.sent_idx, name, max_chars))

            if sr.chapter_idx not in seen_ch_per_cat["mask"] and sr.stream == "dialogue":
                beat = _expand_scene_beat(ch_list, sr.sent_idx, name, max_chars)
                is_threat_or_rough = re.search(
                    r"\b(?:idiot\w*|fool|shut\s+up|hmph|snort\w*|glare\w*|mock\w*|bicker\w*|brat\w*|gun|cannon|shoot|stab|snap\w*|chok\w*|punch\w*|kick\w*)\b",
                    beat, re.I,
                )
                is_warm_or_restraint = re.search(
                    r"\b(?:smile\w*|soft\w*|protect\w*|shield\w*|snuggl\w*|cuddle\w*|pat\w*|warm\w*|care\w*|gentle|laugh\w*|giggle\w*|defend\w*|leeway|let\s+him|didn't\s+pull)\b",
                    beat, re.I,
                )
                if is_threat_or_rough and is_warm_or_restraint:
                    seen_ch_per_cat["mask"].add(sr.chapter_idx)
                    mask_hits.append(f"[Habitual Posture / Playful Roughhousing -> Unconscious Trust] {beat}")

        nick_notes = []
        for nk, spk_map in meta.get("nicknames", {}).items():
            spks = ", ".join(f"{s} ({c}x)" for s, c in sorted(spk_map.items(), key=lambda x: x[1], reverse=True)[:4])
            nick_notes.append(f"'{nk}' (used by {spks})")

        d_entry = {
            "name": name,
            "role": meta.get("role", "Supporting Cast"),
            "aliases_and_epithets": nick_notes,
            "active_span": f"Ch {min(ch_pres)}-{max(ch_pres)}" if ch_pres else "Ch 1",
            "chapter_presence_pct": round(len(ch_pres) * 100.0 / total_ch, 1),
            "mentions": sum(1 for sr in corpus.sentences if name in sr.entities),
            "dialogue_turns": meta.get("dialogue_turns", 0),
            "peer_perspectives": _select_density_weighted_excerpts(peer_views, sample_k),
            "subtextual_masking_moments": _select_density_weighted_excerpts(mask_hits, sample_k),
        }
        for k in _CAT_PATTERNS:
            d_entry[k] = _select_density_weighted_excerpts(raw_cat_hits[k], sample_k)
        dossiers.append(d_entry)
    return dossiers

def build_full_book_relationship_graph(corpus: PrecomputedBookCorpus, dossiers: list[dict]) -> tuple[list[dict], list[dict]]:
    """Computes full-book 3-sentence scene co-presence pairs across all top 14 focal leads."""
    pair_scenes: dict[tuple[str, str], list[str]] = defaultdict(list)
    pair_counts: Counter = Counter()

    sents = corpus.sentences
    for i, sr in enumerate(sents):
        if sr.is_media_recap:
            continue
        win_ents = set(sr.entities)
        if i + 1 in range(len(sents)) and sents[i + 1].scene_id == sr.scene_id:
            win_ents.update(sents[i + 1].entities)
        ent_list = sorted(win_ents)
        for a_i in range(len(ent_list)):
            for b_i in range(a_i + 1, len(ent_list)):
                pair = (ent_list[a_i], ent_list[b_i])
                pair_counts[pair] += 1
                if not any(x.startswith(f"[Ch {sr.chapter_idx}]") for x in pair_scenes[pair]):
                    pair_scenes[pair].append(f"[Ch {sr.chapter_idx}] {sr.text}")

    d_map = {d["name"]: d for d in dossiers}
    grouped_web = []
    all_arcs = []
    focal_leads = [d["name"] for d in dossiers[:14]]

    for focal in focal_leads:
        conns = []
        for (a, b), cnt in pair_counts.most_common():
            if focal not in (a, b) or cnt in range(0, 3):
                continue
            other = b if a == focal else a
            if other not in d_map:
                continue
            sampled_sc = _select_density_weighted_excerpts(pair_scenes[(a, b)], 8)
            dyn_preview = f"{cnt} shared scene exchanges across {sampled_sc[0][:90]}..."
            conns.append({
                "target": other,
                "target_role": d_map[other].get("role", "Supporting Cast"),
                "interactions": cnt,
                "shared_scenes": sampled_sc,
                "dynamic": dyn_preview,
            })
            if focal in d_map:
                d_map[focal].setdefault("relationships", []).append({
                    "other": other, "interactions": cnt,
                    "sentiment_shift": f"{cnt}x co-presence", "dynamic": dyn_preview,
                })
            if a == focal:
                all_arcs.append({
                    "pair": f"{a} & {b}", "char_a": a, "char_b": b,
                    "interactions": cnt, "arc_type": "Full-Arc Bond", "dynamic": dyn_preview,
                })
            if len(conns) >= 8:
                break
        if conns:
            grouped_web.append({
                "focal_character": focal,
                "focal_role": d_map[focal].get("role", ""),
                "connections": conns,
            })
    return grouped_web, all_arcs

def build_world_arcs_and_13point_continuity(corpus: PrecomputedBookCorpus, dossiers: list[dict]) -> dict:
    """Builds 3-Tier World Atlas, Named Story Arcs, 2nd-Person Action Triples & 13-Point Continuity Audit."""
    total_ch = corpus.dynamic_params["total_chapters"]
    vanish_gap = corpus.dynamic_params["trailing_vanish_gap"]
    late_cutoff = max(1, total_ch - vanish_gap)

    # 1. 2nd-Person Action Triples
    triples = []
    seen_t = set()
    for sr in corpus.sentences:
        if sr.is_negated_or_hypothetical or sr.is_media_recap or len(sr.entities) in range(0, 2):
            continue
        m = _ACTION_VERB_RX.search(sr.text)
        if m:
            actor = sr.entities[0]
            target = next((e for e in sr.entities[1:] if e != actor), "")
            if actor and target:
                sig = (sr.chapter_idx, actor, m.group(1).lower(), target)
                if sig not in seen_t and len(triples) in range(100):
                    seen_t.add(sig)
                    triples.append({
                        "chapter": sr.chapter_idx, "actor": actor,
                        "action": m.group(1).lower(), "target": target,
                        "evidence": sr.text[:220],
                    })

    # 2. 3-Tier World Atlas & Contiguous Named Story Arcs
    itinerary = []
    named_arcs = []
    last_loc = ""
    arc_start = 1
    for ch_i, locs in enumerate(corpus.chapter_locations, start=1):
        primary_loc = next(iter(locs), last_loc)
        if primary_loc and primary_loc != last_loc:
            if last_loc and (ch_i - arc_start) >= 3:
                named_arcs.append(f"{last_loc} Arc (Ch {arc_start}-{ch_i - 1})")
            itinerary.append({"chapter": ch_i, "location": primary_loc})
            last_loc = primary_loc
            arc_start = ch_i
    if last_loc and (total_ch - arc_start) >= 2:
        named_arcs.append(f"{last_loc} Arc (Ch {arc_start}-{total_ch})")

    vessels_cnt: Counter = Counter()
    artifacts_cnt: Counter = Counter()
    item_chapters: dict[str, list[int]] = defaultdict(list)
    for sr in corpus.sentences:
        if sr.is_media_recap:
            continue
        for m in _VESSEL_INST_RX.finditer(sr.text):
            vessels_cnt[m.group(1).title()] += 1
        for m in _ARTIFACT_LORE_RX.finditer(sr.text):
            tok = m.group(1)
            artifacts_cnt[tok.title()] += 1
            item_chapters[tok.lower()].append(sr.chapter_idx)

    # 3. 13-Point Continuity, Chekhov's Guns, Open Promises, Council Plans & Vanished Cast
    chekhovs_guns = []
    for item_k, chs in sorted(item_chapters.items(), key=lambda x: len(x[1]), reverse=True):
        first_c, last_c = min(chs), max(chs)
        if first_c in range(1, int(total_ch * 0.65)) and last_c in range(1, late_cutoff) and len(chs) >= 2:
            chekhovs_guns.append(
                f"'{item_k.title()}' introduced Ch {first_c}, last seen Ch {last_c} (absent in final {total_ch - late_cutoff} chapters)"
            )

    promise_rx = re.compile(r"\b(?:I\s+promise|you\s+promise|swear\s+to|owe\s+you|agreed\s+to|in\s+exchange|vow\w*)\b", re.I)
    plan_rx = re.compile(r"\b(?:we\s+need\s+to\s+rescue|next\s+target|plan\s+to\s+rescue|voted\s+to|council\s+decided|building\s+a\s+villa)\b", re.I)
    open_promises, council_plans, timeline_cues = [], [], []
    time_rx = re.compile(r"\b(\d+\s+(?:years?|months?|weeks?|days?)\s+(?:later|ago|into)|only\s+seventeen|ten\s+thousand\s+years)\b", re.I)

    for sr in corpus.sentences:
        if sr.is_negated_or_hypothetical or sr.is_media_recap:
            continue
        if promise_rx.search(sr.text) and len(open_promises) in range(16):
            open_promises.append(f"[Ch {sr.chapter_idx}] ({sr.speaker}): {sr.text[:200]}")
        if plan_rx.search(sr.text) and len(council_plans) in range(16):
            council_plans.append(f"[Ch {sr.chapter_idx}] ({sr.speaker}): {sr.text[:200]}")
        tm = time_rx.search(sr.text)
        if tm and len(timeline_cues) in range(16):
            timeline_cues.append(f"[Ch {sr.chapter_idx}] {tm.group(0)} -- {sr.text[:160]}")

    vanished_cast = []
    for d in dossiers:
        m = re.search(r"Ch\s+(\d+)-(\d+)", d.get("active_span", ""))
        if m:
            first_c, last_c = int(m.group(1)), int(m.group(2))
            gap = total_ch - last_c
            if d.get("mentions", 0) >= max(8, total_ch // 20) and gap >= vanish_gap:
                vanished_cast.append(f"{d.get('name')} (Active Ch {first_c}-{last_c}, absent for trailing {gap} chapters)")

    return {
        "action_triples": triples,
        "location_itinerary": itinerary,
        "named_story_arcs": named_arcs,
        "vessels_and_institutions": [{"name": k, "mentions": v} for k, v in vessels_cnt.most_common(15)],
        "artifacts_and_lore": [{"name": k, "mentions": v} for k, v in artifacts_cnt.most_common(15)],
        "continuity_audit": {
            "chekhovs_guns": chekhovs_guns[:14],
            "open_promises": open_promises,
            "council_plans": council_plans,
            "vanished_cast": vanished_cast,
            "timeline_cues": timeline_cues,
            "quarantined_noise_count": len(corpus.quarantined_blocks),
        },
    }
