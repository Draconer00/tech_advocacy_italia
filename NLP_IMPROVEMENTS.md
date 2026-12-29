# Development Roadmap — Tech Advocacy Radar

Priorities of the whole project first, then the technical roadmap of the NLP pipeline (`nlp/text_analysis.py`).

---

## Priorities (updated 2026-12-29)

| # | Goal | State |
|---|------|-------|
| 1 | Reliable urgency score | **Not reliable yet.** Corrected three times. On the last items never used for tuning (third sheet), about half of those marked as relevant really are, and half of the relevant ones are found, see [below](#third-sheet-2026-12-29) |
| 2 | Reliable themes | More precise since 2026-12-28, still weak on "Privacy e Dati" and "Piattaforme e Contenuti". *Lavoro* and *Decisioni Istituzionali* need targeted labels |
| 3 | Linked NGO | First version on research papers (2026-12-29): named or similar, with the reason, reviewed by hand on the map. The reviews (`data/utils/legami_ricerca.csv`) are the labels to measure it. Not extended to the news, see below |
| 4 | Early signals ("Jolly") | First version on 2026-12-29: 4 people, own section, see [below](#early-signals-2026-12-29). To check in two months: do they really come before the news? |
| 5 | Modern, easier dashboard | Redesigned on 2026-12-29 (home page, top menu, new maps, phone layout). **Still to do:** a test with 3–5 people on real tasks |

To be decided after that test: whether to keep `app/db_manager.py`, and whether the [positioning map](#positioning-map-2026-12-29), now measured on the articles, is useful with the few NGOs that have enough of them.

---

## Current Limitations

| Component | Known Issue |
|-----------|-------------|
| NER | General-purpose Italian model (`it_core_news_md`) underperforms on legal and regulatory terminology; regulatory body names and jurisdiction-specific acronyms are frequently misclassified |
| Geographic classification | Rule-based matching; does not handle implicit geographic references or multilingual abbreviations |
| Urgency 1–5 | Point-based rules tuned on 188 items labeled by one person: they miss news phrased without the listed words, recognise words and not meaning, and are expected to work worse on unseen items than on the ones used for tuning |
| Themes | Specific themes on hand-made labels (2026-12-28): precision 0.31 / recall 0.54 on the 91 general items, 0.80 / 0.71 on the older gold set, which was picked on borderline cases. "Privacy e Dati" and "Piattaforme e Contenuti" remain the weakest |
| Translation | Translate-then-process approach for non-Italian sources introduces information loss |
| Topic structure | TF-IDF keywords reflect term frequency but do not capture stable thematic clusters across the corpus. Mitigated on three fronts: (a) documents are tagged against a curated theme lexicon (`data/utils/temi.csv`) with a **hybrid** matcher — exact lexical + semantic embedding (`nlp/theme_matching.py`) — persisted as `temi_rilevati`/`temi_dettaglio`; (b) an unsupervised **BERTopic discovery layer** (`nlp/topic_discovery.py`) surfaces emergent clusters *not* in the lexicon; (c) the lexicon is a **two-level registry** (10 stable macro-themes + dynamic sub-themes) so a discovered topic can be promoted to a tracked sub-theme after human review. TF-IDF itself now excludes HTML/web junk tokens. Remaining limits: new sub-themes are uncalibrated until the gold set covers them, and BERTopic topic IDs are not stable across runs (a promoted sub-theme records its source topic's keywords, not just the ID) |

---

## Measurement on Unseen Labels (2026-12-28)

47 of the 50 items of the second sheet, labeled by hand and never used to choose the rules (`data/utils/etichette_2026-12_verifica.csv`, with the radar's answers frozen beforehand). Estimates weighted by sampling group; 95% bootstrap intervals are wide because the sample is small.

| Measure | On tuning labels | On unseen labels |
|---------|------------------|------------------|
| Urgency ≥ 3, precision | 0.62 | 0.35 (0.13–0.58) |
| Urgency ≥ 3, recall | 0.81 | 0.62 (0.32–1.00) |
| Urgency within 1 point (shown items) | 83% | 80%; always answering "2" would give 92% |
| Shown items that should be hidden | — | 18% (7–32%) |
| Hidden items rated ≥ 3 | 2 of 28 | 0 of 11 |
| Specific and cross-cutting themes, precision / recall (not weighted) | — | 0.42 / 0.63 |

Main causes: bills just tabled score 3 but were all rated 1 (4 of 4); an NGO as publisher is enough to reach 3, yet only 2 of 7 such items were relevant; 3 of the 10 relevant items carry no signal at all (active exploits, phishing, liability for AI). Once used to change the rules, these labels stop being an unbiased measure.

**Correction made the same day** (`nlp/allarme.py`): bills not yet under examination −2; the name of an act already in force ("Digital Services Act") and the verb "act" no longer count as a new law; new signals for attacks under way (+2), scams under way (+1) and proceedings opened by an authority (+1); newsletters and conferences −1. On the second sheet, now a tuning set, precision goes from 7/22 to 9/17 and recall from 7/10 to 9/10; on the first sheet nothing changes (21/34 and 21/26). Some new signals rest on one or two labels, so these figures are optimistic. The NGO point was kept: without it the first sheet loses 5 of the 21 relevant items found.

---

## Third Sheet (2026-12-29)

43 items labeled by hand, drawn mostly from NGOs, "Privacy e Dati", "Lavoro" and "Decisioni Istituzionali", and split before labeling: 20 for tuning, 23 opened once after the rules were final.

Changes: the NGO point counts only if the item has a specific theme; events, open letters and reader guides lose a point; mass violence and "surveils" add one; "privacy" alone counts only in the title; data breaches moved from "Privacy e Dati" to "Cybersicurezza"; stricter semantic thresholds for three themes; new terms for "Sorveglianza", "Decisioni Istituzionali" and "Privacy e Dati"; job offers hidden.

| Shown items | Tuning labels, before → after | Held-out items, before → after |
|---|---|---|
| Marked ≥ 3 and really relevant | 36 of 60 → 35 of 51 | 6 of 13 → 4 of 8 |
| Relevant items found | 36 of 44 → 35 of 44 | 6 of 8 → 4 of 8 |
| Specific and cross-cutting themes, F1 | 0.44 → 0.51 | 0.43 → 0.44 |

**The gain seen on the tuning labels is not confirmed on held-out items**: there are fewer false alarms, but two relevant items are lost, and themes are unchanged. With 22 shown items the uncertainty is very wide (weighted precision 0.52, 95% interval 0.08–0.87). Items marked ≥ 3 in the whole corpus drop from 662 to 518. On the old theme gold set F1 is stable (0.75 → 0.74).

Word rules seem close to their limit: relevance often depends on meaning (a veto, a patent proposal) and not on a listed word. A small trained model does not do better either, see below.

### Small model tried and not adopted (2026-12-29)

Logistic regression, SVM and random forest on the 140 shown items with a label (52 relevant). Inputs: the signals of `nlp/allarme.py` with source and themes, the MiniLM embedding of title and first 400 characters, or both. AUC: 0.5 is chance, 1 is perfect. Precision is compared at the same number of flagged items.

| Test | Rules | Logistic on signals | Logistic on text |
|---|---|---|---|
| Learn from sheets 1–2, test on sheet 3, signals and rules as they were before sheet 3 | 0.72, 12 of 22 | 0.72, 12 of 22 | 0.54, 8 of 22 |
| Learn from everything but the held-out items, test on those 22 | 0.62, 4 of 8 | 0.74, 4 of 8 | — |
| Cross-validation on all labels (favours the rules, tuned on most of them) | 0.82, 39 of 59 | 0.77, 34 of 59 | 0.57, 26 of 59 |

- **Same quality as the rules, less transparent**, so the rules stay. The 0.12 gap on 22 items is within chance (95% interval −0.01 to 0.29).
- **Text embeddings carry almost no information about urgency**: they encode the topic, not the importance. Random forest and SVM are worse than logistic regression.
- **Themes**: a classifier on embeddings scores F1 0.37 on sheet 3 against 0.40 for the rules of the time.
- **More labels help slowly**: AUC on unseen items goes from 0.67 with 30 labels to 0.77 with 112, still rising.
- To check on the next sheet: the point for "Riforma o nuova legge" has no measurable effect (4 relevant of 12), while tech press and blogs are relevant less often (8 of 39).

**More text and other data tried on the same day, no measurable gain.** 40% of shown items only have the feed excerpt (under 400 characters). Full articles fetched for 54 of the 64 short labeled items move the rules from 39 of 59 to 40 of 60; reading 1,500 or 3,000 characters finds up to 3 more relevant items with 5 more false alarms. Adding to the logistic regression the number of other sources covering the same story, the source, the area, the age, the source tier or the number of names leaves AUC at 0.75–0.76 (0.76 without).

Worth retrying at about 300 labels. A language model that reads the meaning is the untested alternative.

### Reasons sheet (2026-12-29): no rule changed

33 labelled items on which the rater and the radar disagree, with the reason for the vote.

- **Votes 3 and above (13 items): usable.** Reasons are spread: useful to NGOs (4), sets a precedent (3), changes rules or rights (3), affects many people (2). One vote was withdrawn (3 → 1) and is updated in `etichette_2026-12_verifica.csv`.
- **Votes 1 and 2 (20 items): not usable yet.** 16 have the same reason, "useful to NGOs", which belongs to the other menu. Clarified by the rater the same day, see below.
- **Signals suggested by the usable half**, each tried as +1 on the 140 labelled and visible items (today 39 right out of 59 flagged, 39 found out of 51): guidance and opinions from authorities 42/64 and 42/51, but on 5 items only; government or ministry in the title 41/63; courts 40/62; vetoes and approvals 41/62. All were tried on the items that suggested them, so the real gain would be smaller. None adopted.
- **The rater is consistent**: among 75 pairs of similar labelled items, 9 fall on opposite sides of the relevance threshold. One is the same fine reported by two sources (Xandr, votes 4 and 1).

### Type of news and same event (2026-12-29)

Criteria given by the rater: decisions, fines, reports, research, calls to action and campaigns have a high impact; curiosities, reflections and further reading have a low one, even when useful to NGOs. A ruling counts more than an update on the proceeding. News about the same event must be grouped, but each item keeps its own score.

**Urgency** (`nlp/allarme.py`), on the 140 labelled and visible items: from 39 right out of 59 flagged to 41 out of 58, found 39 → 41 out of 51. All the labels were used for tuning, so this is optimistic. In the whole corpus relevant items go from 518 to 491.

| Signal | Points | Relevant among the labelled |
|---|---|---|
| Final decision (ruling, veto, settlement) | +1 | 5 of 7 |
| Report or research | +1 | 3 of 4 |
| Appeal or campaign | +1 | no labelled item: follows the rater's criterion, not measured |
| Reflection or curiosity | −1 | 0 of 6 |
| Intermediate step (complaint, class action, AG opinion) | −1 | 0 of 4 |

- **Every fine is relevant** (rater's decision, 2026-12-29): at least 3, whatever the amount. Below 5 million the point does not add to the NGO one, so a small fine alone never reaches 4. This goes against earlier votes (8 of the 10 small fines had 1 or 2), so on the old labels precision drops: 43 right out of 68 flagged, 43 found out of 51. In the whole corpus relevant items go from 491 to 527.
- **Two errors fixed on the way**: "€ 50 Mio" was read as 50 euros, and phrases like "fine del lavoro" or "no fine issued" counted as fines. Fines by privacy authorities are no longer discarded when the title has no theme word (3 recovered).
- **Depth is not in the score.** The text length measures what the feed gives, not the depth: relevant NGO items are 10 of 27 among texts over 2,000 characters and 21 of 34 among shorter ones. It only breaks ties when choosing which item of a group to show first.

**Same event** (`nlp/fatti.py`): similarity alone fails (most pairs above 0.75 share the topic, not the event), so rare words shared by the titles are required too. Thresholds were set by reading the candidate pairs: 24 groups, 51 items, 1 wrong group (two NIS2 articles). Some real pairs are missed, mainly when titles share no names.

---

### Local language model tried, not adopted (2026-12-29)

Qwen3.5-4B (Apache 2.0 weights, 3-bit file, run locally with llama.cpp) on the 140 labelled items the radar shows. The instructions came from the rater's written criteria and were not adjusted to single votes.

| Method | Flagged | Right | Found (of 51) | AUC (95%) |
|---|---|---|---|---|
| Rules (tuned on these labels, so optimistic) | 68 | 43 | 43 | 0.86 (0.79-0.91) |
| Model answers 11 yes/no questions with a quote, fixed points | 73 | 37 | 37 | 0.70 (0.61-0.78) |
| Model gives the score (expected value, top 68) | 68 | 33 | 33 | 0.68 (0.60-0.77) |
| Rules + model score (top 68) | 68 | 39 | 39 | 0.83 (0.76-0.89) |

- Asked for a score, the model says 3 for 108 items out of 140.
- 110 quotes out of 125 were really in the text; a yes without a real quote is ignored.
- Speed: about 3 s per item on a 4 GB graphics card, about 25 s on the processor alone.
- The model does not add anything to the rules here. Its answers on the fourth sheet were saved before labelling, as a fair test on new items. A larger or fully open model (Apertus) is still untested.

### Positioning map (2026-12-29)

**Checked and rebuilt.** The old map ranked the NGOs on Technical–Legal exactly like the values assigned by hand (rank correlation 1.0), matched keywords inside other words ("api" in "rapid"), and placed NGOs that cite no place according to their profile. The new one (`nlp/posizionamento.py`) uses only the NGO's articles of the last 12 months:

- **Italy–World:** (places in the rest of the world − Italian places) / places cited; Europe is 0. No place cited, no value.
- **Technical–Legal:** (legal words − technical words) / (words found + 1). No word found, no value. An area corrected by hand prevails over the places cited.
- The NGO is the mean of its articles, with a 95% interval (Student's t). It needs at least 5 usable articles on each axis; the others are listed below the map.

Technical–Legal was checked on 101 articles read and judged by Claude, not by a person (`data/utils/posizionamento_giudizi.csv`). The words were chosen after reading the first group; the second was drawn later. Area under the curve, 0.5 = chance:

| | First group (59) | Second group (42) |
|---|---|---|
| Legal vs technical | 1.00 | 1.00 (old map 0.94, its keywords alone 0.67) |
| Legal vs all the rest | 0.97 | 0.84 |
| Technical vs all the rest | 0.95 | 0.97 |

**Limits:** only 6 technical articles in the second group; Italy–World has not been checked against judgments; some feeds only give the opening of the article; the closing line added by WordPress feeds is removed, because it made every EDRi article cite "Europe" and every Good Lobby one "Italia". With the whole articles 10 NGOs are on the map.

### Whole articles from the NGO feeds (2026-12-29)

9 of the 15 NGO feeds carry the whole article, but only the summary was kept. Tried on 104 articles already archived:

| | Whole article used everywhere | Kept apart (adopted) |
|---|---|---|
| Urgency changed | 7 | 0 |
| Themes changed | 32 | 0 |
| Off-topic articles let back in | 15 (prisons, war crimes, carbon credits) | 0 |

One word at the end of a long article is enough for the umbrella theme, and some articles open with a byline instead of the lead. So `articolo_completo` is a separate column, used only for places cited, positioning and search. The archive keeps both versions of the 104 articles; the analysis uses the latest one for each address.

The Privacy Network feed truncates its articles even in the full version, so they are read from the public WordPress API of its site (`API_ARTICOLI` in `scrapers/scraper_ong.py`; allowed by robots.txt). All 7 of its articles of the last year became usable, and the NGO entered the map without lowering the threshold. Privacy International's feed carries only titles.

**To watch:** if a site changes details in the body every day, the archive gains a version each time. Nothing changed between two downloads a few minutes apart; check again after some nightly runs.

### Early signals (2026-12-29)

A signal is linked to a news item with the same rules as `nlp/fatti.py` (rare words in both titles, similar text, at most 14 days apart), with a lower similarity threshold (0.70 instead of 0.75) because a post describes the event in other words. Chosen by reading the pairs of the first 39 signals: the only true one scores 0.75, the first wrong one 0.56. One pair is not a measure.

**Known miss:** the EU ban on nudification apps, where the two titles share no word. The count of signals "ahead of the news" is therefore a lower bound, and it also depends on what the radar's own sources cover.

## Planned Improvements

### Domain-Adapted NER

Fine-tune `it_core_news_md` on a manually annotated corpus of privacy and AI governance documents using spaCy's training pipeline. Annotation target: 200–300 documents covering GDPR enforcement decisions, DPA rulings, and civil society position papers.

As a complementary approach, evaluate legal-domain language models as backbone encoders:
- **Legal-BERT** (Chalkidis et al., 2020) — pre-trained on EU legislation and court decisions
- **EUR-Lex-BERT** — trained on the EUR-Lex corpus of European legislative text
- **MultiLegalPile models** — multilingual legal pre-training covering multiple EU jurisdictions

### Multilingual NER Without Translation

Replace the current translate-then-process approach for English, French, and Spanish sources with a multilingual NER model (`xlm-roberta-base` fine-tuned on CoNLL/WikiAnn NER). This eliminates translation-induced entity loss and handles cross-lingual entity variants natively.

### Relation Extraction

Extend the pipeline to extract subject-verb-object triples from document text, representing not only which entities appear in a document but how they interact — for instance, which authority sanctioned which company under which article. Candidate approaches: spaCy dependency parsing for lightweight extraction; fine-tuned transformer models (e.g. REBEL) for higher recall.

### Topic Modelling and Dynamic Themes

*Implemented (2026-09-20 → 2026-09-30).* BERTopic (shared MiniLM embeddings → UMAP → HDBSCAN → c-TF-IDF) runs offline as a **discovery** layer; it does not replace the curated lexicon. Clusters are statistical and shift between runs, so they are never tracked directly. Instead:

- **Two-level registry** (`data/utils/temi.csv`): 10 macro-themes (two added on 2026-12-28: *Lavoro*, *Decisioni Istituzionali*, not yet measured on labels) stay fixed, so long-term trends remain comparable and the gold-set codebook stays stable; sub-themes (`padre` = a macro-theme) are added over time, each with `stato` (attivo/candidato/dismesso), `dal` (introduction date) and `origine` (manuale / `bertopic#N: keywords`).
- **Topic ↔ registry comparison**: for each discovered topic, `confronta_con_temi()` measures the share of its documents already tagged with each theme (from the persisted `temi_rilevati`). The result is easy to explain and needs no new similarity threshold: *covered* (a sub-theme ≥ 50%), *sub-theme candidate* (a macro-theme ≥ 50%, no sub-theme), *outside lexicon*.
- **Human approval**: promotion happens from the dashboard (Topic Emergenti tab), with validation and backup; nothing is added automatically.
- **Parent propagation**: a sub-theme match also tags its parent (`metodo: da_sottotema`), so macro-theme counts remain complete.
- **Retroactive application**: processed data is regenerated from raw on each run, so a new sub-theme covers the whole archive; its `dal` date is shown in the trends so the reader knows that the earlier part of the series was reconstructed after the fact.

Open follow-ups: calibrate sub-theme thresholds with targeted gold labels (a small per-sub-theme worksheet); optionally match topics across BERTopic runs (centroid similarity) to follow a candidate over time before promoting it.

### Linked NGO (dropped)

Decided on 2026-12-29: no direct link between an NGO and a news item. The network map connects news to themes and themes to NGOs. The notes below are kept as a record.

The "ONG collegata" label was removed on 2026-12-24: it counted generic profile keywords, and disagreed with the actual publisher in 61% of NGO documents. A reliable version should separate three facts: who **published** a document (known), who is **named** in it (exact names and aliases, whole words), and who **works on the same theme** (shared themes, shown as a suggestion, never as a link). It needs a small hand-labeled sample to measure precision before returning to the dashboard. `nlp/entity_linking.py` was removed on 2026-12-29, when the network graph moved to the radar themes.

Tried on 2026-12-29, on 434 news items from other sources and 590 NGO documents:

| Signal | Result |
|---|---|
| NGO named in the news item | 0: most texts are summaries of about 370 characters |
| NGO article linking to an archived news item | 0 |
| Same event (`nlp/fatti.py`) | 1, correct |
| Same dossier (15 hand-written term groups, last 6 months) | 38 of 292 items; broad terms such as "health data" are often wrong |
| Similar text and a shared theme (as in `nlp/ricerca.py`, threshold 0.65) | 134 items, many wrong: one generic article takes 47 of the 67 links above 0.75 |
| Same, without NGO articles that attract more than 3 items | 18 links above 0.73 on 16 items, mostly sensible when read |

Design considered, not adopted: certain links (named, linked, same event) kept apart from proposals (similar text without the generic articles), each with its reason and confirmed or removed by hand. The threshold was chosen by reading these same examples, so it still has to be measured on about 40 judged links.

### NGO Testimony Integration

Incorporate structured first-person input from monitored organisations (position statements, declared priorities) published as their own words and kept apart from the news. The earlier idea of using it to train the NGO–news link was dropped together with that link. Today the operator can only add NGO documents by hand (Campagne ONG).

---

## Implementation Status

| Feature | Status |
|---------|--------|
| Text cleaning + blacklist | Implemented |
| HTML/entity stripping + WordPress feed-footer removal (`pulisci_html`, processed layer only — raw text and its `hash_contenuto` id stay untouched) | Implemented (2026-09-30) — ONG 290/307, rss_eu 8/70, tech_news 283/330 texts cleaned |
| NER (spaCy `it_core_news_md`) | Implemented |
| TF-IDF keyword extraction (bilingual IT/EN stop words, HTML/web junk excluded) | Implemented |
| Curated theme lexicon for temporal trends (`data/utils/temi.csv`) | Implemented (2026-09-20) |
| Hybrid theme tagging (exact lexical + semantic embedding, `nlp/theme_matching.py`) | Implemented (2026-09-20) — per-theme semantic thresholds in `temi.csv` (`soglia` column), calibrated via `nlp/valuta_temi.py` |
| Two-level theme registry (10 stable macro-themes + dynamic sub-themes; `padre`/`stato`/`dal`/`origine` columns in `temi.csv`) | Implemented (2026-09-30) — see "Topic Modelling and Dynamic Themes" above |
| Sub-theme threshold calibration | Planned — per-sub-theme gold labels; until then, the conservative option is `soglia = 1.0` (exact terms only) |
| Theme gold set for objective P/R/F1 tuning | Labeled (2026-10-01): 110/129 docs, 107 evaluable. `valuta_temi.py --gold` reports micro/macro P/R/F1, exact match, per-theme TP/FP/FN, a global-threshold sweep and the best threshold per theme. First result: hybrid micro F1 0.646 vs lexical-only 0.553 (recall 0.607 vs 0.468, precision stable ~0.68). Stratified, edge-heavy sample: use it to choose thresholds, not as a corpus-wide estimate |
| Fuzzy entity deduplication (SequenceMatcher) | Implemented |
| Document deduplication by URL | Implemented (2026-12-24) — replaces embedding + DBSCAN clustering, which dropped distinct acts with similar wording |
| Geographic classification | Implemented |
| Sentiment analysis | Removed (2026-12-24) — a product-review model, misleading on legal and policy text |
| Alert level (rules with reason, `nlp/allarme.py`) | Implemented (2026-12-24) — replaces a classifier trained on 10 labels |
| Urgency 1–5 and discard reasons (`nlp/allarme.py`, `nlp/rilevanza.py`) | Implemented (2026-12-28) — tuned on 98 hand-made labels |
| Umbrella theme "Diritti Digitali" (every pertinent document) | Implemented (2026-12-28) |
| Specific themes from title and first 300 characters, institution names masked | Implemented (2026-12-28) — precision 0.20 → 0.31 and recall 0.64 → 0.54 on the 91 general items; 0.64 → 0.80 and 0.82 → 0.71 on the gold set. Chosen on these same labels, so optimistic |
| Cross-cutting themes *Lavoro*, *Decisioni Istituzionali* (exact terms at the start of a word) | Implemented (2026-12-28) — accuracy not measured yet |
| Local translation EN/DE/FR → IT (`utils/traduzione.py`) | Implemented (2026-12-24) |
| English seed terms in `temi.csv` | Implemented (2026-12-24) — hybrid micro F1 on the gold set 0.660 → 0.709 (recall 0.626 → 0.776) |
| Linked NGO | Research papers: implemented (2026-12-29, `nlp/ricerca.py`). News: dropped, see above |
| Gazzetta Ufficiale / CJEU NLP integration | Implemented (2026-08-31) |
| GDPR fines structured layer | Planned (scraper not yet implemented — see FONTI_AGGIUNTIVE.md) |
| Domain-adapted NER | Planned |
| Multilingual NER without translation | Planned |
| Relation extraction | Planned |
| BERTopic topic modelling (discovery layer, `nlp/topic_discovery.py` → dashboard "Topic Emergenti") | Implemented (2026-09-20) — offline/periodic, exploratory; reuses shared MiniLM embeddings, UMAP `random_state` fixed, HDBSCAN `leaf` |
| Legal language model integration | Planned |
| NGO testimony, as its own content | To be designed |
