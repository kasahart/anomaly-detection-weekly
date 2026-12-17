#!/usr/bin/env python3
"""
Assemble validated Hydrogen analysis outputs into official anomaly-detection-weekly
weekly JSON files and index.json.

arXiv API Terms of Use compliance:
- Only run arXiv ID verification AFTER fetch_all_raw.py has completely finished,
  so there is strictly 1 connection at a time across all processes.
- Minimum 4.0s between arXiv id_list batch requests (50 IDs per batch), cached on disk.
- OpenAlex batch citation lookup (50 DOIs per request, polite 0.5s interval, cached).
"""
import argparse
import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCRATCH_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRATCH_ROOT.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import analyze_papers
import build_data
import fetch_papers

RAW_DIR = SCRATCH_ROOT / "raw"
CHUNKS_DIR = SCRATCH_ROOT / "chunks"
ANALYZED_DIR = SCRATCH_ROOT / "analyzed"
EXISTING_DIR = SCRATCH_ROOT / "existing"
WEEKLY_OUT_DIR = SCRATCH_ROOT / "weekly"
CACHE_DIR = SCRATCH_ROOT / "cache"

ARXIV_CACHE_PATH = CACHE_DIR / "arxiv_id_cache.json"
OPENALEX_CACHE_PATH = CACHE_DIR / "openalex_cache.json"
HF_CACHE_PATH = CACHE_DIR / "hf_cache.json"

ARXIV_MIN_INTERVAL = 4.0
OPENALEX_USER_AGENT = "anomaly-detection-weekly/1.0 (https://github.com/kasahart/anomaly-detection-weekly)"


