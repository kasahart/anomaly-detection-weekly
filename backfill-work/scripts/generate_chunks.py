#!/usr/bin/env python3
"""
Deterministically regenerate compact 8-paper chunks and manifest.json from raw/*.json.
No network requests are made.
"""
import json
from pathlib import Path

WORK_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = WORK_ROOT / "raw"
CHUNKS_DIR = WORK_ROOT / "chunks"
CHUNK_SIZE = 8


def write_chunks(date_key: str, papers: list[dict]) -> int:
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
    return total_chunks


def main() -> None:
    raw_files = sorted(RAW_DIR.glob("*.json"))
    total_papers = 0
    total_chunks = 0
    for path in raw_files:
        papers = json.loads(path.read_text())
        total_papers += len(papers)
        total_chunks += write_chunks(path.stem, papers)
    print(f"Generated {total_chunks} chunks across {len(raw_files)} weeks ({total_papers} papers).")


if __name__ == "__main__":
    main()
