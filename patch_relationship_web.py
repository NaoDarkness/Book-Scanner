from pathlib import Path

BASE = Path(__file__).resolve().parent


def patch(filename: str, old: str, new: str):
    p = BASE / filename
    if not p.exists():
        print(f"SKIP: {filename} not found.")
        return
    txt = p.read_text(encoding="utf-8")
    if old in txt:
        p.write_text(txt.replace(old, new, 1), encoding="utf-8")
        print(f"PATCHED: {filename}")
    else:
        print(f"NOTE: Pattern already patched or shifted in {filename}")


# 1. Expand relationship tracking from top 6 to top 12 characters & lower min interactions to 2
patch(
    "part3_unicorns.py",
    "names = [c[\"name\"] for c in top_characters[:6]]",
    "names = [c[\"name\"] for c in top_characters[:12]]"
)

patch(
    "part3_unicorns.py",
    "            if len(s1_list) + len(s3_list) < 4:\n"
    "                continue",
    "            total_hits = len(s1_list) + len(s3_list)\n"
    "            if total_hits < 2:\n"
    "                continue"
)

patch(
    "part3_unicorns.py",
    '            arcs.append({\n'
    '                "pair": f"{pair} & {pair}",\n'
    '                "arc_type": arc_type,\n'
    '                "act1_sentiment": round(avg1, 2),\n'
    '                "act3_sentiment": round(avg3, 2)\n'
    '            })',
    '            arcs.append({\n'
    '                "pair": f"{pair} & {pair}",\n'
    '                "char_a": pair,\n'
    '                "char_b": pair,\n'
    '                "interactions": total_hits,\n'
    '                "arc_type": arc_type,\n'
    '                "act1_sentiment": round(avg1, 2),\n'
    '                "act3_sentiment": round(avg3, 2)\n'
    '            })'
)
# 2. Build Character-Grouped Relationship Matrix in consensus_refiner.py
cr_p = BASE / "consensus_refiner.py"
txt_cr = cr_p.read_text(encoding="utf-8")

GROUPED_WEB_CODE = '''
    # LOOP 10B: Character-Grouped Relationship Web (Main -> All Cast, Each Cast -> Main & Others)
    char_roles = {c.get("name", ""): c.get("role", "Supporting Cast") for c in st.get("top_characters", [])}
    cast_order = [c.get("name", "") for c in st.get("top_characters", [])[:12] if c.get("name")]
    grouped_web = []

    for focal in cast_order:
        f_role = char_roles.get(focal, "Supporting Cast")
        connections = []
        for a in arcs:
            ca = a.get("char_a", "")
            cb = a.get("char_b", "")
            if not ca or not cb:
                parts = [p.strip() for p in a.get("pair", "").split("&")]
                if len(parts) == 2:
                    ca, cb = parts, parts
            if focal not in (ca, cb):
                continue
            other = cb if ca == focal else ca
            o_role = char_roles.get(other, "Supporting Cast")
            connections.append({
                "target": other,
                "target_role": o_role,
                "dynamic": a.get("arc_type", "Shared Scenes"),
                "interactions": a.get("interactions", 2),
                "act1": a.get("act1_sentiment", 0.0),
                "act3": a.get("act3_sentiment", 0.0)
            })
        connections.sort(key=lambda x: x.get("interactions", 0), reverse=True)
        if connections:
            grouped_web.append({
                "focal_character": focal,
                "focal_role": f_role,
                "connections": connections
            })

    report["grouped_relationship_web"] = grouped_web

    # LOOP 10: Unified Canonical Book DNA Summary'''

if "grouped_relationship_web" not in txt_cr:
    txt_cr = txt_cr.replace("    # LOOP 10: Unified Canonical Book DNA Summary", GROUPED_WEB_CODE, 1)
    cr_p.write_text(txt_cr, encoding="utf-8")
    print("UPGRADED: consensus_refiner.py with Character-Grouped Relationship Web")
# 3. Add Tab 9 ("Relationship Web") with Focal Character Filter to gui_part1.py
pg = BASE / "gui_part1.py"
txt_g = pg.read_text(encoding="utf-8")

