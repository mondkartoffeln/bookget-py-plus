"""Internal outline model shared by IIIF, manual TSV and PDF generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Tuple


@dataclass
class OutlineNode:
    """One semantic bookmark.

    ``start_canvas`` is a 1-based Canvas ordinal in the book's manifest order,
    never a PDF page number.  The PDF builder maps it to a page only after the
    final page layout (and any front matter) is known.
    """

    id: str
    title: str
    start_canvas: Optional[int] = None
    children: List["OutlineNode"] = field(default_factory=list)
    source: str = "iiif"

    def iter_preorder(self, level: int = 0) -> Iterator[Tuple[int, "OutlineNode"]]:
        yield level, self
        for child in self.children:
            yield from child.iter_preorder(level + 1)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "start_canvas": self.start_canvas,
            "source": self.source,
            "children": [child.to_dict() for child in self.children],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OutlineNode":
        return cls(
            id=str(data["id"]),
            title=str(data["title"]),
            start_canvas=data.get("start_canvas"),
            children=[cls.from_dict(child) for child in data.get("children", [])],
            source=str(data.get("source", "iiif")),
        )


@dataclass
class OutlineDocument:
    """Outline plus the canvas mapping needed to resolve and export it."""

    title: str
    canvas_ids: List[str] = field(default_factory=list)
    canvas_labels: List[str] = field(default_factory=list)
    nodes: List[OutlineNode] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)
    source: str = "iiif"
    summary: Dict[str, int] = field(default_factory=dict)

    @property
    def canvas_count(self) -> int:
        return len(self.canvas_labels)

    @property
    def semantic(self) -> bool:
        return self.source != "page" and bool(self.nodes)

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "title": self.title,
            "source": self.source,
            "canvas_ids": list(self.canvas_ids),
            "canvas_labels": list(self.canvas_labels),
            "nodes": [node.to_dict() for node in self.nodes],
            "issues": list(self.issues),
            "summary": dict(self.summary),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OutlineDocument":
        return cls(
            title=str(data.get("title", "")),
            canvas_ids=[str(x) for x in data.get("canvas_ids", [])],
            canvas_labels=[str(x) for x in data.get("canvas_labels", [])],
            nodes=[OutlineNode.from_dict(node) for node in data.get("nodes", [])],
            issues=[str(x) for x in data.get("issues", [])],
            source=str(data.get("source", "iiif")),
            summary={str(k): int(v) for k, v in data.get("summary", {}).items()},
        )


def flatten_outline(nodes: List[OutlineNode]) -> List[Tuple[int, OutlineNode]]:
    """Flatten in document order; level 0 is the first bookmark level."""
    out: List[Tuple[int, OutlineNode]] = []
    for node in nodes:
        out.extend(node.iter_preorder(0))
    return out
