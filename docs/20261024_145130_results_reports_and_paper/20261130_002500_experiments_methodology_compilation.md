# Experiments methodology: segmentation, embeddings, retrieval tests, nuggetization and answer evaluation

**Generated:** 2026-11-30 00:25:00 (local time, from `date +%Y%m%d_%H%M%S`).
**What this is:** one document that walks through the whole BR-TaxQA-R v2.0 RAG experiment, from the corpus to the
answer scores. It records the main decision at each stage, why it was made, and the numbers a paper needs. It
decides nothing new: every fact comes from the dated notes in `docs/` (map in §13).
**How to read it:**
- §1 is the short version: the question, the pipeline, and one line per stage.
- §2–§9 follow the pipeline in order. Each section begins with a **Decisions** box, then gives the details.
- §10 summarises the results the method produced, §11 the costs, §12 the threats to validity.
- Numbers are for the **final corpus** (after fix B, 2026-11-22, RIR/1999 excluded) unless a section says otherwise.

---

## 1. Overview

### 1.1 Research question

Does **hierarchical segmentation** of the legislation cited by the Receita Federal's *Perguntas e Respostas IRPF
2024* (the P&R, `docs/P&R IRPF 2024 - v1.0 - 2024.05.03.pdf`) give better chunks for a RAG system that answers its
**715 prose questions**? "Better" is measured twice:

1. **Retrieval quality.** Do the provisions that the official answer cites reach the context the generator sees?
   This needs no LLM.
2. **Answer quality.** How many of the official answer's facts (*nuggets*) does the generated answer state? An LLM
   judge measures this.

### 1.2 The pipeline

```
 P&R 2024 (715 Q&A, with legal references)
   │
   ├─► dataset v2.0: questions · references (resolved to LexML ids) · documents          §2
   │
   └─► cited documents (.docx/.pdf) ──► LexML XML ──► segmentation: one chunk set,       §3
                                                     five strategies S1 S2 S3 S2c S4
                                                           │
                                         embeddings: jua-4b-mixed, gemini-embedding-2    §4
                                                           │
                         dense retrieval ──► context selection (token budget, merge)     §5
                                │                       │
              legal-provision test (gold: cited         generation (5 generators,         §7
              documents / articles / provisions)        + closed book, oracle, wrong ctx)
                         §6                                     │
                                       gold answers ──► nuggets (3 LLM families,          §8
                                                         automatic quality gate)
                                                                │
                                              nugget judge ──► V_strict, context support, §9
                                                              utilisation, citations
```

### 1.3 The main decision of each stage

| Stage | Main decision | Why |
|---|---|---|
| Dataset (§2) | Re-key all references to the v2.0 corpus and parse the citation text into nested LexML ids (`art12_par1_inc2`) | The gold for retrieval must go down to inciso / alínea / item, and v1.1 lost the nesting |
| Segmentation (§3) | S1 = article (baseline), S2 = article + every sub-article unit with its ancestor path (main hypothesis); S3 (+ groupings), S2c / S4 (+ caput sentence) optional. **One chunk set**, strategies are filters | Few strategies to keep the answer grid affordable; one embedding run per model; the comparison isolates segmentation (same text, same metadata prefix in every strategy) |
| Segment size (§3.5) | 1,024-token cap for basic units (articles split along their structure); ementa ≤ 128 tokens in the prefix; groupings ≤ 8,192 | Non-article chunks must be comparable to an article (cap ≈ 97th percentile of article length); 8,192 is the real model limit |
| Embeddings (§4) | `jua-4b-mixed` (open, Portuguese legal) as the main model; `gemini-embedding-2` (commercial) as the second. Documents raw, queries with one shared instruction; unquantized serving checked by a parity test | Fair, reproducible comparison of models on the same text; the instruction can change without re-embedding the corpus |
| Context (§5) | Token budget (not top-k), counted with one tokenizer; containment de-duplication with **merge**; skip what does not fit | Raw k is not comparable across strategies; repeated text biased the test against S2–S4 |
| Retrieval test (§6) | Gold at three levels; recall **within the token budget** is the headline; paired bootstrap + permutation tests; later a token-weighted metric (A1) | It measures what the generator receives; ranking metrics explain it |
| Narrowing down (§6.6) | S1 vs S2 at 4k is the main answer comparison; S3 / S2c / S4 at 4k on three generators; budgets and controls only on 30 questions | S2 > S1 at every budget, S3 ≈ S2 up to 8k; the $150 budget |
| Nuggets (§8) | `gpt-6.1-sol` creates the primary set (`create_v4`, one call); two other families (Gemini 3.1 Pro, Qwen3.8-Max) make comparison sets; **no human audit**: a five-layer automatic program with a freeze gate | No annotators available; agreement across model families and tests with known answers replace them |
| Judge (§8.6) | Gemini 3.8 Flash (`assign_v2`), chosen with 3,354 known-answer tests | Different family from the creator; as accurate as 3.1 Pro and better on flipped verdicts; cheaper |
| Answer evaluation (§9) | V_strict (share of vital nuggets fully supported) as the headline; paired tests per generator; context support and utilisation to explain differences; robustness against nugget sets, damage and a second judge | The paper's claims are comparisons; they must not depend on nugget or judge errors |

---

## 2. Data: questions, references and the legal corpus

> **Decisions**
> - Use the 715 questions of BR-TaxQA-R v1.1 and their official answers (`answer_cleaned`) as the gold answers.
> - Fetch every legal document the answers cite and parse it to **LexML XML** (statutory and non-statutory alike).
> - Rebuild the dataset as three flat JSON Lines tables, with references resolved to the corpus at document,
>   article and provision level.
> - Keep the corpus fixes out of the gold answers: nuggets depend only on the answers, never on the corpus.

### 2.1 Questions and gold answers

- 715 questions from the P&R IRPF 2024 (exercício 2024, ano-calendário 2023), in 48 chapters. Gold answers: median
  84 words, p90 316, max 3,316.
- 47 answers were fixed in the v2.0 build where `answer_cleaned` had lost content (found by the nugget pilot;
  `scripts/dataset/answer_overrides.json`).
- Sample sets used throughout (`scripts/nuggets/nuggetizer/data.py`): deciles of answer length (o200k tokens of
  question + answer), seed 13. `preview_10` = 1 per decile; **`stratified_30`** = 3 per decile (pilots of both
  nuggets and generation); **`stratified_70`** = `stratified_30` + 4 more per decile (judge checks, audits).

### 2.2 Dataset v2.0 format (`dataset/`, `scripts/dataset/build_v2_dataset.py`)

| Config | Rows | Content |
|---|---:|---|
| `questions` | 715 | question, full answer, gold answer, raw reference text, cited `document_ids` |
| `references` | 1,916 | one row per (question, cited act): origin `explicit` (1,473) or `embedded` (443, cited inside the answer text), `document_id` + URN, structured `provisions` with nested LexML ids |
| `documents` | 453 | URN, title, statutory flag (209 statutory, 244 non-statutory), paths to `original/` and `lexml/` |

