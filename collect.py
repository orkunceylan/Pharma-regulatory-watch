#!/usr/bin/env python3
"""CLI collector: python collect.py --keyword "pharmacovigilance" --limit 10"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from pharma_watch import SAMPLE_RECORDS, collect, export_csv, save_sqlite  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyword", default="pharmaceutical regulation")
    parser.add_argument("--limit", type=int, default=10, help="per source")
    parser.add_argument("--db", default="data/pharma_watch.sqlite")
    parser.add_argument("--csv", default="data/pharma_watch.csv")
    parser.add_argument("--sample", action="store_true",
                        help="use labelled sample data instead of live APIs")
    args = parser.parse_args()

    if args.sample:
        records, errors = list(SAMPLE_RECORDS), {}
        print("Using labelled SAMPLE data (offline demo).")
    else:
        records, errors = collect(args.keyword, limit=args.limit)
        for source, error in errors.items():
            print(f"WARNING {source}: {error}", file=sys.stderr)
        if not records:
            print("No live records returned; falling back to labelled sample data.")
            records = list(SAMPLE_RECORDS)

    save_sqlite(records, args.db)
    export_csv(records, args.csv)
    by_source = {}
    for record in records:
        by_source[record.source] = by_source.get(record.source, 0) + 1
    print(f"Collected {len(records)} records for {args.keyword!r}: {by_source}")
    print(f"SQLite: {args.db}\nCSV:    {args.csv}")
    for record in records[:5]:
        print(f"- [{record.source}] {record.title[:100]}")


if __name__ == "__main__":
    main()
