---
name: mirai-gikai-cursor-session-seeding
description: Seeds a full council session for mirai-gikai-lightfork in one pass—council session, factions, tags, bills with faction stances and bill_contents from official PDFs, then AI-polishes all bill_contents (normal/hard) before publish. Use when registering a new定例会, fork initial data setup, or when the user wants both bill metadata and bill content together. Prefer over separate data-collection and bill-content-enrichment skills for initial session registration.
---

# mirai-gikai Cursor 定例会一括登録

**1回の調査・1回の PDF 読み取り**で、定例会データ（議案メタデータ + 会派賛否 + 議案コンテンツ）を `data/` に登録する。

Admin 相当: **AI 情報収集** + **AIコンテンツ補完** をまとめて代替。

## いつ使うか

| シナリオ | 使うスキル |
|----------|-----------|
| **新規定例会を丸ごと登録**（推奨） | **本スキル** |
| 賛否・ステータスだけ更新 | [data-collection](../mirai-gikai-cursor-data-collection/SKILL.md) |
| 既存議案の本文だけ差し替え | [bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md) |

## 一括登録の流れ

```
1. 事前確認（site.config / 会期 / 会派）
2. 公式 PDF 取得（議案集 + 議決結果）
3. 1パスで抽出
   ├─ 議案番号・名称・ステータス
   ├─ 会派賛否
   └─ 各議案の説明文 → bill_contents（normal / hard）※スクリプト下書き
4. ユーザーにサマリー提示 → OK 後に JSON 書き込み
5. **全議案**の bill_contents を AI で整形（normal / hard を書き分け）※公開前必須
6. pnpm typecheck / test
7. 公開設定（publish_status: published）
8. 注目議案の選定（is_featured: true、通常4件）
```

**空の `bill_contents` で登録しない。** 流れは **スクリプト下書き → 全件 AI 整形 → 公開**。

### ステップ5：全議案 bill_contents の AI 整形

`scripts/lib/bill_pdf_content.py` の自動生成は **PDF 抽出の下書き**。全議案に共通して次の問題が残る:

- 改行崩れ・首長名のスペース挿入（`難 波 喬 司` 等）
- タイトル・要約の欠落（`についてて`、`のの`）
- normal / hard がほぼ同文（hard に条文、normal に平易説明がない）

**公開する全議案**について、Cursor エージェントが PDF・Web を再調査し `data/bills/*.json` の `bill_contents` を直接修正する。注目議案だけ整えて残りを PDF そのまま公開してはならない。

| 版 | 方針 |
|----|------|
| **normal（ふつう）** | 平易タイトル / `## この議案は何？` から説明 / 表・箇条書き可 / 専門用語を避ける |
| **hard（詳しい）** | 議案名そのまま / `## 概要` + 条文・制度・金額・日付 / 賛否・根拠法令 / `## 参照` |

情報源の優先度: **議案 PDF** → **議決結果 PDF** → **市公式ページ・報道**（日付は `council-sessions` を正とする）。

**進め方（件数が多い会期）:**

```
1. フォールバック文言（「自動抽出ができなかった」）を含む議案を優先
2. 10〜20件ずつバッチ処理（ユーザーに進捗報告）
3. バッチごとに spot check（normal/hard 切替・要約の完結）
4. 全件完了後に publish_status: published
5. 最後に注目議案4件を is_featured: true に設定
```

**注意**: `enrich-all-r8-feb-bills.py` は下書きの再生成用。AI 整形後に再実行しない（整形済みを上書きする恐れ）。整形は [bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md) の生成ルールに従い JSON を直接編集する。

## 開始前チェック

```
- [ ] web/src/config/site.config.ts と admin/src/config/site.config.ts
- [ ] 会期（名称・slug・start_date・end_date・council_url）をユーザーと合意
- [ ] data/factions/ に会派が揃っている（賛否マッチ用）
- [ ] 議案 id は会期 slug 含む（例: shizuoka-r8-feb-2026-bill-46）
- [ ] pdftotext が使える環境（スクリプト実行時）
```

