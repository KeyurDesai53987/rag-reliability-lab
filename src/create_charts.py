import csv
import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)
COLORS = ["#8E6BBE", "#5B2A86", "#FF7F32", "#28666E"]


def svg_bar(path, title, subtitle, labels, values, value_format, y_label):
    width, height = 1100, 580
    left, top, chart_w, chart_h = 110, 110, 900, 360
    maximum = max(values) * 1.18
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{left}" y="45" font-family="Arial" font-size="28" font-weight="700" fill="#252525">{title}</text>',
        f'<text x="{left}" y="75" font-family="Arial" font-size="16" fill="#666">{subtitle}</text>',
    ]
    for tick in range(6):
        value = maximum * tick / 5
        y = top + chart_h - chart_h * tick / 5
        parts.append(f'<line x1="{left}" y1="{y}" x2="{left+chart_w}" y2="{y}" stroke="#ddd"/>')
        parts.append(f'<text x="{left-12}" y="{y+5}" text-anchor="end" font-family="Arial" font-size="13" fill="#555">{value_format(value)}</text>')
    bar_w = chart_w / len(values) * 0.55
    gap = chart_w / len(values)
    for index, (label, value) in enumerate(zip(labels, values)):
        x = left + gap * index + (gap - bar_w) / 2
        bar_h = chart_h * value / maximum
        y = top + chart_h - bar_h
        color = COLORS[index % len(COLORS)]
        parts.append(f'<rect x="{x}" y="{y}" width="{bar_w}" height="{bar_h}" fill="{color}"/>')
        parts.append(f'<text x="{x+bar_w/2}" y="{y-10}" text-anchor="middle" font-family="Arial" font-size="15" font-weight="700">{value_format(value)}</text>')
        parts.append(f'<text x="{x+bar_w/2}" y="{top+chart_h+30}" text-anchor="middle" font-family="Arial" font-size="15">{label}</text>')
    parts.append(f'<text transform="translate(25 {top+chart_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial" font-size="15">{y_label}</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts))


summary = json.loads((RESULTS / "summary.json").read_text())
methods = list(summary)
svg_bar(
    ASSETS / "retrieval_quality.svg",
    "Retrieval quality by method",
    "36 manually labeled questions grounded in pinned Kubernetes documentation",
    methods,
    [summary[method]["mrr"] for method in methods],
    lambda value: f"{value:.2f}",
    "Mean Reciprocal Rank",
)
svg_bar(
    ASSETS / "retrieval_latency.svg",
    "Quality improvements have different latency costs",
    "Local p95 retrieval latency on the benchmark corpus",
    methods,
    [summary[method]["latency_p95_ms"] for method in methods],
    lambda value: f"{value:.3f}",
    "p95 latency (ms)",
)

with (RESULTS / "question_results.csv").open() as handle:
    rows = list(csv.DictReader(handle))
by_type = defaultdict(list)
for row in rows:
    if row["method"] == "bm25":
        by_type[row["question_type"]].append(float(row["recall_at_5"]))
labels = sorted(by_type)
svg_bar(
    ASSETS / "bm25_recall_by_question_type.svg",
    "BM25 recall varies by question type",
    "Recall@5 exposes where aggregate scores hide retrieval weaknesses",
    labels,
    [sum(by_type[label]) / len(by_type[label]) for label in labels],
    lambda value: f"{value:.2f}",
    "Recall@5",
)
print("Created 3 SVG charts")
