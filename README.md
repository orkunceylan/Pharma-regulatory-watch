# Pharma Regulatory Watch

A sample information-monitoring tool by **Orkun Ceylan**, built to show how an
information specialist can turn scattered public pharmaceutical sources into a
short, relevant, regular update for employees — instead of everyone checking
dozens of authority websites by hand.

> Honest scope: this is a portfolio/interview sample using public data only.
> It is not a production system, has no users, and contains no company or
> confidential information. Always verify against the official source.

## Why this is relevant to an Information Specialist role

Orion is a Finnish pharmaceutical company (human and veterinary medicines,
APIs via Fermion, manufacturing and R&D largely in Finland, products sold
globally, core R&D areas including oncology and pain). A company like that
lives under several regulators at once: Fimea in Finland, EMA in the EU, and
FDA and other authorities in export markets. Employees in regulatory affairs,
pharmacovigilance, quality/manufacturing and medical/clinical teams each need
different slices of the same external information, on a regular cadence, with
a clear "so what" and a link back to the official source.

This sample demonstrates that workflow end to end: source selection →
collection → deduplication/tagging → team subscriptions → alert rules →
digest communication → acknowledgement/feedback.

## Source relevance matrix

Live collectors are only built where a reliable public API/RSS exists.
Everything else is in the monitored source catalogue: checked on a defined
cadence by a human/information service, and automated only when a stable
official feed is confirmed. No scraping of sites that do not offer it.

| Source | Why it matters for Orion-type work | Status in this sample |
|---|---|---|
| EMA (news + scientific guidelines RSS) | EU authorisations, CHMP/PRAC outcomes, guidelines, ePI — core for EU regulatory affairs | **Live collector** (official RSS) |
| FDA / openFDA (drug enforcement/recalls) | US market, FDA-inspected API/manufacturing sites, recall and quality signals | **Live collector** (openFDA API) |
| PubMed (NCBI E-utilities) | Literature surveillance for medical, safety and clinical teams | **Live collector** (official API) |
| ClinicalTrials.gov | Competitor/therapy-area trial landscape, oncology/pain/respiratory | **Live collector** (official API) |
| Fimea (Finnish Medicines Agency) | Finnish regulator: inspections, shortages, national guidance; Orion products appear in shortage listings | Catalogue — RSS exists on Fimea news pages; add collector after confirming feed URL/stability |
| EU Clinical Trials Register / CTIS | EU trial authorisations and results | Catalogue — public portal, no simple stable public API assumed |
| EudraGMDP | GMP/GDP certificates and non-compliance reports for manufacturing quality | Catalogue — portal checks; automate only via official access |
| EDQM / European Pharmacopoeia | CEPs and pharmacopoeial standards relevant to APIs (Fermion) | Catalogue — subscription/portal source |
| ICH | Harmonised guidelines (quality, safety, efficacy) that become EU/US expectations | Catalogue — guideline watch, low frequency, high impact |
| PIC/S | GMP inspection harmonisation, Annex guidance | Catalogue — document watch |
| MHRA (UK) | UK market and former EU-aligned guidance | Catalogue — GOV.UK feeds possible |
| Health Canada / TGA (Australia) | Export-market regulators | Catalogue — add if product footprint requires |

## Alerting and communication design

Collecting is only half the job. The other half is communication that
employees actually read:

- **Team subscriptions** (`subscriptions.example.json`): Regulatory Affairs,
  Pharmacovigilance, Medical/Clinical and Quality/Manufacturing each subscribe
  to topics, keywords and sources, with daily/weekly cadence and a
  Teams or email channel.
- **Alert rules** (`src/alerts.py`): source priority (EMA/Fimea/recalls rank
  highest), topic and keyword matching, urgent-word boost (recall, shortage,
  suspension…). Only records above the team's threshold alert.
- **No spam**: deduplication by fingerprint plus a sent-log means the same
  item is never alerted twice. The first digest is the largest; after that,
  only genuinely new items appear.
- **Digest format**: short Markdown (Teams-ready) and HTML (email-ready),
  grouped by priority, each item with source, date, topics, summary and the
  official link.
- **Acknowledgement/feedback loop**: every item asks
  ☐ Acknowledged ☐ Relevant ☐ Not relevant ☐ Needs follow-up.
  That feedback is how an information service proves value and tunes
  subscriptions — and how a human stays accountable for interpretation.
- **Escalation path (roadmap)**: high-priority safety/shortage items would
  bypass the digest and go immediately to the accountable team, with the
  digest as the audit trail.

## Architecture

```mermaid
flowchart LR
    A[EMA RSS] --> E[Collector<br/>collect.py]
    B[openFDA API] --> E
    C[PubMed API] --> E
    D[ClinicalTrials.gov API] --> E
    E --> F[Dedupe + topic tagging]
    F --> G[(SQLite)]
    G --> H[Streamlit dashboard<br/>app.py]
    G --> I[Alert rules + subscriptions<br/>src/alerts.py]
    I --> J[Daily/weekly digest<br/>Markdown for Teams, HTML for email]
    J --> K[Employee acknowledgement<br/>and relevance feedback]
    K --> I
    L[Source catalogue:<br/>Fimea, CTIS, EudraGMDP, EDQM,<br/>ICH, PIC/S, MHRA, Health Canada, TGA] -. human-checked cadence .-> F
```

APIs/RSS are used instead of scraping because they are official, stable,
legal to reuse, and structured — the same judgement an information specialist
applies when choosing between a subscription database, an authority feed and
manual checking.

## Run it

```bash
python collect.py --keyword "pharmacovigilance" --limit 5   # live collection
python collect.py --sample                                  # offline demo data
python digest.py --dry-run                                  # per-team digests
pip install -r requirements.txt
streamlit run app.py                                        # dashboard + alert preview
python -m pytest tests -q                                   # tests
```

GitHub Actions (`.github/workflows/collect.yml`) runs collection on weekday
mornings and on demand, uploading the CSV as an artifact. No secrets are
needed because all sources are public.

## Screenshots

![Collection preview](docs/collection-preview.png)

![Alert digest preview](docs/alert-digest-preview.png)

Demo video: `docs/pharma-regulatory-watch-demo.mp4` (85 seconds, captioned slides). Spoken scripts: `docs/demo-script.md`.

## Limitations

- Keyword/topic tagging is deliberately simple and transparent; it will miss
  nuance a human reviewer would catch.
- openFDA recall search is broad; product-specific monitoring needs curated
  product/INN lists per team.
- Catalogue sources are not automated in this sample, by design (see matrix).
- No AI summarisation yet: summaries are source text, so nothing is invented.

## Roadmap

1. Confirm Fimea RSS and add it as a live collector; add MHRA GOV.UK feed.
2. Product/INN watchlists per team, with shortage and safety escalation.
3. Teams/email delivery via approved company channels, with acknowledgement
   stored back into the database.
4. AI-assisted summarisation and translation (FI/EN) with mandatory human
   review before sending — drafting help, never the accountable source.
5. Access control, audit log and retention rules for a regulated environment.
6. Feedback analytics: which alerts were acted on, per team, to prove value.

## Responsible use

Public sources only. Respect each source's terms and rate limits. This tool
supports professional information work; it does not replace regulatory,
medical or quality judgement, and it must never be used for patient advice.

Author: Orkun Ceylan — Digital Transformation Manager.
Built as an interview sample for information-specialist work.
