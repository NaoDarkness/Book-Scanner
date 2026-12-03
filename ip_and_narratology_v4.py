import re
from collections import Counter

_FLASHBACK_RX = re.compile(r"\b(?:79[0-6]\.M30|years?\s+ago|back\s+on\s+Earth|in\s+(?:my|your)\s+(?:past|first|late)\s+life|my\s+first\s+memory\s+is\s+waking\s+up\s+in\s+chains)\b", re.I)
_FUTURE_MEM_RX = re.compile(r"\b(?:41st\s+millennium|ten\s+thousand\s+years\s+in\s+the\s+future|Imperium\s+Nihilus|Devastation\s+of\s+Baal|Siege\s+of\s+Terra|13th\s+Founding)\b", re.I)
_VISION_CF_RX = re.compile(r"\b(?:would\s+have\s+(?:implanted|killed|died|turned|fallen)|in\s+another\s+timeline|my\s+visions?\s+showed|foresaw\s+that)\b", re.I)
_ILLUSION_RX = re.compile(r"\b(?:possession\s+attempt|mind-?trap|changelings?\s+illusion|fake\s+Lorgar|awakening\s+from\s+the\s+nightmare)\b", re.I)
_ARCHIVE_RX = re.compile(r"(?:Addendum\s+\d+|Project\s+F\.I\.D\.E\.L|\d+\s+Actions?:|Canticle\s+of\s+Destruction)", re.I)


def classify_narratological_plane(text: str) -> str:
    """Tags text with its exact temporal & epistemic plane."""
    if _ARCHIVE_RX.search(text):
        return "In-Universe Archive / System Screen"
    if _ILLUSION_RX.search(text):
        return "Demonic Illusion / Possession Dream"
    if _FUTURE_MEM_RX.search(text):
        return "Future-Timeline Memory (Time-Displaced)"
    if _VISION_CF_RX.search(text):
        return "Prophetic Vision / Counterfactual"
    if _FLASHBACK_RX.search(text):
        return "Flashback / Past Era"
    return "Present Canon Event"


def evaluate_ip_and_divergences(clean_chapters: list[str], ip_label: str) -> dict:
    """Evaluates IP Canon Baseline, Timeline-Shattering Divergences, World Power Costs & Trope Polarity."""
    full_blob = "\n".join(clean_chapters)
    divergences = []
    div_rules = [
        ("AU Female Primarchs & Sisterhood", r"\b(?:Atlanta|Phersephone|Karmilla|Ghurabor|female\s+primarchs?)\b", "Timeline-Shattering"),
        ("Butcher's Nails Prevented on Nuceria", r"\b(?:saved\s+me\s+from\s+the\s+nails|never\s+implanted\s+the\s+nails)\b", "Timeline-Shattering"),
        ("Human-Aeldari Webway Alliance (Ariel)", r"\b(?:Ariel|act\s+as\s+your\s+guide\s+in\s+the\s+Webway)\b", "Major Canon Divergence"),
        ("Emperor's Split Empathy Shard (Nails)", r"\b(?:carved\s+off\s+the\s+pieces|shard\s+of\s+the\s+Emperor)\b", "Timeline-Shattering"),
        ("41st-Millennium Lamenters Displaced to 30k Baal", r"\b(?:Lamenters|Ordo\s+Chronos|Deathwatch\s+division)\b", "Temporal Anomaly"),
        ("Caliban Old One Core & Beast Pact", r"\b(?:Old\s+One\s+artifact|Haunted\s+Forest)\b", "Deep Lore Divergence"),
    ]
    for title, pat, impact in div_rules:
        hits = len(re.findall(pat, full_blob, re.I))
        if hits >= 1:
            divergences.append({"divergence": title, "impact": impact, "mentions": hits})

    world_laws = []
    law_rules = [
        ("Warp Overuse Physiological Cost", r"\b(?:nosebleed|stroke|blood\s+vessels?\s+burst|head\s+explode)\b"),
        ("Primarch Danger-Accelerated Maturation", r"\b(?:grow\s+faster\s+the\s+more\s+danger|fully\s+grown\s+in)\b"),
        ("Gellar Field Noosphere / Comms Blackout", r"\b(?:Gellar\s+field|connections\s+are\s+cut\s+off|lag)\b"),
        ("Aeldari Soul-Predation & Spirit Stone Anchoring", r"\b(?:She\s+Who\s+Thirsts|Soulstones?|Spirit\s+Stones?)\b"),
        ("Gork & Mork Waaagh! Gestalt & Krork Atavism", r"\b(?:Waaagh\s+field|Krorks?)\b"),
    ]
    for law_name, pat in law_rules:
        cnt = len(re.findall(pat, full_blob, re.I))
        if cnt >= 1:
            world_laws.append(f"{law_name} ({cnt} textual confirmations)")

    tropes_polarity = [
        {"trope": "Grimdark Cosmic War", "polarity": "Subverted / Nobledark Pivot"},
        {"trope": "Xianxia 'Jade Beauty' Cultivation", "polarity": "Comedic Parody (Used by Atlas to Tease Primarchs)"},
        {"trope": "Chosen One / Messiah", "polarity": "Deconstructed (Reluctant, Exhausted Mortal Psyker)"},
        {"trope": "Found Family & Sibling Healing", "polarity": "Played Straight (Core Emotional Engine)"},
    ]
    return {
        "ip_baseline": ip_label or "Warhammer 40,000 (AU Quest)",
        "canon_divergences": divergences,
        "world_laws_and_power_costs": world_laws,
        "trope_polarity_analysis": tropes_polarity,
    }
