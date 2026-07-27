#!/usr/bin/env python3
"""Deterministic knowledge-base retrieval — keyword overlap, no embeddings API.

Every KB doc in data/kb/ is a "# Title" followed by "- " bullet points; each
bullet is treated as one retrievable chunk (they're written as self-contained
policy statements). Scoring is plain word-overlap between the query and the
chunk — good enough for a handful of short docs, and it keeps this step free
and fully deterministic, matching the project's model/deterministic split.

Usage:
    python tools/kb_retrieval.py "customer wants a refund for a duplicate charge"
"""
import json
import re
import sys
from pathlib import Path

from config import ROOT

KB_DIR = ROOT / "data" / "kb"
STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "is", "are",
    "be", "this", "that", "with", "as", "by", "it", "if", "not", "do", "does",
    "was", "were", "their", "they", "you", "your",
}


def _tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 2]


def load_chunks():
    chunks = []
    for path in sorted(KB_DIR.glob("*.md")):
        title = path.name
        for line in path.read_text().splitlines():
            line = line.strip()
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("- "):
                chunks.append({"doc": path.name, "title": title, "text": line[2:].strip()})
    return chunks


def retrieve(query_text, top_k=3):
    query_terms = set(_tokenize(query_text))
    if not query_terms:
        return []
    scored = []
    for chunk in load_chunks():
        chunk_terms = _tokenize(chunk["text"])
        overlap = sum(1 for t in chunk_terms if t in query_terms)
        if overlap > 0:
            scored.append({**chunk, "score": overlap})
    scored.sort(key=lambda c: c["score"], reverse=True)
    return scored[:top_k]


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/kb_retrieval.py <query text>", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(retrieve(sys.argv[1]), indent=2))


if __name__ == "__main__":
    main()
