# Answer length: the limits we set, the length distribution of every generator, and its effect on nugget coverage

**Generated:** 2026-12-07 12:39:16 (local time, from `date +%Y%m%d_%H%M%S`).
**Question (user, 2026-12-07):** did we set a length limit for the generated answers? Whatever the limit, is any
generator writing answers long enough to inflate its gold-nugget coverage? Nugget scores (`V_strict`, `V`, `A`, `W`)
measure only recall, so a longer answer can cover more nuggets without being better.
**Script:** `scripts/report/answer_length_analysis.py` (`python3`, because the `.venv` has no matplotlib). It makes no
API calls and runs in ≈ 6 s. Tables and figures are in [`20261207_123916_answer_length/`](20261207_123916_answer_length/).
**Inputs:** all 64 answer runs (`runs/answers/**/answers.jsonl`: 25,525 answer records, pilot and full sets, both
embeddings, closed book) and the nugget scores per question (`nuggets/scoring/tables/gold-v0-auto/gemini-3.8-flash/all/per_question.csv.gz`,
primary set, judge Gemini 3.8 Flash). Gold answers come from `dataset/questions.jsonl` (`answer_cleaned`).

**Length** is measured on the text the nugget judge scores: the `answer` field, which joins the claim texts with
newlines and leaves out the quotes (`ragpipe/generation.py`, `answer_line`). It is counted in characters and in
whitespace-separated words. **Output tokens** are the provider's count (`usage.output`), which covers the whole JSON
object, quotes included.

## 1. Short answer

- **We set no limit on answer length.** The only hard limit is the output-token cap, `max_tokens` = 4,000 for every
  generator (`scripts/rag/llms.yaml`). The prompts (`scripts/rag/prompts/answer_v1.pt.md`, `answer_closed_v1.pt.md`)
  ask for "uma lista de afirmações **curtas** e completas" (a list of short, complete claims) and, in RAG, for quotes
  of "até cerca de 30 palavras" (up to about 30 words). They set no limit on the number of claims or on the total length.
- **The cap was hit once in 25,525 answer records:** Sabiazinho-4, closed book, Q672. The provider rejected the
  truncated JSON (`max_tokens_reached`), so that question was scored as an error, with 0 coverage. Every other answer
  ended with `finish = stop`. The longest answers used 40–92 % of the cap (§2).
- **No generator writes answers that are long next to the gold answers.** The median answer is 543–806 characters,
  against 536 for the gold answer. The 99th percentile is 1.9–2.6 k characters for the generators but 6.3 k for the
  gold answers. The generators are 1.0–1.5× the gold median and have a much shorter tail (§3).
- **Longer answers do cover more nuggets.** Compare two answers to the same question in the same run: the one twice
  as long has V_strict higher by **+0.076** (SE 0.007). This is an association, not necessarily a causal effect (§4).
- **Length does not explain the main results.** GPT-6.2 Sol writes the *shortest* answers and still has the highest
  coverage. Controlling for length widens its lead over Sabiá-4 (+0.130 → +0.162 V_strict). The S2 − S1 gain at 4k,
  paired by question, stays about the same at equal length for four of the five generators. For GPT-5.6 Luna, the
  small gain on questions where both runs answered (+0.005) is a length effect (−0.006 at equal length). Luna's S2
  gain in the headline numbers comes from fewer abstentions, which this check leaves out (§5).

## 2. The cap: no answer was cut, except one error

`t1_cap_check_by_llm.csv`, `t1b_errors.csv`, `fig2_output_tokens_ecdf.png`

| generator | answer records | ok | skipped (empty context) | errors | max output tokens | p99 | > 2,000 tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sabiazinho-4 | 5,215 | 5,090 | 124 | 1 | 2,564 (64 % of cap) | 1,562 | 7 |
| Sabiá-4 | 6,645 | 6,521 | 124 | 0 | 3,698 (92 %) | 1,949 | 59 |
| GPT-5.6 Luna | 6,645 | 6,521 | 124 | 0 | 1,596 (40 %) | 1,044 | 0 |
| GPT-5.6 Terra | 3,160 | 3,036 | 124 | 0 | 2,111 (53 %) | 1,258 | 1 |
| GPT-6.2 Sol | 2,860 | 2,741 | 119 | 0 | 2,255 (56 %) | 1,441 | 3 |

