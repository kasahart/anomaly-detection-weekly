# 3-Year Historical Backfill — Agent Handoff Guide

> **Note:** This `backfill-work/` directory is a temporary handoff workspace on a Draft PR branch (`backfill/3yr-handoff`). Do **NOT** merge `backfill-work/` into `main`. Final compiled outputs (`data/index.json` and `data/weekly/*.json`) are published to the `gh-pages` branch.

## 1. Goal & Scope
Add 3 years of historical weekly data to `kasahart/anomaly-detection-weekly` (**Fridays from `2023-12-15` to `2026-12-11`**, 157 Fridays total):
- **2 weeks already published on `gh-pages`** (`2026-1127`, `2026-1204`) → preserved in `backfill-work/existing/`.
- **155 weeks to backfill** (`7,691` arXiv papers total, including `2026-1211` whose Actions run previously failed with arXiv HTTP 429).
- **Quality bar:** Full production-equivalent bilingual output for every paper — 6 perspectives in JA & EN (`what`, `novel`, `method`, `validation`, `discussion`, `nextReads`), full Japanese abstract translation (`abstractJa`), `titleJa`, domain/setting/task/datasets, and 3-line bilingual weekly trend (`trend.json`).

## 2. Current Progress
| Stage | Status | Details |
|---|---|---|
| 1. Raw arXiv metadata fetch | **155 / 155 weeks DONE** (`7,691` papers) | Stored in `backfill-work/raw/*.json`. Fetched sequentially at `>= 4.0s` intervals from `export.arxiv.org`. **Do NOT re-fetch.** |
| 2. Paper summarization & translation | **79 / 155 weeks `[OK]`** (`3,264` papers) + **4 partial weeks** (`96` validated papers in 12 chunks) | Stored in `backfill-work/analyzed/<week>/`. Every completed week and partial chunk has passed `validate_week.py`. |
| 3. Remaining analysis | **76 weeks** (`4,331` papers remaining) | `2025-0606` (4/8 chunks done), `2025-0620` (3/6 chunks done), `2025-0704` (2/8 chunks done), `2025-0711` (3/6 chunks done), plus `2025-0718` through `2026-1211` (72 untouched weeks; `2026-1127` & `2026-1204` skipped). |
| 4. OpenAlex citations + arXiv `nextReads` verification + assembly | Pending | Handled by `backfill-work/scripts/assemble_weeks.py --all-completed`. |
| 5. Frontend verification & `gh-pages` publish | Pending | See Section 5 below. |

### Partial Weeks Already Containing Validated Chunks
Check existing chunks before overwriting — only finish missing chunks + `trend.json`:
- `2025-0606`: `chunk_01`–`chunk_04` `[OK]` (remaining: `chunk_05`–`chunk_08` + `trend.json`)
- `2025-0620`: `chunk_01`–`chunk_03` `[OK]` (remaining: `chunk_04`–`chunk_06` + `trend.json`)
- `2025-0704`: `chunk_01`–`chunk_02` `[OK]` (remaining: `chunk_03`–`chunk_08` + `trend.json`)
- `2025-0711`: `chunk_01`–`chunk_03` `[OK]` (remaining: `chunk_04`–`chunk_06` + `trend.json`)

## 3. arXiv Terms of Use (Mandatory Compliance)
Per https://info.arxiv.org/help/api/tou.html:
- **Rate limit:** Strictly **1 connection at a time**, minimum **4.0 seconds** between requests (`ToU >= 3s`), across all processes.
- **Endpoint & caching:** Use `export.arxiv.org` and persist results to `backfill-work/cache/arxiv_id_cache.json`.
- **License:** Metadata is CC0. Never redistribute PDFs; link only to arXiv abstract pages.
- **No parallel arXiv calls:** Workers analyzing papers must NEVER make network calls. Only run `assemble_weeks.py` as a single sequential process after summarization is complete.

## 4. Step-by-Step Instructions to Resume

### Step 1: Regenerate `chunks/` locally (offline, <1s)
`chunks/` is gitignored to keep the PR compact and is deterministically derived from `raw/`:
```bash
python3 backfill-work/scripts/generate_chunks.py
python3 backfill-work/scripts/dispatch_helper.py status
```
Expected status: `Fetched: 155/155 | Done: 79/155 | In-progress: 0 | Ready unassigned: 76`.

### Step 2: Finish the remaining 76 weeks
Follow `backfill-work/PROMPT_SPEC.md` strictly for every paper (do NOT template or stub summaries/translations):
- To coordinate parallel workers without duplicate weeks:
  ```bash
  python3 backfill-work/scripts/dispatch_helper.py claim <worker_id> 2
  ```
  (If workers stop partway, run `python3 backfill-work/scripts/dispatch_helper.py reset` to release unfinished weeks.)
- For each week:
  1. Read `backfill-work/chunks/<week>/manifest.json` and each `chunk_XX.json`.
  2. Skip chunks that already pass `python3 backfill-work/scripts/validate_week.py <week> --chunk <N>`.
  3. Write `backfill-work/analyzed/<week>/chunk_XX.json` and `backfill-work/analyzed/<week>/trend.json`.
  4. Validate the full week until it prints `[OK]`:
     ```bash
     python3 backfill-work/scripts/validate_week.py <week>
     ```

### Step 3: Assemble Weekly JSONs & Enrich Metadata
Ensure Python dependencies are installed (`pip install -r requirements.txt`), then run as a **single sequential process**:
```bash
python3 backfill-work/scripts/assemble_weeks.py --all-completed
```
What this script does:
- Verifies all `nextReads` arXiv IDs in batches of 50 with `>= 4.0s` spacing (cached in `backfill-work/cache/arxiv_id_cache.json`); unverified entries are dropped.
- Fetches `citationCount` from OpenAlex in batches of 50 (cached in `backfill-work/cache/openalex_cache.json`).
- Merges `backfill-work/existing/` (`2026-1127.json`, `2026-1204.json`) and writes `backfill-work/index.json` (157 weeks, newest first) and `backfill-work/weekly/*.json`.
- Note: Hugging Face metadata (`githubRepo`, `upvotes`, `projectPage`) stays `null` unless `backfill-work/cache/hf_cache.json` is populated.

### Step 4: Verify Frontend Build Locally
```bash
# Copy existing features from gh-pages + generated weekly data into web/public/data/
mkdir -p web/public/data/weekly web/public/data/features data/weekly data/features
cp backfill-work/index.json data/index.json
cp backfill-work/weekly/*.json data/weekly/
git show origin/gh-pages:data/features/index.json > data/features/index.json
git show origin/gh-pages:data/features/2026-12-08-primer-cross-domain-anomaly-detection-mechanisms.json \
  > data/features/2026-12-08-primer-cross-domain-anomaly-detection-mechanisms.json
cp data/index.json web/public/data/index.json
cp data/weekly/*.json web/public/data/weekly/
cp data/features/*.json web/public/data/features/

python3 scripts/render_features.py
(cd web && npm ci && npm test -- --run && npm run build)
```

### Step 5: Publish to `gh-pages` & Clean Up
- Both `.github/workflows/deploy.yml` and `update.yml` restore `data/index.json`, `data/weekly/*.json`, and `data/features/*.json` from `origin/gh-pages` before rebuilding.
- Create a branch from `origin/gh-pages`, commit `data/index.json` and all `data/weekly/*.json` (preserving `data/features/*` and existing assets), and open a PR into `gh-pages` (or push if permitted).
- Close this temporary Draft PR (`backfill/3yr-handoff`) without merging `backfill-work/` into `main`.
