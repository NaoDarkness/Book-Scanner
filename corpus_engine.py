from ip_and_narratology_v4 import classify_narratological_plane
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

_QUOTE_MAP = str.maketrans({
    "\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'",
    "\u2014": " -- ", "\u2013": " - ", "\u2026": "...", "\xa0": " ",
})

_POLL_DICE_RX = re.compile(
    r"(?:^|\n)\s*(?:[—\-]{1,3}\s*(?:Voting|Posting)\s+Closed.*|★.*|Dice:\s*\d+d\d+.*|\d+\s*-\s*STC database.*|\[\s*[xX✓]\s*\].*|Likes:\s*\d+\s+Reader\s+Input:.*)(?=\n|$)",
    re.I,
)
_OMAKE_META_RX = re.compile(
    r"(?:Appendix\s*:|Omake\b|Non-?Canon\b|Author'?s?\s+Note\b|current\s+Artist\s+is\b|Art\s+by\b)",
    re.I,
)
_SCENE_BREAK_RX = re.compile(r"^(?:\*{3,}|-{3,}|={3,}|#{3,}|\+\+\+[^\n]+\+\+\+)$")
_MEDIA_RECAP_RX = re.compile(
    r"\b(?:watching\s+(?:a\s+)?movie|on\s+the\s+screen|in\s+the\s+movie|Bilbo\s+Baggins|Gandalf|Frodo|Gollum|Sauron|One\s+Ring|Middle-?earth|playing\s+(?:a\s+)?(?:video\s+)?game|Farming\s+Simulator|Factorio|in\s+canon\s+timeline)\b",
    re.I,
)
_NEG_HYPO_RX = re.compile(
    r"\b(?:not|never|didn't|doesn't|wouldn't|couldn't|if\s+he|if\s+she|if\s+you|dreamed\s+that)\b",
    re.I,
)

_PLANET_ALIASES = {
    "maccarge": "Macragge", "macragge": "Macragge",
    "barabarus": "Barbarus", "barbarus": "Barbarus",
    "daxos": "Daxxos", "daxxos": "Daxxos",
    "nostromo": "Nostramo", "nostramo": "Nostramo",
    "charadon": "Charadon", "terra": "Terra", "nuceria": "Nuceria",
    "olympia": "Olympia", "baal": "Baal", "caliban": "Caliban",
    "prospero": "Prospero", "medusa": "Medusa", "nocturne": "Nocturne",
    "webway": "Webway", "chemos": "Chemos", "chemnos": "Chemos",
}

_DEFAULT_NICKNAMES = {
    "Phersy": "Phersephone", "Pher": "Phersephone", "Phy": "Phersephone", "Pherse": "Phersephone", "Perturabo": "Phersephone",
    "Sangy": "Sanguinius", "Angel": "Sanguinius",
    "Karmy": "Karmilla", "Sunshine": "Karmilla", "Yellow": "Karmilla", "Curze": "Karmilla", "Konrad": "Karmilla",
    "Angy": "Atlanta", "Atalanta": "Atlanta", "Angron": "Atlanta",
    "Poppy": "Pompeia", "Magnus": "Pompeia",
    "Morty": "Mortarion",
    "Ghura": "Ghurabor", "Lorgar": "Ghurabor",
    "Athena": "Ferrus",
    "Corax": "Ariel", "Corvus": "Ariel",
    "Leman": "Russ", "Lemon": "Russ",
    "Mouse": "Oenomaus", "Onion": "Oenomaus", "Oino": "Oenomaus",
    "Dimitris": "Dimitri", "Arhitmus": "Dimitri",
    "Miao": "Miao Ying",
}

_KINSHIP_RULES = [
    ("Atlas's Father (Emperor of Charadon)", re.compile(r"\b(?:your\s+father|Dad|the\s+Emperor\s+of\s+Charadon|reigning\s+emperor)\b", re.I)),
    ("Atlas's Mother (Empress)", re.compile(r"\b(?:your\s+mother|Mom|the\s+Empress)\b", re.I)),
    ("Atlas's Grandmother (Granda)", re.compile(r"\b(?:your\s+grandmother|Grandma|Granda)\b", re.I)),
    ("Atlas's Sisters & Twins", re.compile(r"\b(?:your\s+(?:big\s+|little\s+)?sisters?|the\s+twins|Giulia|Giula|Littlest\s+Sis)\b", re.I)),
]

