"""IIIF Presentation 2/3 structure → canonical outline nodes.

This module is pure: it only inspects a parsed manifest and never touches the
network. Canvas references are resolved against the manifest's own ordered
canvas list; missing pages and broken references are reported but never turn
into fabricated chapters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from .model import OutlineDocument, OutlineNode


class OutlineParseError(ValueError):
    """The supplied manifest is structurally unusable."""


def _label(value: Any) -> str:
    """Extract text from the IIIF v2/v3 label/value forms."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        parts = [_label(item) for item in value]
        return " ".join(part for part in parts if part).strip()
    if isinstance(value, dict):
        if "@value" in value:
            return _label(value["@value"])
        for language in ("none", "de", "en", "zh", "zh-Hans", "zh-Hant", "und"):
            if language in value:
                text = _label(value[language])
                if text:
                    return text
        for item in value.values():
            text = _label(item)
            if text:
                return text
    return ""


def _ref(value: Any) -> str:
    """Return the identifier from a bare string or a JSON-LD reference."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("@id", "id"):
            if value.get(key):
                return str(value[key]).strip()
    return ""


def _norm(value: str) -> str:
    return value.strip().rstrip("/")


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _canvas_list(manifest: dict) -> List[dict]:
    for sequence in _as_list(manifest.get("sequences")):
        if isinstance(sequence, dict) and sequence.get("canvases"):
            return [c for c in _as_list(sequence.get("canvases")) if isinstance(c, dict)]
    return [c for c in _as_list(manifest.get("items")) if isinstance(c, dict)]


def _summarize(retained: int, issues: List[str]) -> Dict[str, int]:
    filtered = sum(issue.startswith("整书容器") for issue in issues)
    markers = (
        "不存在的子范围", "不存在的页或子范围", "不存在的 Canvas",
        "循环引用", "重复引用", "标识重复",
    )
    bad_refs = sum(any(marker in issue for marker in markers) for issue in issues)
    return {"retained": retained, "filtered": filtered, "bad_refs": bad_refs, "issues": len(issues)}


def build_page_outline(
    canvas_ids: List[str],
    canvas_labels: List[str],
    title: str = "",
    issues: Optional[List[str]] = None,
) -> OutlineDocument:
    """Per-page bookmark fallback used when no semantic structure exists."""
    nodes = []
    for index, label in enumerate(canvas_labels, 1):
        nodes.append(
            OutlineNode(
                id=f"canvas:{index}",
                title=label.strip() or f"第 {index} 页",
                start_canvas=index,
                source="page",
            )
        )
    return OutlineDocument(
        title=title,
        canvas_ids=list(canvas_ids),
        canvas_labels=list(canvas_labels),
        nodes=nodes,
        issues=list(issues or []),
        source="page",
        summary={"retained": len(nodes), "filtered": 0, "bad_refs": 0, "issues": len(issues or [])},
    )


@dataclass
class _Built:
    node: OutlineNode
    coverage: Set[int] = field(default_factory=set)
    direct: Set[int] = field(default_factory=set)
    viewing_hint: str = ""


def outline_from_manifest(manifest: dict, title: str = "") -> OutlineDocument:
    """Build the canonical outline (or page fallback) from a parsed manifest."""
    if not isinstance(manifest, dict):
        raise OutlineParseError("manifest 不是 JSON 对象")

    canvases = _canvas_list(manifest)
    canvas_ids: List[str] = []
    canvas_labels: List[str] = []
    issues: List[str] = []
    for index, canvas in enumerate(canvases, 1):
        canvas_id = _ref(canvas) or f"urn:canvas:{index}"
        if not _ref(canvas):
            issues.append(f"第 {index} 个 Canvas 没有标识，使用临时标识")
        canvas_ids.append(canvas_id)
        canvas_labels.append(_label(canvas.get("label")) or str(index))
    canvas_map: Dict[str, int] = {}
    for index, canvas_id in enumerate(canvas_ids, 1):
        if _norm(canvas_id) in canvas_map:
            issues.append(f"Canvas 标识重复: {canvas_id}")
        else:
            canvas_map[_norm(canvas_id)] = index

    manifest_title = title or _label(manifest.get("label"))
    raw_structures = [s for s in _as_list(manifest.get("structures")) if isinstance(s, dict)]
    if not raw_structures:
        fallback = build_page_outline(canvas_ids, canvas_labels, manifest_title, issues)
        fallback.summary = _summarize(len(fallback.nodes), issues)
        return fallback

    ranges: Dict[str, dict] = {}
    range_ids: List[str] = []
    hints: Dict[str, str] = {}
    for number, structure in enumerate(raw_structures, 1):
        rid = _ref(structure) or f"urn:range:{number}"
        if rid in ranges:
            issues.append(f"Range 标识重复，忽略后一个: {rid}")
            continue
        ranges[rid] = structure
        range_ids.append(rid)
        hints[rid] = " ".join(_as_list(structure.get("viewingHint")) or []).lower()
    range_norm = {_norm(rid): rid for rid in range_ids}

    direct_refs: Dict[str, List[str]] = {}
    child_refs: Dict[str, List[str]] = {}
    referenced: Set[str] = set()
    for rid in range_ids:
        structure = ranges[rid]
        direct: List[str] = []
        children: List[str] = []
        for ref in _as_list(structure.get("canvases")):
            text = _ref(ref)
            if text:
                direct.append(text)
        for ref in _as_list(structure.get("ranges")):
            text = _ref(ref)
            if not text:
                continue
            target = range_norm.get(_norm(text))
            if target is None:
                issues.append(f"范围「{rid}」引用不存在的子范围: {text}")
            else:
                children.append(target)
                referenced.add(target)
        for item in _as_list(structure.get("items")):
            text = _ref(item)
            if not text:
                continue
            if _norm(text) in canvas_map:
                direct.append(text)
            elif _norm(text) in range_norm:
                target = range_norm[_norm(text)]
                children.append(target)
                referenced.add(target)
            else:
                issues.append(f"范围「{rid}」引用不存在的页或子范围: {text}")
        direct_refs[rid] = direct
        child_refs[rid] = children

    roots = [rid for rid in range_ids if rid not in referenced]
    if not roots:
        issues.append("所有 Range 都存在父引用，无法确定目录入口；未强行猜测")
        fallback = build_page_outline(canvas_ids, canvas_labels, manifest_title, issues)
        fallback.summary = _summarize(len(fallback.nodes), issues)
        return fallback

    built: Dict[str, _Built] = {}
    visiting: Set[str] = set()
    seen: Set[str] = set()

    def visit(rid: str) -> Optional[_Built]:
        if rid in visiting:
            issues.append(f"Range 存在循环引用，已断开: {rid}")
            return None
        if rid in seen:
            issues.append(f"Range 被重复引用，只保留首次出现: {rid}")
            return None
        visiting.add(rid)
        seen.add(rid)

        direct: Set[int] = set()
        for text in direct_refs.get(rid, []):
            index = canvas_map.get(_norm(text))
            if index is None:
                issues.append(f"范围「{rid}」引用不存在的 Canvas: {text}")
            else:
                direct.add(index)
        children: List[OutlineNode] = []
        coverage = set(direct)
        for child_id in child_refs.get(rid, []):
            child = visit(child_id)
            if child is None:
                continue
            children.append(child.node)
            coverage.update(child.coverage)
        node = OutlineNode(
            id=rid,
            title=_label(ranges[rid].get("label")),
            start_canvas=min(coverage) if coverage else None,
            children=children,
            source="iiif",
        )
        result = _Built(node, coverage, direct, hints.get(rid, ""))
        built[rid] = result
        visiting.discard(rid)
        return result

    root_built = [result for rid in roots if (result := visit(rid)) is not None]
    all_pages = set(range(1, len(canvas_ids) + 1))

    def filtered(item: _Built) -> List[_Built]:
        children: List[_Built] = []
        for child in item.node.children:
            child_built = built.get(child.id)
            if child_built is not None:
                children.extend(filtered(child_built))
        item.node.children = [child.node for child in children]
        if not item.node.title.strip():
            issues.append(f"忽略无标题目录节点: {item.node.id}")
            return []
        if not item.node.children and not item.direct:
            issues.append(f"忽略没有页范围的空壳目录节点: {item.node.id}")
            return []
        if item.coverage == all_pages and item.node.children:
            generic = {
                "table of contents", "contents", "inhaltsverzeichnis", "inhalt",
                "目录", "目錄", "目次",
            }
            no_direct = not item.direct
            same_as_book = bool(manifest_title.strip()) and (
                item.node.title.strip().casefold() == manifest_title.strip().casefold()
            )
            single_envelope = no_direct and len(item.node.children) == 1
            if "top" in item.viewing_hint or same_as_book or single_envelope or (
                no_direct and item.node.title.strip().casefold() in generic
            ):
                issues.append(f"整书容器不作为目录项，展开子项: {item.node.title or item.node.id}")
                return children
        return [item]

    filtered_roots: List[OutlineNode] = []
    for root in root_built:
        filtered_roots.extend(item.node for item in filtered(root))

    if not filtered_roots:
        fallback = build_page_outline(canvas_ids, canvas_labels, manifest_title, issues)
        fallback.summary = _summarize(len(fallback.nodes), issues)
        return fallback
    return OutlineDocument(
        title=manifest_title,
        canvas_ids=canvas_ids,
        canvas_labels=canvas_labels,
        nodes=filtered_roots,
        issues=issues,
        source="iiif",
        summary=_summarize(len(filtered_roots), issues),
    )
