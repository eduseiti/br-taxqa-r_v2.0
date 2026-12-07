# Explorer: the "Experiments" view

**Generated:** 2026-11-29 23:02:36 (local time, from `date +%Y%m%d_%H%M%S`).
**Page:** `docs/explorer/index.html`, a third tab after "Questions" and "Corpus" (`#/x`).
**Narrative:** `scripts/report/experiments_catalog.yaml` (in git, hand-written).
**Data:** `scripts/report/build_experiments_data.py` (≈ 1 min, no API calls) → `docs/explorer/data/experiments.js`
(gitignored like the rest of `docs/explorer/data/`, 0.78 MB).
**Extends:** `docs/20261109_123355_dashboards_and_explorer/20261115_145149_corpus_and_question_explorer.md`. The other two views are unchanged.

## 1. Purpose

The question and corpus views follow **one question or one document** through the pipeline. The new view follows
**the research itself**:
- what was done, in what order;
- what each experiment asked and found;
- which conclusions stand, and which experiments support each one.

It is split, as asked, into **retrieval quality** (the legal-provision test, no LLM) and **answer quality** (nugget
scoring with the LLM judge).

## 2. What it shows

### 2.1 Overview (`#/x`)

| Part | Content |
|---|---|
| Introduction | the research question and the two kinds of evaluation; counts of questions, strategies, embeddings, generators and scored runs |
| What we concluded | 9 conclusions, each with a verdict (✓ supported, ◐ partly supported or generator-dependent, ✗ hypothesis not supported, ⚙ method check), a short summary with the key numbers, and links to the experiments that support it |
| Two timelines | **Retrieval quality** (10 entries) and **Answer quality** (12 entries), in date order. Each entry has its date, its kind (experiment, analysis, control, method change) and its one-line result. |
| Open items | what is still missing (budget sweep of answers, generation vs tier, judge calibration, …) |

The conclusions:
1. ✓ S2 retrieves the cited law much better than S1.
2. ◐ S2 also gives better answers, but by little, and not for every generator.
3. ◐ The S2 gain comes from fine-grained citations, and from better use of the context.
4. ✗ Groupings (S3) and the caput sentence (S2c, S4) add nothing over S2.
5. ✓ A better embedding ranks better and gives better answers, though 4k recall barely moves.
6. ✓ Answers are capped by what the cited law says and by how much of the context generators use.
7. ✓ The value of retrieval falls as the generator's own knowledge rises.
8. ◐ Binary recall is as good a predictor of answer quality as the token-weighted metrics.
9. ⚙ The corpus and matcher fixes did not change any conclusion.

### 2.2 The experiments (`#/x/<id>`)

| Track | Entries (date) |
|---|---|
| Retrieval | corpus and strategies (10-08) · design of the legal-provision test (10-13) · RIR/1999 exclusion (10-22) · S1 vs S2/S3/S2c/S4 at five budgets (10-23) · gemini-embedding-2 gate (11-08) · fix A (11-15) · scoring granularity (11-22) · fix B (11-22) · A1 token-weighted metric (11-22) · S3 grouping chunks (11-22) |
| Answers | nuggetization (10-21) · generation pilot (10-23) · first full evaluation, S1 vs S2 (10-23) · S3/S2c/S4 vs S2 (10-23) · closed book vs retrieval (10-23) · robustness (10-23) · the ceiling: context support, utilisation, oracle audit (10-24) · answers with Gemini (11-08) · S2 − S1 by citation granularity (11-22) · which retrieval metric tracks answers (11-22) · A2 in-text citations (11-22) · A3 GPT-6.2 Sol (11-22) |

Each experiment page has:
- the **question** it asked;
- the **setup**: what changed, what was held fixed, which data, and the cost where known;
- the **results**, built from the result tables (§3);
- the **reading** and the **conclusion**;
- links to the conclusions it **supports**, to the experiments it **follows from** and those it **led to**;
- the **source notes** in `docs/`. These are links when the page is opened from `file://`; on the HF Space, where
  the notes are not published, they are shown as paths.

"◀ previous / next ▶" walks through a track in date order.

### 2.3 The result blocks

| Block | Shows | Source |
|---|---|---|
| Retrieval curve | a metric against the token budget (or k), one line per strategy, one panel per embedding; hover shows every value at a budget; a "values" table under it | `metrics.csv` of both embeddings (`v3_either_containment_merge_skip`, gold = all) |
| Retrieval pairs | paired differences with 95% bootstrap CI and permutation p, as a table with a forest plot (filled dot = CI excludes 0) | `comparisons.csv`; Gemini − jua computed as in `build_dashboard_data.py` |
| Run grid | run means per generator × context (V_strict as a heat table; contradictions, abstentions as shares) | `nuggets/scoring/tables/…/runs.csv` |
| Answer pairs | paired V_strict (or other metric) differences with bootstrap CI, permutation p and chapter-cluster CI, as a forest table | `comparisons.csv`, `slices_comparisons.csv`, `crossset_comparisons.csv` |
| Table | selected columns of an analysis table | e.g. `sol_report/t1`–`t12`, `utilisation_runs.csv`, `ctxsupport_runs.csv`, `judge_agreement_*.csv`, `perturbation_s1_s2.csv` |
| Examples | the questions that gain and lose most between two runs, linked to their question page | `per_question.csv.gz` (V_strict per run and question) |
| Inline | small tables whose numbers come only from a note (RIR/1999 ablation, nugget gate) | the catalog |