- JSON Lines with no loader script (the HF Hub reads it directly; v1's loader is deprecated).
- **References parsed from the citation text** (`scripts/dataset/citations.py`, `docs/20260913_143905_corpus_and_dataset/20260927_213420_*`). v1.1 kept
  flat lists of paragraphs and incisos, which lose the nesting: "art. 1º, inciso X e parágrafo único" (two siblings)
  and "art. 12, § 1º, inciso II" (one path) looked the same. The parser reads word order, genitive chains ("inciso II
  do § 1º do art. 162"), ranges and lists, and attributes each chain to its act. It also fixed ranges cut short and
  invented articles from v1.1.
- Hand-verified corrections are in `scripts/dataset/reference_overrides.json` (e.g. a non-existent Solução de
  Consulta dropped, a treaty mapped to its promulgating decree).

### 2.3 The corpus (`original/` → `lexml/`)

- Statutory documents (laws, decrees, INs, ADEs…) are parsed by `lexml-parser-projeto-lei` to `ProjetoNorma`
  XML; each annex becomes a separate file (`<stem>.anexoN.xml`).
- Non-statutory documents (pareceres, soluções de consulta, court decisions, RFB service pages) are parsed by
  `lexml_parser_non_statutory` to `DocumentoGenerico` (`Agrupamento` / `Bloco` / `p` / `table`); 12 born-digital
  PDFs are converted to text first. Every URN is declared (`scripts/lexml/nonstat_metadata.tsv`).
- **Annexes are classified by content, not by root element** (the RIR/2018 is a `DocumentoGenerico` annex full of
  articles): A = has articles (12 files), B = orphan dispositivos only (37), C = plain text and tables (130).

### 2.4 Corpus revisions and their effect

All were checked to leave the conclusions unchanged (§12.3):

| Date | Revision | Effect |
|---|---|---|
| 2026-10-08/09 | Full rebuild: missing acts fetched, wrong acts replaced, non-statutory re-parse (`docs/20260913_143905_corpus_and_dataset/20261007_*`, `20261008_*`, `20261009_*`) | No unresolved reference left (`not_in_corpus` 42 → 0) |
| 2026-10-22 | **RIR/1999 excluded** (revoked by the RIR/2018; entered through one embedded reference; near-duplicates crowded the contexts). `scripts/rag/corpus_exclusions.yaml`; ablation run `irpf_with_rir1999` | 4k article recall +0.009 to +0.020 for every strategy |
| 2026-11-15 | **Fix A**: gold matcher (annex rule; skip parser-made fake `Art. N` chunks) | Small; no conclusion changed |
| 2026-11-22 | **Fix B**: parser rule, `.docx` repairs, new audit checks, re-segmentation, re-embedding, reruns, rescoring | 4k recall unchanged; run V_strict \|Δ\| ≤ 0.0034 |

---

## 3. Segmentation strategies and segment sizes

> **Decisions**
> - **S1 (baseline):** one chunk per article (or per top-level orphan dispositivo, `DSP`), plus the non-statutory
>   text (`TXT`) and table (`TAB`) chunks.
> - **S2 (main hypothesis):** S1 + one chunk per sub-article unit (caput, §, inciso, alínea, item), each with its
>   **ancestor path** but no siblings. Paragraph chunks carry the article label, **not** the caput.
> - **S3 (optional):** S2 + grouping chunks (parte, livro, título, capítulo, seção, subseção).
> - **S2c / S4 (optional):** S2 / S3 with the caput's opening sentence after the article label in every
>   paragraph-family chunk. **S5** (full caput) was defined and not built.
> - The same **metadata prefix** `[ Epígrafe | Ementa ]` on every chunk of every strategy.
> - Non-statutory documents are segmented the **same way in all strategies**.
> - One segmentation run; strategies are `Tipo` filters and text variants over one chunk table.

### 3.1 Starting point: related work

- **[F]** Fernandes, Lima, de Martim, Oliveira, Lotufo, Pereira, *Structural Segmentation for Brazilian Legal
  Document Retrieval*: compares four representations (hierarchical chunks; core chunks with full context, with
  metadata, with no context). Context-enriched chunks beat whole documents for dense retrievers; no context is
  always worse; hierarchy titles add nothing clear over title + summary, so [F] recommends *Core Chunks + Metadata*.
  It is an IR study (document scores by max aggregation), not RAG.
- **[L]** Oliveira Lima, *Unlocking Legal Knowledge with Multi-Layered Embedding-Based Retrieval*
  (arXiv:2411.07739): one multi-layer scheme (document, component, grouping, article, caput/§, enumeration) against
  flat article chunks, in a qualitative RAG case study on the Constitution. Enumerations are embedded with their
  ancestor text (its footnote 7). Retrieval drops chunks already covered by a higher-ranked one.
- The segmentation XSL of `lexml-parser-projeto-lei` (`GeraCSVporArtigoPorAgrupador.xsl`) is most likely [L]'s
  implementation. An **amended copy** lives in `scripts/segmentation/`; the original is untouched.

In [F]'s terms, **S1 = Core Chunks + Metadata** and **S2 = Hierarchical without hierarchy titles and groupings**.
S3 = [L]'s four embedded layers (grouping, article, caput/§, enumeration) with [F]'s metadata.

### 3.2 Constraints that shaped the choice

1. The article ("uniform fragments") segmentation is the baseline.
2. The gold references go down to inciso / alínea / item, so the hierarchical strategy must reach that level.
3. The budget must also cover sweeps over context size, generator and embedding model, so the number of strategies
   must stay small. **If only two fit, keep S1 vs S2.**

Left out on purpose: document and document-component chunks (they exceed the embedding limits and are useless as
RAG context; [L] never retrieves them either); "leaves only" (sub-units without articles; a secondary question that
would multiply the grid); context-free chunks ([F] already shows they hurt).

### 3.3 What S1 and S2 differ in

S1 and S2 cover **the same text**: an article chunk holds the whole article. What differs is the **unit the
retriever can match and return**. S2 is not more text but more entry points into the same text:

| | S1 | S2 |
|---|---|---|
| What a vector stands for | a whole article | an article, **or** one caput / § / inciso / alínea / item |
| What reaches the LLM on a hit | always the whole article | the smallest unit that matched |
| Specific question | diluted match, context full of unrelated provisions | precise match, small context |
| Broad question | good match | still covered: article chunks are kept |

**Composition of a sub-article chunk:** own text + own descendants + the opening text of each ancestor (without
their other children) + metadata. Example, Lei 9.250/1995 art. 8, `…cpt_inc2_ali2_ite10`:

```
[ LEI Nº 9.250, DE 26 DE DEZEMBRO DE 1995 | Altera a Legislação do Imposto de Renda das Pessoas Físicas … ]
Art. 8º A base de cálculo do imposto devido no ano-calendário será a diferença entre as somas:
II – das deduções relativas:
b) a pagamentos de despesas com instrução … até o limite anual individual de:
10. R$ 3.561,50 (…), a partir do ano-calendário de 2015
```

### 3.4 The caput question (S2c, S4) — `docs/20260923_193852_segmentation/20261005_184116_*`

In LexML the caput and the paragraphs of an article are **siblings**. Paragraphs often depend on the caput
("§ 2º O disposto na alínea a do inciso II:"). The first chunk set put the caput sentence into every paragraph
chunk. Decisions D-A / D-B (2026-10-05) separated the two factors:

- **D-A:** S2 and S3 paragraph-family chunks carry only the article label + the paragraph subtree (the [L] / [F]
  treatment), so S1 → S2 tests one factor.
- **D-B:** the caput sentence moves to a **text variant** (`variante = caput`, 27,490 rows): S2c = S2 with it,
  S4 = S3 with it. S3 vs S4 (or S2 vs S2c) asks whether a paragraph chunk needs the caput.
- Split article parts keep the caput sentence in their repeated head (they are pieces of an article, not
  paragraph chunks), so S1 is unchanged.

### 3.5 Segment size

| Rule | Value | Reason |
|---|---|---|
| Cap on basic units (`ART`, `DSP`, `TXT`, `TAB`) | **1,024 tokens**, prefix included | A chunk-size choice, not a model limit (models accept 8k–32k). Non-article chunks compete with articles in the same index and budget, so they should be article-sized. 1,024 ≈ the 97th percentile of article length |
| Tokenizer | per-text **max of `cl100k_base` and Qwen3-Embedding-4B** | One segmentation serves all models; Qwen counts 4–6 % more, Gemini ≈ 12 % fewer (checked with `countTokens`) |
| Ementa in the prefix | ≤ **128 tokens**, then " …" | A long ementa would dominate short chunks (inciso p50 ≈ 170 tokens). A deviation from [F], which uses the full summary |
| Articles above the cap | split **along the structure**: caput and §§ packed greedily; an oversize unit is replaced by its children; a single oversize leaf is cut inside. Every part repeats a head (article label + caput sentence + ancestor path) | S1 indexes "article or article part"; a part must still say what the article is about |
| Non-statutory text | cut at the last sentence or paragraph end below the cap; tables by row groups, header repeated | — |
| Sub-article units (S2) | not capped (the few above 1,024 are all below 8,192) | — |
| Groupings (S3) | **≤ 8,192 tokens**; larger ones left out (193, listed in `segmented/groupings_over_limit.csv`) | The real embedding input limit; nothing is truncated silently |

Effect on the corpus: 597 of ≈ 15.8 k articles (3.8 %) and 9 DSP were split into 1,626 parts; 316 non-statutory
units (≈ 11 %) were split; one 1,163-token table row cannot be cut and is flagged. Validation: no cap violation; text
coverage after splitting ≥ 99.8 % per file.

### 3.6 Non-statutory documents and annexes

- Non-statutory documents and category-C annexes have no articles: `Agrupamento`-level `TXT` chunks with the same
  metadata, split above the cap, one `TAB` chunk per table. **Identical in all strategies**, so the comparison stays
  about statutory segmentation.
- Category A annexes are statutory (metadata = parent epígrafe + ementa + annex label). Category B annexes use the
  top-level orphan dispositivo as the basic unit (`DSP` in S1, descendants in S2).

### 3.7 Implementation and the final chunk set

- Statutory: the amended XSL (Saxon), with parity tests against a Python mirror. Non-statutory: Python (`lxml`),
  because the cap needs a tokenizer.
- One CSV schema (`Tipo, Rotulo, Num_Inicio, Num_Final, Texto, urn` + provenance) with nested interval numbering, so
  "chunk X contains chunk Y" is an interval test (used by de-duplication and by the gold matcher).
- `segmented/chunks_all.csv.gz` (fix B, 2026-11-22): 77,135 base rows in 627 files + 27,490 caput-variant rows.

| Strategy | Chunks indexed | Rows |
|---|---|---:|
| S1 | ART, DSP, TXT, TAB | 21,514 |
| S2 | S1 + CPT, PAR, INC, ALI, ITE | 73,173 |
| S3 | S2 + PRT, LIV, TIT, SBT, CAP, SEC, SSC (≤ 8,192) | 77,135 |
| S2c | as S2, caput variant of paragraph-family rows | 73,173 |
| S4 | as S3, caput variant | 77,135 |

S2 has 3.4× as many chunks as S1, most of them short (PAR p50 150, INC p50 168 tokens; ART p50 217). A `CPT` chunk is
made only for articles that have a paragraph (for the others it would repeat the article text).

---

## 4. Embeddings

> **Decisions**
> - Main model **`jua-4b-mixed`** (`ufca-llms/jua-4B-mixed`, a Qwen3-Embedding-4B fine-tune for Portuguese legal
>   text, MIT, pinned revision `57f491c…`), served **unquantized** on a Hugging Face Inference Endpoint (TEI).
> - Second model **`gemini-embedding-2`** (3,072 dimensions) via OpenRouter, pinned to Google AI Studio.
> - The same rules for every model: same input texts, no truncation, documents raw, queries with one instruction,
>   L2-normalised vectors at native dimension, each distinct text embedded once.
> - All five strategies come from **one** embedding run per model.

### 4.1 Candidates and choice

The plan (`docs/20260925_122058_embedding/20260925_122058_*`) listed six models: jua-4B-mixed, Qwen3-Embedding-4B, inf-retriever-v1 (open,
TEI), text-embedding-3-large / -small (OpenAI) and gemini-embedding-2. The experiment was run with **jua** first
(the only endpoint created), and later with **Gemini** as the commercial comparison
(`docs/20260925_122058_embedding/20261108_153258_*`). The others stay in the code (`scripts/embedding/models.yaml`) for later.

- jua's card reports results on BR-TaxQA-R v1 (nDCG@10 0.777); its training data (JUÁ-Juris, Ulysses, a synthetic
  legislative set, SQuAD-pt) does not include BR-TaxQA-R. State this in the paper (arXiv:2605.04005).
- The local GPU (6 GB) cannot hold a 4B model in bf16, and quantization would change the embeddings (a confound in
  a model comparison), so the open model runs on a managed GPU endpoint.

### 4.2 Fairness rules (both models)

1. **Same inputs:** the `Texto` column of `chunks_all.csv.gz`, as it is.
2. **No silent truncation:** every text is ≤ 8,192 tokens for every model, checked before sending; TEI runs with
   `AUTO_TRUNCATE=false`. (Gemini's API truncates silently, so the Qwen3 guard is an upper bound: Gemini counts
   0.83–0.91× Qwen3 on the longest texts.)
3. **Documents without an instruction, queries with one.** jua: `Instruct: {instruction}\nQuery: {text}` with the
   task-specific instruction **`irpf`**: *"Given a question about Brazilian personal income tax (IRPF), retrieve the
   legal provisions that answer it"* (English, as Qwen recommends). Gemini: its fixed prefixes `task: search result
   | query: {text}` and `title: none | text: {text}`. Changing the instruction re-embeds only the 715 queries.
4. **L2-normalised, native dimension** (2,560 jua; 3,072 Gemini), no MRL reduction.
5. **Each distinct text once:** vectors are stored per text hash and mapped back to chunk ids (101,943 distinct
   texts in the final corpus, caput variants included).
6. **Provenance:** model, revision, engine, dtype, prompts, input SHA-256, parity result, timing and cost in each
   manifest.

### 4.3 Checks

- **Parity (jua):** TEI fp16 against a sentence-transformers bf16 CPU reference on 64 corpus texts (the 5 longest
  and 59 spread over the `Tipo`s) and 16 queries. Median cosine 0.99979, minimum 0.99919, top-1 agreement 16/16
  (thresholds ≥ 0.999 / ≥ 0.995 / all). `embed.py corpus` refuses an endpoint whose fingerprint differs from the one
  that passed.
- **Determinism (Gemini):** the sample embedded twice is bit-identical; same top-1 for 16/16 queries.
- **Reproduction:** the released jua store, downloaded from HF, regenerates rankings and every evaluation table
  byte for byte.

### 4.4 The Gemini gate

Before spending on answers, the retrieval difference was checked (`docs/20260925_122058_embedding/20261108_175117_*`):
- Gemini ranks the cited articles clearly better (MRR +0.08–0.09; top-10 article recall +0.05 / +0.08, p < .001).
- Within a 4k budget the gain nearly vanishes (+0.01–0.015 article recall, n.s.). Most of Gemini's rank gains happen
  inside the context (rank ≈ 5 → 2) or deep outside it (≈ 200 → 70), and its top texts are 18–21 % longer, so fewer
  fit.
- Its 4k contexts share only 25–29 % of their texts with jua's. **Gate passed on this overlap argument**: first
  context support (option B), then generation (option A) for Luna and Sabiá-4 on S1 / S2 4k.

---

## 5. Retrieval and context construction

> **Decisions**
> - Dense retrieval (cosine, top 1,000 texts) per question and strategy.
> - Contexts are cut by a **token budget** (1k, 2k, **4k**, 8k, 16k), counted with the Qwen3 tokenizer for every
>   generator, never by top-k.
> - **Containment de-duplication with merge** (`containment_merge`): a chunk inside a higher-ranked one is dropped;
>   a parent ranked after its child **replaces** it.
> - Overflow `skip`: a text that does not fit is passed over and filling continues; texts are never truncated.
> - The retrieval test and the generator contexts use **the same selection code** (checked: 0 mismatches).

### 5.1 Why a token budget

An S1 chunk is a whole article and an S2 chunk may be one inciso; "top-10" gives very different context sizes. A
budget gives every strategy the same amount of text, which is what the generator gets. One tokenizer for all
generators makes "4k context" mean the same text everywhere.

### 5.2 De-duplication: `containment` → `containment_merge` (`docs/20260927_204356_rag_pipeline_and_generation/20261021_210251_*`)

The first rule (from [L]) dropped a child after its parent but kept a **parent ranked after its child**, so the
child's text appeared twice: 9–15 % of an S2–S4 4k context was repeated text, against 0 % in S1. This was a bias
against the hierarchical strategies. With merge, the parent takes the first child's place using only its extra
tokens. S1 → S2 at 4k became +0.111 article recall (was +0.090). Adopted by the user on 2026-10-21 for both the
contexts and the headline test; the old rule stays as a variant.

### 5.3 Rendering (`context_v2`)

Each chunk is a block with a short header (`[Documento n]` + issuing body + citation path, e.g. "Art. 8º, caput,
II, b, 10"), then its text, which already starts with the metadata prefix. The citation path in the header lets
the generator cite provisions in a parsable form. Headers are not counted in the budget. `context_v1`, which
repeats the full document title in every header (+10–17 % over the budgeted tokens; `context_v2` is ≈ 14 % shorter),
was kept as a template ablation on the pilot sample.

### 5.4 Reference context sets

| Set | Content | Role |
|---|---|---|
| **closed book** | no context, its own prompt | what the generator knows from memory |
| **oracle 4k / 16k** | the question's gold articles (as S1 units), in S1 rank order, cut by the budget | best case at equal budget (4k holds 80 % of the gold articles) and the ceiling (16k: 95 %). Empty for the 119 questions without resolved gold, so the oracle runs have 596 questions |
| **wrong context** | the S2 4k context of a donor question from another chapter, with none of the question's gold documents | detects answers from memory instead of the context |

---

## 6. Retrieval evaluation: the legal-provision test

> **Decisions**
> - Gold = the references of each answer resolved to the corpus, at **three levels**: document (596 questions),
>   article (553), provision (inciso / alínea / item).
> - A chunk is a **full** hit when it contains the gold unit, a **partial** hit when it contains only part of it.
> - Headline: **recall within the token budget**; ranking metrics (MRR, nDCG@10, recall@k over distinct units)
>   explain it.
> - Paired comparisons per question: bootstrap 95 % CI (10,000 resamples, fixed seed) and a sign-flip permutation
>   test.
> - Later addition (A1): token-weighted metrics that measure how much of the cited **text** is in the context.

### 6.1 Gold items (`dataset/references.jsonl`)

- Document: the cited `document_id`s. Article: `(document, article_id)`. Provision: `(lexml_file, fragment_id)`
  from `provisions[]` (e.g. `art1_cpt_inc10`).
- Each item is tagged **reachable** (some chunk can match it) or not (e.g. treaty articles absent from the LexML).
  Unreachable items stay in the denominator ("all resolved gold"), and the **oracle** recall gives the ceiling.
- Each item keeps its `origin` (explicit / embedded) for slicing.

### 6.2 Matching rules (`scripts/rag/ragpipe/relevance.py`, shared with the answer citations)

| Rule | Content |
|---|---|
| G1 chunk → document | by file (`documents.jsonl`), not URN |
| G2 chunk → article | any chunk of the article is an article hit (an inciso, a paragraph, an article part); a grouping chunk hits every article it contains |
| G3 main vs annex | gold "document D, article N" matches article N in the main file **or** any annex of D (`either`; `main_first` is a switch). Since fix A, a citation that names an annex matches only that file |
| G5 chunk → provision | **full** hit: the chunk covers the unit or an ancestor (a containing grouping, or all parts of a split article). **Partial** ("any") hit: the chunk covers a descendant |

So a whole S1 article is a full hit for any unit inside it: S1 is not penalised by the rule. Its cost is that fewer
distinct articles fit in the budget.

### 6.3 Views and metrics

| View | What is counted | Cutoffs | Use |
|---|---|---|---|
| **Token budget** (headline) | the selected context (§5) | 1k–16k | "With the same amount of context, which strategy brings more of the cited provisions?" Membership, not position |
| Unit projection | the ranking turned into distinct documents / articles | R@1…100, MRR, nDCG@10 | comparable with IR papers; document and article levels only |
| Raw | chunk ranks | k = 1…1,000 | diagnostic |

Per question, averaged over questions with gold at that level: recall, hit (≥ 1 item), full recall; context
precision (share of context tokens from gold documents / articles).

**Slices:** explicit vs embedded references; statutory vs non-statutory gold; annex gold; P&R chapter; and, from
2026-11-22, the **citation granularity** of the question: whole articles only (187), sub-article units only (130),
mixed (235), no statutory provision (44).

### 6.4 Token-weighted metrics (A1, `docs/20261122_134404_methodology_additions_a1_a3/20261122_192653_*`)

Binary hits are generous to coarse chunks: a whole article is a "hit" for its one cited inciso, and a grouping chunk
for everything inside it. A1 counts tokens per LexML unit (`segmented/unit_tokens.csv.gz`, 81,179 units) and splits
each context into gold, off-gold and scaffold tokens:

| Metric | Definition |
|---|---|
| `token_recall` | Σ (coverage × size) / Σ size over the gold items; coverage = visible own tokens of the item's subtree / its own tokens |
| `item_coverage` | mean coverage over gold items |
| `token_precision` | gold tokens / context tokens |
| `noise_share` | off-gold content tokens / context tokens |
| `scaffold_share` | prefixes, grouping names, path text outside the gold, repeats |

Path text printed before a gold unit counts as gold (the caput sentence before inciso I *is* the cited caput). No API
calls. Evaluation id `v3_either_containment_merge_skip` holds both the binary and the token metrics.

### 6.5 Results that narrowed the strategy grid (jua, 4k unless stated)

| Finding | Numbers | Consequence |
|---|---|---|
| **S2 > S1 at every budget** | article recall 0.398 → 0.503 at 4k (+0.10 to +0.14 at 1k–16k, p < 0.001); provision recall +0.04 to +0.06 | S1 vs S2 is the main answer comparison; the gap does not depend on the budget, so 4k (cheap, matched by the oracle 4k) is enough |
| **S3 ≈ S2 up to 8k** | article +0.020, provision +0.034 only at 16k | S3 can differ only at large budgets; tested on answers at 4k as a secondary strategy |
| **Caput variants retrieve slightly worse** | S2c − S2 and S4 − S3: −0.02 to −0.03 article recall (significant); longer paragraph chunks fit less | Kept for answers: the caput is meant to help the reader, which only answer scores can judge |
| Ranking (unit view) | MRR S1 0.524, S2 0.555 (jua); Gemini 0.614 / 0.638 | — |
| Granularity | S2 − S1 provision full hit: +0.170 on sub-article questions, −0.033 on whole-article ones (graded: +0.171 / −0.016) | S2's lead is **asymmetric**: large where the citation is fine-grained, near zero elsewhere |
| Token weighting | provision level: token recall +0.060 (as large as the binary gain); article level: binary +0.106, token +0.008 | Report retrieval at the **provision level with token recall**; quote article binary recall only next to its token counterpart |
| What a 4k context holds | 7–9 % gold text at the provision level, 62–68 % off-gold, 25–30 % scaffold | — |

---

## 7. Answer generation

> **Decisions**
> - Five generators from two vendors, run through one shared LLM client with a raw-response cache and cost
>   ledger.
> - One answer prompt (`answer_v1`, pt-BR): answer only from the numbered provisions, as **claims with verbatim
>   quotes**, with a fixed reference date, and abstain when nothing is supported.
> - Closed-book runs get a separate prompt and **no tools or web search**, enforced at the API level.
> - A 30-question pilot of the whole grid, then a **trimmed full grid** sized to the budget.

### 7.1 Generators (`scripts/rag/llms.yaml`)

| Name | Route | Settings |
|---|---|---|
| Sabiá-4 (`sabia-4-2026-01-06`) | Maritaca, direct | temperature 0, max 4,000 tokens, strict JSON schema |
| Sabiazinho-4 | Maritaca, direct | same |
| GPT-5.6 Terra | OpenRouter, pinned to `openai/flex`, no fallbacks | reasoning effort `none` (no temperature on reasoning models), max 4,000 |
| GPT-5.6 Luna | same | same |
| GPT-6.2 Sol (added 2026-11-22) | OpenRouter **Batch API** | reasoning `minimal` (it cannot be disabled; reasoning tokens in 0.2–0.4 % of RAG answers), Terra's four conditions only |

GPT-5.6's knowledge cutoff (2026-02-16) is after the P&R date; Maritaca publishes none. Reproducibility comes from
pinned model ids, prompt hashes and the **raw-response cache**, not from decoding settings.

### 7.2 Prompt and reply (`docs/20260927_204356_rag_pipeline_and_generation/20261023_110952_*`)

- `answer_v1`: answer only from the provisions; **reference date exercício 2024 / ano-calendário 2023** (adopted from
  the FiscalQA Pro comparison, `docs/20260929_111356_related_work/20260929_111356_*`, to avoid wrong-year answers); claims that, read in order,
  form the answer; each claim with ≥ 1 `{documento, trecho}` (a ≈ 30-word verbatim quote); provisions cited in the
  usual Brazilian form; no value, date, rate, law or year absent from the provisions; a negative answer may rest on
  an exhaustive list or an unmet condition (rule 6, added after both Sabiá models abstained on "can a father-in-law
  be a dependent?" with the exhaustive list in context); abstain when nothing is supported.
- Strict schema `{afirmacoes: [{texto, fundamentos: [{documento, trecho}]}], abstencao}`. **The scored answer is the
  claim texts joined by newlines**; an abstention becomes a fixed sentence and scores 0.
- `answer_closed_v1`: the same without documents, "based on your knowledge of the tax legislation".
- **Grounding checks** (no LLM): quote found verbatim in the cited block (`ok` / `not_found` / `too_short` /
  `bad_document`); values (R$, %, dates) not in the context or question; the cited chunk ids.

### 7.3 Closed book as parametric knowledge (`docs/20261122_134404_methodology_additions_a1_a3/20261122_134404_*` §1)

The client refuses any request with tools, plugins or web search options (and OpenRouter `:online` models), pins
the upstream provider, and rejects any reply with tool calls, URL citations, search sources, server tool use, or a
billed cost above the token cost. All 18,618 generation calls of the main grid ended normally; none was rejected.
Limit to state: the P&R 2024 is public and probably in the training data, so closed-book scores may include
memorisation of the gold answers.

### 7.4 Grid

| Step | Content | Cost |
|---|---|---:|
| **Pilot** (`stratified_30`) | 14 context sets × 4 generators: S1–S4 at 4k; S1 / S2 at 2k and 8k; closed book; oracle 4k and 16k; wrong context; `context_v1` ablation | $5.59 |
| **Trimmed full grid** (715 questions) | Luna, Sabiá-4, Sabiazinho-4: S1, S2, S3, S2c, S4 at 4k + closed book + oracle 4k. Terra: S1, S2, closed book, oracle 4k. 25 runs | $41.95 |
| Gemini embedding | Luna and Sabiá-4 on S1 / S2 4k | part of $26.91 |
| GPT-6.2 Sol (A3) | closed book, S1, S2, oracle 4k | $18.41 with scoring |

Pilot checks that shaped the grid: the wrong-context control works (V_strict 0, 87–100 % abstention); Luna abstains
most (10–23 %), a generator trait that lowers every strategy alike; answer length grows with the budget (reported
with every score); the pilot's hints of S3 / S2c gains did not survive the full set. Pre-registered before scoring:
**H1** S2 > S1; **H2–H3** S3, S2c, S4 > S2; gains on temporal facts and on conditions.

---

## 8. Nuggetization of the gold answers

> **Decisions**
> - Each gold answer → **atomic, self-contained nuggets**, each labelled **vital** or **okay**, with a category, its
>   legal basis and the values it states.
> - Creator **`gpt-6.1-sol`**, prompt **`create_v4`**, **one call** (nuggets and importance together), medium
>   reasoning effort.
> - **No human audit** (no annotators available; postponed, not dropped). In its place: mechanical checks, three model
>   families, two independent LLM auditors with repair, round trip, gold self-score and known-answer tests, under an
>   automatic **freeze gate**.
> - Judge **Gemini 3.8 Flash** (`assign_v2`), a different family from the creator, chosen by known-answer tests.
> - Frozen set: `nuggets/gold/v0-auto/`, 3,175 nuggets (2,262 vital) for 715 questions.

### 8.1 Schema and rules (plan v2, `docs/20260926_112714_nuggetization_and_answer_scoring/20261011_224049_*`)

- Fields: text, importance (vital / okay), category (`resposta_direta` verdict, `regra`, `condicao`, `valor_prazo`,
  `definicao`, `procedimento_pgd`…), `legal_basis`, `source_span` in the gold answer, and `values` (R$, %, dates,
  periods) **filled by the validator**, not the LLM. Flags: `procedimento_pgd` (filing-program instructions),
  `temporal`, `short_answer`.
- Rules: R1–R7 self-contained; atomic, but a condition stays with its rule; exact values and terms; always a verdict
  nugget; nothing outside the answer; citations in `legal_basis`. Added:
  - **R8 temporal anchor:** every amount, rate, limit or deadline names its period (default: the question's period);
  - **R9 no updating:** never "correct" a value to later law (the creator knows the 2025 tables);
  - **R10 worked examples:** numbers in a worked example give no nugget unless the example states a rule.
- Preview (10 questions, 3 prompt versions, $2.63) fixed the granularity rule ("follow the answer's structure") and a
  pointer rule (a sentence that only points to another question gives no nugget) → `create_v4`; and the judge's
  **implicit-period** rule (a missing "exercício 2024" does not lower a label; another period is `contradicts`) →
  `assign_v2`.

### 8.2 Phase 1 pilot (`stratified_30`, $8.29, `docs/20260926_112714_nuggetization_and_answer_scoring/20261012_192640_*`)

- **One call vs two:** a separate importance call changed 14 % of the labels and agreed less with the other two
  families' consensus (88 % vs 99 %), at more cost → one call.
- **Same-model noise vs cross-family agreement:** two more GPT runs matched 99 % / 94 % `same`; Gemini and Qwen
  matched the same facts (no conflict) but split them differently (75–81 % `same`). Cross-family disagreement is
  style, not sampling noise, which justifies three families instead of GPT replicates.
- No prompt iteration was needed.

### 8.3 Phases 2–4 on 715 questions (OpenRouter, $65.34, `docs/20260926_112714_nuggetization_and_answer_scoring/20261021_155704_*`)

| Set | Nuggets | Per question | Vital |
|---|---:|---|---:|
| `gpt-6.1-sol` (primary) | 3,185 → 3,175 frozen | 4.5 (1–115) | 72 % |
| `gemini-3.1-pro` | 2,888 | 4.0 | 77 % |
| `qwen3.8-max` | 3,001 | 4.2 | 72 % |

### 8.4 Robustness without people (five layers)

| Layer | What it does | Result on the primary set |
|---|---|---|
| 1. Mechanical validator (no LLM) | schema, unique ids, numbers and years found in the answer, spans found, every enumerated item covered, verdict polarity, back-reference words, values normalised (pt-BR) | hard errors repaired by the creator; 3 enumerated items in 3 questions left (listed; two are headings or restated) |
| 2. Cross-family agreement | align the three sets (Gemini Flash aligner); stability 3/3, 2/3, 1/3; omission candidates = facts both other sets have | 95 % of nuggets 3/3 (vital 97 %); importance identical in all three for 81 % |
| 3. Two auditors + repair | Gemini 3.1 Pro and Qwen3.8-Max check C1–C6 against the gold answer; items flagged by both go back to the creator; ≤ 2 rounds | flagged by both: **1.3 % before repair** (CI 0.7–2.1 %), 0.03 % (1 nugget) after |
| 3b. Planted errors | one damaged nugget per question (`stratified_70`) | auditors catch 96 % (Pro) and 93 % (Qwen) |
| 4. Round trip | Flash rewrites an answer from the nuggets alone; Qwen lists what is missing | 69 findings in 49 questions, fed to the auditors |
| 5. Gold self-score | the judge scores the gold answer against its own nuggets | Flash 99.9 % `support`; 3.1 Pro 100 % on `stratified_70` |

### 8.5 Freeze gate (`docs/20260926_112714_nuggetization_and_answer_scoring/20261013_103834_*`)

| Gate | Threshold | Result |
|---|---|---|
| Hard validation errors | 0 | 3 residual items, listed (not met strictly) |
| Gold self-score | ≥ 98 % | 99.9 % (Flash), 100 % (Pro, subset) |
| Flagged by both auditors after repair (any check) | ≤ 2 % | 0.03 % |
| Judge sensitivity on value / year / verdict corruptions | ≥ 0.90 | 97 % / 99 % / 96 % |
| Each auditor catches planted errors | ≥ 80 % | 96 % / 93 % |

Stability and set agreement are reported, not gated. Nuggets keep their audit flags and stability in the release.

### 8.6 Known-answer tests and the choice of judge

3,354 test answers with labels known by construction, built from the gold answers:

| Type | Built by | Flash detection | 3.1 Pro (`stratified_70`) |
|---|---|---:|---:|
| G gold | the gold answer | specificity 100 % | 100 % |
| V value ± step | one value changed | 97 % | 100 % |
| VP corpus value | an R$ amount replaced by a real corpus amount (often another year's) | 100 % | 100 % |
| Y year | the year of a value changed | 99 % | 100 % |
| N verdict flip | "Sim" ↔ "Não" | **96 %** | **67 %** |
| D span deleted | one nugget's span removed (only if not restated elsewhere) | 97 % | 94 % |
| C condition removed | "desde que", "exceto"… clause removed | 89 % | 88 % |
| W wrong question | another question's answer (no near-duplicates) | 99 % | 99 % |
| E empty | fixed "no information" sentence | 100 % | 100 % |
| **Balanced accuracy** | | **99.0 %** | **99.0 %** |

Flash stays the judge: same balanced accuracy (Pro needed > 0.05 more), it catches flipped verdicts, it is a
different family from the GPT creator, and it is cheaper. The N detection is 88.9 % if verdict nuggets that restate
the body are counted as targets; both figures belong in the paper.

**Limit:** synthetic corruptions are cleaner than real generator errors; the human calibration remains future work.

---

## 9. Answer quality evaluation

> **Decisions**
> - One judge call per (question, answer) with all the question's nuggets; labels `support` / `partial_support` /
>   `not_support` / `contradicts` with a short justification. Abstentions and errors are not sent: every nugget
>   gets `not_support`.
> - Headline **V_strict**: share of vital nuggets fully supported, averaged over questions.
> - Comparisons are **paired by question** within a generator, embedding and budget.
> - Explain differences with **context support** (the same judge applied to the context) and **utilisation**.
> - Show the comparisons survive other nugget sets, damaged nugget sets and a second judge.

### 9.1 Scores (per question; s(support) = 1, s(partial) = 0.5, others 0)

| Score | Definition |
|---|---|
| **V_strict** (headline, as TREC RAG 2024) | support-only credit over vital nuggets |
| V | vital nuggets, partial = 0.5 |
| A_strict, A | the same over all nuggets |
| W | (Σ vital s + 0.5 Σ okay s) / (#vital + 0.5 #okay) |
| contradiction rate | share of answers with ≥ 1 `contradicts` |
| abstention, length | reported per run (nugget recall rewards longer answers) |

### 9.2 Statistics

- Paired difference over questions (714 for the full set; 595 with the oracle): **percentile bootstrap 95 % CI**
  (10,000 resamples) and a **sign-flip permutation** p-value.
- **Chapter-cluster bootstrap** (48 P&R chapters), since questions within a chapter are not independent.
- Each strategy against closed book and oracle; slices by citation granularity, chapter, temporal facts, PGD facts.

### 9.3 Explaining differences: context support, utilisation, the ceiling

- **Context support** (`assign_ctx_v1`): the judge labels the nuggets against the context instead of an answer
  (S1, S2, oracle 4k; Gemini S1 / S2). It splits an answer gain into "the context held more" and "the generator used
  it better".
- **Utilisation** = P(answer supports | context supports); **leakage** = P(answer supports | context does not).
- **Oracle audit** (`stratified_70`, 57 questions, 212 vital nuggets, $3.86; phase 5 note §10): (a) the context judge
  passes known-answer tests (98.5 % balanced accuracy, including needle tests); (b) a second context judge (3.1 Pro)
  agrees (49.5 % fully stated); (c) the 16k oracle removes the 4k cut; (d) a TF-IDF + dense search of the whole corpus
  for each unsupported nugget; (e) the cause of each of the 60 unsupported nuggets classified by Gemini 3.1 Pro and
  reviewed by reading (17 of 60 changed).

### 9.4 Deterministic checks and citations (no LLM)

- **Value checks:** value hit, value conflict, temporal substitution (the conflicting value is another period's
  value of the same provision in the corpus).
- **In-text legal citations (A2, `docs/20261122_134404_methodology_additions_a1_a3/20261122_194659_*`):** the provisions each answer cites ("art. 8º, II, b, da
  Lei nº 9.250") are found by act detection (regex for numbered acts, aliases such as RIR/2018 or CTN, anaphors),
  resolved to the corpus, attributed to chains with `citations.py`, and scored against **the same gold items and
  denominators** as the retrieval test, so a closed-book answer's citation recall compares directly with a context's
  recall. Validity: act outside the corpus, article or unit that does not exist, revoked act, act dated after the
  P&R. Manual check: 98.3 % of 120 sampled citations extracted correctly.

### 9.5 Robustness of the conclusions (the comparisons, not the nuggets)

| Check | How |
|---|---|
| Nugget subsets | without PGD facts; only facts all three families agree on (3/3); without audit-flagged facts |
| Other nugget sets | the Gemini 3.1 Pro and Qwen3.8-Max sets for S1 / S2 4k, Terra and Sabiá-4; Kendall τ between rankings |
| Perturbation | 1,000 replicates per setting: random deletion 5–20 %, vital ↔ okay flips 10–30 %, targeted deletion of conditions; share of replicates keeping sign and significance |
| Second judge | Gemini 3.1 Pro on `stratified_70`, 4 runs; agreement and κ |
| Retrieval ↔ answer link | Spearman of per-question retrieval metrics (binary and token-weighted) with V_strict, in levels and in S2 − S1 gains |

---

## 10. Results the method produced (summary)

All at 4k, 715 questions, primary nugget set, judge Flash, corpus after fix B. Details: the experiments view of the
explorer (`docs/explorer/`, `#/x`) and `docs/20261024_145130_results_reports_and_paper/20261122_231441_*`.

1. **S2 is the best segmentation.** Retrieval: +0.10 article recall, +0.06 provision token recall over S1. Answers:
   S2 − S1 = +0.02 to +0.03 V_strict for Luna, Sabiá-4 and Terra (significant for Luna and Sabiá-4, and for Terra on
   the two other nugget sets); Sabiazinho-4 ≈ 0; Sol +0.013 (p 0.10). Robust to chapter clustering, nugget damage
   (15–20 %: sign never flips for Luna, Sabiá-4, Terra) and a second judge (94.7 % agreement, κ 0.90).
2. **S3, S2c and S4 add nothing over S2** (|Δ V_strict| ≤ 0.014, none significant). H2–H3 and the temporal /
   condition hypotheses are not supported.
3. **Mechanism:** S2's retrieval lead is on sub-article citations; most of the answer gain occurs where context
   support is unchanged, so S2 also helps generators use what they get.
4. **gemini-embedding-2** ranks better (MRR +0.08–0.09) and its contexts state more of the answers' facts (context
   support +0.04–0.05); answers gain +0.025–0.029 in 3 of 4 comparisons. Under Gemini, S2 > S1 holds for Luna, not
   Sabiá-4.
