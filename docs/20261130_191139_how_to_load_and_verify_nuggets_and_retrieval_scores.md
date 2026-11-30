# How to load and verify the gold nuggets and the scores

This note says where the gold nuggets and the scores are on the Hugging Face Hub, how to load them, and how to
check the published numbers against the raw labels. The check needs no API calls.

## 1. Where things are

| What | HF repo | Path (config) |
|---|---|---|
| Gold nuggets (3,175; 2,262 vital, 913 okay; 715 questions) | A: `eduseiti/BR-TaxQA-R` (later `unicamp-dl/BR-TaxQA-R`) | `nuggets/v0-auto/nuggets.jsonl` (config `nuggets`); in git: `nuggets/gold/v0-auto/` |
| Answer scores: per-nugget labels | B: `eduseiti/BR-TaxQA-R-RAG-eval` | `nuggets/scoring/score/gold-v0-auto/<judge>/<embedding>/irpf/<prompt>/<llm>/<context_id>/labels.jsonl` (config `nugget_labels`) |
| Answer scores: tables | B | `nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/` `runs.csv`, `per_question.csv.gz`, `comparisons.csv` (configs `run_metrics`, `per_question_scores`, `comparisons`) |
| Nugget coverage of the retrieved contexts: labels | B | `nuggets/scoring/ctxsupport/gold-v0-auto/<judge>/<embedding>/irpf/<context_id>/labels.jsonl` (no config) |
| Nugget coverage of the retrieved contexts: tables | B | same `tables/.../all/` folder: `ctxsupport_runs.csv`, `ctxsupport_per_question.csv.gz` (no config) |
| Legal-provision retrieval test | B | `runs/retrieval/<embedding>/irpf/eval/either_containment_merge_skip/metrics.csv`, `report.md` (config `retrieval_metrics`) |

The primary judge is `gemini-3.8-flash`. In the scoring tables, a context or run of the second embedding is named
`<context_id>@gemini-emb-2`; a bare `context_id` means `jua-4b-mixed`.

## 2. Load

Repo B is gated, so accept its terms on the Hub and log in with `hf auth login` first.

```python
from datasets import load_dataset
nuggets = load_dataset("eduseiti/BR-TaxQA-R", "nuggets", split="test")
runs    = load_dataset("eduseiti/BR-TaxQA-R-RAG-eval", "run_metrics", split="results").to_pandas()
labels  = load_dataset("eduseiti/BR-TaxQA-R-RAG-eval", "nugget_labels", split="results")
retr    = load_dataset("eduseiti/BR-TaxQA-R-RAG-eval", "retrieval_metrics", split="irpf").to_pandas()
```

The verification script reads the files themselves. To get only the files it needs, not the 3 GB repo:

```bash
mkdir br-taxqa && cd br-taxqa
hf download eduseiti/BR-TaxQA-R --repo-type dataset --local-dir . --include "nuggets/*"
hf download eduseiti/BR-TaxQA-R-RAG-eval --repo-type dataset --local-dir . \
  --include "nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/*" \
            "nuggets/scoring/score/gold-v0-auto/gemini-3.8-flash/jua-4b-mixed/irpf/answer_v1/gpt-5.6-luna/S2_budget4000/*" \
            "nuggets/scoring/ctxsupport/gold-v0-auto/gemini-3.8-flash/jua-4b-mixed/irpf/S2_budget4000/*" \
            "runs/retrieval/jua-4b-mixed/irpf/eval/either_containment_merge_skip/*"
```

The paths mirror the git repository, so the script also runs unchanged from a checkout of the code.

## 3. Metrics

Each nugget gets one label per answer, or per context for ctxsupport: `support` (credit 1), `partial_support`
(0.5), `not_support` or `contradicts` (0). An abstention or an error counts as `not_support` on every nugget. For
each question:

- **V_strict** (the headline): the share of vital nuggets labelled `support`.
- **V**: the mean credit over the vital nuggets.
- **A_strict** / **A**: the same two over all nuggets.
- **W**: the mean credit with vital nuggets weighted 1 and okay nuggets 0.5.
- **contradicts**: the share of `contradicts` labels. **any_contradicts**: whether the question has at least one.

A run's value is the mean over its questions. The code is `question_scores()` in
`scripts/nuggets/nuggetizer/scoring.py`. **ctxsupport** applies the same metrics to the context instead of the
answer, so its V_strict is the share of vital nuggets that the retrieved context fully supports: the nugget
coverage of the retrieval.

## 4. Verify

Run this from the download folder (or the repo root). It recomputes one answer run and one context set from their
labels, compares them with the tables, and prints the article recall of the retrieval test at 4k tokens. Change
`run` / `ctx` to check other runs.