**The explorers link up.** An example question opens `#/q/<n>`, the full trace of that question: nuggets, gold
segments, retrieval, both answers. So the reader can go from a conclusion, to an experiment, to the questions behind
its numbers.

### 2.4 Data pages

- **Retrieval data** (`#/x/data/retrieval`): any metric of the evaluation. Choose the embedding, the gold level
  (document, article, provision), the view (budget, unit), the question slice (explicit/embedded, statutory/non-
  statutory, annexes, whole-article/sub-article) and the metric. It shows the curve, the values per strategy, and the
  paired comparisons at a chosen cutoff: S1→S2, S2→S3, S2→S2c, S3→S4, S1→S2c and jua→Gemini per strategy.
- **Answer data** (`#/x/data/answers`): every scored run as a generator × context grid. Choose the metric
  (V_strict, V, W, A_strict, contradictions, abstentions, answer length) and the sample (full set or the 30-question
  pilot). Below the grid, any two runs of one generator can be compared:
  - the paired statistics, when `comparisons.csv` holds that pair (it holds the planned pairs only);
  - for every pair, the per-question counts (better, worse, unchanged) and the largest gains and losses.

## 3. How the numbers stay right

- The narrative and the numbers are kept apart:
  - **text** (questions, setups, readings, conclusions) is in the catalog. Its numbers are copied from the dated
    notes named in `sources`;
  - **charts and tables** are read from the result tables by the builder at build time.

  A rerun that changes a result table changes the blocks. The text must then be checked against the notes.
- The builder **stops** with a message when:
  - an experiment id, an evidence link or a source note does not exist;
  - an `answer_pairs` row matches no row, or more than one, in its table;
  - a table column or a filter column is missing, or a filter leaves no rows;
  - a retrieval curve has no values, or an examples block lacks per-question scores.
- **Checked against the notes while writing the catalog:**
  - the perturbation table shows that Sabiazinho-4's and Sol's S1 → S2 differences change sign in some replicates.
    The robustness conclusion now restricts "the sign never flips" to Luna, Sabiá-4 and Terra, as the phase-5 note
    does.
  - the Gemini − jua pairs show something the earlier summaries do not stress: Gemini's article-recall gain is
    significant at **1k and 16k** for S1 (+0.039, +0.031) and at 1k for S2 (+0.042). Only at 4k is it n.s., and S2
    at 16k is −0.011 (n.s.). The conclusions quote the 4k figure, which is the condition of the answer runs.

## 4. Build and use

```bash
.venv/bin/python scripts/report/build_experiments_data.py   # ≈ 1 min (75 s of it: the Gemini − jua bootstrap)
xdg-open docs/explorer/index.html#/x
```

Inputs:
- in git: `metrics.csv`, `comparisons.csv` and the nugget tables and analyses, `segmented/chunks_all.csv.gz`, the
  nugget set, the dataset;
- **not in git:** the retrieval evaluations' `per_question.csv.gz`. Regenerate it with
  `rag.py evaluate --token-metrics`, or download it from the HF evaluation repo (`runs/`).

The view needs only `data/experiments.js`. It works without the question-trace and explorer data; only the question
links need those.

**Adding an experiment:**
1. add an entry to `experiments_catalog.yaml`, with its blocks pointing at result tables (the block types are
   listed at the top of the file);
2. add its id to the `evidence` of the conclusions it supports;
3. rebuild.

**HF Space:** `scripts/release/push_space.py` uploads `docs/explorer/data/` as it is, so the next push includes
`experiments.js`. The file is now in its `REQUIRED` list. **Pushed on 2026-11-29** from git `321ea11` (clean):
`push_space.py --delete-extra` → Space commit `cc3b3dd`, 1 new file (`data/experiments.js`) and 1 changed
(`index.html`); recorded in `release/hf_release.json`. **The Space is public** (`private: False`; the direct URL
answers without a login). The script does not change visibility, so this was set on the Hub after 2026-11-22.
The Space note (§4) planned to keep it private until the final release, because it shows the answers, labels
and contexts that repo B keeps behind its gate.

## 5. Checks

Headless Chrome (`google-chrome --headless`, screenshots from the scratchpad):
- all 22 experiment pages, the overview and both data pages at 1,300 px: no console errors, every block rendered;
- the overview and the Sol page at 390 px: wide tables scroll inside their frames;
- the Gemini page with the dark scheme;
- the question view (Q350) still renders.

Fixed after looking at the screenshots:
- the charts grew with the page width (oversized text): capped at 640 px;
- y-axis ticks fell on values like 0.13 and 0.38: now nice steps;
- timeline summaries were cut at a colon;
- two answer entries were out of date order.

## 6. Files

