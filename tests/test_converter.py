from __future__ import annotations

import zipfile
from pathlib import Path

from convert_assistant.cli import parse_selection
from convert_assistant.converter import TraditionalToSimplifiedConverter, decode_bytes, scan_supported_files
from convert_assistant.paths import unique_output_path


def test_parse_selection_all_and_specific() -> None:
    assert parse_selection("0", 3) == [1, 2, 3]
    assert parse_selection("1, 3，3", 3) == [1, 3]


def test_parse_selection_supports_spaces_ranges_and_combinations() -> None:
    assert parse_selection("1 3 5", 6) == [1, 3, 5]
    assert parse_selection("1, 3 4-6，2", 6) == [1, 3, 4, 5, 6, 2]
    assert parse_selection("2-4", 5) == [2, 3, 4]


def test_unique_output_path_adds_suffix(tmp_path: Path) -> None:
    (tmp_path / "book.epub").write_text("exists", encoding="utf-8")
    assert unique_output_path(tmp_path, "book.epub") == tmp_path / "book_1.epub"


def test_txt_conversion_keeps_gb18030_readable(tmp_path: Path) -> None:
    src = tmp_path / "a.txt"
    dst = tmp_path / "out.txt"
    src.write_bytes("繁體中文\r\n臺灣".encode("gb18030"))

    TraditionalToSimplifiedConverter().convert_txt(src, dst)
    text, _ = decode_bytes(dst.read_bytes())

    assert "繁體" not in text
    assert "繁体中文\r\n台湾" in text


def test_epub_conversion_preserves_binary_and_structure(tmp_path: Path) -> None:
    src = tmp_path / "book.epub"
    dst = tmp_path / "out.epub"
    image = b"\x89PNG\r\n\x1a\n"

    with zipfile.ZipFile(src, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
        zf.writestr("OEBPS/content.xhtml", "<html><body>繁體中文</body></html>")
        zf.writestr("OEBPS/image.png", image)

    TraditionalToSimplifiedConverter().convert_epub(src, dst)

    with zipfile.ZipFile(dst, "r") as zf:
        assert zf.read("OEBPS/image.png") == image
        assert "繁体中文" in zf.read("OEBPS/content.xhtml").decode("utf-8")
        assert zf.namelist() == ["mimetype", "OEBPS/content.xhtml", "OEBPS/image.png"]


def test_scan_supported_files_only_top_level_txt_epub(tmp_path: Path) -> None:
    (tmp_path / "b.epub").write_text("", encoding="utf-8")
    (tmp_path / "a.txt").write_text("", encoding="utf-8")
    (tmp_path / "c.md").write_text("", encoding="utf-8")

    assert [path.name for path in scan_supported_files(tmp_path)] == ["a.txt", "b.epub"]
