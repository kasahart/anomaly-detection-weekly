# Anomaly Detection Weekly / 異常検知週報

A weekly, domain-agnostic survey of anomaly detection research on arXiv —
sound and vibration, images and visual inspection, video, time series and
sensors, graphs, logs and tabular data, and cross-domain OOD / novelty detection.
Every Friday the pipeline collects new papers, summarizes them in Japanese and
English, tags each with a data domain and learning setting, and publishes the
result on GitHub Pages. It is a sister site of
[Audio AI Weekly](https://kasahart.github.io/audio-ai-weekly/) and shares its pipeline.

Published site: https://kasahart.github.io/anomaly-detection-weekly/

Official acknowledgement required by the [arXiv brand guidelines](https://info.arxiv.org/brand/brand-guidelines.html):

> Thank you to arXiv for use of its open access interoperability. This service was not reviewed or approved by, nor does it necessarily express or reflect the policies or opinions of, arXiv.

Weekly summaries are **AI-generated from titles and abstracts · not human-reviewed**
and may contain mistranslations, inaccurate summaries, or overgeneralizations.
Consult the original paper for research decisions. Long-form features are
**AI-generated from titles and abstracts · machine-checked for source and
translation consistency · not human-reviewed**; those automated checks are not
human fact-checking.

## Coverage

### arXiv retrieval

Anomaly detection is spread across many arXiv categories, so the fetcher
searches `cs.CV`, `cs.LG`, `stat.ML`, `eess.SP`, `eess.IV`, `eess.AS`, `cs.SD`,
`cs.AI`, `cs.CR`, `cs.RO` and `eess.SY`, and narrows the query on the arXiv
server with the `query_terms` in `config/keywords.yaml` (title/abstract search
for "anomaly detection", "out of distribution", "fault diagnosis", "defect", …).
The local `include` list is then applied to every title and abstract.

### Domains (UI filter)

| id | 日本語 | English | Examples |
| --- | --- | --- | --- |
| `acoustic` | 音・振動 | Sound & Vibration | Anomalous sound detection (DCASE, MIMII, ToyADMOS), bearing / vibration fault diagnosis |
| `video` | 映像 | Video | Surveillance video anomalies, abnormal actions |
| `image` | 画像・外観検査 | Image & Visual Inspection | Industrial inspection (MVTec AD, VisA), defects, medical images, 3D |
| `timeseries` | 時系列・センサ | Time Series & Sensors | Multivariate time series, IoT / plant sensors, telemetry, power systems |
| `structured` | グラフ・ログ・表データ | Graph, Logs & Tabular | Graph anomalies, system logs, intrusion and fraud detection |
| `general` | 横断・基盤手法 | Cross-domain & Foundations | OOD / novelty detection, theory, metrics, domain-agnostic foundation models |

The AI analysis assigns each paper one domain id (`domain` in the model output)
based on the data the method is evaluated on. If the model output is missing or
not a configured id, the first domain whose keywords appear at a word start in
the title or abstract is used; papers matching none are shown under "Other".
Each paper can also get a learning-setting badge. The AI picks one id from
`learning_settings` in `config/keywords.yaml` (unsupervised, semi-supervised,
weakly supervised, supervised, self-supervised, few-shot, zero-shot,
training-free) or null when the abstract does not say; the published `settingId`,
`setting` and `settingEn` always come from that list, and anything else is
dropped. The UI shows the badge only for papers with a `settingId`. Running the
**Enrich Weekly Data** workflow re-labels older weeks that lack one with a
separate, settings-only request (`config/prompts/enrich_settings.txt`).

## Display language and data schema

The web UI supports Japanese and English. `?lang=ja|en` takes precedence over the
saved `arxiv-language` value, which in turn takes precedence over the browser
language. Changing the header's `JA / EN` control updates both the URL and saved
preference without resetting other filters.

Category (domain) objects contain `label` (Japanese) and `labelEn`. Paper
analysis keeps the Japanese fields and adds `taskEn`, `whatEn`, `novelEn`,
`methodEn`, `validationEn`, `discussionEn`, plus optional `setting` and
`settingEn`; the original `title` and `abstract` supply English title and
abstract copy. Weekly data contains `trend` and `trendEn`. The weekly trend
prompt asks the model to point out ideas that transfer across domains.

## Twice-monthly deep-dive features

In addition to the Friday paper feed, the site can publish two automated long-form
features each month:

- the second Tuesday: a field primer explaining why a research direction exists,
  how it developed, and where its limits are;
- the fourth Tuesday: a debate brief comparing competing approaches, evaluation
  assumptions, and implications for researchers and practitioners.

Topic selection prefers themes whose papers span at least two data domains
(for example image and sound, or time series and logs) when the archive supports it.

Each feature publishes matched full-length English and Japanese editions. The
generator first writes a 1,000–1,200 word canonical English article, verifies its
grounding, and only then translates the fixed section, block, and citation structure
into a Japanese 8–12 minute read. A separate bilingual review rejects material
omissions, additions, or changed qualifications. The generator uses only the
supplied paper metadata and abstracts for factual claims.

Publication is fail-closed. A feature must pass structural, language, source
coverage, citation, grounding and translation-fidelity checks; if a review still
fails after bounded correction attempts, that publication slot is skipped.
Generated feature JSON is stored under `data/features/`, and
`scripts/render_features.py` turns it into static pages under
`/features/<slug>/` and `/features/<slug>/en/`.

## Setup

### 1. Configure the repository

Enable GitHub Pages for the repository.

### 2. Start the development environment with DevContainer

Open the repository in VS Code and select **Reopen in Container**.

### 3. Verify the setup

```bash
python scripts/test_connection.py        # Test the configured AI connection
python scripts/fetch_papers.py --dry-run # Test arXiv retrieval
```

### 4. Run manually

Open the **Actions** tab, select **Weekly Anomaly Detection Update**, and choose **Run workflow**.

For a deep-dive preview, first restore published weekly JSON into `data/`, then run:

```bash
python scripts/generate_feature.py --date 2026-07-14 --article-type primer --dry-run
```

The **Publish Deep-Dive Features** workflow supports a target date, an automatic
or explicit article type, dry-run mode, and an explicit same-slot replacement mode.
Its scheduled run checks every Tuesday at 03:00 UTC (12:00 JST) and publishes only
in the second and fourth Tuesday slots.

## arXiv Request Identity

arXiv requests explicitly accept Atom/XML and default to the generic
`anomaly-detection-weekly/1.0` User-Agent. Optionally set `ARXIV_USER_AGENT` to override
that identifier and `ARXIV_CONTACT` to append an operator contact URL or email.
Empty values fall back to the configured User-Agent and omit the contact.

For local runs, supply these as environment variables. To use them in GitHub
Actions, add repository **Secrets** under **Settings → Secrets and variables →
Actions**, then map them into the environment of the fetch/analysis steps (or
workflow). Creating secrets alone does not expose them to the Python process:

```yaml
env:
  ARXIV_USER_AGENT: ${{ secrets.ARXIV_USER_AGENT }}
  ARXIV_CONTACT: ${{ secrets.ARXIV_CONTACT }}
```

Do not put personal contact details in tracked configuration, workflow files, or
documentation. These values are sent to arXiv in the User-Agent header; the fetcher
does not log the headers.

Category searches, related-paper ID lookups, feature-source searches, and metadata
enrichment share an explicit default TLS
context with ALPN set to `http/1.1` and post-handshake client authentication
disabled. This handshake succeeded in local tests where arXiv returned empty
HTTP 406 responses to the implicit urllib context. Server certificate and
hostname verification remain enabled; this does not bypass TLS verification.
It is a compatibility workaround, not a guarantee against arXiv outages or
rate limits. Fetch failures still stop the run rather than publish empty data.

## AI Provider

Select one provider for all AI processing in `config/settings.yaml`:

```yaml
ai:
  provider: gemini
```

For local runs, export the API key used by the selected provider:

```bash
export GEMINI_API_KEY="..."   # gemini
```

GitHub Models [was retired on July 30, 2026](https://docs.github.com/en/github-models),
including its inference API. Its former endpoint is rejected before sending credentials.
Weekly analysis and feature generation fall back to `gemini-3.5-flash-lite`
after the configured retries/threshold. Both models use `GEMINI_API_KEY` and
share the process-wide 80-request budget. This is an availability attempt, not
a guarantee: both models returned 503 in recent probes. If both fail, generation
stops rather than publishing fabricated results. Trend and enrichment processing
retain their existing primary-model retries and optional-output behavior.

Analysis retries use exponential backoff with jitter (30 seconds, capped at
300 seconds); features use exponential backoff (15 seconds, capped at 240).
Trend generation also backs off exponentially and respects the model interval.
The Google AI Studio endpoint is not configured with a selectable region.
Regional routing would require a separately configured Vertex AI deployment;
changing the runner region does not select the model-serving region.
Do not configure retired Gemini 1.5 models as fallbacks.

The repository currently selects Gemini. Gemini uses its official
[OpenAI-compatible endpoint](https://ai.google.dev/gemini-api/docs/openai)
with [`gemini-3.5-flash`](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash);
the existing `openai` SDK is used for the compatible API. When selecting Gemini in GitHub
Actions, add `GEMINI_API_KEY` under **Settings → Secrets and variables → Actions
→ New repository secret**. `GITHUB_TOKEN` remains in use for deployment.

## Adding or Removing Keywords and Domains

Everything is configured in `config/keywords.yaml`; no code changes are required.

- `categories`: arXiv categories to search.
- `query_terms`: server-side title/abstract terms. Every `include` keyword must
  contain one of them, or the paper can never be retrieved
  (`tests/test_keywords_config.py` checks this).
- `include` / `exclude`: local filter on title and abstract. Matching is
  case-insensitive and treats hyphens and other punctuation as spaces, so
  `out of distribution` also matches "Out-of-Distribution".
- `ui_categories`: the domain list shown in the UI and offered to the AI. Each
  entry has `id`, `label`, `labelEn`, `color`, `description`, `descriptionEn`
  and fallback `keywords` (matched at word starts, first domain wins).
- `learning_settings`: the fixed learning-setting choices (`id`, `label`,
  `labelEn`, `descriptionEn`) offered to the AI.

## Repository Structure

```text
.devcontainer/       # DevContainer configuration
.github/workflows/   # GitHub Actions workflows
config/
  keywords.yaml      # Editable filtering keywords
  prompts/           # Editable AI prompt templates
  settings.yaml      # System settings
data/
  index.json         # Index of all published weeks
  weekly/            # Weekly JSON files (YYYY-MMDD.json)
  features/          # Feature index and grounded long-form article JSON
scripts/
  fetch_papers.py    # Retrieve papers from arXiv
  analyze_papers.py  # Analyze papers with the configured AI provider
  build_data.py      # Generate data and update the index
  generate_feature.py # Select, research, generate, and validate a feature
  render_features.py  # Render feature JSON as static HTML pages
  test_connection.py # Test connectivity
web/                 # React frontend
```

## License

This project is licensed under the [MIT License](LICENSE).
