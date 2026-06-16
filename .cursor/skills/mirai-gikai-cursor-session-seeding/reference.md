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

## bill_contents AI 整形（全議案・公開前必須）

スクリプト（`bill_pdf_content.py`）は pdftotext の生テキストをテンプレートに流し込むだけ。**公開する全議案**について Cursor エージェントが PDF・Web を再調査し JSON を直接修正する。

### いつやるか

| タイミング | 内容 |
|------------|------|
| seed 直後・**公開前** | 会期の全議案（例: 148件）を AI 整形 |
| 公開後 | 個別修正は [bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md) |

| 対象 | 必須度 |
|------|--------|
| 会期の **全議案** | **必須**（`publish_status: published` の前） |
| `is_featured: true` の注目議案 | 上記に含む。トップ表示用の **選定**は整形完了後 |

### バッチ進行の目安

```
優先: summary/content に「自動抽出ができなかった」を含む議案
単位: 10〜20件 / バッチ（議案番号順でも可）
各バッチ: PDF 該当ページ確認 → normal/hard 書き分け → updated_at 更新
完了条件: 全件でチェックリストを満たす
その後: publish → is_featured 設定
```

### 整形チェックリスト

```
- [ ] PDF 由来の改行・ページ番号・首長名スペースを除去
- [ ] summary が途中で切れていない（500字以内で完結）
- [ ] normal.title が平易（「〜のルールを変える件」等）
- [ ] normal.content が「この議案は何？」から始まる
- [ ] hard.content に条文番号・制度名・金額・日付・賛否がある
- [ ] normal と hard で本文がほぼ同一になっていない
- [ ] ## 参照 に pdf_url と会期 URL がある
```

### normal / hard の書き分け例（静岡・令和8年2月定例会）

| 議案 | normal（ふつう） | hard（詳しい） |
|------|-----------------|----------------|
| 第65号 基本構想 | 10年間のまちの方針、第5次計画を平易に | 自治基本条例第15条、計画期間2026〜2035年度 |
| 第86号 子育て条例 | 国法改正に合わせた見直しを市民目線で | 条例番号、改正条文、施行日（令和8年4月1日等） |
| 第142号 駿府城 | 委託期間1年延長の理由を表で | 指定管理者制度、令和年月日、施設名 |
| 第30号 議員報酬 | 3％引き上げ額を表で | 特別職報酬等審議会答申、地方自治法、賛否 |

### 編集方法

`data/bills/{bill-id}.json` の `bill_contents` 配列を直接更新。`updated_at` も更新する。

```json
"bill_contents": [
  {
    "difficulty_level": "normal",
    "title": "平易タイトル",
    "summary": "500字以内の要約",
    "content": "## この議案は何？\n\n..."
  },
  {
    "difficulty_level": "hard",
    "title": "議案名そのまま",
    "summary": "500字以内の要約",
    "content": "## 概要\n\n...\n\n## 参照\n\n- ..."
  }
]
```

Web 表示には `publish_status: "published"` が必要（詳細ページ）。注目議案は `is_featured: true` も設定。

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
| 自動生成のまま誤字・改行崩れ | 全議案を AI 整形（本スキル ステップ5）。`enrich` 再実行は下書き再生成用で整形の代替にならない |
| normal / hard が同文 | AI 整形で書き分け。normal=平易、hard=条文・制度・賛否 |
