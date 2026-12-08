# Explorer clarity rework: definitions, captions and reading guides for readers new to the study

**Generated:** 2026-12-08 11:24:13 (local time, from `date +%Y%m%d_%H%M%S`).
**Built from:** git `8d97a08` plus the uncommitted changes listed in §5.
**Page:** `docs/explorer/index.html`. Data: `docs/explorer/data/experiments.js`, rebuilt by
`scripts/report/build_experiments_data.py` (≈ 2 min, no API calls).
**Published 2026-12-08:** HF Space `eduseiti/BR-TaxQA-R-explorer` `7145e34` and repo B `919f964`, built from git
`7112cca` (§7).

## 1. Why

After the 2026-12-08 Space update
(`docs/20261024_180016_hugging_face_release/20261208_005640_hugging_face_update_retrieval_by_gold_nuggets.md`), the
user found the explorer hard to read without knowing the experiments. "Experiments › Retrieval data" was the example:
- one introductory sentence mentioned a "budget view" and a "unit view", but no control was named that way (the
  control was "View: budget | unit");
- there was little hover help;
- the charts had no title, no y-axis title and no statement of the metric, the level or the question set.

The aim of the rework: every number on the page says what it is, and every term has a definition the reader can
reach in one hover.

## 2. What changed, everywhere

| Piece | What it does |
|---|---|
| **Glossary** (`GLOSS` in the page, about 90 entries in 10 groups) | One definition per term, metric and setting: the study, the strategies, retrieval and context, the gold references, the retrieval metrics (with formula and "higher / lower is better"), the slices, nuggets and scores, the kinds of context, the models, and the statistics. Definitions were checked against the code (`ragpipe/evaluation.py`, `ragpipe/metrics.py`, `nuggetizer/scoring.py`, `ragpipe/context.py`). |
| **Hover popover** | An instant popover replaces the browser's slow tooltip. It shows: a glossary entry (`data-g`), a free-text tip (`data-tip`), or any existing `title`, which is converted on hover so every earlier tooltip now shows the same way. On touch screens it closes after 3 s. |
| **Terms in the text** | Dotted-underlined words show their definition on hover. A click opens the Glossary at that entry. The text helper `rich()` turns `{{key}}` or `{{key|text}}` into such terms. |
| **Controls** | Each control label has a (?) with its definition. Chips can carry their own definition (e.g. each strategy, each level, each view). |
| **Column headers** | Every table header in the Questions and Corpus lists, the question page, the data pages and the experiment blocks has a definition on hover. The catalog's free-form `table` blocks get one by keyword (`LABEL_G`). |
| **Comparison (forest) tables** | Header help (n, mean a, mean b, b − a, 95% CI, p, cluster CI, the scale), a legend line under every table (filled dot = CI excludes 0), and one sentence per row on hover ("b is higher; the 95% CI excludes 0…"). |
| **Line charts** | A y-axis title (the metric), an x-axis title ("context size (token budget)" or "k = number of distinct units…"), and a hover box headed by metric, cutoff and embedding. Each chart has a caption written from the definitions: the metric in one sentence, the view, level, embedding and slice (each a term), and the number of questions. The legend shows each strategy's definition on hover. |
| **Pipeline diagram** | Question → Chunks → Ranking → Context → Answer, each stage marked with how it is judged. Shown in full on About and as a strip on the other pages, with that page's stages highlighted. |
| **Navigation** | New **About** page (now the landing page when the URL has no hash) and **Glossary** page (`#/g`, `#/g/<key>`, with a filter box). The nav wraps on narrow screens. |

## 3. Page by page

- **About** (`#/about`): what the study asks, the pipeline and where it is judged, what each part of the explorer
  answers (Experiments, Questions, Corpus, Glossary), and the setup in numbers.
- **Experiments › Retrieval data** (the user's example), rewritten:
  - a plain-language lead (no LLM is involved) and a pipeline strip;
  - an open "How to read this page" box (it remembers if it was closed) with a worked example;
  - controls in two labelled steps:
    1. "What counts as good retrieval": *legal provisions* or *gold nuggets*.
    2. "Which numbers": embedding, **ranking cut**, gold level, questions, metric.
  - The ranking cut is now named: **"context within a token budget (budget view)"** vs **"top-k distinct units
    (unit view)"**. The unit view is disabled at the provision level, where it does not exist (choosing it there
    used to break the page).
  - The metric list is grouped by question: Did the cited texts reach the context? How much of the context is
    relevant? How big is it? How high are the cited texts ranked?
  - A definition box under the controls defines the current metric (sentence, formula, direction), the cut, the
    level, the question set (with n) and the embedding.
  - The chart, the values table (with cell tips) and the paired comparisons each have a title sentence and an
    explanation. The gold-nuggets mode has the same structure: measure, metric, ceiling (the oracle), coverage.
- **Experiments › Answer data**: a lead, a reading guide (grid, contexts, samples, comparing two runs), a metric
  definition above the grid, context descriptions on the column headers, and "Context a (baseline)" / "Context b
  (compared)" labels.
- **Experiments › Summary and experiment pages**: a "new to the study?" line with the main terms, tab descriptions,
  help on the kind and verdict pills, and a line on how an experiment page reads. Every block caption is generated
  from the glossary.
- **Questions list / Corpus list**: a lead saying what a click opens, and definitions for every column.
- **Question page**: a "How to read this page" box, help on the stats, an explanation of the official answer, a
  short list instead of a dense paragraph for the nugget strips, and a new explanation box for the Retrieval
  section, with definitions on all its columns.