Sabiá-4 comes closest to the cap, but its extra tokens go into the **quotes**, which the judge never sees. At 4k in
RAG (jua), the median quote length per answer is 898–903 characters for the two Sabiá models and 469–562 for the GPT
models. Of all Sabiá-4 quotes, 37 % are longer than the prompt's ≈ 30 words (Sabiazinho-4: 24 %, Luna: 13 %, Terra:
2 %, Sol: 1 %). This raises cost, but it has no effect on nugget coverage.

## 3. Length distribution

**Common conditions** (`t2_length_by_llm_common_conditions.csv`, `fig1_length_by_llm.png`). These are the 4 conditions
that all five generators ran on the 715 questions: closed book, S1@4k, S2@4k and oracle@4k (jua). The figures are
over answered questions only.

| generator | answers | chars p10 | p50 | p90 | p99 | max | words p50 | claims p50 (p90) | p50 vs gold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sabiazinho-4 | 2,663 | 314 | 740 | 1,319 | 1,873 | 2,449 | 115 | 4 (6) | 1.38× |
| Sabiá-4 | 2,597 | 349 | 806 | 1,492 | 2,392 | 3,360 | 127 | 4 (7) | 1.50× |
| GPT-5.6 Luna | 2,372 | 259 | 694 | 1,337 | 2,121 | 3,214 | 111 | 3 (6) | 1.29× |
| GPT-5.6 Terra | 2,662 | 289 | 738 | 1,535 | 2,578 | 4,159 | 120 | 3 (6) | 1.38× |
| GPT-6.2 Sol | 2,675 | 259 | 543 | 1,234 | 2,249 | 3,521 | 93 | 2 (5) | 1.01× |
| *gold answer* | 715 | 163 | 536 | 1,985 | 6,274 | 21,522 | 84 | — | 1 |

- **By condition** (`t3_length_by_llm_and_condition.csv`). Closed-book answers are longer for the Sabiá models and
  Terra: a median of 928–980 characters, against 579–751 in RAG. With the oracle context, every generator writes
  slightly shorter answers. Sol's length barely changes across conditions (523–555).
- **Every run** (`t4_length_by_run.csv`: all 64 runs, pilot and both embeddings) shows no outlier run. The median
  length of a run is 442–980 characters, and no answer is longer than 4,159 characters.
- **V in t4 differs from the headline numbers.** Its `V_strict` / `V` columns average only the judged answers.
  Abstentions are left out, while `runs.csv` scores them as 0, so the values here are higher.

## 4. Coverage against length

`t5_coverage_vs_length_fixed_effects.csv`, `t6_coverage_by_relative_length.csv`, `fig3_coverage_by_relative_length.png`,
`fig4_runs_length_vs_vstrict.png`

The model regresses each judged answer's coverage on log₂(characters), with fixed effects for the question and for the
run. Standard errors are clustered by question. The data are the full runs, answered questions only (21,398 answers).

| | all | Sabiazinho-4 | Sabiá-4 | Luna | Terra | Sol |
|---|---:|---:|---:|---:|---:|---:|
| ΔV_strict per doubling | **+0.076** (0.007) | +0.048 (0.011) | +0.064 (0.010) | +0.077 (0.011) | +0.099 (0.013) | +0.150 (0.016) |
| ΔV per doubling | +0.072 (0.006) | +0.039 (0.010) | +0.056 (0.008) | +0.089 (0.010) | +0.109 (0.012) | +0.145 (0.014) |

**Relative length** is an answer's length divided by the median length of all answers to that question. For the
three GPT models, coverage rises steadily with relative length. For the two Sabiá models it flattens above 0.75× the
median: their longer answers do not cover more nuggets. These slopes do not show that length *causes* coverage. A
generator that knows more about a question, or found the right provision, may simply write more. Still, coverage is a
recall-only metric and verbosity is not penalized (contradictions are counted separately). So the relevant question
is whether length explains the *comparisons* the paper makes.

