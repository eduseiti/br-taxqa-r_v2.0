# Hugging Face update: retrieval judged by the gold nuggets (repo B and the explorer Space)

**Generated:** 2026-12-08 00:56:40 (local time, from `date +%Y%m%d_%H%M%S`).
**Built from:** git `8bbafb4` (clean).
**What changed:** context support of every retrieval context on all questions, and the explorer views of it:
`docs/20261207_123916_changes_before_publication/20261207_145352_retrieval_evaluation_by_gold_nugget_support_plan.md`
(§7 explorer, §8 execution and results).
**Records:** `release/hf_release.json`, last two entries.

## 1. What was pushed

| Repo | Visibility (unchanged) | Hub commit | Diff |
|---|---|---|---|
| `eduseiti/BR-TaxQA-R` (A) | public, gated | not pushed | nothing changed |
| `eduseiti/BR-TaxQA-R-RAG-eval` (B) | public, gated (manual approval) | `aa1ef42` (parent `0491832`) | 30 new, 34 changed, 0 removed |
| `eduseiti/BR-TaxQA-R-explorer` (Space) | public, not gated | `0573839` (parent `de137bd`) | 687 changed, 0 new, 0 removed |

**Repo B:**
- New context-support data under `nuggets/scoring/`:
  - the labels, `calls.jsonl` and manifests of `ctxsupport/…/S1|S2_budget2000|8000`, `S2c|S3|S4_budget4000` and
    `oracle_budget16000`;
  - `tables/…/ctxsupport_*`;
  - `analysis/…/linkage_runs.csv` and `utilisation_runs.csv`;
  - `costs.csv`;
  - the 16 `batches/*.json` job records (the `*.jsonl` request files are excluded).
- Repacked archives:
  - `raw/nuggets_scoring_cache.tar.gz` (241 MB; now holds the 4,250 Google direct Batch responses);
  - `raw/dashboard_trace.tar.gz`;
  - `raw/dashboard_explorer.tar.gz`.

  The other archives were kept from the 2026-12-07 build (`--keep-raw`).
- New docs (`scripts/release/repo_b.yaml`):
  - the answer-length note and its tables and figures;
  - the gold-nugget retrieval note.

**Space:**
- the explorer page, with the aligned ANSWERS / RETRIEVAL strips, the nugget columns and grid in Retrieval, and
  the Gold switch in Retrieval data;
- `data/experiments.js`, with the new experiment `r-nuggets`, the new conclusion `c-nuggets` and the amended
  conclusions;
- the question-trace files with the new labels.

## 2. Commands

```bash
# the three changed archives moved aside (../br-taxqa-r_hf_release/_old_raw_20261208/), the others reused
.venv/bin/python scripts/release/build_release.py --repos b --keep-raw
.venv/bin/python scripts/release/push_release.py --tree ../br-taxqa-r_hf_release/BR-TaxQA-R-RAG-eval \
  --repo-id eduseiti/BR-TaxQA-R-RAG-eval --dry-run          # then without --dry-run
.venv/bin/python scripts/release/push_space.py --dry-run   # then without --dry-run
```

## 3. Visibility

The Space was created private (2026-11-22) and is now **public and not gated**. The user confirmed on 2026-12-08 that
this is intended. Repos A and B are public and gated, as found on 2026-11-15
(`docs/20261024_180016_hugging_face_release/20261115_141728_hugging_face_update_dashboard_trace.md` §4). The release
scripts never change visibility. The records now state each repo's visibility in `stage`.
