"""Strict content, archive and decompression checks for accepted upload types."""

from __future__ import annotations

import codecs
import zipfile
from pathlib import Path
from xml.etree import ElementTree


class FileValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


MAX_XLSX_ENTRIES = 12_000
MAX_XLSX_UNCOMPRESSED_BYTES = 512 * 1024 * 1024
MAX_COMPRESSION_RATIO = 120


def validate_upload_file(path: Path, filename: str, configured_max_bytes: int) -> str:
    suffix = Path(filename).suffix.lower()
    size = path.stat().st_size
    if size <= 0:
        raise FileValidationError("FILE_EMPTY", "The selected file is empty.")
    if size > configured_max_bytes:
        raise FileValidationError("FILE_TOO_LARGE", "The file exceeds the configured upload limit.")
    if suffix == ".csv":
        decoder = codecs.getincrementaldecoder("utf-8-sig")()
        try:
            with path.open("rb") as source:
                while chunk := source.read(16_384):
                    if b"\x00" in chunk:
                        raise FileValidationError(
                            "FILE_CONTENT_INVALID",
                            "The file content is not a supported CSV text file.",
                        )
                    decoder.decode(chunk)
                decoder.decode(b"", final=True)
        except UnicodeDecodeError as exc:
            raise FileValidationError(
                "CSV_ENCODING_UNSUPPORTED", "CSV files must use UTF-8 encoding."
            ) from exc
        return "csv"
    if suffix != ".xlsx":
        raise FileValidationError(
            "FILE_TYPE_UNSUPPORTED", "Only .xlsx and .csv files are supported."
        )
    with path.open("rb") as source:
        signature = source.read(8)
    if signature[:4] != b"PK\x03\x04":
        raise FileValidationError(
            "XLSX_SIGNATURE_INVALID", "The file content is not a valid Excel workbook."
        )
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_XLSX_ENTRIES:
                raise FileValidationError(
                    "XLSX_ARCHIVE_TOO_COMPLEX", "The workbook contains too many internal files."
                )
            uncompressed = sum(entry.file_size for entry in entries)
            if uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise FileValidationError(
                    "XLSX_ARCHIVE_TOO_LARGE", "The expanded workbook exceeds the safety limit."
                )
            for entry in entries:
                if entry.filename.startswith(("/", "\\")) or ".." in Path(entry.filename).parts:
                    raise FileValidationError(
                        "XLSX_PATH_INVALID", "The workbook contains an unsafe internal path."
                    )
                if (
                    entry.file_size
                    and entry.file_size / max(entry.compress_size, 1) > MAX_COMPRESSION_RATIO
                ):
                    raise FileValidationError(
                        "XLSX_COMPRESSION_RATIO", "The workbook has an unsafe compression ratio."
                    )
                if entry.filename.lower().endswith("vbaproject.bin"):
                    raise FileValidationError(
                        "XLSX_MACRO_PRESENT", "Workbooks containing macros are not accepted."
                    )
            required = {"[Content_Types].xml", "xl/workbook.xml"}
            if not required.issubset(archive.namelist()):
                raise FileValidationError(
                    "XLSX_STRUCTURE_INVALID", "The Excel workbook structure is incomplete."
                )
            if any(name.lower().startswith("xl/externallinks/") for name in archive.namelist()):
                # Require a clean workbook with no external references.
                raise FileValidationError(
                    "XLSX_EXTERNAL_LINKS", "Remove external workbook links before uploading."
                )
            try:
                ElementTree.fromstring(archive.read("xl/workbook.xml"))
            except ElementTree.ParseError as exc:
                raise FileValidationError(
                    "XLSX_STRUCTURE_INVALID", "The Excel workbook metadata is corrupted."
                ) from exc
    except zipfile.BadZipFile as exc:
        raise FileValidationError(
            "XLSX_ARCHIVE_INVALID", "The Excel workbook archive is corrupted."
        ) from exc
    except OSError as exc:
        raise FileValidationError(
            "FILE_READ_FAILED", "The selected file could not be read safely."
        ) from exc
    return "xlsx"
