import ast
import http.client
import json
import os
import platform
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_FILE = BASE_DIR / "LIVE_ARCHITECTURE_BLUEPRINT.md"


def get_hardware_specs() -> dict:
    specs = {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "cpu_cores_logical": os.cpu_count() or 0,
        "ram_total_gb": "Unknown",
        "gpu_name": "Unknown",
        "python_version": platform.python_version(),
        "ollama_status": "Offline / Unreachable",
        "ollama_models": [],
    }
    try:
        ps_cmd = (
            "Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory | ConvertTo-Json; "
            "Write-Output '---SPLIT---'; "
            "Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM | ConvertTo-Json"
        )
        raw = subprocess.check_output(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=6, text=True)
        parts = raw.split("---SPLIT---")
        if len(parts) == 2:
            cs = json.loads(parts[0].strip())
            if isinstance(cs, list):
                cs = cs[0]
            mem_bytes = int(cs.get("TotalPhysicalMemory", 0))
            if mem_bytes > 0:
                specs["ram_total_gb"] = f"{round(mem_bytes / (1024 ** 3), 2)} GB"
            vc = json.loads(parts[1].strip())
            if isinstance(vc, dict):
                vc = [vc]
            gpus = []
            for g in vc:
                nm = g.get("Name", "Unknown GPU")
                vram_b = int(g.get("AdapterRAM") or 0)
                vram_str = f"{round(vram_b / (1024 ** 3), 2)} GB" if vram_b > 0 else "Shared/System"
                gpus.append(f"{nm} ({vram_str})")
            if gpus:
                specs["gpu_name"] = " | ".join(gpus)
    except Exception:
        pass
    try:
        conn = http.client.HTTPConnection("localhost", 11434, timeout=2.5)
        conn.request("GET", "/api/tags")
        resp = conn.getresponse()
        if resp.status == 200:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            specs["ollama_status"] = "Online (localhost:11434)"
            for m in data.get("models", []):
                sz_gb = round(m.get("size", 0) / (1024 ** 3), 2)
                specs["ollama_models"].append(f"{m.get('name')} ({sz_gb} GB)")
        conn.close()
    except Exception:
        pass
    return specs
def scan_codebase_ast(base_dir: Path) -> dict:
    py_files = sorted(base_dir.glob("*.py"))
    local_mod_names = {p.stem for p in py_files}
    modules_info = []
    all_external_imports = set()
    dependency_edges = []

    for p in py_files:
        src = p.read_text(encoding="utf-8", errors="ignore")
        lines = src.splitlines()
        info = {
            "file": p.name,
            "stem": p.stem,
            "lines": len(lines),
            "size_kb": round(p.stat().st_size / 1024, 1),
            "ast_valid": True,
            "syntax_error": "",
            "classes": [],
            "functions": [],
            "local_imports": [],
            "external_imports": [],
        }
        try:
            tree = ast.parse(src, filename=p.name)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    info["classes"].append(node.name)
                elif isinstance(node, ast.FunctionDef) and node.col_offset == 0:
                    info["functions"].append(node.name)
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        root_pkg = alias.name.split(".")[0]
                        if root_pkg in local_mod_names:
                            info["local_imports"].append(root_pkg)
                        else:
                            info["external_imports"].append(root_pkg)
                            all_external_imports.add(root_pkg)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    root_pkg = node.module.split(".")[0]
                    if root_pkg in local_mod_names:
                        info["local_imports"].append(root_pkg)
                    else:
                        info["external_imports"].append(root_pkg)
                        all_external_imports.add(root_pkg)

            info["local_imports"] = sorted(set(info["local_imports"]))
            info["external_imports"] = sorted(set(info["external_imports"]))
            for target in info["local_imports"]:
                if target != p.stem:
                    dependency_edges.append((p.stem, target))
        except SyntaxError as exc:
            info["ast_valid"] = False
            info["syntax_error"] = f"Line {exc.lineno}: {exc.msg}"

        modules_info.append(info)

    return {
        "modules": modules_info,
        "external_imports": sorted(all_external_imports),
        "dependency_edges": sorted(set(dependency_edges)),
        "total_py_files": len(modules_info),
        "total_loc": sum(m["lines"] for m in modules_info),
    }


def inspect_sqlite_state(db_path: Path) -> dict:
    db_info = {"exists": db_path.exists(), "size_mb": 0.0, "schema_version": "N/A", "tables": {}}
    if not db_path.exists():
        return db_info
    db_info["size_mb"] = round(db_path.stat().st_size / (1024 ** 2), 2)
    try:
        with sqlite3.connect(db_path) as conn:
            tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for t in tbls:
                cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                db_info["tables"][t] = cnt
            if "app_settings" in tbls:
                row = conn.execute("SELECT v FROM app_settings WHERE k='schema_version'").fetchone()
                if row:
                    db_info["schema_version"] = row[0]
    except Exception as exc:
        db_info["error"] = str(exc)
    return db_info
