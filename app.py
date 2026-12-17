"""Streamlit dashboard: streamlit run app.py"""
import sys
from collections import Counter
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from pharma_watch import SAMPLE_RECORDS, collect, load_sqlite, save_sqlite  # noqa: E402

DB = "data/pharma_watch.sqlite"
st.set_page_config(page_title="Pharma Regulatory Watch", layout="wide")
st.title("Pharma Regulatory Watch")
st.caption("Public pharmaceutical information from official/open APIs. "
           "Sample portfolio project by Orkun Ceylan — not a production system.")

keyword = st.sidebar.text_input("Keyword", "pharmaceutical regulation")
limit = st.sidebar.slider("Results per source", 3, 25, 10)
if st.sidebar.button("Collect live data"):
    with st.spinner("Collecting from PubMed, ClinicalTrials.gov and openFDA…"):
        records, errors = collect(keyword, limit=limit)
    for source, error in errors.items():
        st.sidebar.warning(f"{source}: {error}")
    if records:
        save_sqlite(records, DB)
        st.sidebar.success(f"Collected {len(records)} live records.")
    else:
        st.sidebar.error("No live records; showing sample data.")

records = load_sqlite(DB) or list(SAMPLE_RECORDS)
if all(r.origin == "sample" for r in records):
    st.info("Showing clearly labelled SAMPLE data. Run a live collection to replace it.")

sources = sorted({r.source for r in records})
topics = sorted({t for r in records for t in r.topics})
chosen_sources = st.sidebar.multiselect("Sources", sources, default=sources)
chosen_topics = st.sidebar.multiselect("Topics", topics, default=topics)
search = st.sidebar.text_input("Filter text", "").lower()

visible = [r for r in records
           if r.source in chosen_sources
           and set(r.topics) & set(chosen_topics)
           and (search in r.title.lower() or search in r.summary.lower())]

col1, col2, col3 = st.columns(3)
col1.metric("Records shown", len(visible))
col2.metric("Sources", len({r.source for r in visible}))
col3.metric("Live records", sum(r.origin == "live" for r in visible))
st.bar_chart(Counter(r.source for r in visible))

for record in visible:
    with st.expander(f"[{record.source}] {record.title}"):
        st.write(record.summary or "No summary available.")
        st.caption(f"Published: {record.published or 'not stated'} · "
                   f"Topics: {', '.join(record.topics)} · Origin: {record.origin}")
        st.markdown(f"[Open source]({record.url})")

csv_text = "title,source,published,topics,url\n" + "\n".join(
    '"' + '","'.join([r.title.replace('"', "'"), r.source, r.published,
                      "; ".join(r.topics), r.url]) + '"'
    for r in visible)
st.download_button("Download filtered CSV", csv_text,
                   file_name="pharma_regulatory_watch.csv", mime="text/csv")

st.header("Alert digest preview")
st.caption("Teams subscribe to topics/keywords; only new, relevant items alert. "
           "Acknowledgement and relevance feedback tune future digests.")
from alerts import Subscription, digest_markdown, match_alerts  # noqa: E402
team = st.selectbox("Team subscription", ["Regulatory Affairs", "Pharmacovigilance",
                                           "Medical / Clinical", "Quality / Manufacturing"])
presets = {
    "Regulatory Affairs": Subscription(team, ["Regulatory", "Manufacturing / GMP"],
                                       ["guideline", "GMP"], min_priority=4),
    "Pharmacovigilance": Subscription(team, ["Safety"], ["recall", "adverse"],
                                      min_priority=4),
    "Medical / Clinical": Subscription(team, ["Clinical trials", "Research"],
                                       ["phase", "oncology"], min_priority=3),
    "Quality / Manufacturing": Subscription(team, ["Manufacturing / GMP", "Safety"],
                                            ["GMP", "shortage", "recall"], min_priority=4),
}
matched = match_alerts(records, presets[team])
st.markdown(digest_markdown(presets[team], matched, "preview"))
st.download_button("Download digest (Markdown, Teams/email-ready)",
                   digest_markdown(presets[team], matched, "preview"),
                   file_name="pharma_digest.md", mime="text/markdown")
