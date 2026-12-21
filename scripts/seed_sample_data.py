"""Safe, idempotent CLI to seed realistic starter client/project records into BriefReady.

Usage:
    .\backend\.venv\Scripts\python.exe scripts\seed_sample_data.py
    .\backend\.venv\Scripts\python.exe scripts\seed_sample_data.py --if-empty
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.db.session import SessionLocal, init_db
from app.services import sample_seed


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed realistic initial records for BriefReady.")
    parser.add_argument(
        "--if-empty",
        action="store_true",
        help="Only seed if the workspace currently has zero clients and zero projects.",
    )
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        if args.if_empty:
            result = sample_seed.seed_if_empty(db)
        else:
            result = sample_seed.seed_sample_records(db)
        print("Seed result:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
