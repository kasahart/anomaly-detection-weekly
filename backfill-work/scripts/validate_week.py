#!/usr/bin/env python3
"""
Strict quality and schema validator for Hydrogen subagent analysis outputs.
Usage:
  python3 validate_week.py <date_key> [--chunk <chunk_num>]
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCRATCH_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = SCRATCH_ROOT / "raw"
CHUNKS_DIR = SCRATCH_ROOT / "chunks"
ANALYZED_DIR = SCRATCH_ROOT / "analyzed"

VALID_DOMAINS = {"acoustic", "video", "image", "timeseries", "structured", "general"}
VALID_SETTINGS = {
    "unsupervised",
    "semi_supervised",
    "weakly_supervised",
    "supervised",
    "self_supervised",
    "few_shot",
    "zero_shot",
    "training_free",
}
JP_RE = re.compile(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]")

REQUIRED_JP_FIELDS = ["titleJa", "what", "novel", "method", "validation", "discussion", "abstractJa"]
REQUIRED_EN_FIELDS = ["taskEn", "whatEn", "novelEn", "methodEn", "validationEn", "discussionEn"]


def has_japanese(text: str) -> bool:
    return bool(JP_RE.search(text or ""))


def validate_paper_entry(pid: str, raw_paper: dict, entry: dict) -> list[str]:
    errors = []
    if not isinstance(entry, dict):
        return [f"{pid}: entry is not a JSON object"]

    domain = entry.get("domain")
    if domain not in VALID_DOMAINS:
        errors.append(f"{pid}: invalid domain {domain!r}")

    setting = entry.get("setting")
    if setting is not None and setting not in VALID_SETTINGS:
        errors.append(f"{pid}: invalid setting {setting!r}")

    if not isinstance(entry.get("task"), str) or not entry["task"].strip():
        errors.append(f"{pid}: missing task")

    datasets = entry.get("datasets")
    if not isinstance(datasets, list) or len(datasets) > 5:
        errors.append(f"{pid}: datasets must be a list of <= 5 items")

    for f in REQUIRED_JP_FIELDS:
        val = entry.get(f)
        if not isinstance(val, str) or len(val.strip()) < 4:
            errors.append(f"{pid}: missing or too short {f}")
        elif not has_japanese(val):
            errors.append(f"{pid}: {f} contains no Japanese characters")

    for f in REQUIRED_EN_FIELDS:
        val = entry.get(f)
        if not isinstance(val, str) or len(val.strip()) < 3:
            errors.append(f"{pid}: missing or too short {f}")

    # Check abstractJa is a genuine full translation, not a 1-sentence stub
    orig_abs = raw_paper.get("abstract", "").strip()
    abs_ja = (entry.get("abstractJa") or "").strip()
    if len(orig_abs) > 300 and len(abs_ja) < max(80, int(len(orig_abs) * 0.18)):
        errors.append(
            f"{pid}: abstractJa looks truncated ({len(abs_ja)} chars vs {len(orig_abs)} chars English)"
        )

    next_reads = entry.get("nextReads")
    if not isinstance(next_reads, list):
        errors.append(f"{pid}: nextReads must be a list")

    return errors


def validate_chunk(date_key: str, chunk_num: int) -> list[str]:
    in_path = CHUNKS_DIR / date_key / f"chunk_{chunk_num:02d}.json"
    out_path = ANALYZED_DIR / date_key / f"chunk_{chunk_num:02d}.json"
    if not in_path.exists():
        return [f"Missing input chunk {in_path}"]
    if not out_path.exists():
        return [f"Missing output chunk {out_path}"]

    raw_papers = json.loads(in_path.read_text())
    try:
        out_data = json.loads(out_path.read_text())
    except Exception as exc:
        return [f"Invalid JSON in {out_path}: {exc}"]

    if not isinstance(out_data, dict):
        return [f"{out_path}: top-level must be a JSON object keyed by paper ID"]

    expected_ids = {p["id"]: p for p in raw_papers}
    missing = sorted(set(expected_ids) - set(out_data))
    extra = sorted(set(out_data) - set(expected_ids))
    errors = []
    if missing:
        errors.append(f"chunk_{chunk_num:02d}: missing paper IDs: {missing}")
    if extra:
        errors.append(f"chunk_{chunk_num:02d}: unexpected paper IDs: {extra}")

    for pid, raw_p in expected_ids.items():
        if pid in out_data:
            errors.extend(validate_paper_entry(pid, raw_p, out_data[pid]))
    return errors


def validate_trend(date_key: str) -> list[str]:
    trend_path = ANALYZED_DIR / date_key / "trend.json"
    if not trend_path.exists():
        return [f"Missing {trend_path}"]
    try:
        data = json.loads(trend_path.read_text())
    except Exception as exc:
        return [f"Invalid JSON in {trend_path}: {exc}"]
    errors = []
    for lang_key in ("ja", "en"):
        lines = data.get(lang_key)
        if not isinstance(lines, list) or len(lines) != 3:
            errors.append(f"trend.{lang_key}: must be a list of exactly 3 strings")
        else:
            for i, line in enumerate(lines):
                if not isinstance(line, str) or len(line.strip()) < 15:
                    errors.append(f"trend.{lang_key}[{i}]: too short or not string")
                if lang_key == "ja" and not has_japanese(line):
                    errors.append(f"trend.ja[{i}]: contains no Japanese characters")
    return errors


def validate_week(date_key: str) -> list[str]:
    manifest_path = CHUNKS_DIR / date_key / "manifest.json"
    if not manifest_path.exists():
        return [f"Missing manifest for {date_key}"]
    manifest = json.loads(manifest_path.read_text())
    if manifest["paper_count"] == 0:
        return []
    errors = []
    for c in range(1, manifest["chunk_count"] + 1):
        errors.extend(validate_chunk(date_key, c))
    errors.extend(validate_trend(date_key))
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("date_keys", nargs="+")
    parser.add_argument("--chunk", type=int, default=None)
    args = parser.parse_args()

    all_errors = []
    for dk in args.date_keys:
        if args.chunk is not None:
            errs = validate_chunk(dk, args.chunk)
        else:
            errs = validate_week(dk)
        if errs:
            print(f"[FAIL] {dk}: {len(errs)} error(s)")
            for e in errs[:20]:
                print(f"  - {e}")
            all_errors.extend(errs)
        else:
            print(f"[OK] {dk}")

    sys.exit(1 if all_errors else 0)


if __name__ == "__main__":
    main()
