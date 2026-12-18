"""PDF integration for semantic IIIF outlines (offline, tiny generated images)."""

import io
import json
import shutil
from pathlib import Path

import pytest

from bookget.outline import export_outline_tsv, outline_from_manifest, parse_outline_tsv
from bookget.pdf.build import build_book_pdf

PIL = pytest.importorskip("PIL.Image")
pymupdf = pytest.importorskip("pymupdf")

FIXTURES = Path(__file__).parent / "fixtures"
MANIFEST = FIXTURES / "erara_copernicus_manifest.json"
OUTLINE_131 = FIXTURES / "erara_copernicus_outline_131.tsv"


def _tiny_book(tmp_path: Path, count: int) -> Path:
    book = tmp_path / "erara_book"
    (book / "images").mkdir(parents=True)
    for i in range(1, count + 1):
        color = ((i * 37) % 256, (i * 73) % 256, (i * 109) % 256)
        buf = io.BytesIO()
        PIL.new("RGB", (12, 16), color).save(buf, "JPEG")
        (book / "images" / f"{i:04d}.jpg").write_bytes(buf.getvalue())
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    readable_title = manifest["metadata"][0]["value"]
    (book / "metadata.json").write_text(
        json.dumps({
            "title": readable_title, "source_id": "22444847", "source_site": "erara",
            "source_url": "https://www.e-rara.ch/id/22444847", "creators": [],
            "rights": "", "license": "",
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    shutil.copyfile(MANIFEST, book / "raw.erara.json")
    return book


def _image_bytes(doc, page_1based: int) -> bytes:
    page = doc[page_1based - 1]
    xref = page.get_images(full=True)[0][0]
    return doc.xref_stream_raw(xref)


def test_pdf_auto_outline_13_nodes_labels_and_408_images(tmp_path):
    book = _tiny_book(tmp_path, 408)
    out = build_book_pdf(book, sheet=False, verify=True)
    doc = pymupdf.open(out)
    assert doc.page_count == 408
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    auto = outline_from_manifest(manifest)
    toc = doc.get_toc(simple=True)
    assert [(level, title, page) for level, title, page in toc] == [
        (1, node.title, node.start_canvas) for node in auto.nodes
    ]
    assert [doc[i].get_label() for i in range(408)] == auto.canvas_labels
    # The target is the image page the outline says it is, not merely a page number.
    assert _image_bytes(doc, toc[0][2]) == (book / "images" / "0001.jpg").read_bytes()
    assert _image_bytes(doc, toc[6][2]) == (book / "images" / "0017.jpg").read_bytes()


def test_pdf_explicit_131_chapter_tsv_and_known_targets(tmp_path):
    book = _tiny_book(tmp_path, 408)
    out = build_book_pdf(book, sheet=False, verify=True, outline_tsv=str(OUTLINE_131))
    doc = pymupdf.open(out)
    toc = doc.get_toc(simple=True)
    assert len(toc) == 144
    entries = {title: (level, page) for level, title, page in toc}
    assert entries["卷一 第十章｜7v"] == (2, 30)
    assert entries["卷五 第十四章｜154r"] == (2, 323)
    assert _image_bytes(doc, 30) == (book / "images" / "0030.jpg").read_bytes()
    assert _image_bytes(doc, 323) == (book / "images" / "0323.jpg").read_bytes()


def test_page_bookmarks_opt_in_keeps_them_after_semantic_tree(tmp_path):
    book = _tiny_book(tmp_path, 408)
    out = build_book_pdf(book, sheet=False, verify=True, page_bookmarks=True)
    doc = pymupdf.open(out)
    toc = doc.get_toc(simple=True)
    auto = outline_from_manifest(json.loads(MANIFEST.read_text(encoding="utf-8")))
    assert len(toc) == 13 + 408
    assert [(lv, title, page) for lv, title, page in toc[:13]] == [
        (1, node.title, node.start_canvas) for node in auto.nodes
    ]
    assert toc[13][0] == 1 and toc[13][2] == 1
    assert toc[-1][2] == 408


def test_pdf_outline_tsv_roundtrips_without_pdf_page_numbers(tmp_path):
    _tiny_book(tmp_path, 408)
    document = outline_from_manifest(json.loads(MANIFEST.read_text(encoding="utf-8")))
    exported = export_outline_tsv(document)
    parsed = parse_outline_tsv(exported, document.canvas_labels)
    assert [node.title for node in parsed] == [node.title for node in document.nodes]
    # The TSV anchors are Canvas labels, independent of the final PDF page layout.
    assert "start_canvas" in exported.splitlines()[0] and "PDF页码" not in exported
    assert export_outline_tsv(document) == export_outline_tsv(document)


def test_pdf_failed_outline_validation_leaves_existing_file_untouched(tmp_path):
    book = _tiny_book(tmp_path, 408)
    out = tmp_path / "existing.pdf"
    out.write_bytes(b"old complete file")
    bad = tmp_path / "bad.tsv"
    bad.write_text(
        "id\tparent\ttitle\tstart_canvas\na\tmissing\t坏目录\tcanvas:1\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="父节点不存在"):
        build_book_pdf(book, out, sheet=False, verify=False, outline_tsv=str(bad))
    assert out.read_bytes() == b"old complete file"
    assert not (tmp_path / "existing.pdf.building").exists()


def test_pdf_verify_failure_does_not_publish_temporary_pdf(tmp_path, monkeypatch):
    book = _tiny_book(tmp_path, 408)
    out = tmp_path / "existing.pdf"
    out.write_bytes(b"old complete file")
    import bookget.pdf.build as build_module

    monkeypatch.setattr(build_module, "verify_pdf", lambda *a, **k: (False, "intentional", 0, 0))
    with pytest.raises(RuntimeError, match="verification failed"):
        build_book_pdf(book, out, sheet=False, verify=True)
    assert out.read_bytes() == b"old complete file"
    assert not (tmp_path / "existing.pdf.building").exists()


def test_writer_supports_three_bookmark_levels(tmp_path):
    from bookget.pdf.writer import Outline, PdfWriter

    buf = io.BytesIO()
    PIL.new("RGB", (20, 20), (90, 90, 90)).save(buf, "JPEG")
    w = PdfWriter()
    w.add_jpeg(buf.getvalue(), label="1")
    w.outlines = [
        Outline(0, "卷", 0), Outline(1, "章", 0), Outline(2, "节", 0)
    ]
    path = tmp_path / "three_level.pdf"
    w.write(path)
    doc = pymupdf.open(path)
    assert doc.get_toc(simple=True) == [[1, "卷", 1], [2, "章", 1], [3, "节", 1]]


def test_outline_command_exports_tsv_from_saved_raw_manifest(tmp_path, capsys):
    from types import SimpleNamespace
    from bookget.main import cmd_outline

    book = _tiny_book(tmp_path, 408)
    code = cmd_outline(SimpleNamespace(book_dir=[str(book)], tsv=True))
    assert code == 0
    exported = capsys.readouterr().out
    assert exported.splitlines()[0] == "id\tparent\ttitle\tstart_canvas"
    roots = parse_outline_tsv(exported, outline_from_manifest(
        json.loads(MANIFEST.read_text(encoding="utf-8"))
    ).canvas_labels)
    assert len(roots) == 13
