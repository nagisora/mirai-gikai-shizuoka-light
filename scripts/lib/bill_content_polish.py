"""bill_contents の AI 整形相当ロジック（PDF 再抽出 + 議案種別テンプレート）。"""
from __future__ import annotations

import re
from typing import Any

from lib.bill_pdf_content import (
    BillPdfConfig,
    bill_key_from_number,
    classify_bill,
    pdf_for_key_shizuoka_r8_feb,
    resolve_body,
    simplify_body,
    simplify_title,
    truncate_summary,
)

SESSION_LINE = "令和8年2月定例会（2026年2月9日〜3月19日）"

PDF_JUNK_RE = re.compile(
    r"令和8年2月\d+日提出\s*静岡市長\s*\n?\s*難\s*波\s*喬\s*司"
)
MAYOR_INLINE_RE = re.compile(
    r"令和8年2月\d+日提出\s*静岡市長.*?(?:難\s*波\s*喬\s*司|$)",
    re.DOTALL,
)
PII_BLOCK_RE = re.compile(r"＊＊＊+[^＊\n]*＊＊＊+|[^\n]{0,40}中\s+村\s+[^\n]{0,40}")
CONTAMINATION_RE = re.compile(
    r"(?:\n目\s*\n議案番号|\n議案第\s*\n号\s+令和|\n議案第\d+号\s+令和)"
)
ARTICLE_RE = re.compile(r"（[^）]{1,20}）\s*\n第(\d+)条")
MONEY_RE = re.compile(r"(\d{1,3}(?:[，,]\d{3})*)\s*千円")


def load_faction_names(factions_dir) -> dict[str, str]:
    import json
    from pathlib import Path

    names: dict[str, str] = {}
    for path in Path(factions_dir).glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        names[data["id"]] = data.get("display_name") or data["name"]
    return names


def trim_body_contamination(body: str, name: str) -> str:
    m = CONTAMINATION_RE.search(body)
    if m:
        body = body[: m.start()]
    for stop in ("第1表", "参考資料"):
        idx = body.find(stop)
        if idx > 80:
            body = body[:idx]
    body = PDF_JUNK_RE.sub("", body)
    body = MAYOR_INLINE_RE.sub("", body)
    body = PII_BLOCK_RE.sub("", body)
    return body.strip()


def appointment_body(name: str) -> str:
    if "教育長" in name:
        role = "静岡市教育委員会教育長"
        law = "地方教育行政法第4条第1項"
    elif "委員" in name:
        role = "静岡市教育委員会委員"
        law = "地方教育行政法第4条第2項"
    elif "監査委員" in name:
        role = "静岡市監査委員"
        law = "地方自治法第196条"
    elif "副監査委員" in name:
        role = "静岡市副監査委員"
        law = "地方自治法第196条"
    else:
        role = name.replace("について", "").replace("の任命", "").replace(
            "の推薦", ""
        )
        law = "関係法令"
    return (
        f"{law}に基づき、{role}として新たな候補者1名の"
        f"{'任命' if '任命' in name else '推薦'}について、市議会の"
        f"{'同意' if '任命' in name or '推薦' in name else '意見'}を求める。"
        "候補者の氏名・経歴等の個人情報は、議案集において非公開とされている。"
    )


def designated_manager_body(body: str, name: str) -> str:
    cleaned = MAYOR_INLINE_RE.sub("", body)
    cleaned = re.sub(r"区分\s*指定期間\s*変更概要", "", cleaned)
    cleaned = re.sub(r"変更前|変更後|変更概要", "\n- ", cleaned)
    cleaned = fix_wrapped_text(cleaned)
    cleaned = re.sub(r"\n-(?=\S)", "\n- ", cleaned)
    cleaned = cleaned.replace("\n-保", "\n保")
    cleaned = cleaned.replace("\n-\n", "\n")
    if len(cleaned) > 2500:
        cleaned = cleaned[:2500] + "\n\n（施設一覧の詳細は公式議案集を参照）"
    return cleaned or (
        f"{name.replace('について', '')}。"
        "指定管理者、対象施設、指定期間等を定める。"
    )


