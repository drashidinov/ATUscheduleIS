#!/usr/bin/env python3
"""Regenerates src/lessons_data.js from data/parsed_lessons.json.

Usage: python3 scripts/gen_lessons_js.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def main():
    parsed = json.load(open(ROOT / "data" / "parsed_lessons.json", encoding="utf-8"))
    compact = json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).replace("</script>", "<\\/script>")
    out = ROOT / "src" / "lessons_data.js"
    out.write_text("const LESSONS = " + compact + ";\n", encoding="utf-8")
    print(f"Wrote {out} ({len(compact)} bytes, {len(parsed)} lessons)")
    exams_path = ROOT / "data" / "exams.json"
    exams = json.load(open(exams_path, encoding="utf-8")) if exams_path.exists() else []
    ec = json.dumps(exams, ensure_ascii=False, separators=(",", ":")).replace("</script>", "<\\/script>")
    (ROOT / "src" / "exams_data.js").write_text("const EXAMS = " + ec + ";\n", encoding="utf-8")
    print(f"Wrote src/exams_data.js ({len(exams)} exams)")

if __name__ == "__main__":
    main()
