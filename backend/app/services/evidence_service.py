"""Secure evidence validation, immutable storage, SHA-256 DNA, and metadata extraction."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import stat
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET
from flask import current_app
from PIL import ExifTags, Image
from pypdf import PdfReader
from werkzeug.datastructures import FileStorage

from app.errors import PayloadTooLargeError, ValidationError
from app.models.evidence import EvidenceRecord

# Mitigate decompression bomb attacks during safe image inspection.
Image.MAX_IMAGE_PIXELS = 40_000_000

CHUNK_SIZE = 65536
MAX_DOCX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_DOCX_XML_BYTES = 2 * 1024 * 1024
MAX_EXIF_VALUE_LENGTH = 200

INTEGRITY_DISCLAIMER = (
    "A matching SHA-256 hash establishes that the compared file contents match with "
    "extremely high confidence. It does not independently prove authenticity, origin, "
    "ownership, or complete chain of custody."
)

# Canonical extension -> (file_type, canonical_mime_type)
ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "pdf": ("pdf", "application/pdf"),
    "docx": (
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    "txt": ("txt", "text/plain"),
    "csv": ("csv", "text/csv"),
    "jpg": ("jpg", "image/jpeg"),
    "jpeg": ("jpeg", "image/jpeg"),
    "png": ("png", "image/png"),
    "json": ("json", "application/json"),
    "log": ("log", "text/plain"),
}

EXECUTABLE_SIGNATURES: tuple[bytes, ...] = (
    b"MZ",  # Windows PE/EXE/DLL
    b"\x7fELF",  # Linux ELF
    b"\xca\xfe\xba\xbe",  # Mach-O / Java class
    b"\xfe\xed\xfa\xce",  # Mach-O 32-bit
    b"\xfe\xed\xfa\xcf",  # Mach-O 64-bit
    b"\xcf\xfa\xed\xfe",  # Mach-O 64-bit LE
    b"\xce\xfa\xed\xfe",  # Mach-O 32-bit LE
    b"#!",  # Script shebang
)

FORBIDDEN_MIME_SUBSTRINGS = (
    "executable",
    "x-msdownload",
    "x-sh",
    "x-shellscript",
    "x-python",
    "javascript",
    "x-php",
)

SAFE_EXIF_TAGS = frozenset(
    {"Make", "Model", "DateTime", "DateTimeOriginal", "Software", "Orientation"}
)
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class ValidatedUpload:
    sanitized_original_filename: str
    stored_filename: str
    extension: str
    file_type: str
    mime_type: str


def sanitize_original_filename(raw_filename: str | None) -> str:
    """Reject path traversal and control characters; return a safe display filename."""
    if not raw_filename or not isinstance(raw_filename, str):
        raise ValidationError("A filename is required for evidence upload.")
    if "\x00" in raw_filename:
        raise ValidationError("Filename contains invalid null characters.")
    if ".." in raw_filename.replace("\\", "/").split("/"):
        raise ValidationError("Path traversal sequences are not permitted in filenames.")

    base = os.path.basename(raw_filename.replace("\\", "/")).strip()
    base = CONTROL_CHARS_RE.sub("", base)
    if not base or base in {".", ".."}:
        raise ValidationError("Invalid filename.")
    if len(base) > 255:
        stem, dot, ext = base.rpartition(".")
        if dot:
            base = stem[: 255 - len(ext) - 1] + "." + ext
        else:
            base = base[:255]
    return base


def _extract_extension(filename: str) -> str:
    if "." not in filename:
        raise ValidationError("Evidence file must include a supported file extension.")
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_FORMATS:
        supported = ", ".join(sorted(ALLOWED_FORMATS))
        raise ValidationError(
            f"Unsupported file format '.{ext}'. Supported formats: {supported}."
        )
    return ext


def validate_upload_metadata(file_storage: FileStorage) -> ValidatedUpload:
    """Validate filename, extension, and declared MIME type before saving."""
    clean_name = sanitize_original_filename(file_storage.filename)
    ext = _extract_extension(clean_name)
    file_type, canonical_mime = ALLOWED_FORMATS[ext]

    declared_mime = (file_storage.mimetype or "").strip().lower()
    if any(bad in declared_mime for bad in FORBIDDEN_MIME_SUBSTRINGS):
        raise ValidationError("Executable or script MIME types are rejected.")

    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    return ValidatedUpload(
        sanitized_original_filename=clean_name,
        stored_filename=stored_filename,
        extension=ext,
        file_type=file_type,
        mime_type=canonical_mime,
    )


def _is_within_directory(path: Path, base_dir: Path) -> bool:
    try:
        return path.resolve().is_relative_to(base_dir.resolve())
    except (ValueError, OSError):
        return False


def resolve_storage_path(base_dir: Path, stored_filename: str) -> Path:
    """Safely resolve a server-generated filename inside the designated storage dir."""
    if not stored_filename or "/" in stored_filename or "\\" in stored_filename:
        raise ValidationError("Invalid stored filename reference.")
    target = (base_dir / stored_filename).resolve()
    if not _is_within_directory(target, base_dir):
        raise ValidationError("Resolved path escapes the permitted storage directory.")
    return target


def calculate_sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file using streaming 64 KiB reads."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _validate_text_file(path: Path) -> None:
    sample = path.read_bytes()[:4096]
    if any(sample.startswith(sig) for sig in EXECUTABLE_SIGNATURES):
        raise ValidationError("File content matches an executable or script signature.")
    if b"\x00" in sample:
        raise ValidationError("Binary NUL bytes detected in text/log/csv/json evidence.")
    try:
        path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            path.read_text(encoding="latin-1")
        except UnicodeDecodeError as exc:
            raise ValidationError("Text evidence file could not be safely decoded.") from exc


def _validate_docx_file(path: Path) -> None:
    with path.open("rb") as handle:
        header = handle.read(4)
    if header != b"PK\x03\x04":
        raise ValidationError("File content does not match a valid DOCX archive signature.")
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValidationError("DOCX archive exceeds safe uncompressed size limits.")
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise ValidationError("Archive is not a valid DOCX document structure.")
            if any("vbaproject" in name.lower() for name in names):
                raise ValidationError("Macro-enabled Word documents are not permitted.")
            for name in names:
                if name.startswith("/") or ".." in name.replace("\\", "/").split("/"):
                    raise ValidationError("Unsafe path entry detected inside DOCX archive.")
    except zipfile.BadZipFile as exc:
        raise ValidationError("Corrupted or invalid DOCX archive.") from exc


def _validate_image_file(path: Path, expected_format: str) -> None:
    with path.open("rb") as handle:
        header = handle.read(16)
    if expected_format == "JPEG" and not header.startswith(b"\xff\xd8\xff"):
        raise ValidationError("File signature does not match JPEG.")
    if expected_format == "PNG" and not header.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationError("File signature does not match PNG.")
    try:
        with Image.open(path) as img:
            if img.format != expected_format:
                raise ValidationError(
                    f"Image format mismatch: expected {expected_format}, got {img.format}."
                )
            img.verify()
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError("Corrupted or invalid image file.") from exc


def validate_file_signature(path: Path, ext: str) -> None:
    """Validate actual file magic bytes and internal structure against extension."""
    if ext == "pdf":
        with path.open("rb") as handle:
            head = handle.read(1024)
        if not head.startswith(b"%PDF-"):
            raise ValidationError("File signature does not match PDF.")
    elif ext == "docx":
        _validate_docx_file(path)
    elif ext in {"jpg", "jpeg"}:
        _validate_image_file(path, "JPEG")
    elif ext == "png":
        _validate_image_file(path, "PNG")
    elif ext == "json":
        _validate_text_file(path)
        try:
            with path.open("r", encoding="utf-8") as handle:
                json.load(handle)
        except Exception as exc:
            raise ValidationError("File content is not valid UTF-8 JSON.") from exc
    elif ext in {"txt", "csv", "log"}:
        _validate_text_file(path)
    else:
        raise ValidationError(f"Unsupported evidence extension '.{ext}'.")


def _truncate(value: Any, limit: int = MAX_EXIF_VALUE_LENGTH) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:limit]


def extract_metadata_safely(working_path: Path, ext: str) -> tuple[str, dict[str, Any], str | None]:
    """Extract read-only metadata from a working copy without modifying the original."""
    try:
        if ext == "pdf":
            reader = PdfReader(str(working_path))
            meta = reader.metadata or {}
            details = {
                "page_count": len(reader.pages),
                "is_encrypted": bool(reader.is_encrypted),
                "title": _truncate(meta.get("/Title")),
                "author": _truncate(meta.get("/Author")),
                "subject": _truncate(meta.get("/Subject")),
                "creator": _truncate(meta.get("/Creator")),
                "producer": _truncate(meta.get("/Producer")),
                "creation_date": _truncate(meta.get("/CreationDate")),
                "modification_date": _truncate(meta.get("/ModDate")),
            }
            return "extracted", {k: v for k, v in details.items() if v is not None}, None

        if ext == "docx":
            details: dict[str, Any] = {}
            with zipfile.ZipFile(working_path, "r") as zf:
                details["archive_entry_count"] = len(zf.namelist())
                if "docProps/core.xml" in zf.namelist():
                    info = zf.getinfo("docProps/core.xml")
                    if info.file_size <= MAX_DOCX_XML_BYTES:
                        raw_xml = zf.read("docProps/core.xml")
                        root = SafeET.fromstring(raw_xml)
                        for elem in root.iter():
                            tag = elem.tag.split("}", 1)[-1]
                            if tag in {
                                "title",
                                "creator",
                                "lastModifiedBy",
                                "created",
                                "modified",
                                "revision",
                            } and elem.text:
                                details[tag] = _truncate(elem.text)
            return "extracted", details, None

        if ext in {"jpg", "jpeg", "png"}:
            with Image.open(working_path) as img:
                details = {
                    "format": img.format,
                    "width": img.width,
                    "height": img.height,
                    "mode": img.mode,
                }
                exif_data = img.getexif()
                if exif_data:
                    safe_exif: dict[str, str] = {}
                    for tag_id, val in exif_data.items():
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        if tag_name in SAFE_EXIF_TAGS:
                            cleaned = _truncate(val)
                            if cleaned:
                                safe_exif[tag_name] = cleaned
                    if safe_exif:
                        details["exif"] = safe_exif
            return "extracted", details, None

        if ext == "json":
            with working_path.open("r", encoding="utf-8") as handle:
                parsed = json.load(handle)
            if isinstance(parsed, dict):
                return "extracted", {"root_type": "object", "key_count": len(parsed)}, None
            if isinstance(parsed, list):
                return "extracted", {"root_type": "array", "item_count": len(parsed)}, None
            return "extracted", {"root_type": type(parsed).__name__}, None

        if ext == "csv":
            with working_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
                reader = csv.reader(handle)
                header = next(reader, None)
                row_count = sum(1 for _ in reader)
            return (
                "extracted",
                {
                    "column_count": len(header) if header else 0,
                    "data_row_count": row_count,
                },
                None,
            )

        if ext in {"txt", "log"}:
            try:
                text = working_path.read_text(encoding="utf-8")
                encoding = "utf-8"
            except UnicodeDecodeError:
                text = working_path.read_text(encoding="latin-1")
                encoding = "latin-1"
            line_count = len(text.splitlines())
            return "extracted", {"encoding": encoding, "line_count": line_count}, None

        return "not_supported", {}, "No metadata extractor registered for this format."
    except Exception as exc:
        return "failed", {}, f"Metadata extraction failed safely ({type(exc).__name__})."


def _make_read_only(path: Path) -> None:
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    except OSError:
        # Best-effort OS-level write protection; DB & API rules still prevent mutation.
        pass


def safe_remove_file(path: Path | None) -> None:
    """Remove a newly staged file during rollback (clearing read-only bit if needed)."""
    if path is None or not path.exists():
        return
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    try:
        path.unlink()
    except OSError:
        pass


def store_evidence_files(
    file_storage: FileStorage,
    upload: ValidatedUpload,
) -> tuple[Path, Path, int, str]:
    """Stream upload into immutable originals/ storage, validate signature, hash, and copy to working/.

    Returns (original_path, working_path, file_size, sha256_hash).
    Cleans up created files if any validation or copy step fails.
    """
    originals_dir = Path(current_app.config["EVIDENCE_ORIGINALS_DIR"])
    working_dir = Path(current_app.config["EVIDENCE_WORKING_DIR"])
    max_bytes = int(current_app.config["MAX_CONTENT_LENGTH"])

    originals_dir.mkdir(parents=True, exist_ok=True)
    working_dir.mkdir(parents=True, exist_ok=True)

    original_path = resolve_storage_path(originals_dir, upload.stored_filename)
    working_path = resolve_storage_path(working_dir, upload.stored_filename)

    digest = hashlib.sha256()
    total_bytes = 0
    created_original = False
    created_working = False

    try:
        # Exclusive creation ('xb') guarantees an existing original is never overwritten.
        with original_path.open("xb") as out:
            created_original = True
            stream = file_storage.stream
            stream.seek(0)
            while True:
                chunk = stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise PayloadTooLargeError(
                        f"File exceeds maximum allowed size of {current_app.config['MAX_UPLOAD_SIZE_MB']} MB."
                    )
                digest.update(chunk)
                out.write(chunk)

        if total_bytes == 0:
            raise ValidationError("Uploaded evidence file is empty.")

        # Validate actual signature and structure before committing or keeping the file.
        validate_file_signature(original_path, upload.extension)

        # Create working copy for analysis/metadata extraction; keep original untouched.
        shutil.copyfile(original_path, working_path)
        created_working = True

        # Protect the stored original from accidental in-place modification.
        _make_read_only(original_path)

        return original_path, working_path, total_bytes, digest.hexdigest()
    except Exception:
        if created_working:
            safe_remove_file(working_path)
        if created_original:
            safe_remove_file(original_path)
        raise


def verify_evidence_integrity(record: EvidenceRecord) -> tuple[str, str | None, str]:
    """Recompute SHA-256 of the stored original and compare against recorded DNA hash.

    Returns (status, current_hash, human_readable_message).
    """
    originals_dir = Path(current_app.config["EVIDENCE_ORIGINALS_DIR"])
    try:
        target_path = resolve_storage_path(originals_dir, record.stored_filename)
    except ValidationError:
        return (
            "VERIFICATION_ERROR",
            None,
            "Stored evidence reference failed path safety verification.",
        )

    if not target_path.exists() or not target_path.is_file():
        return (
            "FILE_MISSING",
            None,
            "Original evidence file could not be located in protected storage.",
        )

    try:
        current_hash = calculate_sha256_file(target_path)
    except OSError:
        return (
            "VERIFICATION_ERROR",
            None,
            "An I/O error occurred while reading the stored evidence file.",
        )

    if hmac.compare_digest(current_hash, record.sha256_hash):
        return (
            "MATCH",
            current_hash,
            "No change detected in the compared file contents.",
        )
    return (
        "MISMATCH",
        current_hash,
        "Compared file contents differ from the recorded original SHA-256 hash.",
    )
