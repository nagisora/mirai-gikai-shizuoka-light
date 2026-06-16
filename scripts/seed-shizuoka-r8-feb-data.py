#!/usr/bin/env python3
"""令和8年2月定例会の data/ 初期データを公式 PDF から生成する。"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from lib.bill_pdf_content import (  # noqa: E402
    BillPdfConfig,
    build_bill_contents,
    load_pdf_sections,
)
DATA = ROOT / "data"
TMP = Path("/tmp/shizuoka-pdf")
SESSION_ID = "shizuoka-r8-feb-2026"
SESSION_SLUG = "r8-feb-2026"
SESSION_START = "2026-02-09"
SESSION_END = "2026-03-19"
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
    "+00:00", "Z"
)
PDF_BASE = "https://www.city.shizuoka.lg.jp/documents/58011/"
RESULT_URL = (
    "https://www.city.shizuoka.lg.jp/documents/6558/202602gatu_gigetukekka_02.pdf"
)
BILL_PDFS = [
    "2gatsumaru1.pdf",
    "2gatsumaru2r.pdf",
    "2gatsumaru5r.pdf",
    "2gatsumaru12.pdf",
    "2gatsumaru13.pdf",
]
TRANS = str.maketrans("０１２３４５６７８９", "0123456789")

FACTIONS = [
    {
        "id": "shizuoka-faction-jimin",
        "name": "自由民主党静岡市議会議員団",
        "display_name": "自由民主党",
        "alternative_names": ["自民党", "自由民主党静岡市議会議員団"],
        "sort_order": 1,
    },
    {
        "id": "shizuoka-faction-shiseikai",
        "name": "志政会",
        "display_name": "志政会",
        "alternative_names": ["志政会"],
        "sort_order": 2,
    },
    {
        "id": "shizuoka-faction-komei",
        "name": "公明党静岡市議会",
        "display_name": "公明党",
        "alternative_names": ["公明党静岡市議会", "公明党"],
        "sort_order": 3,
    },
    {
        "id": "shizuoka-faction-kyosan",
        "name": "日本共産党静岡市議会議員団",
        "display_name": "日本共産党",
        "alternative_names": ["共産党", "日本共産党静岡市議会議員団"],
        "sort_order": 4,
    },
    {
        "id": "shizuoka-faction-rikken",
        "name": "静岡市議会立憲民主党",
        "display_name": "立憲民主党",
        "alternative_names": ["民主党", "静岡市議会立憲民主党", "立憲民主党"],
        "sort_order": 5,
    },
    {
        "id": "shizuoka-faction-sosei",
        "name": "創生静岡",
        "display_name": "創生静岡",
        "alternative_names": ["創生静岡", "静"],
        "sort_order": 6,
    },
    {
        "id": "shizuoka-faction-changing",
        "name": "チェンジングしずおかプロジェクト",
        "display_name": "チェンジング",
        "alternative_names": [
            "チェンジング",
            "チェンジングしずおかプロジェクト",
        ],
        "sort_order": 7,
    },
    {
        "id": "shizuoka-faction-green",
        "name": "緑の党グリーンズジャパン",
        "display_name": "緑の党",
        "alternative_names": ["緑の党", "緑の党グリーンズジャパン", "緑"],
        "sort_order": 8,
    },
]

TAGS = [
    ("shizuoka-tag-finance", "財政・予算", 1),
    ("shizuoka-tag-child", "子育て", 2),
    ("shizuoka-tag-education", "教育", 3),
    ("shizuoka-tag-welfare", "福祉", 4),
    ("shizuoka-tag-environment", "環境", 5),
    ("shizuoka-tag-urban", "都市計画", 6),
    ("shizuoka-tag-infrastructure", "インフラ", 7),
    ("shizuoka-tag-culture", "文化・スポーツ", 8),
    ("shizuoka-tag-governance", "行政・制度", 9),
    ("shizuoka-tag-safety", "防災・安全", None),
]

FACTION_IDS = [f["id"] for f in FACTIONS]


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)


def pdf_text(path: Path, layout: bool = False) -> str:
    args = ["pdftotext"]
    if layout:
        args.append("-layout")
    args.extend([str(path), "-"])
    raw = subprocess.check_output(args, stderr=subprocess.DEVNULL)
    return raw.decode("utf-8", errors="replace").translate(TRANS)


def parse_titles_from_bill_pdfs() -> dict[str, str]:
    titles: dict[str, str] = {}
    for name in BILL_PDFS:
        text = pdf_text(TMP / name)
        for m in re.finditer(
            r"議案第(\d+)号\s*\n\s*\n?\s*([^\n]+)", text
        ):
            num, title = m.group(1), m.group(2).strip()
            if num not in titles or len(title) > len(titles[num]):
                titles[num] = title
        for m in re.finditer(
            r"諮問第(\d+)号\s*\n\s*\n?\s*([^\n]+)", text
        ):
            titles[f"shomon-{m.group(1)}"] = m.group(2).strip()
        for m in re.finditer(
            r"発議第(\d+)号\s*\n\s*\n?\s*([^\n]+)", text
        ):
            titles[f"hatsugi-{m.group(1)}"] = m.group(2).strip()
    return titles


def parse_votes(segment: str) -> list[str]:
    symbols = re.findall(r"[○×△]", segment)
    symbols = symbols[:8]
    mapped: list[str] = []
    for s in symbols:
        if s == "○":
            mapped.append("for")
        elif s == "×":
            mapped.append("against")
        else:
            mapped.append("neutral")
    return mapped


def map_status(result: str, note: str | None) -> tuple[str, str | None]:
    note = (note or "").strip() or None
    if result in ("可決", "賛成"):
        if note in (None, "全会一致", "賛成多数"):
            return "approved", None
        if note in ("原案可決", "修正可決", "承認", "同意", "採択", "趣旨採択"):
            return "approved", note
        return "approved", note
    if result == "同意":
        return "approved", "同意"
    if result == "否決":
        return "rejected", note if note not in (None, "全会一致") else None
    if result == "不採択":
        return "rejected", "不採択"
    return "submitted", None


def merge_title(prefix: str, suffix: str) -> str:
    prefix = prefix.strip()
    suffix = suffix.strip()
    if not prefix:
        return suffix
    if not suffix:
        return prefix
    if prefix.endswith(("につい", "について", "の一", "等")) or suffix in (
        "て",
        "いて",
        "について",
    ):
        return (prefix + suffix).replace("についてて", "について")
    if suffix.startswith("关于"):
        return prefix
    return prefix if len(prefix) >= len(suffix) else suffix


def extract_vote_row(text: str) -> dict | None:
    if not re.search(r"[○×△]", text):
        return None
    result_m = re.search(r"(可決|否決|同意|賛成|不採択)", text)
    if not result_m:
        return None
    result = result_m.group(1)
    note_m = re.search(
        r"(全会一致|賛成多数|賛成少数|原案可決|修正可決|承認|採択|趣旨採択|不採択)",
        text,
    )
    note = note_m.group(1) if note_m else None
    title = text.split(result)[0].strip()
    title = re.sub(r"\s{2,}.*", "", title).strip()
    title = title.replace("【修正案】", "").replace("【原案】", "").strip()
    return {
        "title": title,
        "result": result,
        "note": note,
        "votes": parse_votes(text),
        "is_genan": "原案" in text,
        "is_shusei": "修正案" in text,
    }


def parse_results(layout_text: str) -> list[dict]:
    lines = layout_text.splitlines()
    rows: list[dict] = []
    pending_prefix = ""
    seen_keys: set[str] = set()

    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue

        m = re.search(
            r"((?:諮問第|議案第|発議第)(\d+)号)\s*(.*)$", stripped
        )
        if m and ("○" in stripped or "×" in stripped or "△" in stripped):
            prefix_full, num, rest = m.group(1), m.group(2), m.group(3)
            if prefix_full.startswith("諮問"):
                key = f"shomon-{num}"
            elif prefix_full.startswith("発議"):
                key = f"hatsugi-{num}"
            else:
                key = num

            result_m = re.search(r"(可決|否決|同意|賛成|不採択)", rest)
            result = result_m.group(1) if result_m else "可決"
            note_m = re.search(
                r"(全会一致|賛成多数|賛成少数|原案可決|修正可決|承認|採択|趣旨採択|不採択)",
                rest,
            )
            note = note_m.group(1) if note_m else None
            inline_title = rest.split(result)[0].strip() if result_m else ""
            inline_title = re.sub(r"\s{2,}.*", "", inline_title).strip()

            suffix = ""
            if i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                if nxt and not re.search(
                    r"(?:議案第|諮問第|発議第)", nxt
                ) and "○" not in nxt:
                    if len(nxt) < 80 and not nxt.startswith("（"):
                        suffix = nxt

            title = merge_title(
                merge_title(pending_prefix, inline_title), suffix
            )
            pending_prefix = ""

            rows.append(
                {
                    "key": key,
                    "bill_number": num
                    if not key.startswith(("shomon", "hatsugi"))
                    else key.split("-")[0]
                    + num,
                    "title": title,
                    "result": result,
                    "note": note,
                    "votes": parse_votes(rest),
                    "kind": key.split("-")[0]
                    if "-" in key
                    else "gigi",
                }
            )
            seen_keys.add(key)
            continue

        bare = re.match(r"^(?:諮問第|議案第|発議第)(\d+)号\s*$", stripped)
        if bare:
            num = bare.group(1)
            prefix = stripped.split("第")[0]
            if prefix.startswith("諮問"):
                key = f"shomon-{num}"
            elif prefix.startswith("発議"):
                key = f"hatsugi-{num}"
            else:
                key = num
            if key in seen_keys:
                continue

            candidates: list[dict] = []
            for j in range(max(0, i - 3), min(len(lines), i + 4)):
                merged = merge_title(
                    lines[j - 1].strip() if j > 0 else "",
                    lines[j].strip(),
                )
                vote_row = extract_vote_row(merged)
                if vote_row:
                    candidates.append(vote_row)

            chosen = None
            for c in candidates:
                if c["is_genan"] and c["result"] in ("可決", "賛成", "同意"):
                    chosen = c
                    break
            if chosen is None:
                for c in candidates:
                    if c["result"] in ("可決", "賛成", "同意"):
                        chosen = c
                        break
            if chosen is None and candidates:
                chosen = candidates[-1]
            if chosen is None:
                continue

            note = chosen["note"]
            if chosen["is_genan"]:
                note = "原案可決"
            elif chosen["is_shusei"]:
                note = "修正可決" if chosen["result"] in ("可決", "賛成") else note

            rows.append(
                {
                    "key": key,
                    "bill_number": num,
                    "title": chosen["title"],
                    "result": chosen["result"],
                    "note": note,
                    "votes": chosen["votes"],
                    "kind": key.split("-")[0] if "-" in key else "gigi",
                }
            )
            seen_keys.add(key)
            continue

        if (
            stripped
            and not re.search(r"(?:議案第|諮問第|発議第)", stripped)
            and "○" not in stripped
            and len(stripped) < 80
            and not stripped.startswith("（")
            and not stripped.startswith("１")
            and "市長提出" not in stripped
            and "議員提出" not in stripped
        ):
            if rows and rows[-1]["title"] in ("て", "いて", ""):
                rows[-1]["title"] = merge_title(
                    pending_prefix or rows[-1]["title"], stripped
                )
                pending_prefix = ""
            else:
                pending_prefix = merge_title(pending_prefix, stripped)

    return rows


def bill_number_for_row(row: dict) -> str:
    key = row["key"]
    if key.startswith("shomon-"):
        return f"諮問{key.split('-')[1]}"
    if key.startswith("hatsugi-"):
        return f"発議{key.split('-')[1]}"
    return key


def bill_id_for_row(row: dict) -> str:
    bn = bill_number_for_row(row)
    safe = bn.replace("諮問", "shomon-").replace("発議", "hatsugi-")
    return f"shizuoka-{SESSION_SLUG}-bill-{safe}"


def guess_tags(title: str) -> list[str]:
    rules: list[tuple[list[str], str]] = [
        (["予算", "会計", "補正", "基金", "公債"], "shizuoka-tag-finance"),
        (["子ども", "子育て", "乳児", "こども園"], "shizuoka-tag-child"),
        (["教育", "学校", "生涯学習"], "shizuoka-tag-education"),
        (["福祉", "介護", "障害", "高齢", "健康保険", "医療"], "shizuoka-tag-welfare"),
        (["環境", "太陽光", "資源循環"], "shizuoka-tag-environment"),
        (["都市", "地区", "土地区画", "字の区域", "道路"], "shizuoka-tag-urban"),
        (["水道", "下水道", "工事", "インフラ", "契約"], "shizuoka-tag-infrastructure"),
        (["体育館", "アリーナ", "文化", "博物館", "音楽", "スポーツ", "指定管理者"], "shizuoka-tag-culture"),
        (["条例", "手続", "職員", "議会", "任命", "推薦", "選任"], "shizuoka-tag-governance"),
        (["消防", "防災", "水防", "火災"], "shizuoka-tag-safety"),
    ]
    tags: list[str] = []
    for keywords, tag_id in rules:
        if any(k in title for k in keywords):
            tags.append(tag_id)
    return tags or ["shizuoka-tag-governance"]


def make_stances(bill_id: str, votes: list[str]) -> list[dict]:
    stances: list[dict] = []
    for faction_id, vote in zip(FACTION_IDS, votes, strict=False):
        stances.append(
            {
                "id": f"{bill_id}-stance-{faction_id}",
                "bill_id": bill_id,
                "faction_id": faction_id,
                "type": vote,
                "comment": None,
                "created_at": NOW,
                "updated_at": NOW,
            }
        )
    return stances


def write_json(dir_path: Path, obj_id: str, data: dict) -> None:
    dir_path.mkdir(parents=True, exist_ok=True)
    path = dir_path / f"{obj_id}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def clear_data_dir() -> None:
    for sub in ("bills", "factions", "tags", "council-sessions"):
        d = DATA / sub
        if d.exists():
            for f in d.glob("*.json"):
                f.unlink()


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    download(RESULT_URL, TMP / "r802-result.pdf")
    for name in BILL_PDFS:
        download(f"{PDF_BASE}{name}", TMP / name)

    titles = parse_titles_from_bill_pdfs()
    layout = pdf_text(TMP / "r802-result.pdf", layout=True)
    rows = parse_results(layout)

    title_overrides = {
        "hatsugi-1": "静岡市議会委員会条例の一部改正について",
        "hatsugi-2": "静岡市議会会議規則の一部改正について",
    }
    cleaned_rows = []
    for row in rows:
        if "番号議案名" in row["title"]:
            row["title"] = title_overrides.get(row["key"], row["title"])
        cleaned_rows.append(row)
    rows = cleaned_rows

    pdf_config = BillPdfConfig(
        pdf_base=PDF_BASE,
        session_url="https://www.city.shizuoka.lg.jp/gikai/s900188.html",
        session_line="令和8年2月定例会（2026年2月9日〜3月19日）",
        bill_pdfs=tuple(BILL_PDFS),
        tmp_dir=TMP,
    )
    pdf_sections = load_pdf_sections(pdf_config)

    # 発議は結果 PDF にのみ存在する場合のフォールバック
    for extra_key, extra_title in {
        "hatsugi-1": "静岡市議会委員会条例の一部改正について",
        "hatsugi-2": "静岡市議会会議規則の一部改正について",
    }.items():
        if not any(r["key"] == extra_key for r in rows):
            rows.append(
                {
                    "key": extra_key,
                    "bill_number": extra_key,
                    "title": extra_title,
                    "result": "可決",
                    "note": "全会一致",
                    "votes": ["for"] * 8,
                    "kind": "hatsugi",
                }
            )

    clear_data_dir()

    council_session = {
        "id": SESSION_ID,
        "name": "令和8年2月定例会",
        "slug": "r8-feb-2026",
        "start_date": SESSION_START,
        "end_date": SESSION_END,
        "is_active": True,
        "council_url": "https://www.city.shizuoka.lg.jp/gikai/s900188.html",
        "created_at": NOW,
        "updated_at": NOW,
    }
    write_json(DATA / "council-sessions", SESSION_ID, council_session)

    for f in FACTIONS:
        write_json(
            DATA / "factions",
            f["id"],
            {
                **f,
                "logo_url": None,
                "is_active": True,
                "created_at": NOW,
                "updated_at": NOW,
            },
        )

    for tag_id, label, priority in TAGS:
        write_json(
            DATA / "tags",
            tag_id,
            {
                "id": tag_id,
                "label": label,
                "description": None,
                "featured_priority": priority,
                "created_at": NOW,
                "updated_at": NOW,
            },
        )

    bills_written = 0
    stances_count = 0
    for row in rows:
        key = row["key"]
        title = title_overrides.get(key) or titles.get(key, row["title"])
        title = re.sub(r"\s+", "", title)
        if len(title) < 4 or title in ("て", "いて", "案"):
            title = titles.get(key, row["title"])

        bill_id = bill_id_for_row(row)
        bill_number = bill_number_for_row(row)
        display_name = (
            f"諮問第{bill_number.replace('諮問', '')}号 {title}"
            if bill_number.startswith("諮問")
            else f"発議第{bill_number.replace('発議', '')}号 {title}"
            if bill_number.startswith("発議")
            else title
        )
        status, status_note = map_status(row["result"], row["note"])
        votes = row["votes"]
        if len(votes) < len(FACTION_IDS):
            votes = votes + ["for"] * (len(FACTION_IDS) - len(votes))

        bill = {
            "id": bill_id,
            "bill_number": bill_number,
            "name": display_name,
            "slug": None,
            "status": status,
            "status_note": status_note,
            "publish_status": "draft",
            "council_session_id": SESSION_ID,
            "is_featured": False,
            "published_at": f"{SESSION_START}T00:00:00.000Z",
            "submitted_date": f"{SESSION_START}T00:00:00.000Z",
            "thumbnail_url": None,
            "share_thumbnail_url": None,
            "pdf_url": f"{PDF_BASE}2gatsumaru2r.pdf",
            "tag_ids": guess_tags(title),
            "bill_contents": build_bill_contents(
                bill_id=bill_id,
                bill_number=bill_number,
                display_name=display_name,
                sections=pdf_sections,
                config=pdf_config,
                now=NOW,
            ),
            "faction_stances": make_stances(bill_id, votes),
            "created_at": NOW,
            "updated_at": NOW,
        }
        write_json(DATA / "bills", bill_id, bill)
        bills_written += 1
        stances_count += len(votes)

    summary = {
        "councilSessions": 1,
        "factions": len(FACTIONS),
        "tags": len(TAGS),
        "bills": bills_written,
        "stances": stances_count,
        "source": "https://www.city.shizuoka.lg.jp/gikai/s900188.html",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
