# Tech Advocacy Radar

An open-source civic intelligence platform for monitoring digital rights, privacy regulation, and AI governance in Italy and Europe.

---

## Overview

Tech Advocacy Radar aggregates and semantically analyses public-interest documents from institutional regulators, civil society organisations, and news sources. It transforms heterogeneous raw text into a structured, queryable knowledge base and presents the results through an interactive dashboard designed for journalists, researchers, policy professionals, and activists.

The system monitors about 50 sources every day (institutions, NGOs, authoritative press, professional commentary), translates English, German and French feeds into Italian locally, and presents them in 12 sections: word search, relevant news, open EU consultations, NGO campaigns, research papers, unverified early signals, geography, network map, positioning map, theme trends, emerging topics and method. A static HTML export is available for sharing.

---

## Architecture

```
tech_advocacy_italia/
│
├── scrapers/                  ← Data ingestion layer (12 independent scrapers)
│   ├── comune.py              ← shared code: feed download (timeout, retries, snapshot on failure), document schema, saving
│   ├── scraper_gpdp.py        ← Italian Data Protection Authority (web scraper)
│   ├── scraper_ong.py         ← 15 civil society organisations (RSS feeds)
│   ├── scraper_rss_eu.py      ← European regulators: EDPB, EDPS, CNIL (AEPD, ICO currently unmonitored — no working feed, see FONTI_AGGIUNTIVE.md)
│   ├── scraper_agcom.py       ← AGCOM communications authority (RSS)
│   ├── scraper_tech_news.py   ← Agenda Digitale, Cybersecurity360 (relevance-filtered)
│   ├── scraper_eu_parl.py     ← European Parliament press releases (RSS, relevance-filtered)
│   ├── scraper_gazzetta_ufficiale.py ← Italian Gazzetta Ufficiale, series SG/S1/S2 (RSS, relevance-filtered)
│   ├── scraper_curia.py       ← EU Court of Justice (CJEU) press releases (RSS, relevance-filtered)
│   ├── scraper_feeds.py       ← Generic config-driven RSS (blogs, newsletters, extra institutions) — sources defined in data/utils/feeds.csv, one row per feed
│   ├── scraper_ricerca.py     ← recent research papers on digital rights (OpenAlex API), and which ones name a monitored NGO
│   ├── scraper_segnali.py     ← early signals: a few people listed in data/utils/segnali.csv (RSS or Bluesky public API)
│   └── scraper_dati_aperti.py ← searchable institutional archives: open EU consultations (with a daily check of deadlines and early closures), EUR-Lex, Italian bills (Senate open data)
│   # planned: scraper_gdpr_fines.py — structured GDPR sanctions layer (GDPRhub / enforcementtracker)
│
├── nlp/                       ← NLP processing layer
│   ├── text_analysis.py       ← spaCy NER, TF-IDF, geography, themes (main pipeline)
│   ├── allarme.py             ← urgency score 1–5: rules that add up points, with the reasons
│   ├── fatti.py               ← links news items about the same event, across sources
│   ├── geografia.py           ← places cited in a text, by area
│   ├── posizionamento.py      ← position of an article on the two axes of the NGO map
│   ├── rilevanza.py           ← discard rules and excluded sources, with the reason
│   ├── valuta_urgenza.py      ← compares urgency and discards with the hand-made labels
│   ├── ricerca.py             ← themes of the papers and their links to the NGOs, with the reason
│   ├── segnali.py             ← themes of the signals, and the news item about the same event
│   ├── theme_matching.py      ← theme registry (macro-themes + sub-themes) and hybrid theme tagging
│   ├── topic_discovery.py     ← BERTopic discovery layer, compares topics with the theme registry (offline)
│   ├── valuta_temi.py         ← theme-threshold calibration and gold-set evaluation (P/R/F1)
│   └── prepara_gold.py        ← generates the stratified gold-set annotation worksheet
│
├── app/
│   ├── dashboard.py           ← Streamlit site: home page, top menu, 12 sections, operator tools
│   ├── export_html.py         ← static HTML export of the dashboard (for beta testers)
│   ├── consultazioni.py       ← open EU consultations by deadline: changed dates, early closures, dates read in the text
│   ├── cerca.py               ← word search over the news (rules, equivalents, highlighted excerpts)
│   ├── font/                  ← typefaces embedded in the export (OFL licence), so opening it does not contact Google
│   ├── viste.py               ← section content as target-neutral blocks, shared by dashboard and export
│   ├── mappa_ricerca.js/.css  ← interactive NGO–paper map, shared by dashboard (editable) and export (read-only)
│   ├── mappa_radar.js/.css    ← Network and Posizionamento maps (canvas), shared by dashboard and export
│   ├── grafici.py             ← Plotly figures and data for the maps
│   ├── dati.py                ← data loading and preparation (no Streamlit dependency)
│   ├── tema.py                ← design system: colour tokens, fonts, menu sections, Plotly template
│   ├── componenti.css         ← look of the components, shared by dashboard and export
│   └── streamlit.css          ← adapts Streamlit's own widgets, top bar and mobile menu
│
├── data/
│   ├── raw/                   ← Append-only raw CSV files (git-ignored)
│   ├── processed/             ← NLP-enriched CSV + SQLite database (git-ignored)
│   └── utils/                 ← config (tracked): nlp_blacklist.csv, feeds.csv (RSS registry), segnali.csv (people followed as signals), temi.csv (theme registry), equivalenti.csv (search equivalents),
│                                 temi_gold_worksheet.csv + GOLD_ISTRUZIONI.md (theme gold set and labeling guide),
│                                 etichette_2026-12*.csv (188 news items rated by hand: urgency and themes)
│                                 posizionamento_giudizi.csv (101 NGO articles judged legal/technical/other by Claude)
│
├── utils/
│   ├── archivio.py            ← append-only merge with the private archive
│   └── traduzione.py          ← local EN/DE/FR → IT translation (Opus-MT)
├── tests/                     ← pytest: scrapers, archive, translation, labels, urgency, same event, papers, consultations, search, maps, signals
├── run_pipeline.py            ← Single-command full pipeline execution
└── requirements.txt
```

