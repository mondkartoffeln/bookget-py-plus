"""Friendly GUI PDF filenames: year . folder name . short original title."""

import json

from bookget.pdf.naming import MAX_STEM_BYTES, main_title, pdf_file_name, pdf_output_path


ALFONSO_TITLE = (
    "Alfontii regis castelle illustrissimi caelestium motuum tabule : nec non stellarum "
    "fixarum longitudines ac latitudines alfontii tempore ad motus veritatem mira "
    "diligentia reducte. At primo Ioannis saxoniensis in tabulas Alfontii canones "
    "ordinati incipiunt faustissime"
)


def test_alfonso_filename_uses_year_chinese_folder_and_main_latin_title():
    metadata = {"title": ALFONSO_TITLE, "date": "1483", "source_id": "27715052", "source_site": "erara"}
    assert main_title(ALFONSO_TITLE) == (
        "Alfontii regis castelle illustrissimi caelestium motuum tabule"
    )
    assert pdf_file_name(metadata, "阿方索天体运动表") == (
        "1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf"
    )
    assert pdf_file_name(metadata, "另一个文件夹", book_name="阿方索天体运动表") == (
        "1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf"
    )


def test_duplicate_and_missing_parts_do_not_create_empty_or_repeated_dots():
    assert pdf_file_name({"title": "古今算學叢書第三", "date": "清乾隆"}, "古今算學叢書第三") == "古今算學叢書第三.pdf"
    assert pdf_file_name({"title": "A/B: subtitle", "date": "2024"}, "x:y") == "2024.x_y.A_B.pdf"
    assert pdf_file_name({"title": "Title", "date_normalized": "1483", "date": "ca. 15th c."}, "Name") == "1483.Name.Title.pdf"


def test_long_title_is_capped_at_word_boundary_with_ellipsis(monkeypatch):
    monkeypatch.delenv("GUJI_PDF_NAME_TEMPLATE", raising=False)
    metadata = {"title": "Longword " * 40 + " : subtitle", "date": "1483"}
    name = pdf_file_name(metadata, "中文书名")
    assert name.endswith("….pdf")
    assert len(name.removesuffix(".pdf").encode("utf-8")) <= MAX_STEM_BYTES
    assert "Longword  " not in name


def test_template_override_and_output_path(tmp_path, monkeypatch):
    monkeypatch.setenv("GUJI_PDF_NAME_TEMPLATE", "{year}_{name}_{id}")
    meta = {"title": "Latin title", "date": "1483", "source_id": "27715052"}
    book = tmp_path / "中文书名"
    book.mkdir()
    (book / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    assert pdf_output_path(book) == book / "pdf" / "1483_中文书名_27715052.pdf"
