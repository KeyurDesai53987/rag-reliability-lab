# RAG Reliability Lab

An offline retrieval benchmark and CI regression gate built only from traceable public evidence. The corpus contains **41 sections from six official Kubernetes troubleshooting pages**, pinned to exact `kubernetes/website` commits. Its **36 manually labeled questions** point to those source sections; four are intentional out-of-scope checks used to measure abstention.

No invented incidents, organizations, users, tickets, or operational metrics are used. Each corpus row carries its source URL, commit, repository, and CC BY 4.0 license metadata.

## Why this exists

A fluent RAG answer can conceal a retrieval failure. This project isolates that layer and answers three practical questions:

- Does the retriever return the documented evidence?
- How early does relevant evidence appear?
- Will CI detect a damaged or incomplete index before release?

## Measured results

Results below come from `python src/benchmark.py` on the checked-in corpus, not from estimated or hand-entered values.

| Method | Precision@5 | Recall@5 | MRR | nDCG@5 | p95 latency |
|---|---:|---:|---:|---:|---:|
| Keyword | 0.083 | 0.319 | 0.189 | 0.207 | **0.048 ms** |
| TF-IDF | 0.200 | 0.792 | **0.669** | **0.692** | 0.721 ms |
| BM25 | **0.206** | **0.833** | 0.620 | 0.674 | 0.088 ms |
| RRF | **0.206** | 0.819 | 0.657 | 0.689 | 0.817 ms |

![Retrieval quality](assets/retrieval_quality.svg)

TF-IDF produced the strongest first-relevant-document ranking. BM25 recovered the largest share of all labeled evidence while running roughly ten times faster at p95 in this local run. Reciprocal-rank fusion improved BM25's MRR but did not exceed TF-IDF's MRR or BM25's recall, so it is retained as a measured negative trade-off rather than described as a win.

![Retrieval latency](assets/retrieval_latency.svg)

![BM25 recall by question type](assets/bm25_recall_by_question_type.svg)

These timings describe 41 local documents on one machine. They compare implementations; they are not production-capacity claims.

## Evidence chain

1. `data/sources.json` records the six upstream files and exact commits.
2. `data/raw/` preserves the corresponding official Markdown.
3. `src/build_corpus.py` deterministically extracts H2/H3 sections and attaches provenance.
4. `data/questions.jsonl` records each manually reviewed relevance judgment.
5. `results/question_results.csv` exposes every question-method result behind the summary.

For an answerable question, `relevant_doc_ids` must name an extracted source section. For an unanswerable question, the empty relevance set means only that the answer is absent from this six-page corpus; it is not a universal factual claim.

## Regression gate

The accepted RRF metrics are checked into `data/baseline.json`. CI fails if Recall@5 or MRR falls by more than two percentage points:

```bash
python src/benchmark.py --gate
```

The gate is tested by excluding a real source prefix through the benchmark's `--drop-doc-prefix` option. This is a fault-injection operation against factual inputs, clearly separated from the benchmark data; it never creates replacement records.

## Reproduce

```bash
python src/build_corpus.py
python -m unittest discover -s tests -v
python src/benchmark.py --gate
python src/create_charts.py
```

The benchmark and charts use only the Python standard library.

## Repository map

```text
├── assets/                  # Charts generated from measured results
├── data/
│   ├── raw/                 # Pinned upstream Kubernetes Markdown
│   ├── sources.json         # Source URLs and commit hashes
│   ├── corpus.jsonl         # Extracted sections with provenance
│   ├── questions.jsonl      # Manual relevance judgments
│   └── baseline.json        # Accepted metrics for CI
├── docs/design.md           # Method, boundaries, and observed decisions
├── results/                 # Per-question and aggregate measurements
├── src/                     # Corpus builder, benchmark, and chart code
└── tests/test_benchmark.py
```

## Boundaries

- Thirty-six questions are enough to exercise the harness, not to establish broad RAG performance.
- Labels were manually reviewed but not independently adjudicated.
- Lexical retrieval cannot resolve every semantic paraphrase.
- Latency excludes network, embedding, generation, and production indexing costs.
- This evaluates evidence retrieval, not generated-answer correctness.

## Attribution

The documentation excerpts originate from the Kubernetes website repository and retain pinned source links in every corpus record. Kubernetes website content is distributed under CC BY 4.0; source code in this repository is under the included MIT license.
