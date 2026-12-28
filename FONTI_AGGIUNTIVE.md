# Data Sources — Tech Advocacy Radar

Reference list of monitored sources and candidate sources for future integration.

---

## Currently Monitored Sources

### Italian Institutions
| Source | Type | Scraper |
|--------|------|---------|
| Garante Privacy (GPDP) | Enforcement decisions, rulings | `scraper_gpdp.py` |
| AGCOM | Press releases, deliberations | `scraper_agcom.py` |

### Civil Society (22 profiles, 15 with a working feed)
Aggregated via `scraper_ong.py`. Full list available in `PROFILI_ONG` within `scrapers/scraper_ong.py`.

Includes: Privacy Network, Hermes Center, The Good Lobby Italia, AlgorithmWatch Italy, Antigone, STRALI, and others. Without a usable feed as of 2026-12-24, so not collected: AI Forensics, Italiani Senza Cittadinanza, Slow Web, NINA, Amnesty Italia, Council of Europe.

### European Regulators
| Source | Country | Scraper |
|--------|---------|---------|
| EDPB | European Union | `scraper_rss_eu.py` |
| EDPS | European Union | `scraper_rss_eu.py` |
| CNIL | France | `scraper_rss_eu.py` |

AEPD (Spain) and ICO (United Kingdom) are **not currently monitored**: as of 2026-08-29 neither publishes a working general-news RSS feed (AEPD's only live feed is abandoned since 2020; ICO's official RSS page states the news feed is "currently unavailable" after a site redesign). Re-check periodically, or scrape their news pages directly if these become priority sources.

### European Parliament
RSS: all press releases, plenary press releases, and committee press releases (all committees, filtered to privacy/AI/digital-rights relevance — not restricted to LIBE/IMCO/ITRE by the feed itself). The Open Data API was evaluated and rejected (2026-08-29): unreliable responses and no dependable ordering by date. Source: `scraper_eu_parl.py`.

### International Organisations
Also in `scraper_ong.py`: EDRi, Noyb, Access Now, Electronic Frontier Foundation, Privacy International, Open Rights Group, AlgorithmWatch, SOMO.

### Italian Tech Media (2 outlets)
Agenda Digitale, Cybersecurity360 (professional analysis). Source: `scraper_tech_news.py`.

**Source criteria (2026-12-28):** only authoritative and independent outlets, NGOs, institutions, and analysis by professionals. Removed on that basis: GNews (aggregator, outlets of any kind), Punto Informatico, Corriere Comunicazioni, Data Manager Online, Innovation Post, StartupItalia. Documents already collected stay in the archive but are not shown (`nlp/rilevanza.py`).

### Italian Legislation
Gazzetta Ufficiale — Serie Generale (filtered to digital/privacy/AI relevance via `PAROLE_DIGITALE_STRETTE`), Corte Costituzionale, and EU-related acts published in GU (both unfiltered — already narrow scope). RSS URLs verified live 2026-08-29 at `gazzettaufficiale.it/rss/{SG,S1,S2}`. Source: `scraper_gazzetta_ufficiale.py`.

### EU Case Law
Court of Justice of the European Union (CJEU) — single aggregated press-release feed (all subject areas, no topic-specific feed exists), filtered to digital/privacy/AI relevance via `PAROLE_DIGITALE_STRETTE`. Feed verified live 2026-08-29 but intermittently returns HTTP 503 (~1 in 3 requests in testing; stabilizes on retry, which is now automatic). Source: `scraper_curia.py`.

> **NLP integration (2026-08-31):** both sources are now in `nlp/text_analysis.py`'s source list, so they get the full NLP treatment (NER, keyword extraction, themes, alert level) and are written to `gazzetta_ufficiale_analyzed.csv` / `cjeu_analyzed.csv` and the SQLite table, and appear in the dashboard alongside the other sources. Network temi and Posizionamento stay ONG-specific by design, so these two institutional sources won't appear there.

### Blogs, Newsletters & Extra Institutions (config-driven, `scraper_feeds.py`)
Added 2026-09-20. A single generic scraper reads `data/utils/feeds.csv` — **one row per feed**, columns `nome,url,tipo_fonte,trust_tier,filtro_rilevanza,lingua,attivo,area`. Adding a source (a blog, a Substack, an extra institution) is a CSV edit, no new code. `tipo_fonte` ∈ {`istituzionale`, `media`, `ngo`, `blog_newsletter`} and `trust_tier` ∈ {1,2,3} flow through the pipeline into the dashboard's macro source-category (Ufficiale / Stampa / Blog-Opinione / Società civile), so each feed keeps its real outlet name and lands in the right bucket. Output feeds into `feeds_sample.csv` → `feeds_analyzed.csv` (full NLP treatment) → SQLite.

