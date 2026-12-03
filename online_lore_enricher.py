import http.client
import json
import re
import sqlite3
import urllib.parse

_KNOWN_CAMEOS = {
    "Miao Ying": "[Crossover Cameo / Gag] Storm Dragon of Grand Cathay from Warhammer Fantasy (not 40k canon).",
    "Tom Bombadil": "[Crossover Cameo / Gag] Enigmatic nature-spirit from Tolkien's Lord of the Rings.",
    "Yamcha": "[Crossover Cameo / Gag] Dragon Ball meme reference for instant comedic defeat.",
    "Super Kami Guru": "[Crossover Cameo / Gag] Dragon Ball Z Abridged comedic voice reference.",
    "Don Quixote": "[Literary Allusion] Cervantes' idealistic knight-errant.",
    "brouzouf": "[Game Meme Reference] Currency meme from E.Y.E: Divine Cybermancy.",
}

_TAG_ONTOLOGY = {
    "tallgals": "Tall / Giantess Female Cast Archetype",
    "psykermc": "Psychic / Telepathic Protagonist",
    "femaleprimarchs": "Gender-Swapped AU Primarchs (Sisterhood)",
    "youdontneedtoknowthelore": "Reader-Accessible Lore Exposition (No Prior Canon Required)",
    "comedy": "Self-Aware / Absurdist Comedic Contrast",
    "trauma": "Trauma-Informed Emotional Healing & Care",
    "primarch": "Transhuman Demigod General Archetype",
    "primarchs": "Ensemble Demigod Sisterhood",
}

_IDIOM_GLOSSARY = {
    "quête éternelle": "(French) 'Eternal Quest' — spoken by The Lion / Knights of Caliban.",
    "tais-toi": "(French) 'Shut up / Be quiet' — Calibanite vernacular.",
    "jade beauty": "(Xianxia Cultivation Parody) Classical martial-arts beauty trope used sarcastically by Atlas.",
    "courting death": "(Xianxia Cultivation Parody) Over-the-top martial arrogance catchphrase mocked by Atlas.",
    "ordo chronos": "(Warhammer 40k Canon Lore) Secretive Inquisition Ordo policing temporal anomalies and time travel.",
    "butcher's nails": "(Warhammer 40k Canon Lore) Pain-inducing cybernetic implants that drove canon Angron berserk; prevented here.",
    "gellar field": "(Warhammer 40k Canon Lore) Reality-bubble shield protecting starships from Warp daemons during FTL travel.",
}

def _fetch_wikipedia_summary(query: str) -> str:
    try:
        q_enc = urllib.parse.quote(query.replace(" ", "_"))
        conn = http.client.HTTPSConnection("en.wikipedia.org", timeout=4.5)
        conn.request("GET", f"/api/rest_v1/page/summary/{q_enc}", headers={"User-Agent": "BookScannerSuite/5.0"})
        resp = conn.getresponse()
        if resp.status == 200:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            ext = data.get("extract", "").strip()
            if ext and "may refer to:" not in ext.lower():
                sents = re.split(r"(?<=[.!?])\s+", ext)
                return " ".join(sents[:2])
    except Exception:
        pass
    return ""


def resolve_term_with_cache(term: str, ip_context: str = "Warhammer 40k", db_path: str = "books_library.db") -> str:
    """Resolves a universe term, cameo, tag, or idiom using SQLite cache + free Wikipedia REST API."""
    low = term.strip().lower()
    if not low:
        return ""
    for k, v in _KNOWN_CAMEOS.items():
        if k.lower() == low:
            return v
    if low in _TAG_ONTOLOGY:
        return f"[Community Tag] {_TAG_ONTOLOGY[low]}"
    if low in _IDIOM_GLOSSARY:
        return f"[Canon / Idiom Reference] {_IDIOM_GLOSSARY[low]}"

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS online_lore_cache (term_key TEXT PRIMARY KEY, blurb TEXT)")
        row = conn.execute("SELECT blurb FROM online_lore_cache WHERE term_key = ?", (f"{ip_context}:{low}",)).fetchone()
        if row and next(iter(row), None) is not None:
            return next(iter(row))

    blurb = _fetch_wikipedia_summary(f"{term} ({ip_context})") or _fetch_wikipedia_summary(term)
    tagged = f"[CANON BASELINE — DO NOT OVERRIDE STORY] {blurb}" if blurb else ""
    with sqlite3.connect(db_path) as conn:
        conn.execute("INSERT OR REPLACE INTO online_lore_cache (term_key, blurb) VALUES (?, ?)", (f"{ip_context}:{low}", tagged))
        conn.commit()
    return tagged


def enrich_report_with_online_lore(report: dict, db_path: str = "books_library.db") -> dict:
    """Enriches tags, world lexicon, cameos & canon divergences with verified reference cards."""
    ip_lbl = report.get("origin_and_ip", {}).get("ip_classification", "Warhammer 40k")
    tags = report.get("origin_and_ip", {}).get("frontmatter_tags", [])
    tag_defs = {t: resolve_term_with_cache(t, ip_lbl, db_path) for t in tags if resolve_term_with_cache(t, ip_lbl, db_path)}

    key_terms = ["Ordo Chronos", "Butcher's Nails", "Gellar Field", "Miao Ying", "Tom Bombadil", "Yamcha", "Jade Beauty"]
    for item in report.get("story_forensics", {}).get("artifacts_and_lore", [])[:8]:
        nm = item.get("name", "")
        if nm and nm not in key_terms:
            key_terms.append(nm)

    lore_cards = {}
    for kt in key_terms[:14]:
        res = resolve_term_with_cache(kt, ip_lbl, db_path)
        if res:
            lore_cards[kt] = res

    report["online_lore_and_cameo_cards"] = {"tag_definitions": tag_defs, "reference_cards": lore_cards}
    return report
