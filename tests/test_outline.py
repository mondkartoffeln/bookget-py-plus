"""Offline tests for the canonical outline, IIIF structures and TSV round-trip."""

import csv
import json
from pathlib import Path

import pytest

from bookget.outline import (
    OutlineTsvError,
    build_page_outline,
    export_outline_tsv,
    flatten_outline,
    outline_from_manifest,
    parse_outline_tsv,
)

FIXTURES = Path(__file__).parent / "fixtures"
MANIFEST = FIXTURES / "erara_copernicus_manifest.json"
GOLD_OUTLINE = FIXTURES / "erara_copernicus_gold_outline.tsv"
GOLD_CHAPTERS = FIXTURES / "erara_copernicus_gold_chapters.tsv"
OUTLINE_131 = FIXTURES / "erara_copernicus_outline_131.tsv"


def _copernicus_document():
    return outline_from_manifest(json.loads(MANIFEST.read_text(encoding="utf-8")))


def test_gold_auto_outline_matches_13_original_anchors():
    document = _copernicus_document()
    rows = list(csv.DictReader(GOLD_OUTLINE.open(encoding="utf-8"), delimiter="\t"))
    assert document.canvas_count == 408
    assert document.semantic is True and document.source == "iiif"
    assert len(document.nodes) == 13 == len(rows)
    for expected, actual in zip(rows, document.nodes):
        assert actual.title == expected["大纲标题"]
        assert actual.start_canvas == int(expected["PDF页码"])
        assert actual.children == []
    assert [node.start_canvas for node in document.nodes] == [
        1, 5, 6, 7, 8, 13, 17, 70, 141, 211, 282, 379, 407
    ]
    assert len(document.issues) == 1 and "整书容器" in document.issues[0]
    assert document.summary == {"retained": 13, "filtered": 1, "bad_refs": 0, "issues": 1}


def test_auto_outline_tsv_roundtrip_preserves_titles_ids_and_pages():
    document = _copernicus_document()
    exported = export_outline_tsv(document)
    assert exported.splitlines()[0] == "id\tparent\ttitle\tstart_canvas"
    parsed = parse_outline_tsv(exported, document.canvas_labels)
    assert [(n.id, n.title, n.start_canvas) for _, n in flatten_outline(parsed)] == [
        (n.id, n.title, n.start_canvas) for _, n in flatten_outline(document.nodes)
    ]
    assert "canvas:" in export_outline_tsv(build_page_outline(["x", "x"], ["x", "y"]))


def test_131_chapter_tsv_produces_six_volume_groups_and_known_pdf_targets():
    document = _copernicus_document()
    text = OUTLINE_131.read_text(encoding="utf-8")
    roots = parse_outline_tsv(text, document.canvas_labels)
    assert len(roots) == 13
    volumes = [node for node in roots if node.title.startswith("Liber ")]
    assert [len(node.children) for node in volumes] == [14, 14, 26, 32, 36, 9]
    assert sum(len(node.children) for node in volumes) == 131
    entries = {node.title: node for _, node in flatten_outline(roots)}
    assert entries["卷一 第十章｜7v"].start_canvas == 30
    assert entries["卷五 第十四章｜154r"].start_canvas == 323
    # The old chapter map and manifest agree on every target ordinal.
    chapter_rows = list(csv.DictReader(GOLD_CHAPTERS.open(encoding="utf-8-sig"), delimiter="\t"))
    assert len(chapter_rows) == 131
    by_id = {c["@id"]: i for i, c in enumerate(
        json.loads(MANIFEST.read_text(encoding="utf-8"))["sequences"][0]["canvases"], 1
    )}
    assert all(str(by_id[row["canvas_id"]]) == row["PDF页码"] for row in chapter_rows)


def test_v3_nested_structures_and_viewinghint_container():
    manifest = {
        "label": {"none": ["测试书"]},
        "items": [
            {"id": f"https://x/c{i}", "label": {"none": [str(i)]}} for i in range(1, 5)
        ],
        "structures": [
            {
                "id": "https://x/range/top", "type": "Range", "label": "Table of Contents",
                "viewingHint": "top",
                "items": [
                    {"id": "https://x/range/v1", "type": "Range"},
                    {"id": "https://x/range/v2", "type": "Range"},
                ],
            },
            {"id": "https://x/range/v1", "type": "Range", "label": "卷一",
             "items": ["https://x/c1", "https://x/c2"]},
            {"id": "https://x/range/v2", "type": "Range", "label": "卷二",
             "items": ["https://x/c3", "https://x/c4"]},
        ],
    }
    document = outline_from_manifest(manifest)
    assert [node.title for node in document.nodes] == ["卷一", "卷二"]
    assert [node.start_canvas for node in document.nodes] == [1, 3]
    assert [node.id for node in document.nodes] == ["https://x/range/v1", "https://x/range/v2"]