def generate_markdown_report():
    hw = get_hardware_specs()
    code = scan_codebase_ast(BASE_DIR)
    db = inspect_sqlite_state(BASE_DIR / "books_library.db")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out = [
        "# Book Scanner Suite — Live System Architecture & Senior Developer Blueprint",
        f"**Generated:** {now_str} | **Directory:** `{BASE_DIR}`\n",
        "## 1. Hardware, Runtime & Local AI Inference Environment",
        "| Component | Detected Specification / Status |",
        "| :--- | :--- |",
        f"| **Operating System** | {hw['os']} |",
        f"| **CPU & Architecture** | {hw['processor']} ({hw['architecture']}, {hw['cpu_cores_logical']} logical cores) |",
        f"| **System Memory (RAM)** | {hw['ram_total_gb']} |",
        f"| **Graphics / VRAM** | {hw['gpu_name']} |",
        f"| **Python Runtime** | Python {hw['python_version']} |",
        f"| **Ollama Inference Server** | {hw['ollama_status']} |",
        f"| **Installed Ollama Models** | {', '.join(hw['ollama_models']) if hw['ollama_models'] else 'None detected'} |",
        f"| **SQLite State Store** | `books_library.db` ({db['size_mb']} MB, Schema v{db['schema_version']}) |\n",
        "## 2. Repurposed Industry, Academic & Agentic Techniques",
        "| Origin Organization / Paper | Repurposed Technique | Implementation Purpose in Book Scanner |",
        "| :--- | :--- | :--- |",
        "| **Temporal.io** | Durable Execution, Streaming Heartbeat Stall Watchdog & Schema Versioning | Prevents socket hangs via streaming chunk timeouts, resumes interrupted scans from SQLite WAL, and purges stale cache on SCHEMA_VERSION bumps. |",
        "| **DBOS** | ACID SQLite WAL State & Checkpoint Persistence | Persists corpus blobs, chapter digests, character wikis, and job cursors directly inside local SQLite WAL transactions. |",
        "| **Inngest & Hatchet** | Step Memoization, Priority-First Queues & Thermal GPU Pacing | Memoizes completed outputs with SHA-256 + user_overrides.json hashes, prioritizes core leads, and inserts GPU thermal yields. |",
        "| **Stanford RAPTOR** | Hierarchical Tree Summarization (Chapters -> Arcs -> Encyclopedia) | Clusters individual chapter digests into contiguous story arcs before synthesizing the 3-Part Story, Craft & Lore Encyclopedia. |",
        "| **Salesforce CoD** | Chain-of-Density Iterative Compression | Compresses dense chapters into high-salience 3rd-person analytical summaries without echoing raw 2nd-person prose. |",
        "| **BAML & DSPy** | Grammar-Constrained JSON Decoding & Target-Scoped Anchors | Uses Ollama format='json' and per-character negative identity locks to prevent pronoun flips and cross-character trait bleed. |",
        "| **Anthropic & Reflexion** | Post-LLM Sanitizer, 4-Gram Loop Guard & Escalating Retry Policy | Rejects n-gram repetition loops, non-ASCII drift, and conversational filler, retrying with escalated repeat_penalty. |",
        "| **BookNLP & Docling** | Narratological Plane Tagging, Archive Partitioning & Speaker Attribution | Separates main prose from polls, dice rolls, RPG stat sheets, and SCP dossiers while resolving 2nd-person 'you' and guest 1st-person POVs. |",
        "| **Microsoft GraphRAG & Elicit** | Knowledge Graph, 4-Dim Subtext Model & Story Bible Export | Maps character co-presence, 4-Dim 'Say vs. Do vs. Next-Chapters' posturing, 3-Tier World Atlas, 13-point Continuity Audit, and .html/.md exports. |\n",
    ]
    out.extend([
        "## 3. End-to-End Execution Pipeline & Inter-Tool Communication",
        "```text",
        "[Launch_Book_Scanner.bat] -> Pre-flight Ollama & SQLite WAL Check -> [gui_part1.py]",
        "  -> [Stage 1] part1_classifier.py + corpus_engine.py + ip_and_narratology_v4.py + online_lore_enricher.py + forensics_and_continuity_v3.py",
        "     (Emits stage1_ready -> Populates all 6 GUI Workspaces immediately)",
        "  -> [Stage 2] dual_llm_orchestrator_v3.py (1.5B JSON Digests -> VRAM Swap -> 3B Encyclopedia, Character Accordions, Relationships & Briefing)",
        "  -> [Stage 3] Cross-Section Sync -> SQLite WAL Persistence -> Standalone .html & .md Story Bible Export",
        "```\n",
        "## 4. Live Codebase AST Inventory & Connectivity Map",
        f"**Total Python Modules:** {code['total_py_files']} | **Total Lines of Code:** {code['total_loc']:,}\n",
        f"**External Libraries Detected:** `{', '.join(code['external_imports'])}`\n",
        "| Module | Lines | Size | AST | Classes | Top-Level Functions | Calls Local Modules |",
        "| :--- | :---: | :---: | :---: | :--- | :--- | :--- |",
    ])
    for m in code["modules"]:
        ast_badge = "OK" if m["ast_valid"] else f"ERR ({m['syntax_error']})"
        cls_str = ", ".join(m["classes"][:4]) or "-"
        fn_str = ", ".join(m["functions"][:5]) + ("..." if len(m["functions"]) > 5 else "") if m["functions"] else "-"
        loc_str = ", ".join(m["local_imports"]) or "-"
        out.append(f"| `{m['file']}` | {m['lines']} | {m['size_kb']} KB | {ast_badge} | {cls_str} | {fn_str} | {loc_str} |")

    out.append("\n### SQLite Database Tables (`books_library.db`)")
    if db["exists"]:
        for tbl, cnt in db["tables"].items():
            out.append(f"- **`{tbl}`**: {cnt} rows")
    else:
        out.append("- `books_library.db` not yet created.")

    OUT_FILE.write_text("\n".join(out), encoding="utf-8")
    print(f"[SUCCESS] Generated live architectural blueprint: {OUT_FILE} ({code['total_py_files']} modules, {code['total_loc']:,} LOC)")


if __name__ == "__main__":
    generate_markdown_report()