| File | Change |
|---|---|
| `docs/explorer/index.html` | "Experiments" tab, routes `#/x…`, CSS, view code (Markdown subset, line chart, forest table, blocks, pages) |
| `scripts/report/experiments_catalog.yaml` | new: intro, 9 conclusions, 2 tracks, 22 experiments, open items |
| `scripts/report/build_experiments_data.py` | new: reads the catalog and the result tables, checks them, writes `experiments.js` |
| `scripts/release/push_space.py` | `data/experiments.js` added to `REQUIRED` |

## 7. Update (2026-11-29): a summary page first

**Request (user):** the first version was too fine-grained. The view should open on a summary of the main results,
each shown with one material of the kind of:
- figure 4 of `docs/20261024_145130_results_reports_and_paper/20261122_231441_results_with_sol_granularity_citations_and_answer_quality.md` §3 (answer quality at
  4k, closed book vs retrieval);
- the "All three levels" table of its §2.1 (recall of the cited law at the document, article and provision levels).

**New layout of `#/x`:** four tabs:

| Tab | Route | Content |
|---|---|---|
| **Summary** (new, the default) | `#/x` | five headline results, one card each |
| Conclusions & timelines | `#/x/all` | the former overview (§2.1); `#/x/c:<id>` still opens it at one conclusion |
| Retrieval data | `#/x/data/retrieval` | unchanged |
| Answer data | `#/x/data/answers` | unchanged |

**The five headline results.** Each card has a short text with the key numbers, one or two visuals, and "Details"
links to the experiment pages.

| # | Headline | Visual (block type) |
|---|---|---|
| 1 | S2 is the best segmentation | the five strategies at 4k (jua): article recall, provision full-hit recall, provision token recall, noise share and mean answer V_strict, best value in bold (`strategy_summary`); S2 − S1 answers for all five generators (forest table) |
| 2 | gemini-embedding-2 is better than jua-4b-mixed for retrieval | jua vs Gemini for S1 and S2: MRR, top-10 recall, 4k article recall, 4k provision token recall (Δ with permutation p), context support, Luna's and Sabiá-4's answers (`embedding_summary`) |
| 3 | The referred documents do not hold all of the answers' gold nuggets | a stacked bar of the oracle audit: 212 vital nuggets, 57 questions; phase-5 note §10.3 (`stackbar`) |
| 4 | The frontier GPT models answer better from memory than with a 4k retrieval context | **figure 4, rebuilt interactive** (`dotplot_4k`): V_strict and contradictions per generator for closed book, S1/S2 jua, S1/S2 Gemini and oracle. The markers are those of the PNG; the S1/S2 colours follow the explorer's strategy colours. Hover shows each value; a values table sits below. |
| 5 | … but from memory they cannot cite back the referred documents | **the "All three levels" table** (`levels_table`): Source × Document / Article / Provision, recall with the at-least-one share in parentheses. The S1/S2 jua contexts and the five closed-book generators are shown by default, as in the report. Chips add the Gemini contexts, the in-text citations of the S2 RAG answers and those of the oracle answers. |

**Data.**
- Figure 4's numbers come from `runs.csv`, already in the data.
- The three-level table is read from `sol_report/t6_citations_vs_retrieval.csv`. The builder stops if a row is
  missing at any level.
- The context-support table (`ctxsupport_runs.csv`) is new in `experiments.js`.
- The audit counts of the stacked bar are in the catalog, as they exist only in the note. The builder checks that
  they add up to 212.

**A wording fix found while building card 1.** The table shows S2c (0.302) and S4 (0.300) with a slightly higher mean
answer V_strict than S2 (0.297), and S3 with the highest article recall (0.507 vs 0.503). The card therefore no
longer says the variants "match S2 at best". It says:
- they differ from S2 by at most 0.014 V_strict, none significant;
- S2 is the simplest strategy at the top;
- the caput sentence costs retrieval (S2c < S2, S4 < S3 by 0.02, significant).

**Checks (headless Chrome):**
- the summary at 1,300 px and 390 px, the conclusions tab, a conclusion link and an experiment page: no console
  errors.
- Fixed after looking:
  - Sol's closed-book mark was hidden under its oracle diamond (0.445 vs 0.446). The diamond is now drawn first.
  - On a phone the summary charts shrank until their text was unreadable. They now keep a 460 px minimum and
    scroll sideways.
  - The heat shading of the strategy table was uniform, since the values are close. It was removed; bold marks
    the best value.

## Update 2026-12-07: retrieval judged by the gold nuggets

The question view now shows, under each gold nugget, an **ANSWERS** strip (the existing one: final answers) and a new
**RETRIEVAL** strip (retrieved contexts). Its Retrieval section has nugget columns and a nugget × run grid. The
Retrieval data page has a **Gold** switch, "legal provisions" / "gold nuggets". Data: `nugret` in `experiments.js`
(`build_experiments_data.py`, `nugget_retrieval()`). Details and first results:
`docs/20261207_123916_changes_before_publication/20261207_145352_retrieval_evaluation_by_gold_nugget_support_plan.md` §7.