- **Document page**: a "How to read this page" box.

## 4. Errors found and corrected on the way

1. **`full_recall` was labelled "full-hit recall".** In the code (`evaluation.py`), `full_recall` is 1 when *every*
   gold item of the question is hit, so it is the share of questions with all their gold retrieved. The per-item
   full hit at the provision level is `recall`, which counts full hits only; `partial_recall` is the any-hit
   recall. The old labels mixed the two up in four places:

   | Where | Was shown | Now shows |
   |---|---|---|
   | Summary, "The five strategies at 4k", column "Provision recall (full hit)" | `full_recall` (S1 0.220, S2 0.254) | `recall` (S1 0.369, S2 0.420) |
   | Catalog, `r-s1s2` and `r-granularity` (×2): curves titled "Provision recall (full hit)" | `full_recall` | `recall` |
   | Catalog, `r-s3`: pairs "S3 − S2, provision full recall by budget" | `full_recall` | `recall`; title "provision recall (full hit)" |
   | Question page, Retrieval, provision column "full 4k" ("share hit in full") | `full_recall` | renamed "all 4k": 1 if every gold provision is hit in full |

   `METRIC_LABEL.full_recall` is now "all gold retrieved". At the provision level, `recall` is displayed as
   "recall (full hit)".

   The text of the notes and of the catalog was not affected: its numbers come from the notes and refer to full
   hits. The four blocks were the only uses of `full_recall`. One change in the `r-s3` block: on `recall`, S3 − S2
   at 4k is +0.009 (p 0.10, n.s.); the `full_recall` block had shown +0.016 (p 0.01). The reading text quotes
   neither.
2. **Stale context-support coverage.** The question page, the nugget strips and the old gold-nuggets view said that
   only S1/S2 at 4k (and the 4k oracle) were judged on every question, and that the rest were pilot-only. These
   texts were written in §7 of the gold-nugget plan, before the §8 run. Since that run, every context has 715
   questions (oracle 596), as `experiments.js` shows. The texts and the `pilot` glossary entry are corrected.
   The "+N" cells are now explained as the 2k/8k contexts, whose *answers* exist only for the pilot sample.
3. **Unit view at the provision level** threw an error (no such data). It is now disabled there, with the reason
   on hover.
4. **Sideways scroll at 390 px** on the experiment pages was already there before this change (994 px on `r-s1s2`,
   807 on `a-full`). It came from the long note paths under "Sources" and from wide blocks. Fixed: the paths wrap
   and the blocks scroll inside themselves.

## 5. Files

- `docs/explorer/index.html`: everything above (1,936 → 2,429 lines).
- `scripts/report/build_experiments_data.py`: new `retrieval_n[emb][level][view][slice][metric]` (the questions
  behind each retrieval value, from `metrics.csv`; constant over strategies and cutoffs), used in the captions.
- `scripts/report/experiments_catalog.yaml`: the four `full_recall` blocks → `recall` (§4.1).
- `docs/explorer/data/experiments.js` (gitignored): rebuilt on 2026-12-08 11:10.

## 6. Checks and what is left

The checks ran in headless Firefox (Playwright, in the scratchpad). Chromium could not take screenshots in this
environment, even of a blank page. Results:
- **Pages covered:** About, Glossary (also opened at one entry), the Questions list, Q350 (all sections open), the
  Corpus list, `lei_9250_19951226`, Summary, Conclusions, four experiment pages, and both data pages. Each was
  checked at 1,300 px light and 390 px dark.
- **Interactions:** the unit view, MRR, the provision level and the gold-nuggets mode on Retrieval data; hovers on
  a column header, a chip, the chart and a comparison row; a click on a term (it opens the Glossary).
- **Errors:** no JavaScript errors.
- **Layout:** no sideways page scroll at 390 px on the 13 pages measured.
- **Review:** the screenshots were looked at. Fixed after that review: capitalised terms inside sentences ("the
  generator's Context") and a syntax error caused by quote nesting.

## 7. Publication (2026-12-08)

Built from git `7112cca` (clean). Records: the last two entries of `release/hf_release.json`.

| Repo | Visibility (unchanged) | Hub commit | Diff |
|---|---|---|---|
| `eduseiti/BR-TaxQA-R-RAG-eval` (B) | public, gated | `919f964` (parent `aa1ef42`) | 1 changed: `raw/dashboard_explorer.tar.gz` |
| `eduseiti/BR-TaxQA-R-explorer` (Space) | public, not gated | `7145e34` (parent `0573839`) | 2 changed: `index.html`, `data/experiments.js` |

```bash
# the old explorer archive moved aside (../br-taxqa-r_hf_release/_old_raw_20261208b/), the others reused
.venv/bin/python scripts/release/build_release.py --repos b --keep-raw
.venv/bin/python scripts/release/push_release.py --tree ../br-taxqa-r_hf_release/BR-TaxQA-R-RAG-eval \
  --repo-id eduseiti/BR-TaxQA-R-RAG-eval --dry-run          # then without --dry-run
.venv/bin/python scripts/release/push_space.py --dry-run   # then without --dry-run
```

Repo A was not pushed: nothing in it changed. The live Space page was fetched after the push: it serves the new
`index.html` (About and Glossary code present) and the new `experiments.js` (with `retrieval_n`).
