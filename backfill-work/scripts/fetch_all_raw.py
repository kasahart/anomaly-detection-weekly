#!/usr/bin/env python3
"""
ToU-compliant sequential arXiv fetcher for 3-year historical backfill.

arXiv API Terms of Use compliance:
- Single connection only (strictly sequential, no concurrency).
- Minimum 4.0 seconds between every HTTP request (ToU requires <= 1 req / 3s).
- Uses dedicated export.arxiv.org endpoint and repository's configured User-Agent.
- Caches every completed week on disk; never re-fetches already saved weeks.
- Generous exponential backoff on HTTP 429 / 5xx.
"""
import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRATCH_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRATCH_ROOT.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import fetch_papers
import published_ids

RAW_DIR = SCRATCH_ROOT / "raw"
CHUNKS_DIR = SCRATCH_ROOT / "chunks"
EXISTING_DIR = SCRATCH_ROOT / "existing"

MIN_REQUEST_INTERVAL = 4.0  # Strictly above arXiv ToU 3.0s minimum
PAGE_SIZE = 200
CHUNK_SIZE = 8
MAX_RETRIES = 6

_last_request_end: float | None = None


def polite_arxiv_fetch(query: str, start: int, max_results: int) -> list[dict]:
    global _last_request_end
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "start": start,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    url = f"https://export.arxiv.org/api/query?{params}"
    headers = fetch_papers.arxiv_request_headers()
    context = fetch_papers.arxiv_ssl_context()
    timeout = fetch_papers.SETTINGS["arxiv"].get("request_timeout", 30)

    for attempt in range(MAX_RETRIES):
        if _last_request_end is not None:
            elapsed = time.monotonic() - _last_request_end
            wait = MIN_REQUEST_INTERVAL - elapsed
            if wait > 0:
                time.sleep(wait)

        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
                xml_bytes = resp.read()
            _last_request_end = time.monotonic()
            return fetch_papers.parse_atom(xml_bytes)
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            socket.timeout,
        ) as exc:
            _last_request_end = time.monotonic()
            if not fetch_papers.is_retryable_fetch_error(exc) or attempt == MAX_RETRIES - 1:
                raise
            backoff = min(30.0 * (2**attempt), 240.0)
            print(
                f"[fetch_all] Retryable error ({type(exc).__name__}: {exc}), "
                f"backing off {backoff:.0f}s (attempt {attempt + 1}/{MAX_RETRIES})...",
                flush=True,
            )
            time.sleep(backoff)

    raise RuntimeError("polite_arxiv_fetch exhausted retries")


def write_chunks(date_key: str, papers: list[dict]) -> None:
    week_chunk_dir = CHUNKS_DIR / date_key
    week_chunk_dir.mkdir(parents=True, exist_ok=True)
    total_chunks = (len(papers) + CHUNK_SIZE - 1) // CHUNK_SIZE
    for idx in range(total_chunks):
        chunk = papers[idx * CHUNK_SIZE : (idx + 1) * CHUNK_SIZE]
        compact = [
            {
                "id": p["id"],
                "title": p["title"],
                "authors": p.get("authors", [])[:3],
                "categories": p.get("categories", []),
                "date": p.get("date", ""),
                "keyword_category": p.get("category", "other"),
                "abstract": p.get("abstract", ""),
            }
            for p in chunk
        ]
        chunk_file = week_chunk_dir / f"chunk_{idx + 1:02d}.json"
        chunk_file.write_text(json.dumps(compact, ensure_ascii=False, indent=2))
    manifest = {
        "date_key": date_key,
        "paper_count": len(papers),
        "chunk_count": total_chunks,
        "chunk_size": CHUNK_SIZE,
    }
    (week_chunk_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2)
    )


def fridays_between(start_str: str, end_str: str) -> list[datetime]:
    start = datetime.fromisoformat(start_str).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(end_str).replace(tzinfo=timezone.utc)
    days_ahead = (4 - start.weekday()) % 7
    d = start + timedelta(days=days_ahead)
    out = []
    while d <= end:
        out.append(d)
        d += timedelta(days=7)
    return out


