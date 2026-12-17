import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from pharma_watch import Record, dedupe, export_csv, load_sqlite, normalise_text, save_sqlite, tag_topics  # noqa: E402


def test_normalise_text():
    assert normalise_text("  a\n b\t c ") == "a b c"


def test_tag_topics():
    assert "Safety" in tag_topics("Drug recall and adverse events")
    assert "Clinical trials" in tag_topics("Phase 3 clinical trial results")
    assert tag_topics("Unrelated headline") == ["General"]


def test_dedupe_same_title_same_source():
    a = Record("Same Title!", "PubMed", "https://example.org/1")
    b = Record("same title", "PubMed", "https://example.org/2")
    c = Record("same title", "openFDA recalls", "https://example.org/3")
    assert len(dedupe([a, b, c])) == 2


def test_sqlite_roundtrip_and_csv(tmp_path):
    records = [Record("Trial update", "PubMed", "https://example.org",
                      "2026-12-01", "Summary", ["Research"], "live")]
    db = tmp_path / "test.sqlite"
    assert save_sqlite(records, db) == 1
    loaded = load_sqlite(db)
    assert loaded[0].title == "Trial update"
    assert loaded[0].topics == ["Research"]
    csv_path = export_csv(records, tmp_path / "out.csv")
    assert "Trial update" in Path(csv_path).read_text(encoding="utf-8")
