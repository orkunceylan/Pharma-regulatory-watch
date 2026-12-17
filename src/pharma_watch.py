"""Pharma Regulatory Watch — collect public pharmaceutical information.

Sources are official/open APIs only (no scraping):
- PubMed E-utilities (NCBI)
- ClinicalTrials.gov API v2
- openFDA drug enforcement reports (recalls)

Author: Orkun Ceylan. Sample/portfolio project; not a production system.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

USER_AGENT = "PharmaRegulatoryWatch/0.1 (portfolio sample; contact via GitHub)"

TOPIC_KEYWORDS = {
    "Regulatory": ["fda", "ema", "guidance", "regulation", "approval", "label"],
    "Safety": ["adverse", "safety", "pharmacovigilance", "recall", "risk"],
    "Clinical trials": ["trial", "clinical", "phase", "randomised", "randomized"],
    "Manufacturing / GMP": ["gmp", "manufacturing", "quality", "inspection"],
    "Research": ["study", "efficacy", "treatment", "therapy", "patient"],
}


@dataclass
class Record:
    title: str
    source: str
    url: str
    published: str = ""
    summary: str = ""
    topics: list = field(default_factory=list)
    origin: str = "live"  # "live" or "sample"
    collected_at: str = ""

    @property
    def fingerprint(self) -> str:
        key = re.sub(r"\W+", " ", self.title.lower()).strip()
        return hashlib.sha256(f"{self.source}|{key}".encode()).hexdigest()[:16]


def normalise_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def tag_topics(title: str, summary: str = "") -> list:
    haystack = f"{title} {summary}".lower()
    return [topic for topic, words in TOPIC_KEYWORDS.items()
            if any(word in haystack for word in words)] or ["General"]


def dedupe(records):
    seen, out = set(), []
    for record in records:
        if record.fingerprint not in seen:
            seen.add(record.fingerprint)
            out.append(record)
    return out


def _get_json(url: str, timeout: int = 20):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_text(url: str, timeout: int = 20) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_pubmed(keyword: str, limit: int = 10):
    term = urllib.parse.quote_plus(keyword)
    search = _get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=pubmed&term={term}&retmax={limit}&retmode=json&sort=date")
    ids = search.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    xml = _get_text(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        f"?db=pubmed&id={','.join(ids)}&retmode=xml")
    root = ET.fromstring(xml)
    records = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//PMID", default="")
        title = normalise_text("".join(article.find(".//ArticleTitle").itertext())) \
            if article.find(".//ArticleTitle") is not None else ""
        abstract = normalise_text(" ".join(
            "".join(node.itertext()) for node in article.findall(".//AbstractText")))
        year = article.findtext(".//PubDate/Year", default="")
        month = article.findtext(".//PubDate/Month", default="")
        if title:
            records.append(Record(
                title=title, source="PubMed",
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                published=f"{year}-{month}".strip("-"),
                summary=abstract[:600],
                topics=tag_topics(title, abstract)))
    return records


def fetch_clinical_trials(keyword: str, limit: int = 10):
    query = urllib.parse.quote_plus(keyword)
    data = _get_json(
        "https://clinicaltrials.gov/api/v2/studies"
        f"?query.term={query}&pageSize={limit}&format=json")
    records = []
    for study in data.get("studies", []):
        protocol = study.get("protocolSection", {})
        ident = protocol.get("identificationModule", {})
        status = protocol.get("statusModule", {})
        description = protocol.get("descriptionModule", {})
        title = normalise_text(ident.get("officialTitle") or ident.get("briefTitle", ""))
        nct = ident.get("nctId", "")
        summary = normalise_text(description.get("briefSummary", ""))[:600]
        if title:
            records.append(Record(
                title=title, source="ClinicalTrials.gov",
                url=f"https://clinicaltrials.gov/study/{nct}",
                published=status.get("startDateStruct", {}).get("date", ""),
                summary=summary, topics=tag_topics(title, summary)))
    return records


def fetch_openfda_recalls(keyword: str, limit: int = 10):
    # openFDA enforcement reports; search product description / reason.
    search = urllib.parse.quote_plus(f'product_description:"{keyword}"')
    try:
        data = _get_json(
            "https://api.fda.gov/drug/enforcement.json"
            f"?search={search}&limit={limit}")
    except Exception:
        data = _get_json(
            f"https://api.fda.gov/drug/enforcement.json?limit={limit}")
    records = []
    for item in data.get("results", []):
        title = normalise_text(
            f"Recall: {item.get('product_description', 'drug product')[:120]}")
        summary = normalise_text(item.get("reason_for_recall", ""))[:600]
        raw_date = item.get("report_date", "")
        published = (f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
                     if len(raw_date) == 8 else raw_date)
        records.append(Record(
            title=title, source="openFDA recalls",
            url="https://www.accessdata.fda.gov/scripts/ires/",
            published=published, summary=summary,
            topics=tag_topics(title, summary + " recall safety")))
    return records



def fetch_ema_rss(keyword: str, limit: int = 10):
    """EMA official RSS feeds (news + scientific guidelines), keyword-filtered."""
    records = []
    for feed in ("https://www.ema.europa.eu/en/news.xml",
                 "https://www.ema.europa.eu/en/scientific-guidelines.xml"):
        root = ET.fromstring(_get_text(feed))
        for item in root.findall(".//item"):
            title = normalise_text(item.findtext("title", default=""))
            summary = normalise_text(re.sub(r"<[^>]+>", " ", item.findtext("description", default="")))[:600]
            if keyword and keyword.lower() not in f"{title} {summary}".lower() \
                    and not any(w in f"{title} {summary}".lower() for w in keyword.lower().split()):
                continue
            if title:
                records.append(Record(title=title, source="EMA",
                    url=item.findtext("link", default="https://www.ema.europa.eu/en"),
                    published=(item.findtext("pubDate", default="") or "")[:25],
                    summary=summary, topics=tag_topics(title, summary)))
    return dedupe(records)[:limit]

FETCHERS = {
    "EMA": fetch_ema_rss,
    "PubMed": fetch_pubmed,
    "ClinicalTrials.gov": fetch_clinical_trials,
    "openFDA recalls": fetch_openfda_recalls,
}


def collect(keyword: str, limit: int = 10, sources=None):
    """Collect live records; per-source failures are reported, not fatal."""
    records, errors = [], {}
    for name in (sources or list(FETCHERS)):
        try:
            records.extend(FETCHERS[name](keyword, limit=limit))
        except Exception as exc:  # network, rate limit, API change
            errors[name] = f"{type(exc).__name__}: {exc}"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for record in records:
        record.collected_at = now
    return dedupe(records), errors


SAMPLE_RECORDS = [
    Record("Sample: regulatory guidance update for pharmaceutical quality systems",
           "Sample data", "https://www.ema.europa.eu/en", "2026-12-01",
           "Illustrative sample record shown when live APIs are unavailable. "
           "Not a real publication.", ["Regulatory", "Manufacturing / GMP"], "sample"),
    Record("Sample: clinical trial of a new treatment in patients with chronic disease",
           "Sample data", "https://clinicaltrials.gov/", "2026-11-20",
           "Illustrative sample record for offline demonstration.",
           ["Clinical trials", "Research"], "sample"),
    Record("Sample: drug recall notice and safety communication",
           "Sample data", "https://www.fda.gov/drugs", "2026-11-15",
           "Illustrative sample record for offline demonstration.",
           ["Safety", "Regulatory"], "sample"),
]


def save_sqlite(records, db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS records ("
            "fingerprint TEXT PRIMARY KEY, title TEXT, source TEXT, url TEXT,"
            " published TEXT, summary TEXT, topics TEXT, origin TEXT,"
            " collected_at TEXT)")
        conn.executemany(
            "INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?,?,?)",
            [(r.fingerprint, r.title, r.source, r.url, r.published, r.summary,
              json.dumps(r.topics), r.origin, r.collected_at) for r in records])
    return len(records)


def load_sqlite(db_path):
    if not Path(db_path).exists():
        return []
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT title, source, url, published, summary, topics, origin,"
            " collected_at FROM records ORDER BY published DESC").fetchall()
    return [Record(title=r[0], source=r[1], url=r[2], published=r[3],
                   summary=r[4], topics=json.loads(r[5] or "[]"),
                   origin=r[6], collected_at=r[7]) for r in rows]


def export_csv(records, csv_path):
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "title", "source", "published", "topics", "url", "summary", "origin"])
        writer.writeheader()
        for record in records:
            row = asdict(record)
            row["topics"] = "; ".join(record.topics)
            writer.writerow({key: row[key] for key in writer.fieldnames})
    return str(csv_path)
