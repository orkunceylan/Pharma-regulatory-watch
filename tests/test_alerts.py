import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from alerts import Subscription, digest_html, digest_markdown, match_alerts, score_record  # noqa: E402
from pharma_watch import Record  # noqa: E402

SUB = Subscription(team="Pharmacovigilance", topics=["Safety"],
                   keywords=["recall"], min_priority=4)
RECALL = Record("Drug recall: safety notice", "openFDA recalls",
                "https://example.org", "2026-12-01", "Recall due to safety risk",
                ["Safety"], "live")
OTHER = Record("Botany study", "PubMed", "https://example.org/2",
               "2026-12-01", "Plants", ["Research"], "live")


def test_relevant_scores_higher_than_irrelevant():
    assert score_record(RECALL, SUB) >= 6
    assert score_record(OTHER, SUB) == 0


def test_match_alerts_dedupes_sent():
    assert len(match_alerts([RECALL, OTHER], SUB)) == 1
    assert match_alerts([RECALL], SUB, already_sent={RECALL.fingerprint}) == []


def test_digest_contains_acknowledgement_and_source():
    matched = match_alerts([RECALL], SUB)
    md = digest_markdown(SUB, matched, "2026-12-17")
    assert "Acknowledged" in md and "openFDA recalls" in md
    assert "Drug recall" in digest_html(SUB, matched, "2026-12-17")
    assert "No new relevant updates" in digest_markdown(SUB, [], "2026-12-17")
