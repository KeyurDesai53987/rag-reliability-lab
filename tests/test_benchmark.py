import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from benchmark import CorpusIndex, dcg, load_jsonl, regression_gate, tokenize


class BenchmarkTests(unittest.TestCase):
    def test_tokenize_normalizes_case_and_punctuation(self):
        self.assertEqual(tokenize("Alert PX-101!"), ["alert", "px", "101"])

    def test_jsonl_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            path.write_text('{"id": 1}\n{"id": 2}\n')
            self.assertEqual(len(load_jsonl(path)), 2)

    def test_bm25_ranks_matching_document_first(self):
        corpus = load_jsonl(Path(__file__).resolve().parents[1] / "data" / "corpus.jsonl")
        index = CorpusIndex(corpus)
        ranked, _ = index.rank("accessing logs from Init Containers", "bm25")
        self.assertEqual(ranked[0][0], "debug-init-containers--accessing-logs-from-init-containers")

    def test_dcg_rewards_earlier_relevance(self):
        self.assertGreater(dcg([1, 0, 0]), dcg([0, 0, 1]))

    def test_regression_gate(self):
        baseline = {"recall_at_5": 0.90, "mrr": 0.80}
        current = {"recall_at_5": 0.70, "mrr": 0.79}
        self.assertEqual(regression_gate(current, baseline), ["recall_at_5"])


if __name__ == "__main__":
    unittest.main()