def test_no_structures_returns_page_fallback_not_invented_chapters():
    document = outline_from_manifest(
        {"label": "空结构", "items": [{"id": "c1", "label": "第一叶"}, {"id": "c2", "label": "第二叶"}]}
    )
    assert document.source == "page" and document.semantic is False
    assert [(n.title, n.start_canvas) for n in document.nodes] == [("第一叶", 1), ("第二叶", 2)]
    assert document.summary["retained"] == 2 and document.summary["filtered"] == 0


def test_nested_ranges_and_ranges_that_share_a_canvas_keep_their_own_order():
    manifest = {
        "label": "多层",
        "items": [{"id": f"c{i}", "label": str(i)} for i in range(1, 5)],
        "structures": [
            {"id": "v", "label": "卷一", "items": [
                {"id": "p1", "label": "上篇"}, {"id": "p2", "label": "下篇"},
                {"id": "p3", "label": "附篇"},
            ]},
            {"id": "p1", "label": "上篇", "items": ["c1", "c2"]},
            {"id": "p2", "label": "下篇", "items": ["c2", "c3"]},
            {"id": "p3", "label": "附篇", "items": ["c4"]},
        ],
    }
    document = outline_from_manifest(manifest)
    assert len(document.nodes) == 1 and document.nodes[0].start_canvas == 1
    assert [(child.title, child.start_canvas) for child in document.nodes[0].children] == [
        ("上篇", 1), ("下篇", 2), ("附篇", 4)
    ]
    assert document.summary["bad_refs"] == 0


def test_manifest_cycle_falls_back_to_pages_and_reports_the_cycle():
    manifest = {
        "label": "循环",
        "items": [{"id": "c1", "label": "一"}],
        "structures": [
            {"id": "root", "label": "根", "items": ["a"]},
            {"id": "a", "label": "甲", "items": ["b"]},
            {"id": "b", "label": "乙", "items": ["a"]},
        ],
    }
    document = outline_from_manifest(manifest)
    assert document.source == "page" and [node.title for node in document.nodes] == ["一"]
    assert any("循环" in issue for issue in document.issues)
    assert document.summary["bad_refs"] >= 1


def test_dangling_canvas_is_reported_without_dropping_valid_pages():
    manifest = {
        "label": "测试书",
        "items": [{"id": "c1", "label": "一"}, {"id": "c2", "label": "二"}],
        "structures": [{"id": "r1", "label": "卷", "items": ["c1", "not-a-canvas"]}],
    }
    document = outline_from_manifest(manifest)
    assert document.nodes[0].start_canvas == 1
    assert any("不存在的页或子范围" in issue for issue in document.issues)


def test_tsv_validation_reports_line_and_cycle():
    labels = ["1r", "1v"]
    with pytest.raises(OutlineTsvError, match="第 2 行.*重复"):
        parse_outline_tsv(
            "id\tparent\ttitle\tstart_canvas\na\t\t一\t1r\na\t\t二\t1v\n", labels
        )
    with pytest.raises(OutlineTsvError, match="父节点不存在"):
        parse_outline_tsv(
            "id\tparent\ttitle\tstart_canvas\na\tmissing\t一\t1r\n", labels
        )
    with pytest.raises(OutlineTsvError, match="循环"):
        parse_outline_tsv(
            "id\tparent\ttitle\tstart_canvas\na\tb\t甲\t1r\nb\ta\t乙\t1v\n", labels
        )
    with pytest.raises(OutlineTsvError, match="标签.*重复"):
        parse_outline_tsv(
            "id\tparent\ttitle\tstart_canvas\na\t\t甲\t1r\n", ["1r", "1r"]
        )
    with pytest.raises(OutlineTsvError, match="超出范围"):
        parse_outline_tsv(
            "id\tparent\ttitle\tstart_canvas\na\t\t甲\tcanvas:9\n", labels
        )
