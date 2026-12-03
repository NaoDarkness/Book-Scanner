import re
from pathlib import Path
from ebooklib import epub

KNOWN_IPS = {
        "Fate / Type-Moon": {
        "parent": "Nasuverse",
        "tier1": ["chaldea", "noble phantasm", "holy grail war", "artoria", "emiya", "gilgamesh", "servant"],
        "tier2": ["magecraft", "command spell", "avalon", "rin tohsaka", "berserker"]
    },
    "Dragon Ball": {
        "parent": "Dragon Ball",
        "tier1": ["saiyan", "super saiyan", "kamehameha", "vegeta", "goku", "frieza", "namek", "capsule corp"],
        "tier2": ["ki blast", "dragon balls", "piccolo", "gohan", "senju bean"]
    },
    "Elden Ring / Dark Souls": {
        "parent": "FromSoftware",
        "tier1": ["tarnished", "elden ring", "erdtree", "malenia", "radahn", "lands between", "lordran", "bonfire"],
        "tier2": ["demigod", "grace", "estus", "hollow", "runes"]
    },
    "Genshin Impact": {
        "parent": "HoYoverse",
        "tier1": ["teyvat", "mondstadt", "liyue", "inazuma", "fatui", "archon", "hilichurl", "primogem"],
        "tier2": ["vision", "traveler", "paimon", "zhongli", "raiden shogun"]
    },
    "Solo Leveling": {
        "parent": "Solo Leveling",
        "tier1": ["sung jin-woo", "jinwoo", "shadow monarch", "igris", "beru", "jeju island", "hunter association"],
        "tier2": ["arise", "mana crystal", "dungeon break", "s-rank hunter"]
    },
    "Cradle": {
        "parent": "Willverse",
        "tier1": ["wei shi lindon", "lindon", "yerin", "eithan", "sacred valley", "blackflame", "madra"],
        "tier2": ["remnant", "underlord", "overlord", "sage", "monarch"]
    },
    "Cosmere / Stormlight": {
        "parent": "Cosmere",
        "tier1": ["roshar", "kaladin", "dalinar", "shallan", "stormlight", "shardblade", "spren", "highstorm"],
        "tier2": ["radiant", "cosmere", "investiture", "bridge four", "voidbringer"]
    },
    "The Witcher": {
        "parent": "Witcher",
        "tier1": ["geralt", "rivia", "kaer morhen", "yennefer", "ciri", "nilfgaard", "temeria", "witcher"],
        "tier2": ["aard", "igni", "mutagen", "monster contract", "dandelion"]
    },
    "Dresden Files": {
        "parent": "Dresdenverse",
        "tier1": ["harry dresden", "white council", "winter knight", "macanally", "bob the skull", "karrin murphy"],
        "tier2": ["fuego", "wardens", "nevernever", "denarians", "chicago"]
    },
    "Supernatural": {
        "parent": "Supernatural",
        "tier1": ["winchester", "sam and dean", "castiel", "crowley", "impala", "men of letters", "azazel"],
        "tier2": ["demon blade", "salt circle", "crossroads demon", "hunter"]
    },
    "Avatar: Korra": {
        "parent": "Avatarverse",
        "tier1": ["korra", "republic city", "amon", "equalists", "asami", "mako", "bolin", "tenzin"],
        "tier2": ["metalbending", "pro-bending", "spirit portal", "avatar state"]
    },
    "Overlord": {
        "parent": "Overlord",
        "tier1": ["ainz ooal gown", "nazarick", "albedo", "demiurge", "shalltear", "momonga", "sorcerer kingdom"],
        "tier2": ["floor guardian", "world item", "yggdrasil", "death knight"]
    },
    "Re:Zero": {
        "parent": "Re:Zero",
        "tier1": ["natsuki subaru", "emilia", "rem", "roswaal", "lugunica", "witch of envy", "satella"],
        "tier2": ["return by death", "witch cult", "archbishop", "pack"]
    },
    "Halo": {
        "parent": "Halo",
        "tier1": ["master chief", "spartan-ii", "cortana", "unsc", "covenant", "mjolnir", "forerunner", "reach"],
        "tier2": ["sangheili", "flood", "warthog", "oni", "halo ring"]
    },
    "Attack on Titan": {
        "parent": "AoT",
        "tier1": ["eren yeager", "mikasa", "levi ackerman", "survey corps", "wall maria", "paradis", "marley"],
        "tier2": ["odm gear", "founding titan", "colossal titan", "eldian"]
    },
    "Harry Potter": {
        "parent": "Wizarding World",
        "tier1": ["hogwarts", "voldemort", "dumbledore", "hermione", "snape", "quidditch", "azkaban", "muggle"],
        "tier2": ["gryffindor", "slytherin", "wand", "auror", "horcrux"]
    },
    "Naruto": {
        "parent": "Naruto Universe",
        "tier1": ["konoha", "hokage", "sharingan", "uchiha", "kakashi", "sasuke", "akatsuki", "kyuubi"],
        "tier2": ["chakra", "shinobi", "jutsu", "genin", "jonin"]
    },
    "Worm / Parahumans": {
        "parent": "Parahumans",
        "tier1": ["brockton bay", "taylor hebert", "skitter", "endbringer", "contessa", "cauldron"],
        "tier2": ["leviathan", "protectorate", "tinker", "parahuman", "cape"]
    },
    "Star Wars": {
        "parent": "Star Wars",
        "tier1": ["jedi", "sith", "lightsaber", "skywalker", "darth vader", "coruscant", "tatooine", "palpatine"],
        "tier2": ["mandalorian", "padawan", "force", "hyperdrive", "droid"]
    },
    "Marvel / MCU": {
        "parent": "Marvel",
        "tier1": ["avengers", "tony stark", "steve rogers", "peter parker", "vibranium", "thanos", "wakanda"],
        "tier2": ["asgard", "loki", "shield", "hydra", "hawkeye"]
    },
    "X-Men": {
        "parent": "Marvel",
        "tier1": ["charles xavier", "magneto", "wolverine", "cerebro", "cyclops", "jean grey", "genosha"],
        "tier2": ["mutant", "sentinel", "adamantium", "mystique", "rogue"]
    },
    "DC Comics / Batman": {
        "parent": "DC Universe",
        "tier1": ["gotham", "bruce wayne", "batcave", "metropolis", "kryptonite", "clark kent", "arkham"],
        "tier2": ["joker", "justice league", "robin", "wayne enterprises", "lex luthor"]
    },
    "Percy Jackson": {
        "parent": "Riordanverse",
        "tier1": ["camp half-blood", "annabeth", "percy jackson", "riptide", "chiron", "grover"],
        "tier2": ["poseidon", "olympus", "demigod", "tartarus", "kronos"]
    },
    "Lord of the Rings": {
        "parent": "Middle-earth",
        "tier1": ["frodo", "gandalf", "aragorn", "mordor", "sauron", "legolas", "gondor", "rivendell"],
        "tier2": ["shire", "elrond", "hobbit", "mithril", "silmaril"]
    },
    "Game of Thrones / ASOIAF": {
        "parent": "Westeros",
        "tier1": ["westeros", "winterfell", "lannister", "targaryen", "king's landing", "daenerys", "jon snow"],
        "tier2": ["valyrian", "tyrion", "stark", "baratheon", "wildling"]
    },
    "My Hero Academia": {
        "parent": "MHA",
        "tier1": ["izuku", "midoriya", "bakugo", "all might", "shigaraki", "todoroki", "one for all"],
        "tier2": ["quirk", "endeavor", "hero society", "villain league", "ua high"]
    },
    "Pokemon": {
        "parent": "Pokemon",
        "tier1": ["pikachu", "pokeball", "pokedex", "ash ketchum", "kanto", "charizard", "mewtwo"],
        "tier2": ["gym leader", "team rocket", "trainer", "pokemon", "eevee"]
    },
    "Warhammer 40k": {
        "parent": "Warhammer",
        "tier1": [
            "astartes", "space marine", "primarch", "bolter", "emperor of mankind",
            "tyranid", "sanguinius", "angron", "guilliman", "horus", "magnus",
            "vulkan", "mortarion", "fulgrim", "konrad curze", "rogue trader"
        ],
        "tier2": ["imperium", "warp", "heresy", "inquisitor", "vox", "eldar", "terra"]
    },
    "Warhammer Fantasy": {
        "parent": "Warhammer",
        "tier1": ["von karstein", "karstein", "sigmar", "skaven", "nagash", "ulthuan", "karl franz"],
        "tier2": ["vampire counts", "chaos wastes", "elector count", "sylvania"]
    },
    "RWBY": {
        "parent": "RWBY",
        "tier1": ["ruby rose", "weiss schnee", "blake belladonna", "yang xiao", "beacon academy", "faunus"],
        "tier2": ["remnant", "grimm", "semblance", "ozpin", "dust"]
    },
    "One Piece": {
        "parent": "One Piece",
        "tier1": ["luffy", "zoro", "grand line", "devil fruit", "marineford", "straw hat", "yonko"],
        "tier2": ["haki", "nami", "sanji", "red line", "marine"]
    },
    "Bleach": {
        "parent": "Bleach",
        "tier1": ["ichigo", "shinigami", "zanpakuto", "bankai", "soul society", "arrancar", "aizen"],
        "tier2": ["hollow", "rukia", "quincy", "reiatsu", "hueco mundo"]
    },
    "Demon Slayer": {
        "parent": "Demon Slayer",
        "tier1": ["tanjiro", "nezuko", "muzan", "hashira", "zenitsu", "inosuke", "nichirin"],
        "tier2": ["demon slayer", "breathing style", "upper moon", "corps"]
    },
    "Jujutsu Kaisen": {
        "parent": "Jujutsu Kaisen",
        "tier1": ["itadori", "yuji", "gojo satoru", "sukuna", "megumi", "domain expansion", "jujutsu"],
        "tier2": ["cursed energy", "cursed spirit", "shikigami", "geto"]
    },
    "Avatar: The Last Airbender": {
        "parent": "Avatarverse",
        "tier1": ["aang", "katara", "zuko", "sokka", "toph", "ba sing se", "fire nation", "waterbending"],
        "tier2": ["earthbending", "firebending", "airbender", "iroh", "azula"]
    },
    "Mass Effect": {
        "parent": "Mass Effect",
        "tier1": ["commander shepard", "normandy", "turian", "asari", "krogan", "reapers", "citadel"],
        "tier2": ["biotics", "omni-tool", "cerberus", "quarian", "geth"]
    },
    "Cyberpunk 2077": {
        "parent": "Cyberpunk",
        "tier1": ["night city", "arasaka", "johnny silverhand", "militech", "sandevistan", "netrunner"],
        "tier2": ["choom", "cyberpsycho", "ripperdoc", "edgerunner", "relic"]
    }
}

