import re
from collections import Counter
import numpy as np


SCENE_BREAK_RX = re.compile(
    r"(?:\n\s*(?:\*{3,}|-{3,}|={3,}|~{3,}|•\s*•\s*•)\s*\n|"
    r"(?=\b(?:POV\s*:|From\s+(?:the\s+)?[A-Z][a-z]{2,16}(?:'s)?\s+(?:eyes|POV|perspective)|\[[A-Z][a-z]{2,16}\s+POV\])))"
)


def build_character_signatures(
    chapters: list[str], cast_names: list[str], model
) -> dict:
    """Builds a MiniLM semantic signature vector for each character from known scenes."""
    if not model or len(cast_names) < 2:
        return {}
    char_snippets = {n: [] for n in cast_names}
    for ch in chapters:
        for para in ch.split("\n"):
            if len(para.split()) < 25:
                continue
            hits = [n for n in cast_names if re.search(rf"\b{re.escape(n)}\b", para)]
            if len(hits) == 1 and len(char_snippets[hits[0]]) < 12:
                char_snippets[hits[0]].append(para[:600])

    sigs = {}
    for n, snips in char_snippets.items():
        if len(snips) >= 2:
            vecs = model.encode(snips, normalize_embeddings=True)
            mv = np.mean(vecs, axis=0)
            sigs[n] = mv / max(1e-8, float(np.linalg.norm(mv)))
    return sigs


def segment_chapter_povs(
    chapter_text: str,
    lead_char: str,
    cast_names: list[str],
    book_is_2nd: bool = False,
    model=None,
    char_sigs: dict | None = None
) -> list[dict]:
    """Splits a chapter at scene breaks/POV headers and attributes each scene's POV."""
    raw_scenes = [s.strip() for s in SCENE_BREAK_RX.split(chapter_text) if len(s.strip().split()) >= 60]
    if not raw_scenes:
        raw_scenes = [chapter_text]

    scenes = []
    for sc in raw_scenes:
        words = sc.split()
        if len(words) > 2200:
            for i in range(0, len(words), 1200):
                chunk = " ".join(words[i:i + 1200])
                if len(chunk.split()) >= 80:
                    scenes.append(chunk)
        else:
            scenes.append(sc)

    other_chars = [n for n in cast_names if n != lead_char]
    attributed = []

    for sc in scenes:
        head = sc[:320]
        words_low = re.findall(r"\b[a-z]+\b", sc[:6000].lower())
        p1 = sum(1 for w in words_low if w in {"i", "me", "my", "mine"})
        p2 = sum(1 for w in words_low if w in {"you", "your", "yours"})
        p3 = sum(1 for w in words_low if w in {"he", "him", "his", "she", "her", "hers", "they", "them"})

        if book_is_2nd and p2 >= p1 * 0.85 and p2 >= 8:
            mode = "2nd"
            speaker = lead_char
        elif p1 > p2 * 1.15 and p1 >= max(10, p3 * 0.75):
            mode = "1st"
            speaker = _infer_1st_person_speaker(
                sc, head, other_chars, lead_char, book_is_2nd, model, char_sigs or {}
            )
        else:
            mode = "3rd"
            speaker = _infer_3rd_person_focal(sc, cast_names, lead_char)

        attributed.append({"mode": mode, "speaker": speaker, "text": sc})

    return attributed


