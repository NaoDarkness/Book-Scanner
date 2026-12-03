from pathlib import Path

BASE = Path(".")


def patch(filename: str, old: str, new: str):
    p = BASE / filename
    if not p.exists():
        print(f"SKIP: {filename} not found.")
        return
    txt = p.read_text(encoding="utf-8")
    if old in txt:
        p.write_text(txt.replace(old, new, 1), encoding="utf-8")
        print(f"TUNED: {filename}")
    else:
        print(f"NOTE: Pattern already tuned or shifted in {filename}")


# 1. Ban all pronouns & voting words from NON_NAMES in part2_structural.py
patch(
    "part2_structural.py",
    '"the", "and", "but", "for", "nor", "yet", "so", "if", "then", "when",',
    '"the", "and", "but", "for", "nor", "yet", "so", "if", "then", "when",\n'
    '    "he", "him", "his", "himself", "she", "her", "hers", "herself",\n'
    '    "they", "them", "their", "theirs", "you", "your", "yours", "yourself",\n'
    '    "we", "us", "our", "ours", "it", "its", "itself", "voting", "voters",'
)

# 2. Prevent prefix-merging two characters who appear in the SAME sentence
#    AND require direct appositive/called evidence (l_cnt >= 2) for titles
patch(
    "part2_structural.py",
    '                if (\n'
    '                    len(low_a) >= 4\n'
    '                    and len(low_b) >= 3\n'
    '                    and low_a[:3] == low_b[:3]\n'
    '                    and low_a != low_b\n'
    '                ):',
    '                same_sent_pair = any(\n'
    '                    re.search(rf"\\b{re.escape(name_a)}\\b", ch[:15000])\n'
    '                    and re.search(rf"\\b{re.escape(name_b)}\\b", ch[:15000])\n'
    '                    and any(\n'
    '                        re.search(rf"\\b{re.escape(name_a)}\\b", s)\n'
    '                        and re.search(rf"\\b{re.escape(name_b)}\\b", s)\n'
    '                        for s in re.split(r"(?<=[.!?])\\s+", ch[:15000])\n'
    '                    )\n'
    '                    for ch in chapters[:10]\n'
    '                )\n'
    '                if (\n'
    '                    not same_sent_pair\n'
    '                    and len(low_a) >= 4\n'
    '                    and len(low_b) >= 3\n'
    '                    and low_a[:3] == low_b[:3]\n'
    '                    and low_a != low_b\n'
    '                ):'
)

patch(
    "part2_structural.py",
    '            for linked_title, l_cnt in alias_links.get(name_a, {}).items():\n'
    '                if l_cnt >= 2 or title_counts.get(linked_title, 0) >= 3:',
    '            for linked_title, l_cnt in alias_links.get(name_a, {}).items():\n'
    '                if l_cnt >= 2 and linked_title.lower() != f"the {name_a.lower()}":'
)

# 3. Capture multi-word epithets like "Ariel, the Shark God Witch"
patch(
    "part2_structural.py",
    '        appos_rx = re.compile(\n'
    '            r"\\b([A-Z][a-z]{2,16}),\\s+(?:the\\s+)?([A-Z][a-z]{3,18})\\b"\n'
    '        )',
    '        appos_rx = re.compile(\n'
    '            r"\\b([A-Z][a-z]{2,16}),\\s+the\\s+([A-Z][a-z]{2,16}(?:\\s+(?:of\\s+)?[A-Z][a-z]{2,16}){0,3})"\n'
    '        )'
)
# 4. Detect Interactive Quest / Reader-Voting format in part3_unicorns.py
#    and support 2nd-Person ("You") Narrator in Relationship Arcs
patch(
    "part3_unicorns.py",
    '        if epistolary_hits / num_chaps >= 0.25:\n'
    '            t_style = "Epistolary / Documents & Logs"',
    '        quest_rx = re.compile(\n'
    '            r"(?:Voting\\s+closed|voters|★\\s*\\d+/\\d+|\\[X\\]\\s+[A-Z])",\n'
    '            re.IGNORECASE\n'
    '        )\n'
    '        quest_hits = sum(1 for c in chapters if quest_rx.search(c))\n'
    '        if quest_hits / num_chaps >= 0.15:\n'
    '            t_style = "Interactive Quest / Reader-Voted Fiction"\n'
    '        elif epistolary_hits / num_chaps >= 0.25:\n'
    '            t_style = "Epistolary / Documents & Logs"'
)

patch(
    "part3_unicorns.py",
    '                if is_first_person and re.search(r"\\b(?:I|me|my)\\b", sent):\n'
    '                    present.append("Narrator (I)")',
    '                if is_first_person and re.search(r"\\b(?:I|me|my|you|your)\\b", sent, re.IGNORECASE):\n'
    '                    present.append("Narrator (Protagonist)")'
)

patch(
    "part3_unicorns.py",
    '        is_1st = (\n'
    '            structural_report.get("pov_and_tense", {}).get("pov") == "First-Person POV"\n'
    '        )',
    '        pov_val = structural_report.get("pov_and_tense", {}).get("pov", "")\n'
    '        is_1st = pov_val in {"First-Person POV", "Second-Person POV"}'
)

# 5. Enrich Warhammer 40k Primarch & Warhammer Fantasy markers in ip_and_frontmatter.py
patch(
    "ip_and_frontmatter.py",
    '    "Warhammer 40k": {\n'
    '        "parent": "Warhammer",\n'
    '        "tier1": ["astartes", "space marine", "primarch", "bolter", "emperor of mankind", "tyranid"],\n'
    '        "tier2": ["imperium", "warp", "heresy", "inquisitor", "chaos gods"]\n'
    '    },',
    '    "Warhammer 40k": {\n'
    '        "parent": "Warhammer",\n'
    '        "tier1": [\n'
    '            "astartes", "space marine", "primarch", "bolter", "emperor of mankind",\n'
    '            "tyranid", "sanguinius", "angron", "guilliman", "horus", "magnus",\n'
    '            "vulkan", "mortarion", "fulgrim", "konrad curze", "rogue trader"\n'
    '        ],\n'
    '        "tier2": ["imperium", "warp", "heresy", "inquisitor", "vox", "eldar", "terra"]\n'
    '    },\n'
    '    "Warhammer Fantasy": {\n'
    '        "parent": "Warhammer",\n'
    '        "tier1": ["von karstein", "karstein", "sigmar", "skaven", "nagash", "ulthuan", "karl franz"],\n'
    '        "tier2": ["vampire counts", "chaos wastes", "elector count", "sylvania"]\n'
    '    },'
)

print("All trace-driven precision rules applied!")
