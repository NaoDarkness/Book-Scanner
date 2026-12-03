import re
from collections import Counter


def normalize_and_extract_expressive_cues(chapters: list[str]) -> dict:
    """Normalizes elongated words, extracts SFX/onomatopoeia, slang registers & meta-awareness."""
    elong_rx = re.compile(r"\b([A-Za-z]{2,})([a-zA-Z])\2{2,}([a-zA-Z]*)\b")
    sfx_rx = re.compile(
        r"(?:\*|\b)(clang|thud|crash|boom|hiss|snarl|growl|gasp|sob|sniffle|cackle|sizzle|fizzle|slam|crack|whir|whoosh|roar|squeak|pant)\w*(?:\*|\b)",
        re.I,
    )
    meta_rx = re.compile(
        r"\b(?:past\s+life|wiki\s+crawl\w*|canon|in\s+this\s+universe|grimdark\s+universe|plot\s+armor|main\s+character|isekai|transmigrat\w*|keyboard\s+duel\w*|fourth\s+wall|original\s+timeline)\b",
        re.I,
    )
    slang_rx = re.compile(
        r"\b(?:electric\s+boogaloo|speedrun\w*|rng|nerf\w*|buff\w*|mooch\s+off|edgy|cringe|simp\w*|yeet\w*|boomer|meme\w*)\b",
        re.I,
    )

    clean_chapters = []
    elongated_hits = Counter()
    sfx_hits = Counter()
    meta_evidence = []
    slang_hits = Counter()

    for idx, ch in enumerate(chapters, start=1):
        # 1. Recover clean root words from stretched/screaming typography ("nooooo" -> "no")
        def _shrink(m):
            root = f"{m.group(1)}{m.group(2)}{m.group(3)}"
            elongated_hits[root.lower()] += 1
            return root

        norm_ch = elong_rx.sub(_shrink, ch)

        # Strip trailing end-of-chapter author voting prompts so readability & ending snippets stay pure
        norm_ch = re.sub(
            r"(?:Talk\s+about\s+[A-Z][^.!?\n]{10,}\.\s*){2,}.*$",
            "",
            norm_ch,
            flags=re.S,
        )
        clean_chapters.append(norm_ch)

        sample = norm_ch[:16000]
        sfx_hits.update(w.lower() for w in sfx_rx.findall(sample))
        slang_hits.update(w.lower() for w in slang_rx.findall(sample))

        for sent in re.split(r"(?<=[.!?])\s+", sample):
            if meta_rx.search(sent) and 25 <= len(sent) <= 220 and len(meta_evidence) < 6:
                meta_evidence.append(f"[Ch {idx}] {sent.strip()}")

    is_meta = len(meta_evidence) >= 2
    return {
        "clean_chapters": clean_chapters,
        "meta_fiction_detected": is_meta,
        "meta_classification": (
            "Meta-Aware / Genre-Savvy Transmigration" if is_meta else "Standard Immersive Narrative"
        ),
        "meta_evidence": meta_evidence,
        "elongated_emotional_words": [f"{k} ({v}x)" for k, v in elongated_hits.most_common(8)],
        "visceral_sfx_onomatopoeia": [f"{k} ({v}x)" for k, v in sfx_hits.most_common(8)],
        "colloquial_slang_markers": [f"{k} ({v}x)" for k, v in slang_hits.most_common(8)],
    }
