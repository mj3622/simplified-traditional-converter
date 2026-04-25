from __future__ import annotations

import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

from charset_normalizer import from_bytes
from opencc import OpenCC

TEXT_EXTENSIONS_IN_EPUB = {
    ".html",
    ".htm",
    ".xhtml",
    ".xml",
    ".ncx",
    ".opf",
}
SUPPORTED_EXTENSIONS = {".txt", ".epub"}


@dataclass(frozen=True)
class ConversionResult:
    source: Path
    destination: Path
    success: bool
    error: str | None = None


class TraditionalToSimplifiedConverter:
    def __init__(self) -> None:
        self._opencc = OpenCC("t2s")

    def convert_file(self, source: Path, destination: Path) -> None:
        suffix = source.suffix.lower()
        if suffix == ".txt":
            self.convert_txt(source, destination)
            return
        if suffix == ".epub":
            self.convert_epub(source, destination)
            return
        raise ValueError(f"不支持的文件类型：{source.suffix}")

    def convert_text(self, text: str) -> str:
        return self._opencc.convert(text)

    def convert_txt(self, source: Path, destination: Path) -> None:
        raw = source.read_bytes()
        text, encoding = decode_bytes(raw)
        converted = self.convert_text(text)
        destination.write_bytes(converted.encode(encoding, errors="replace"))

    def convert_epub(self, source: Path, destination: Path) -> None:
        with zipfile.ZipFile(source, "r") as zin, zipfile.ZipFile(destination, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                new_info = clone_zip_info(item)

                if should_convert_epub_member(item.filename):
                    text, encoding = decode_bytes(data)
                    data = self.convert_text(text).encode(encoding, errors="replace")

                # EPUB 规范要求 mimetype 通常为第一个条目且不压缩；保留原压缩方式，
                # 对缺失/异常的 mimetype 条目做兼容保护。
                if item.filename == "mimetype":
                    new_info.compress_type = zipfile.ZIP_STORED

                zout.writestr(new_info, data)


def scan_supported_files(input_dir: Path) -> list[Path]:
    return sorted(
        [path for path in input_dir.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS],
        key=lambda path: path.name.lower(),
    )


def decode_bytes(data: bytes) -> tuple[str, str]:
    if not data:
        return "", "utf-8"

    # UTF-8 and GBK/GB18030 are the primary formats this tool targets.
    # charset-normalizer can confuse short GBK text with Big5 variants, so prefer
    # deterministic common encodings before falling back to heuristic detection.
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"

    for encoding in ("utf-8", "gb18030"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue

    result = from_bytes(data).best()
    if result and result.encoding:
        encoding = normalize_encoding(result.encoding)
        try:
            return str(result), encoding
        except UnicodeDecodeError:
            pass

    for encoding in ("big5", "big5hkscs"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue

    return data.decode("utf-8", errors="replace"), "utf-8"


def normalize_encoding(encoding: str) -> str:
    lower = encoding.lower().replace("_", "-")
    aliases = {
        "utf-8-sig": "utf-8-sig",
        "gb2312": "gb18030",
        "gbk": "gb18030",
        "big5hkscs": "big5hkscs",
    }
    return aliases.get(lower, encoding)


def should_convert_epub_member(filename: str) -> bool:
    path = Path(filename)
    return path.suffix.lower() in TEXT_EXTENSIONS_IN_EPUB


def clone_zip_info(item: zipfile.ZipInfo) -> zipfile.ZipInfo:
    new_info = zipfile.ZipInfo(item.filename, item.date_time)
    new_info.comment = item.comment
    new_info.extra = item.extra
    new_info.internal_attr = item.internal_attr
    new_info.external_attr = item.external_attr
    new_info.create_system = item.create_system
    new_info.compress_type = item.compress_type
    return new_info


def safe_remove_source(path: Path) -> None:
    if path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)
