# Book Scanner Suite — Live System Architecture & Senior Developer Blueprint
**Generated:** 2026-12-02 16:26:22 | **Directory:** `C:\Users\naoda\Downloads\Book Scanner`

## 1. Hardware, Runtime & Local AI Inference Environment
| Component | Detected Specification / Status |
| :--- | :--- |
| **Operating System** | Windows 11 (10.0.26300) |
| **CPU & Architecture** | Intel64 Family 6 Model 142 Stepping 10, GenuineIntel (AMD64, 8 logical cores) |
| **System Memory (RAM)** | 15.88 GB |
| **Graphics / VRAM** | Intel(R) UHD Graphics 620 (1.0 GB) | Radeon 500 Series (4.0 GB) |
| **Python Runtime** | Python 3.13.17 |
| **Ollama Inference Server** | Online (localhost:11434) |
| **Installed Ollama Models** | huihui_ai/llama3.2-abliterate:3b (2.09 GB), huihui_ai/qwen2.5-abliterate:1.5b (0.92 GB) |
| **SQLite State Store** | `books_library.db` (16.7 MB, Schema v8) |

## 2. Repurposed Industry, Academic & Agentic Techniques
| Origin Organization / Paper | Repurposed Technique | Implementation Purpose in Book Scanner |
| :--- | :--- | :--- |
| **Temporal.io** | Durable Execution, Streaming Heartbeat Stall Watchdog & Schema Versioning | Prevents socket hangs via streaming chunk timeouts, resumes interrupted scans from SQLite WAL, and purges stale cache on SCHEMA_VERSION bumps. |
| **DBOS** | ACID SQLite WAL State & Checkpoint Persistence | Persists corpus blobs, chapter digests, character wikis, and job cursors directly inside local SQLite WAL transactions. |
| **Inngest & Hatchet** | Step Memoization, Priority-First Queues & Thermal GPU Pacing | Memoizes completed outputs with SHA-256 + user_overrides.json hashes, prioritizes core leads, and inserts GPU thermal yields. |
| **Stanford RAPTOR** | Hierarchical Tree Summarization (Chapters -> Arcs -> Encyclopedia) | Clusters individual chapter digests into contiguous story arcs before synthesizing the 3-Part Story, Craft & Lore Encyclopedia. |
| **Salesforce CoD** | Chain-of-Density Iterative Compression | Compresses dense chapters into high-salience 3rd-person analytical summaries without echoing raw 2nd-person prose. |
| **BAML & DSPy** | Grammar-Constrained JSON Decoding & Target-Scoped Anchors | Uses Ollama format='json' and per-character negative identity locks to prevent pronoun flips and cross-character trait bleed. |
| **Anthropic & Reflexion** | Post-LLM Sanitizer, 4-Gram Loop Guard & Escalating Retry Policy | Rejects n-gram repetition loops, non-ASCII drift, and conversational filler, retrying with escalated repeat_penalty. |
| **BookNLP & Docling** | Narratological Plane Tagging, Archive Partitioning & Speaker Attribution | Separates main prose from polls, dice rolls, RPG stat sheets, and SCP dossiers while resolving 2nd-person 'you' and guest 1st-person POVs. |
| **Microsoft GraphRAG & Elicit** | Knowledge Graph, 4-Dim Subtext Model & Story Bible Export | Maps character co-presence, 4-Dim 'Say vs. Do vs. Next-Chapters' posturing, 3-Tier World Atlas, 13-point Continuity Audit, and .html/.md exports. |

## 3. End-to-End Execution Pipeline & Inter-Tool Communication
```text
[Launch_Book_Scanner.bat] -> Pre-flight Ollama & SQLite WAL Check -> [gui_part1.py]
  -> [Stage 1] part1_classifier.py + corpus_engine.py + ip_and_narratology_v4.py + online_lore_enricher.py + forensics_and_continuity_v3.py
     (Emits stage1_ready -> Populates all 6 GUI Workspaces immediately)
  -> [Stage 2] dual_llm_orchestrator_v3.py (1.5B JSON Digests -> VRAM Swap -> 3B Encyclopedia, Character Accordions, Relationships & Briefing)
  -> [Stage 3] Cross-Section Sync -> SQLite WAL Persistence -> Standalone .html & .md Story Bible Export
```

## 4. Live Codebase AST Inventory & Connectivity Map
**Total Python Modules:** 33 | **Total Lines of Code:** 9,502

**External Libraries Detected:** `PySide6, argparse, ast, bs4, collections, copy, csv, dataclasses, datetime, ebooklib, fitz, gc, hashlib, html, http, importlib, json, matplotlib, networkx, numpy, os, pathlib, pickle, platform, pypdf, re, scipy, sentence_transformers, shutil, sklearn, spacy, sqlite3, subprocess, sys, time, urllib, vaderSentiment`

