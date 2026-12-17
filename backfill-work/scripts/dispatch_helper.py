#!/usr/bin/env python3
"""Helper to track week assignments across Hydrogen subagents without duplicates."""
import json
import sys
from pathlib import Path

SCRATCH = Path(__file__).resolve().parent.parent
STATE_FILE = SCRATCH / "assignments.json"


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def main():
    state = load_state()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"

    raw_weeks = sorted(p.stem for p in (SCRATCH / "raw").glob("*.json"))
    done_weeks = sorted(
        p.name
        for p in (SCRATCH / "analyzed").iterdir()
        if p.is_dir() and (p / "trend.json").exists()
    ) if (SCRATCH / "analyzed").exists() else []
    done_set = set(done_weeks)

    if cmd == "init":
        save_state(state)
        print(f"Initialized {len(state)} assignments.")
    elif cmd == "reset":
        # Clear any in-progress assignments for weeks that do not yet have trend.json
        cleaned = {k: v for k, v in state.items() if k in done_set}
        save_state(cleaned)
        print(f"Reset assignments; kept {len(cleaned)} completed weeks.")
    elif cmd == "claim":
        # claim <worker_id> <count>
        worker_id = sys.argv[2]
        count = int(sys.argv[3])
        ready_unassigned = [
            dk for dk in raw_weeks
            if dk not in state and dk not in done_set and (SCRATCH / "chunks" / dk / "manifest.json").exists()
        ]
        chosen = ready_unassigned[:count]
        for dk in chosen:
            state[dk] = worker_id
        save_state(state)
        print(json.dumps(chosen))
    elif cmd == "status":
        unassigned = [dk for dk in raw_weeks if dk not in state and dk not in done_set]
        in_prog = [dk for dk in state if dk not in done_set]
        print(
            f"Fetched: {len(raw_weeks)}/{len(raw_weeks)} | Done: {len(done_weeks)}/{len(raw_weeks)} | "
            f"In-progress: {len(in_prog)} | Ready unassigned: {len(unassigned)}"
        )
        if unassigned:
            print("Next unassigned:", " ".join(unassigned[:15]))


if __name__ == "__main__":
    main()
