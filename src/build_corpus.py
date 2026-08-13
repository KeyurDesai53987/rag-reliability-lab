import json
import hashlib
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CORPUS = ROOT / "data" / "corpus.jsonl"
HEADING = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.MULTILINE)


def slug(text):
    text = re.sub(r"\{.*?\}|`|\{\{%.*?%\}\}", "", text).strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "section"


documents = []
sources = {item["file"]: item for item in json.loads((ROOT / "data" / "sources.json").read_text())}
for path in sorted(RAW.glob("*.md")):
    raw_bytes = path.read_bytes()
    expected_hash = sources[path.name]["sha256"]
    actual_hash = hashlib.sha256(raw_bytes).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError(f"Source hash mismatch for {path.name}: {actual_hash}")
    source = raw_bytes.decode()
    matches = list(HEADING.finditer(source))
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(source)
        heading = re.sub(r"\{.*?\}", "", match.group(2)).strip()
        body = source[start:end].strip()
        if "{{%" in match.group(2) or len(body) < 80:
            continue
        doc_id = f"{path.stem}--{slug(heading)}"
        documents.append({
            "id": doc_id,
            "title": heading,
            "text": f"{heading}\n{body}",
            "source_url": sources[path.name]["source_url"],
            "source_commit": sources[path.name]["commit"],
            "source_repository": "kubernetes/website",
            "license": "CC-BY-4.0",
        })

with CORPUS.open("w") as handle:
    for document in documents:
        handle.write(json.dumps(document) + "\n")
print(f"Built {len(documents)} factual sections from {len(list(RAW.glob('*.md')))} official pages")
