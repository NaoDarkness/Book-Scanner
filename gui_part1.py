from dual_llm_orchestrator_v3 import run_v3_dual_model_pipeline
from hierarchical_tree_synthesizer import run_hierarchical_tree_synthesis, load_chapters_from_any_file
from llm_wiki_synthesizer import answer_book_question_with_ollama, compare_characters_with_ollama
from export_story_bible import export_book_bible_html
from llm_wiki_synthesizer import run_full_book_llm_pipeline
from PySide6.QtWidgets import QCheckBox, QProgressBar
from llm_wiki_synthesizer import check_ollama_models, synthesize_character_wiki_with_ollama
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QListWidget
from PySide6.QtWidgets import QSplitter
import sys
import json
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QProgressBar, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QTextEdit, QMessageBox,
    QLineEdit, QCheckBox
)
from library_engine import LibraryEngine

from part1_classifier import load_chapters, ZeroLLMClassifier
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from diagnostic_tracer import build_diagnostic_trace, compact_trace_for_clipboard
from reasoning_explainer import generate_reasoning_report



class ScanWorker(QThread):
    """Runs V3 single-pass extraction + GPU-pinned Dual-Model Ensemble off the UI thread."""
    finished = Signal(dict)
    error = Signal(str)
    status = Signal(str)
    card_ready = Signal(dict)
    stage1_ready = Signal(dict)

    def __init__(self, book_path: str, classifier: ZeroLLMClassifier, deep_scan: bool = False):
        super().__init__()
        self.book_path = book_path
        self.classifier = classifier
        self.deep_scan = deep_scan
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            self.status.emit("Stage 1/3: Extracting & cleaning chapters (quarantining polls/omakes)...")
            chapters, raw_opening = load_chapters(self.book_path)
            if not chapters:
                self.error.emit("No valid chapters found (min 250 words).")
                return

            self.status.emit(f"Stage 1/3: Indexing {len(chapters)} chapters (Cast, Kinship, Continuity)...")
            report = self.classifier.classify_book(chapters, self.book_path)
            report["file_name"] = Path(self.book_path).name

            v3_corpus = report.pop("_v3_corpus_obj", None)
            self.stage1_ready.emit(dict(report))
            if getattr(self, "auto_llm", True) and v3_corpus is not None:
                self.status.emit("Stage 2/3: Running GPU-Pinned Dual-Model Ensemble (1.5B -> 3B)...")
                report = run_v3_dual_model_pipeline(
                    v3_corpus,
                    report,
                    progress_cb=lambda p, msg: self.status.emit(f"[{p}%] {msg}"),
                    card_ready_cb=lambda d_obj: self.card_ready.emit(d_obj),
                    cancel_flag=lambda: self._cancelled,
                )

            self.status.emit("Stage 3/3: Generating audit report & saving to library...")
            trace = build_diagnostic_trace(report["file_name"], chapters, raw_opening, report)
            report["_diagnostic_trace"] = trace
            report["_reasoning_text"] = generate_reasoning_report(chapters, report)
            with open("last_diagnostic_trace.json", "w", encoding="utf-8") as tf:
                json.dump(trace, tf, indent=2)
            try:
                from pipeline_diagnostic_auditor import run_systemic_pipeline_audit
                report["_systemic_pipeline_audit"] = run_systemic_pipeline_audit(report)
            except Exception as _aud_e:
                report["_systemic_pipeline_audit"] = {"error": str(_aud_e)}
            self.finished.emit(report)
        except Exception as exc:
            self.error.emit(str(exc))
class BatchScanWorker(QThread):
    progress_msg = Signal(str)
    book_indexed = Signal(str)
    finished = Signal(int)

    def __init__(self, folder_path: str, classifier: ZeroLLMClassifier, lib: LibraryEngine):
        super().__init__()
        self.folder_path = folder_path
        self.classifier = classifier
        self.lib = lib

    def run(self):
        root = Path(self.folder_path)
        files = sorted(list(root.rglob("*.epub")) + list(root.rglob("*.txt")))
        added = 0
        total = len(files)
        for idx, fpath in enumerate(files, start=1):
            if self.lib.is_indexed(str(fpath)):
                self.progress_msg.emit(f"[{idx}/{total}] Skipping indexed: {fpath.name}")
                continue
            try:
                self.progress_msg.emit(f"[{idx}/{total}] Scanning: {fpath.name}...")
                chapters, raw_open = load_chapters(str(fpath))
                if not chapters:
                    continue
                report = self.classifier.classify_book(chapters, str(fpath), raw_open)
                self.lib.save_book(
                    str(fpath), report,
                    self.classifier.last_chapters, self.classifier.last_chapter_vecs
                )
                added += 1
                self.book_indexed.emit(fpath.name)
            except Exception as exc:
                self.progress_msg.emit(f"Error on {fpath.name}: {exc}")
        self.finished.emit(added)




class BookQAWorker(QThread):
    finished = Signal(str, str)
    def __init__(self, mode: str, arg1: str, arg2: str, report: dict, model_name: str):
        super().__init__()
        self.mode, self.arg1, self.arg2, self.report, self.model_name = mode, arg1, arg2, report, model_name
    def run(self):
        if self.mode == "qa":
            self.finished.emit(f"Ask the Book: {self.arg1}", answer_book_question_with_ollama(self.arg1, self.report, model_name=self.model_name))
        else:
            self.finished.emit(f"Character Contrast: {self.arg1} vs. {self.arg2}", compare_characters_with_ollama(self.arg1, self.arg2, self.report, model_name=self.model_name))


class WikiSynthWorker(QThread):
    finished = Signal(int, str)

    def __init__(self, row_idx: int, dossier: dict, report: dict, model_name: str):
        super().__init__()
        self.row_idx = row_idx
        self.dossier = dossier
        self.report = report
        self.model_name = model_name

    def run(self):
        res = synthesize_character_wiki_with_ollama(self.dossier, self.report, model_name=self.model_name)
        self.finished.emit(self.row_idx, res)


class TaggerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Zero-LLM Book Intelligence Engine (Part 1 + 2)")
        self.resize(980, 720)

        self.classifier = None
        self.worker = None
        self.batch_worker = None
        self.current_report = None
        self.lib = LibraryEngine(str(Path(__file__).resolve().parent / "books_library.db"))

        central = QWidget()
        self.last_report: dict | None = None
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Top control bar
        top_bar = QHBoxLayout()
        self.file_label = QLabel("No book selected (.epub or .txt)")
        self.chk_deep = QCheckBox("Deep Scan (100% Text)")
        self.chk_deep.setToolTip("Scans all chapters & full word counts instead of sampling.")
        self.btn_open = QPushButton("Select Book...")
        self.btn_open.clicked.connect(self.select_book)

        self.btn_export = QPushButton("Export JSON")
        self.btn_export.setEnabled(True)
        self.btn_export.clicked.connect(self.export_json)

        self.btn_trace = QPushButton("Copy Trace for AI")
        self.btn_trace.setEnabled(False)
        self.btn_trace.clicked.connect(self.copy_trace)

        top_bar.addWidget(self.file_label, stretch=1)
        top_bar.addWidget(self.chk_deep)
        top_bar.addWidget(self.btn_open)
        top_bar.addWidget(self.btn_export)
        top_bar.addWidget(self.btn_trace)
        layout.addLayout(top_bar)


        # Progress & status bar
        self.chk_auto_llm = QCheckBox("Auto-Synthesize (Micro-LLM)")
        self.chk_auto_llm.setChecked(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedWidth(160)
        self.status_label = QLabel("Ready. Models load on first scan.")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        layout.addWidget(self.chk_auto_llm)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress)

        # Results Tabs
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Tab 1: Genres & Subgenres
        tab_genres = QWidget()
        g_layout = QVBoxLayout(tab_genres)

        self.origin_label = QLabel("Origin / IP Status: Not scanned yet")
        self.origin_label.setStyleSheet(
            "font-weight: bold; font-size: 12px; padding: 6px; "
            "background-color: #2b2b2b; color: #f0f0f0; border-radius: 4px;"
        )
        self.origin_label.setWordWrap(True)
        g_layout.addWidget(self.origin_label)

        g_layout.addWidget(QLabel("Prescribed Primary Genres:"))

        self.genre_table = QTableWidget(0, 3)
        self.genre_table.setHorizontalHeaderLabels(
            ["Genre", "Confidence Score", "Chapter Coverage %"]
        )
        self.genre_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        g_layout.addWidget(self.genre_table)

        g_layout.addWidget(QLabel("Prescribed Subgenres:"))
        self.sub_table = QTableWidget(0, 4)
        self.sub_table.setHorizontalHeaderLabels(
            ["Parent Genre", "Subgenre", "Confidence Score", "Coverage %"]
        )
        self.sub_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        g_layout.addWidget(self.sub_table)
        self.tabs.addTab(tab_genres, "Genres & Subgenres")
        # Tab 2: Tropes, Moods, Heat & Warnings (Part 1B)
        tab_tags = QWidget()
        t_layout = QVBoxLayout(tab_tags)

        self.heat_label = QLabel("Heat / Spice Level: Not scanned yet")
        self.heat_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        t_layout.addWidget(self.heat_label)

        t_layout.addWidget(QLabel("Prescribed Tropes & Micro-Tropes:"))
        self.trope_table = QTableWidget(0, 3)
        self.trope_table.setHorizontalHeaderLabels(
            ["Trope / Tag", "Confidence Score", "Chapter Coverage %"]
        )
        self.trope_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        t_layout.addWidget(self.trope_table)

        bottom_split = QHBoxLayout()

        mood_box = QVBoxLayout()
        mood_box.addWidget(QLabel("StoryGraph-Style Mood Pie:"))
        self.mood_table = QTableWidget(0, 2)
        self.mood_table.setHorizontalHeaderLabels(["Mood", "Share %"])
        self.mood_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        mood_box.addWidget(self.mood_table)

        warn_box = QVBoxLayout()
        warn_box.addWidget(QLabel("Content & Trigger Warnings:"))
        self.warn_table = QTableWidget(0, 3)
        self.warn_table.setHorizontalHeaderLabels(
            ["Warning", "Score", "Coverage %"]
        )
        self.warn_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        warn_box.addWidget(self.warn_table)

        bottom_split.addLayout(mood_box)
        bottom_split.addLayout(warn_box)
        t_layout.addLayout(bottom_split)
        self.tabs.addTab(tab_tags, "Tropes, Moods & Warnings")

        # Tab 3: Structure, Pacing & Cast (Part 2)
        tab_struct = QWidget()
        s_layout = QVBoxLayout(tab_struct)

        self.struct_summary = QLabel("Structural summary will appear here.")
        self.struct_summary.setStyleSheet(
            "font-weight: bold; font-size: 12px; padding: 6px;"
        )
        self.struct_summary.setWordWrap(True)
        s_layout.addWidget(self.struct_summary)

        struct_split = QHBoxLayout()

        char_box = QVBoxLayout()
        char_box.addWidget(QLabel("Top Detected Cast (spaCy NER):"))
        self.cast_table = QTableWidget(0, 2)
        self.cast_table.setHorizontalHeaderLabels(["Character", "Mentions"])
        self.cast_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        char_box.addWidget(self.cast_table)

        pace_box = QVBoxLayout()
        pace_box.addWidget(QLabel("Chapter Pacing & Info-Dump Curve:"))
        self.pace_table = QTableWidget(0, 5)
        self.pace_table.setHorizontalHeaderLabels([
            "Ch #", "Dialogue %", "Action %", "Info-Dump?", "Cliffhanger"
        ])
        self.pace_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        pace_box.addWidget(self.pace_table)

        struct_split.addLayout(char_box, stretch=1)
        struct_split.addLayout(pace_box, stretch=2)
        s_layout.addLayout(struct_split)
        self.tabs.addTab(tab_struct, "Structure, Pacing & Cast")

        # Tab 4: Unicorn Diagnostics & Glossary (Part 3)
        tab_uni = QWidget()
        u_layout = QVBoxLayout(tab_uni)

        self.uni_summary = QLabel("Unicorn diagnostics will appear here.")
        self.uni_summary.setStyleSheet(
            "font-weight: bold; font-size: 12px; padding: 6px;"
        )
        self.uni_summary.setWordWrap(True)
        u_layout.addWidget(self.uni_summary)

        u_layout.addWidget(QLabel("Heuristic Character Relationship Arcs:"))
        self.arc_table = QTableWidget(0, 4)
        self.arc_table.setHorizontalHeaderLabels([
            "Character Pair", "Detected Arc", "Act 1 Tone", "Act 3 Tone"
        ])
        self.arc_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        u_layout.addWidget(self.arc_table)

        u_layout.addWidget(QLabel("Spoiler-Free Cast Glossary (Intro Lines):"))
        self.gloss_table = QTableWidget(0, 2)
        self.gloss_table.setHorizontalHeaderLabels([
            "Character", "First Appearance Context"
        ])
        self.gloss_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        u_layout.addWidget(self.gloss_table)
        u_layout.addWidget(QLabel("Verified Character Action Triples (Subject -> Action -> Target):"))
        self.action_table = QTableWidget(0, 2)
        self.action_table.setHorizontalHeaderLabels(["Chapter", "Verified Plot Action"])
        self.action_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        u_layout.addWidget(self.action_table)

        self.tabs.addTab(tab_uni, "Unicorn Diagnostics")


        # Tab 5: Batch Library, Taste Profile & Vibe Search (Part 4)
        tab_lib = QWidget()
        l_layout = QVBoxLayout(tab_lib)

        lib_bar = QHBoxLayout()
        self.btn_batch = QPushButton("Scan Folder into Library...")
        self.btn_batch.clicked.connect(self.scan_folder_batch)
        self.btn_fav = QPushButton("Toggle Favorite")
        self.btn_fav.clicked.connect(self.toggle_selected_favorite)
        self.btn_alike = QPushButton("Find Read-Alikes")
        self.btn_alike.clicked.connect(self.find_selected_read_alikes)
        self.btn_csv = QPushButton("Export Library CSV (Calibre)")
        self.btn_csv.clicked.connect(self.export_library_csv)
        self.btn_calibre = QPushButton("Sync to Calibre DB")
        self.btn_calibre.clicked.connect(self.push_to_calibre_cli)

        lib_bar.addWidget(self.btn_batch)
        lib_bar.addWidget(self.btn_fav)
        lib_bar.addWidget(self.btn_alike)
        lib_bar.addWidget(self.btn_csv)
        lib_bar.addWidget(self.btn_calibre)
        l_layout.addLayout(lib_bar)

        self.lib_filter_input = QLineEdit()
        self.lib_filter_input.setPlaceholderText(
            "Instant Library Filter (type Genre, IP, Trope, or Ending to filter table)..."
        )
        self.lib_filter_input.textChanged.connect(self.filter_library_rows)
        l_layout.addWidget(self.lib_filter_input)

        self.lib_table = QTableWidget(0, 8)
        self.lib_table.setHorizontalHeaderLabels([
            "ID", "Fav", "Book File", "Taste Match", "Origin / IP",
            "Genres", "Tropes", "Ending"
        ])
        self.lib_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.lib_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        l_layout.addWidget(self.lib_table, stretch=2)

        vibe_bar = QHBoxLayout()
        self.vibe_input = QLineEdit()
        self.vibe_input.setPlaceholderText("Scene Vibe Search (e.g., 'rivals trapped in snowstorm')...")
        self.vibe_input.returnPressed.connect(self.run_vibe_search)
        self.btn_vibe = QPushButton("Search Scenes")
        self.btn_vibe.clicked.connect(self.run_vibe_search)
        vibe_bar.addWidget(self.vibe_input, stretch=1)
        vibe_bar.addWidget(self.btn_vibe)
        l_layout.addLayout(vibe_bar)

        self.vibe_table = QTableWidget(0, 4)
        self.vibe_table.setHorizontalHeaderLabels([
            "Book / Match", "Ch #", "Similarity", "Scene Preview / Shared Tags"
        ])
        self.vibe_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        l_layout.addWidget(self.vibe_table, stretch=1)

        self.tabs.addTab(tab_lib, "Library & Vibe Search")
        self._consolidate_tabs_into_six_workspaces()
        self.refresh_library_table()

        # Tab 5: Batch Library, Taste Profile & Vibe Search (Part 4)
        tab_lib = QWidget()
        l_layout = QVBoxLayout(tab_lib)

        lib_bar = QHBoxLayout()
        self.btn_batch = QPushButton("Scan Folder into Library...")
        self.btn_batch.clicked.connect(self.scan_folder_batch)
        self.btn_fav = QPushButton("Toggle Favorite")
        self.btn_fav.clicked.connect(self.toggle_selected_favorite)
        self.btn_alike = QPushButton("Find Read-Alikes")
        self.btn_alike.clicked.connect(self.find_selected_read_alikes)
        self.btn_csv = QPushButton("Export Library CSV (Calibre)")
        self.btn_csv.clicked.connect(self.export_library_csv)

        lib_bar.addWidget(self.btn_batch)
        lib_bar.addWidget(self.btn_fav)
        lib_bar.addWidget(self.btn_alike)
        lib_bar.addWidget(self.btn_csv)
        l_layout.addLayout(lib_bar)

        self.lib_table = QTableWidget(0, 8)
        self.lib_table.setHorizontalHeaderLabels([
            "ID", "Fav", "Book File", "Taste Match", "Origin / IP",
            "Genres", "Tropes", "Ending"
        ])
        self.lib_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.lib_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        l_layout.addWidget(self.lib_table, stretch=2)

        vibe_bar = QHBoxLayout()
        self.vibe_input = QLineEdit()
        self.vibe_input.setPlaceholderText("Scene Vibe Search (e.g., 'rivals trapped in snowstorm')...")
        self.vibe_input.returnPressed.connect(self.run_vibe_search)
        self.btn_vibe = QPushButton("Search Scenes")
        self.btn_vibe.clicked.connect(self.run_vibe_search)
        vibe_bar.addWidget(self.vibe_input, stretch=1)
        vibe_bar.addWidget(self.btn_vibe)
        l_layout.addLayout(vibe_bar)

        self.vibe_table = QTableWidget(0, 4)
        self.vibe_table.setHorizontalHeaderLabels([
            "Book / Match", "Ch #", "Similarity", "Scene Preview / Shared Tags"
        ])
        self.vibe_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        l_layout.addWidget(self.vibe_table, stretch=1)

        self.tabs.addTab(tab_lib, "Library & Vibe Search")
        self.refresh_library_table()

        # Tab 6: Dynamic World, Themes & Plot Turning Points (Part 5)
        tab_dyn = QWidget()
        d_layout = QVBoxLayout(tab_dyn)

        self.dyn_summary = QLabel("Dynamic world & power architecture will appear here.")
        self.dyn_summary.setStyleSheet("font-weight: bold; font-size: 12px; padding: 6px;")
        self.dyn_summary.setWordWrap(True)
        d_layout.addWidget(self.dyn_summary)

        mid_split = QHBoxLayout()
        lex_box = QVBoxLayout()
        lex_box.addWidget(QLabel("Unsupervised Worldbuilding Lexicon:"))
        self.lex_table = QTableWidget(0, 2)
        self.lex_table.setHorizontalHeaderLabels(["World / Lore Term", "Mentions"])
        self.lex_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lex_box.addWidget(self.lex_table)

        thm_box = QVBoxLayout()
        thm_box.addWidget(QLabel("Dynamically Discovered Themes & Concepts:"))
        self.thm_table = QTableWidget(0, 2)
        self.thm_table.setHorizontalHeaderLabels(["Concept", "Salience"])
        self.thm_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        thm_box.addWidget(self.thm_table)

        mid_split.addLayout(lex_box)
        mid_split.addLayout(thm_box)
        d_layout.addLayout(mid_split)

        d_layout.addWidget(QLabel("Detected Major Plot Turning Points:"))
        self.beat_table = QTableWidget(0, 4)
        self.beat_table.setHorizontalHeaderLabels(["Beat", "Ch #", "Impact", "Scene Hook"])
        self.beat_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        d_layout.addWidget(self.beat_table)

        d_layout.addWidget(QLabel("4-Arc Narrative Dossier (Active Cast, Verified Actions & Net Outcomes):"))
        self.dossier_table = QTableWidget(0, 4)
        self.dossier_table.setHorizontalHeaderLabels([
            "Narrative Arc", "Active Cast", "Verified Key Actions", "Net Arc Outcome"
        ])
        self.dossier_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        d_layout.addWidget(self.dossier_table)

        self.tabs.addTab(tab_dyn, "World, Themes & Plot Beats")

        # Tab 7: In-Depth Logic & Reasoning Audit
        tab_reason = QWidget()
        r_layout = QVBoxLayout(tab_reason)
        self.btn_copy_reason = QPushButton("Copy Reasoning Audit to Clipboard")
        self.btn_copy_reason.clicked.connect(self.copy_reasoning_text)
        r_layout.addWidget(self.btn_copy_reason)
        self.reason_view = QTextEdit()
        self.reason_view.setReadOnly(True)
        self.reason_view.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        r_layout.addWidget(self.reason_view)
        self.tabs.addTab(tab_reason, "Logic & Reasoning")

        # Tab 8: Visual Story Analytics (Moods & Chapter Pacing Curve)
        tab_charts = QWidget()
        c_layout = QVBoxLayout(tab_charts)
        self.fig = Figure(figsize=(8, 5), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.fig)
        c_layout.addWidget(self.canvas)
        self.tabs.addTab(tab_charts, "Visual Charts")

        # Tab 10: Deep Character Profiles (Left: Cast Roster | Right: Chapter-Cited Characterization Dossier)
        tab_cprof = QWidget()
        cp_layout = QVBoxLayout(tab_cprof)

        cp_filter_bar = QHBoxLayout()
        cp_filter_bar.addWidget(QLabel("Filter Characters:"))
        self.cp_search_input = QLineEdit()
        self.cp_search_input.setPlaceholderText("Search character name, alias, or role...")
        self.cp_search_input.textChanged.connect(self.filter_character_roster)
        cp_filter_bar.addWidget(self.cp_search_input, stretch=1)
        cp_filter_bar.addWidget(QLabel("Micro-LLM:"))
        self.llm_model_combo = QComboBox()
        avail_models = check_ollama_models()
        self.llm_model_combo.addItems(avail_models if avail_models else ["qwen2.5:1.5b", "llama3.2:3b"])
        cp_filter_bar.addWidget(self.llm_model_combo)

        self.btn_synth_wiki = QPushButton("Synthesize Deep Wiki (Micro-LLM)")
        self.btn_synth_wiki.setStyleSheet("background-color: #1a73e8; color: white; font-weight: bold; padding: 5px 10px;")
        self.btn_synth_wiki.clicked.connect(self.trigger_micro_llm_wiki)
        cp_filter_bar.addWidget(self.btn_synth_wiki)
        cp_layout.addLayout(cp_filter_bar)

        cp_splitter = QSplitter()
        self.cp_roster_list = QListWidget()
        self.cp_roster_list.setMinimumWidth(260)
        self.cp_roster_list.currentRowChanged.connect(self.display_selected_character_profile)
        cp_splitter.addWidget(self.cp_roster_list)

        self.cp_detail_view = QTextEdit()
        self.cp_detail_view.setReadOnly(True)
        self.cp_detail_view.setStyleSheet("font-family: 'Segoe UI', sans-serif; font-size: 10.5pt; line-height: 1.45;")
        cp_splitter.addWidget(self.cp_detail_view)
        cp_splitter.setStretchFactor(0, 1)
        cp_splitter.setStretchFactor(1, 3)
        qa_bar = QHBoxLayout()
        self.qa_input = QLineEdit()
        self.qa_input.setPlaceholderText("Ask a question about the book or characters...")
        qa_bar.addWidget(self.qa_input, stretch=2)
        self.btn_ask_book = QPushButton("Ask the Book")
        self.btn_ask_book.clicked.connect(self.trigger_ask_book)
        qa_bar.addWidget(self.btn_ask_book)
        qa_bar.addWidget(QLabel("Compare:"))
        self.cmp_char_a, self.cmp_char_b = QComboBox(), QComboBox()
        qa_bar.addWidget(self.cmp_char_a)
        qa_bar.addWidget(QLabel("vs."))
        qa_bar.addWidget(self.cmp_char_b)
        self.btn_cmp_chars = QPushButton("Compare A vs. B")
        self.btn_cmp_chars.clicked.connect(self.trigger_compare_chars)
        qa_bar.addWidget(self.btn_cmp_chars)
        cp_layout.addLayout(qa_bar)
        cp_layout.addWidget(cp_splitter, stretch=1)

        self.tabs.addTab(tab_cprof, "Character Profiles")

        # Tab 4: Raw JSON Output
        self.json_view = QTextEdit()
        self.json_view.setReadOnly(True)
        self.tabs.addTab(self.json_view, "Raw JSON Report")
        self._consolidate_tabs_into_six_workspaces()

    def select_book(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Book File",
            "",
            "Books (*.epub *.txt);;All Files (*)"
        )
        if not path:
            return

        self.file_label.setText(Path(path).name)
        self.btn_open.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.progress.setRange(0, 0)

        if self.classifier is None:
            self.status_label.setText("Loading MiniLM & spaCy models...")
            QApplication.processEvents()
            base_dir = Path(__file__).resolve().parent
            self.classifier = ZeroLLMClassifier(
                str(base_dir / "taxonomy.json"),
                str(base_dir / "tags_taxonomy.json")
            )

        self.worker = ScanWorker(path, self.classifier, deep_scan=self.chk_deep.isChecked())
        self.worker.status.connect(self.status_label.setText)
        self.worker.finished.connect(self.on_scan_finished)
        self.worker.error.connect(self.on_scan_error)
        self.worker.start()

    def on_scan_finished(self, report: dict):
        self.last_report = report
        self.progress_bar.setValue(100)
        self.current_report = report
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.btn_open.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_trace.setEnabled(True)


        total = report.get("total_chapters_scanned", 0)
        self.status_label.setText(f"Scan complete ({total} chapters analyzed).")

        # Tab 1: Genres & Subgenres
        genres = report.get("prescribed_genres", [])
        self.genre_table.setRowCount(len(genres))
        for row, item in enumerate(genres):
            self.genre_table.setItem(row, 0, QTableWidgetItem(item["genre"]))
            self.genre_table.setItem(
                row, 1, QTableWidgetItem(f"{item['score']:.3f}")
            )
            self.genre_table.setItem(
                row, 2, QTableWidgetItem(f"{item['chapter_coverage_pct']}%")
            )

        subs = report.get("prescribed_subgenres", [])
        self.sub_table.setRowCount(len(subs))
        for row, item in enumerate(subs):
            self.sub_table.setItem(row, 0, QTableWidgetItem(item["genre"]))
            self.sub_table.setItem(row, 1, QTableWidgetItem(item["subgenre"]))
            self.sub_table.setItem(
                row, 2, QTableWidgetItem(f"{item['score']:.3f}")
            )
            self.sub_table.setItem(
                row, 3, QTableWidgetItem(f"{item['chapter_coverage_pct']}%")
            )

        # Tab 2: Tropes, Moods, Heat, Warnings
        heat = report.get("heat_level", "N/A")
        self.heat_label.setText(f"Heat / Spice Level: {heat}")

        tropes = report.get("prescribed_tropes", [])
        self.trope_table.setRowCount(len(tropes))
        for row, item in enumerate(tropes):
            self.trope_table.setItem(row, 0, QTableWidgetItem(item["tag"]))
            self.trope_table.setItem(
                row, 1, QTableWidgetItem(f"{item['score']:.3f}")
            )
            self.trope_table.setItem(
                row, 2, QTableWidgetItem(f"{item['coverage_pct']}%")
            )

        moods = report.get("mood_pie", [])
        self.mood_table.setRowCount(len(moods))
        for row, item in enumerate(moods):
            self.mood_table.setItem(row, 0, QTableWidgetItem(item["mood"]))
            self.mood_table.setItem(
                row, 1, QTableWidgetItem(f"{item['share_pct']}%")
            )

        warnings = report.get("content_warnings", [])
        self.warn_table.setRowCount(len(warnings))
        for row, item in enumerate(warnings):
            self.warn_table.setItem(row, 0, QTableWidgetItem(item["tag"]))
            self.warn_table.setItem(
                row, 1, QTableWidgetItem(f"{item['score']:.3f}")
            )
            self.warn_table.setItem(
                row, 2, QTableWidgetItem(f"{item['coverage_pct']}%")
            )

        # Tab 3: Structure, Pacing & Cast
        st = report.get("structural_analysis", {})
        pt = st.get("pov_and_tense", {})
        summary_line = (
            f"POV & Tense: {pt.get('pov', 'N/A')} ({pt.get('tense', 'N/A')}) | "
            f"Pacing: {st.get('pacing_summary', 'N/A')} "
            f"(Dialogue: {st.get('dialogue_ratio_pct', 0)}%) | "
            f"Age Band: {st.get('target_age_band', 'N/A')} "
            f"(Grade {st.get('flesch_kincaid_grade', 0)})\n"
            f"Cast: {st.get('cast_structure', 'N/A')} | "
            f"Info-Dump Chapters: {st.get('infodump_chapter_count', 0)} | "
            f"Cliffhanger Index: {st.get('cliffhanger_index_pct', 0)}%"
        )
        self.struct_summary.setText(summary_line)

        cast = st.get("top_characters", [])
        self.cast_table.setRowCount(len(cast))
        for row, c_item in enumerate(cast):
            label = c_item.get("display_name", c_item.get("name", ""))
            self.cast_table.setItem(row, 0, QTableWidgetItem(label))
            self.cast_table.setItem(
                row, 1, QTableWidgetItem(str(c_item.get("mentions", 0)))
            )


        curve = st.get("chapter_pacing_curve", [])
        self.pace_table.setRowCount(len(curve))
        for row, p_item in enumerate(curve):
            self.pace_table.setItem(
                row, 0, QTableWidgetItem(str(p_item["chapter"]))
            )
            self.pace_table.setItem(
                row, 1, QTableWidgetItem(f"{p_item['dialogue_pct']}%")
            )
            self.pace_table.setItem(
                row, 2, QTableWidgetItem(f"{p_item['action_density_pct']}%")
            )
            dump_txt = "YES" if p_item["infodump_flag"] else "No"
            self.pace_table.setItem(row, 3, QTableWidgetItem(dump_txt))
            self.pace_table.setItem(
                row, 4, QTableWidgetItem(f"{p_item['cliffhanger_score']:.2f}")
            )

        # Tab 4: Unicorn Diagnostics & Glossary
        uni = report.get("unicorn_diagnostics", {})
        uni_line = (
            f"Ending Type: {uni.get('ending_type', 'N/A')} | "
            f"Timeline: {uni.get('timeline_structure', 'N/A')}\n"
            f"Audiobook Readiness: {uni.get('audiobook_readiness', 'N/A')} | "
            f"Low-Velocity / Filler Chapters: "
            f"{uni.get('filler_chapter_count', 0)}"
        )
        self.uni_summary.setText(uni_line)

        arcs = uni.get("relationship_arcs", [])
        self.arc_table.setRowCount(len(arcs))
        for row, a_item in enumerate(arcs):
            self.arc_table.setItem(row, 0, QTableWidgetItem(a_item["pair"]))
            self.arc_table.setItem(
                row, 1, QTableWidgetItem(a_item["arc_type"])
            )
            self.arc_table.setItem(
                row, 2, QTableWidgetItem(str(a_item["act1_sentiment"]))
            )
            self.arc_table.setItem(
                row, 3, QTableWidgetItem(str(a_item["act3_sentiment"]))
            )

        gloss = uni.get("spoiler_free_glossary", [])
        self.gloss_table.setRowCount(len(gloss))
        for row, g_item in enumerate(gloss):
            self.gloss_table.setItem(
                row, 0, QTableWidgetItem(g_item["character"])
            )
            self.gloss_table.setItem(
                row, 1, QTableWidgetItem(g_item["first_appearance_line"])
            )


        # Populate Tab 6: Dynamic World, Themes & Plot Beats
        dyn = report.get("dynamic_intelligence", {})
        self.dyn_summary.setText(
            f"Setting Architecture: {dyn.get('setting_architecture', 'N/A')} | "
            f"Power / Magic Tier: {dyn.get('power_system_tier', 'N/A')}"
        )
        lex = dyn.get("worldbuilding_lexicon", [])
        self.lex_table.setRowCount(len(lex))
        for r_i, item in enumerate(lex):
            self.lex_table.setItem(r_i, 0, QTableWidgetItem(item.get("term", "")))
            self.lex_table.setItem(r_i, 1, QTableWidgetItem(str(item.get("mentions", 0))))

        thms = dyn.get("discovered_themes", [])
        self.thm_table.setRowCount(len(thms))
        for r_i, item in enumerate(thms):
            self.thm_table.setItem(r_i, 0, QTableWidgetItem(item.get("concept", "")))
            self.thm_table.setItem(r_i, 1, QTableWidgetItem(str(item.get("salience", 0))))

        dossier = dyn.get("arc_by_arc_dossier", [])
        self.dossier_table.setRowCount(len(dossier))
        for r_i, arc in enumerate(dossier):
            self.dossier_table.setItem(r_i, 0, QTableWidgetItem(arc.get("arc_title", "")))
            self.dossier_table.setItem(r_i, 1, QTableWidgetItem(", ".join(arc.get("active_cast", []))))
            self.dossier_table.setItem(r_i, 2, QTableWidgetItem("; ".join(arc.get("key_actions", []))))
            self.dossier_table.setItem(r_i, 3, QTableWidgetItem(arc.get("arc_outcome", "")))

        act_evs = dyn.get("character_action_events", [])
        self.action_table.setRowCount(len(act_evs))
        for r_i, ev in enumerate(act_evs):
            parts = ev.split(":", 1)
            ch_lbl = next(iter(parts), "") if len(parts) > 1 else ""
            act_lbl = parts[-1].strip()
            self.action_table.setItem(r_i, 0, QTableWidgetItem(ch_lbl))
            self.action_table.setItem(r_i, 1, QTableWidgetItem(act_lbl))

        beats = dyn.get("plot_turning_points", [])
        self.beat_table.setRowCount(len(beats))
        for r_i, item in enumerate(beats):
            self.beat_table.setItem(r_i, 0, QTableWidgetItem(item.get("beat_label", "")))
            self.beat_table.setItem(r_i, 1, QTableWidgetItem(str(item.get("chapter", ""))))
            self.beat_table.setItem(r_i, 2, QTableWidgetItem(str(item.get("impact_score", ""))))
            self.beat_table.setItem(r_i, 3, QTableWidgetItem(item.get("hook_snippet", "")))

        self.reason_view.setPlainText(report.get("_reasoning_text", ""))
        self._draw_visual_charts(report)
        # Populate Tab 10: Deep Character Profiles
        self._cached_char_dossiers = report.get("story_forensics", {}).get("character_dossiers", [])
        self.cp_roster_list.clear()
        for d_obj in self._cached_char_dossiers:
            lbl = f"{d_obj.get('name', '')} — {d_obj.get('role', '')} ({d_obj.get('active_span', '')})"
            self.cp_roster_list.addItem(lbl)
        self.cmp_char_a.clear(); self.cmp_char_b.clear(); nl = [x.get('name', '') for x in self._cached_char_dossiers if x.get('name')]; self.cmp_char_a.addItems(nl); self.cmp_char_b.addItems(nl); self.cmp_char_b.setCurrentIndex(1) if len(nl) >= 2 else None
        if self._cached_char_dossiers:
            self.cp_roster_list.setCurrentRow(0)
        else:
            self.cp_detail_view.setPlainText("Scan a book to generate chapter-cited Character Profiles.")

        self.json_view.setPlainText(json.dumps(report, indent=2))
        if self.worker and self.classifier:
            self.lib.save_book(
                self.worker.book_path, report,
                self.classifier.last_chapters, self.classifier.last_chapter_vecs
            )
            self.refresh_library_table()
        if self.worker and self.classifier:
            self.lib.save_book(
                self.worker.book_path, report,
                self.classifier.last_chapters, self.classifier.last_chapter_vecs
            )
            self.refresh_library_table()

    def on_scan_error(self, message: str):
        self.progress.setRange(0, 1)
        self.btn_open.setEnabled(True)
        self.status_label.setText("Scan failed.")
        QMessageBox.critical(self, "Scan Error", message)

    def export_json(self):
        if not self.current_report:
            return
        stem = Path(self.current_report["file_name"]).stem
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save JSON Report", f"{stem}_tags.json", "JSON (*.json)"
        )
        if save_path:
            with open(save_path, "w", encoding="utf-8") as f:
                json.dump(self.current_report, f, indent=2)
            self.status_label.setText(f"Saved report to {Path(save_path).name}")

    def copy_reasoning_text(self):
        text = self.reason_view.toPlainText().strip()
        if text:
            QApplication.clipboard().setText(text)
            self.status_label.setText("Logic & Reasoning audit copied to clipboard!")

    def copy_trace(self):
        if not self.current_report or "_diagnostic_trace" not in self.current_report:
            return
        trace_str = compact_trace_for_clipboard(self.current_report["_diagnostic_trace"], max_chars=8100)
        QApplication.clipboard().setText(trace_str)
        self.status_label.setText(
            f"Compact trace copied ({len(trace_str)} chars <= 8,192)! Paste it in chat."
        )


    def filter_library_rows(self, text: str):
        needle = text.strip().lower()
        for r in range(self.lib_table.rowCount()):
            parts = []
            for c in range(self.lib_table.columnCount()):
                cell = self.lib_table.item(r, c)
                if cell is not None:
                    parts.append(cell.text().lower())
            row_txt = " ".join(parts)
            self.lib_table.setRowHidden(r, bool(needle) and needle not in row_txt)

    def filter_character_roster(self, text: str):
        needle = text.strip().lower()
        for i in range(self.cp_roster_list.count()):
            item = self.cp_roster_list.item(i)
            if item is not None:
                item.setHidden(bool(needle) and needle not in item.text().lower())

    def render_character_wiki_html(self, d: dict) -> str:
        import html
        name = html.escape(d.get("name", ""))
        role = html.escape(d.get("role", ""))
        aliases = html.escape(", ".join(d.get("aliases_and_epithets", [])) or "None detected")
        span = html.escape(d.get("active_span", ""))
        cov = d.get("chapter_presence_pct", 0)
        ment = d.get("mentions", 0)
        cent = d.get("graph_centrality", 0)
        voice = html.escape(d.get("voice_fingerprint", ""))
        powers = html.escape(", ".join(d.get("signature_powers_and_traits", [])) or "Standard / Grounded")
        bio = html.escape(d.get("cohesive_biography_portrait", ""))
        inside_p = html.escape(d.get("inside_perspective", ""))
        outside_p = html.escape(d.get("outside_perspective", ""))
        csyn = d.get("category_syntheses", {})

        def _sec_html(title: str, items: list, syn_key: str = "") -> str:
            syn_txt = html.escape(csyn.get(syn_key, "")) if syn_key else ""
            syn_box = (
                f"<div style='background:#f8fafc;border-left:3px solid #2b6cb0;"
                f"padding:8px 12px;margin:6px 0;color:#1e293b;'>"
                f"<b>Synthesized Analysis:</b> {syn_txt}</div>"
            ) if syn_txt else ""
            if not items and not syn_txt:
                return f"<h3 style='color:#2c3e50;margin-top:14px;'>{title}</h3><p style='color:#7f8c8d;'><i>No explicit chapter lines extracted.</i></p>"
            lis = "".join(f"<li style='margin-bottom:5px;'>{html.escape(str(it))}</li>" for it in items)
            ul_html = f"<ul style='margin-top:4px;'>{lis}</ul>" if lis else ""
            return f"<details open style='margin-top:10px;border:1px solid #d9e2ec;border-radius:6px;padding:6px 10px;background:#ffffff;'><summary style='cursor:pointer;font-weight:bold;color:#1a73e8;font-size:10.5pt;'>{title}</summary>{syn_box}{ul_html}</details>"

        rel_rows = []
        for r in d.get("relationships", []):
            m_s = f" <i>[{html.escape(r.get('modifiers', ''))}]</i>" if r.get("modifiers") else ""
            rel_rows.append(
                f"<li><b>{html.escape(r.get('other', ''))}</b> ({r.get('interactions', 0)}x | "
                f"{html.escape(r.get('sentiment_shift', ''))}): {html.escape(r.get('dynamic', ''))}{m_s}</li>"
            )
        rel_syn = html.escape(csyn.get("relationships", ""))
        rel_syn_box = f"<div style='background:#f8fafc;border-left:3px solid #2b6cb0;padding:8px 12px;margin:6px 0;color:#1e293b;'><b>Synthesized Analysis:</b> {rel_syn}</div>" if rel_syn else ""
        rel_html = f"<h3 style='color:#1a73e8;border-bottom:1px solid #dce3ec;padding-bottom:3px;margin-top:14px;'>7. Relationship Dynamics & Social Web</h3>{rel_syn_box}<ul>{''.join(rel_rows)}</ul>" if (rel_rows or rel_syn) else ""
        ai_wiki = [d.get("llm_synthesized_wiki")] if d.get("llm_synthesized_wiki") else []

        return f"""
        <div style='font-family:Segoe UI,sans-serif;padding:8px;'>
          <div style='background:#f0f4f9;border-left:4px solid #1a73e8;padding:10px 14px;border-radius:4px;'>
            <h2 style='margin:0;color:#102a43;'>{name} <span style='font-size:11pt;color:#1a73e8;'>[{role}]</span></h2>
            <p style='margin:4px 0 0 0;font-size:9.5pt;color:#486581;'><b>Aliases:</b> {aliases} &nbsp;|&nbsp; <b>Active:</b> {span} ({cov}%) &nbsp;|&nbsp; <b>Mentions:</b> {ment} &nbsp;|&nbsp; <b>Centrality:</b> {cent}</p>
            <p style='margin:3px 0 0 0;font-size:9.5pt;color:#486581;'><b>Voice:</b> {voice} &nbsp;|&nbsp; <b>Traits/Powers:</b> {powers}</p>
          </div>
          <div style='background:#ffffff;border:1px solid #d9e2ec;padding:10px 14px;margin-top:10px;border-radius:4px;'>
            <h3 style='margin:0 0 6px 0;color:#102a43;'>Cohesive Character Portrait</h3>
            <p style='margin:0;line-height:1.55;'>{bio.replace(chr(10), '<br>')}</p>
            <p style='margin:8px 0 0 0;'><b>Inside Perspective:</b> {inside_p}</p>
            <p style='margin:6px 0 0 0;'><b>Outside Perspective:</b> {outside_p}</p>
          </div>
          {_sec_html("AI-Synthesized Deep Character Wiki (Tree-Merged)", ai_wiki)}
          {_sec_html("0. Roles, Occupations, Leadership & Personal Desires", d.get("roles_occupations_and_desires", []), "roles_desires")}
          {_sec_html("1. Origin, Backstory & Introduction Evidence", d.get("origin_and_history_evidence", []), "origin_history")}
          {_sec_html("2. Psychological Wounds, Trauma & Coping Mechanisms", d.get("psychological_wounds_and_coping", []), "psychology")}
          {_sec_html("3. Powers, Capabilities & Action Evidence", d.get("power_and_ability_evidence", []), "powers")}
          {_sec_html("4. Moral Boundaries & Non-Negotiable Code", d.get("moral_boundaries_and_code", []), "morals")}
          {_sec_html("5. Knowledge Asymmetry, Secrets & Foreknowledge", d.get("knowledge_asymmetry_and_secrets", []), "secrets")}
          {_sec_html("6. Subtextual Masking (Hostile Speech vs. Gentle Actions)", d.get("subtextual_masking_moments", []), "masking")}
          {rel_html}
          {_sec_html("8. Chronological Chapter-by-Chapter Evidence Log", d.get("chronological_chapter_evidence", []), "arc_journey")}
          {_sec_html("9. External Reputation & How Other Characters Experience Them", [], "peer_reputation")}
        </div>"""

    def display_selected_character_profile(self, row: int):
        dossiers = getattr(self, "_cached_char_dossiers", [])
        if row in range(len(dossiers)):
            self.cp_detail_view.setHtml(self.render_character_wiki_html(dossiers[row]))
    def _consolidate_tabs_into_six_workspaces(self):
        """Reorganizes the 10 granular tabs into 6 cohesive, intuitive user workspaces."""
        if getattr(self, "_tabs_consolidated", False) or self.tabs.count() < 8:
            return
        self._tabs_consolidated = True
        tab_map = {}
        while self.tabs.count() > 0:
            title = self.tabs.tabText(0)
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            tab_map[title] = w

        def _make_subtabs(pairs):
            sub = QTabWidget()
            for lbl, widget in pairs:
                if widget is not None:
                    sub.addTab(widget, lbl)
            return sub

        # Workspace 1: Overview & Book DNA (Genres, Subgenres, Tropes, Moods & Warnings)
        w1 = _make_subtabs([
            ("Genres, Subgenres & DNA", tab_map.get("Genres & Subgenres")),
            ("Tropes, Moods & Content Warnings", tab_map.get("Tropes, Moods & Warnings")),
        ])
        self.tabs.addTab(w1, "1. Overview & DNA")

        # Workspace 2: Characters & Profiles (Split-Pane Biographies + Full Cast Graph)
        w2 = _make_subtabs([
            ("Character Biographies & Evidence", tab_map.get("Character Profiles")),
            ("Cast Graph & Prose Stylometrics", tab_map.get("Structure, Pacing & Cast")),
        ])
        self.tabs.addTab(w2, "2. Characters & Cast")

        # Workspace 3: Relationship Dynamics (Grouped Social Web + 3-Phase Evolution + Plot Actions)
        w3 = _make_subtabs([
            ("Character-Grouped Relationship Web", tab_map.get("Relationship Web")),
            ("Relationship Arcs & Verified Actions", tab_map.get("Unicorn Diagnostics")),
        ])
        self.tabs.addTab(w3, "3. Relationships & Actions")

        # Workspace 4: Story, World & Visuals (4-Arc Dossier, World Lexicon, Plot Beats & Pacing Charts)
        w4 = _make_subtabs([
            ("4-Arc Dossier, World & Plot Beats", tab_map.get("World, Themes & Plot Beats")),
            ("Visual Mood & Tension Charts", tab_map.get("Visual Charts")),
        ])
        self.tabs.addTab(w4, "4. Story, World & Visuals")

        # Workspace 5: Deep Audit & JSON (Explainable Logic & Reasoning + Raw JSON)
        w5 = _make_subtabs([
            ("In-Depth Logic & Reasoning Audit", tab_map.get("Logic & Reasoning")),
            ("Raw JSON Trace", tab_map.get("Raw JSON")),
        ])
        self.tabs.addTab(w5, "5. Full Audit & JSON")

        # Workspace 6: Library & Vibe Search
        if "Library & Vibe Search" in tab_map:
            self.tabs.addTab(tab_map["Library & Vibe Search"], "6. Library & Vibe Search")


    def trigger_micro_llm_wiki(self):
        row = self.cp_roster_list.currentRow()
        dossiers = getattr(self, "_cached_char_dossiers", [])
        if row < 0 or row >= len(dossiers) or not getattr(self, "last_report", None):
            return
        model_name = self.llm_model_combo.currentText().strip() or "qwen2.5:1.5b"
        c_name = dossiers[row].get("name", "Character")
        self.btn_synth_wiki.setEnabled(False)
        self.btn_synth_wiki.setText(f"Synthesizing {c_name}...")
        self.status_label.setText(f"Running local {model_name} on {c_name}'s 4-Act cross-referenced evidence...")
        self.wiki_worker = WikiSynthWorker(row, dossiers[row], self.last_report or {}, model_name)
        self.wiki_worker.finished.connect(self.on_wiki_synth_finished)
        self.wiki_worker.start()

    def on_wiki_synth_finished(self, row_idx: int, wiki_text: str):
        self.btn_synth_wiki.setEnabled(True)
        self.btn_synth_wiki.setText("Synthesize Deep Wiki (Micro-LLM)")
        dossiers = getattr(self, "_cached_char_dossiers", [])
        if 0 <= row_idx < len(dossiers):
            dossiers[row_idx]["llm_synthesized_wiki"] = wiki_text
            if self.cp_roster_list.currentRow() == row_idx:
                self.cp_detail_view.setHtml(self.render_character_wiki_html(dossiers[row_idx]))
            self.status_label.setText(f"Completed Deep Wiki synthesis for {dossiers[row_idx].get('name', '')}!")


    def trigger_export_bible(self):
        rep = getattr(self, "last_report", None)
        if not rep:
            return
        stem = Path(rep.get("file_name", "Story_Bible")).stem
        save_p, _ = QFileDialog.getSaveFileName(
            self, "Save Story & Character Bible", f"{stem}_Character_Bible.html", "HTML Files (*.html)"
        )
        if save_p:
            export_book_bible_html(rep, save_p)
            self.status_label.setText(f"Exported standalone Character Bible to {Path(save_p).name}")

    def trigger_social_network_popup(self):
        rep = getattr(self, "last_report", None)
        if not rep:
            return
        import networkx as nx
        import matplotlib.pyplot as plt
        arcs = rep.get("unicorn_diagnostics", {}).get("relationship_arcs", [])[:18]
        if not arcs:
            return
        G = nx.Graph()
        for a in arcs:
            u, v = a.get("char_a", ""), a.get("char_b", "")
            if u and v:
                G.add_edge(u, v, weight=max(1, a.get("interactions", 1)), sent=a.get("act3_sentiment", 0.0))
        plt.figure(figsize=(9, 6))
        pos = nx.spring_layout(G, seed=42, k=0.9)
        widths = [min(5.0, 0.8 + (G[u][v]["weight"] / 180.0)) for u, v in G.edges()]
        colors = ["#2e7d32" if G[u][v]["sent"] >= 0.1 else ("#c62828" if G[u][v]["sent"] <= -0.05 else "#546e7a") for u, v in G.edges()]
        nx.draw_networkx(G, pos, with_labels=True, node_color="#bbdefb", node_size=1400, font_size=9, font_weight="bold", width=widths, edge_color=colors)
        plt.title(f"Character Social Topology — {rep.get('file_name', '')}")
        plt.axis("off")
        plt.tight_layout()
        plt.show()


    def trigger_ask_book(self):
        q_txt = self.qa_input.text().strip()
        if q_txt and getattr(self, "last_report", None):
            self.btn_ask_book.setEnabled(False)
            self.qa_worker = BookQAWorker("qa", q_txt, "", self.last_report or {}, self.llm_model_combo.currentText().strip() or "qwen2.5:1.5b")
            self.qa_worker.finished.connect(self.on_qa_or_compare_finished)
            self.qa_worker.start()

    def trigger_compare_chars(self):
        ca, cb = self.cmp_char_a.currentText().strip(), self.cmp_char_b.currentText().strip()
        if ca and cb and ca != cb and getattr(self, "last_report", None):
            self.btn_cmp_chars.setEnabled(False)
            self.qa_worker = BookQAWorker("cmp", ca, cb, self.last_report or {}, self.llm_model_combo.currentText().strip() or "qwen2.5:1.5b")
            self.qa_worker.finished.connect(self.on_qa_or_compare_finished)
            self.qa_worker.start()

    def on_qa_or_compare_finished(self, title: str, body: str):
        import html
        self.btn_ask_book.setEnabled(True); self.btn_cmp_chars.setEnabled(True)
        self.cp_detail_view.setHtml(f"<div style='font-family:Segoe UI;padding:12px;'><h2>{html.escape(title)}</h2><p style='line-height:1.5;'>{html.escape(body).replace(chr(10), '<br>')}</p></div>")

    def refresh_library_table(self):
        books = self.lib.list_books_with_taste_scores()
        self.lib_table.setRowCount(len(books))
        for row, b in enumerate(books):
            fav_star = "★" if b.get("favorite") == 1 else ""
            self.lib_table.setItem(row, 0, QTableWidgetItem(str(b.get("id", ""))))
            self.lib_table.setItem(row, 1, QTableWidgetItem(fav_star))
            self.lib_table.setItem(row, 2, QTableWidgetItem(b.get("file_name", "")))
            self.lib_table.setItem(row, 3, QTableWidgetItem(b.get("taste_match", "")))
            self.lib_table.setItem(row, 4, QTableWidgetItem(b.get("ip_status", "")))
            self.lib_table.setItem(row, 5, QTableWidgetItem(b.get("genres", "")))
            self.lib_table.setItem(row, 6, QTableWidgetItem(b.get("tropes", "")))
            self.lib_table.setItem(row, 7, QTableWidgetItem(b.get("ending", "")))

    def scan_folder_batch(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder of Books")
        if not folder:
            return
        if self.classifier is None:
            self.status_label.setText("Loading MiniLM & spaCy models...")
            QApplication.processEvents()
            base_dir = Path(__file__).resolve().parent
            self.classifier = ZeroLLMClassifier(
                str(base_dir / "taxonomy.json"), str(base_dir / "tags_taxonomy.json")
            )
        self.btn_batch.setEnabled(False)
        self.progress.setRange(0, 0)
        self.batch_worker = BatchScanWorker(folder, self.classifier, self.lib)
        self.batch_worker.progress_msg.connect(self.status_label.setText)
        self.batch_worker.book_indexed.connect(lambda _: self.refresh_library_table())
        self.batch_worker.finished.connect(self.on_batch_finished)
        self.batch_worker.start()

    def on_batch_finished(self, added_count: int):
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.btn_batch.setEnabled(True)
        self.refresh_library_table()
        self.status_label.setText(f"Batch scan complete! Added {added_count} new books.")

    def _get_selected_book_id(self) -> int | None:
        row = self.lib_table.currentRow()
        if row < 0:
            return None
        item = self.lib_table.item(row, 0)
        return int(item.text()) if item and item.text().isdigit() else None

    def toggle_selected_favorite(self):
        bid = self._get_selected_book_id()
        if bid is not None:
            self.lib.toggle_favorite(bid)
            self.refresh_library_table()

    def find_selected_read_alikes(self):
        bid = self._get_selected_book_id()
        if bid is None:
            return
        matches = self.lib.find_read_alikes(bid)
        self.vibe_table.setRowCount(len(matches))
        for row, m in enumerate(matches):
            self.vibe_table.setItem(row, 0, QTableWidgetItem(m.get("file_name", "")))
            self.vibe_table.setItem(row, 1, QTableWidgetItem("Whole Book"))
            self.vibe_table.setItem(row, 2, QTableWidgetItem(m.get("match_pct", "")))
            self.vibe_table.setItem(row, 3, QTableWidgetItem(m.get("shared_tags", "")))

    def run_vibe_search(self):
        query = self.vibe_input.text().strip()
        if not query:
            return
        if self.classifier is None:
            self.status_label.setText("Loading MiniLM model for semantic search...")
            QApplication.processEvents()
            base_dir = Path(__file__).resolve().parent
            self.classifier = ZeroLLMClassifier(
                str(base_dir / "taxonomy.json"), str(base_dir / "tags_taxonomy.json")
            )
        q_vec = self.classifier.model.encode(query, normalize_embeddings=True)
        hits = self.lib.search_vibe(q_vec)
        self.vibe_table.setRowCount(len(hits))
        for row, h in enumerate(hits):
            self.vibe_table.setItem(row, 0, QTableWidgetItem(h.get("file_name", "")))
            self.vibe_table.setItem(row, 1, QTableWidgetItem(str(h.get("chapter", ""))))
            self.vibe_table.setItem(row, 2, QTableWidgetItem(str(h.get("similarity", ""))))
            self.vibe_table.setItem(row, 3, QTableWidgetItem(h.get("preview", "")))

    def _draw_visual_charts(self, report: dict):
        self.fig.clear()
        ax1 = self.fig.add_subplot(211)
        ax2 = self.fig.add_subplot(212)

        # Top Chart: StoryGraph Mood Distribution
        moods = report.get("mood_pie", [])
        if moods:
            labels = [m.get("mood", "") for m in moods]
            vals = [m.get("percentage", 0) for m in moods]
            ax1.barh(labels[::-1], vals[::-1], color="#4a90e2")
            ax1.set_title("StoryGraph Mood Profile (%)", fontsize=10, fontweight="bold")
            ax1.set_xlabel("Share (%)")

        # Bottom Chart: Chapter-by-Chapter Tension / Cliffhanger Curve
        curve = report.get("structural_analysis", {}).get("chapter_pacing_curve", [])
        if curve:
            ch_nums = [c.get("chapter", i + 1) for i, c in enumerate(curve)]
            tensions = [float(c.get("cliffhanger_score", 0.0)) for c in curve]
            ax2.plot(ch_nums, tensions, marker="o", linewidth=1.8, color="#e67e22")
            ax2.fill_between(ch_nums, tensions, alpha=0.18, color="#e67e22")
            ax2.set_title("Chapter-by-Chapter Narrative Tension & Cliffhanger Velocity", fontsize=10, fontweight="bold")
            ax2.set_xlabel("Chapter #")
            ax2.set_ylabel("Tension")

        self.fig.tight_layout()
        self.canvas.draw()

    def push_to_calibre_cli(self):
        import subprocess, shutil
        calibre_exe = shutil.which("calibredb") or r"C:\Program Files\Calibre2\calibredb.exe"
        if not Path(calibre_exe).exists():
            QMessageBox.warning(
                self, "Calibre Not Found",
                "Could not find calibredb.exe. Use 'Export Library CSV (Calibre)' instead."
            )
            return
        books = self.lib.list_books_with_taste_scores()
        if not books:
            return
        updated = 0
        for b in books:
            title_stem = Path(b.get("file_name", "")).stem.split(" - ").pop(0).strip()
            tags_str = ", ".join(filter(None, [b.get("ip_status"), b.get("genres"), b.get("tropes"), b.get("ending")]))
            try:
                res = subprocess.run(
                    [calibre_exe, "list", "-s", f'title:"{title_stem}"', "--for-machine"],
                    capture_output=True, text=True, timeout=10
                )
                import json as _j
                matches = _j.loads(res.stdout) if res.stdout.strip().startswith("[") else []
                for m in matches:
                    cid = str(m.get("id", ""))
                    if cid:
                        subprocess.run(
                            [calibre_exe, "set_metadata", cid, "-f", f"tags:{tags_str}"],
                            capture_output=True, timeout=10
                        )
                        updated += 1
            except Exception:
                continue
        self.status_label.setText(f"Synced tags to {updated} matching book(s) in Calibre!")

    def export_library_csv(self):
        import csv
        books = self.lib.list_books_with_taste_scores()
        if not books:
            return
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Export Calibre CSV", "book_library_tags.csv", "CSV (*.csv)"
        )
        if save_path:
            with open(save_path, "w", newline="", encoding="utf-8") as cf:
                first_row = next(iter(books))
                writer = csv.DictWriter(cf, fieldnames=list(first_row.keys()))
                writer.writeheader()
                for b in books:
                    writer.writerow(b)
            self.status_label.setText(f"Exported library CSV to {Path(save_path).name}")


            self.status_label.setText(f"Exported library CSV to {Path(save_path).name}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TaggerWindow()
    window.show()
    sys.exit(app.exec())