def extract_frontmatter_tags(file_path: str, raw_opening: str) -> dict:
    """Extracts EPUB DC subjects and beginning-of-book tag headers."""
    path = Path(file_path)
    epub_subjects = []
    series_info = "Standalone"

    # Check filename for Book/Vol/# indicators
    fn_match = re.search(
        r"(?:Book|Vol\.?|Volume|Part|#)\s*(\d+(?:\.\d+)?)",
        path.stem,
        re.IGNORECASE
    )
    if fn_match:
        series_info = f"Series Entry (Book #{fn_match.group(1)})"

    if path.suffix.lower() == ".epub":
        try:
            book = epub.read_epub(str(path))
            # Extract Calibre / EPUB3 series metadata
            s_name, s_idx = "", ""
            for _, meta_dict in book.get_metadata("OPF", "meta"):
                if isinstance(meta_dict, dict):
                    m_name = meta_dict.get("name", "")
                    m_prop = meta_dict.get("property", "")
                    if m_name == "calibre:series" or m_prop == "belongs-to-collection":
                        s_name = meta_dict.get("content", "") or s_name
                    elif m_name == "calibre:series_index" or m_prop == "group-position":
                        s_idx = meta_dict.get("content", "") or s_idx
            if s_name:
                series_info = f"Series: {s_name}" + (f" (#{s_idx})" if s_idx else "")

            # Extract Calibre / EPUB3 series metadata
            s_name, s_idx = "", ""
            for _, meta_dict in book.get_metadata("OPF", "meta"):
                if isinstance(meta_dict, dict):
                    m_name = meta_dict.get("name", "")
                    m_prop = meta_dict.get("property", "")
                    if m_name == "calibre:series" or m_prop == "belongs-to-collection":
                        s_name = meta_dict.get("content", "") or s_name
                    elif m_name == "calibre:series_index" or m_prop == "group-position":
                        s_idx = meta_dict.get("content", "") or s_idx
            if s_name:
                series_info = f"Series: {s_name}" + (f" (#{s_idx})" if s_idx else "")

            subjects = book.get_metadata("DC", "subject")
            for subj_tuple in subjects:
                if subj_tuple:
                    first_val = next(iter(subj_tuple), "")
                    if first_val:
                        parts = re.split(r"[,;/|]", str(first_val))
                        epub_subjects.extend(
                            [p.strip() for p in parts if p.strip()]
                        )
        except Exception:
            pass

    header_zone = " ".join(raw_opening.split()[:2000])
    extracted_lines = {}
    patterns = {
        "frontmatter_fandoms": r"(?:Fandoms?|Universe)\s*:\s*([^\n\r]+)",
        "frontmatter_tags": r"(?:Additional\s+)?Tags?\s*:\s*([^\n\r]+)",
        "frontmatter_genres": r"Genres?\s*:\s*([^\n\r]+)",
        "frontmatter_warnings": r"(?:Archive\s+)?Warnings?\s*:\s*([^\n\r]+)",
        "frontmatter_category": r"Categor(?:y|ies)\s*:\s*([^\n\r]+)",
        "frontmatter_relationships": r"(?:Relationships?|Pairing)\s*:\s*([^\n\r]+)"
    }

    for key, pat in patterns.items():
        match = re.search(pat, header_zone, re.IGNORECASE)
        if match:
            raw_items = re.split(r"[,;|]", match.group(1))
            cleaned = [
                x.strip() for x in raw_items if 1 < len(x.strip()) <= 65
            ]
            if cleaned:
                extracted_lines[key] = cleaned

    all_found_tags = list(dict.fromkeys(
        epub_subjects
        + extracted_lines.get("frontmatter_tags", [])
        + extracted_lines.get("frontmatter_genres", [])
    ))

    sum_match = re.search(r"Summary\s*:\s*(.+)", header_zone, re.IGNORECASE | re.DOTALL)
    book_summary = sum_match.group(1).strip()[:500] if sum_match else ""

    return {
        "series_status": series_info,
        "book_summary": book_summary,
        "has_beginning_tags": bool(all_found_tags or extracted_lines),
        "beginning_tags_count": len(all_found_tags),
        "beginning_tags_found": all_found_tags[:40],
        **extracted_lines
    }


