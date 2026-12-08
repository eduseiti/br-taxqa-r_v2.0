#!/usr/bin/env python3
"""Data for the "Experiments" view of the explorer (docs/explorer/index.html, #/x).

No LLM or API calls: it reads the narrative catalog (scripts/report/experiments_catalog.yaml) and the result
tables already on disk, and writes docs/explorer/data/experiments.js (gitignored, like the rest of
docs/explorer/data/). Takes ≈ 1 min, most of it the Gemini − jua paired retrieval statistics.

    .venv/bin/python scripts/report/build_experiments_data.py

Reads:
- runs/retrieval/<embedding>/irpf/eval/v3_either_containment_merge_skip/{metrics,comparisons}.csv, and
  per_question.csv.gz for the Gemini − jua comparisons (computed as in build_dashboard_data.py). per_question.csv.gz
  is gitignored: regenerate it with `rag.py evaluate --token-metrics` or take it from the HF evaluation repo;
- nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/{runs,comparisons}.csv, per_question.csv.gz, and
  ctxsupport_per_question.csv.gz (the retrieval stage judged by the gold nuggets: Retrieval data, "gold nuggets");
- the analysis tables named by the catalog's `table` blocks, and the slices / cross-set / judge comparisons;
- segmented/chunks_all.csv.gz (chunks per strategy), nuggets/gold/v0-auto/nuggets.jsonl, dataset/questions.jsonl.

The view needs only this file: it works without the question-trace and explorer data.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_dashboard_data as BD  # noqa: E402  (reuses its paths, chunk counts and Gemini − jua statistics)

ROOT = BD.ROOT
OUT = ROOT / "docs" / "explorer" / "data" / "experiments.js"
CATALOG = HERE / "experiments_catalog.yaml"
EVAL = "v3_either_containment_merge_skip"
TABLES, ANALYSIS = BD.TABLES, BD.ANALYSIS
RUN_METRICS = ["V_strict", "V", "A_strict", "W", "any_contradicts", "abstained", "answer_chars"]
COMP_COLS = ["llm", "a", "b", "metric", "n", "mean_a", "mean_b", "diff", "ci_lo", "ci_hi", "p_perm",
             "cluster_ci_lo", "cluster_ci_hi"]
BLOCK_TYPES = {"md", "retrieval_curve", "retrieval_pairs", "runs_grid", "answer_pairs", "table", "inline",
               "examples", "strategies", "nuggetset", "strategy_summary", "embedding_summary", "stackbar", "dotplot_4k",
               "levels_table", "nugget_pairs"}
LEVELS = ["document", "article", "provision"]
VERDICTS = {"supported", "partly", "not_supported", "method"}


def clean(v):
    if v is None:
        return None
    if isinstance(v, float):
        return None if math.isnan(v) else round(v, 5)
    if hasattr(v, "item"):
        return clean(v.item())
    return v


def records(df: pd.DataFrame) -> dict:
    return {"cols": list(df.columns), "rows": [[clean(x) for x in r] for r in df.itertuples(index=False)]}


def matches(series: pd.Series, want) -> pd.Series:
    """Filter value(s); numbers match numerically, so "0.1500" in a CSV equals 0.15 in the catalog."""
    want = want if isinstance(want, list) else [want]
    num = pd.to_numeric(series, errors="coerce")
    m = pd.Series(False, index=series.index)
    for w in want:
        if isinstance(w, (int, float)) and not isinstance(w, bool):
            m |= (num - w).abs() < 1e-9
        else:
            m |= series.astype(str) == str(w)
    return m


# ------------------------------------------------------------------------------------------------------------
# global data sets
# ------------------------------------------------------------------------------------------------------------

RET_N: dict = {}   # n_questions[emb][level][view][slice][metric]: the same for every strategy and cutoff


def retrieval_data() -> tuple[dict, list]:
    """values[emb][level][view][slice][metric][strategy] = {cutoff: value} (gold = all) and all comparisons.
    Also fills RET_N with the number of questions behind each value."""
    vals: dict = {}
    comps = []
    for emb in BD.EMBS:
        d = ROOT / "runs/retrieval" / emb / "irpf/eval" / EVAL
        m = pd.read_csv(d / "metrics.csv", dtype={"cutoff": str})
        m = m[(m.gold == "all") & m.view.isin(["budget", "unit"])]
        for r in m.itertuples(index=False):
            (vals.setdefault(emb, {}).setdefault(r.level, {}).setdefault(r.view, {}).setdefault(r.slice, {})
             .setdefault(r.metric, {}).setdefault(r.strategy, {}))[r.cutoff] = clean(r.value)
            (RET_N.setdefault(emb, {}).setdefault(r.level, {}).setdefault(r.view, {}).setdefault(r.slice, {}))[r.metric] = \
                int(r.n_questions)
        c = pd.read_csv(d / "comparisons.csv", dtype={"cutoff": str})
        c = c[c.view.isin(["budget", "unit"])]
        for r in c.itertuples(index=False):
            comps.append([emb, r.a, r.b, r.level, r.view, r.cutoff, r.metric, clean(r.mean_a), clean(r.mean_b),
                          clean(r.diff), clean(r.ci_low), clean(r.ci_high), clean(r.p_permutation), int(r.n_questions)])
    print("  Gemini − jua paired statistics …")
    x = BD.cross_embedding_comparisons()
    x = x[x.view.isin(["budget", "unit"])]
    for r in x.itertuples(index=False):
        s = r.a.split("@")[0]
        comps.append(["cross", s, s, r.level, r.view, r.cutoff, r.metric, clean(r.mean_a), clean(r.mean_b),
                      clean(r.diff), clean(r.ci_low), clean(r.ci_high), clean(r.p_permutation), int(r.n_questions)])
    return vals, comps


NUGRET: dict = {}
NUG_METRICS = ["V_strict", "V", "A_strict", "A", "W", "any_contradicts"]
NUG_PAIRS = [("S1", "S2"), ("S2", "S3"), ("S2", "S2c"), ("S3", "S4"), ("S1", "S2c")]


def nugget_retrieval() -> dict:
    """The retrieval stage judged by the gold nuggets: context support (``nuggets.py ctxsupport``) per strategy and
    budget, both embeddings, plus paired comparisons over the questions both contexts were judged on.

    values[emb][slice][metric][strategy][budget] = mean; n[emb][strategy][budget] = questions judged (all slice).
    Strategy ``oracle`` is the gold-text context (jua only). Slice ``oracle`` = the questions with an oracle
    context (a gold text in the corpus, 596). Contexts judged on part of the questions (the pilot sample) keep
    their n so the page can mark them."""
    sys.path.insert(0, str(ROOT / "scripts" / "nuggets"))
    from nuggetizer import scoring  # noqa: E402  (paired bootstrap / permutation / chapter clusters)
    pq = pd.read_csv(TABLES / "ctxsupport_per_question.csv.gz", dtype={"question_number": str})
    pq = pq[pq.source == "judge"].copy()   # empty contexts (oracle without gold text) are not retrieval results
    parsed = pq.context_id.str.extract(r"^(S1|S2c|S2|S3|S4|oracle)_budget(\d+)(?:@(.+))?$")
    pq["strategy"], pq["budget"], pq["emb"] = parsed[0], parsed[1], parsed[2].fillna("jua-4b-mixed")
    pq = pq[pq.strategy.notna()]
    oracle_q = set(pq[(pq.strategy == "oracle") & (pq.budget == "4000")].question_number)
    vals: dict = {}
    ns: dict = {}
    for (emb, s, b), g in pq.groupby(["emb", "strategy", "budget"]):
        ns.setdefault(emb, {}).setdefault(s, {})[b] = int(len(g))
        for sl, gs in (("all", g), ("oracle", g[g.question_number.isin(oracle_q)])):
            for m in NUG_METRICS:
                vals.setdefault(emb, {}).setdefault(sl, {}).setdefault(m, {}).setdefault(s, {})[b] = clean(gs[m].mean())
    pq["grp"] = "ctx"
    comps = []
    def add(emb, a, b, ca, cb):
        if not {ca, cb} <= set(pq.context_id):
            return
        for r in scoring.compare(pq, ca, cb, ["grp"]).itertuples(index=False):
            comps.append([emb, a, b, ca.split("_budget")[1].split("@")[0], r.metric, clean(r.mean_a), clean(r.mean_b),
                          clean(r.diff), clean(r.ci_lo), clean(r.ci_hi), clean(r.p_perm), int(r.n)])
    for emb in sorted(ns):
        sfx = "" if emb == "jua-4b-mixed" else "@" + emb
        for bud in sorted({b for s in ns[emb].values() for b in s}, key=int):
            for a, b in NUG_PAIRS:
                add(emb, a, b, f"{a}_budget{bud}{sfx}", f"{b}_budget{bud}{sfx}")
            if emb == "jua-4b-mixed":
                for s in ("S1", "S2"):
                    add(emb, s, "oracle", f"{s}_budget{bud}", f"oracle_budget{bud}")
        for s in ("S1", "S2"):          # budget steps
            for lo, hi in (("2000", "4000"), ("4000", "8000")):
                add(emb, f"{s} {int(lo) // 1000}k", f"{s} {int(hi) // 1000}k", f"{s}_budget{lo}{sfx}", f"{s}_budget{hi}{sfx}")
    for s in sorted({s for s in ns.get("gemini-emb-2", {})}):
        for bud in sorted(ns["gemini-emb-2"][s], key=int):
            add("cross", s, s, f"{s}_budget{bud}", f"{s}_budget{bud}@gemini-emb-2")
    print(f"  nugget support: {sum(len(b) for e in ns.values() for b in e.values())} contexts, {len(comps)} comparisons")
    return {"values": vals, "n": ns, "n_oracle_questions": len(oracle_q),
            "comps": {"cols": ["embedding", "a", "b", "budget", "metric", "mean_a", "mean_b", "diff", "lo", "hi", "p", "n"],
                      "rows": comps}}


def answer_data() -> dict:
    runs = pd.read_csv(TABLES / "runs.csv")
    comps = pd.read_csv(TABLES / "comparisons.csv")
    pq = pd.read_csv(TABLES / "per_question.csv.gz", dtype={"question_number": str},
                     usecols=["llm", "context_id", "question_number", "V_strict"])
    qs = [json.loads(l) for l in (ROOT / "dataset/questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    qids = [q["question_number"] for q in qs]
    pos = {q: i for i, q in enumerate(qids)}
    per_run: dict[str, list] = {}
    for (llm, cid), g in pq.groupby(["llm", "context_id"]):
        arr = [None] * len(qids)
        for q, v in zip(g.question_number, g.V_strict):
            arr[pos[q]] = None if pd.isna(v) else round(float(v), 3)
        per_run[f"{llm}|{cid}"] = arr
    return {
        "runs": records(runs[["llm", "context_id", "n"] + RUN_METRICS]),
        "comps": records(comps[COMP_COLS]),
        "qids": qids,
        "qsum": [q["question_summary"] for q in qs],
        "pq": per_run,
    }


def strategies_data() -> list:
    chunks = pd.read_csv(ROOT / "segmented/chunks_all.csv.gz",
                         usecols=["Tipo", "arquivo", "variante", "n_tokens_qwen3", "unidade_id", "chunk_id"],
                         dtype=str, keep_default_na=False)
    chunks["n_tokens_qwen3"] = pd.to_numeric(chunks.n_tokens_qwen3)
    excl = yaml.safe_load((ROOT / "scripts/rag/corpus_exclusions.yaml").read_text()) or {}
    docs = set(excl.get("documents") or {})
    files = {a for a in chunks.arquivo.unique() if a.split(".")[0] in docs}
    out = []
    for r in BD.strategy_chunk_counts(chunks, files):
        sub_tokens = r["tokens_median"]
        out.append({"strategy": r["strategy"], "description": r["description"], "chunks": r["chunks"],
                    "tokens_median": sub_tokens, "tokens_mean": round(r["tokens_mean"], 1), "by_tipo": r["by_tipo"]})
    return out


def nugget_set() -> dict:
    ns = [json.loads(l) for l in (ROOT / "nuggets/gold/v0-auto/nuggets.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    per_q = pd.Series([n["question_number"] for n in ns]).value_counts()
    cats = pd.Series([n.get("category") or "—" for n in ns]).value_counts()
    return {"n_nuggets": len(ns), "n_vital": sum(n["importance"] == "vital" for n in ns),
            "n_questions": int(per_q.size), "per_q_median": float(per_q.median()),
            "per_q_min": int(per_q.min()), "per_q_max": int(per_q.max()),
            "categories": {k: int(v) for k, v in cats.items()}}


# ------------------------------------------------------------------------------------------------------------
# blocks
# ------------------------------------------------------------------------------------------------------------

_csv_cache: dict[Path, pd.DataFrame] = {}


def read_csv(p: Path) -> pd.DataFrame:
    if p not in _csv_cache:
        _csv_cache[p] = pd.read_csv(p, dtype=str, keep_default_na=False)
    return _csv_cache[p]


def answer_pair_rows(b: dict, eid: str) -> list:
    src = {"primary": TABLES / "comparisons.csv", "slices": ANALYSIS / "slices_comparisons.csv",
           "crossset": ANALYSIS / "crossset_comparisons.csv",
           "judge": ANALYSIS / "judge_comparisons_gemini-3.1-pro.csv"}[b.get("source", "primary")]
    df = read_csv(src)
    out = []
    for want in b["rows"]:
        m = df.metric == b.get("metric", "V_strict")
        for k, v in want.items():
            m &= matches(df[k], v)
        hit = df[m]
        if len(hit) != 1:
            raise SystemExit(f"{eid}: answer_pairs row {want} matches {len(hit)} rows of {src.name}")
        r = hit.iloc[0]
        f = lambda c: None if r.get(c, "") in ("", None) else float(r[c])  # noqa: E731
        extra = {k: v for k, v in want.items() if k not in ("llm", "a", "b")}
        out.append({"llm": r.llm, "a": r.a, "b": r.b, "n": int(float(r.n)), "mean_a": f("mean_a"), "mean_b": f("mean_b"),
                    "diff": f("diff"), "lo": f("ci_lo"), "hi": f("ci_hi"), "p": f("p_perm"),
                    "clo": f("cluster_ci_lo"), "chi": f("cluster_ci_hi"), "tag": " · ".join(map(str, extra.values()))})
    return out


def table_block(b: dict, eid: str) -> dict:
    p = ROOT / b["source"]
    df = read_csv(p)
    for k, v in (b.get("filter") or {}).items():
        if k not in df.columns:
            raise SystemExit(f"{eid}: filter column {k!r} not in {p}")
        df = df[matches(df[k], v)]
    cols = b["columns"]
    for c, _, _ in cols:
        if c not in df.columns:
            raise SystemExit(f"{eid}: column {c!r} not in {p} ({list(df.columns)})")
    if df.empty:
        raise SystemExit(f"{eid}: table {p.name} is empty after the filter")
    rows = []
    for _, r in df.iterrows():
        row = []
        for c, _, fm in cols:
            v = r[c]
            if fm in ("text", "llm", "ctx"):
                row.append(v)
            else:
                row.append(None if v == "" else float(v))
        rows.append(row)
    return {"labels": [c[1] for c in cols], "formats": [c[2] for c in cols], "rows": rows}


def levels_table(b: dict, eid: str) -> list:
    """[{label, rows: [[label, {level: [recall, hit]}]], default}] from the citations-vs-retrieval table (t6)."""
    df = read_csv(ROOT / b["source"])
    out = []
    for g in b["groups"]:
        rows = []
        for src, label in g["rows"]:
            cells = {}
            for lv in LEVELS:
                hit = df[(df.source == src) & (df.level == lv)]
                if len(hit) != 1:
                    raise SystemExit(f"{eid}: levels_table: {src!r} at {lv} matches {len(hit)} rows")
                cells[lv] = [float(hit.iloc[0]["recall"]), float(hit.iloc[0]["cited@any / hit"])]
            rows.append([label, cells])
        out.append({"label": g["label"], "default": bool(g.get("default")), "rows": rows})
    return out


def resolve_block(b: dict, eid: str, ret: dict, ans: dict, run_keys: set) -> None:
    t = b["type"]
    if t not in BLOCK_TYPES:
        raise SystemExit(f"{eid}: unknown block type {t}")
    if t == "table":
        b["data"] = table_block(b, eid)
    elif t == "answer_pairs":
        b["data"] = answer_pair_rows(b, eid)
    elif t == "levels_table":
        b["data"] = levels_table(b, eid)
    elif t == "nugget_pairs":
        have = {(r[0], r[1], r[2], r[3]) for r in NUGRET["comps"]["rows"] if r[4] == b.get("metric", "V_strict")}
        for a_, b_, bud in b["rows"]:
            if (b["embedding"], a_, b_, str(bud)) not in have:
                raise SystemExit(f"{eid}: nugget_pairs row {[a_, b_, bud]} ({b['embedding']}) not in the nugget comparisons")
    elif t == "stackbar":
        if sum(x[1] for x in b["segments"]) != b["total"]:
            raise SystemExit(f"{eid}: stackbar segments do not add up to {b['total']}")
    elif t in ("retrieval_curve", "retrieval_pairs"):
        for emb in b["embeddings"]:
            if emb != "cross" and emb not in ret:
                raise SystemExit(f"{eid}: embedding {emb}")
        if t == "retrieval_curve":
            for emb in b["embeddings"]:
                try:
                    ret[emb][b["level"]][b["view"]][b.get("slice", "all")][b["metric"]]
                except KeyError:
                    raise SystemExit(f"{eid}: no retrieval values for {emb} {b}")
    elif t in ("runs_grid", "examples"):
        pairs = ([(l, c) for l in b["llms"] for c in b["contexts"]] if t == "runs_grid"
                 else [(b["llm"], b["a"]), (b["llm"], b["b"])])
        if t == "examples" and not all(f"{l}|{c}" in ans["pq"] for l, c in pairs):
            raise SystemExit(f"{eid}: examples need per-question scores for {pairs}")
        if t == "runs_grid" and not any(f"{l}|{c}" in run_keys for l, c in pairs):
            raise SystemExit(f"{eid}: runs_grid matches no run")


def resolve(cat: dict, ret: dict, ans: dict) -> dict:
    ids = [e["id"] for e in cat["experiments"]]
    if len(set(ids)) != len(ids):
        raise SystemExit("duplicate experiment ids")
    known = set(ids)
    run_keys = {f"{l}|{c}" for l, c, *_ in ans["runs"]["rows"]}
    for c in cat["conclusions"]:
        if c["verdict"] not in VERDICTS:
            raise SystemExit(f"{c['id']}: verdict {c['verdict']!r}")
        for e in c["evidence"]:
            if e not in known:
                raise SystemExit(f"{c['id']}: unknown evidence {e}")
    for e in cat["experiments"]:
        for n in e.get("next", []):
            if n not in known:
                raise SystemExit(f"{e['id']}: unknown next {n}")
        for s in e.get("sources", []):
            if not (ROOT / "docs" / s).exists():
                raise SystemExit(f"{e['id']}: source note docs/{s} not found")
        e["concludes"] = [c["id"] for c in cat["conclusions"] if e["id"] in c["evidence"]]
        for b in e.get("blocks", []):
            resolve_block(b, e["id"], ret, ans, run_keys)
    for hl in cat["summary"]["headlines"]:
        for d in hl.get("details", []):
            if d not in known:
                raise SystemExit(f"{hl['id']}: unknown details link {d}")
        for b in hl.get("blocks", []):
            resolve_block(b, hl["id"], ret, ans, run_keys)
    return cat


def main() -> None:
    cat = yaml.safe_load(CATALOG.read_text(encoding="utf-8"))
    print("retrieval tables …")
    ret, rcomps = retrieval_data()
    print("answer tables …")
    ans = answer_data()
    global NUGRET
    print("nugget support …")
    NUGRET = nugget_retrieval()
    print("strategies, nugget set …")
    data = {
        "generated": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "eval_id": EVAL,
        "catalog": resolve(cat, ret, ans),
        "retrieval": ret,
        "retrieval_n": RET_N,
        "rcomps": {"cols": ["embedding", "a", "b", "level", "view", "cutoff", "metric", "mean_a", "mean_b", "diff",
                            "lo", "hi", "p", "n"], "rows": rcomps},
        "answers": ans,
        "strategies": strategies_data(),
        "ctxsupport": records(pd.read_csv(TABLES / "ctxsupport_runs.csv")),
        "nugret": NUGRET,
        "nugget_set": nugget_set(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str)
    OUT.write_text(f"window.EXP_X={s};\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.2f} MB): {len(cat['experiments'])} experiments, "
          f"{len(cat['conclusions'])} conclusions, {len(cat['summary']['headlines'])} headlines, {len(rcomps)} retrieval comparisons, {len(ans['pq'])} scored runs")


if __name__ == "__main__":
    main()
