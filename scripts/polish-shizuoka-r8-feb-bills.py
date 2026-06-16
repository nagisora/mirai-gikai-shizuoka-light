#!/usr/bin/env python3
"""令和8年2月定例会の bill_contents を一括整形（144件等）。"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from lib.bill_content_polish import load_faction_names, polish_bill_contents  # noqa: E402
from lib.bill_pdf_content import BillPdfConfig, load_pdf_sections  # noqa: E402

BILLS_DIR = ROOT / "data" / "bills"
FACTIONS_DIR = ROOT / "data" / "factions"
SESSION_ID = "shizuoka-r8-feb-2026"
PDF_BASE = "https://www.city.shizuoka.lg.jp/documents/58011/"
SESSION_URL = "https://www.city.shizuoka.lg.jp/gikai/s900188.html"
BILL_PDFS = (
    "2gatsumaru1.pdf",
    "2gatsumaru2r.pdf",
    "2gatsumaru5r.pdf",
    "2gatsumaru12.pdf",
    "2gatsumaru13.pdf",
)
SKIP_IDS = frozenset(
    {
        "shizuoka-r8-feb-2026-bill-30",
        "shizuoka-r8-feb-2026-bill-65",
        "shizuoka-r8-feb-2026-bill-86",
        "shizuoka-r8-feb-2026-bill-142",
    }
)
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
    "+00:00", "Z"
)


def main() -> None:
    config = BillPdfConfig(
        pdf_base=PDF_BASE,
        session_url=SESSION_URL,
        session_line="令和8年2月定例会（2026年2月9日〜3月19日）",
        bill_pdfs=BILL_PDFS,
        tmp_dir=Path("/tmp/shizuoka-pdf-polish"),
    )
    sections = load_pdf_sections(config)
    factions = load_faction_names(FACTIONS_DIR)

    polished = skipped = 0
    paths = sorted(BILLS_DIR.glob("shizuoka-r8-feb-2026-bill-*.json"))
    for path in paths:
        bill = json.loads(path.read_text(encoding="utf-8"))
        if bill.get("council_session_id") != SESSION_ID:
            continue
        if bill["id"] in SKIP_IDS:
            skipped += 1
            continue

        polish_bill_contents(bill, sections, factions, config, NOW)
        path.write_text(
            json.dumps(bill, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        polished += 1

    print(
        json.dumps(
            {
                "pdf_sections": len(sections),
                "polished": polished,
                "skipped_featured": skipped,
                "total_bills": len(paths),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
