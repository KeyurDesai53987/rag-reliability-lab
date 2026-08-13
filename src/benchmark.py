import argparse
import csv
import json
import math
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return TOKEN_RE.findall(text.lower())


def load_jsonl(path):
    with path.open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


class CorpusIndex:
    def __init__(self, documents):
        self.documents = documents
        self.doc_ids = [doc["id"] for doc in documents]
        self.tokens = [tokenize(doc["text"]) for doc in documents]
        self.term_counts = [Counter(tokens) for tokens in self.tokens]
        self.lengths = [len(tokens) for tokens in self.tokens]
        self.avg_length = statistics.mean(self.lengths)
        self.document_frequency = Counter()
        for counts in self.term_counts:
            self.document_frequency.update(counts.keys())
        self.size = len(documents)

    def idf(self, term):
        return math.log((self.size + 1) / (self.document_frequency[term] + 1)) + 1

    def keyword(self, query):
        terms = set(tokenize(query))
        return [sum(counts[t] for t in terms) for counts in self.term_counts]

    def tfidf(self, query):
        q_counts = Counter(tokenize(query))
        q_vector = {term: count * self.idf(term) for term, count in q_counts.items()}
        q_norm = math.sqrt(sum(value * value for value in q_vector.values()))
        scores = []
        for counts in self.term_counts:
            dot = 0.0
            norm = 0.0
            for term, count in counts.items():
                value = count * self.idf(term)
                norm += value * value
                dot += value * q_vector.get(term, 0.0)
            scores.append(dot / (math.sqrt(norm) * q_norm) if norm and q_norm else 0.0)
        return scores

    def bm25(self, query, k1=1.5, b=0.75):
        scores = []
        query_terms = tokenize(query)
        for counts, length in zip(self.term_counts, self.lengths):
            score = 0.0
            for term in query_terms:
                frequency = counts[term]
                if not frequency:
                    continue
                raw_idf = math.log(1 + (self.size - self.document_frequency[term] + 0.5)
                                   / (self.document_frequency[term] + 0.5))
                denominator = frequency + k1 * (1 - b + b * length / self.avg_length)
                score += raw_idf * frequency * (k1 + 1) / denominator
            scores.append(score)
        return scores

    def rank(self, query, method, top_k=10):
        started = time.perf_counter_ns()
        if method == "keyword":
            scores = self.keyword(query)
        elif method == "tfidf":
            scores = self.tfidf(query)
        elif method == "bm25":
            scores = self.bm25(query)
        elif method == "rrf":
            scores = self.rrf(query)
        else:
            raise ValueError(f"Unknown method: {method}")
        ranked = sorted(zip(self.doc_ids, scores), key=lambda item: (-item[1], item[0]))[:top_k]
        latency_ms = (time.perf_counter_ns() - started) / 1_000_000
        return ranked, latency_ms

    def rrf(self, query, rank_constant=60):
        component_scores = [self.tfidf(query), self.bm25(query)]
        fused = defaultdict(float)
        for scores in component_scores:
            ranking = sorted(range(self.size), key=lambda i: (-scores[i], self.doc_ids[i]))
            for rank, index in enumerate(ranking, start=1):
                fused[index] += 1 / (rank_constant + rank)
        return [fused[index] for index in range(self.size)]


def dcg(relevance):
    return sum(value / math.log2(rank + 2) for rank, value in enumerate(relevance))


def evaluate(index, questions, method, top_k=5):
    rows = []
    latencies = []
    for question in questions:
        ranked, latency = index.rank(question["query"], method, top_k)
        latencies.append(latency)
        retrieved = [doc_id for doc_id, _ in ranked]
        abstained = not ranked or ranked[0][1] <= 0
        relevant = set(question["relevant_doc_ids"])
        hits = [1 if doc_id in relevant else 0 for doc_id in retrieved]
        first_rank = next((rank for rank, hit in enumerate(hits, start=1) if hit), None)
        ideal = [1] * min(len(relevant), top_k) + [0] * max(0, top_k - len(relevant))
        if relevant:
            precision = sum(hits) / top_k
            recall = sum(hits) / len(relevant)
            reciprocal_rank = 1 / first_rank if first_rank else 0.0
            ndcg_score = dcg(hits) / dcg(ideal)
        else:
            precision = recall = reciprocal_rank = ndcg_score = float(abstained)
        rows.append({
            "question_id": question["id"],
            "question_type": question["type"],
            "answerable": question["answerable"],
            "precision_at_5": precision,
            "recall_at_5": recall,
            "reciprocal_rank": reciprocal_rank,
            "ndcg_at_5": ndcg_score,
            "abstained": abstained,
            "top_doc": retrieved[0],
            "relevant_docs": "|".join(sorted(relevant)),
            "latency_ms": latency,
        })
    return rows, latencies


def percentile(values, percentile_value):
    ordered = sorted(values)
    index = min(len(ordered) - 1, math.ceil(percentile_value * len(ordered)) - 1)
    return ordered[index]


def summarize(rows, latencies):
    return {
        "questions": len(rows),
        "precision_at_5": statistics.mean(row["precision_at_5"] for row in rows),
        "recall_at_5": statistics.mean(row["recall_at_5"] for row in rows),
        "mrr": statistics.mean(row["reciprocal_rank"] for row in rows),
        "ndcg_at_5": statistics.mean(row["ndcg_at_5"] for row in rows),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
    }


def regression_gate(current, baseline, recall_tolerance=0.02, mrr_tolerance=0.02):
    failures = []
    if current["recall_at_5"] < baseline["recall_at_5"] - recall_tolerance:
        failures.append("recall_at_5")
    if current["mrr"] < baseline["mrr"] - mrr_tolerance:
        failures.append("mrr")
    return failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--drop-doc-prefix", default="")
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args()

    documents = load_jsonl(DATA / "corpus.jsonl")
    if args.drop_doc_prefix:
        documents = [doc for doc in documents if not doc["id"].startswith(args.drop_doc_prefix)]
    questions = load_jsonl(DATA / "questions.jsonl")
    index = CorpusIndex(documents)
    RESULTS.mkdir(exist_ok=True)
    all_summaries = {}
    all_rows = []
    for method in ("keyword", "tfidf", "bm25", "rrf"):
        rows, latencies = evaluate(index, questions, method)
        for row in rows:
            row["method"] = method
        all_rows.extend(rows)
        all_summaries[method] = summarize(rows, latencies)

    with (RESULTS / "summary.json").open("w") as handle:
        json.dump(all_summaries, handle, indent=2)
    with (RESULTS / "question_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(all_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)

    if args.gate:
        baseline = json.loads((DATA / "baseline.json").read_text())
        failures = regression_gate(all_summaries["rrf"], baseline["rrf"])
        if failures:
            raise SystemExit(f"Regression gate failed: {', '.join(failures)}")
    print(json.dumps(all_summaries, indent=2))


if __name__ == "__main__":
    main()