5. **The ceiling:** the cited provisions themselves fully state only ≈ half of the vital nuggets; ≈ 1 in 6 is stated
   in no legal text of the corpus (the Receita's application, program instructions, administrative positions).
   Generators state 48–65 % of what their context supports.
6. **Retrieval's value falls as the generator's own knowledge rises:** closed book → S2 = +0.096 (Sabiazinho-4),
   +0.078 (Sabiá-4), +0.041 (Luna), −0.009 (Terra), −0.023 (Sol). Retrieval cuts contradictions (27–38 % → 8–12 % of
   answers for the older models). From memory, Sol cites 24 % of the gold articles; the S2 context holds 50 %.
7. **Metrics:** binary recall predicts answer quality as well as the token-weighted metrics (ρ ≤ 0.29), except for
   Sol, whose gains follow token recall best.

---

## 11. Budget and costs

Costs are tracked for the paper: every LLM run had a `--budget` cap and a ledger (`embeddings/costs.csv`,
`nuggets/*/costs.csv`, `runs/costs.csv`, `nuggets/scoring/costs.csv`). The whole OpenRouter budget was $150
(later extended); Maritaca is billed separately in BRL.

| Item | Cost (billed, USD) |
|---|---:|
| jua-4b-mixed embeddings (HF endpoint, all runs) | 3.31 |
| Nuggetization: preview 2.63 + pilot 8.29 + phases 2–4 65.34 + checks | 76.57 |
| RAG generation pilot | 5.59 |
| Trimmed full generation (25 runs) | 41.95 |
| Scoring (phase 5: primary, context support, cross-sets, second judge) | 55.96 |
| Oracle audit | 3.86 |
| gemini-embedding-2 (embedding 5.08; context support, generation, scoring) | 26.91 |
| Fix A / fix B reruns | 0.08 / 0.98 |
| GPT-6.2 Sol (generation 12.73, scoring 5.68) | 18.41 |

Scoring, not generation, was the largest item. Flex endpoints (GPT, Gemini) and batch APIs bill ≈ half the list
price.

---

## 12. Threats to validity and limitations

### 12.1 Gold and nuggets
- No human audit of the nuggets and no human calibration of the judge: model-based estimates only (1.3 % flagged by
  two auditors before repair). The comparisons were shown robust to nugget damage, other nugget sets and a second
  judge, but absolute scores carry the judge's and creator's blind spots.
- The official answers go beyond the cited law, which caps every RAG system.
- Known-answer corruptions are cleaner than real errors.

### 12.2 Generators
- Possible memorisation of the public P&R 2024 in the closed-book (and RAG) answers.
- Sol runs at reasoning `minimal` against Terra's `none`; generation and tier are not separated (no `gpt-6.2-terra`).
- Luna's abstention rate and answer length differ by generator; both are reported.

### 12.3 Corpus and segmentation
- Deviations from [F] / [L]: ementa truncated to 128 tokens; no CPT chunk for caput-only articles; articles split at
  1,024 tokens; 193 large groupings left out; no document-level chunks.
- Three corpus revisions (RIR/1999 exclusion, fix A, fix B) moved means by a few thousandths at most and no
  comparison lost significance.

### 12.4 Scope
- Full answer sets exist only at 4k. S3's possible advantage at large budgets (+0.06 whole-article recall at 16k) was
  not tested on answers beyond the 30-question pilot.
- One open and one commercial embedding; one judge family on the full grid.

---

## 13. Open items (from the experiments catalog)

- Answer budget sweep (2k / 8k / 16k) on the full set, at least for Sol and Terra.
- `gpt-6.1-terra` closed book + S2, to separate model generation from tier.
- Bind unattributed in-text citation chains ("conforme o art. 63") to the claim's source.
- Human calibration of the judge (the 72 Flash–Pro disagreements) and a tax-law review of the 60 unsupported oracle
  nuggets.
- Context support with the 16k oracle on all 596 questions; the other two nugget sets and the perturbation test for
  the Gemini comparison.

---

## 14. Reproducibility and release

- Code: `scripts/` (segmentation, embedding, `rag/rag.py`, `nuggets/nuggets.py`, shared `llm_client/`). Every run
  writes a manifest with input SHA-256s, code commit, prompt hashes and settings, and refuses to overwrite a run made
  with another configuration.
- Raw API responses are cached (`runs/answers/cache/`, `nuggets/*/cache/`), so reruns are free and exact.
- Retrieval and evaluation rerun in ≈ 30 s, contexts in ≈ 70 s, all analyses without API calls.
- Hugging Face (private, `eduseiti`): repo A (dataset + corpus, `5886f9a`) and repo B (embeddings, runs, caches,
  nuggets, scoring, `4ea3a09` + Sol `74fc95f`); `release/hf_release.json`; `docs/20261024_180016_hugging_face_release/20261024_180016_*`.
- Dashboards: `docs/dashboard/` (results, question trace) and `docs/explorer/` (corpus, questions, experiments),
  also as the private Space `eduseiti/BR-TaxQA-R-explorer`.

---

## 15. Source notes

| Topic | Notes in `docs/` |
|---|---|
| Corpus and dataset | `20260913_143905_*` (coverage audit), `20260927_180401_*` (format, reference fixes), `20260927_213420_*` (provisions from citation text), `20261007_180833_*`, `20261008_010441_*`, `20261009_121822_*` (rebuild), `20261022_203625_*` (RIR/1999), `20261115_172140_*`, `20261115_181838_*` (fix A), `20261122_181611_*` (fix B) |
| Segmentation | `20260923_193852_*` (strategies), `20260924_123747_*` (implementation), `20260924_175304_*`, `20260924_184339_*` (first run), `20261005_184116_*` (caput, S2c/S4, [L] comparison), `20261013_105850_*` (token cap) |
| Embeddings | `20260925_122058_*` (plan), `20260926_092524_*` (parity), `20261108_153258_*`, `20261108_175117_*` (Gemini) |
| Retrieval test and contexts | `20260927_204356_*` (RAG plan), `20260927_222210_*` (first IR test), `20261013_111626_*` (metrics, views), `20261021_210251_*` (contexts, merge), `20261122_130934_*` (granularity), `20261122_192653_*` (A1) |
| Nuggetization | `20260926_112714_*` (plan v1, literature), `20261011_224049_*` (plan v2), `20261012_114025_*`, `20261012_154616_*`, `20261012_160349_*` (preview), `20261012_192640_*` (pilot), `20261013_103834_*` (decisions, gate), `20261021_155704_*` (phases 2–4) |
| Generation | `20261021_194457_*` (readiness, grounding), `20261023_110952_*` (pilot), `20261023_120734_*` (budget, trimmed grid, hypotheses), `20261023_151928_*` (full generation), `20261122_205115_*` (Sol) |
| Answer evaluation | `20261023_210727_*` (phase 5 scoring, oracle audit), `20261108_224913_*` (overview), `20261122_134404_*`, `20261122_194659_*` (in-text citations), `20261122_164407_*` (A1–A3 plan), `20261122_231441_*` (report with Sol) |
| Summary of all experiments | `scripts/report/experiments_catalog.yaml`, `20261129_230236_*` (explorer experiments view) |
