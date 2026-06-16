---
name: mirai-gikai-cursor-session-seeding
description: Seeds a full council session for mirai-gikai-lightfork in one pass—council session, factions, tags, bills with faction stances and bill_contents (normal/hard) from official PDFs. Use when registering a new定例会, fork initial data setup, or when the user wants both bill metadata and bill content together. Prefer over separate data-collection and bill-content-enrichment skills for initial session registration.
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
   └─ 各議案の説明文 → bill_contents（normal / hard）
4. ユーザーにサマリー提示 → OK 後に JSON 書き込み
5. pnpm typecheck / test
```

**空の `bill_contents` で登録しない。** 初回から要約・本文を埋める。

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
4. 問題なければ `pnpm typecheck`

### B. スクリプトが未整備の場合

1. PDF + Web で調査
2. 議案ごとに **メタデータと bill_contents を同時** にドラフト
3. 一覧サマリーをユーザーに提示（148件の本文は個別提示しない）
4. OK 後に JSON 書き込み

## ユーザーへの報告テンプレート

```markdown
## 定例会登録サマリー
- 会期: {name}（{start}〜{end}）
- 議案: N 件
- 賛否: N 件取得
- bill_contents: N 件（normal/hard 両方）

## 情報源
- 議案集 PDF: ...
- 議決結果 PDF: ...

## 未解決
- （PDF 未取得・会派名不一致など）

## 次のアクション
- [ ] Admin / Web で数件目視確認
- [ ] publish_status を published に変更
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
