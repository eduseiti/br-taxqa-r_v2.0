# Retrieval evaluated by gold nuggets: what we already have, what is missing, and what it costs

**Generated:** 2026-12-07 14:53:52 (local time, from `date +%Y%m%d_%H%M%S`).
**Question (user, 2026-12-07):** can we measure, for each retrieval run, the share of gold nuggets it returns, so the
retrieval stage is evaluated by its nugget content and not only by the legal provisions it hits? Do we already have
it? If not, what would it take, and how much would it cost for all the main runs?
**Status:** plan only. **Nothing was run** and no API call was made. The counts in §4 come from reading the existing
context files and label files (no LLM).

## 1. Short answer

- **We already have it, for some of the runs.** Nugget phase 5 has a step called **context support**
  (`nuggets.py ctxsupport`, prompt `assign_ctx_v1`). The judge (Gemini 3.8 Flash) labels each gold nugget
  against the **generator context** of a retrieval run instead of against an answer. That context is the
  ranking cut to the token budget, which is what the retrieval stage passes to the generator. Its scores
  (`V_strict`, `V`, `A_strict`, `A`, `W`) are the share of gold nuggets the retrieved texts support. They are
  the retrieval metric asked for here.
  Design and first results:
  `docs/20260926_112714_nuggetization_and_answer_scoring/20261023_210727_rag_phase5_scoring_and_analysis.md` §4, §5 and §10.
- **Only S1 4k, S2 4k (both embeddings) and the 4k oracle are scored on all 715 questions.** The budget sweep
  (2k / 8k), S2c, S3, S4 and the 16k oracle are scored only on `stratified_30` (or 57 questions for the 16k
  oracle). Those small samples are too small to compare runs.
- **To complete it, run `ctxsupport` on 8 context sets.** The code needs no change, and the cache already
  holds the context texts that are identical to ones judged before.
  **Estimated cost: ≈ $21.5 (4,250 judge calls), ≈ $24 with a 10 % margin.** That holds only if it runs
  **before 2027-01-01**, when the Flash price doubles (`scripts/nuggets/models.yaml`). After that date the
  estimate becomes ≈ $43–48. §4 gives the breakdown.
- **Free extras:** paired statistics between contexts, a retrieval-oriented table, and an optional dashboard
  column. No API calls are needed for these (§5).

## 2. What context support measures

- **Input:** the context of a question, as `rag.py context` built it (`runs/contexts/<embedding>/<instruction>/<context_id>/contexts.jsonl.gz`).
  That is the ranked chunks after deduplication (`containment_merge`), cut at the token budget and rendered
  as `[Documento N] …`. So it is "retrieval at k tokens", which is the stage's real output.
- **Judge:** one call per question. The judge gets the question, the context and the question's gold
  nuggets (`nuggets/gold/v0-auto`), and gives each nugget `support`, `partial_support`, `not_support` or
  `contradicts`. The rules (prompt `scripts/nuggets/prompts/assign_ctx_v1.pt.md`):
  - PGD/program instructions that are not in the legal texts are `not_support`;
  - another period's value is `not_support`.