Currently seeded (18 feeds): Guerre di Rete, Valigia Blu, Platformer, Import AI, AGID, CERT-AGID, ACN, BEREC, AsktheEU, ANSA Tecnologia, Il Post Tecnologia, FRA, Statewatch, Netzpolitik, The Markup, Wikimedia, MIT Tech Review, Amnesty International. EN/DE feeds are filtered on the source text, then translated locally (`utils/traduzione.py`).

### Institutional archives (`scraper_dati_aperti.py`)
Added 2026-12-28, all verified live: open EU consultations (Have your say), EUR-Lex, bills of both Italian chambers (dati.senato.it). Known limits: EUR-Lex and bills are matched on the title only, so a relevant act with a generic title is missed; Italian texts appear in EUR-Lex with some delay.

Tested the same day and not usable: Guardian, Politico Europe, Euractiv, Fanpage and ICO refuse automated requests; GDPRhub has bot protection; GDELT answered 429 to every attempt.

### Research papers (`scraper_ricerca.py`)
Added 2026-12-29: OpenAlex, open catalogue with CC0 metadata. Known limits: only articles whose title contains one of the search terms, or whose indexed full text names an NGO; "Access Now" and "EDRi" can match unrelated text, mostly removed by the theme filter. Google Scholar has no official API. Checked as possible additions: arXiv (preprints, often not peer reviewed), Crossref and DOAJ (work, no key). Semantic Scholar and CORE answered 429 without a key.

---

## Candidate Sources for Future Integration

### Early signals ("Jolly")
Key accounts that often anticipate the news. Not verified sources: they need their own section, marked as signals, and must not mix with official acts. First group, feeds checked in December 2026: EU AI Act Newsletter, Patrick Breyer, Citizen Lab, Tech Policy Press, Lorenzo Franceschi-Bicchierai (Bluesky), Fabio Chiusi (Bluesky). Newsletters and blogs only need a row in `feeds.csv`; Bluesky and Mastodon posts have no title and need a small adaptation. X has a paid API: only for people who publish nowhere else.

### Press already tested (free feeds)
Key4biz, AI4Business, Repubblica, Il Sole 24 Ore, Altreconomia, IrpiMedia, Ars Technica, The Register, BleepingComputer, Heise, Rest of World, BBC. Not added on purpose: more general outlets also bring more noise, so themes and discards come first.

### Italian Institutions
- AGCM (Autorità Garante della Concorrenza e del Mercato) — antitrust and consumer protection. No open data/API found (2026-08-29 check); would require HTML scraping like `scraper_gpdp.py`, not RSS.
- Italian Parliament — bills are collected from `dati.senato.it`. Votes, hearings and questions are not.
- Corte dei Conti — public spending oversight

### European Institutions
- Council of Europe — Human Rights Commissioner

### Public Datasets
- **GDPRhub full case database** — structured GDPR enforcement records worldwide (CC BY-SA 4.0), with fallback to enforcementtracker.com (CMS Law). Planned scraper: `scraper_gdpr_fines.py` (not yet implemented).
- **AI Act Monitor** — implementation tracking across EU member states
- **Digital Rights Tracker** — per-country digital rights status across Europe

---

## Adding New RSS Sources

**Preferred path (blogs, newsletters, media, extra institutions):** add one row to `data/utils/feeds.csv` and set `attivo=si`. `scraper_feeds.py` handles any standard RSS 2.0 or Atom feed with no code change; choose `tipo_fonte`/`trust_tier` to place it in the right source category, and `filtro_rilevanza=si` to apply the relevance keyword filter (recommended for broad general-interest feeds, `no` for already-niche digital-rights sources).

**NGO-specific feeds** that should appear in the Network temi / Posizionamento tabs still belong in the `PROFILI_ONG` dictionary in `scrapers/scraper_ong.py` (those tabs are ONG-registry-driven by design).

For structured datasets (CSV, JSON, API), create a dedicated scraper following the conventions in any existing scraper file: SHA-256 hashing, append-only persistence, and unified schema output.
