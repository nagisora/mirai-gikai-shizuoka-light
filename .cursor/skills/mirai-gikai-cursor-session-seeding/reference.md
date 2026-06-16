# 定例会一括登録 — 参考資料

## Admin 機能との対応

| Admin | 本スキル（一括） |
|-------|------------------|
| AI 情報収集 | 議案一覧・賛否・ステータス |
| AIコンテンツ補完 | bill_contents（normal / hard） |
| 議案編集 → 保存 | `data/bills/*.json` 直接書き込み |

Cursor では **PDF を1回読んで両方生成** するのが効率的。

## 静岡市・令和8年2月定例会の PDF 構成

| PDF | 主な議案番号 |
|-----|-------------|
| `2gatsumaru1.pdf` | 諮問1、議案1〜9 |
| `2gatsumaru2r.pdf` | 議案10〜45 |
| `2gatsumaru5r.pdf` | 議案46〜89 |
| `2gatsumaru12.pdf` | 議案90〜130 |
| `2gatsumaru13.pdf` | 議案131〜145 |
| 議決結果 PDF | 全議案の賛否・発議 |

議決結果: `https://www.city.shizuoka.lg.jp/documents/6558/202602gatu_gigetukekka_02.pdf`

## Bill JSON（一括登録後）

```json
{
  "id": "shizuoka-r8-feb-2026-bill-1",
  "bill_number": "1",
  "name": "静岡市教育委員会教育長の任命について",
  "status": "approved",
  "status_note": "同意",
  "publish_status": "draft",
  "council_session_id": "shizuoka-r8-feb-2026",
  "pdf_url": "https://www.city.shizuoka.lg.jp/documents/58011/2gatsumaru2r.pdf",
  "tag_ids": ["shizuoka-tag-education"],
  "bill_contents": [
    {
      "id": "shizuoka-r8-feb-2026-bill-1-content-normal",
      "difficulty_level": "normal",
      "title": "静岡市の教育長を決める件",
      "summary": "...",
      "content": "## この議案は何？\n\n..."
    },
    {
      "id": "shizuoka-r8-feb-2026-bill-1-content-hard",
      "difficulty_level": "hard",
      "title": "静岡市教育委員会教育長の任命について",
      "summary": "...",
      "content": "## 概要\n\n..."
    }
  ],
  "faction_stances": [ "..."]
}
```

**初回から `summary` / `content` を埋める。** 空のまま登録して後から enrich する二段構えは非推奨。

## スクリプト構成

```
scripts/
├── seed-shizuoka-r8-feb-data.py    # 定例会フル seed（コンテンツ込み）
├── enrich-all-r8-feb-bills.py      # 既存 bills の bill_contents だけ更新
└── lib/
    └── bill_pdf_content.py         # PDF パース + normal/hard 生成
```

### BillPdfConfig

別会期・Fork 先では以下を書き換え:

```python
BillPdfConfig(
    pdf_base="https://.../documents/{pageId}/",
    session_url="https://.../gikai/s900188.html",
    session_line="令和8年2月定例会（2026年2月9日〜3月19日）",
    bill_pdfs=("file1.pdf", "file2.pdf", ...),
    tmp_dir=Path("/tmp/..."),
)
```

## 部分更新スキル

| やりたいこと | スキル |
|-------------|--------|
| 賛否・議案追加のみ | [data-collection](../mirai-gikai-cursor-data-collection/SKILL.md) |
| 本文だけ直す | [bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md) |

## トラブルシューティング

| 症状 | 対処 |
|------|------|
| bill_contents が空 | seed スクリプトが古い。`bill_pdf_content.build_bill_contents` 経由か確認 |
| 同じ PDF を2回読んでいる | 本スキル（一括）を使う。enrich 単独実行は既存データの再生成時のみ |
| 発議の説明が薄い | 議案集 PDF に説明なし。`HATSUGI_BODY_OVERRIDES` を追加 |
| 予算議案の本文が長すぎ | `resolve_body` が概要段落のみ抽出（4000字超の budget） |
