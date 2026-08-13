# Design and evidence record

## Scope

The lab evaluates retrieval against a bounded collection of official Kubernetes troubleshooting documentation. It does not generate answers and does not claim to represent production traffic.

The corpus boundary is explicit: six upstream Markdown files, each pinned to a commit in `data/sources.json`. The builder extracts non-empty H2/H3 sections and writes the source URL, commit, repository, and license into every document record.

## Labeling protocol

Each query was written after reviewing the pinned documentation. An answerable query names one or more section IDs containing the requested evidence. An unanswerable query has no relevant IDs because its requested evidence does not occur in this bounded corpus.

Before a run, the evaluator verifies that every labeled section exists. Question IDs are unique and labels remain visible in JSONL so a reviewer can challenge individual judgments.

## Systems and metrics

| System | Purpose |
|---|---|
| Keyword overlap | Transparent lower bound |
| TF-IDF cosine | Lightweight normalized lexical baseline |
| BM25 | Length-normalized probabilistic lexical baseline |
| Reciprocal-rank fusion | Tests whether TF-IDF and BM25 rankings complement one another |

The benchmark reports Precision@5, Recall@5, MRR, nDCG@5, and p50/p95 retrieval latency. Unanswerable items receive retrieval credit only when the method returns no positive-scoring document.

## Reproducibility controls

- Inputs and labels are checked in.
- Upstream URLs use immutable commit hashes.
- The build and benchmark require no paid service or model API.
- Aggregate output is derived from per-question CSV rows.
- CI compares RRF Recall@5 and MRR with a checked-in baseline.
- Fault injection only removes factual source sections at run time; it never adds invented records.

## Observed engineering decisions

### Parser line anchors

The first factual-corpus build returned zero sections. Inspection showed that the Markdown heading expression used `^` and `$` without multiline matching. Adding `re.MULTILINE` corrected extraction while leaving upstream files unchanged.

### Template headings created duplicate IDs

Hugo template directives inside headings normalized to the same text as their visible headings. The builder now ignores directive headings, and a uniqueness check confirms that all 41 emitted document IDs are distinct.

### Empty relevance sets require a separate rule

Standard recall and nDCG formulas treat an empty relevance set as a special case. Crediting those questions regardless of retrieved output would falsely reward a failure to abstain. The evaluator therefore awards credit only when no document has a positive retrieval score.

### Fusion was not the strongest configuration

On the current factual labels, TF-IDF has the highest MRR (0.669), BM25 has the highest Recall@5 (0.833), and fusion sits between them. The additional ranker does not dominate either component, so the result is reported as a trade-off.

## Known limitations

The 36 labels are author-reviewed rather than independently adjudicated. The corpus is deliberately narrow. Runtime measurements cover local retrieval only. Any future semantic or generated-answer evaluation must introduce its own versioned model, prompt, judging protocol, and cost controls rather than being combined with these results.
