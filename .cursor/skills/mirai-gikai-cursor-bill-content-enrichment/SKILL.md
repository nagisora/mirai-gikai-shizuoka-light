---
name: mirai-gikai-cursor-bill-content-enrichment
description: Fills or updates bill_contents (normal/hard summary and Markdown) in existing mirai-gikai-lightfork bill JSON from official PDFs. Use when re-enriching content only, fixing bill bodies, or updating empty bill_contents on already-registered bills. For new session registration with metadata and content together, use mirai-gikai-cursor-session-seeding instead.
---

# mirai-gikai Cursor 議案コンテンツ補完（部分更新）

Admin の **AIコンテンツ補完**相当。既存議案の `bill_contents` だけを更新する。

> **新規定例会の初回登録**は [mirai-gikai-cursor-session-seeding](../mirai-gikai-cursor-session-seeding/SKILL.md) を使う（メタデータ + コンテンツを一括）。seed 後の **全議案 AI 整形**も session-seeding のステップ5で行う。本スキルは公開後の個別修正や、特定議案だけ content を差し替えるときに使う。

## スキル使い分け

| スキル | 対象 |
|--------|------|
| [session-seeding](../mirai-gikai-cursor-session-seeding/SKILL.md) | **初回一括**（メタデータ + コンテンツ） |
| [data-collection](../mirai-gikai-cursor-data-collection/SKILL.md) | メタデータのみ |
| **本スキル** | bill_contents のみ |

```bash
python3 scripts/enrich-all-r8-feb-bills.py
```

ロジック: `scripts/lib/bill_pdf_content.py`（seed と共有）

## Admin「AIコンテンツ補完」の動作

1. 議案編集 → **コンテンツ** → `/bills/{id}/contents/edit`
2. 「AIコンテンツ補完」クリック → `enrichBillContents` が Gemini CLI を起動
3. 議案の `pdf_url` と会期日程をプロンプトに注入
4. 返却 JSON をフォームに反映（**保存は別操作**）
5. 人間が確認して「保存」→ `data/bills/{id}.json` の `bill_contents` を更新

Cursor でも **生成 → ユーザー確認 → JSON 書き込み** の順を守る。

## 開始前チェック

```
- [ ] web/src/config/site.config.ts と admin/src/config/site.config.ts を読む
- [ ] 対象議案の JSON を data/bills/ から特定（id は会期 slug 含む）
- [ ] bill_contents に normal / hard の2件があることを確認
- [ ] pdf_url があれば一次情報源として優先（なければ Web 検索中心）
- [ ] 会期 JSON（council-sessions/）から開会日・閉会日を取得
```

## 調査手順（enrich-bill-contents.ts と同じ優先度）

1. **`pdf_url` がある場合** — WebFetch で PDF を取得。テキスト不可なら PDF 内容を別手段で読む
2. **Web 検索** — `{councilName} {議案名}` で公式サイト・市公式・報道を調査
3. **会期日程** — 本文で定例会日に言及する場合は `council-sessions` の日付を正とする（検索結果より優先）
4. **新情報なし** — 既存と同内容のみなら更新しない（ユーザーに報告）

URL は推測しない。`siteConfig.councilBillsDetailUrl` から辿れる実在 URL のみ。

## 生成ルール

### 難しい（hard）

| フィールド | ルール |
|-----------|--------|
| `title` | **変更しない**（議案名のまま。Admin も enrich 後に hard.title は更新しない） |
| `content` | 専門用語可。Markdown。末尾に `## 参照` セクションで URL をリスト |
| `summary` | content の要約。**500文字以内** |

### ふつう（normal）

| フィールド | ルール |
|-----------|--------|
| `title` | hard タイトルに専門用語があれば日常語に言い換え。なければそのまま |
| `content` | hard を平易な言葉に置き換えた Markdown |
| `summary` | normal content の要約。**500文字以内** |

制約（`bill-contents.ts` スキーマ）: title ≤200 / summary ≤500 / content ≤50000 文字

## JSON への書き込み

`bill_contents` は Bill JSON 内の配列。`@mirai-gikai/data` 経由でも直接編集でも可。

```json
{
  "bill_contents": [
    {
      "id": "{billId}-content-normal",
      "bill_id": "{billId}",
      "title": "...",
      "summary": "...",
      "content": "...",
      "difficulty_level": "normal",
      "updated_at": "ISO8601"
    },
    {
      "id": "{billId}-content-hard",
      "bill_id": "{billId}",
      "title": "（議案名・変更なし）",
      "summary": "...",
      "content": "...",
      "difficulty_level": "hard",
      "updated_at": "ISO8601"
    }
  ]
}
```

- `id` / `bill_id` / `difficulty_level` / `created_at` は維持
- 更新時は `updated_at` のみ現在時刻に
- `faction_stances` 等の他フィールドは触らない

## 作業フロー

### 単一議案

1. `data/bills/{billId}.json` を読む
2. PDF + Web で調査
3. hard → normal の順にドラフト作成
4. **ユーザーに要約・本文のドラフトを提示**
5. OK 後に JSON 更新
6. `pnpm typecheck`（任意）

### 複数議案（バッチ）

1. 対象を会期・番号範囲・空コンテンツのみ等でユーザーと合意
2. 5〜10件ずつ処理（品質確認のため小分け）
3. 各バッチ完了ごとにサマリー報告
4. 全件完了後 `pnpm typecheck`

## ユーザーへの報告テンプレート

```markdown
## コンテンツ補完サマリー
- 対象: {billId} / {議案名}
- 情報源: PDF / 公式サイト / 報道（使用したもの）
- normal: 要約 N 文字 / 本文 N 文字
- hard: 要約 N 文字 / 本文 N 文字

## 要確認
- （日付の不確実性、PDF 未取得など）

## 次のアクション
- [ ] 残り議案の補完
- [ ] publish_status を published に変更
```

## 関連ファイル

| 用途 | パス |
|------|------|
| 補完プロンプト（Admin） | `admin/src/features/bills-edit/actions/enrich-bill-contents.ts` |
| 編集 UI | `admin/src/features/bills-edit/client/components/bill-contents-edit-form.tsx` |
| 保存処理 | `admin/src/features/bills-edit/server/actions/update-bill-contents.ts` |
| バリデーション | `admin/src/features/bills-edit/shared/types/bill-contents.ts` |
| データ収集（前工程） | `.cursor/skills/mirai-gikai-cursor-data-collection/SKILL.md` |

プロンプト全文・出力 JSON 例は [reference.md](reference.md) を参照。