def fix_wrapped_text(text: str) -> str:
    text = re.sub(r"\n(?=[）)])", "", text)
    text = re.sub(r"(\n)([、。，])", r"\2", text)
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            if lines and lines[-1]:
                lines.append("")
            continue
        if line in {"説", "明", "案", "議", "静", "岡", "市", "歳", "款", "入", "項"}:
            continue
        if re.fullmatch(r"\d+", line):
            continue
        lines.append(line)
    merged: list[str] = []
    for line in lines:
        if (
            merged
            and merged[-1]
            and not merged[-1].endswith(("。", "）", "」", "、", "："))
            and not line.startswith(("第", "（", "附", "1 ", "2 ", "3 ", "-"))
            and len(merged[-1]) < 120
        ):
            merged[-1] += line
        else:
            merged.append(line)
    return "\n".join(merged).strip()


def format_yen_from_sen(man_sen: str) -> str:
    digits = man_sen.replace("，", "").replace(",", "")
    if not digits.isdigit():
        return man_sen
    val = int(digits) * 1000
    if val >= 100_000_000:
        oku = val / 100_000_000
        if oku == int(oku):
            return f"{int(oku)}億円"
        return f"{oku:.1f}億円"
    if val >= 10_000:
        man = val / 10_000
        if man == int(man):
            return f"{int(man):,}万円"
        return f"{man:,.0f}万円"
    return f"{val:,}円"


def extract_budget_facts(body: str, name: str) -> dict[str, str]:
    flat = body.replace("\n", "")
    facts: dict[str, str] = {}

    m_total = re.search(
        r"(?:収入支出|歳入歳出)予算の総額を(?:収入支出|歳入歳出)それぞれ([^と]+)と(?:する|定める)",
        flat,
    )
    m_simple = re.search(
        r"(?:収入支出|歳入歳出)予算の総額は、(?:収入支出|歳入歳出)それぞれ([^と]+)と定める",
        flat,
    )
    m_change = re.search(
        r"(?:収入支出|歳入歳出)予算の総額に(?:収入支出|歳入歳出)それぞれ([^を]+)を(?:増|減|増減)額",
        flat,
    )

    if m_total:
        total = m_total.group(1).strip()
        facts["total"] = format_yen_from_sen(re.sub(r"[^0-9，,]", "", total))
        facts["total_raw"] = total
    elif m_simple:
        total = m_simple.group(1).strip()
        facts["total"] = format_yen_from_sen(re.sub(r"[^0-9，,]", "", total))
        facts["total_raw"] = total

    if m_change:
        change = m_change.group(1).strip()
        facts["change"] = format_yen_from_sen(re.sub(r"[^0-9，,]", "", change))
        facts["change_raw"] = change

    facts["kind"] = "補正予算" if "補正予算" in name else "当初予算"
    return facts


def extract_effective_dates(body: str) -> list[str]:
    dates: list[str] = []
    for m in re.finditer(
        r"(?:この条例は|施行期日[^）]*）\s*\n?\s*[^。\n]*?)"
        r"(令和\d+年\d+月\d+日|公布の日)[^。\n]*",
        body,
    ):
        snippet = m.group(0).replace("\n", "")
        if snippet not in dates:
            dates.append(snippet[:120])
    for m in re.finditer(r"令和\d+年\d+月\d+日から施行", body):
        s = m.group(0)
        if s not in dates:
            dates.append(s)
    return dates[:3]


