# JSON スキーマ参考（mirai-gikai-lightfork）

> **初回の定例会一括登録**（メタデータ + bill_contents）は [session-seeding](../mirai-gikai-cursor-session-seeding/SKILL.md) を参照。本資料は JSON スキーマの参考。

## CouncilSession

```json
{
  "id": "shizuoka-r8-jun-2026",
  "name": "令和8年6月定例会",
  "slug": "r8-jun-2026",
  "start_date": "2026-06-01",
  "end_date": "2026-06-30",
  "is_active": true,
  "council_url": "https://www.city.shizuoka.lg.jp/gikai/...",
  "created_at": "2026-06-07T00:00:00.000Z",
  "updated_at": "2026-06-07T00:00:00.000Z"
}
```

## Faction

```json
{
  "id": "shizuoka-faction-jimin",
  "name": "自由民主党静岡市議会議員団",
  "display_name": "自由民主党",
  "alternative_names": ["自民", "自由民主党静岡市議会議員団"],
  "logo_url": null,
  "sort_order": 1,
  "is_active": true,
  "created_at": "2026-06-07T00:00:00.000Z",
  "updated_at": "2026-06-07T00:00:00.000Z"
}
```

`name` は内部識別用。Web 表示は `display_name`。公式 PDF の表記は `alternative_names` に列挙。

## Tag

```json
{
  "id": "shizuoka-tag-child",
  "label": "子育て",
  "description": null,
  "featured_priority": 1,
  "created_at": "2026-06-07T00:00:00.000Z",
  "updated_at": "2026-06-07T00:00:00.000Z"
}
```

## Bill（AI 収集直後相当）

```json
{
  "id": "shizuoka-r8-feb-2026-bill-12",
  "bill_number": "12",
  "name": "静岡市例規集の一部を改正する条例の提案について",
  "slug": null,
  "status": "approved",
  "status_note": "原案可決",
  "publish_status": "draft",
  "council_session_id": "shizuoka-r8-jun-2026",
  "is_featured": false,
  "published_at": "2026-06-01T00:00:00.000Z",
  "submitted_date": null,
  "thumbnail_url": null,
  "share_thumbnail_url": null,
  "pdf_url": null,
  "tag_ids": [],
  "bill_contents": [
    {
      "id": "...",
      "bill_id": "shizuoka-r8-feb-2026-bill-12",
      "title": "静岡市例規集の一部を改正する条例の提案について",
      "summary": "",
      "content": "",
      "difficulty_level": "normal",
      "created_at": "2026-06-07T00:00:00.000Z",
      "updated_at": "2026-06-07T00:00:00.000Z"
    },
    {
      "id": "...",
      "bill_id": "shizuoka-r8-feb-2026-bill-12",
      "title": "静岡市例規集の一部を改正する条例の提案について",
      "summary": "",
      "content": "",
      "difficulty_level": "hard",
      "created_at": "2026-06-07T00:00:00.000Z",
      "updated_at": "2026-06-07T00:00:00.000Z"
    }
  ],
  "faction_stances": [
    {
      "id": "...",
      "bill_id": "shizuoka-r8-feb-2026-bill-12",
      "faction_id": "shizuoka-faction-jimin",
      "type": "for",
      "comment": null,
      "created_at": "2026-06-07T00:00:00.000Z",
      "updated_at": "2026-06-07T00:00:00.000Z"
    }
  ],
  "created_at": "2026-06-07T00:00:00.000Z",
  "updated_at": "2026-06-07T00:00:00.000Z"
}
```

## AI 収集 JSON 形式（調査メモ用）

Admin AI が出力する中間形式。Cursor が調査結果を整理するときのテンプレート:

```json
{
  "bills": [
    {
      "billNumber": "12",
      "title": "議案名",
      "summary": "",
      "status": "approved",
      "statusNote": "原案可決",
      "submitter": null,
      "sourceUrls": []
    }
  ],
  "factionStances": [
    {
      "billTitle": "議案名",
      "factionName": "自由民主党",
      "stanceType": "for",
      "comment": null,
      "sourceUrls": []
    }
  ],
  "sources": []
}
```

これを `data/bills/*.json` に変換する際は `factionName` → `faction_id`（事前登録した factions を参照）。

## 静岡市 会派一覧（site.config より）

`admin/src/config/site.config.ts` の `councilFactionExamples`:

- 自由民主党静岡市議会議員団
- 志政会
- 公明党静岡市議会
- 日本共産党静岡市議会議員団
- 静岡市議会立憲民主党
- 創生静岡

## 調査起点 URL

- 議案一覧: `https://www.city.shizuoka.lg.jp/gikai/p008297.html`
- 市議会トップ: `https://www.city.shizuoka.lg.jp/gikai/`
