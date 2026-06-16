---
name: mirai-gikai-cursor-data-collection
description: Researches municipal council official sites and seeds mirai-gikai-lightfork JSON data (council sessions, factions, tags, bills, faction stances) without Admin AI collection. Use when setting up fork initial data, replacing Gemini/AI CLI collection, registering council/bill data, or when the user asks Cursor to do step 2 of the Fork procedure. Does NOT fill bill_contents — use mirai-gikai-cursor-bill-content-enrichment for that.
---

# mirai-gikai Cursor データ収集・登録

Admin の **AI 情報収集**（`admin/src/features/ai-collection/`）と同等の調査・登録を、Cursor エージェントが Gemini CLI なしで行う。

**本スキルの範囲**: 議案一覧・名称・ステータス・会派賛否などメタデータの登録。**議案本文（要約・Markdown）は対象外**。空の `bill_contents` が正常。本文は [mirai-gikai-cursor-bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md)（Admin の「AIコンテンツ補完」相当）で後から埋める。

## AI 情報収集がやっていること（対応関係）

| AI 情報収集 | Cursor での代替 |
|-------------|-----------------|
| 期間指定で公式サイトから議案一覧を調査 | WebFetch / WebSearch で同様に調査 |
| 議決結果 PDF から会派賛否を収集 | PDF リンクを取得し、表から賛否を読み取る |
| `admin/collections/{runId}.json` にドラフト保存 | 調査結果をメモ → 直接 `data/` に JSON 書き込み |
| 人間レビュー後 `applyDrafts` | 書き込み前にユーザーへ一覧提示し確認 |
| 会派マスタ前提で stance をマッチ | **事前に** `data/factions/` を登録 |

AI 情報収集が **触らない** ものは Cursor 側で必ず先に登録する:

1. **会期** (`data/council-sessions/`)
2. **会派** (`data/factions/`) — 賛否マッチに必須
3. **タグ** (`data/tags/`) — 任意だが推奨
4. **議案** (`data/bills/`) — AI 収集の本体

## 開始前チェック

```
- [ ] web/src/config/site.config.ts と admin/src/config/site.config.ts を読む
- [ ] councilName / councilBillsDetailUrl / councilFactionExamples を把握
- [ ] data/ が空か既存データを確認（glob data/**/*.json）
- [ ] 調査期間（定例会の start_date〜end_date）をユーザーと合意
```

## 調査ルール（build-prompt.ts と同じ）

`admin/src/features/ai-collection/server/utils/build-prompt.ts` の手順を守る:

1. **最初に** `siteConfig.councilBillsDetailUrl` を WebFetch する
2. **URL を推測・生成しない** — 起点ページから辿れるリンク、または WebSearch で見つかった実在 URL のみ
3. 404 は再試行せず、起点に戻って別リンクを辿る
4. 収集対象:
   - 議案: 番号・名称・審議ステータス（詳細ページ・概要は不要）
   - 会派見解: 議決結果 PDF を優先。列名空白の会派列は議席最多会派として扱う
   - 無所属は収集しない
5. 初回 seed では `summary` / `pdf_url` / stance の `comment` は空でよい（後から enrich または手動）

### status / statusNote マッピング

| status | 意味 |
|--------|------|
| `submitted` | 提出・上程 |
| `in_committee` | 委員会審査中 |
| `plenary_session` | 本会議審議中 |
| `approved` | 可決・承認・同意・採択 |
| `rejected` | 否決・不採択 |

`approved` の statusNote: `null`（可決）/ `原案可決` / `修正可決` / `承認` / `同意` / `採択` / `趣旨採択`

`rejected` の statusNote: `null`（否決）/ `不採択`

附帯決議・意見書は本体議案と別レコードにする。

### stanceType（AI 収集形式 → DB）

AI 出力: `for` | `against` | `neutral` | `absent`

DB (`FactionStance.type`): `for` | `against` | `neutral` 等。`absent` は **登録しない**。

## 登録順序

```
1. council-sessions  → is_active=true を1件
2. factions          → councilFactionExamples の会派をすべて
3. tags              → 5〜10件程度
4. bills             → 調査した議案 + faction_stances
5. council_session_id / tag_ids を後から紐付け（任意）
```

## 会派マッチング（重要）

`admin/src/features/ai-collection/server/utils/faction-matching.ts` と同じ:

- `display_name` または `alternative_names` への **完全一致のみ**
- 公式 PDF の表記を `alternative_names` に登録しておく（例: `自民` → `自由民主党静岡市議会議員団`）

## ファイル書き込み

- パス: `data/{bills,factions,tags,council-sessions}/{id}.json`
- **ファイル名と JSON の `id` は一致**
- **議案 id は会期 slug を含める**（例: `shizuoka-r8-feb-2026-bill-46`）。`bill_number` は会期内の公式番号（`"46"`）のまま
- スキーマ: `packages/data/src/types.ts`
- コードから書く場合は `@mirai-gikai/data` の `save*` を使う
- エージェントが直接 JSON を書く場合も上記スキーマ厳守

新規議案の初期値（`apply-drafts.ts` 相当）:

- `publish_status`: `"draft"`（公開前）
- `council_session_id`: 会期 ID または `null`
- `tag_ids`: `[]` または割り当て
- `bill_contents`: `normal` + `hard` を各1件（title=議案名, summary/content=空）
- `published_at`: 調査期間の startDate（ISO 8601）

## 作業フロー

1. **調査** — 公式サイトから議案一覧・議決 PDF を取得
2. **ドラフト提示** — ユーザーに表形式で一覧提示（議案数・会派・賛否）
3. **確認** — ユーザー OK 後に JSON 書き込み
4. **検証** — `pnpm typecheck` / `pnpm test`
5. **表示確認** — `pnpm dev` → Web 3002 / Admin 3003

## ユーザーへの報告テンプレート

```markdown
## 調査結果サマリー
- 期間: YYYY-MM-DD 〜 YYYY-MM-DD
- 会期: N 件
- 会派: N 件
- 議案: N 件（新規 N / 更新 N）
- 賛否取得: N 件 / 未取得 N 件

## 未解決・要確認
- （会派名不一致、PDF 未取得など）

## 次のアクション
- [ ] 議案コンテンツ補完 → [mirai-gikai-cursor-bill-content-enrichment](../mirai-gikai-cursor-bill-content-enrichment/SKILL.md)（Admin「AIコンテンツ補完」相当）
- [ ] publish_status を published に変更
```

## 関連ファイル

| 用途 | パス |
|------|------|
| 収集プロンプト | `admin/src/features/ai-collection/server/utils/build-prompt.ts` |
| ドラフト適用 | `admin/src/features/ai-collection/server/actions/apply-drafts.ts` |
| 型定義 | `packages/data/src/types.ts` |
| サイト設定 | `admin/src/config/site.config.ts` |
| Fork 手順 | `docs/20260422_1000_Fork手順.md` |

詳細 JSON 例は [reference.md](reference.md) を参照。
