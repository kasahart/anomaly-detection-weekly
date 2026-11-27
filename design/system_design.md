# Anomaly Detection Weekly / 異常検知週報 — 設計メモ

## 目的

音・振動、画像、映像、時系列、グラフ・ログ・表データなど、データの種類を問わず
異常検知の研究を毎週サーベイし、日英 2 言語で GitHub Pages に公開する。
[Audio AI Weekly](https://kasahart.github.io/audio-ai-weekly/) の姉妹サイトで、
取得・解析・公開のパイプラインはそのまま引き継いでいる。

想定読者:

- 異常検知の研究者・エンジニア（自分の分野以外のドメインの動向も追いたい人）
- 外観検査・異音検知・設備監視・セキュリティ監視などの実務者

## 音響AI週報からの主な変更点

| 項目 | Audio AI Weekly | Anomaly Detection Weekly |
| --- | --- | --- |
| arXiv カテゴリ | cs.SD, eess.AS | cs.CV, cs.LG, stat.ML, eess.SP, eess.IV, eess.AS, cs.SD, cs.AI, cs.CR, cs.RO, eess.SY |
| arXiv クエリ | カテゴリ + 期間 | カテゴリ + 期間 + `query_terms`（ti/abs のフレーズ検索）でサーバ側で絞り込む |
| UI 分類 | 研究テーマ（基盤モデル / 音源分離 / 異音検知） | データドメイン（音・振動 / 映像 / 画像・外観検査 / 時系列・センサ / グラフ・ログ・表 / 横断・基盤手法） |
| 分類方法 | キーワード一致（最初に一致したもの） | AI がドメイン id を選ぶ。無効なときはキーワード（単語の先頭一致）にフォールバック |
| 論文ごとの追加項目 | — | 学習設定 `setting` / `settingEn`（教師なし・ゼロショット・フューショット等） |
| トレンド・特集 | 音響 AI 全般 | ドメインをまたいで転用できる考え方を優先して取り上げる |

カテゴリを広げると 1 週間の新着は数千件になるため、`query_terms` で arXiv 側で
候補を数百件に絞ってから、ローカルの `include` / `exclude` で最終的に選ぶ。
2026-11-20 を基準にした試行では、約 250 件の候補から 43 件が残った。

## パイプライン

```
金曜 12:00 UTC (GitHub Actions: update.yml)
  fetch_window.py   公開済みの index から取得期間を決める（取りこぼし時は最大 28 日まで追いつく）
  fetch_papers.py   arXiv API → キーワードで絞り込み → キーワードでドメインを仮に割り当てる
  analyze_papers.py AI（Gemini）で日英の要約・ドメイン・学習設定・関連論文の候補を作る
                    関連論文は arXiv API で実在を確認できたものだけを残す
  build_data.py     トレンド 3 行・被引用数などのメタデータ → data/weekly/YYYY-MMDD.json
  deploy.yml        web/ を vite でビルドし、gh-pages ブランチに公開する
第 2・第 4 火曜 (features.yml)
  generate_feature.py / render_features.py  長文の特集（解説 / 論点整理）
```

## 設定ファイル

- `config/keywords.yaml` — カテゴリ、`query_terms`、`include` / `exclude`、ドメイン定義（`ui_categories`）
- `config/settings.yaml` — 取得件数、AI プロバイダ、リトライ、特集の生成パラメータ
- `config/prompts/*.txt` — 解析・トレンド・特集のプロンプト

ドメインを追加するときは `ui_categories` に 1 件足すだけでよい。解析プロンプトの
選択肢（`{{domains}}`）は、この定義から自動で作られる。

## 週次 JSON に含まれる論文のフィールド（抜粋）

```json
{
  "id": "2611.01234",
  "category": "image",
  "task": "外観検査", "taskEn": "Visual inspection",
  "setting": "ゼロショット", "settingEn": "Zero-shot",
  "proposedMethod": "AggCLIP",
  "datasets": ["MVTec AD", "VisA"],
  "what": "…", "whatEn": "…",
  "novel": "…", "method": "…", "validation": "…", "discussion": "…",
  "abstractJa": "…",
  "nextReads": [{"label": "…", "url": "https://arxiv.org/abs/…"}]
}
```

## 今後の候補

- 同じ手法を別のドメインで使っている論文どうしをつなぐ表示（例: 画像の PatchCore と異音検知への応用）
- データセット・ベンチマーク別の索引（MVTec AD / VisA / MIMII / DCASE / SMD / UCF-Crime など）
- 学習設定（教師なし / ゼロショットなど）での絞り込み