def extract_contract_facts(body: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    flat = body.replace("\n", " ")
    for label, pattern in (
        ("amount", r"契約金額\s*(\d+[，,]\d+|\d+)\s*円"),
        ("amount", r"解決金額\s*\n?\s*(\d+[，,]\d+|\d+)\s*円"),
        ("amount", r"変更後契約金額\s*\n?\s*(\d+[，,]\d+|\d+)\s*円"),
        ("place", r"工事場所\s*\n?\s*([^\n]+)"),
        ("method", r"契約方法\s*\n?\s*([^\n]+)"),
    ):
        m = re.search(pattern, body if "場所" in pattern else flat)
        if m and label not in facts:
            facts[label] = m.group(1).strip()
    name_m = re.search(r"(?:委託工事名|工\s*事\s*名)\s*\n?\s*([^\n]+)", body)
    if name_m:
        facts["work"] = name_m.group(1).strip()
    return facts


def format_deliberation(bill: dict[str, Any], factions: dict[str, str]) -> str:
    stances = bill.get("faction_stances") or []
    against = [
        factions.get(s["faction_id"], s["faction_id"])
        for s in stances
        if s.get("type") == "against"
    ]
    note = bill.get("status_note") or ""
    status = bill.get("status")

    if status == "approved":
        if note == "同意" or "任命" in bill.get("name", "") or "推薦" in bill.get(
            "name", ""
        ):
            result = "**同意**"
        elif not against:
            result = "**全会一致可決**"
        else:
            opp = "・".join(against)
            result = f"**可決**（賛成多数。**{opp}**：反対）"
    else:
        result = "審議"

    return f"{SESSION_LINE}で審議され、{result}しました。"


def build_normal_title(name: str) -> str:
    title = simplify_title(name)
    if title.startswith("の"):
        title = f"静岡市{title}"
    return title


def build_refs(pdf_url: str, session_url: str) -> str:
    return f"## 参照\n\n- {pdf_url}\n- {session_url}"


def polish_normal_content(
    name: str, body: str, kind: str, deliberation: str, pdf_url: str, session_url: str
) -> str:
    title_phrase = build_normal_title(name)
    parts = [f"## この議案は何？\n\n{title_phrase}に関する議案です。"]

    if kind == "budget":
        facts = extract_budget_facts(body, name)
        parts.append("## 何が決まる？\n")
        if facts.get("kind") == "補正予算":
            parts.append(f"**{name.replace('について', '')}**の見直しです。")
        else:
            parts.append(f"**{name.replace('について', '')}**を議会で決める議案です。")
        if facts.get("total"):
            line = f"歳入・歳出の総額は **{facts['total']}** です。"
            if facts.get("change"):
                line += f"（補正額 **{facts['change']}**）"
            parts.append(line)
        parts.append(
            "詳細な款項別の内訳は公式議案集の別表を参照してください。"
        )
    elif kind == "appointment":
        parts.append(
            "## なぜ議会の同意が必要？\n\n"
            "人事・推薦案件は、法律または条例により市議会の同意または意見が必要です。"
        )
        parts.append(f"## 内容\n\n{appointment_body(name)}")
    elif kind == "ordinance":
        intro = re.split(r"第1条", body, maxsplit=1)[0].strip()
        intro = simplify_body(intro)[:400]
        if intro:
            parts.append(f"## 内容\n\n{intro}")
        dates = extract_effective_dates(body)
        if dates:
            parts.append("## いつから？\n\n" + "\n".join(f"- {d}" for d in dates))
    elif kind in ("contract", "settlement"):
        facts = extract_contract_facts(body)
        parts.append("## 主な内容\n")
        if facts.get("work"):
            parts.append(f"\n- **内容**: {facts['work']}")
        if facts.get("amount"):
            amt = facts["amount"].replace("，", ",")
            parts.append(f"\n- **金額**: {amt}円")
        if facts.get("place"):
            parts.append(f"\n- **場所**: {facts['place']}")
        if facts.get("method"):
            parts.append(f"\n- **契約方法**: {facts['method']}")
    elif kind == "designated_manager":
        parts.append(
            "## 内容\n\n"
            "公共施設などの管理・運営を行う**指定管理者**を定める、"
            "または指定期間等を変更する議案です。"
        )
        mgr = designated_manager_body(body, name)
        if mgr:
            parts.append(mgr if mgr.startswith("-") else f"\n{mgr}")
    elif kind == "land":
        lead = simplify_body(body.split("。")[0] + "。")[:500]
        parts.append(f"## 内容\n\n{lead}")
    elif kind == "plan":
        parts.append(
            "## 内容\n\n"
            "市の上位計画（基本構想・基本計画）を定め、まちづくりの方向性を示す議案です。"
        )
    else:
        lead = simplify_body(body)[:1200]
        if lead:
            parts.append(f"## 内容\n\n{lead}")

    parts.append(f"## 審議の結果\n\n{deliberation}")
    parts.append(build_refs(pdf_url, session_url))
    return "\n\n".join(parts)


def polish_hard_content(
    name: str, body: str, kind: str, deliberation: str, pdf_url: str, session_url: str
) -> str:
    intros = {
        "appointment": "本議案は、人事・推薦に関する議案で、市議会の同意または意見を求めるものです。",
        "budget": "本議案は、予算または補正予算に関する議案で、地方自治法第96条第1項第2号に基づき市議会の議決を求めるものです。",
        "ordinance": "本議案は、静岡市条例の制定・改正または廃止に関するもので、市議会の議決を求めるものです。",
        "designated_manager": "本議案は、公共施設等の指定管理者を指定または変更するものです。",
        "contract": "本議案は、市が締結または変更する工事・委託契約に関するものです。",
        "settlement": "本議案は、訴訟等に関する和解について、市議会の同意を求めるものです。",
        "land": "本議案は、道路・土地区画整理等、土地利用に関するもので、市議会の議決または同意を求めるものです。",
        "plan": "本議案は、市の基本構想または基本計画に関するもので、市議会の議決を求めるものです。",
        "general": f"本議案は、{SESSION_LINE}に付議された議案です。",
    }
    parts = [f"## 概要\n\n{intros.get(kind, intros['general'])}"]

    if kind == "budget":
        facts = extract_budget_facts(body, name)
        parts.append("## 予算の要点\n")
        if facts.get("total_raw"):
            parts.append(f"\n- 歳入・歳出総額: **{facts.get('total', facts['total_raw'])}**")
        if facts.get("change_raw"):
            parts.append(f"\n- 補正額: **{facts.get('change', facts['change_raw'])}**")
        article = re.search(r"第1条[^\n]+(?:\n(?!第2条|「)[^\n]+)*", body)
        if article:
            art = fix_wrapped_text(article.group(0))
            art = art.split("「")[0].strip().rstrip("「").strip()
            if len(art) >= 20:
                parts.append(f"\n\n{art}")
    elif kind == "appointment":
        parts.append(f"## 議案の内容\n\n{appointment_body(name)}")
    elif kind == "designated_manager":
        parts.append(
            f"## 議案の内容\n\n{designated_manager_body(body, name)}"
        )
    else:
        cleaned = fix_wrapped_text(body)
        if len(cleaned) > 6000:
            cleaned = cleaned[:6000] + "\n\n（以下、条文・詳細は公式議案集を参照）"
        parts.append(f"## 議案の内容\n\n{cleaned}")

    parts.append(f"## 審議\n\n{deliberation}")
    parts.append(build_refs(pdf_url, session_url))
    return "\n\n".join(parts)


def build_polished_summary(
    name: str, body: str, kind: str, *, normal: bool
) -> str:
    if kind == "budget":
        facts = extract_budget_facts(body, name)
        if normal:
            base = f"{build_normal_title(name)}。"
            if facts.get("total"):
                return truncate_summary(
                    f"{base}歳入・歳出総額{facts['total']}。"
                    f"{'補正予算' if '補正' in name else '当初予算'}を議会で決める議案。"
                )
        else:
            if facts.get("total_raw"):
                return truncate_summary(
                    f"{name}。歳入・歳出総額{facts.get('total', facts['total_raw'])}。"
                )
    if normal:
        text = f"{build_normal_title(name)}に関する議案。"
        lead = simplify_body(re.split(r"[。\n]", body)[0].strip() or name)
        return truncate_summary(f"{text}{lead}。")
    lead = re.split(r"[。\n]", body)[0].strip() or name
    return truncate_summary(f"{name}。{lead}。")


def polish_bill_contents(
    bill: dict[str, Any],
    sections: dict[str, dict[str, str]],
    factions: dict[str, str],
    config: BillPdfConfig,
    now: str,
) -> None:
    key = bill_key_from_number(bill["bill_number"])
    raw_body = resolve_body(bill["name"], key, sections.get(key))
    body = trim_body_contamination(raw_body, bill["name"])
    kind = classify_bill(bill["name"], body)
    if kind == "general" and (
        "指定管理者" in body
        or ("指定の期間" in body and "施設" in body)
        or ("指定期間" in body and "変更" in bill["name"])
    ):
        kind = "designated_manager"
    if kind == "appointment":
        body = appointment_body(bill["name"])
    elif kind == "designated_manager":
        body = designated_manager_body(body, bill["name"])
    else:
        body = fix_wrapped_text(body)

    pdf_name = pdf_for_key_shizuoka_r8_feb(key)
    pdf_url = bill.get("pdf_url") or f"{config.pdf_base}{pdf_name}"
    deliberation = format_deliberation(bill, factions)

    normal_content = polish_normal_content(
        bill["name"], body, kind, deliberation, pdf_url, config.session_url
    )
    hard_content = polish_hard_content(
        bill["name"], body, kind, deliberation, pdf_url, config.session_url
    )

    for content in bill.get("bill_contents", []):
        if content.get("difficulty_level") == "normal":
            content["title"] = build_normal_title(bill["name"])
            content["summary"] = build_polished_summary(
                bill["name"], body, kind, normal=True
            )
            content["content"] = normal_content
            content["updated_at"] = now
        elif content.get("difficulty_level") == "hard":
            content["title"] = bill["name"]
            content["summary"] = build_polished_summary(
                bill["name"], body, kind, normal=False
            )
            content["content"] = hard_content
            content["updated_at"] = now

    bill["updated_at"] = now
