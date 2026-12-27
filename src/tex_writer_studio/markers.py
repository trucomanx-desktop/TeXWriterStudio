"""Persistence and deterministic text anchoring for PDF bookmarks."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path


def marker_path(main_file):
    return Path(main_file).with_suffix(".marker.cfg")


def normalize_text(text):
    return re.sub(r"\s+", " ", text or "").strip()


def make_pdf_anchor(page, x, y, separators):
    """Return deterministic nearby text bounded by configured punctuation."""
    lines = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = normalize_text("".join(span.get("text", "") for span in spans))
            if text:
                rect = line.get("bbox", (0, 0, 0, 0))
                lines.append((rect, text))
    if not lines:
        return ""
    rect, text = min(lines, key=lambda item: abs((item[0][1] + item[0][3]) / 2 - y))
    # Map the click approximately to a character, then retain the segment
    # bounded by configured punctuation. PDF line wraps themselves are ignored.
    fraction = max(0.0, min(1.0, (x - rect[0]) / max(1.0, rect[2] - rect[0])))
    target = round(fraction * len(text))
    boundaries = set()
    for separator in separators:
        separator = str(separator)
        token = "." if separator in (".\\n", ".\n") else separator
        if token:
            boundaries.update(match.end() for match in re.finditer(re.escape(token), text))
    cuts = [0] + sorted(boundaries) + [len(text)]
    segments = [text[cuts[i]:cuts[i + 1]].strip() for i in range(len(cuts) - 1)]
    offsets = []
    offset = 0
    for segment in segments:
        offsets.append((offset, offset + len(segment)))
        offset += len(segment) + 1
    chosen = next((segment for segment, (start, end) in zip(segments, offsets) if start <= target <= end), text)
    return normalize_text(chosen)


class MarkerStore:
    def __init__(self):
        self.path = None
        self.items = []

    def load(self, main_file):
        self.path = marker_path(main_file) if main_file else None
        self.items = []
        if self.path and self.path.is_file():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self.items = data if isinstance(data, list) else []
            except (OSError, ValueError):
                self.items = []
        return self.items

    def save(self):
        if self.path:
            self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=2), encoding="utf-8")

    def add(self, **values):
        item = {"id": uuid.uuid4().hex, "title": "", "comment": "", "kind": "pdf", "found": True, **values}
        self.items.append(item)
        self.save()
        return item