def load_existing_published_ids() -> dict[str, set[str]]:
    by_week: dict[str, set[str]] = {}
    if not EXISTING_DIR.exists():
        return by_week
    for path in sorted(EXISTING_DIR.glob("*.json")):
        if path.name == "index.json":
            continue
        data = json.loads(path.read_text())
        ids = set()
        for cat in data.get("categories", []):
            for p in cat.get("papers", []):
                if p.get("id"):
                    ids.add(fetch_papers.base_arxiv_id(p["id"]))
        by_week[path.stem] = ids
    return by_week


def fetch_week(ref_date: datetime, excluded_ids: set[str]) -> list[dict]:
    cfg = fetch_papers.SETTINGS["arxiv"]
    max_papers = cfg["max_papers"]
    lookback_days = cfg["lookback_days"]
    include_kws = fetch_papers.KEYWORDS["include"]
    exclude_kws = fetch_papers.KEYWORDS.get("exclude", [])
    ui_cats = fetch_papers.KEYWORDS["ui_categories"]

    window_start, window_end = fetch_papers.window_bounds(ref_date, lookback_days)
    query = fetch_papers.build_query(ref_date, lookback_days)

    seen_ids: set[str] = set()
    collected: list[dict] = []
    start = 0

    while max_papers == 0 or len(collected) < max_papers:
        papers = polite_arxiv_fetch(query, start, PAGE_SIZE)
        if not papers:
            break

        stopped_early = False
        for p in papers:
            if p["id"] in seen_ids:
                continue
            seen_ids.add(p["id"])

            if not fetch_papers.is_within_window(p["published_iso"], window_start, window_end):
                try:
                    pub_dt = datetime.fromisoformat(p["published_iso"].replace("Z", "+00:00"))
                    if pub_dt < window_start:
                        stopped_early = True
                        break
                except Exception:
                    pass
                continue

            if fetch_papers.base_arxiv_id(p["id"]) in excluded_ids:
                continue

            if fetch_papers.keyword_match(p, include_kws, exclude_kws):
                p["category"] = fetch_papers.assign_category(p, ui_cats)
                collected.append(p)
                if max_papers > 0 and len(collected) >= max_papers:
                    break

        if stopped_early or len(papers) < PAGE_SIZE:
            break
        start += PAGE_SIZE

    return collected


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

    existing_by_week = load_existing_published_ids()
    existing_weeks = set(existing_by_week.keys())
    all_existing_ids: set[str] = set()
    for s in existing_by_week.values():
        all_existing_ids |= s

    dates = fridays_between("2023-12-15", "2026-12-11")
    print(
        f"[fetch_all] Target Fridays: {len(dates)} "
        f"({dates[0].strftime('%Y-%m-%d')} .. {dates[-1].strftime('%Y-%m-%d')}), "
        f"existing published weeks: {sorted(existing_weeks)}",
        flush=True,
    )

    cumulative_ids: set[str] = set(all_existing_ids)
    total_papers = 0

    for idx, dt in enumerate(dates, 1):
        date_key = dt.strftime("%Y-%m%d")
        if date_key in existing_weeks:
            print(f"[{idx}/{len(dates)}] {date_key}: already published on gh-pages; skipping.", flush=True)
            continue

        raw_path = RAW_DIR / f"{date_key}.json"
        if raw_path.exists():
            papers = json.loads(raw_path.read_text())
            for p in papers:
                cumulative_ids.add(fetch_papers.base_arxiv_id(p["id"]))
            if not (CHUNKS_DIR / date_key / "manifest.json").exists():
                write_chunks(date_key, papers)
            total_papers += len(papers)
            print(f"[{idx}/{len(dates)}] {date_key}: cached ({len(papers)} papers).", flush=True)
            continue

        papers = fetch_week(dt, cumulative_ids)
        raw_path.write_text(json.dumps(papers, ensure_ascii=False, indent=2))
        write_chunks(date_key, papers)
        for p in papers:
            cumulative_ids.add(fetch_papers.base_arxiv_id(p["id"]))
        total_papers += len(papers)
        print(
            f"[{idx}/{len(dates)}] {date_key}: fetched {len(papers)} papers "
            f"(running total: {total_papers}).",
            flush=True,
        )

    print(f"[fetch_all] DONE. Total new papers fetched across backfill: {total_papers}", flush=True)


if __name__ == "__main__":
    main()
