"""Answer-length distribution of every generated answer and its relation to gold-nugget coverage.

Note: docs/20261207_123916_changes_before_publication/20261207_123916_answer_length_distribution_and_nugget_coverage.md.
No LLM calls. Run from the repo root with an interpreter that has matplotlib (the .venv has none):
    python3 scripts/report/answer_length_analysis.py
Inputs: runs/answers/**/answers.jsonl (all 64 runs, pilot and full), the nugget scoring table per question (primary
set gold-v0-auto, judge Gemini 3.8 Flash) and the gold answers (dataset/questions.jsonl).
Outputs (CSV tables and PNG figures) in docs/20261207_123916_changes_before_publication/20261207_123916_answer_length/.

Length = the answer text the nugget judge saw (`answer`: the claims joined by newlines, quotes excluded), in characters
and in whitespace words; output tokens = the provider's count (`usage.output`, JSON with claims *and* quotes).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path("docs/20261207_123916_changes_before_publication/20261207_123916_answer_length")
OUT.mkdir(parents=True, exist_ok=True)
SCORES = Path("nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/per_question.csv.gz")
CAP = 4000                                   # max_tokens of every generator (scripts/rag/llms.yaml)
LLMS = ["sabiazinho-4", "sabia-4", "gpt-5.6-luna", "gpt-5.6-terra", "gpt-6.2-sol"]
COLORS = dict(zip(LLMS, ["#8fb8de", "#2f6fae", "#f2a65a", "#c4581c", "#6a3d9a"]))
COMMON = ["closed_book", "S1_budget4000", "S2_budget4000", "oracle_budget4000"]   # all 5 LLMs, 715 q, jua
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def save(df: pd.DataFrame, name: str, title: str) -> None:
    df.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f")
    print(f"\n== {title} ({OUT / name}.csv)\n{df.to_string(index=False)}")


def pct(s: pd.Series, q: float) -> float:
    return float(np.percentile(s, q)) if len(s) else np.nan


# ---------------------------------------------------------------- load
rows = []
for f in sorted(Path("runs/answers").glob("**/answers.jsonl")):
    if "cache" in f.parts:
        continue
    for line in f.open(encoding="utf-8"):
        d = json.loads(line)
        emb, _, prompt, llm, ctx = d["run_id"].split("/")
        u = d.get("usage") or {}
        rows.append({"run_id": d["run_id"], "embedding": emb, "prompt": prompt, "llm": llm, "context_id": ctx,
                     "question_number": d["question_number"], "status": d["status"],
                     "abstained": bool(d.get("abstained")), "finish": d.get("finish"),
                     "chars": len(d.get("answer") or ""), "words": len((d.get("answer") or "").split()),
                     "out_tokens": u.get("output"), "reasoning_tokens": u.get("reasoning"),
                     "n_claims": (d.get("checks") or {}).get("n_claims"), "error": d.get("error")})
A = pd.DataFrame(rows)
n_q = A.groupby("run_id").question_number.transform("size")
A["set"] = np.where(n_q == 715, "full", "pilot")
A["condition"] = A.context_id + np.where(A.embedding == "gemini-emb-2", "@gemini-emb-2", "")
ok = A[(A.status == "ok") & ~A.abstained].copy()           # answered: the length distribution is over these

gold = pd.DataFrame([json.loads(x) for x in open("dataset/questions.jsonl", encoding="utf-8")])
gold["chars"] = gold.answer_cleaned.str.len()
gold["words"] = gold.answer_cleaned.str.split().str.len()

S = pd.read_csv(SCORES, dtype={"question_number": str})
S = S[S.source == "judge"].merge(A[["run_id", "question_number", "words", "out_tokens", "n_claims", "set",
                                    "condition", "embedding"]], on=["run_id", "question_number"], how="left")
S["chars"] = S.answer_chars

# ---------------------------------------------------------------- 1. limits actually hit
lim = A.groupby("llm").agg(answers=("run_id", "size"), ok=("status", lambda s: (s == "ok").sum()),
                           skipped_empty_context=("status", lambda s: (s == "skipped").sum()),
                           errors=("status", lambda s: (s == "error").sum()),
                           finish_not_stop=("finish", lambda s: ((s.notna()) & (s != "stop")).sum()),
                           max_out_tokens=("out_tokens", "max"),
                           p99_out_tokens=("out_tokens", lambda s: pct(s.dropna(), 99)),
                           over_2000_tokens=("out_tokens", lambda s: (s > 2000).sum()),
                           max_reasoning_tokens=("reasoning_tokens", "max")).reindex(LLMS).reset_index()
lim["max_out_share_of_cap"] = lim.max_out_tokens / CAP
save(lim, "t1_cap_check_by_llm", f"Output-token cap ({CAP}) check, all runs")
err = A[A.status == "error"][["run_id", "question_number", "error"]]
save(err.assign(error=err.error.str.slice(0, 220)), "t1b_errors", "Errors")


# ---------------------------------------------------------------- 2. distributions
def dist(g: pd.DataFrame) -> pd.Series:
    return pd.Series({"answers": len(g), "chars_p10": pct(g.chars, 10), "chars_p50": pct(g.chars, 50),
                      "chars_p90": pct(g.chars, 90), "chars_p99": pct(g.chars, 99), "chars_max": g.chars.max(),
                      "words_p50": pct(g.words, 50), "words_p90": pct(g.words, 90),
                      "out_tokens_p50": pct(g.out_tokens.dropna(), 50), "out_tokens_p99": pct(g.out_tokens.dropna(), 99),
                      "claims_p50": pct(g.n_claims.dropna(), 50), "claims_p90": pct(g.n_claims.dropna(), 90),
                      "claims_max": g.n_claims.max()})


gq = gold[gold.question_number.isin(A.question_number.unique())]
gold_row = pd.Series({"answers": len(gq), "chars_p10": pct(gq.chars, 10), "chars_p50": pct(gq.chars, 50),
                      "chars_p90": pct(gq.chars, 90), "chars_p99": pct(gq.chars, 99), "chars_max": gq.chars.max(),
                      "words_p50": pct(gq.words, 50), "words_p90": pct(gq.words, 90)})

com = ok[(ok.set == "full") & (ok.embedding == "jua-4b-mixed") & ok.context_id.isin(COMMON)]
t2 = com.groupby("llm").apply(dist, include_groups=False).reindex(LLMS)
t2.loc["gold answer"] = gold_row
t2["chars_p50_vs_gold"] = t2.chars_p50 / gold_row.chars_p50
save(t2.reset_index().rename(columns={"index": "llm"}), "t2_length_by_llm_common_conditions",
     "Answer length per LLM, 4 common conditions (closed book, S1/S2/oracle @4k, jua), answered only")

t3 = com.groupby(["llm", "context_id"]).apply(dist, include_groups=False).reset_index()
t3["llm"] = pd.Categorical(t3.llm, LLMS)
t3["context_id"] = pd.Categorical(t3.context_id, COMMON)
save(t3.sort_values(["llm", "context_id"])[["llm", "context_id", "answers", "chars_p10", "chars_p50", "chars_p90",
                                             "chars_max", "words_p50", "out_tokens_p50", "claims_p50"]],
     "t3_length_by_llm_and_condition", "Answer length per LLM and common condition")

runs = A.groupby(["run_id", "llm", "prompt", "condition", "set"]).agg(
    questions=("question_number", "size"), abstained=("abstained", "mean"),
    out_tokens_max=("out_tokens", "max")).reset_index().merge(
    ok.groupby("run_id").agg(answered=("chars", "size"), chars_p50=("chars", "median"),
                             chars_p90=("chars", lambda s: pct(s, 90)), chars_max=("chars", "max"),
                             claims_p50=("n_claims", "median")).reset_index(), on="run_id", how="left")
vs = S.groupby("run_id").agg(V_strict=("V_strict", "mean"), V=("V", "mean")).reset_index()
runs = runs.merge(vs, on="run_id", how="left").sort_values(["llm", "set", "condition"])
save(runs.drop(columns="run_id"), "t4_length_by_run", "Every run (length over answered questions; V over scored ones)")

# ---------------------------------------------------------------- 3. does length buy coverage?
# Two-way fixed effects (question + run) by alternating demeaning; slope of V on log2(chars): the change in nugget
# coverage when one answer is twice as long as another answer of the same run, to the same question.
def twfe_slope(d: pd.DataFrame, y: str) -> tuple[float, float, int]:
    d = d[d.chars > 0][["question_number", "run_id", y, "chars"]].dropna().copy()
    d["x"] = np.log2(d.chars)
    yy, xx = d[y].to_numpy(float), d.x.to_numpy(float)
    q, r = d.question_number.to_numpy(), d.run_id.to_numpy()
    for _ in range(200):
        yy = yy - pd.Series(yy).groupby(q).transform("mean").to_numpy()
        xx = xx - pd.Series(xx).groupby(q).transform("mean").to_numpy()
        yy = yy - pd.Series(yy).groupby(r).transform("mean").to_numpy()
        xx = xx - pd.Series(xx).groupby(r).transform("mean").to_numpy()
    b = float((xx * yy).sum() / (xx * xx).sum())
    # cluster-robust SE by question
    e = yy - b * xx
    g = pd.DataFrame({"q": q, "s": xx * e}).groupby("q").s.sum().to_numpy()
    se = float(np.sqrt((g ** 2).sum()) / (xx * xx).sum())
    return b, se, len(d)


full = S[(S.set == "full")]
out = []
for llm in ["all"] + LLMS:
    d = full if llm == "all" else full[full.llm == llm]
    for y in ["V_strict", "V"]:
        b, se, n = twfe_slope(d, y)
        out.append({"llm": llm, "metric": y, "slope_per_doubling": b, "se_cluster_q": se, "n": n})
save(pd.DataFrame(out), "t5_coverage_vs_length_fixed_effects",
     "Nugget coverage vs log2(answer chars), question + run fixed effects, full runs, answered only")

# relative length = chars / median chars of all answered full-run answers to that question
full = full[full.chars > 0].copy()
full["rel_len"] = full.chars / full.groupby("question_number").chars.transform("median")
full["rel_bin"] = pd.cut(full.rel_len, [0, .5, .75, 1, 1.33, 2, np.inf],
                         labels=["<0.5", "0.5-0.75", "0.75-1", "1-1.33", "1.33-2", ">2"])
t6 = full.groupby(["llm", "rel_bin"], observed=True).agg(n=("V", "size"), V_strict=("V_strict", "mean"),
                                                         V=("V", "mean")).reset_index()
t6["llm"] = pd.Categorical(t6.llm, LLMS)
save(t6.sort_values(["llm", "rel_bin"]), "t6_coverage_by_relative_length",
     "Mean coverage by length relative to the question's median answer (full runs)")

# LLM ranking with and without a length control: OLS of V_strict on LLM + condition + question dummies (+ log2 chars),
# common conditions only, answered only.
c = full[full.condition.isin(COMMON)].dropna(subset=["V_strict"]).copy()
def llm_effects(with_len: bool) -> pd.Series:
    X = pd.get_dummies(c[["llm", "condition", "question_number"]], drop_first=False, dtype=float)
    X = X.drop(columns=["llm_sabia-4", "condition_closed_book", f"question_number_{c.question_number.min()}"])
    if with_len:
        X["log2_chars"] = np.log2(c.chars)
    X.insert(0, "const", 1.0)
    beta, *_ = np.linalg.lstsq(X.to_numpy(), c.V_strict.to_numpy(float), rcond=None)
    s = pd.Series(beta, index=X.columns)
    return pd.concat([pd.Series({"sabia-4": 0.0}), s[[k for k in s.index if k.startswith("llm_")]]
                      .rename(lambda k: k[4:])]).reindex(LLMS).pipe(lambda x: x if not with_len else
                                                                       pd.concat([x, s[["log2_chars"]]]))
e0, e1 = llm_effects(False), llm_effects(True)
t7 = pd.DataFrame({"term": e1.index, "no_length_control": e0.reindex(e1.index).values,
                   "with_log2_chars": e1.values})
save(t7, "t7_llm_effects_with_and_without_length",
     "V_strict difference vs Sabiá-4 (question + condition fixed effects), common conditions, answered only")

# S2 vs S1 at 4k, paired by question: is the S2 gain a length effect? dV = a + b*dlog2(chars); a = gain at equal length
p = full[full.condition.isin(["S1_budget4000", "S2_budget4000"]) & (full.embedding == "jua-4b-mixed")]
w = p.pivot_table(index=["llm", "question_number"], columns="condition", values=["V_strict", "chars"]).dropna()
pr = []
for llm, g in w.groupby(level="llm"):
    dv = g[("V_strict", "S2_budget4000")] - g[("V_strict", "S1_budget4000")]
    dl = np.log2(g[("chars", "S2_budget4000")] / g[("chars", "S1_budget4000")])
    X = np.column_stack([np.ones(len(g)), dl])
    (a, b), *_ = np.linalg.lstsq(X, dv.to_numpy(float), rcond=None)
    pr.append({"llm": llm, "pairs": len(g), "chars_p50_S1": g[("chars", "S1_budget4000")].median(),
               "chars_p50_S2": g[("chars", "S2_budget4000")].median(), "mean_dlog2_chars": dl.mean(),
               "dV_strict_raw": dv.mean(), "dV_strict_at_equal_length": a, "slope_per_doubling": b})
t8 = pd.DataFrame(pr).set_index("llm").reindex(LLMS).reset_index()
save(t8, "t8_s2_vs_s1_length_adjusted", "S2 − S1 @4k (jua), paired by question, both answered")

# ---------------------------------------------------------------- figures
fig, ax = plt.subplots(figsize=(9, 4.2))
data = [com[com.llm == m].chars for m in LLMS] + [gq.chars]
bp = ax.boxplot(data, whis=(5, 95), showfliers=False, patch_artist=True, widths=.6)
for patch, colr in zip(bp["boxes"], [COLORS[m] for m in LLMS] + ["#999999"]):
    patch.set_facecolor(colr)
for i, d in enumerate(data, 1):
    ax.scatter([i], [d.max()], marker="x", color="k", s=18, zorder=3)
ax.set_yscale("log")
ax.set_xticks(range(1, len(LLMS) + 2), LLMS + ["gold answer"])
ax.set_ylabel("answer length (characters, log)")
ax.set_title("Answer length per generator: 4 common conditions, 715 questions (box p25–p75, whiskers p5–p95, × max)",
             fontsize=9)
ax.grid(axis="y", alpha=.3)
fig.tight_layout()
fig.savefig(OUT / "fig1_length_by_llm.png", dpi=150)

fig, ax = plt.subplots(figsize=(7, 4))
for m in LLMS:
    t = np.sort(A[(A.llm == m) & A.out_tokens.notna()].out_tokens.to_numpy())
    ax.plot(t, np.arange(1, len(t) + 1) / len(t), color=COLORS[m], label=m)
ax.axvline(CAP, color="k", ls="--", lw=1)
ax.text(CAP, .05, " max_tokens = 4000", fontsize=8)
ax.set_xscale("log")
ax.set_xlabel("output tokens per answer (log; JSON with claims and quotes)")
ax.set_ylabel("cumulative share of answers")
ax.set_title("Output tokens vs the cap, every answer of every run", fontsize=9)
ax.legend(fontsize=8)
ax.grid(alpha=.3)
fig.tight_layout()
fig.savefig(OUT / "fig2_output_tokens_ecdf.png", dpi=150)

fig, axs = plt.subplots(1, 2, figsize=(10, 4), sharex=True)
for ax, y in zip(axs, ["V_strict", "V"]):
    for m in LLMS:
        g = t6[t6.llm == m]
        ax.plot(g.rel_bin.astype(str), g[y], marker="o", color=COLORS[m], label=m)
    ax.set_title(f"mean {y} by relative answer length", fontsize=9)
    ax.set_xlabel("chars / median chars of all answers to the question")
    ax.grid(alpha=.3)
axs[0].legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "fig3_coverage_by_relative_length.png", dpi=150)

fig, ax = plt.subplots(figsize=(7, 4.5))
rf = runs[runs.set == "full"]
for m in LLMS:
    g = rf[rf.llm == m]
    cb = g.prompt == "answer_closed_v1"
    ax.scatter(g[~cb].chars_p50, g[~cb].V_strict, color=COLORS[m], label=m, s=30)
    ax.scatter(g[cb].chars_p50, g[cb].V_strict, color=COLORS[m], marker="s", edgecolor="k", s=40)
ax.set_xlabel("median answer length of the run (characters)")
ax.set_ylabel("mean V_strict of the run")
ax.set_title("Full runs (715 q): length vs coverage (squares = closed book)", fontsize=9)
ax.legend(fontsize=8)
ax.grid(alpha=.3)
fig.tight_layout()
fig.savefig(OUT / "fig4_runs_length_vs_vstrict.png", dpi=150)
print("\nfigures in", OUT)
