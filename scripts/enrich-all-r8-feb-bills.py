#!/usr/bin/env python3
"""令和8年2月定例会の bill_contents を公式 PDF 説明文から補完する（既存 JSON 向け）。"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from lib.bill_pdf_content import (  # noqa: E402
    BillPdfConfig,
    apply_contents_to_bill,
    bill_key_from_number,
    load_pdf_sections,
    pdf_for_key_shizuoka_r8_feb,
)

BILLS_DIR = ROOT / "data" / "bills"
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
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
    "+00:00", "Z"
)


def is_empty(bill: dict) -> bool:
    return all(
        c.get("summary", "") == "" and c.get("content", "") == ""
        for c in bill.get("bill_contents", [])
    )


def needs_reenrich(bill: dict) -> bool:
    if is_empty(bill):
        return True
    return any(
        "自動抽出ができなかった" in c.get("content", "")
        for c in bill.get("bill_contents", [])
    )


def main() -> None:
    config = BillPdfConfig(
        pdf_base=PDF_BASE,
        session_url=SESSION_URL,
        session_line="令和8年2月定例会（2026年2月9日〜3月19日）",
        bill_pdfs=BILL_PDFS,
        tmp_dir=Path("/tmp/shizuoka-pdf-enrich"),
    )
    sections = load_pdf_sections(config)
    updated = skipped = no_pdf = url_fixed = 0

    paths = sorted(BILLS_DIR.glob("shizuoka-r8-feb-2026-bill-*.json"))
    for path in paths:
        bill = json.loads(path.read_text(encoding="utf-8"))
        if bill.get("council_session_id") != SESSION_ID:
            continue

        key = bill_key_from_number(bill["bill_number"])
        pdf_url = f"{PDF_BASE}{pdf_for_key_shizuoka_r8_feb(key)}"
        changed = bill.get("pdf_url") != pdf_url
        if changed:
            bill["pdf_url"] = pdf_url
            url_fixed += 1

        if not needs_reenrich(bill):
            if changed:
                path.write_text(
                    json.dumps(bill, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            skipped += 1
            continue

        if apply_contents_to_bill(bill, sections, config, NOW):
            updated += 1
        else:
            no_pdf += 1

        path.write_text(
            json.dumps(bill, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        json.dumps(
            {
                "pdf_sections": len(sections),
                "updated_from_pdf": updated,
                "fallback_no_pdf": no_pdf,
                "pdf_url_fixed": url_fixed,
                "skipped_already_filled": skipped,
                "total_bills": len(paths),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
