import html
from pathlib import Path


def export_book_bible_html(report: dict, out_path: str) -> str:
    title = html.escape(report.get("file_name", "Book_Dossier"))
    dna = html.escape(report.get("canonical_book_dna", ""))
    ai_guide = html.escape(report.get("ai_story_and_world_guide", "")).replace("\n", "<br>")
    brief = html.escape(report.get("pre_chapter_briefing", "")).replace("\n", "<br>")
    sf = report.get("story_forensics", {})
    caud = report.get("continuity_and_chekhovs_gun_audit", {})

    char_blocks = []
    for d in sf.get("character_dossiers", []):
        nm = html.escape(d.get("name", ""))
        rl = html.escape(d.get("role", ""))
        nks = html.escape(", ".join(d.get("aliases_and_epithets", [])) or "None")
        bio = html.escape(d.get("llm_synthesized_wiki") or d.get("cohesive_biography_portrait", "")).replace("\n", "<br>")
        csyn = d.get("category_syntheses", {})
        cats_html = "".join(
            f"<p><b>{html.escape(k.replace('_', ' ').title())}:</b> {html.escape(v)}</p>"
            for k, v in csyn.items()
        )
        char_blocks.append(
            f"<div class='card'><h2>{nm} <span>[{rl}]</span></h2>"
            f"<p><b>Nicknames & Speaker Attribution:</b> {nks}</p>"
            f"<div class='ai'>{bio}</div>{cats_html}</div>"
        )

    cont_lis = "".join(
        f"<li>{html.escape(x)}</li>"
        for x in (
            caud.get("chekhovs_guns", [])
            + caud.get("open_promises", [])
            + caud.get("council_plans", [])
            + caud.get("vanished_cast", [])
        )
    )
    page = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{title} — Complete Story & Character Bible</title>"
        "<style>body{font-family:Segoe UI,sans-serif;max-width:920px;margin:24px auto;background:#faf9f6;color:#1e293b;line-height:1.6;padding:0 16px;}"
        ".banner{background:#0f172a;color:#fff;padding:18px 22px;border-radius:8px;}"
        ".card{background:#fff;border:1px solid #cbd5e1;padding:16px 20px;margin-top:16px;border-radius:6px;}"
        ".ai{background:#f1f5f9;border-left:4px solid #2563eb;padding:10px 14px;margin:10px 0;}h2 span{color:#2563eb;font-size:11pt;}</style>"
        f"</head><body><div class='banner'><h1>{title}</h1><p>{dna}</p></div>"
        f"<div class='card'><h2>Pre-Chapter Briefing (Previously On...)</h2><p>{brief}</p></div>"
        f"<div class='card'><h2>Story, Author Craft & Universe Lore Dossier</h2><p>{ai_guide}</p></div>"
        f"<div class='card'><h2>13-Point Continuity, Chekhov's Guns & Council Plans</h2><ul>{cont_lis}</ul></div>"
        + "".join(char_blocks) + "</body></html>"
    )
    Path(out_path).write_text(page, encoding="utf-8")

    md_path = Path(out_path).with_suffix(".md")
    md_lines = [
        f"# {report.get('file_name', 'Story Bible')}",
        f"**Book DNA:** {report.get('canonical_book_dna', '')}",
        "", "## Pre-Chapter Briefing", report.get("pre_chapter_briefing", ""),
        "", "## Story, Author Craft & Universe Lore Dossier", report.get("ai_story_and_world_guide", ""),
    ]
    for d in sf.get("character_dossiers", []):
        md_lines.extend(["", f"## {d.get('name')} [{d.get('role')}]", d.get("llm_synthesized_wiki") or d.get("cohesive_biography_portrait", "")])
        for k, v in d.get("category_syntheses", {}).items():
            md_lines.append(f"- **{k.replace('_', ' ').title()}:** {v}")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return out_path
