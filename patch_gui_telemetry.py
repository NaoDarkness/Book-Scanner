import ast
from pathlib import Path

BASE = Path(__file__).resolve().parent
pg = BASE / "gui_part1.py"
txt = pg.read_text(encoding="utf-8")

if "run_full_book_llm_pipeline" not in txt:
    txt = (
        "from llm_wiki_synthesizer import run_full_book_llm_pipeline\n"
        "from PySide6.QtWidgets import QCheckBox, QProgressBar\n"
        + txt
    )

OLD_SIG = "    def __init__(self, classifier, file_path: str, deep_scan: bool = False):"
NEW_SIG = (
    "    telemetry = Signal(int, str, list, list)\n\n"
    "    def __init__(\n"
    "        self, classifier, file_path: str,\n"
    "        deep_scan: bool = False, auto_llm: bool = True,\n"
    "        llm_model: str = 'qwen2.5:1.5b',\n"
    "    ):"
)
if "telemetry = Signal" not in txt and OLD_SIG in txt:
    txt = txt.replace(OLD_SIG, NEW_SIG, 1)
    txt = txt.replace(
        "        self.deep_scan = deep_scan",
        "        self.deep_scan = deep_scan\n"
        "        self.auto_llm = auto_llm\n"
        "        self.llm_model = llm_model",
        1,
    )

OLD_RUN = "            report = self.classifier.classify_book(self.file_path, deep_scan=self.deep_scan)"
NEW_RUN = (
    "            self.telemetry.emit(15, 'Stage 1/3 [15%]: Running Extraction...', ['✓ Loaded'], ['Extraction', 'Micro-LLM', 'UI'])\n"
    "            report = self.classifier.classify_book(self.file_path, deep_scan=self.deep_scan)\n"
    "            if self.auto_llm:\n"
    "                report = run_full_book_llm_pipeline(\n"
    "                    report, model_name=self.llm_model,\n"
    "                    progress_cb=lambda p, c, d, q: self.telemetry.emit(p, c, d, q),\n"
    "                )"
)
if "run_full_book_llm_pipeline(" not in txt and OLD_RUN in txt:
    txt = txt.replace(OLD_RUN, NEW_RUN, 1)
OLD_ST = '        self.status_label = QLabel("Ready. Select a book file to begin.")'
NEW_ST = (
    '        self.chk_auto_llm = QCheckBox("Auto-Synthesize (Micro-LLM)")\n'
    "        self.chk_auto_llm.setChecked(True)\n"
    "        top_bar.addWidget(self.chk_auto_llm)\n"
    "        self.progress_bar = QProgressBar()\n"
    "        self.progress_bar.setRange(0, 100)\n"
    "        self.progress_bar.setFixedWidth(160)\n"
    "        top_bar.addWidget(self.progress_bar)\n"
    '        self.status_label = QLabel("Ready. Select a book file to begin.")'
)
if "self.progress_bar = QProgressBar()" not in txt and OLD_ST in txt:
    txt = txt.replace(OLD_ST, NEW_ST, 1)

OLD_CALL = "self.worker = ScanWorker(self.classifier, file_path, deep_scan=deep_mode)"
NEW_CALL = (
    "llm_m = self.llm_model_combo.currentText().strip() if hasattr(self, 'llm_model_combo') else 'qwen2.5:1.5b'\n"
    "        self.progress_bar.setValue(5)\n"
    "        self.worker = ScanWorker(self.classifier, file_path, deep_scan=deep_mode, auto_llm=self.chk_auto_llm.isChecked(), llm_model=llm_m)\n"
    "        self.worker.telemetry.connect(lambda p, c, d, q: (self.progress_bar.setValue(p), self.status_label.setText(c)))"
)
if OLD_CALL in txt:
    txt = txt.replace(OLD_CALL, NEW_CALL, 1)

txt = txt.replace(
    "        self.last_report = report",
    "        self.last_report = report\n        self.progress_bar.setValue(100)",
    1,
)
ast.parse(txt)
pg.write_text(txt, encoding="utf-8")
print("SUCCESSFULLY PATCHED & AST-VERIFIED: gui_part1.py")

re_p = BASE / "reasoning_explainer.py"
txt_re = re_p.read_text(encoding="utf-8")
if "AI-SYNTHESIZED STORY & WORLD ENCYCLOPEDIA" not in txt_re:
    ai_sec = '    if report.get("ai_story_and_world_guide"):\n        lines.append("\\n AI-SYNTHESIZED STORY & WORLD ENCYCLOPEDIA\\n" + "-" * 68 + "\\n" + report["ai_story_and_world_guide"])\n    rsb = report.get("reader_story_breakdown", {})'
    txt_re = txt_re.replace('    rsb = report.get("reader_story_breakdown", {})', ai_sec, 1)
    ast.parse(txt_re)
    re_p.write_text(txt_re, encoding="utf-8")
    print("SUCCESSFULLY PATCHED & AST-VERIFIED: reasoning_explainer.py")
