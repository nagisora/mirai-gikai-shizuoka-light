/**
 * サイト設定ファイル（Admin）
 * Fork して別の地方議会向けに使用する場合はこのファイルを変更してください。
 */
export const siteConfig = {
  siteName: "みらい議会＠静岡市",
  cityName: "静岡市",
  councilName: "静岡市議会",
  councilBaseUrl: "https://www.city.shizuoka.lg.jp/",
  councilBillsDetailUrl: "https://www.city.shizuoka.lg.jp/gikai/p008297.html",
  councilFactionExamples:
    "自由民主党静岡市議会議員団、志政会、公明党静岡市議会、日本共産党静岡市議会議員団、静岡市議会立憲民主党、創生静岡、チェンジングしずおかプロジェクト、緑の党グリーンズジャパン",
  /**
   * 表示切り替えフラグ
   * Fork 先で各トグルを切り替えて利用してください。
   */
  features: {
    /**
     * 名古屋市公式サイトからの取り込み機能（議案・定例会）
     * 名古屋市版以外では false にしてください。
     */
    showOfficialImport: false as boolean,
  },
} as const;
