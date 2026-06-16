# 議案コンテンツ補完 — 参考資料

## Admin プロンプト構造

`enrich-bill-contents.ts` の `buildPrompt` と同等。Cursor では CLI 出力ファイルの代わりに、エージェントが直接 JSON を組み立てる。

### 入力に含める情報

| 項目 | 取得元 |
|------|--------|
| 議案名 | `bill.name` |
| PDF URL | `bill.pdf_url`（あれば最優先） |
| 定例会名・開会日・閉会日 | `council-sessions/{council_session_id}.json` |
| 検索起点 | `siteConfig.councilBillsDetailUrl` |

### 調査ステップ（Admin と同順）

```
0. pdf_url があれば PDF を読む（提案理由・金額・当事者等）
1. 「{councilName} {billName}」で Web 検索
   - 議会公式（councilBillsDetailUrl 起点）
   - 市公式
   - 関連報道
2. 新情報が既存と同内容のみ → 更新しない
3. 新情報あり → hard / normal を生成
```

## AI CLI 出力形式（Admin が期待する JSON）

Cursor が中間成果物として使える形式:

```json
{
  "foundNewInfo": true,
  "hard": {
    "content": "詳細内容（Markdown・末尾に ## 参照）",
    "summary": "要約（500文字以内）"
  },
  "normal": {
    "title": "ふつうバージョンのタイトル",
    "content": "平易な内容（Markdown）",
    "summary": "要約（500文字以内）"
  }
}
```

新情報なし:

```json
{
  "foundNewInfo": false
}
```

## bill_contents 書き込み例

議案 `shizuoka-r8-feb-2026-bill-1` を補完した場合:

```json
"bill_contents": [
  {
    "id": "shizuoka-r8-feb-2026-bill-1-content-normal",
    "bill_id": "shizuoka-r8-feb-2026-bill-1",
    "title": "静岡市の教育長を決める件",
    "summary": "静岡市教育委員会の教育長を、議会の同意を得て任命する議案です。…",
    "content": "## この議案は何？\n\n…",
    "difficulty_level": "normal",
    "created_at": "2026-06-16T12:00:09Z",
    "updated_at": "2026-06-07T12:00:00.000Z"
  },
  {
    "id": "shizuoka-r8-feb-2026-bill-1-content-hard",
    "bill_id": "shizuoka-r8-feb-2026-bill-1",
    "title": "静岡市教育委員会教育長の任命について",
    "summary": "教育委員会法に基づき…",
    "content": "## 背景\n\n…\n\n## 参照\n\n- https://…",
    "difficulty_level": "hard",
    "created_at": "2026-06-16T12:00:09Z",
    "updated_at": "2026-06-07T12:00:00.000Z"
  }
]
```

## hard.content の Markdown 例

```markdown
## 背景

（提案理由・経緯）

## 内容

（条文・予算・対象者など）

## 審議のポイント

（争点があれば）

## 参照

- https://www.city.example.lg.jp/...
- https://www.example.com/news/...
```

## 空コンテンツの検出

バッチ処理時、次の条件で対象を絞れる:

```
summary === "" && content === ""
```

両難易度とも空なら未補完。片方のみ埋まっている議案はユーザーに確認してから上書き。

## Admin UI との対応

| Admin 操作 | Cursor 代替 |
|-----------|-------------|
| コンテンツ編集画面を開く | `data/bills/{id}.json` を Read |
| AIコンテンツ補完 | 本スキルの調査・生成 |
| フォーム確認 | ユーザーへドラフト提示 |
| 保存 | JSON の `bill_contents` 更新 + `updated_at` |

## トラブルシューティング

| 症状 | 対処 |
|------|------|
| PDF が読めない | 議案一覧 PDF の該当ページを特定。公式 HTML があればそちらを優先 |
| 議案名だけで検索ヒットしない | `bill_number` + 定例会名 + キーワードで再検索 |
| 予算議案が長大 | セクション分け。数値・科目は PDF 原文を優先 |
| 同じ pdf_url を全議案が共有 |  seed データでは一覧 PDF を指している場合あり。議案別 PDF があれば `pdf_url` を個別更新してから補完 |
