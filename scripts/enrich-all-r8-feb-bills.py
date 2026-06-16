#!/usr/bin/env python3
"""令和8年2月定例会の全議案 bill_contents を公式 PDF 説明文から補完する。"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BILLS_DIR = ROOT / "data" / "bills"
TMP = Path("/tmp/shizuoka-pdf-enrich")
PDF_BASE = "https://www.city.shizuoka.lg.jp/documents/58011/"
SESSION_URL = "https://www.city.shizuoka.lg.jp/gikai/s900188.html"
BILL_PDFS = [
    "2gatsumaru1.pdf",
    "2gatsumaru2r.pdf",
    "2gatsumaru5r.pdf",
    "2gatsumaru12.pdf",
    "2gatsumaru13.pdf",
]
TRANS = str.maketrans("０１２３４５６７８９", "0123456789")
NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
    "+00:00", "Z"
)
SESSION_LINE = "令和8年2月定例会（2026年2月9日〜3月19日）"


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)


def pdf_text(path: Path) -> str:
    raw = subprocess.check_output(
        ["pdftotext", str(path), "-"], stderr=subprocess.DEVNULL
    )
    return raw.decode("utf-8", errors="replace").translate(TRANS)


def bill_key_from_number(bill_number: str) -> str:
    if bill_number.isdigit():
        return bill_number
    if bill_number.startswith("諮問"):
        return f"shomon-{bill_number.replace('諮問', '')}"
    if bill_number.startswith("発議"):
        return f"hatsugi-{bill_number.replace('発議', '')}"
    return bill_number


def parse_sections(text: str) -> dict[str, dict[str, str]]:
    pattern = re.compile(
        r"(?:(諮問第|議案第|発議第)(\d+)号)\s*\n\s*\n?\s*([^\n]+)\s*\n\s*\n"
        r"(.*?)(?=(?:諮問第|議案第|発議第)\d+号\s*\n|$)",
        re.DOTALL,
    )
    sections: dict[str, dict[str, str]] = {}

    for m in pattern.finditer(text):
        kind, num, title_line, body_raw = (
            m.group(1),
            m.group(2),
            m.group(3).strip(),
            m.group(4),
        )
        if kind == "諮問第":
            key = f"shomon-{num}"
        elif kind == "発議第":
            key = f"hatsugi-{num}"
        else:
            key = num

        lines: list[str] = []
        for raw_line in body_raw.splitlines():
            line = raw_line.strip()
            if not line or re.fullmatch(r"\d+", line):
                continue
            if line in ("説", "明", "案", "議", "静", "岡", "市"):
                continue
            lines.append(line)

        body = "\n".join(lines).strip()
        title = re.sub(r"\s+", "", title_line)

        if len(body) < 10:
            continue

        if key not in sections or len(body) > len(sections[key]["body"]):
            sections[key] = {"title": title, "body": body}

    return sections


def parse_sections_loose(text: str) -> dict[str, dict[str, str]]:
    """标题が改行分割される議案向けの緩いパーサー。"""
    header_re = re.compile(r"(諮問第|議案第|発議第)(\d+)号")
    matches = list(header_re.finditer(text))
    sections: dict[str, dict[str, str]] = {}

    for i, m in enumerate(matches):
        kind, num = m.group(1), m.group(2)
        if kind == "諮問第":
            key = f"shomon-{num}"
        elif kind == "発議第":
            key = f"hatsugi-{num}"
        else:
            key = num

        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = text[start:end]

        lines: list[str] = []
        for raw_line in chunk.splitlines():
            line = raw_line.strip()
            if not line or re.fullmatch(r"\d+", line):
                continue
            if line in ("説", "明", "案", "議", "静", "岡", "市"):
                continue
            lines.append(line)

        if len(lines) < 2:
            continue

        title = re.sub(r"\s+", "", lines[0])
        body = "\n".join(lines[1:]).strip()

        if len(body) < 10:
            continue

        if key not in sections or len(body) > len(sections[key]["body"]):
            sections[key] = {"title": title, "body": body}

    return sections


def load_pdf_sections() -> dict[str, dict[str, str]]:
    TMP.mkdir(parents=True, exist_ok=True)
    for name in BILL_PDFS:
        download(f"{PDF_BASE}{name}", TMP / name)

    merged: dict[str, dict[str, str]] = {}
    for name in BILL_PDFS:
        text = pdf_text(TMP / name)
        for parser in (parse_sections, parse_sections_loose):
            for key, data in parser(text).items():
                if key not in merged or len(data["body"]) > len(merged[key]["body"]):
                    merged[key] = data
    return merged


def truncate_summary(text: str, limit: int = 500) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def simplify_title(name: str) -> str:
    base = name.replace("について", "").strip()
    rules: list[tuple[str, str]] = [
        (r"条例の一部改正$", "のルールを変える件"),
        (r"条例の制定$", "のルールを新しく作る件"),
        (r"条例の廃止$", "のルールをやめる件"),
        (r"補正予算（第(\d+)号）$", r"の予算見直し（第\1号）"),
        (r"一般会計予算$", "のメイン予算"),
        (r"会計予算$", "の予算"),
        (r"会計補正予算（第(\d+)号）$", r"の予算見直し（第\1号）"),
        (r"指定管理者の指定$", "の運営委託先を決める件"),
        (r"指定管理者の指定の変更$", "の運営委託期間などを変える件"),
        (r"の任命$", "の人事"),
        (r"の推薦$", "の推薦"),
        (r"契約の締結$", "の契約"),
        (r"契約の変更$", "の契約変更"),
    ]
    simplified = base
    if simplified.startswith("静岡市"):
        simplified = simplified[len("静岡市") :]
    for pattern, repl in rules:
        new = re.sub(pattern, repl, simplified)
        if new != simplified:
            simplified = new
            break
    simplified = simplified.strip() or name
    if len(simplified) > 200:
        simplified = simplified[:197] + "…"
    return simplified


def simplify_body(text: str) -> str:
    repl = [
        ("地方自治法第96条第1項第2号", "地方自治法（予算の決定に関する規定）"),
        ("地方自治法第96条第1項第1号", "地方自治法（条例の制定・改廃に関する規定）"),
        ("議決を求める", "議会の決裁を求める"),
        ("同意を得たい", "議会の同意を求める"),
        ("指定管理者", "施設などの運営を委ねる事業者"),
        ("歳出", "支出"),
        ("歳入", "収入"),
        ("一般会計", "市のメインの会計"),
        ("補正予算", "予算の見直し（補正予算）"),
        ("債務負担行為", "将来の支出の枠組み"),
        ("繰越明許費", "年度をまたいで使うお金"),
    ]
    out = text
    for a, b in repl:
        out = out.replace(a, b)
    return out


def classify_bill(name: str, body: str) -> str:
    if "任命" in name or "推薦" in name:
        return "appointment"
    if "予算" in name or "補正予算" in name:
        return "budget"
    if "条例" in name:
        return "ordinance"
    if "指定管理者" in name:
        return "designated_manager"
    if "契約" in name:
        return "contract"
    if "和解" in name:
        return "settlement"
    if "道路" in name or "字の区域" in name or "土地" in name:
        return "land"
    if "基本構想" in name or "基本計画" in name:
        return "plan"
    return "general"


def build_hard_content(name: str, body: str, pdf_name: str) -> str:
    kind = classify_bill(name, body)
    intro = {
        "appointment": "本議案は、人事・推薦に関する議案で、市議会の同意または意見を求めるものである。",
        "budget": "本議案は、予算または補正予算に関する議案で、市議会の議決を求めるものである。",
        "ordinance": "本議案は、静岡市の条例を制定・改正または廃止するもので、市議会の議決を求めるものである。",
        "designated_manager": "本議案は、公共施設等の指定管理者を指定または変更するものである。",
        "contract": "本議案は、市が締結または変更する契約に関するもので、市議会の同意または報告が必要な事項である。",
        "settlement": "本議案は、訴訟等に関する和解について、市議会の同意を求めるものである。",
        "land": "本議案は、道路・土地区画整理等、土地利用に関するもので、市議会の議決または同意を求めるものである。",
        "plan": "本議案は、市の基本構想または基本計画に関するもので、市議会の議決を求めるものである。",
        "general": "本議案は、令和8年2月定例会に付議された議案である。",
    }[kind]

    parts = [
        "## 概要\n",
        intro,
        f"\n\n## 議案説明（公式議案集より）\n\n{body}",
        f"\n\n## 審議\n\n{SESSION_LINE}で審議された。",
        f"\n\n## 参照\n\n- {PDF_BASE}{pdf_name}\n- {SESSION_URL}",
    ]
    content = "".join(parts)
    if len(content) > 50000:
        content = content[:49900] + "\n\n（以下省略）"
    return content


def build_normal_content(name: str, body: str, pdf_name: str) -> str:
    simple_body = simplify_body(body)
    if len(simple_body) > 3000:
        simple_body = simple_body[:3000] + "\n\n（以下、詳細は公式議案集を参照）"

    return (
        f"## この議案は何？\n\n"
        f"{simplify_title(name)}に関する議案です。\n\n"
        f"## 内容\n\n{simple_body}\n\n"
        f"## いつ審議？\n\n{SESSION_LINE}で審議されました。\n\n"
        f"## 参照\n\n- {PDF_BASE}{pdf_name}\n- {SESSION_URL}"
    )


def build_summary(name: str, body: str, *, normal: bool) -> str:
    first = re.split(r"[。\n]", body)[0].strip()
    if not first:
        first = name
    if normal:
        text = f"{simplify_title(name)}に関する議案。{simplify_body(first)}。"
    else:
        text = f"{name}。{first}。"
    return truncate_summary(text)


def pdf_for_key(key: str) -> str:
    if key.isdigit():
        n = int(key)
        if n <= 9:
            return "2gatsumaru1.pdf"
        if n <= 45:
            return "2gatsumaru2r.pdf"
        if n <= 89:
            return "2gatsumaru5r.pdf"
        if n <= 130:
            return "2gatsumaru12.pdf"
        return "2gatsumaru13.pdf"
    return "2gatsumaru1.pdf"


def is_empty(bill: dict) -> bool:
    return all(
        c.get("summary", "") == "" and c.get("content", "") == ""
        for c in bill.get("bill_contents", [])
    )


def needs_reenrich(bill: dict) -> bool:
    if is_empty(bill):
        return True
    for c in bill.get("bill_contents", []):
        if "自動抽出ができなかった" in c.get("content", ""):
            return True
    return False


def enrich_bill(bill: dict, section: dict[str, str] | None) -> bool:
    name = bill["name"]
    key = bill_key_from_number(bill["bill_number"])
    pdf_name = pdf_for_key(key)

    if section:
        body = section["body"]
        if classify_bill(name, body) == "budget" and len(body) > 4000:
            # 予算本体の表形式テキストは概要段落のみ使う
            intro_lines: list[str] = []
            for line in body.splitlines():
                if re.search(r"(総\s*則|第1条|予定量|収益的)", line):
                    break
                if len(line.strip()) > 20:
                    intro_lines.append(line.strip())
                if len("\n".join(intro_lines)) > 800:
                    break
            if intro_lines:
                body = "\n".join(intro_lines)
    else:
        overrides = {
            "hatsugi-1": (
                "静岡市議会委員会条例の一部改正について。"
                "委員会の構成・運営に関する規定を改正する発議である。"
            ),
            "hatsugi-2": (
                "静岡市議会会議規則の一部改正について。"
                "議会の会議運営に関する規則を改正する発議である。"
            ),
        }
        body = overrides.get(
            key,
            f"{name}に関する議案である。"
            "公式議案集から詳細説明の自動抽出ができなかったため、"
            "議案名および定例会資料に基づく概要のみを記載する。",
        )

    hard_content = build_hard_content(name, body, pdf_name)
    normal_content = build_normal_content(name, body, pdf_name)

    for content in bill["bill_contents"]:
        level = content["difficulty_level"]
        if level == "hard":
            content["title"] = name
            content["summary"] = build_summary(name, body, normal=False)
            content["content"] = hard_content
        elif level == "normal":
            content["title"] = simplify_title(name)
            content["summary"] = build_summary(name, body, normal=True)
            content["content"] = normal_content
        content["updated_at"] = NOW

    bill["updated_at"] = NOW
    return section is not None


def main() -> None:
    sections = load_pdf_sections()
    updated = skipped = no_pdf = 0

    paths = sorted(BILLS_DIR.glob("shizuoka-r8-feb-2026-bill-*.json"))
    for path in paths:
        bill = json.loads(path.read_text(encoding="utf-8"))
        if bill.get("council_session_id") != "shizuoka-r8-feb-2026":
            continue
        if not needs_reenrich(bill):
            skipped += 1
            continue

        key = bill_key_from_number(bill["bill_number"])
        section = sections.get(key)
        if enrich_bill(bill, section):
            updated += 1
        else:
            no_pdf += 1
            enrich_bill(bill, None)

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
                "skipped_already_filled": skipped,
                "total_bills": len(paths),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