## 5. Do the comparisons survive a length control?

**Generators** (`t7_llm_effects_with_and_without_length.csv`). An OLS of V_strict on dummies for generator, condition
and question, with and without log₂(characters), on the common conditions, answered questions only. The table gives
each generator's difference from Sabiá-4:

| generator | no length control | with log₂(chars) |
|---|---:|---:|
| Sabiazinho-4 | −0.048 | −0.037 |
| GPT-5.6 Luna | +0.020 | +0.038 |
| GPT-5.6 Terra | +0.047 | +0.054 |
| GPT-6.2 Sol | +0.130 | **+0.162** |

The ranking is the same either way. The control helps the shorter writers (Sol, Luna) and costs the longest one
(Sabiá-4) a little. Length makes no generator look better than it is. If anything, it understates Sol's lead.

**S2 vs S1 at 4k** (`t8_s2_vs_s1_length_adjusted.csv`). This uses the jua runs, paired by question, on the questions
answered in both runs. It fits ΔV_strict = a + b·Δlog₂(chars), so *a* is the gain at equal length:

| generator | pairs | median chars S1 → S2 | ΔV_strict raw | at equal length |
|---|---:|---:|---:|---:|
| Sabiazinho-4 | 681 | 708 → 648 | +0.006 | +0.012 |
| Sabiá-4 | 669 | 735 → 770 | +0.025 | +0.024 |
| GPT-5.6 Luna | 492 | 737 → 779 | +0.005 | −0.006 |
| GPT-5.6 Terra | 675 | 665 → 707 | +0.018 | +0.010 |
| GPT-6.2 Sol | 684 | 556 → 571 | +0.011 | +0.010 |

S2 answers are 1–8 % longer than S1 answers for four generators, and shorter for Sabiazinho-4. At equal length the
gain stays positive for four of the five. Luna's gain on both-answered questions disappears at equal length, but its
headline S2 > S1 comes mainly from abstentions: 24.1 % with S1 and 16.6 % with S2 (`t4`). Abstentions are outside
this paired check, and they are not a length effect.

## 6. What to do before publication

1. **No rerun is needed.** The cap did not bind (one error in 25,525 answer records), and no generator writes unusually
   long answers: all stay within 1.5× the gold median, with a much shorter tail than the gold answers.
2. **Report the length table** (§3, table t2) and the **length-controlled comparison** (§5, t7 and t8) as a robustness
   check in the paper. The ranking of generators holds, and Sol's lead grows. The S2 > S1 gain holds at equal length
   except for Luna's both-answered subset.
3. **State the limits used**: `max_tokens` = 4,000, "short claims" and quotes of about 30 words, with no limit on the
   number of claims. Note that recall-based nugget metrics favor longer answers (§4), and that the contradiction rate
   is the only counterweight.
4. **Side finding:** Sabiá-4 (37 %) and Sabiazinho-4 (24 %) often exceed the 30-word quote guideline. This does not
   affect nugget scores, but it inflates their output tokens and cost.

## 7. Files

| file | content |
|---|---|
| `t1_cap_check_by_llm.csv`, `t1b_errors.csv` | answer statuses, finish reasons and output tokens against the cap; the one error |
| `t2_length_by_llm_common_conditions.csv` | length percentiles (chars, words, output tokens, claims) per generator, with the gold answers |
| `t3_length_by_llm_and_condition.csv` | the same per generator × common condition |
| `t4_length_by_run.csv` | all 64 runs: abstention rate, length, max output tokens, mean V_strict / V over judged answers |
| `t5_coverage_vs_length_fixed_effects.csv` | coverage per doubling of length, question + run fixed effects |
| `t6_coverage_by_relative_length.csv` | mean coverage by length relative to the question's median answer |
| `t7_llm_effects_with_and_without_length.csv` | generator effects with and without the length control |
| `t8_s2_vs_s1_length_adjusted.csv` | S2 − S1 @4k, raw and at equal length |
| `fig1_length_by_llm.png` … `fig4_runs_length_vs_vstrict.png` | length boxplots; output-token ECDF with the cap; coverage by relative length; runs' median length vs V_strict |