| Module | Lines | Size | AST | Classes | Top-Level Functions | Calls Local Modules |
| :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| `book_index.py` | 178 | 8.2 KB | OK | UnifiedBookIndex | - | - |
| `build_tags_taxonomy.py` | 301 | 14.3 KB | OK | - | - | - |
| `build_taxonomy.py` | 743 | 32.7 KB | OK | - | - | - |
| `consensus_refiner.py` | 253 | 13.7 KB | OK | - | refine_with_cross_consensus | - |
| `corpus_engine.py` | 372 | 18.1 KB | OK | SentenceRecord, PrecomputedBookCorpus | _load_user_overrides, clean_and_quarantine_chapter, build_precomputed_corpus, build_canonical_segment_labels | ip_and_narratology_v4 |
| `database_migration_v3.py` | 60 | 2.5 KB | OK | - | migrate_and_clean_v3_database | - |
| `diagnostic_tracer.py` | 197 | 7.8 KB | OK | - | build_diagnostic_trace, compact_trace_for_clipboard | - |
| `dual_llm_orchestrator_v3.py` | 323 | 17.8 KB | OK | - | get_available_ollama_models, select_v3_ensemble, _sanitize_and_validate_llm_output, _ollama_generate_v3, build_canonical_anchor_sheet... | corpus_engine, database_migration_v3, forensics_and_continuity_v3, incremental_cache_v3 |
| `export_story_bible.py` | 66 | 3.5 KB | OK | - | export_book_bible_html | - |
| `expressive_normalizer.py` | 64 | 2.7 KB | OK | - | normalize_and_extract_expressive_cues | - |
| `forensics_and_continuity_v3.py` | 329 | 15.4 KB | OK | - | _expand_scene_beat, _select_density_weighted_excerpts, extract_full_book_cast_dossiers, build_full_book_relationship_graph, build_world_arcs_and_13point_continuity | corpus_engine |
| `generate_system_blueprint.py` | 219 | 11.7 KB | OK | - | get_hardware_specs, scan_codebase_ast, inspect_sqlite_state, generate_markdown_report | - |
| `gui_part1.py` | 1285 | 60.2 KB | OK | ScanWorker, BatchScanWorker, BookQAWorker, WikiSynthWorker | - | diagnostic_tracer, dual_llm_orchestrator_v3, export_story_bible, hierarchical_tree_synthesizer, library_engine, llm_wiki_synthesizer, part1_classifier, reasoning_explainer |
| `hierarchical_tree_synthesizer.py` | 347 | 17.1 KB | OK | - | check_ollama_models, _select_ensemble_models, _is_refusal, _call_ollama, _ensure_digest_table... | part1_classifier |
| `incremental_cache_v3.py` | 91 | 4.0 KB | OK | - | get_overrides_signature, ensure_v3_incremental_tables, load_or_build_corpus_v3, get_cached_char_wiki, save_cached_char_wiki... | corpus_engine, database_migration_v3 |
| `ip_and_frontmatter.py` | 375 | 16.5 KB | OK | - | extract_frontmatter_tags, detect_ip_and_crossover | - |
| `ip_and_narratology_v4.py` | 67 | 4.2 KB | OK | - | classify_narratological_plane, evaluate_ip_and_divergences | - |
| `library_engine.py` | 241 | 10.3 KB | OK | LibraryEngine | - | - |
| `llm_wiki_synthesizer.py` | 328 | 14.9 KB | OK | - | check_ollama_models, _select_ensemble_models, _is_refusal, _call_ollama, _deduplicate_snippets... | - |
| `narrative_synthesizer.py` | 195 | 10.2 KB | OK | - | synthesize_narrative_portraits | - |
| `online_lore_enricher.py` | 101 | 5.1 KB | OK | - | _fetch_wikipedia_summary, resolve_term_with_cache, enrich_report_with_online_lore | - |
| `part1_classifier.py` | 487 | 21.2 KB | OK | ZeroLLMClassifier | _strip_losing_quest_votes, load_chapters | book_index, consensus_refiner, corpus_engine, expressive_normalizer, forensics_and_continuity_v3, incremental_cache_v3, ip_and_frontmatter, ip_and_narratology_v4, narrative_synthesizer, part2_structural, part3_unicorns, part5_dynamic, story_forensics, tags_engine |
| `part2_structural.py` | 485 | 20.0 KB | OK | StructuralEngine | - | - |
| `part3_unicorns.py` | 364 | 15.6 KB | OK | UnicornEngine | - | - |
| `part5_dynamic.py` | 401 | 18.9 KB | OK | DynamicIntelligenceEngine | - | - |
| `patch_gui_telemetry.py` | 86 | 3.9 KB | OK | - | - | - |
| `patch_relationship_web.py` | 194 | 8.1 KB | OK | - | patch | - |
| `reasoning_explainer.py` | 303 | 14.4 KB | OK | - | generate_reasoning_report | scene_pov_tracker |
| `scene_pov_tracker.py` | 177 | 6.7 KB | OK | - | build_character_signatures, segment_chapter_povs, _infer_1st_person_speaker, _infer_3rd_person_focal | - |
| `startup_healthcheck.py` | 73 | 2.8 KB | OK | - | _ping_ollama | - |
| `story_forensics.py` | 530 | 25.2 KB | OK | - | run_deep_story_forensics, _analyze_power_cost, _analyze_conflict_resolution, _analyze_tone_whiplash, _extract_metaphysical_rules... | - |
| `tags_engine.py` | 133 | 4.6 KB | OK | TaggingEngine | - | - |
| `tune_from_trace.py` | 134 | 5.8 KB | OK | - | patch | - |

### SQLite Database Tables (`books_library.db`)
- **`sqlite_sequence`**: 2 rows
- **`chapter_vectors`**: 5338 rows
- **`app_settings`**: 1 rows
- **`chapter_digests`**: 60 rows
- **`active_job`**: 0 rows
- **`books`**: 1 rows
- **`corpus_cache`**: 1 rows
- **`character_wiki_cache`**: 23 rows
- **`synthesis_artifact_cache`**: 0 rows