_EPITHET_MAP = {
    "giantess": "Atlanta", "redhead": "Atlanta", "red-haired": "Atlanta",
    "winged": "Sanguinius", "shadow-girl": "Karmilla", "vampiric": "Karmilla",
    "lioness": "Lion",
}

_STOP_CAP_TOKENS = {
    "The", "And", "But", "You", "Your", "She", "Her", "His", "Him", "They", "Them",
    "What", "When", "Where", "Why", "How", "This", "That", "There", "Here", "Now",
    "Then", "Right", "Yes", "No", "Let", "Well", "Don", "Yeah", "After", "Not",
    "Please", "Just", "Tell", "One", "Two", "Okay", "Some", "Ask", "Ugh", "Who",
    "Bozz", "Talk", "Goodbye",
    "Like", "First", "Light", "Thank", "Farming", "Our", "Are", "Sect", "Golden",
    "Finally", "Any", "Try", "Good", "Whatever", "Angels", "Death", "Those", "Guard",
    "Imperial", "Watch", "Dragon", "Gellar", "Lamenters", "Alpharius", "Horus", "Lorgar",
    "Anyway", "Sure", "Huh", "However", "Also", "Even", "Either", "More",
    "Next", "Hello", "Blue", "Red", "Blood", "Throne", "Empire", "Man",
    "Navigator", "Simulator", "Sit", "Actions", "Redacted", "Metallica",
    "Eldars", "Heavenly", "Tippy", "Vulkan",


    "Like", "First", "Light", "Thank", "Farming", "Our", "Are", "Sect", "Golden",
    "Finally", "Any", "Try", "Good", "Whatever", "Angels", "Death", "Those", "Guard",
    "Imperial", "Watch", "Dragon", "Gellar", "Lamenters", "Alpharius",
 "Sorry", "Look", "Hey", "Wait", "Come", "Take", "Make",
    "Maybe", "Possibility", "Still", "For", "Fuck", "Fucking", "Hmm", "Stop", "Something",
    "Before", "God", "Give", "Hang", "Dark", "Because", "Great", "Get", "Keep", "Lord",
    "Besides", "Did", "Which", "King", "Can", "Only", "While", "Once", "Never", "Always",
    "Every", "Another", "Nothing", "Everything", "Someone", "Everyone", "Allez", "Tais",
    "Sacré", "Bleu", "Monseigneur", "Excusez", "Quête", "Chapitre", "Oui", "Non",
    "Chapter", "Part", "Interlude", "Voting", "Posting", "Closed", "Dice", "Rolls",
    "Lost", "Sea", "Warp", "Imperium", "Primarch", "Primarchs", "Space", "Marines",
    "Order", "Sisterhood", "Guild", "Eldar", "Orks", "Tyranids", "Necrons", "Chaos",
    "Warhammer", "Addendum", "Addendun", "Subject", "Project", "Art", "Artist",
    "Mature", "Juvenile", "Jouvenile", "Young", "Elder", "Wargear", "Staff", "Omnissiah",
    "Charadon", "Terra", "Nuceria", "Daxxos", "Olympia", "Baal", "Caliban", "Prospero",
    "Medusa", "Nocturne", "Barbarus", "Macragge", "Maccarge", "Webway", "Flagship", "Skyfall",
    "Emperor", "Empress", "Grandma", "Granda", "Mom", "Dad", "Mother", "Father", "Dante",
    "Bilbo", "Baggins", "Gandalf", "Frodo", "Gollum", "Sauron", "Hobbit", "Mordor",
}

@dataclass
class SentenceRecord:
    chapter_idx: int
    scene_id: int
    sent_idx: int
    text: str
    stream: str
    speaker: str
    entities: list[str] = field(default_factory=list)
    is_negated_or_hypothetical: bool = False
    is_media_recap: bool = False


@dataclass
class PrecomputedBookCorpus:
    book_key: str
    clean_chapters: list[str]
    quarantined_blocks: list[str]
    chapter_hashes: list[str]
    chapter_povs: list[str]
    chapter_locations: list[list[str]]
    sentences: list[SentenceRecord]
    cast_registry: dict[str, dict]
    nicknames_by_speaker: dict[str, dict[str, list[str]]]
    windows_3sent: list[tuple[int, str]]
    dynamic_params: dict