```python
import gzip, json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(".")
CREDIT = {"support": 1.0, "partial_support": 0.5, "not_support": 0.0, "contradicts": 0.0}

def jl(p):
    with (gzip.open(p, "rt") if str(p).endswith(".gz") else open(p)) as f:
        return [json.loads(l) for l in f if l.strip()]

# 1. Gold nuggets
gold = ROOT / "nuggets/v0-auto/nuggets.jsonl"            # repo A layout
if not gold.exists():
    gold = ROOT / "nuggets/gold/v0-auto/nuggets.jsonl"   # git checkout layout
nug = jl(gold)
assert len(nug) == 3175 and len({n["question_number"] for n in nug}) == 715
imp = {n["nugget_id"]: n["importance"] for n in nug}
print("nuggets OK:", len(nug), pd.Series([n["importance"] for n in nug]).value_counts().to_dict())

def scores(labels):
    lab = [x["label"] for x in labels]; vit = np.array([imp[x["nugget_id"]] == "vital" for x in labels])
    s = np.array([CREDIT[l] for l in lab]); st = np.array([l == "support" for l in lab], float)
    return {"V_strict": st[vit].mean() if vit.any() else np.nan, "A_strict": st.mean()}

T = ROOT / "nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all"

# 2. Answer scoring: recompute one run from its labels
run = "jua-4b-mixed/irpf/answer_v1/gpt-5.6-luna/S2_budget4000"
lab = jl(ROOT / f"nuggets/scoring/score/gold-v0-auto/gemini-3.8-flash/{run}/labels.jsonl")
mine = pd.DataFrame([{"question_number": x["question_number"], **scores(x["labels"])} for x in lab])
pq = pd.read_csv(T / "per_question.csv.gz", dtype={"question_number": str})
ref = pq[pq.run_id == run].set_index("question_number")
m = mine.set_index("question_number").join(ref[["V_strict", "A_strict"]], rsuffix="_tab")
assert np.allclose(m.V_strict, m.V_strict_tab, equal_nan=True) and np.allclose(m.A_strict, m.A_strict_tab)
print(f"answers OK: {run}  n={len(m)}  V_strict={m.V_strict.mean():.4f}")

# 3. Context nugget coverage (ctxsupport): recompute one context set
ctx = "jua-4b-mixed/irpf/S2_budget4000"
lab = jl(ROOT / f"nuggets/scoring/ctxsupport/gold-v0-auto/gemini-3.8-flash/{ctx}/labels.jsonl")
mine = pd.DataFrame([{"question_number": x["question_number"], **scores(x["labels"])} for x in lab])
cq = pd.read_csv(T / "ctxsupport_per_question.csv.gz", dtype={"question_number": str})
ref = cq[cq.contexts == ctx].set_index("question_number")
m = mine.set_index("question_number").join(ref[["V_strict"]], rsuffix="_tab")
assert np.allclose(m.V_strict, m.V_strict_tab, equal_nan=True)
cr = pd.read_csv(T / "ctxsupport_runs.csv").set_index("context_id")
print(f"ctxsupport OK: {ctx}  n={len(m)}  V_strict={m.V_strict.mean():.4f} (table {cr.loc['S2_budget4000','V_strict']})")

# 4. Legal-provision retrieval test
r = pd.read_csv(ROOT / "runs/retrieval/jua-4b-mixed/irpf/eval/either_containment_merge_skip/metrics.csv")
q = r.query("level=='article' and view=='budget' and cutoff=='4000' and gold=='all' and slice=='all' and metric=='recall'")
print(q[["strategy", "value", "n_questions"]].to_string(index=False))
```

Expected output, checked on 2026-11-30 against the local files:

```
nuggets OK: 3175 {'vital': 2262, 'okay': 913}
answers OK: jua-4b-mixed/irpf/answer_v1/gpt-5.6-luna/S2_budget4000  n=715  V_strict=0.2993
ctxsupport OK: jua-4b-mixed/irpf/S2_budget4000  n=715  V_strict=0.4112 (table 0.4112)
strategy    value  n_questions
      S1 0.398005          553
      S2 0.503381          553
      S3 0.507390          553
     S2c 0.480387          553
      S4 0.487374          553
```

## 5. What has nugget coverage (ctxsupport), judge `gemini-3.8-flash`, run `irpf`

| Contexts | Questions | V_strict |
|---|---:|---:|
| `S1_budget4000` / `S2_budget4000` (jua-4b-mixed) | 715 | 0.397 / 0.411 |
| `S1_budget4000` / `S2_budget4000` @gemini-emb-2 | 715 | 0.440 / 0.458 |
| `oracle_budget4000` / `oracle_budget16000` | 596 / 57 | 0.483 / 0.460 |
| `wrong-S2_budget4000` (negative control) | 70 | 0.000 |
| S1/S2 at 2k and 8k, `S2c`, `S3`, `S4` at 4k | 30 (`stratified_30` pilot) | see `ctxsupport_runs.csv` |

There is no full-set coverage for S2c / S3 / S4, for gemini-emb-2 beyond S1/S2, or for the `irpf_with_rir1999` run.
`gemini-3.1-pro` was run as a second judge only on `oracle_budget16000`.

## 6. Notes

- The repo B copy dates from 2026-11-15 17:08. The evaluations rerun after fix A
  (`docs/20261115_181838_fix_a_gold_matcher_results.md`) came later the same day. Fix A left the budget-view
  retrieval metrics unchanged, so the HF and local values match for that view. Other views may differ slightly
  until repo B is refreshed.
- To regenerate the tables from the labels: `nuggets.py scoretable` (no API calls; see `scripts/nuggets/README.md`).
  To regenerate the retrieval test: `rag.py evaluate --retrieval runs/retrieval/<embedding>/irpf`.
