import json

TAGS_TAXONOMY = {
    "tropes": {
        "Enemies to Lovers": {
            "anchor": "Rivals or enemies who despise each other develop romance.",
            "keywords": ["rival", "enemy", "hate", "loathe", "nemesis", "truce"],
            "regex": []
        },
        "Friends to Lovers": {
            "anchor": "Longtime best friends realize deep romantic feelings.",
            "keywords": ["best friend", "childhood", "trust", "confess", "crush"],
            "regex": []
        },
        "Grumpy x Sunshine": {
            "anchor": "Brooding stoic character paired with cheerful partner.",
            "keywords": ["scowl", "brooding", "sunshine", "cheerful", "grumpy"],
            "regex": []
        },
        "Forced Proximity / Only One Bed": {
            "anchor": "Characters trapped together or sharing a single bed.",
            "keywords": ["trapped", "snowstorm", "cabin", "handcuffed", "bunk"],
            "regex": [r"only one bed", r"share\s+(?:a|the)\s+bed"]
        },
        "Fake Dating / Marriage of Convenience": {
            "anchor": "Pretend relationship or contract marriage for benefit.",
            "keywords": ["pretend", "arrangement", "contract", "fiance", "facade"],
            "regex": [r"fake\s+(?:dating|relationship)", r"marriage\s+of\s+convenience"]
        },
        "Slow Burn Romance": {
            "anchor": "Lingering glances, restraint, and gradual romantic buildup.",
            "keywords": ["restraint", "longing", "unspoken", "tension", "yearning"],
            "regex": []
        },
        "Second Chance Romance": {
            "anchor": "Former lovers reunite years later to rekindle romance.",
            "keywords": ["ex", "years", "reunite", "heartbreak", "forgive"],
            "regex": []
        },
        "Love Triangle": {
            "anchor": "Protagonist torn between two competing romantic interests.",
            "keywords": ["jealousy", "torn", "choice", "suitor", "rivalry"],
            "regex": []
        },
        "Reverse Harem / Polyamory": {
            "anchor": "Multiple romantic partners in a shared polyamorous bond.",
            "keywords": ["harem", "polyamory", "mates", "pack", "lovers", "shared"],
            "regex": []
        },
        "LGBTQ+ / Queer Romance": {
            "anchor": "Queer, gay, lesbian, bisexual, or non-binary romance.",
            "keywords": ["queer", "gay", "lesbian", "bisexual", "pride", "boyfriend"],
            "regex": []
        },
        "Touch Her and You Die": {
            "anchor": "Possessive guardian threatening lethal wrath to protect.",
            "keywords": ["mine", "protect", "snarl", "shield", "vengeance"],
            "regex": []
        },
        "Found Family": {
            "anchor": "Ragtag misfits bonding into fiercely loyal chosen family.",
            "keywords": ["crew", "companions", "loyalty", "misfit", "comrades"],
            "regex": []
        },
        "The Chosen One / Prophecy": {
            "anchor": "Hero foretold by ancient prophecy to defeat darkness.",
            "keywords": ["prophecy", "destiny", "foretold", "chosen", "oracle"],
            "regex": []
        },
        "Secret Royalty / Hidden Heir": {
            "anchor": "Commoner discovers royal bloodline and claim to throne.",
            "keywords": ["bloodline", "heir", "throne", "birthright", "usurper"],
            "regex": []
        },
        "Magic Academy / School Life": {
            "anchor": "Students attending magic academy, dorms, exams, and duels.",
            "keywords": ["academy", "headmaster", "dormitory", "exam", "instructor"],
            "regex": []
        },
        "Tournament Arc": {
            "anchor": "Competitive arena brackets, ranked duels, and grand trials.",
            "keywords": ["tournament", "bracket", "arena", "champion", "spectators"],
            "regex": []
        },
        "System / LitRPG Interface": {
            "anchor": "Blue status screens, levels, stats, XP, and skill prompts.",
            "keywords": ["status", "level", "xp", "skill", "stats", "attribute"],
            "regex": [r"\[Level\s*\d+\]", r"Status Window|Skill Acquired"]
        },
        "System Apocalypse": {
            "anchor": "Modern Earth integrated into deadly RPG monster apocalypse.",
            "keywords": ["integration", "tutorial", "apocalypse", "monsters", "rifts"],
            "regex": [r"System\s+Integration|Tutorial\s+Begins"]
        },
        "Dungeon Crawler": {
            "anchor": "Delving into multi-floor monster labyrinths for loot.",
            "keywords": ["dungeon", "floor", "boss", "loot", "trap", "labyrinth"],
            "regex": []
        },
        "Dungeon Core / Kingdom Building": {
            "anchor": "Constructing fortresses, managing territory, and economy.",
            "keywords": ["territory", "fortress", "resources", "settlement", "upkeep"],
            "regex": []
        },
        "Reincarnation / Transmigration": {
            "anchor": "Soul reborn into a new body or fantasy world with memories.",
            "keywords": ["reincarnated", "reborn", "transmigrated", "past life", "soul"],
            "regex": []
        },
        "Time Loop / Regression": {
            "anchor": "Reliving the same day or regressing to the past to fix fate.",
            "keywords": ["loop", "reset", "regress", "timeline", "foreknowledge"],
            "regex": [r"regressed|time\s+loop"]
        },
        "Villainess / Otome Plot": {
            "anchor": "Reborn as doomed villainess scheming to avoid death flags.",
            "keywords": ["villainess", "heroine", "engagement", "annulment", "flag"],
            "regex": [r"death\s+flag|annul\s+our\s+engagement"]
        },
        "Weak to Strong": {
            "anchor": "Underdog trains relentlessly and ascends in power tiers.",
            "keywords": ["underdog", "bottleneck", "breakthrough", "ascend", "training"],
            "regex": []
        },
        "Overpowered Protagonist": {
            "anchor": "Protagonist effortlessly crushes enemies with godlike power.",
            "keywords": ["overpowered", "effortless", "annihilate", "invincible", "godlike"],
            "regex": []
        },
        "Anti-Hero / Villainous Lead": {
            "anchor": "Ruthless, pragmatic protagonist using dark methods to win.",
            "keywords": ["ruthless", "pragmatic", "manipulate", "scheme", "villain"],
            "regex": []
        },
        "Non-Human / Monster Lead": {
            "anchor": "Protagonist is a dragon, monster, undead, AI, or beast.",
            "keywords": ["claws", "scales", "evolution", "monster", "monstrous", "fangs"],
            "regex": []
        },
        "Dragons": {
            "anchor": "Fire-breathing dragons, dragon riders, hoards, and wyrms.",
            "keywords": ["dragon", "wyrm", "scales", "hoard", "rider", "dragonfire"],
            "regex": []
        },
        "Vampires": {
            "anchor": "Immortal blood-drinking vampires, fangs, covens, and night.",
            "keywords": ["vampire", "fangs", "bloodsucker", "coven", "immortal", "coffin"],
            "regex": []
        },
        "Werewolves & Shifters": {
            "anchor": "Lycanthropes, wolf packs, alphas, full moons, and shifting.",
            "keywords": ["werewolf", "shifter", "pack", "alpha", "omega", "lycan"],
            "regex": []
        },
        "Fae & Elven Courts": {
            "anchor": "Immortal faeries, High Lords, bargains, glamour, and elves.",
            "keywords": ["fae", "faerie", "glamour", "elf", "elven", "court", "bargain"],
            "regex": []
        },
        "Necromancy & Undead": {
            "anchor": "Raising skeletons, lich lords, death magic, and soul binding.",
            "keywords": ["necromancer", "skeleton", "lich", "undead", "corpse", "zombie"],
            "regex": []
        },
        "Alchemy & Crafting": {
            "anchor": "Brewing potions, forging enchanted weapons, and runesmithing.",
            "keywords": ["alchemy", "potion", "forge", "blacksmith", "rune", "enchant"],
            "regex": []
        },
        "Gods & Deities": {
            "anchor": "Pantheons of gods, divine blessings, avatars, and celestial war.",
            "keywords": ["god", "goddess", "deity", "pantheon", "divine", "temple"],
            "regex": []
        },
        "Assassins & Guilds": {
            "anchor": "Shadowy assassin guilds, poison contracts, and stealth kills.",
            "keywords": ["assassin", "guild", "contract", "poison", "dagger", "stealth"],
            "regex": []
        },
        "Pirates & Nautical": {
            "anchor": "Pirate captains, galleons, naval cannons, and treasure maps.",
            "keywords": ["pirate", "galleon", "captain", "crew", "cannon", "treasure"],
            "regex": []
        },
        "Politics & Court Intrigue": {
            "anchor": "Noble houses scheming for power, espionage, and succession.",
            "keywords": ["noble", "duke", "scheming", "faction", "council", "treason"],
            "regex": []
        },
        "Artificial Intelligence & Robots": {
            "anchor": "Sentient AI, androids, machine consciousness, and robotics.",
            "keywords": ["android", "ai", "algorithm", "sentient", "robot", "mainframe"],
            "regex": []
        },
        "Cybernetics & Augmentation": {
            "anchor": "Bionic limbs, neural implants, chrome upgrades, and hacking.",
            "keywords": ["cybernetic", "implant", "neural", "chrome", "bionic", "hacker"],
            "regex": []
        },
        "Mecha & Powered Armor": {
            "anchor": "Piloting giant combat robots, exosuits, and mech squadrons.",
            "keywords": ["mech", "mecha", "cockpit", "exosuit", "reactor", "chassis"],
            "regex": []
        },
        "Virtual Reality / VRMMO": {
            "anchor": "Players logging into full-dive virtual reality video games.",
            "keywords": ["vr", "vrmmo", "avatar", "headset", "server", "player"],
            "regex": []
        },
        "Space Exploration & Starships": {
            "anchor": "Deep space voyages, alien planets, warp drives, and crews.",
            "keywords": ["starship", "warp", "planet", "orbit", "captain", "airlock"],
            "regex": []
        },
        "Apocalypse & Survival": {
            "anchor": "Scavenging food, shelter, and weapons in a ruined world.",
            "keywords": ["scavenge", "survivors", "rations", "bunker", "wasteland"],
            "regex": []
        },
        "Heist / Mastermind Crew": {
            "anchor": "Specialized thieves executing an elaborate vault infiltration.",
            "keywords": ["vault", "blueprint", "infiltrate", "con", "safecracker"],
            "regex": []
        },
        "Revenge Quest": {
            "anchor": "Protagonist hunting down traitors to exact ruthless vengeance.",
            "keywords": ["revenge", "vengeance", "betrayal", "avenge", "payback"],
            "regex": []
        },
        "Unreliable Narrator / Amnesia": {
            "anchor": "Narrator hiding dark truths, memory loss, or hallucinations.",
            "keywords": ["amnesia", "forgot", "blackout", "hallucination", "delusion"],
            "regex": []
        }
    },
    "moods": {
        "Dark & Gritty": {
            "anchor": "Bleak, ruthless, violent atmosphere with despair and cruelty.",
            "keywords": ["blood", "bleak", "despair", "cruel", "corpse", "grim"]
        },
        "Tense & Fast-Paced": {
            "anchor": "Relentless suspense, ticking clocks, chases, and danger.",
            "keywords": ["sprint", "heartbeat", "ambush", "panic", "escape", "urgent"]
        },
        "Adventurous & Epic": {
            "anchor": "Sweeping journeys, grand battles, exploration, and quests.",
            "keywords": ["quest", "horizon", "expedition", "journey", "battle", "realm"]
        },
        "Emotional & Melancholic": {
            "anchor": "Heartbreaking grief, longing, bittersweet memories, and tears.",
            "keywords": ["tears", "grief", "ache", "longing", "sorrow", "heartbreak"]
        },
        "Hopeful & Cozy": {
            "anchor": "Warm, comforting atmosphere centered on tea, friendship, joy.",
            "keywords": ["warmth", "smile", "tea", "laughter", "gentle", "comfort"]
        },
        "Humorous & Witty": {
            "anchor": "Sarcastic banter, comedic mishaps, absurdity, and jokes.",
            "keywords": ["laugh", "grin", "sarcasm", "ridiculous", "joke", "banter"]
        }
    },
    "heat_levels": {
        "Explicit / High Spice": {
            "anchor": "Explicit sexual scenes, graphic erotic intimacy, passion.",
            "keywords": ["moan", "groan", "thrust", "naked", "climax", "erotic"],
            "regex": [r"\b(?:cock|pussy|clit|erection|orgasm|nipples)\b"]
        },
        "Sensual / Steamy": {
            "anchor": "Passionate kissing, romantic tension, sensual intimacy.",
            "keywords": ["kissed", "breathless", "caress", "desire", "embrace"],
            "regex": []
        }
    },
    "content_warnings": {
        "Graphic Violence & Gore": {
            "anchor": "Visceral bloodshed, mutilation, torture, severed limbs.",
            "keywords": ["gore", "entrails", "severed", "mutilated", "torture"],
            "regex": []
        },
        "Strong Profanity": {
            "anchor": "Frequent harsh swearing and explicit curses in dialogue.",
            "keywords": ["fuck", "shit", "bitch", "bastard", "asshole"],
            "regex": [r"\b(?:fuck\w*|shit\w*|bitch\w*|motherfuck\w*)\b"]
        },
        "Abuse & Trauma": {
            "anchor": "Domestic abuse, captivity, psychological torment, trauma.",
            "keywords": ["abuse", "captive", "trauma", "assault", "torment"],
            "regex": []
        },
        "Death & Grief": {
            "anchor": "Major character deaths, funerals, mourning, bereavement.",
            "keywords": ["funeral", "grave", "coffin", "mourning", "corpse"],
            "regex": []
        }
    }
}

if __name__ == "__main__":
    with open("tags_taxonomy.json", "w", encoding="utf-8") as f:
        json.dump(TAGS_TAXONOMY, f, indent=2)
    print(f"Saved tags_taxonomy.json ({len(TAGS_TAXONOMY['tropes'])} tags).")
