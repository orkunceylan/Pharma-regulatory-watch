#!/usr/bin/env python3
"""Generate per-team alert digests from collected records.

Usage:
  python collect.py --keyword pharmacovigilance
  python digest.py --subscriptions subscriptions.example.json --out data/digests
Writes Teams/email-ready Markdown + HTML per team and updates a sent-log
so the same item is never alerted twice.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from alerts import (digest_html, digest_markdown, load_sent_log,  # noqa: E402
                    load_subscriptions, match_alerts, save_sent_log)
from pharma_watch import SAMPLE_RECORDS, load_sqlite  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subscriptions", default="subscriptions.example.json")
    parser.add_argument("--db", default="data/pharma_watch.sqlite")
    parser.add_argument("--out", default="data/digests")
    parser.add_argument("--sent-log", default="data/sent_alerts.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="preview without updating the sent-log")
    args = parser.parse_args()

    records = load_sqlite(args.db) or list(SAMPLE_RECORDS)
    sent = load_sent_log(args.sent_log)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    for subscription in load_subscriptions(args.subscriptions):
        matched = match_alerts(records, subscription, already_sent=sent)
        slug = subscription.team.lower().replace(" ", "-").replace("/", "-")
        (out_dir / f"{slug}.md").write_text(
            digest_markdown(subscription, matched, today), encoding="utf-8")
        (out_dir / f"{slug}.html").write_text(
            digest_html(subscription, matched, today), encoding="utf-8")
        print(f"{subscription.team}: {len(matched)} alert(s) "
              f"-> {out_dir / (slug + '.md')}")
        if not args.dry_run:
            sent.update(record.fingerprint for _, record in matched)
    if not args.dry_run:
        save_sent_log(args.sent_log, sent)


if __name__ == "__main__":
    main()
