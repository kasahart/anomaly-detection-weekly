# Paper Analyst Specification (Schema, Grounding & Terminology)

This specification matches the production output of `anomaly-detection-weekly` (`scripts/analyze_papers.py` + `scripts/build_data.py`). All remaining weeks MUST follow these rules strictly.

## Critical Rules
1. **NEVER make network requests or access arXiv/web APIs during paper analysis.** Only read local input files (`backfill-work/chunks/<week>/chunk_XX.json`) and write local output JSON files (`backfill-work/analyzed/<week>/chunk_XX.json`, `trend.json`).
2. **NEVER write Python scripts to fabricate, copy, template, or stub out summaries or translations.** Read every paper's title and abstract and write every Japanese and English field genuinely with full accuracy.
3. **Grounding & Honesty:**
   - Use ONLY the supplied title, abstract, and metadata. Do not imply you read the paper body, tables, figures, appendices, or supplementary material.
   - Do not invent numbers, comparison conditions, datasets, or performance differences absent from the abstract.
   - Frame novelty as what the authors claim in the abstract, not as an independently confirmed fact.
   - Describe validation only to the extent explicitly reported in the abstract.
   - Mark cautions inferred from the abstract as inferences, and state when the abstract does not provide enough information (e.g., `"アブストラクトには具体的な制約事項の記載はない。"` / `"The abstract does not explicitly state limitations."`).
   - Avoid categorical claims such as `"proved"` or `"is superior"`.
   - Never generate or infer author affiliations.

## Domain IDs (choose EXACTLY ONE per paper)
- `acoustic`: Sound & Vibration — Anomalous sound detection, vibration and bearing fault diagnosis, acoustic events, machine condition monitoring
- `video`: Video — Surveillance video anomalies, abnormal actions, spatio-temporal events
- `image`: Image & Visual Inspection — Industrial visual inspection, defect detection, medical imaging, point clouds and 3D
- `timeseries`: Time Series & Sensors — Multivariate time series, IoT and plant sensors, telemetry, power systems
- `structured`: Graph, Logs & Tabular — Graph anomalies, system logs, network intrusion, fraud, tabular data
- `general`: Cross-domain & Foundations — OOD and novelty detection, theory, metrics, domain-agnostic foundation models (use only when targeting several data types equally or data-type agnostic)

## Learning-Setting IDs (choose AT MOST ONE or `null`)
Based ONLY on what the abstract states about training data/labels (prefer most specific, e.g., `zero_shot`/`few_shot` over `unsupervised`; return `null` if not stated):
- `unsupervised`: Trained on normal data only, or on unlabeled data, with no anomaly labels
- `semi_supervised`: Mostly normal or unlabeled data plus a small number of labeled anomalies
- `weakly_supervised`: Coarse labels only, e.g. video-level or image-level anomaly labels
- `supervised`: Trained with labeled normal and anomalous (or fault-class) examples
- `self_supervised`: Pretext tasks or synthetic anomalies are the main training signal
- `few_shot`: Only a few normal (or labeled) samples of the target category are available
- `zero_shot`: No training samples of the target category, e.g. vision-language prompting
- `training_free`: Uses frozen pretrained features or rules without any training or fine-tuning

## Strict Japanese Terminology Rules
- Anomaly Detection → `異常検知`
- Anomalous Sound Detection → `異音検知`
- Anomaly Localization / Segmentation → `異常箇所の局在化` / `異常領域セグメンテーション`
- Anomaly Score → `異常スコア`
- Out-of-Distribution (OOD) Detection → `分布外検知（OOD検知）`
- Novelty Detection → `新規性検知`
- Outlier Detection → `外れ値検出`
- Fault Diagnosis → `故障診断`
- Condition Monitoring → `状態監視`
- Predictive Maintenance → `予知保全`
- Visual Inspection → `外観検査`
- Defect Detection → `欠陥検出`
- Domain Shift / Domain Generalization → `ドメインシフト` / `ドメイン汎化`
- Zero-shot / Few-shot → `ゼロショット` / `フューショット`
- Foundation Model → `基盤モデル`
- Vision-Language Model → `視覚言語モデル`
- Normal data only (unsupervised) → `正常データのみで学習（教師なし）`
- Translate `"Speech"` as human speech only (`音声`/`発話`); translate `"Sound"`, `"Acoustic"`, `"Audio"` as general sound/acoustics (`音`/`音響`).
- Keep dataset and benchmark names (`MVTec AD`, `VisA`, `MIMII`, `ToyADMOS`, `DCASE`, `UCF-Crime`, `SMD`, `SWaT`, etc.) in their original spelling.

## Exact Output JSON Schema

### Per Chunk (`backfill-work/analyzed/<week>/chunk_XX.json`)
A JSON object keyed by the EXACT paper ID string (e.g. `"2506.01234v1"`):
```json
{
  "<paper_id>": {
    "titleJa": "Natural Japanese title translation",
    "domain": "one of acoustic|video|image|timeseries|structured|general",
    "setting": "one of unsupervised|semi_supervised|weakly_supervised|supervised|self_supervised|few_shot|zero_shot|training_free or null",
    "task": "1-2 word Japanese task classification (e.g. 異常検知, 故障診断, 分布外検知)",
    "taskEn": "English task classification (e.g. Anomaly Detection, Fault Diagnosis)",
    "proposedMethod": "Named method or abbreviation from paper, or null",
    "datasets": ["Up to 5 dataset names explicitly mentioned in abstract"],
    "what": "1-2 sentence Japanese overview",
    "whatEn": "Equivalent English overview",
    "novel": "1-2 sentence Japanese summary of novelty claimed by authors",
    "novelEn": "Equivalent English summary framed as author-claimed novelty",
    "method": "1-2 sentence Japanese technical summary",
    "methodEn": "Equivalent English technical summary",
    "validation": "1-2 sentence Japanese validation summary",
    "validationEn": "Equivalent English validation summary",
    "discussion": "1-2 sentence Japanese limitations/cautions summary",
    "discussionEn": "Equivalent English limitations/cautions summary",
    "abstractJa": "COMPLETE, faithful, natural Japanese translation of the ENTIRE abstract (never omit or condense sentences)",
    "nextReads": [
      {"label": "Original English Paper Title (YYYY)", "id": "arXiv ID if known or null"}
    ]
  }
}
```
- Include 3 or 4 `nextReads` candidates per paper (use `null` for unknown arXiv IDs; never guess fake IDs).
- Keep Japanese and English fields equivalent in meaning.

### Weekly Trend (`backfill-work/analyzed/<week>/trend.json`)
Based on the week's paper titles and summaries (up to 20 representative papers across domains):
```json
{
  "ja": ["line 1", "line 2", "line 3"],
  "en": ["line 1", "line 2", "line 3"]
}
```
- Exactly 3 concise Japanese lines and 3 equivalent English lines.
- Mention specific paper or method names, and point out cross-domain transfers when supported.
- Do NOT prefix lines with numbers or bullet symbols.

### Validation
Run after every week and fix any reported errors:
```bash
python3 backfill-work/scripts/validate_week.py <week>
```