def _load_user_overrides() -> dict:
    ov_p = Path("user_overrides.json")
    if ov_p.exists():
        try:
            return json.loads(ov_p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"alias_merges": {}, "role_overrides": {}, "ignored_tokens": []}


def clean_and_quarantine_chapter(raw_ch: str) -> tuple[str, list[str]]:
    txt = re.sub(r"\b([A-Z][a-z]{3,})\s+\1\b", r"\1", raw_ch.translate(_QUOTE_MAP).strip())
    quarantined = [m.group(0).strip() for m in _POLL_DICE_RX.finditer(txt)]
    txt = _POLL_DICE_RX.sub("\n", txt)

    kept_lines = []
    for ln in txt.splitlines():
        s = ln.strip()
        if not s:
            continue
        if _OMAKE_META_RX.search(s) and len(s) in range(1, 280):
            quarantined.append(s)
            continue
        kept_lines.append(s)
    return "\n".join(kept_lines), quarantined

def build_precomputed_corpus(raw_chapters: list[str], file_path: str = "") -> PrecomputedBookCorpus:
    """Single-pass book parser with 100% dynamic scope scaling across any book length."""
    overrides = _load_user_overrides()
    nick_map = dict(_DEFAULT_NICKNAMES)
    nick_map.update(overrides.get("alias_merges", {}))
    ignored = set(_STOP_CAP_TOKENS) | set(overrides.get("ignored_tokens", []))

    clean_chs, all_quarantine, ch_hashes, ch_povs, ch_locs = [], [], [], [], []
    mentions_counter: Counter = Counter()

    for raw_ch in raw_chapters:
        c_txt, q_items = clean_and_quarantine_chapter(raw_ch)
        all_quarantine.extend(q_items)
        if len(c_txt.split()) in range(1, 25):
            continue
        clean_chs.append(c_txt)
        ch_hashes.append(hashlib.sha256(c_txt.encode("utf-8", errors="ignore")).hexdigest())
        mid_caps = set(re.findall(r"(?<![.!?]\s)\b([A-Z][a-z]{2,16})\b", c_txt))
        all_caps = re.findall(r"\b([A-Z][a-z]{2,16})\b", c_txt)
        for tok in all_caps:
            if tok in ignored:
                continue
            if tok in mid_caps or tok in nick_map or tok in nick_map.values():
                mentions_counter[nick_map.get(tok, tok)] += 1

    total_ch = max(1, len(clean_chs))
    # Dynamic scaling parameters derived strictly from book size & density
    dyn_params = {
        "total_chapters": total_ch,
        "min_cast_mentions": 1 if total_ch in range(1, 6) else max(3, total_ch // 45),
        "sample_k_per_category": min(20, max(6, total_ch // 18)),
        "max_scene_chars": min(1400, max(650, 450 + total_ch * 2)),
        "trailing_vanish_gap": max(8, int(total_ch * 0.22)),
        "rolling_state_interval": max(5, total_ch // 25),
        "qa_top_k": min(16, max(6, total_ch // 20)),
    }

    core_names = [
        nm for nm, cnt in mentions_counter.most_common(45)
        if cnt >= dyn_params["min_cast_mentions"]
    ]
    if "Atlas" not in core_names:
        core_names.insert(0, "Atlas")

    all_sents: list[SentenceRecord] = []
    windows_3: list[tuple[int, str]] = []
    dialogue_turns: Counter = Counter()
    nick_tracker: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    scene_counter = 0

    for ch_i, c_txt in enumerate(clean_chs, start=1):
        locs_found = [
            norm_v for low_k, norm_v in _PLANET_ALIASES.items()
            if re.search(rf"\b{low_k}\b", c_txt, re.I)
        ]
        ch_locs.append(list(dict.fromkeys(locs_found)))

        you_hits = len(re.findall(r"\byou\b", c_txt, re.I))
        i_hits = len(re.findall(r"\bI\b", c_txt))
        if you_hits >= i_hits:
            pov_speaker = "Atlas"
        elif re.search(r"\b(?:Atalanta|Nuceria,\s+Ultima\s+Segmentum,\s+793)\b", c_txt[:1500]):
            pov_speaker = "Atlanta"
        elif re.search(r"\b(?:Phersephone's\s+Amazons|Olympia,\s+Ultima\s+Segmentum)\b", c_txt[:1500]):
            pov_speaker = "Phersephone"
        elif re.search(r"\b(?:Ghurabor\s+the\s+Urizen|Colchis,\s+Segmentum\s+Pacificus)\b", c_txt[:1500]):
            pov_speaker = "Ghurabor"
        elif re.search(r"\b(?:Lamenter's\s+Chapter\s+Master|Brother\s+Dimitris)\b", c_txt[:1500]):
            pov_speaker = "Dante (Younger)"
        elif re.search(r"\b(?:A\s+little\s+Great\s+Angel|Ol'\s+Betty|left-wing\s+flutter)\b", c_txt[:1500]):
            pov_speaker = "Sanguinius"
        else:
            pov_speaker = "Guest POV"
        ch_povs.append(pov_speaker)

        scene_counter += 1
        ch_sent_texts = []
        last_two_speakers = [pov_speaker, pov_speaker]

        for line_blk in c_txt.splitlines():
            if _SCENE_BREAK_RX.match(line_blk.strip()):
                scene_counter += 1
                continue
            for s_txt in re.split(r"(?<=[.!?])\s+", line_blk.strip()):
                s_txt = s_txt.strip()
                if len(s_txt) in range(1, 12):
                    continue
                s_idx = len(ch_sent_texts)
                ch_sent_texts.append(s_txt)
                is_dlg = '"' in s_txt
                stream = "dialogue" if is_dlg else ("thought" if "'" in s_txt and you_hits >= 2 else "narration")

                ents = []
                if re.search(r"\b(?:you|your|Atlas)\b", s_txt, re.I):
                    ents.append("Atlas")
                for cn in core_names:
                    if cn != "Atlas" and re.search(rf"\b{re.escape(cn)}\b", s_txt):
                        ents.append(cn)
                if re.search(r"\bDante\b", s_txt):
                    if re.search(r"\b(?:older|Deathwatch|thousands-years-old|Imperium\s+Nihilus)\b", s_txt, re.I):
                        ents.append("Dante (Older)")
                    elif re.search(r"\b(?:younger|Lamenter|Lamenters)\b", s_txt, re.I):
                        ents.append("Dante (Younger)")
                    else:
                        ents.append("Dante (Younger)")
                for nick, canon in nick_map.items():
                    if re.search(rf"\b{re.escape(nick)}\b", s_txt):
                        if canon not in ents:
                            ents.append(canon)
                        spk_cur = next((e for e in ents if e != canon and not e.startswith("Atlas's")), next(iter(last_two_speakers[-1:]), pov_speaker))
                        nick_tracker[canon][nick][spk_cur] += 1
                for kin_lbl, kin_rx in _KINSHIP_RULES:
                    if kin_rx.search(s_txt):
                        ents.append(kin_lbl)
                for ep_w, ep_canon in _EPITHET_MAP.items():
                    if re.search(rf"\b{ep_w}\b", s_txt, re.I) and ep_canon not in ents:
                        ents.append(ep_canon)

                spk = pov_speaker
                if is_dlg:
                    named = ""
                    if re.search(r"\b(?:wings?|Sangy|Sanguinius|Angel)\b[^.!?]{0,35}\b(?:says?|asks?|wonders?|replies|murmurs)\b", s_txt, re.I):
                        named = "Sanguinius"
                    elif re.search(r"\b(?:Atlanta|redhead)\b[^.!?]{0,35}\b(?:says?|asks?|growls?|barks?|shouts?|sighs?)\b", s_txt, re.I):
                        named = "Atlanta"
                    elif re.search(r"\b(?:Phersephone|Phersy)\b[^.!?]{0,35}\b(?:says?|asks?|mutters?|sighs?|scoffs?)\b", s_txt, re.I):
                        named = "Phersephone"
                    elif re.search(r"\b(?:Karmilla|Karmy|Sunshine)\b[^.!?]{0,35}\b(?:says?|asks?|whispers?|snorts?|giggles?)\b", s_txt, re.I):
                        named = "Karmilla"
                    if not named:
                        named = next((e for e in ents if e != "Atlas" and not e.startswith("Atlas's")), "")
                    if not named:
                        if re.search(r"\b(?:Bozz|da\b|you'z|ain't|innit|krump|zog)", s_txt, re.I):
                            named = "Orky"
                        elif re.search(r"\b(?:Quête|Tu\s+pourrais|Tais-toi|Monseigneur|connasse)\b", s_txt, re.I):
                            named = "Lion"
                        elif re.search(r"\b(?:m'Lady|Chapter\s+Master|Brother\s+Dimitris|Emperor\s+protects)\b", s_txt, re.I):
                            named = "Dante (Younger)"
                        elif re.search(r"\b(?:Elder\s+Sister|filial|cultivator|Dragon\s+Heaven)\b", s_txt, re.I):
                            named = "Kas"
                    if named:
                        spk = named
                    elif len(last_two_speakers) >= 2 and last_two_speakers[-1] != last_two_speakers[-2]:
                        spk = last_two_speakers[-2]
                    dialogue_turns[spk] += 1
                    last_two_speakers.append(spk)

                all_sents.append(
                    SentenceRecord(
                        chapter_idx=ch_i, scene_id=scene_counter, sent_idx=s_idx,
                        text=s_txt, stream=stream, speaker=spk, entities=ents,
                        is_negated_or_hypothetical=bool(_NEG_HYPO_RX.search(s_txt)),
                        is_media_recap=bool(_MEDIA_RECAP_RX.search(s_txt)),
                    )
                )

        for w_i in range(0, len(ch_sent_texts), 3):
            win = " ".join(ch_sent_texts[w_i : w_i + 3])
            if len(win) >= 60:
                windows_3.append((ch_i, win))

    cast_reg = {}
    role_ov = overrides.get("role_overrides", {})
    all_names = list(dict.fromkeys(core_names + ["Sanguinius", "Dante (Younger)", "Dante (Older)", "Dimitri", "Oenomaus", "Chen", "Luther", "Sartana", "Céline", "Fredrik", "Tess", "Brutus", "Fabius", "Betty", "Miao Ying", "Megalodonna"] + [k for k, _ in _KINSHIP_RULES]))
    for rank_i, name in enumerate(all_names):
        ch_pres = sorted({sr.chapter_idx for sr in all_sents if name in sr.entities})
        dlg_c = dialogue_turns.get(name, 0)
        if name in role_ov:
            role = role_ov[name]
        elif name == "Atlas":
            role = "Protagonist / Primary Lead"
        elif name.startswith("Atlas's"):
            role = "Family / Kinship Cast"
        elif name in ("Miao Ying", "Megalodonna"):
            role = "Companions & Mythic Beasts"
        elif rank_i in range(1, 6) and dlg_c >= max(6, total_ch // 12):
            role = "Deuteragonist / Co-Lead"
        elif dlg_c >= max(4, total_ch // 20) or len(ch_pres) >= max(4, total_ch // 10):
            role = "Core Ally / Supporting Cast"
        elif len(ch_pres) >= 2:
            role = f"Recurring Arc Character (Ch {min(ch_pres)}-{max(ch_pres)})"
        elif len(ch_pres) == 1:
            role = f"Minor / One-Scene Character (Ch {next(iter(ch_pres))})"
        else:
            role = "Mentioned-Only / Lore Figure"

        cast_reg[name] = {
            "name": name, "role": role, "chapters_present": ch_pres,
            "dialogue_turns": dlg_c,
            "nicknames": {nk: dict(spks) for nk, spks in nick_tracker.get(name, {}).items()},
        }

    b_key = hashlib.sha256((file_path or next(iter(clean_chs), "")[:500]).encode("utf-8", errors="ignore")).hexdigest()[:16]
    return PrecomputedBookCorpus(
        book_key=b_key, clean_chapters=clean_chs, quarantined_blocks=all_quarantine,
        chapter_hashes=ch_hashes, chapter_povs=ch_povs, chapter_locations=ch_locs,
        sentences=all_sents, cast_registry=cast_reg,
        nicknames_by_speaker={k: {nk: list(v.keys()) for nk, v in d.items()} for k, d in nick_tracker.items()},
        windows_3sent=windows_3, dynamic_params=dyn_params,
    )


def build_canonical_segment_labels(clean_chapters: list[str], declared_chapters: int = 0) -> list[str]:
    """Maps chapters cleanly: 1-to-1 when split by Chapter headers, or Ch X / Seg Y when sub-segmented."""
    total_seg = max(1, len(clean_chapters))
    if declared_chapters == 0 or total_seg in range(1, declared_chapters + 15):
        return [f"Ch {i}" for i in range(1, total_seg + 1)]
    canon_total = declared_chapters
    return [
        f"Ch {min(canon_total, max(1, int(((i - 1) * canon_total) / total_seg) + 1))} / Seg {i}"
        for i in range(1, total_seg + 1)
    ]