---

## Data Flow

```
GPDP (web)         →  gpdp_sample.csv               ─┐
15 NGO RSS feeds   →  ong_sample.csv                 │
EU regulators      →  rss_eu_sample.csv              │
AGCOM RSS          →  agcom_sample.csv               ├─→ text_analysis.py → *_analyzed.csv → SQLite
2 Tech outlets     →  tech_news_sample.csv           │         ↑
EU Parliament      →  eu_parl_sample.csv             │  human-in-the-loop corrections
Gazzetta Ufficiale →  gazzetta_ufficiale_sample.csv  │  (dashboard feedback interface)
CJEU               →  cjeu_sample.csv                │
EU consultations   →  consultazioni_ue_sample.csv    │
EUR-Lex            →  eurlex_sample.csv              │
Italian bills      →  senato_sample.csv              │
Blogs/newsletters  →  feeds_sample.csv              ─┘  (config-driven, data/utils/feeds.csv)

OpenAlex papers    →  ricerca_sample.csv → ricerca.py → ricerca_articoli.csv → dashboard tab Ricerca e ONG (kept apart from the news)
People (signals)   →  segnali_sample.csv → segnali.py → segnali.csv → dashboard tab Segnali (kept apart from the news)

# planned: GDPRhub → gdpr_fines_sample.csv (structured sanctions layer, under development)
```

All sources share a unified schema. Raw files are append-only — records are never deleted. The archive keeps one row per address and content (SHA-256 hash), so a changed text is added as a new version; the analysis uses the latest version of each address.

---

## NLP Pipeline

Each document is processed through the following stages:

1. **Text cleaning** — HTML removal, URL stripping, domain-specific blacklist filtering
2. **Named Entity Recognition** — spaCy `it_core_news_md`, categories: Organisation, Person, Location
3. **TF-IDF keyword extraction** — corpus-wide vectorisation (scikit-learn), top keywords per document; stop words cover both Italian and English since some monitored NGOs (EFF, noyb, etc.) publish in English
4. **Geographic classification** — rule-based: for institutions, the area of the issuing body; for NGOs, press and feeds, the area cited most in the text (whole words), falling back to the area of the source
5. **Deduplication** — one document per URL (latest version, translated if available). Similar but distinct acts are kept. Entities within a document are merged with `SequenceMatcher` at threshold 0.85
6. **Thematic tagging (hybrid)** — specific themes are looked for only in the title and the first 300 characters, with the names of institutions masked ("Garante Privacy"); a term mentioned further on only gives the umbrella theme. Each document is tagged using a curated lexicon (`data/utils/temi.csv`): an **exact** match at the start of a word (deterministic: `sorveglian` finds "sorveglianza", `fined` does not match "undefined"; acronyms written in UPPERCASE, such as `AI` or `NIS2`, match only as whole words) plus a **semantic** embedding match (sentence-transformers cosine ≥ threshold) that recovers synonyms, paraphrases, and other languages the literal match misses. Method (`esatto`/`semantico`/`da_sottotema`/`tema_ampio`), score, and matched seed term are stored per tag so the classification stays auditable. Themes are organised in two levels (macro-themes and sub-themes) — see [Themes and Sub-themes](#themes-and-sub-themes)
7. **Urgency 1–5** — rules (`nlp/allarme.py`): starts from 2 and adds or removes points for publisher (an NGO, only when the item has a specific theme), surveillance, vulnerable people, new laws, bans, proceedings by authorities, attacks and scams under way, fines (always at least 3, more if large) and deadlines. The type of news also counts: final decisions, reports and appeals gain a point; reflections, curiosities and intermediate steps of a proceeding lose one. Bills not yet under examination and promotional items lose points. 3 and above is relevant. The signals are stored with the score. Weights were hand-picked on the 188 labeled items, so measured accuracy is optimistic
8. **Same event** — rules (`nlp/fatti.py`): items published within 14 days whose titles share rare words (names, figures) and whose openings are similar get the same code. Fines of different amounts, numbered acts and issues of a series are never linked. Nothing is merged: each item keeps its own urgency, the dashboard shows the most urgent first and lists the others under it
9. **Discard** — rules (`nlp/rilevanza.py`): greetings and offers, formal acts, excluded sources, no theme. Nothing is deleted: discarded documents stay in the archive and are listed, with the reason, in the dashboard's Metodo tab

---

## Themes and Sub-themes

The theme registry (`data/utils/temi.csv`) has **two levels**, so the lexicon can grow with the public debate without breaking long-term comparability:

| Level | What it is | How it changes |
|-------|------------|----------------|
| **Macro-themes** (10) | Privacy e Dati, Intelligenza Artificiale, Sorveglianza, Cybersicurezza, Piattaforme e Contenuti, Diritti Digitali, Minori, Chat e Messaggistica, Lavoro, Decisioni Istituzionali | Stable. *Diritti Digitali* is the umbrella theme: it goes to every document with a specific theme or that mentions a term of the lexicon anywhere (`metodo: tema_ampio`). *Lavoro* and *Decisioni Istituzionali* (sanctions, rulings, bans, laws passed or proposed) are cross-cutting: exact terms only, added to documents that are already pertinent, never enough on their own to show one. They are the reference for long-term trends and the codebook of the theme gold set; changed only by editing the CSV, as an explicit decision |
| **Sub-themes** | Specific issues inside a macro-theme (e.g. *Chat Control* inside *Chat e Messaggistica*) | Added, edited and retired over time from the dashboard |

Each registry row records its own history:

| Column | Meaning |
|--------|---------|
| `tema`, `termini`, `soglia` | Name, seed terms (`\|`-separated, min. 3 characters), semantic threshold (0.30–1.0; `1.0` = exact matches only) |
| `padre` | Empty for macro-themes; the parent macro-theme for sub-themes (two levels only) |
| `stato` | `attivo` (tagged), `candidato` (saved, not yet tagged), `dismesso` (retired — kept for history, never deleted) |
| `dal` | Date the theme was introduced |
| `origine` | `manuale`, or `bertopic#N: keywords` when promoted from a discovered topic |

**Lifecycle: discover → approve → track.**

```
topic_discovery.py (BERTopic)  →  topic compared with existing themes  →  operator promotes it (dashboard)
        ▲                                                                            │
        │                                                                            ▼
        └───────────  text_analysis.py tags every document, retroactively  ←  temi.csv (validated, backed up)
```

1. `nlp/topic_discovery.py` clusters the corpus and, for each topic, checks the themes the pipeline already assigned to its documents: ✅ *already covered* by a sub-theme, 🟡 *sub-theme candidate* (inside a macro-theme, no sub-theme yet), 🔴 *outside the lexicon* (no theme covers at least half of its documents).
2. In the **Topic Emergenti** tab the operator promotes a topic to a sub-theme (name, parent and seed terms are pre-filled from the topic's keywords and must be reviewed), or creates one manually, and edits or retires existing sub-themes. Every save is validated (unique names, valid parent, no too-short terms, threshold range) and the previous registry is backed up to `data/utils/backup_temi/` (git-ignored; the versioned history is in git).
3. The next `python nlp/text_analysis.py` run applies the change. A document tagged with a sub-theme is also tagged with its parent (`metodo: da_sottotema`), so macro-theme trends stay complete.

**Methodology notes.**
- **Retroactive by design.** Processed data is regenerated from the append-only raw archive on every run, so a new sub-theme is applied to the whole history, not only to new documents. The dashboard shows each sub-theme's introduction date, so the reader knows that the earlier part of its trend was reconstructed after the fact.
- **BERTopic proposes, a person decides.** Topics are statistical and can shift between runs; nothing enters the registry without explicit human approval.
- **New sub-themes are uncalibrated.** Their default threshold (0.55) has not been measured against labeled data. Starting at `1.0` (exact terms only) is the conservative choice until the gold set covers them.
- **Test new terms before saving them.** A term is also a semantic seed, so a generic one pulls in unrelated documents: on 2026-12-28 adding `europol` let in about 100 EU budget acts.
- **The gold set is labeled with macro-themes only.** When evaluating, a sub-theme prediction counts as a prediction of its parent.

---

### Publication dates

Garante pages expose no publication date: it is read from the document itself (newsletter header, "Roma, …" closing line, or title). When none is stated the date stays empty, and the document appears only under "Tutto lo storico".

---

## Dashboard

The dashboard works as a website: a home page, a menu at the top (full screen on phones) and one address per section, so a section can be linked directly. Only the open section is computed, and filters keep their values when you change section. The look is defined once in `app/tema.py` and `app/componenti.css`, and the section content once in `app/viste.py`, so the dashboard and the static HTML export (see *Sharing a static snapshot* below) stay identical by construction. Interactive filters and operator tools (corrections, manual entries, sub-theme management) exist only in the dashboard, inside dashed "Strumenti operatore" panels.

| Section | Description |
|-----|-------------|
| Cerca | Word search over title and text (the whole article, for NGO feeds that give it) of **all** visible news, whatever their date or urgency. All words must be present; quotes mean the exact phrase. Equivalent terms ("riconoscimento facciale" → "facial recognition") come from `data/utils/equivalenti.csv`, are always shown and can be removed. Every result shows the matching words highlighted; matching discarded documents are listed apart (title only). The search is kept in the page address, so it can be saved or shared. Dashboard only, not in the HTML export |
| Panoramica | Rolling overview across **all** processed sources with urgency-coded document feed, correction interface, filters by source category (see below), source, geography, urgency and time window, and a per-source raw-feed preview (titles from `data/raw/*_sample.csv`, shown even for sources not yet processed by the NLP pipeline) |
| Si può intervenire | Open European Commission consultations by deadline, with changed deadlines, early closures, and a warning when the last check is more than 2 days old |
| Campagne ONG | Aggregated feed from all monitored civil society organisations, plus a form to manually add NGO documents (statements, testimony) that aren't published via RSS |
| Ricerca e ONG | **Our proposal** for bringing research to the work of the NGOs. An interactive map links the monitored NGOs to the most relevant papers (12 by default); a table below lists all the other links. The radar proposes a link when the full text **names** the NGO (OpenAlex search, sentence not verified) or the paper is **similar** to one of its documents (a shared specific theme and embedding similarity ≥ 0.65); papers with both come first. Each link can be confirmed, removed, moved to another NGO or drawn by hand; decisions are appended to `data/utils/legami_ricerca.csv` together with what the radar had proposed |
| Segnali | **Unverified** posts and newsletters by a few people who may come before the news (`data/utils/segnali.csv`, with role and reason for each). At most 3 cards per person, in the original language, with the machine translation; the others of the last 30 days are in a table. When a news item about the same event exists, the card says how many days after or before it came out. No urgency, and no weight on maps, trends or search |
| Geografia | Geographic scope of every document across all sources, by content type and collection channel, with the full document list |
| Network | Map of NGOs, radar themes and documents from the last 30 days, or the last 180 days if urgency is 4–5. An NGO is linked to a theme when at least 2 of its documents from the last 12 months, and at least 10% of them, are about it. News from every other source sits next to its main theme. NGOs with too few documents are listed below the map: names are readable on arrival, article titles appear when zooming in, and choosing a name opens its links. The operator can correct the NGO of a document |
| Posizionamento | Map of the NGOs: Italy↔World (places cited) × Technical↔Legal (words used), measured only on their articles of the last 12 months (`nlp/posizionamento.py`), with the margin of uncertainty. NGOs with fewer than 5 usable articles on either axis are listed below the map |
| Temi nel tempo | Monthly document volume and **theme trends over time** — themes are matched against a curated lexicon (`data/utils/temi.csv`: Privacy, AI, Surveillance, …) rather than raw TF-IDF tokens, so the trend lines track meaningful topics instead of frequent-but-noisy words. A selector switches between macro-themes, sub-themes or both; each sub-theme shows its introduction date |
| Topic Emergenti | **Unsupervised topic discovery** (BERTopic): clusters the corpus into emergent topics *not* defined in the lexicon, with distinctive keywords, example documents, and monthly trends. Explicitly exploratory (statistical, may shift between runs) and kept distinct from the curated theme trends; each topic is compared with the existing themes (already covered / sub-theme candidate / outside the lexicon), and the operator can **promote a topic to a sub-theme** or edit/retire sub-themes directly from this tab (validated, with backup). Report generated offline by `nlp/topic_discovery.py` |
| Metodo | How the data are produced, and the list of discarded documents with the reason |

### Source categories (facts vs. opinion)

Every processed document carries a macro `categoria` that separates evidence from commentary, per the project's advocacy principles:

| Category | Contents |
|----------|----------|
| **Ufficiale** | Regulators and institutions (Garante, EU regulators, AGCOM, EU Parliament, Gazzetta Ufficiale, CJEU, plus institutional feeds e.g. AGID, FRA) — the factual/evidentiary base |
| **Stampa** | Press: Italian tech outlets and media feeds |
| **Blog/Opinione** | Blogs and newsletters — analysis and opinion, explicitly kept distinct from official acts |
| **Società civile** | Monitored NGOs / civil society organisations |

Feeds ingested via `scraper_feeds.py` are classified per-row from their `tipo_fonte`/`trust_tier`, so an institutional feed keeps its real outlet name and lands in **Ufficiale**, not lumped with blogs.

### Sharing a static snapshot

```bash
python app/export_html.py          # self-contained file, works offline (~6 MB)
python app/export_html.py --cdn    # lighter file, loads plotly.js from a CDN
python app/export_html.py --sito export/sito   # public version of the site
```

Writes `export/radar_diritti_digitali_<date>_<time>.html` (git-ignored, never overwritten): the same home page, menu, charts and maps as the dashboard, with filters fixed to the values shown in each section. Read-only on all datasets.

A standalone SQL utility (`app/db_manager.py`) provides direct database access and schema inspection; it is run separately and is not yet wired into the dashboard as a tab.

### Processed columns (per document)

Columns added by `text_analysis.py` on top of each source's raw schema:

| Column | Description |
|--------|-------------|
| `articolo_completo` | Whole NGO article, when the feed (or, for Privacy Network, the site) gives it. Used for places, positioning and search; urgency and themes read the summary (`testo_completo`), on which they were tuned |
| `Parole_Chiave` | TF-IDF keyword list |
| `Entita_Coinvolte` | spaCy NER output: `"Entity \|\| Category"` |
| `Ambito_Geografico` | Geographic scope classification |
| `livello_allarme` | Urgency 1–5 (rules); 3 is the relevance threshold |
| `allarme_motivo` | Signals behind the score, with their points |
| `fatto` | Code shared by the items about the same event (empty = no other item) |
| `motivo_scarto` | Why the document is not shown in the dashboard (empty = shown) |
| `temi_rilevati` | Digital-rights themes tagged on the document (pipe-separated) |
| `temi_dettaglio` | JSON trace per theme: `{tema, metodo (esatto/semantico/da_sottotema/tema_ampio), score, seme}` for auditability |

---

## Human-in-the-Loop

All model outputs are correctable from the dashboard. Corrections are appended to `data/processed/training_data_feedback.csv` — versioned in the repo because it is curated ground truth, not scraped data — and override the automatic urgency and geographic area in every section right after saving: `app/dati.py` applies them each time a processed file is read, so the CSVs keep the original values computed by the rules. The latest correction wins, also over the label sheets below.

NGO documents added manually from the Campagne ONG tab work the same way: they are kept in their own file (`data/processed/ong_manual_entries.csv`) and merged in at read time by the dashboard, so the append-only NLP-generated CSVs are never hand-edited.

The theme registry follows the same principle: sub-themes are curated by a person from the Topic Emergenti tab (see [Themes and Sub-themes](#themes-and-sub-themes)), and the theme gold set (`data/utils/temi_gold_worksheet.csv`) is labeled by hand following `data/utils/GOLD_ISTRUZIONI.md`. Neither is ever filled in automatically. News rated by hand (`data/utils/etichette_2026-12*.csv`: urgency 1–5 and themes) overrides the rules in every section, themes included; urgency 1 with no theme means "do not show".

---

## Quick Start

```bash
# Use a dedicated virtual environment.
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
python -m spacy download it_core_news_md

# Run the full pipeline
python run_pipeline.py

# Or run steps individually
python scrapers/scraper_gpdp.py
python scrapers/scraper_ong.py
python nlp/text_analysis.py
python nlp/ricerca.py
python nlp/segnali.py
python -m streamlit run app/dashboard.py
```

---

## Automated Scheduling

The pipeline is compatible with GitHub Actions and cron scheduling. The workflow in `.github/workflows/` runs daily at 02:17 UTC: a single job runs the scrapers (a source with no data becomes a warning on the run page), new documents are merged into the persistent archive, the NLP pipeline processes the whole archive, and the results are published as downloadable workflow **artifacts** (raw data, processed data, and SQLite database). Collected data is not versioned in this repository: the raw history lives in a separate **private** data repository, merged append-only by `utils/archivio.py` (setup in [WORKFLOW.md](WORKFLOW.md#persistent-archive)). Until that archive is configured, each run only covers what the sources publish that day.

---

## Key Design Principles

- **Append-only storage** — no historical data is ever overwritten or deleted
- **Full traceability** — every dashboard output traces back to a source document and URL
- **No cloud dependencies** — the entire pipeline runs locally or on GitHub Actions using open-source models
- **Human oversight** — all model predictions are inspectable and correctable through the dashboard
- **Reproducibility** — fixed random seeds, versioned dependencies, deterministic graph layouts

---

## License

This project is released under the [MIT License](LICENSE). Data collected by the scrapers is not included in the repository; users are responsible for running the ingestion pipeline against the original public sources.

---

## Related Publication

This platform is described in:

> *Advocacy Radar: Monitoring Advocacy for Digital Rights* — [2026]