def _infer_1st_person_speaker(
    scene_text: str,
    head: str,
    other_chars: list[str],
    lead_char: str,
    book_is_2nd: bool,
    model=None,
    char_sigs: dict = None
) -> str:
    # Check for winning quest vote POV header ("Atlanta's ★20/25" or "Dante PoV ★5/10")
    vote_m = re.search(r"([A-Z][a-z]{2,16})(?:'s)?\s*(?:[Pp][Oo][Vv])?\s*★\s*\d+/\d+", head)
    if vote_m:
        v_cand = vote_m.group(1)
        if v_cand.lower() not in {"she", "he", "they", "you", "the", "your", "old", "new"}:
            return v_cand

    # Check for standalone character title banner ("Dante, Lamenter's Chapter Master")
    banner_m = re.search(r"(?:^|\n)\s*([A-Z][a-z]{2,16}),\s+[A-Z][^\n]{4,50}(?:\n|$)", head)
    if banner_m:
        b_cand = banner_m.group(1)
        if b_cand in other_chars:
            return b_cand

    m = re.search(
        r"(?:[Ff]rom\s+(?:the\s+)?([A-Z][a-z]{2,16})|[Pp][Oo][Vv]\s*:\s*([A-Z][a-z]{2,16})|\[([A-Z][a-z]{2,16})\s+[Pp][Oo][Vv]\])",
        head
    )
    if m:
        found = m.group(1) or m.group(2) or m.group(3)
        if found and found.lower() not in {"she", "he", "they", "you", "the", "this", "that", "one"}:
            return found

    for cn in other_chars:
        if re.search(rf"\b{re.escape(cn)}\b", head):
            return cn

    voc_counts = Counter()
    for cn in other_chars:
        voc_hits = len(re.findall(rf'(?:,\s*{re.escape(cn)}[!?,."”]|["“]{re.escape(cn)}[,!])', scene_text[:6000]))
        if voc_hits > 0:
            voc_counts[cn] += voc_hits * 3
        raw_hits = len(re.findall(rf"\b{re.escape(cn)}\b", scene_text[:6000]))
        if raw_hits > 0:
            voc_counts[cn] += raw_hits

    if voc_counts:
        best_c, score = voc_counts.most_common(1)[0]
        if score >= 3:
            return best_c

    # Trait & Companion Anchor Fallback (e.g., white wings/feathers -> Sanguinius, Yellow -> Karmilla)
    trait_anchors = {
        "Sanguinius": r"\b(?:wings?|feathers?|plumage|baal|ol'?\s*betty|red\s+thirst)\b",
        "Karmilla": r"\b(?:yellow|night\s+haunter|nostramo|dark\s+house|raincoat)\b",
        "Phersephone": r"\b(?:amazons|olympia|phersy|siege|laconians)\b",
        "Atlanta": r"\b(?:nuceria|gladiator|mouse|three\s+nails)\b",
        "Lion": r"\b(?:caliban|luther|sartana|forest\s+beasts|the\s+order)\b",
        "Ghurabor": r"\b(?:colchis|aurelian|urizen|covenant)\b",
        "Dante": r"\b(?:lamenters|dimitris|chapter\s+master|geneseed|bolter)\b",
    }
    for target_c, pat in trait_anchors.items():
        if target_c in other_chars and len(re.findall(pat, scene_text[:5000], re.IGNORECASE)) >= 2:
            return f"{target_c} (Trait/Context Match)"

    # Semantic Signature Fallback: match anonymous 1st-person scene to character voice/context vector
    if model and char_sigs:
        sc_vec = model.encode(scene_text[:1500], normalize_embeddings=True)
        best_sig_name = ""
        best_sig_sim = 0.0
        for cn in other_chars:
            if cn in char_sigs:
                sim = float(np.dot(sc_vec, char_sigs[cn]))
                if sim > best_sig_sim:
                    best_sig_sim = sim
                    best_sig_name = cn
        if best_sig_name and best_sig_sim >= 0.28:
            return f"{best_sig_name} (Voice Match)"

    return "Guest Narrator" if book_is_2nd else lead_char


def _infer_3rd_person_focal(scene_text: str, cast_names: list[str], lead_char: str) -> str:
    counts = Counter()
    for cn in cast_names:
        hits = len(re.findall(rf"\b{re.escape(cn)}\b", scene_text[:6000]))
        if hits > 0:
            counts[cn] = hits
    if counts:
        best_c, _ = counts.most_common(1)[0]
        return best_c
    return lead_char