## 調査ルール

[data-collection の調査ルール](../mirai-gikai-cursor-data-collection/SKILL.md) に加え:

1. **議案集 PDF** から説明文を同時取得（コンテンツの一次情報）
2. **議決結果 PDF** から賛否・ステータスを取得
3. URL は推測しない。`councilBillsDetailUrl` 起点の実在リンクのみ
4. 会期日程は `council-sessions` JSON を正とする

## bill_contents 生成ルール

[bill-content-enrichment の生成ルール](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md) と同じ:

- **hard**: 議案名そのまま / 要約 ≤500 / Markdown + `## 参照`
- **normal**: 平易タイトル / 要約 ≤500 / やさしい Markdown
- title ≤200 / content ≤50000

スクリプト生成物は上記を満たしていても **読みやすさ・正確さが不足しがち** なので、**公開前に全議案**をステップ5で AI 整形する。

## 登録順序

```
1. council-sessions
2. factions（未登録なら）
3. tags（5〜10件）
4. bills（メタデータ + faction_stances + bill_contents を同時）
```

## スクリプト優先（静岡・令和8年2月定例会）

手作業より **スクリプト一括生成** を優先:

```bash
# 会期・会派・タグ・議案（コンテンツ込み）を一括生成
python3 scripts/seed-shizuoka-r8-feb-data.py

# 既存 JSON の bill_contents だけ再生成する場合
python3 scripts/enrich-all-r8-feb-bills.py
```

共通ロジック: `scripts/lib/bill_pdf_content.py`

Fork 先・別会期では seed スクリプトをコピーし、`BillPdfConfig` と定数（`SESSION_ID`, PDF 一覧）を書き換える。

## エージェント作業フロー

### A. スクリプトが使える場合（推奨）

1. seed スクリプトの定数を会期に合わせて調整
2. `python3 scripts/seed-*.py` 実行
3. 生成サマリー（議案数・PDF セクション数）をユーザーに報告
4. **全議案**の `bill_contents` をバッチ単位で AI 整形（ステップ5）
5. 問題なければ `pnpm typecheck`
6. 全議案を `publish_status: "published"` に（整形完了後）
7. 注目議案（4件程度）をユーザーと選定 → `is_featured: true`

### B. スクリプトが未整備の場合

1. PDF + Web で調査
2. 議案ごとに **メタデータと bill_contents を同時** にドラフト（可能なら最初から AI 整形品質で）
3. 一覧サマリーをユーザーに提示
4. OK 後に JSON 書き込み
5. スクリプト下書きの場合は **全議案**を AI 整形してから公開

## ユーザーへの報告テンプレート

```markdown
## 定例会登録サマリー
- 会期: {name}（{start}〜{end}）
- 議案: N 件
- 賛否: N 件取得
- bill_contents: N 件（normal/hard 下書き）→ AI 整形 N / N 件完了

## 情報源
- 議案集 PDF: ...
- 議決結果 PDF: ...

## 未解決
- （PDF 未取得・会派名不一致・未整形の議案番号など）

## 注目議案
- 第{N}号 {名称}（is_featured: true）

## 次のアクション
- [ ] Web で議案詳細を数件 spot check（ふつう / 詳しい の切替）
- [ ] トップの注目議案4件を目視確認
```

## 関連ファイル

| 用途 | パス |
|------|------|
| 静岡 seed（一括） | `scripts/seed-shizuoka-r8-feb-data.py` |
| コンテンツ再生成 | `scripts/enrich-all-r8-feb-bills.py` |
| PDF→コンテンツ | `scripts/lib/bill_pdf_content.py` |
| 型定義 | `packages/data/src/types.ts` |
| Fork 手順 | `docs/20260422_1000_Fork手順.md` |

詳細は [reference.md](reference.md)。部分更新は従来スキルを参照。
