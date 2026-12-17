"""Subscriptions, alert rules and digest generation.

Design goal: employees get a short, relevant digest — not a firehose.
- Teams subscribe to topics/keywords/sources with a priority threshold.
- Alert rules score each new record; only matches above threshold alert.
- Deduplication by record fingerprint + a sent-log prevents repeat alerts.
- Every digest item carries an acknowledgement/feedback prompt so the
  information service can learn what was useful (human in the loop).
"""
from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from pathlib import Path

SOURCE_PRIORITY = {
    "EMA": 3, "openFDA recalls": 3, "Fimea": 3,
    "ClinicalTrials.gov": 2, "PubMed": 1, "Sample data": 0,
}
URGENT_WORDS = ["recall", "safety", "shortage", "suspension", "withdrawal",
                "urgent", "restriction"]


@dataclass
class Subscription:
    team: str
    topics: list = field(default_factory=list)
    keywords: list = field(default_factory=list)
    sources: list = field(default_factory=list)  # empty = all
    min_priority: int = 2
    cadence: str = "daily"  # daily | weekly
    channel: str = "Teams"  # Teams | email


def load_subscriptions(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Subscription(**item) for item in data["subscriptions"]]


def score_record(record, subscription) -> int:
    """0 = no alert. Higher = more urgent/relevant for this team."""
    text = f"{record.title} {record.summary}".lower()
    if subscription.sources and record.source not in subscription.sources:
        return 0
    score = SOURCE_PRIORITY.get(record.source, 1)
    if set(record.topics) & set(subscription.topics):
        score += 2
    if any(keyword.lower() in text for keyword in subscription.keywords):
        score += 2
    if any(word in text for word in URGENT_WORDS):
        score += 2
    if subscription.topics and not (set(record.topics) & set(subscription.topics)) \
            and not any(k.lower() in text for k in subscription.keywords):
        return 0
    return score


def match_alerts(records, subscription, already_sent=None):
    """New, relevant records for one team, highest priority first."""
    already_sent = already_sent or set()
    matched = []
    for record in records:
        if record.fingerprint in already_sent:
            continue
        score = score_record(record, subscription)
        if score >= subscription.min_priority:
            matched.append((score, record))
    return sorted(matched, key=lambda pair: -pair[0])


def priority_label(score: int) -> str:
    return "High" if score >= 6 else "Normal" if score >= 4 else "For awareness"


def digest_markdown(subscription, matched, date_label="today") -> str:
    lines = [f"# Pharma updates for {subscription.team} — {date_label}",
             "",
             f"{len(matched)} new item(s) matched your subscription "
             f"({', '.join(subscription.topics) or 'all topics'}). "
             "Please acknowledge items you act on, and tell us if an item "
             "was not relevant — that feedback tunes future alerts.", ""]
    if not matched:
        lines.append("No new relevant updates. Nothing needs your attention.")
    for score, record in matched:
        lines += [f"## [{priority_label(score)}] {record.title}",
                  f"Source: {record.source} · Published: {record.published or 'not stated'}"
                  f" · Topics: {', '.join(record.topics)}",
                  "", record.summary[:300] or "See source for details.", "",
                  f"Source link: {record.url}",
                  "Action: ☐ Acknowledged  ☐ Relevant  ☐ Not relevant  "
                  "☐ Needs follow-up", ""]
    lines.append("— Pharma Regulatory Watch (sample). "
                 "Always verify against the official source before acting.")
    return "\n".join(lines)


def digest_html(subscription, matched, date_label="today") -> str:
    items = "".join(
        f"<li><strong>[{priority_label(score)}]</strong> "
        f"<a href='{html.escape(record.url)}'>{html.escape(record.title)}</a>"
        f" — {html.escape(record.source)}, {html.escape(record.published or '')}"
        f"<br>{html.escape(record.summary[:240])}</li>"
        for score, record in matched) or "<li>No new relevant updates.</li>"
    return (f"<h1>Pharma updates for {html.escape(subscription.team)} — "
            f"{html.escape(date_label)}</h1><ul>{items}</ul>"
            "<p>Please acknowledge items you act on and flag anything not "
            "relevant. Verify against the official source before acting.</p>")


def load_sent_log(path):
    path = Path(path)
    if not path.exists():
        return set()
    return set(json.loads(path.read_text(encoding="utf-8")))


def save_sent_log(path, fingerprints):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(sorted(fingerprints), indent=1),
                          encoding="utf-8")
