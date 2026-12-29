# Pipeline Workflow — Tech Advocacy Radar

Detailed runbook for running each pipeline stage individually. For a quick start and architecture overview, see [README.md](README.md); this file only covers what the README doesn't: per-scraper notes, how rules are changed and measured, publishing, troubleshooting.

---

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   SCRAPERS  │────▶│   RAW DATA  │────▶│  NLP ENGINE │────▶│  DASHBOARD  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
      │                    │                   │                    │
      ▼                    ▼                   ▼                    ▼
  ~50 sources          CSV files         NER, TF-IDF,          12 sections,
  RSS + Web            SQLite DB         classification,       human
  Auto-translate       Append-only       rules                  feedback loop
```

---

## Step 1 — Data Ingestion

Each scraper is independent and can be run in any order. All scrapers append to existing files without overwriting historical data, and share `scrapers/comune.py`. A feed that fails or is empty is logged and its raw response is saved in `data/snapshots/`. See [README.md](README.md#quick-start) for setup.

### GPDP — Italian Data Protection Authority
```bash
python scrapers/scraper_gpdp.py
```
Extracts enforcement decisions and rulings from garanteprivacy.it. Resolves HTML meta-refresh redirects automatically. Output: `data/raw/gpdp_sample.csv`.

### NGOs and Civil Society
```bash
python scrapers/scraper_ong.py
```
Aggregates RSS feeds from 15 civil society organisations. `testo_completo` is the title plus the feed summary; when the feed also carries the whole article (9 of 15), it goes in `articolo_completo` (for Privacy Network, whose feed truncates it, from the site's public API). Duplicates are resolved by URL downstream. Output: `data/raw/ong_sample.csv`.

### European Regulators
```bash
python scrapers/scraper_rss_eu.py
```
Aggregates RSS feeds from EDPB, EDPS and CNIL. Titles and summaries are translated to Italian by local Opus-MT models (`utils/traduzione.py`); the source text is kept in `testo_originale`. Output: `data/raw/rss_eu_sample.csv`.

### AGCOM
```bash
python scrapers/scraper_agcom.py
```
Collects press releases, rulings, and public consultations from the AGCOM communications authority. Output: `data/raw/agcom_sample.csv`.

### Italian Tech Media
```bash
python scrapers/scraper_tech_news.py
```
Monitors Agenda Digitale and Cybersecurity360. Filters articles by relevance to privacy, AI, GDPR, and digital regulation. Output: `data/raw/tech_news_sample.csv`.

### European Parliament
```bash
python scrapers/scraper_eu_parl.py
```
Collects Parliament press releases in Italian (all, plenary, committees), filtered by keyword. Output: `data/raw/eu_parl_sample.csv`.

### Gazzetta Ufficiale
```bash
python scrapers/scraper_gazzetta_ufficiale.py
```
Aggregates RSS feeds for series SG (Serie Generale, keyword-filtered), S1 (Corte Costituzionale), and S2 (EU acts published in GU). Output: `data/raw/gazzetta_ufficiale_sample.csv`.

### CJEU (Court of Justice of the EU)
```bash
python scrapers/scraper_curia.py
```
Aggregates the single CJEU press-release RSS feed (all subject areas), filtered to privacy/AI/digital-rights relevance. The feed intermittently returns HTTP 503 (~1 in 3 requests observed), so the download is retried. Output: `data/raw/cjeu_sample.csv`.

### Blogs, Newsletters & Extra Institutions (config-driven)
```bash
python scrapers/scraper_feeds.py
```
Generic RSS scraper driven entirely by `data/utils/feeds.csv` — one row per feed (`nome,url,tipo_fonte,trust_tier,filtro_rilevanza,lingua,attivo,area`). Adding a blog or Substack means adding a CSV row, not writing code. Reuses the tech-news relevance filter (when `filtro_rilevanza=si`) for Italian feeds, an English/German keyword filter on the source text for the others, and the shared `utils/traduzione.py` translator. `tipo_fonte`/`trust_tier` flow through the pipeline and drive the dashboard's source-category classification. Output: `data/raw/feeds_sample.csv`.

> Note on foreign-language feeds: the relevance filter runs on the source text, then only relevant items are translated, locally and without rate limits (about 900 MB of models, downloaded once). Machine translation can distort meaning: the dashboard marks translated items and `testo_originale` keeps the source text. Supported languages: EN, DE, FR; others stay in the original language.

### Institutional archives (open data)
```bash
python scrapers/scraper_dati_aperti.py [days]
```
Queries three searchable archives with a shared list of specific terms (`TERMINI`), 60 days back by default; pass a larger number of days to backfill EUR-Lex and the bills.
- **EU consultations** ("Have your say"): consultations open today, with the closing date in the title and in `scadenza`. Output: `consultazioni_ue_sample.csv`. The API is the one used by the public website and is undocumented, so it may change. A consultation is on topic if it contains one of the terms, has "digital" in the title, or the Commission files it under "Digital economy and society".
- **Checks on the consultations**: every run also records all open consultations, on topic or not, in `consultazioni_verifiche_sample.csv` (about 35 rows per run). An incomplete list is not recorded, because the missing ones would look closed.
- **EUR-Lex** (Publications Office SPARQL): acts, Commission proposals and communications, case law, matched on the Italian title. Its servers are not in sync and return partial lists, so the query is repeated and the answers merged. Output: `eurlex_sample.csv`.
- **Italian bills** (dati.senato.it SPARQL, both chambers), with proposer and status. Output: `senato_sample.csv`.

When a deadline or a status changes, the raw data keep both versions and the analysis uses the latest.

### Research papers (OpenAlex)
```bash
python scrapers/scraper_ricerca.py [days]
```
Searches [OpenAlex](https://openalex.org) for articles from recognised journals, in social sciences and law, with an abstract; 60 days back by default. Two searches: digital-rights terms **in the title** (`RICERCHE`), and names of monitored NGOs in the full text (`CITAZIONI`, stored in `ong_citate`). Titles and abstracts are kept in the original language. Output: `ricerca_sample.csv`.

It uses a free API key, `OPENALEX_API_KEY`: in the `.env` file locally (git-ignored), as a repository secret on GitHub. Without a key it still works, with a daily limit ten times lower.

### Signals
```bash
python scrapers/scraper_segnali.py [days]
```
Collects what a few people publish, from `data/utils/segnali.csv`: one row per person (`nome,ruolo,motivo,tipo,indirizzo,pagina,lingua,filtro_rilevanza,attivo,dal`), `tipo` = `rss` or `bluesky`. State the role openly, including when the person takes sides. 10 days back by default. Output: `segnali_sample.csv`.

- From Bluesky (public API, no key) only the person's own posts are read, not replies or reposts. With `filtro_rilevanza=si` posts outside the radar's topics are **not saved**, only counted in the log. An account that asks not to be read without signing in is skipped.
- The archive keeps a post even if its author deletes it later: remove it on request.
- After a couple of months, set `attivo=no` for people who never come before the news.

> `scraper_gdpr_fines.py` (structured GDPR sanctions layer from GDPRhub) is planned but not yet implemented — see [FONTI_AGGIUNTIVE.md](FONTI_AGGIUNTIVE.md).

---

## Step 2 — NLP Processing

```bash
python nlp/text_analysis.py
```

Processes all twelve raw sources sequentially through the stages described in the README's [NLP Pipeline](README.md#nlp-pipeline) section. Output: `data/processed/*_analyzed.csv` (one per source) and `data/tech_advocacy.db`.

```bash
python nlp/ricerca.py
```

Run it afterwards: it tags the papers and links them to the NGO documents just analysed. Output: `ricerca_articoli.csv`. The similarity threshold (`SOGLIA`) was chosen by reading the links on 290 papers, not on labels.

```bash
python nlp/segnali.py
```

Run it after the news analysis too: it tags the signals and looks for a news item about the same event. Output: `segnali.csv`.

In the **Ricerca e ONG** tab, click a link to confirm, remove or move it, or drag from one dot to another to create one. Decisions are saved in `data/utils/legami_ricerca.csv` (append-only: the last row for a paper–NGO pair wins) and survive new runs; commit the file to keep them. Edits never change which papers are in the map.

---

## Step 3 — Dashboard

```bash
python -m streamlit run app/dashboard.py
```

Opens the site at `http://localhost:8501`. Each section has its own address, for example `http://localhost:8501/network`.

After editing the map files (`app/mappa_*.js`) restart the dashboard: they are read only at startup.

**Open consultations** ("Si può intervenire" page, `app/consultazioni.py`): only the European Commission for now. Deadlines come from the portal, or from the text of DG Connect news, and the card says which. Comparing the recorded checks shows changed deadlines and consultations closed before the deadline. The page warns when the last check is more than 2 days old, and lists the open consultations left out by the topic filter.

**Search equivalents**: the "Cerca" page also looks for the terms in `data/utils/equivalenti.csv`. One group per row, terms separated by `|` (for example `chat control|CSAM|CSAR`); a term can be in one group only. Changes apply at the next search, without restarting. Add only terms that mean the same thing: `tests/test_cerca.py` checks the format.

---

## Step 4 — Topic Discovery (offline, periodic)

```bash
python nlp/topic_discovery.py
```

Runs unsupervised topic discovery (BERTopic: shared MiniLM embeddings → UMAP → HDBSCAN → c-TF-IDF) over all processed documents and writes `data/processed/topic_emergenti.csv` + `topic_emergenti_trend.csv`, which the dashboard's **Topic Emergenti** tab reads. Kept **separate from `run_pipeline.py`** on purpose: the clustering is statistical and can shift between runs, so it's a periodic exploratory pass, not a per-run step. Each topic is compared with the themes already assigned to its documents (✅ covered by a sub-theme / 🟡 inside a macro-theme, sub-theme candidate / 🔴 outside the lexicon). Promote a topic to a **sub-theme** from the dashboard tab (or edit `data/utils/temi.csv` by hand), then rerun `python nlp/text_analysis.py` to apply it — retroactively — to all documents. Options: `--min-topic N` (minimum documents per cluster, default 8).

---

## Step 5 — Curating Sub-themes (human review)

The theme registry `data/utils/temi.csv` has 10 fixed macro-themes and sub-themes you add over time (concept and methodology: [README → Themes and Sub-themes](README.md#themes-and-sub-themes)).

**From the dashboard** (tab 🔬 Topic Emergenti → *Sotto-temi*):

1. Run Step 4 so the topic report is up to date, then open the tab. Topics marked 🔴 *outside the lexicon* or 🟡 *sub-theme candidate* are listed first in the **➕ Nuovo sotto-tema** selector.
2. Pick a topic (or *Manuale*), then review the pre-filled form:
   - **Name**: a short, readable label (no `|`).
   - **Parent macro-theme**: pre-selected from the topic's prevailing macro-theme.
   - **Seed terms**: one per line, at least 3 characters. BERTopic keywords are only a starting point: keep the specific ones (`chat control`, `csam`), remove the generic ones (`luglio`, `decisione`, `online`). A stem such as `sorveglian` covers several word endings.
   - **Threshold**: `1.0` = exact terms only (recommended while the sub-theme is uncalibrated); lower values also add semantic matches.
   - **State**: `attivo` to tag it, `candidato` to save it without tagging yet.
3. Edit existing sub-themes directly in the table below the form. To retire one, set its state to `dismesso` (rows cannot be deleted, so the history is preserved).
4. Apply the change to the data:
   ```bash
   .venv\Scripts\python.exe nlp/text_analysis.py
   ```
   The sub-theme is applied retroactively to the whole archive. Rerun Step 4 if you want the topic comparison to reflect it.
5. Commit `data/utils/temi.csv`: git is the versioned history of the registry.

**By hand**: editing `temi.csv` directly works too (columns `tema,termini,soglia,padre,stato,dal,origine`), but bypasses validation. Prefer the dashboard, or check the file afterwards with the same rules the dashboard applies:
```bash
.venv\Scripts\python.exe -c "from nlp.theme_matching import carica_registro_temi, valida_registro; print(valida_registro(carica_registro_temi()) or 'Registro valido')"
```

If a save is rejected, the dashboard lists the reasons (duplicate name, parent that is not an active macro-theme, terms that are too short, threshold outside 0.30–1.0). Local backups of each previous version are kept in `data/utils/backup_temi/` (git-ignored).

---

## Step 6 — Changing and Measuring the Rules

Urgency, discards and themes are rules, so every change can be measured. Four hand-labeled sets exist:

| File | Labels | Used for |
|------|--------|----------|
| `data/utils/temi_gold_worksheet.csv` | themes, 110 documents | tuning themes. "Diritti Digitali" is used here in its old narrow sense, so it is not evaluated |
| `data/utils/etichette_2026-12.csv` | urgency and themes, 98 documents | tuning urgency, discards and themes |
| `data/utils/etichette_2026-12_verifica.csv` | urgency and themes, 47 documents | measured on 2026-12-28 ([results](NLP_IMPROVEMENTS.md#measurement-on-unseen-labels-2026-12-28)), then used for tuning urgency: **no longer an unbiased measure** |
| `data/utils/etichette_2026-12_foglio3.csv` | urgency and themes, 43 documents, split in advance (`parte`) | `taratura` (20) for tuning, `verifica` (23) opened once on 2026-12-29 ([results](NLP_IMPROVEMENTS.md#third-sheet-2026-12-29)), then used for tuning the type of news: **new labels are needed for the next measure** |

The third set is a random sample by group (shown/hidden, urgency, publisher), with the radar's answers frozen before labeling (`radar_*` columns) and the sampling weights (`peso`). Repeat the same method with new documents whenever the rules change a lot.

**When changing a rule**

1. Edit the rule: `nlp/allarme.py` (urgency), `nlp/rilevanza.py` (discards), `data/utils/temi.csv` (themes), `nlp/fatti.py` (same event).
2. Look at which documents gain or lose a theme, or appear and disappear, before trusting the averages.
3. Rerun and measure:
   ```bash
   python nlp/text_analysis.py
   python nlp/valuta_urgenza.py
   python nlp/valuta_urgenza.py data/utils/etichette_2026-12_verifica.csv
   python nlp/valuta_temi.py --gold data/utils/temi_gold_worksheet.csv
   python -m pytest tests
   ```
4. Restart the dashboard to see the result.

`pytest` is a development tool: `pip install -r requirements-dev.txt`.

**Labels:** urgency 1 with theme NESSUNO means "this should not appear". 3 is the relevance threshold.

---

## Full Pipeline (single command)

```bash
python run_pipeline.py
```

Executes all scrapers, the NLP pipeline, and launches the dashboard in sequence. The pipeline continues even if individual scrapers fail, ensuring the dashboard always opens with the most recent available data.

---

## Automated Scheduling

Same GitHub Actions workflow described in the README's [Automated Scheduling](README.md#automated-scheduling) section — daily at 02:17 UTC, results published as workflow artifacts (raw 14 days, processed 7). The run always uses the code on `main`: work on other branches has no effect until it is merged.

A source without data shows up as a warning on the run page: check it when it repeats for several days.

---

## Persistent Archive

The raw history lives in a separate private repository, because the collected texts belong to third parties. `utils/archivio.py` merges it with `data/raw/`: rows are only ever added, and for the same `url` + `hash_contenuto` the first collected row is kept. Machine-translated items (`titolo_originale` filled in) are matched by `url` alone, because their translation can change between runs or model versions; a second version is added only if the first one was left untranslated.

**Setup (once)**

1. Create a **private** GitHub repository, e.g. `tech_advocacy_italia-dati`, and clone it next to this one.
2. Fill it with the local history:
   ```bash
   python utils/archivio.py ../tech_advocacy_italia-dati
   git -C ../tech_advocacy_italia-dati add .
   git -C ../tech_advocacy_italia-dati commit -m "Archivio iniziale"
   git -C ../tech_advocacy_italia-dati push -u origin HEAD
   ```
3. Create an SSH key pair without passphrase (`ssh-keygen -t ed25519 -f <path outside the repo>`). Add the public key to the data repository (Settings → Deploy keys, *Allow write access*).
4. In this repository (Settings → Secrets and variables → Actions) add the private key as secret `ARCHIVIO_DEPLOY_KEY` and the variable `ARCHIVIO_REPO` = `user/tech_advocacy_italia-dati`. Then delete the local key files.

Without `ARCHIVIO_REPO` the nightly run still works but shows a warning and archives nothing.

**Bring the nightly data to your computer**
```bash
git -C ../tech_advocacy_italia-dati pull
python utils/archivio.py ../tech_advocacy_italia-dati
python nlp/text_analysis.py
python nlp/ricerca.py
python nlp/segnali.py
```

---

## Public site (GitHub Pages)

Off by default. When it is on, the nightly run ends by building a read-only site and publishing it at `https://<user>.github.io/<repo>/`. If a step before it fails, the previous version stays online.

**Preview on your PC:** `python app/export_html.py --sito export/sito`, then `python -m http.server 8770 --bind 127.0.0.1 --directory export/sito` and open `http://localhost:8770`.

**Turn it on** (once, on GitHub):
1. Settings → Pages → Source: **GitHub Actions**
2. Settings → Secrets and variables → Actions → Variables: `SITO_PUBBLICO` = `si`
3. Actions → Run workflow, or wait for the night

**Turn it off:** delete the variable (no more updates), then Settings → Pages → Unpublish site.

What differs from the dashboard:
- left out: Cerca (needs the dashboard), Segnali (unverified posts by real people), Topic emergenti (experimental, not computed at night), the raw list per source, the list of discarded items (only the counts) and all the correction tools;
- NGO excerpts stop at 200 characters; full texts never leave the archive;
- fonts and charts are part of the site, and a Content-Security-Policy makes the browser block any request to other hosts. No cookies or statistics. GitHub logs visitors' IP addresses: the "Privacy e contatti" page says so;
- `noindex`: search engines are asked not to list it while it is being tested. Remove the `robots` line in `app/export_html.py` when it is ready.

Corrections made in the dashboard reach the site only after `training_data_feedback.csv` is committed and pushed.

---

## Troubleshooting

| Error | Solution |
|-------|----------|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` |
| `No module named 'scrapers'` | Use `python -m streamlit run app/dashboard.py` |
| spaCy model missing | Run `python -m spacy download it_core_news_md` |
| GPDP timeout | The site is slow; wait and retry |
| Port 8501 in use | Add `--server.port 8502` to the streamlit command |
| `UnicodeEncodeError` on Windows | Fixed: stdout/stderr forced to UTF-8 at startup |
