import json

TAXONOMY = {
    "Fantasy": {
        "anchor": (
            "Magic systems, mythical creatures, supernatural powers, "
            "enchanted artifacts, spells, and fantastical worlds."
        ),
        "keywords": [
            "magic", "spell", "mana", "sword", "kingdom", "dragon",
            "fae", "curse", "prophecy", "ritual", "sorcerer", "enchanted",
            "wizard", "mage", "rune", "alchemy", "guild", "throne",
            "realm", "elf", "dwarf", "goblin", "demon", "summon",
            "arcane", "potion", "relic", "blade", "quest", "immortal"
        ],
        "subgenres": {
            "High / Epic Fantasy": {
                "bisac": "FIC009020 - FICTION / Fantasy / Epic",
                "anchor": (
                    "Expansive secondary world with deep lore, ancient "
                    "prophecies, warring kingdoms, and world-saving quests."
                ),
                "keywords": [
                    "throne", "realm", "empire", "prophecy", "citadel",
                    "elders", "relic", "legion", "crown", "continent"
                ],
                "regex": []
            },
            "Portal Fantasy / Isekai": {
                "bisac": "FIC009120 - FICTION / Fantasy / Portal",
                "anchor": (
                    "Protagonist from modern Earth transported, summoned, or "
                    "reincarnated into another world with magic and monsters."
                ),
                "keywords": [
                    "summoned", "reincarnated", "earth", "transmigrated",
                    "world", "goddess", "hero", "truck", "awakened", "foreign"
                ],
                "regex": [
                    r"another\s+world|previous\s+life|past\s+life"
                ]
            },
            "Urban Fantasy": {
                "bisac": "FIC009060 - FICTION / Fantasy / Urban",
                "anchor": (
                    "Supernatural creatures, magic, vampires, and fae "
                    "operating secretly inside a modern city."
                ),
                "keywords": [
                    "detective", "precinct", "apartment", "vampire",
                    "werewolf", "ward", "glamour", "asphalt", "alley", "neon"
                ],
                "regex": []
            },
            "Dark Fantasy / Grimdark": {
                "bisac": "FIC009010 - FICTION / Fantasy / Dark Fantasy",
                "anchor": (
                    "Bleak, brutal fantasy filled with morally gray "
                    "antiheroes, graphic violence, and cynical politics."
                ),
                "keywords": [
                    "blood", "rot", "corpse", "mercenary", "slaughter",
                    "betrayal", "bleak", "ash", "gallows", "ruthless"
                ],
                "regex": []
            },
            "Sword & Sorcery": {
                "bisac": "FIC009090 - FICTION / Fantasy / Sword & Sorcery",
                "anchor": (
                    "Visceral personal battles, sellswords, thieves, "
                    "ancient ruins, dark sorcerers, and perilous treasure."
                ),
                "keywords": [
                    "sellsword", "broadsword", "tavern", "sorcerer", "tomb",
                    "thief", "mercenary", "blade", "steel", "plunder"
                ],
                "regex": []
            },
            "LitRPG / GameLit": {
                "bisac": "FIC009100 - FICTION / Fantasy / LitRPG",
                "anchor": (
                    "Video game mechanics, system notifications, XP, "
                    "character stats, skill trees, and dungeon crawling."
                ),
                "keywords": [
                    "mana", "stamina", "agility", "intelligence", "inventory",
                    "dungeon", "boss", "quest", "xp", "skill", "level"
                ],
                "regex": [
                    r"\[Level\s*\d+\]",
                    r"(HP|MP|SP)\s*:\s*\d+\s*/\s*\d+",
                    r"\+\d+\s*(Strength|Agility|Dexterity|Intelligence)",
                    r"System Notification|Status Window|Skill Acquired"
                ]
            },
            "Xianxia / Progression Fantasy": {
                "bisac": "FIC009070 - FICTION / Fantasy / Asian Myth",
                "anchor": (
                    "Martial artists cultivating spiritual qi, forming golden "
                    "cores, refining pills, and ascending in power."
                ),
                "keywords": [
                    "qi", "dantian", "meridians", "sect", "elder", "dao",
                    "tribulation", "pill", "immortal", "breakthrough", "realm"
                ],
                "regex": [
                    r"(Qi|Spirit)\s+(Condensation|Refining|Realm)",
                    r"Foundation Establishment|Golden Core|Nascent Soul",
                    r"Junior Brother|Senior Sister|Sect Master"
                ]
            },
            "Cozy Fantasy": {
                "bisac": "FIC009110 - FICTION / Fantasy / Cozy",
                "anchor": (
                    "Low-stakes, heartwarming magical life focused on "
                    "running a shop, tavern, or bakery and found family."
                ),
                "keywords": [
                    "bakery", "tavern", "tea", "pastry", "hearth",
                    "garden", "warmth", "neighbor", "brew", "cottage"
                ],
                "regex": []
            }
        }
    },
    "Science Fiction": {
        "anchor": (
            "Futuristic technology, space exploration, AI, cybernetics, "
            "time travel, alien worlds, and scientific speculation."
        ),
        "keywords": [
            "starship", "orbit", "android", "quantum", "laser",
            "colony", "alien", "void", "protocol", "reactor", "galaxy",
            "spaceship", "planet", "cybernetic", "ai", "robot", "laser",
            "hyperspace", "warp", "nebula", "asteroid", "shuttle",
            "nanotech", "clone", "mutant", "simulation", "hologram",
            "sensor", "airlock", "terran"
        ],
        "subgenres": {
            "Space Opera": {
                "bisac": "FIC028030 - FICTION / Science Fiction / Space Opera",
                "anchor": (
                    "Grand-scale galactic adventures, interstellar empires, "
                    "starfleets, space battles, and hyperspace."
                ),
                "keywords": [
                    "fleet", "admiral", "hyperspace", "sector", "cruiser",
                    "federation", "nebula", "bridge", "jump", "armada"
                ],
                "regex": [
                    r"light-?years?",
                    r"(Star|Imperial|Colonial)\s+(Fleet|Cruiser|Empire)"
                ]
            },
            "Cyberpunk": {
                "bisac": "FIC028080 - FICTION / Science Fiction / Cyberpunk",
                "anchor": (
                    "High-tech, low-life dystopian cities controlled by "
                    "megacorporations, hackers, and neural implants."
                ),
                "keywords": [
                    "chrome", "neural", "hacker", "megacorp", "cyberspace",
                    "implant", "neon", "netrunner", "synthetic", "deck"
                ],
                "regex": [
                    r"neural\s+(link|interface|jack)",
                    r"cybernetic\s+(arm|eye|implant)"
                ]
            },
            "Dystopian / Post-Apocalyptic": {
                "bisac": "FIC028070 - FICTION / Science Fiction / Apocalyptic",
                "anchor": (
                    "Survivors scavenging ruins, battling radiation, raiders, "
                    "or resisting totalitarian regimes after collapse."
                ),
                "keywords": [
                    "wasteland", "scavenger", "radiation", "bunker", "ruins",
                    "rations", "raiders", "ash", "outpost", "regime"
                ],
                "regex": []
            },
            "Military Sci-Fi": {
                "bisac": "FIC028050 - FICTION / Science Fiction / Military",
                "anchor": (
                    "Futuristic soldiers in powered armor fighting "
                    "interstellar wars and planetary drop-pod assaults."
                ),
                "keywords": [
                    "squad", "platoon", "drop", "armor", "ordnance",
                    "sergeant", "orbital", "tactical", "recon", "casualties"
                ],
                "regex": []
            },
            "First Contact / Alien Invasion": {
                "bisac": "FIC028090 - FICTION / Science Fiction / Alien Contact",
                "anchor": (
                    "Humanity encountering extraterrestrial intelligence, "
                    "decoding alien languages, or surviving invasion."
                ),
                "keywords": [
                    "extraterrestrial", "xenobiology", "signal", "mothership",
                    "translator", "species", "diplomat", "vessel", "beacon"
                ],
                "regex": []
            },
            "Time Travel / Alternate History": {
                "bisac": "FIC028100 - FICTION / Science Fiction / Time Travel",
                "anchor": (
                    "Temporal paradoxes, time loops, time machines, or "
                    "divergent timelines where historical events changed."
                ),
                "keywords": [
                    "timeline", "paradox", "loop", "century", "era",
                    "chronology", "past", "future", "alter", "divergence"
                ],
                "regex": []
            }
        }
    },
    "Romance": {
        "anchor": (
            "Developing romantic attraction, emotional intimacy, "
            "relationship tension, longing, and a romantic bond."
        ),
        "keywords": [
            "kiss", "heartbeat", "blush", "gaze", "touch",
            "breath", "desire", "love", "ache", "embrace", "passion",
            "lover", "romance", "crush", "caress", "lips", "whisper",
            "longing", "jealousy", "mate", "darling", "sweetheart",
            "wedding", "fiance", "intimate", "tender", "attraction",
            "flirt", "chemistry", "devotion"
        ],
        "subgenres": {
            "Contemporary Romance": {
                "bisac": "FIC027020 - FICTION / Romance / Contemporary",
                "anchor": (
                    "Modern love story involving workplace dynamics, small "
                    "towns, fake dating, or second-chance romance."
                ),
                "keywords": [
                    "texted", "coffee", "apartment", "wedding", "date",
                    "boyfriend", "girlfriend", "office", "bar", "crush"
                ],
                "regex": []
            },
            "Historical Romance": {
                "bisac": "FIC027050 - FICTION / Romance / Historical",
                "anchor": (
                    "Courtship in Regency or Victorian society involving "
                    "balls, dukes, debutantes, and marriage arrangements."
                ),
                "keywords": [
                    "duke", "viscount", "ballroom", "carriage", "corset",
                    "season", "dowry", "parlor", "chaperone", "scandal"
                ],
                "regex": [
                    r"Lord\s+[A-Z][a-z]+",
                    r"Lady\s+[A-Z][a-z]+",
                    r"Your Grace|My Lord"
                ]
            },
            "Romantasy / Paranormal Romance": {
                "bisac": "FIC027120 - FICTION / Romance / Fantasy",
                "anchor": (
                    "Fantasy worlds featuring fae courts, vampires, shifters, "
                    "fated mates, magical bonds, and slow-burn tension."
                ),
                "keywords": [
                    "mate", "bond", "fae", "wings", "pack",
                    "alpha", "fangs", "court", "magic", "mark"
                ],
                "regex": [
                    r"mating\s+bond",
                    r"High\s+(Lord|Lady|Fae)"
                ]
            },
            "Romantic Suspense": {
                "bisac": "FIC027110 - FICTION / Romance / Suspense",
                "anchor": (
                    "Passionate romance intertwined with murder investigations, "
                    "bodyguards, stalking, and life-or-death danger."
                ),
                "keywords": [
                    "bodyguard", "protect", "witness", "threat", "agent",
                    "danger", "safe", "gunshot", "suspect", "shield"
                ],
                "regex": []
            },
            "Dark Romance": {
                "bisac": "FIC027350 - FICTION / Romance / Dark",
                "anchor": (
                    "Taboo, obsessive romance featuring ruthless antiheroes, "
                    "captor dynamics, mafias, and psychological possession."
                ),
                "keywords": [
                    "obsession", "mafia", "captive", "merciless", "claim",
                    "sin", "darkness", "punish", "brat", "kneel"
                ],
                "regex": []
            },
            "Sports Romance": {
                "bisac": "FIC027310 - FICTION / Romance / Sports",
                "anchor": (
                    "Romance centered around professional or college "
                    "athletes, hockey, football, and championships."
                ),
                "keywords": [
                    "rink", "puck", "coach", "jersey", "playoffs",
                    "stadium", "draft", "teammate", "locker", "season"
                ],
                "regex": []
            }
        }
    },
    "Mystery": {
        "anchor": (
            "Investigative puzzle solving a murder or crime by gathering "
            "clues, interrogating suspects, and uncovering motives."
        ),
        "keywords": [
            "clue", "suspect", "alibi", "murder", "corpse",
            "detective", "witness", "evidence", "motive", "crime",
            "investigate", "autopsy", "forensics", "precinct", "sheriff",
            "interrogation", "victim", "killer", "culprit", "sleuth",
            "poison", "fingerprint", "warrant", "homicide", "case",
            "mystery", "disappearance", "cold case", "innocent", "guilty"
        ],
        "subgenres": {
            "Cozy Mystery": {
                "bisac": "FIC022070 - FICTION / Mystery & Detective / Cozy",
                "anchor": (
                    "Lighthearted small-town murder solved by an amateur "
                    "sleuth with quirky neighbors and zero gore."
                ),
                "keywords": [
                    "shop", "sheriff", "gossip", "recipe", "cat",
                    "mayor", "inn", "tea", "clue", "neighbor"
                ],
                "regex": []
            },
            "Police Procedural": {
                "bisac": "FIC022020 - FICTION / Mystery / Police Procedural",
                "anchor": (
                    "Law enforcement detectives using forensics, autopsy "
                    "reports, warrants, and squad teamwork."
                ),
                "keywords": [
                    "precinct", "autopsy", "forensics", "warrant", "homicide",
                    "sergeant", "interrogation", "badge", "ballistics", "dna"
                ],
                "regex": [
                    r"Detective\s+[A-Z][a-z]+",
                    r"Miranda\s+rights|search\s+warrant"
                ]
            },
            "Hardboiled / Noir": {
                "bisac": "FIC022010 - FICTION / Mystery / Hard-Boiled",
                "anchor": (
                    "Cynical private investigators navigating corrupt cities, "
                    "femme fatales, smoky bars, and underworld conspiracies."
                ),
                "keywords": [
                    "whiskey", "bourbon", "broad", "dame", "revolver",
                    "alley", "bribe", "corrupt", "client", "rain"
                ],
                "regex": []
            },
            "Whodunit / Locked Room": {
                "bisac": "FIC022040 - FICTION / Mystery / Traditional",
                "anchor": (
                    "Classic puzzle mystery set in an isolated estate or "
                    "sealed room where every guest has a secret motive."
                ),
                "keywords": [
                    "manor", "inheritance", "poison", "study", "will",
                    "butler", "guest", "locked", "parlor", "suspects"
                ],
                "regex": []
            }
        }
    },
    "Thriller & Suspense": {
        "anchor": (
            "Fast-paced, high-stakes tension driven by ticking clocks, "
            "psychological manipulation, espionage, and constant peril."
        ),
        "keywords": [
            "agent", "target", "hostage", "ransom", "escape",
            "surveillance", "assassin", "conspiracy", "deadline", "panic",
            "paranoia", "stalker", "operative", "classified", "ambush",
            "bomb", "gunfire", "threat", "blackmail", "kidnap",
            "betrayal", "double agent", "covert", "extraction", "danger",
            "chase", "trap", "survival", "urgent", "terrorist"
        ],
        "subgenres": {
            "Psychological / Domestic Thriller": {
                "bisac": "FIC031080 - FICTION / Thrillers / Psychological",
                "anchor": (
                    "Paranoia, gaslighting, unreliable narrators, hidden "
                    "marital secrets, and claustrophobic mind games."
                ),
                "keywords": [
                    "husband", "wife", "diary", "therapist", "paranoia",
                    "affair", "basement", "liar", "memory", "stalker"
                ],
                "regex": []
            },
            "Espionage / Political Thriller": {
                "bisac": "FIC031020 - FICTION / Thrillers / Espionage",
                "anchor": (
                    "Intelligence agencies, double agents, covert operations, "
                    "classified intelligence, and government cover-ups."
                ),
                "keywords": [
                    "cia", "mi6", "operative", "dossier", "embassy",
                    "senator", "classified", "mole", "extraction", "briefing"
                ],
                "regex": []
            },
            "Legal / Medical / Technothriller": {
                "bisac": "FIC031070 - FICTION / Thrillers / Technological",
                "anchor": (
                    "High-stakes courtroom battles, deadly viral outbreaks, "
                    "rogue bio-labs, or cyberwarfare threats."
                ),
                "keywords": [
                    "verdict", "jury", "pathogen", "quarantine", "virus",
                    "firewall", "satellite", "plaintiff", "vaccine", "server"
                ],
                "regex": []
            }
        }
    },
    "Horror": {
        "anchor": (
            "Stories designed to evoke terror, dread, and panic through "
            "ghosts, demons, monsters, curses, or cosmic madness."
        ),
        "keywords": [
            "scream", "terror", "nightmare", "demon", "ghost",
            "blood", "shadow", "curse", "monster", "flesh", "dread",
            "haunted", "corpse", "gore", "zombie", "cult", "ritual",
            "possession", "exorcism", "abyss", "madness", "creepy",
            "phantom", "skeleton", "rot", "mutilated", "horror",
            "apparition", "graveyard", "stalking"
        ],
        "subgenres": {
            "Supernatural / Haunted House": {
                "bisac": "FIC015020 - FICTION / Horror / Ghost",
                "anchor": (
                    "Malevolent spirits, demonic possessions, haunted manors, "
                    "exorcisms, and cursed family heirlooms."
                ),
                "keywords": [
                    "attic", "cellar", "priest", "exorcism", "apparition",
                    "poltergeist", "ritual", "whisper", "seance", "haunted"
                ],
                "regex": []
            },
            "Gothic / Psychological Horror": {
                "bisac": "FIC015010 - FICTION / Gothic",
                "anchor": (
                    "Crumbling ancestral estates, creeping madness, guilt, "
                    "hallucinations, isolation, and atmospheric dread."
                ),
                "keywords": [
                    "manor", "portraits", "asylum", "madness", "fog",
                    "ancestral", "corridor", "candle", "delusion", "crypt"
                ],
                "regex": []
            },
            "Cosmic / Folk Horror": {
                "bisac": "FIC015030 - FICTION / Horror / Occult & Supernatural",
                "anchor": (
                    "Ancient eldritch gods driving humans to madness, or "
                    "isolated rural villages practicing pagan rituals."
                ),
                "keywords": [
                    "cult", "eldritch", "altar", "madness", "tentacles",
                    "harvest", "pagan", "abyss", "woods", "offering"
                ],
                "regex": []
            },
            "Slasher / Survival / Zombie Horror": {
                "bisac": "FIC015040 - FICTION / Horror / Zombies",
                "anchor": (
                    "Relentless masked killers stalking victims, grotesque "
                    "mutations, or survivors barricaded against zombies."
                ),
                "keywords": [
                    "zombie", "infected", "bite", "machete", "barricade",
                    "horde", "chainsaw", "cabin", "gore", "entrails"
                ],
                "regex": []
            }
        }
    },
    "Historical Fiction": {
        "anchor": (
            "Fictional narratives grounded in real past eras, historical "
            "wars, royal courts, and authentic period detail."
        ),
        "keywords": [
            "century", "war", "king", "queen", "emperor",
            "soldier", "village", "church", "horse", "letter", "plague",
            "trench", "regiment", "dynasty", "monarch", "peasant", "castle",
            "carriage", "musket", "cathedral", "empire", "revolution",
            "colonial", "victorian", "medieval", "ancient", "crown",
            "parish", "duke", "siege"
        ],
        "subgenres": {
            "Military / War Historical": {
                "bisac": "FIC014050 - FICTION / Historical / World War II",
                "anchor": (
                    "Soldiers, trenches, naval battles, and strategic "
                    "campaigns during WWII, Civil War, or ancient wars."
                ),
                "keywords": [
                    "trench", "regiment", "artillery", "nazi", "allies",
                    "cavalry", "musket", "battalion", "front", "siege"
                ],
                "regex": []
            },
            "Royal Court / Family Saga": {
                "bisac": "FIC014020 - FICTION / Historical / Renaissance",
                "anchor": (
                    "Multi-generational family epics, Tudor intrigue, and "
                    "sweeping historical drama across decades."
                ),
                "keywords": [
                    "dynasty", "heir", "court", "cathedral", "estate",
                    "generation", "coronation", "treason", "merchant", "parish"
                ],
                "regex": []
            }
        }
    },
    "Action & Adventure": {
        "anchor": (
            "High-energy physical quests, treasure hunts, swashbuckling "
            "duels, wilderness survival, heists, and expeditions."
        ),
        "keywords": [
            "treasure", "expedition", "jungle", "pirate", "escape",
            "climb", "ambush", "compass", "canyon", "rapids",
            "duel", "swordsman", "heist", "outlaw", "frontier", "galleon",
            "shipwreck", "island", "ruins", "survival", "wilderness",
            "mercenary", "archer", "stealth", "battle", "rescue",
            "voyage", "map", "caverns", "cliff"
        ],
        "subgenres": {
            "Survival / Lost World": {
                "bisac": "FIC002000 - FICTION / Action & Adventure",
                "anchor": (
                    "Stranded explorers battling extreme cold, shipwrecks, "
                    "uncharted jungles, and ancient temple ruins."
                ),
                "keywords": [
                    "shipwreck", "island", "ruins", "temple", "frostbite",
                    "shelter", "compass", "expedition", "starvation", "cliff"
                ],
                "regex": []
            },
            "Swashbuckler / Western / Heist": {
                "bisac": "FIC033000 - FICTION / Westerns",
                "anchor": (
                    "High-seas piracy, frontier gunslingers, outlaws, martial "
                    "arts tournaments, or intricate bank heists."
                ),
                "keywords": [
                    "galleon", "cutlass", "sheriff", "saloon", "outlaw",
                    "vault", "crew", "blueprint", "gold", "duel"
                ],
                "regex": []
            }
        }
    },
    "Contemporary / Realistic Fiction": {
        "anchor": (
            "Grounded modern-day stories exploring realistic human "
            "relationships, coming-of-age, and everyday life."
        ),
        "keywords": [
            "school", "college", "family", "mother", "father",
            "friend", "job", "town", "summer", "apartment", "memory",
            "campus", "dorm", "professor", "neighborhood", "coffee",
            "bookshop", "community", "graduation", "teenager", "parents",
            "sister", "brother", "kitchen", "grocery", "commute",
            "smartphone", "career", "hometown", "childhood"
        ],
        "subgenres": {
            "Coming-of-Age / Campus": {
                "bisac": "FIC043000 - FICTION / Coming of Age",
                "anchor": (
                    "Teenagers or college students navigating high school, "
                    "dorms, first heartbreak, identity, and growing up."
                ),
                "keywords": [
                    "campus", "dorm", "professor", "prom", "semester",
                    "freshman", "graduation", "homework", "locker", "teenager"
                ],
                "regex": []
            },
            "Slice of Life / UpLit": {
                "bisac": "FIC045000 - FICTION / Family Life",
                "anchor": (
                    "Heartwarming stories about community, bookshops, second "
                    "chances, found family, and quiet personal growth."
                ),
                "keywords": [
                    "bookshop", "cafe", "neighbor", "garden", "community",
                    "recipe", "letter", "volunteer", "kindness", "dog"
                ],
                "regex": []
            }
        }
    },
    "Literary Fiction": {
        "anchor": (
            "Introspective, prose-driven narratives exploring philosophy, "
            "social class, psychological depth, and human condition."
        ),
        "keywords": [
            "solitude", "existence", "consciousness", "memory", "melancholy",
            "silence", "meaning", "society", "alienation", "grief",
            "mortality", "conscience", "reflection", "perception", "truth",
            "immigrant", "poverty", "labor", "class", "ancestor",
            "nostalgia", "despair", "irony", "identity", "heritage",
            "humanity", "yearning", "fragile", "transience", "philosophy"
        ],
        "subgenres": {
            "Philosophical / Psychological": {
                "bisac": "FIC019000 - FICTION / Literary",
                "anchor": (
                    "Deeply internal meditations on morality, free will, "
                    "mortality, memory, and fragmented human perception."
                ),
                "keywords": [
                    "mortality", "nihilism", "conscience", "absurd", "soul",
                    "reflection", "perception", "truth", "despair", "irony"
                ],
                "regex": []
            },
            "Social Realism / Experimental": {
                "bisac": "FIC051000 - FICTION / Cultural Heritage",
                "anchor": (
                    "Unflinching portraits of working-class struggle, "
                    "immigrant identity, or fragmented storytelling."
                ),
                "keywords": [
                    "factory", "tenement", "immigrant", "poverty", "labor",
                    "border", "dialect", "class", "ancestor", "protest"
                ],
                "regex": []
            }
        }
    },
    "Comedy / Satire": {
        "anchor": (
            "Humorous stories built on witty banter, absurd "
            "misunderstandings, farce, parody, and satirical critique."
        ),
        "keywords": [
            "laugh", "ridiculous", "absurd", "joke", "hilarious",
            "prank", "sarcasm", "fiasco", "chaos", "clumsy",
            "banter", "snicker", "chuckle", "comedy", "irony", "satire",
            "parody", "disguise", "nonsense", "idiots", "bureaucracy",
            "hypocrisy", "blunder", "farce", "wit", "amusing",
            "silly", "ludicrous", "mockery", "giggle"
        ],
        "subgenres": {
            "Parody / Farce / Absurdist": {
                "bisac": "FIC016000 - FICTION / Humorous / General",
                "anchor": (
                    "Slapstick chaos, mistaken identities, spoofed genre "
                    "cliches, and surreal comedic escalation."
                ),
                "keywords": [
                    "disguise", "mayor", "pigeon", "chaos", "idiots",
                    "bureaucracy", "nonsense", "accident", "explosion", "fool"
                ],
                "regex": []
            },
            "Political / Social Satire": {
                "bisac": "FIC052000 - FICTION / Satire",
                "anchor": (
                    "Biting irony mocking corporate culture, politicians, "
                    "billionaires, influencers, and modern institutions."
                ),
                "keywords": [
                    "ceo", "synergy", "politician", "media", "scandal",
                    "committee", "influencer", "branding", "hypocrisy", "elite"
                ],
                "regex": []
            }
        }
    },
    "Drama / Tragedy": {
        "anchor": (
            "Emotionally heavy interpersonal conflict centered on family "
            "secrets, grief, moral dilemmas, and tragic downfall."
        ),
        "keywords": [
            "grief", "divorce", "funeral", "secret", "betrayal",
            "tears", "regret", "guilt", "hospital", "custody",
            "sibling", "estranged", "diagnosis", "affair", "inheritance",
            "forgive", "reunion", "addiction", "ruin", "prison",
            "bankruptcy", "tragic", "sorrow", "mourning", "heartbreak",
            "conflict", "trauma", "despair", "suffering", "loss"
        ],
        "subgenres": {
            "Family Drama / Melodrama": {
                "bisac": "FIC044000 - FICTION / Drama",
                "anchor": (
                    "Tense family reunions, estranged siblings, terminal "
                    "illness, inheritance battles, and household secrets."
                ),
                "keywords": [
                    "sibling", "estranged", "funeral", "diagnosis", "custody",
                    "affair", "inheritance", "forgive", "reunion", "debt"
                ],
                "regex": []
            },
            "Modern Tragedy": {
                "bisac": "FIC041000 - FICTION / Psychological",
                "anchor": (
                    "A protagonist's fatal flaw, addiction, hubris, or "
                    "circumstances driving an inevitable collapse."
                ),
                "keywords": [
                    "addiction", "ruin", "hubris", "prison", "bankruptcy",
                    "collapse", "doom", "tragic", "irreversible", "abyss"
                ],
                "regex": []
            }
        }
    }
}
if __name__ == "__main__":
    with open("taxonomy.json", "w", encoding="utf-8") as f:
        json.dump(TAXONOMY, f, indent=2)
    total_subs = sum(len(g["subgenres"]) for g in TAXONOMY.values())
    print(f"Saved taxonomy.json ({len(TAXONOMY)} genres, {total_subs} subs).")