REL_WEB_TAB = '''        # Tab 9: Character-Grouped Relationship Web
        tab_rel = QWidget()
        rw_layout = QVBoxLayout(tab_rel)

        rw_bar = QHBoxLayout()
        rw_bar.addWidget(QLabel("Filter by Character Group:"))
        self.rel_filter_input = QLineEdit()
        self.rel_filter_input.setPlaceholderText("Type character name (e.g., Atlas, Atlanta, Kas, Karmilla)...")
        self.rel_filter_input.textChanged.connect(self.filter_rel_web_rows)
        rw_bar.addWidget(self.rel_filter_input, stretch=1)
        rw_layout.addLayout(rw_bar)

        self.rel_web_table = QTableWidget(0, 6)
        self.rel_web_table.setHorizontalHeaderLabels([
            "Focal Character (Group)", "Connected Character", "Connected Role",
            "Relationship Dynamic", "Shared Scenes", "Act 1 -> Act 3 Sentiment"
        ])
        self.rel_web_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        rw_layout.addWidget(self.rel_web_table)

        self.tabs.addTab(tab_rel, "Relationship Web")

        # Tab 4: Raw JSON Output'''

if "Relationship Web" not in txt_g:
    txt_g = txt_g.replace("        # Tab 4: Raw JSON Output", REL_WEB_TAB, 1)

REL_WEB_POP = '''        # Populate Tab 9: Character-Grouped Relationship Web
        web = report.get("grouped_relationship_web", [])
        flat_rows = []
        for grp in web:
            f_label = f"{grp.get('focal_character', '')} [{grp.get('focal_role', '')}]"
            for conn in grp.get("connections", []):
                flat_rows.append((
                    f_label,
                    conn.get("target", ""),
                    conn.get("target_role", ""),
                    conn.get("dynamic", ""),
                    str(conn.get("interactions", 0)),
                    f"{conn.get('act1', 0.0)} -> {conn.get('act3', 0.0)}"
                ))
        self.rel_web_table.setRowCount(len(flat_rows))
        for r_i, r_vals in enumerate(flat_rows):
            for c_i, val in enumerate(r_vals):
                self.rel_web_table.setItem(r_i, c_i, QTableWidgetItem(val))

        self.json_view.setPlainText(json.dumps(report, indent=2))'''

if "grouped_relationship_web" not in txt_g:
    txt_g = txt_g.replace('        self.json_view.setPlainText(json.dumps(report, indent=2))', REL_WEB_POP, 1)

REL_FILTER_FN = '''    def filter_rel_web_rows(self, text: str):
        needle = text.strip().lower()
        for r in range(self.rel_web_table.rowCount()):
            cell = self.rel_web_table.item(r, 0)
            row_txt = cell.text().lower() if cell is not None else ""
            self.rel_web_table.setRowHidden(r, bool(needle) and needle not in row_txt)

    def refresh_library_table(self):'''

if "def filter_rel_web_rows" not in txt_g:
    txt_g = txt_g.replace("    def refresh_library_table(self):", REL_FILTER_FN, 1)

pg.write_text(txt_g, encoding="utf-8")
print("UPGRADED: gui_part1.py with Tab 9 ('Relationship Web')")

# 4. Also print Grouped Relationship Web inside Logic & Reasoning Tab (reasoning_explainer.py)
re_p = BASE / "reasoning_explainer.py"
if re_p.exists():
    txt_re = re_p.read_text(encoding="utf-8")
    if "CHARACTER-GROUPED RELATIONSHIP WEB" not in txt_re:
        old_end = '    dna = report.get("canonical_book_dna", "")'
        web_sec = '''    web = report.get("grouped_relationship_web", [])
    if web:
        lines.append("\\n CHARACTER-GROUPED RELATIONSHIP WEB (MAIN <-> CAST <-> SUPPORTING)")
        lines.append("-" * 68)
        for grp in web[:8]:
            lines.append(f"• [{grp.get('focal_character')} — {grp.get('focal_role')}]:")
            conns = [
                f"{c.get('target')} ({c.get('dynamic')}, {c.get('interactions')}x, {c.get('act1')}->{c.get('act3')})"
                for c in grp.get("connections", [])[:6]
            ]
            lines.append(f"    -> {' | '.join(conns)}")

    dna = report.get("canonical_book_dna", "")'''
        txt_re = txt_re.replace(old_end, web_sec, 1)
        re_p.write_text(txt_re, encoding="utf-8")
        print("UPGRADED: reasoning_explainer.py with Character-Grouped Relationship Web")

print("Character-Grouped Relationship Web installation complete!")