def load_json_cache(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {}


def save_json_cache(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    tmp.replace(path)


def fetch_arxiv_ids_cached(arxiv_ids: list[str], allow_network: bool = True) -> dict[str, dict | None]:
    """Fetch official arXiv metadata for normalized IDs with persistent cache and >=4s single-connection spacing."""
    cache = load_json_cache(ARXIV_CACHE_PATH)
    missing = sorted({aid for aid in arxiv_ids if aid not in cache})
    if missing and allow_network:
        print(f"[assemble] Verifying {len(missing)} uncached arXiv nextReads IDs (batches of 50, >=4s interval)...", flush=True)
        headers = fetch_papers.arxiv_request_headers()
        context = fetch_papers.arxiv_ssl_context()
        timeout = fetch_papers.SETTINGS["arxiv"].get("request_timeout", 30)
        batch_size = 50
        last_end: float | None = None

        for offset in range(0, len(missing), batch_size):
            batch = missing[offset : offset + batch_size]
            params = urllib.parse.urlencode({"id_list": ",".join(batch), "max_results": len(batch)})
            url = f"https://export.arxiv.org/api/query?{params}"
            for attempt in range(5):
                if last_end is not None:
                    wait = ARXIV_MIN_INTERVAL - (time.monotonic() - last_end)
                    if wait > 0:
                        time.sleep(wait)
                req = urllib.request.Request(url, headers=headers)
                try:
                    with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
                        papers = fetch_papers.parse_atom(resp.read())
                    last_end = time.monotonic()
                    found = {}
                    for p in papers:
                        norm = analyze_papers.normalize_arxiv_id(p.get("id"))
                        if norm:
                            found[norm] = {
                                "id": p.get("id"),
                                "title": p.get("title", ""),
                                "published_iso": p.get("published_iso", ""),
                            }
                    for aid in batch:
                        cache[aid] = found.get(aid)
                    save_json_cache(ARXIV_CACHE_PATH, cache)
                    break
                except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, socket.timeout) as exc:
                    last_end = time.monotonic()
                    if attempt == 4:
                        print(f"[assemble] Warning: arXiv id batch failed: {exc}", flush=True)
                        break
                    backoff = min(30.0 * (2**attempt), 240.0)
                    print(f"[assemble] arXiv retryable error ({exc}), waiting {backoff:.0f}s...", flush=True)
                    time.sleep(backoff)
    return cache


def fetch_openalex_citations_cached(base_ids: list[str], allow_network: bool = True) -> dict[str, int | None]:
    """Batch-fetch citation counts from OpenAlex (50 DOIs per request)."""
    cache = load_json_cache(OPENALEX_CACHE_PATH)
    missing = sorted({aid for aid in base_ids if aid not in cache})
    if missing and allow_network:
        print(f"[assemble] Fetching OpenAlex citations for {len(missing)} papers (batches of 50)...", flush=True)
        batch_size = 50
        for offset in range(0, len(missing), batch_size):
            batch = missing[offset : offset + batch_size]
            doi_filter = "|".join(f"https://doi.org/10.48550/arXiv.{aid}" for aid in batch)
            params = urllib.parse.urlencode(
                {
                    "filter": f"doi:{doi_filter}",
                    "select": "doi,cited_by_count",
                    "per-page": len(batch),
                }
            )
            url = f"https://api.openalex.org/works?{params}"
            req = urllib.request.Request(url, headers={"User-Agent": OPENALEX_USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read())
                found = {}
                for work in data.get("results", []):
                    doi = (work.get("doi") or "").lower()
                    if "arxiv." in doi:
                        aid = doi.split("arxiv.", 1)[1].strip()
                        found[aid] = work.get("cited_by_count")
                for aid in batch:
                    cache[aid] = found.get(aid.lower())
            except Exception as exc:
                print(f"[assemble] OpenAlex batch warning at offset {offset}: {exc}", flush=True)
            if (offset // batch_size) % 10 == 9 or offset + batch_size >= len(missing):
                save_json_cache(OPENALEX_CACHE_PATH, cache)
            time.sleep(0.25)
    return cache


def date_key_to_iso(date_key: str) -> datetime:
    # e.g. "2023-1215" -> 2023-12-15T00:00:00+00:00
    y, md = date_key.split("-")
    return datetime(int(y), int(md[:2]), int(md[2:]), tzinfo=timezone.utc)


def load_week_analysis(date_key: str) -> tuple[list[dict], dict[str, dict], dict]:
    raw_papers = json.loads((RAW_DIR / f"{date_key}.json").read_text())
    manifest = json.loads((CHUNKS_DIR / date_key / "manifest.json").read_text())
    merged_analysis: dict[str, dict] = {}
    for c in range(1, manifest["chunk_count"] + 1):
        chunk_out = json.loads((ANALYZED_DIR / date_key / f"chunk_{c:02d}.json").read_text())
        merged_analysis.update(chunk_out)
    trend = json.loads((ANALYZED_DIR / date_key / "trend.json").read_text())
    return raw_papers, merged_analysis, trend


def verify_next_reads_from_cache(raw_candidates: list, arxiv_cache: dict) -> list[dict]:
    verified = []
    if not isinstance(raw_candidates, list):
        return verified
    for item in raw_candidates:
        if not isinstance(item, dict):
            continue
        aid = analyze_papers.normalize_arxiv_id(item.get("id"))
        official = arxiv_cache.get(aid) if aid else None
        if not aid or not official:
            continue
        if analyze_papers.normalize_title(item.get("label")) != analyze_papers.normalize_title(
            official.get("title")
        ):
            continue
        year = str(official.get("published_iso", ""))[:4]
        title = official["title"].strip()
        verified.append(
            {
                "label": f"{title} ({year})" if year.isdigit() else title,
                "arxivId": aid,
                "url": f"https://arxiv.org/abs/{aid}",
                "verified": True,
                "source": "arxiv_api",
            }
        )
    return verified


def assemble_weeks(date_keys: list[str], verify_arxiv: bool = True, fetch_openalex: bool = True) -> None:
    WEEKLY_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # First pass: collect all candidate nextReads arXiv IDs and all paper base IDs
    loaded: dict[str, tuple[list[dict], dict[str, dict], dict]] = {}
    all_next_ids: set[str] = set()
    all_base_ids: set[str] = set()

    for dk in date_keys:
        raw_papers, analysis_map, trend = load_week_analysis(dk)
        loaded[dk] = (raw_papers, analysis_map, trend)
        for p in raw_papers:
            all_base_ids.add(p["id"].split("v")[0])
            res = analysis_map[p["id"]]
            for cand in res.get("nextReads", []) or []:
                if isinstance(cand, dict):
                    norm = analyze_papers.normalize_arxiv_id(cand.get("id"))
                    if norm:
                        all_next_ids.add(norm)

    arxiv_cache = fetch_arxiv_ids_cached(sorted(all_next_ids), allow_network=verify_arxiv)
    openalex_cache = fetch_openalex_citations_cached(sorted(all_base_ids), allow_network=fetch_openalex)
    hf_cache = load_json_cache(HF_CACHE_PATH)

    # Second pass: assemble each weekly JSON identically to analyze_papers.py + build_data.py
    week_entries = {}

    # Load existing published index entries first
    existing_index_path = EXISTING_DIR / "index.json"
    if existing_index_path.exists():
        existing_idx = json.loads(existing_index_path.read_text())
        for w in existing_idx.get("weeks", []):
            week_entries[w["date"]] = w
            src = EXISTING_DIR / f"{w['date']}.json"
            if src.exists():
                (WEEKLY_OUT_DIR / f"{w['date']}.json").write_text(src.read_text())

    for dk in sorted(date_keys):
        raw_papers, analysis_map, trend = loaded[dk]
        now = date_key_to_iso(dk)
        built_papers = []

        for paper in raw_papers:
            result = analysis_map[paper["id"]]
            org, org_source = analyze_papers.trusted_affiliation(paper)
            base_id = paper["id"].split("v")[0]
            hf = hf_cache.get(base_id) or {}

            entry = {
                "id": paper["id"],
                "date": paper["date"],
                "title": paper["title"],
                "titleJa": result.get("titleJa", paper["title"]),
                "authors": paper.get("authors", []),
                "org": org,
                "orgSource": org_source,
                "abstract": paper.get("abstract", ""),
                "comment": paper.get("comment"),
                "journalRef": paper.get("journalRef"),
                "categories": paper.get("categories", []),
                "url": paper["url"],
                "category": analyze_papers.resolve_domain(
                    result.get("domain"), paper.get("category", "other")
                ),
                "task": result.get("task"),
                "taskEn": result.get("taskEn") or None,
                "proposedMethod": result.get("proposedMethod"),
                "datasets": result.get("datasets", []),
                "what": result.get("what", ""),
                "whatEn": result.get("whatEn") or "",
                "novel": result.get("novel", ""),
                "novelEn": result.get("novelEn") or "",
                "method": result.get("method", ""),
                "methodEn": result.get("methodEn") or "",
                "validation": result.get("validation", ""),
                "validationEn": result.get("validationEn") or "",
                "discussion": result.get("discussion", ""),
                "discussionEn": result.get("discussionEn") or "",
                "abstractJa": result.get("abstractJa", ""),
                "nextReads": verify_next_reads_from_cache(result.get("nextReads", []), arxiv_cache),
                "settingId": None,
                **(analyze_papers.resolve_setting(result.get("setting")) or {}),
                "citationCount": openalex_cache.get(base_id),
                "githubRepo": hf.get("githubRepo"),
                "upvotes": hf.get("upvotes"),
                "projectPage": hf.get("projectPage"),
            }
            for field in ("taskEn", "whatEn", "novelEn", "methodEn", "validationEn", "discussionEn"):
                if not entry.get(field):
                    entry.pop(field, None)
            built_papers.append(entry)

        categories = build_data.group_by_category(built_papers)
        weekly_data = {
            "date": dk,
            "generated_at": now.isoformat(),
            "total": len(built_papers),
            "categories": categories,
            "trend": trend["ja"],
            "trendEn": trend["en"],
        }
        out_path = WEEKLY_OUT_DIR / f"{dk}.json"
        out_path.write_text(json.dumps(weekly_data, ensure_ascii=False, indent=2))
        week_entries[dk] = {
            "date": dk,
            "file": f"weekly/{dk}.json",
            "count": len(built_papers),
            "generated_at": now.isoformat(),
        }

    index_data = {
        "weeks": sorted(week_entries.values(), key=lambda x: x["date"], reverse=True),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "categories": [
            {"id": c["id"], "label": c["label"], "labelEn": c["labelEn"], "color": c["color"]}
            for c in fetch_papers.KEYWORDS["ui_categories"]
        ],
    }
    (SCRATCH_ROOT / "index.json").write_text(json.dumps(index_data, ensure_ascii=False, indent=2))
    print(f"[assemble] Assembled {len(date_keys)} backfill weeks; total index weeks: {len(index_data['weeks'])}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("date_keys", nargs="*")
    parser.add_argument("--all-completed", action="store_true")
    parser.add_argument("--no-arxiv-verify", action="store_true")
    parser.add_argument("--no-openalex", action="store_true")
    args = parser.parse_args()

    if args.all_completed:
        keys = sorted(
            p.name
            for p in ANALYZED_DIR.iterdir()
            if p.is_dir() and (p / "trend.json").exists()
        )
    else:
        keys = args.date_keys

    if not keys:
        print("[assemble] No weeks specified.")
        sys.exit(1)

    assemble_weeks(
        keys,
        verify_arxiv=not args.no_arxiv_verify,
        fetch_openalex=not args.no_openalex,
    )


if __name__ == "__main__":
    main()