def detect_ip_and_crossover(
    chapters: list[str], frontmatter: dict
) -> dict:
    """Classifies Original IP, Fanfiction, Same-IP, Fictional & Fanfic Crossover."""
    sample_indices = sorted(set(
        [0, 1, len(chapters) // 2, max(0, len(chapters) - 1)]
    ))
    sample_text = " ".join(
        chapters[i].lower() for i in sample_indices if i < len(chapters)
    )
    opening_text = " ".join(chapters[:2]).lower()

    matched_ips = []
    for ip_name, cfg in KNOWN_IPS.items():
        t1_distinct = 0
        total_hits = 0
        for marker in cfg.get("tier1", []):
            c = len(re.findall(rf"\b{re.escape(marker)}\b", sample_text))
            if c > 0:
                t1_distinct += 1
                total_hits += c
        for marker in cfg.get("tier2", []):
            c = len(re.findall(rf"\b{re.escape(marker)}\b", sample_text))
            if c > 0:
                total_hits += c

        if t1_distinct >= 2 and total_hits >= 6:
            matched_ips.append({
                "ip": ip_name,
                "parent": cfg["parent"],
                "distinct_markers": t1_distinct,
                "total_hits": total_hits
            })

    matched_ips.sort(key=lambda item: item.get("total_hits", 0), reverse=True)
    fm_fandoms = frontmatter.get("frontmatter_fandoms", [])
    fm_tags_joined = " ".join(
        frontmatter.get("beginning_tags_found", [])
    ).lower()

    has_oc_si = bool(re.search(
        r"\b(?:self-insert|original character|original male character|"
        r"original female character|omc|ofc|oc-insert|isekai|transmigrated)\b",
        opening_text[:6000] + " " + fm_tags_joined
    ))
    has_xover_word = "crossover" in fm_tags_joined or "xover" in fm_tags_joined

    ip_names = [m.get("ip", "") for m in matched_ips]
    parents = {m.get("parent", "") for m in matched_ips}

    if len(matched_ips) >= 2:
        if len(parents) == 1:
            origin = f"Same-IP Crossover ({' x '.join(ip_names)})"
        else:
            origin = f"Fanfiction Crossover ({' x '.join(ip_names)})"
    elif len(matched_ips) == 1:
        single_ip = ip_names.pop(0)
        if has_oc_si or has_xover_word:
            origin = f"Fictional Crossover (Original IP / OC x {single_ip})"
        else:
            origin = f"Fanfiction of Single IP ({single_ip})"
    elif len(fm_fandoms) >= 2:
        origin = f"Fanfiction Crossover (Header: {' x '.join(fm_fandoms[:3])})"
    elif len(fm_fandoms) == 1:
        first_f = fm_fandoms.pop(0)
        if "original" in first_f.lower():
            origin = "Original IP"
        elif has_xover_word:
            origin = f"Fictional Crossover ({first_f})"
        else:
            origin = f"Fanfiction of Single IP ({first_f})"
    else:
        origin = "Original IP"

    return {
        "ip_classification": origin,
        "is_original_ip": origin == "Original IP",
        "is_fanfiction": "Fanfiction" in origin,
        "is_crossover": "Crossover" in origin,
        "is_fictional_crossover": "Fictional Crossover" in origin,
        "is_fanfiction_crossover": "Fanfiction Crossover" in origin,
        "detected_franchises": matched_ips
    }
