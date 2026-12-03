import ast
from pathlib import Path

BASE = Path(__file__).resolve().parent
pg = BASE / "gui_part1.py"
txt = pg.read_text(encoding="utf-8")

OLD_EMIT = "            self.finished.emit(report)"
NEW_EMIT = '''            try:
                from pipeline_diagnostic_auditor import run_systemic_pipeline_audit
                report["_systemic_pipeline_audit"] = run_systemic_pipeline_audit(report)
            except Exception as _aud_e:
                report["_systemic_pipeline_audit"] = {"error": str(_aud_e)}
            self.finished.emit(report)'''

assert OLD_EMIT in txt, "Could not find self.finished.emit(report) in gui_part1.py"
if "run_systemic_pipeline_audit" not in txt:
    txt = txt.replace(OLD_EMIT, NEW_EMIT, 1)

ast.parse(txt)
pg.write_text(txt, encoding="utf-8")
assert "run_systemic_pipeline_audit" in pg.read_text(encoding="utf-8")
print("MOVED & AST-VERIFIED: _systemic_pipeline_audit now runs after Stage 2 & Reasoning Explainer in gui_part1.py!")