- **Scores per question:** the same as for the answers (`nuggetizer/scoring.py`, credit 1 / 0.5 / 0 / 0).
  - `V_strict` = share of vital nuggets fully supported.
  - `V` = vital nuggets with half credit for partial support.
  - `A_strict` / `A` = the same over all nuggets.
  - `W` = weighted.
  - So **`A_strict` is "the proportion of gold nuggets returned"** in the strictest sense, and `V_strict` is
    the same over the vital nuggets (the paper's headline metric for answers).
- **Outputs:**
  - labels: `nuggets/scoring/ctxsupport/gold-v0-auto/gemini-3.8-flash/<embedding>/irpf/<context_id>/labels.jsonl`;
  - tables (`scoretable`): `nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/ctxsupport_runs.csv` and
    `ctxsupport_per_question.csv.gz`;
  - the context ↔ answer linkage (utilisation, leakage; `analyze`): `analysis/…/linkage_*.csv`.
- **After fix B:** the labels of the contexts that changed were dropped and judged again on 2026-11-22
  (`docs/20261115_172140_corpus_revision_fix_a_fix_b/20261122_181611_fix_b_corpus_revision_results.md` §5). The labels on disk
  match the current contexts.

### What it is not

- **Not a measure of the ranking alone.** The score depends on the budget cut and on the dedup. Comparing S1
  and S2 at the same budget is fair, because they get the same token budget. It does not give a recall@k
  curve over ranks (§6 has an option for that).
- **Bounded by the corpus, not by the retriever.** Even the 4k oracle (the cited provisions) supports only
  0.48 of the vital nuggets. Many gold nuggets come from the P&R's own explanations, PGD instructions or
  provisions outside the cited ones (phase 5 note §4, §10). Read the retrieval scores against the oracle
  ceiling, not against 1.0.

## 3. What already exists (`ctxsupport_runs.csv`, gold set, Flash, sample `all`)

| Context | Questions | V_strict | V | A_strict | contra. (any) |
|---|---:|---:|---:|---:|---:|
| S1 4k | 715 | 0.396 | 0.508 | 0.371 | 0.025 |
| S2 4k | 715 | 0.411 | 0.524 | 0.385 | 0.027 |
| S1 4k @gemini-emb-2 | 715 | 0.439 | 0.550 | 0.409 | 0.025 |
| S2 4k @gemini-emb-2 | 715 | 0.458 | 0.570 | 0.427 | 0.022 |
| oracle 4k | 596 | 0.483 | 0.597 | 0.463 | 0.029 |
| *pilot sizes only:* S1/S2 2k, S1/S2 8k, S2c/S3/S4 4k | 30 | 0.34–0.55 | | | |
| *pilot size:* oracle 16k | 57 | 0.460 | | | |
| *negative control:* wrong-S2 4k | 70 | 0.000 | | | |

On the 4k core, **the nugget view already agrees with the provision test**:
- S2 > S1 by +0.015 V_strict with jua-4b and +0.018 with gemini-emb-2;
- gemini-emb-2 > jua-4b by about +0.045.

The gain is much smaller than the provision-level gain (+0.10 article recall; phase 5 note §4). Most of S2's
answer gain comes from questions whose context support does not change (note §5).

## 4. What is missing, and the cost

**Main runs** here means the jua-4b `irpf` context sets behind the answer runs of the trimmed grid and of Sol,
plus the gemini-emb-2 core. Left out:
- `wrong-S2` (a negative control, by design 0);
- `S2_budget4000_context_v1` (the same retrieval as S2 4k, another template);
- `closed_book` (no context);
- `irpf_with_rir1999` (the run without exclusions, not a main run);
- gemini-emb-2 at other strategies or budgets, which have no contexts or answers.

**Calls not in the cache.** The judge's cache key is the prompt plus (question, context text, nuggets). A
context text identical to one already judged costs nothing. This happens when S3/S4 retrieve no grouping chunk
and match S2/S2c, or when the 16k oracle equals the 4k oracle because everything fits. The counts below come
from comparing the context texts with the ones already labelled. They assume the sets run together, so a text
shared by two new sets counts once.

**Cost per call:** the ledger mean of earlier `ctxsupport` calls at the same budget (`nuggets/scoring/costs.csv`,
Flash flex, `usd_billed`): 2k $0.0036, 4k $0.0045, 8k $0.0062, oracle 16k (≈ 11.7k tokens) $0.0098.

| Context set (jua-4b-mixed, `irpf`) | Already scored | New judge calls | Cost |
|---|---:|---:|---:|
| S1 2k | 30 | 685 | $2.47 |
| S2 2k | 30 | 616 | $2.22 |
| S1 8k | 30 | 685 | $4.25 |
| S2 8k | 30 | 672 | $4.17 |
| S2c 4k | 30 | 586 | $2.64 |
| S3 4k | 30 | 395 | $1.78 |
| S4 4k | 30 | 374 | $1.68 |
| oracle 16k (596 non-empty) | 57 | 237 | $2.32 |
| **Total** | | **4,250** | **≈ $21.5** |

The per-row counts are already net of the cache and of texts shared with an earlier row. **With a 10 % margin
for retries and longer reasoning: ≈ $24.**

Possible subsets, if the budget is short:

| Subset | What it answers | Cost |
|---|---|---:|
| Budget sweep S1/S2 at 2k and 8k | Does S2 > S1 in nugget content hold, or grow, with the budget? (the provision test says S2's article gain grows with the budget) | ≈ $13.1 |
| S2c, S3, S4 at 4k | Do caput sentences or grouping chunks bring more nugget content? | ≈ $6.1 |
| oracle 16k | The ceiling with the whole cited provisions | ≈ $2.3 |

**Constraints to check before running:**
- **Flash price doubles on 2027-01-01** (`models.yaml`: `note: "doubles on 2027-01-01"`). Run before then, or
  plan for ≈ $43–48.
- **OpenRouter key balance.** The last recorded balance is **$17.91** of the $37.30 limit (2026-11-22,
  `docs/20261122_134404_methodology_additions_a1_a3/20261122_205115_a3_gpt_6_2_sol_results.md`). That is less than the full
  estimate. It covers the budget sweep plus the 16k oracle (≈ $15.4), but not everything. The full plan needs
  the key raised by about $10. Check the key's live balance first: nothing has been charged to it since that
  note, as far as the ledgers show.
- **Experiment budget** ($150 OpenRouter for the whole experiment): the scoring ledger stands at $78.23
  (Flash $73.72 + Pro $4.51). Adding $24 stays within the plan, but tell the user the total spent before
  running.

## 5. What it takes (steps; none executed)

1. **Free dry run.** It prints the uncached calls and the ledger-based cost. It confirms §4 without calling the API:

   ```bash
   set -a; . ./.env; set +a
   P=.venv/bin/python; N=scripts/nuggets/nuggets.py; C=runs/contexts/jua-4b-mixed/irpf
   CTX="$C/S1_budget2000 $C/S2_budget2000 $C/S1_budget8000 $C/S2_budget8000 $C/S2c_budget4000 $C/S3_budget4000 $C/S4_budget4000 $C/oracle_budget16000"
   $P $N --out nuggets/scoring --sample all --workers 24 --budget 103 ctxsupport --contexts $CTX --dry-run
   ```

   `--budget` is the ledger cap: the current total of $78.23 plus a $25 allowance. The command stops on its
   own before going over it.
2. **Run** the same command without `--dry-run`. This takes ≈ 20–30 min at 24 workers. Stop and report if the
   ledger goes past the estimate.
3. **Tables and analyses (free):** `scoretable` (gold set) and `analyze` (≈ 8 min). These refresh
   `ctxsupport_runs.csv` and the linkage/utilisation tables for every context, now on 715 questions.
4. **Small code addition (free):** paired comparisons between contexts. Today `comparisons.csv` has answer
   runs only. The plan is to apply `scoring.compare` (paired difference, permutation test, chapter-cluster
   CI) to `ctxsupport_per_question`, for these pairs:
   - S2 − S1 at 2k / 4k / 8k;
   - S2c/S3/S4 − S2 at 4k;
   - gemini − jua at 4k;
   - budget steps.

   Optionally, also produce the scores restricted to:
   - the questions with a gold provision in the corpus (596), the population of the provision test;
   - the nuggets that are not PGD instructions (phase 5 note §10), so the retrieval score is not capped by
     content no legal text holds.
5. **Report (free):** a results note in this folder with:
   - the nugget-support table by strategy × budget;
   - the comparison with the provision metrics (`runs/eval/v3_either_containment_merge_skip`, including the
     A1 token-weighted metric);
   - the correlation between provision recall and nugget support per question.

   Optionally, add the column to the explorer's Experiments view (`scripts/report/experiments_catalog.yaml`) and
   to the HF eval repo (repo B) labels.

## 6. Alternative not recommended now: nugget recall over ranks

A recall@k curve over ranks (nuggets supported by the top 1, 2, … chunks) needs per-chunk labels. That is one
judge call per (question, chunk), about 715 × 21–24 chunks for S1/S2 at 8k, so ≈ 32k calls. At ≈ $0.0025 a
call that is **≈ $80**, beyond the remaining budget.

Per-chunk labels would also miss nuggets that need two chunks together. A cheaper approximation reuses the
budget points (2k ⊂ 4k ⊂ 8k contexts are prefixes of the same ranking) as three points of that curve, and
that is what §4 buys.

## 7. Explorer: done on 2026-12-07 with the existing labels (no API calls)

The user decided to change the explorer first, with the labels already on disk. Whether to spend the budget of §4
is still open. Once those contexts are judged, `scoretable` + `build_experiments_data.py` fill the new places
without code changes. The question view reads the labels from the trace data, so it also needs `build_trace_data.py`
(≈ 7 min) and `build_explorer_data.py`. (A first version of this note said it needed no rebuild; that held only for
labels already on disk.)

**Question view (`#/q/<n>`):**
- **Gold nuggets**: under each nugget there are now two labelled strips.
  - **ANSWERS** is the existing strip: the nugget's label in every scored final answer.
  - **RETRIEVAL** is new: its label in every retrieved context judged for this question. It leaves out the
    oracle and the wrong context, and it reads "not judged" if there is none.
  - The intro box explains both strips and the colours: green support, yellow partial, grey not support, red
    contradicts. Each cell's tooltip names the answer run or context.
  - The nugget's detail table gains "Supported in the retrieved contexts x/y" and lists those contexts.
  - **Aligned strips (revision, same day, at the user's request).** The ANSWERS strip is ordered by context:
    embedding, then strategy, then budget, then generator, so each context's answers are contiguous. Each RETRIEVAL
    cell now sits under its context's answers and spans their width: k answers give k·8 + (k − 1)·3 px. Both strips
    put a 6 px gap between contexts.
  - What the cells show:
    - closed book is a blank gap;
    - the oracle and the wrong-context control have a dashed outline (they are not retrieval runs);
    - a grey cell is a context not judged for this question.
  - The explorer does not load the pilot-only answer runs (decision D2), so the 2k / 8k pilot contexts have no
    answers to sit under. They leave the strip and show as a trailing "+N" whose tooltip lists their labels. They
    remain in the Retrieval section's grid (budget selector).
  - Checked under the DOM shim: equal strip widths (408 px) on questions 001, 023, 291 and 503.
- **Retrieval**: the per-question metrics table gains `nuggets V_strict` and `nuggets A_strict` at the selected
  budget. They are computed from the labels, and contexts that were not judged show "n.j.".
- **Retrieval**: a new sub-section, "Gold nuggets in the retrieved context (<budget>)", is a nugget × retrieval-run
  grid. It has the oracle row as the ceiling, V_strict / A_strict per row, and the judge's justification on hover.

**Experiments → Retrieval data (`#/x/data/retrieval`):**
- A new **Gold** switch chooses between "legal provisions" (the existing page) and "gold nuggets".
- The nugget mode has:
  - controls: embedding, questions (all judged / the 596 with a gold text) and metric (V_strict, V, A_strict, A,
    W, contexts contradicting ≥ 1 nugget);
  - a strategy × budget table with the oracle row. Contexts judged only on the pilot sample are in grey italics
    and are left out of the chart. The chart appears only when two or more budgets are judged on every question,
    so not yet;
  - paired comparisons (forest table): S1→S2, S2→S3, S2→S2c, S3→S4 and S1→S2c per budget, S1/S2→oracle, budget
    steps, and jua→Gemini. Pilot-sample pairs are in a collapsed sub-section.
- The data comes from the new `nugret` key that `scripts/report/build_experiments_data.py` (`nugget_retrieval()`)
  writes to `docs/explorer/data/experiments.js`. It reads `ctxsupport_per_question.csv.gz` and runs
  `scoring.compare` (paired bootstrap, permutation test): 13 contexts, 112 comparisons. Empty oracle contexts
  (`source` ≠ `judge`) are left out.

**What the full-sample pairs show (V_strict):**

| Pair | n | a → b | b − a | 95 % CI | p |
|---|---:|---|---:|---|---:|
| S1 → S2, jua 4k | 714 | 0.396 → 0.411 | +0.015 | +0.003 … +0.027 | 0.018 |
| S1 → S2, Gemini 4k | 714 | 0.439 → 0.458 | +0.018 | +0.006 … +0.031 | 0.005 |
| jua → Gemini, S1 4k | 714 | 0.396 → 0.439 | +0.043 | +0.025 … +0.061 | < 0.001 |
| jua → Gemini, S2 4k | 714 | 0.411 → 0.458 | +0.047 | +0.029 … +0.065 | < 0.001 |
| S1 → oracle, 4k | 595 | 0.448 → 0.483 | +0.035 | +0.008 … +0.061 | 0.012 |
| S2 → oracle, 4k | 595 | 0.464 → 0.483 | +0.019 | −0.008 … +0.044 | 0.16 |

**S2 at 4k with jua retrieves nugget content not significantly different from the gold texts' at the same budget**
(on the questions with a gold text). On these questions S2's context lags the oracle by only 0.019. This is new: the
provision test puts S2 far below the oracle (article recall 0.50 vs 0.80).

**Checks:** headless Chrome does not run in this environment, so the screenshot checks were not possible. The code
was checked differently:
- `node --check` on the page script;
- a DOM shim under Node that renders `qNuggets` and `qRet` for questions 503 and 023, and `pageXRetrieval` in nugget
  mode. Strips, labels, "n.j." cells, the grid, the oracle row, the table and the comparisons came out as expected.

Open the page in a browser before publishing it to the Space.

## 8. Execution (2026-12-07): the 8 context sets on all questions, via the Gemini direct route and Batch

The user chose to spend the Google direct API credit (R$ 257.50) instead of the OpenRouter key.

**Code changes:**
- **`nuggets.py ctxsupport --reuse`** (`reuse_ctx_labels`):
  - it keeps the questions already labelled in each output dir;
  - it copies the labels of a byte-identical context already judged for the same question, nugget set,
    prompt (`assign_ctx_v1`, same SHA-256) and judge.

  The response cache cannot do this across routes, because its key includes the route (provider, model id,
  parameters, routing). Copied rows carry `copied_from`. A folder whose route changed keeps its old manifest
  under `previous_manifest`.
- `judge_items` now re-raises `BatchDeferred`. Before, a request queued for a batch counted as a failed item.
  It was never used with `--batch` before: phase 5 ran on OpenRouter.
- **`--batch-max-tokens`** (`llm_client/batch.py`) splits a model's batch into jobs under an estimated input-token
  cap, at 1 token per 3 characters of the request body. A Gemini HTTP 429 after a first job is accepted now leaves
  the rest "for a rerun" instead of aborting, as OpenRouter already did.
- The driver loop (submit → `batch wait` → resubmit) was a scratch script:

  ```bash
  N=scripts/nuggets/nuggets.py; C=runs/contexts/jua-4b-mixed/irpf
  .venv/bin/python $N --route direct --batch --batch-max-tokens 1000000 --out nuggets/scoring --sample all --budget 104 \
    ctxsupport --reuse --contexts $C/S1_budget2000 $C/S2_budget2000 $C/S1_budget8000 $C/S2_budget8000 \
    $C/S2c_budget4000 $C/S3_budget4000 $C/S4_budget4000 $C/oracle_budget16000
  .venv/bin/python $N --route direct --out nuggets/scoring batch wait     # repeat both until "all cached"
  ```

**Gemini Tier 1 limit.** Gemini 3.8 Flash allows **3M active batch tokens**, and a job over the limit gets
HTTP 429.
- The first jobs of ≈ 2.5M estimated tokens went through one at a time.
- After 8 jobs, Google refused even 2.5M jobs for 15 minutes, although every job was `SUCCEEDED`. Its
  `batchStats` still listed all their requests as pending.
- Jobs of ≈ 1M tokens kept going.
- In all: 16 jobs from 17:44 to 20:17, 0 failed requests.

**Counts and cost:**
- 4,568 items needed labels: 267 already labelled, 766 copied, and **4,250 judged** (all `finish = STOP`).
- Cost: **$21.29** (list $42.59 at the batch discount; estimate §4: ≈ $21.5).
- Ledger `nuggets/scoring/costs.csv`: $78.23 → $99.52. Rows tagged `batch:ctxsupport:…`, route `direct`. This was
  billed to the Google key, not to OpenRouter.
- Copied labels: S3 290, S2c 99, S4 75, oracle 16k 302.

**Labels on disk:** every context set has 715 questions (oracle: 596). The judge model and prompt are the same as for
the other labels. The route differs: earlier labels came through OpenRouter flex, these through Google direct Batch.
No agreement check between the two routes was run (offered; ≈ $0.25).

### 8.1 Results (`ctxsupport_runs.csv`; paired comparisons in the explorer's Retrieval data, Gold = gold nuggets)

Vital-nugget recall of the context (V_strict), jua, all questions (oracle: 596):

| Context | 2k | 4k | 8k | 16k |
|---|---:|---:|---:|---:|
| S1 | 0.333 | 0.396 | 0.462 | |
| S2 | 0.347 | 0.411 | 0.461 | |
| S2c | | 0.424 | | |
| S3 | | 0.410 | | |
| S4 | | 0.427 | | |
| oracle (gold texts) | | 0.483 | | 0.518 |
| S1 / S2, Gemini | | 0.439 / 0.458 | | |

Paired differences (V_strict, 714 questions; 95 % bootstrap CI, permutation p):

| Comparison | b − a | 95 % CI | p |
|---|---:|---|---:|
| S1 → S2, 2k | +0.014 | −0.002 … +0.029 | 0.09 |
| S1 → S2, 4k | +0.015 | +0.003 … +0.027 | 0.018 |
| S1 → S2, 8k | −0.001 | −0.013 … +0.012 | 0.87 |
| S2 → S2c, 4k (caput sentence) | +0.013 | +0.002 … +0.024 | 0.029 |
| S3 → S4, 4k (caput sentence) | +0.016 | +0.005 … +0.028 | 0.003 |
| S2 → S3, 4k (grouping chunks) | −0.001 | −0.011 … +0.009 | 0.85 |
| S1 → S2c, 4k | +0.028 | +0.014 … +0.041 | < 0.001 |
| 2k → 4k (S1 / S2) | +0.063 / +0.064 | | < 0.001 |
| 4k → 8k (S1 / S2) | +0.065 / +0.049 | | < 0.001 |
| jua → Gemini, 4k (S1 / S2) | +0.043 / +0.047 | | < 0.001 |

**Findings:**
- **The budget is the largest lever.** Each doubling adds about +0.05–0.065 V_strict. That is four times the S1 → S2
  difference and larger than the embedding change (+0.045).
- **S2 > S1 in nugget content holds only at small budgets.** The gap is +0.014–0.015 at 2k and 4k, and it is gone at
  8k (−0.001). The provision test goes the other way: there, S2's article-recall gain grows with the budget. Once
  8k tokens are available, the extra gold provisions that S2 retrieves add no new nugget content.
- **The caput sentence helps nugget content.** S2c > S2 (+0.013) and S4 > S3 (+0.016), both significant. In the
  provision test the caput costs retrieval (S2c < S2, S4 < S3, by about 0.02). The repeated caput lowers the share of
  gold provisions but gives the judge (and the generator) the rule the paragraph qualifies. This matches the
  answers, where the variants are ≈ S2.
- **Grouping chunks (S3) add nothing** (−0.001 vs S2).
- **Retrieval nearly reaches the gold texts at the same budget.** On the 596 questions with a gold text:
  - at 4k, S2c 0.478 and S4 0.483, the same as the oracle at 4k (0.483);
  - at 8k, S1 0.517 and S2 0.511, the same as the oracle at 16k (0.518).

  So, by nugget content, the ceiling comes from the corpus and the P&R answers (phase 5 note §10: 15.6 % of the vital
  content is in no legal text), not from the retriever. The provision metrics (article recall 0.50 vs 0.80 for the
  oracle) understate how much of the needed content retrieval already brings.
- **Contradictions** stay rare in every context: 2–4 % of the contexts contradict at least one nugget.

**Caveats:**
- The pilot answers were run only on 30 questions, so the 2k / 8k contexts can be compared with each other but not
  linked to answers.
- The labels come from one judge, as in phase 5.
- The two routes were not cross-checked.
