"""Round-trip editable outline TSV.

Columns are deliberately only four: ``id``, ``parent``, ``title`` and
``start_canvas``.  A start is a Canvas ordinal (``canvas:12``) or an unambiguous
Canvas label from the manifest; it is never a PDF page number.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from typing import Dict, List

from .model import OutlineDocument, OutlineNode


class OutlineTsvError(ValueError):
    """The editable TSV does not describe a valid outline."""


def _flat(value: str) -> str:
    return " ".join(str(value).replace("\t", " ").splitlines()).strip()


def _anchor(index: int, labels: List[str]) -> str:
    label = labels[index - 1].strip() if 0 < index <= len(labels) else ""
    if label and labels.count(label) == 1 and "\t" not in label and "\n" not in label:
        return label
    return f"canvas:{index}"


def export_outline_tsv(document: OutlineDocument) -> str:
    """Serialize a document in pre-order: id, parent, title, start_canvas."""
    nodes = document.nodes
    lines = ["id\tparent\ttitle\tstart_canvas"]
    if not nodes and document.canvas_labels:
        from .iiif import build_page_outline

        nodes = build_page_outline(
            document.canvas_ids, document.canvas_labels, document.title, document.issues
        ).nodes

    def walk(items: List[OutlineNode], parent: str) -> None:
        for node in items:
            if node.start_canvas is None:
                raise OutlineTsvError(f"目录节点没有起始页: {node.title}")
            anchor = _anchor(node.start_canvas, document.canvas_labels)
            lines.append("\t".join([_flat(node.id), _flat(parent), _flat(node.title), anchor]))
            walk(node.children, node.id)

    walk(nodes, "")
    return "\n".join(lines) + "\n"


def _label_positions(labels: List[str]) -> Dict[str, List[int]]:
    positions: Dict[str, List[int]] = defaultdict(list)
    for index, label in enumerate(labels, 1):
        positions[label.strip()].append(index)
    return positions


def parse_outline_tsv(text: str, canvas_labels: List[str]) -> List[OutlineNode]:
    """Strictly parse the four-column TSV into a validated node tree.

    Errors name the 1-based line number and the invalid field.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    reader = csv.reader(io.StringIO(text), delimiter="\t")
    try:
        header = next(reader)
    except StopIteration:
        raise OutlineTsvError("目录文件为空")
    expected = {"id", "parent", "title", "start_canvas"}
    if len(header) != 4 or set(header) != expected:
        raise OutlineTsvError(
            "表头必须正好是四列：id、parent、title、start_canvas（当前为："
            + "、".join(header) + "）"
        )
    column = {name: i for i, name in enumerate(header)}
    positions = _label_positions(canvas_labels)

    raw_rows: List[dict] = []
    ids: Dict[str, int] = {}
    for line_no, fields in enumerate(reader, 2):
        if not fields or (len(fields) == 1 and not fields[0].strip()):
            continue
        if len(fields) != len(header):
            raise OutlineTsvError(f"第 {line_no} 行：需要 {len(header)} 列，实际 {len(fields)} 列")
        row = {name: fields[index].strip() for name, index in column.items()}
        if not row["id"]:
            raise OutlineTsvError(f"第 {line_no} 行：id 不能为空")
        if row["id"] in ids:
            raise OutlineTsvError(
                f"第 {line_no} 行：id 与第 {ids[row['id']]} 行重复：{row['id']}"
            )
        if not row["title"]:
            raise OutlineTsvError(f"第 {line_no} 行：title 不能为空")
        token = row["start_canvas"]
        if not token:
            raise OutlineTsvError(f"第 {line_no} 行：start_canvas 不能为空")
        if token.startswith("canvas:"):
            try:
                start = int(token.split(":", 1)[1])
            except ValueError:
                start = 0
            if not (1 <= start <= len(canvas_labels)):
                raise OutlineTsvError(
                    f"第 {line_no} 行：canvas 序号超出范围（共 {len(canvas_labels)} 页）"
                )
        else:
            candidates = positions.get(token, [])
            if not candidates:
                raise OutlineTsvError(f"第 {line_no} 行：找不到 Canvas 标签「{token}」")
            if len(candidates) > 1:
                raise OutlineTsvError(
                    f"第 {line_no} 行：Canvas 标签「{token}」重复，请改用 canvas:序号"
                )
            start = candidates[0]
        row["_line"] = line_no
        row["_node"] = OutlineNode(
            id=row["id"], title=row["title"], start_canvas=start, source="tsv"
        )
        ids[row["id"]] = line_no
        raw_rows.append(row)

    if not raw_rows:
        raise OutlineTsvError("目录文件没有数据行")

    for row in raw_rows:
        parent = row["parent"]
        if parent and parent not in ids:
            raise OutlineTsvError(f"第 {row['_line']} 行：父节点不存在：{parent}")
        if parent == row["id"]:
            raise OutlineTsvError(f"第 {row['_line']} 行：节点不能做自己的父节点")

    # Parent pointers must be a DAG.  Report the first cycle with its line.
    for row in raw_rows:
        seen = set()
        current = row
        while current["parent"]:
            if current["id"] in seen:
                raise OutlineTsvError(f"第 {row['_line']} 行：父子关系存在循环")
            seen.add(current["id"])
            current = next(item for item in raw_rows if item["id"] == current["parent"])
    roots: List[OutlineNode] = []
    for row in raw_rows:
        parent = row["parent"]
        if parent:
            next(item["_node"] for item in raw_rows if item["id"] == parent).children.append(
                row["_node"]
            )
        else:
            roots.append(row["_node"])
    return roots
