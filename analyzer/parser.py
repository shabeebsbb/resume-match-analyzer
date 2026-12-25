"""Zero-dependency text extraction for TXT, MD, DOCX, and basic text-based PDF files."""

from __future__ import annotations

import io
import os
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
SUPPORTED_EXTENSIONS = {".txt", ".md", ".csv", ".docx", ".pdf"}


class ExtractionError(ValueError):
    """Raised when an uploaded document cannot be parsed safely."""


def _decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_docx(data: bytes) -> str:
    """Extract readable text from a .docx ZIP archive using Python stdlib."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            parts: list[str] = []
            ordered = []
            for name in names:
                if name.startswith("word/header") and name.endswith(".xml"):
                    ordered.append(name)
            if "word/document.xml" in names:
                ordered.append("word/document.xml")
            for name in names:
                if name.startswith("word/footer") and name.endswith(".xml"):
                    ordered.append(name)

            if not ordered:
                raise ExtractionError("Invalid DOCX file: missing word/document.xml.")

            ns_w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            for xml_name in ordered:
                raw_xml = archive.read(xml_name)
                root = ET.fromstring(raw_xml)
                for para in root.iter(f"{ns_w}p"):
                    chunks: list[str] = []
                    for elem in para.iter():
                        tag = elem.tag
                        if tag == f"{ns_w}t" and elem.text:
                            chunks.append(elem.text)
                        elif tag == f"{ns_w}tab":
                            chunks.append("\t")
                        elif tag == f"{ns_w}br":
                            chunks.append("\n")
                    line = "".join(chunks).strip()
                    if line:
                        parts.append(line)
            return "\n".join(parts)
    except ExtractionError:
        raise
    except (zipfile.BadZipFile, ET.ParseError) as exc:
        raise ExtractionError(f"Could not read DOCX archive: {exc}") from exc


def _unescape_pdf_literal(value: bytes) -> str:
    """Decode PDF literal string escapes."""
    out = bytearray()
    i = 0
    length = len(value)
    escapes = {
        ord("n"): ord("\n"),
        ord("r"): ord("\r"),
        ord("t"): ord("\t"),
        ord("b"): ord("\b"),
        ord("f"): ord("\f"),
        ord("("): ord("("),
        ord(")"): ord(")"),
        ord("\\"): ord("\\"),
    }
    while i < length:
        b = value[i]
        if b == ord("\\") and i + 1 < length:
            nxt = value[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
            if nxt in (ord("\r"), ord("\n")):
                i += 2
                if nxt == ord("\r") and i < length and value[i] == ord("\n"):
                    i += 1
                continue
            # Octal escape \ddd
            if ord("0") <= nxt <= ord("7"):
                oct_digits = value[i + 1 : i + 4]
                match = re.match(rb"^[0-7]{1,3}", oct_digits)
                if match:
                    out.append(int(match.group(0), 8) & 0xFF)
                    i += 1 + len(match.group(0))
                    continue
        out.append(b)
        i += 1
    if out.startswith(b"\xfe\xff"):
        return out[2:].decode("utf-16-be", errors="ignore")
    return out.decode("latin-1", errors="ignore")


def _extract_pdf_text_operators(stream_bytes: bytes) -> list[str]:
    """Pull text from Tj / TJ operators inside a decoded PDF content stream."""
    chunks: list[str] = []
    # Match balanced parenthesized strings before Tj, or arrays before TJ.
    for block in re.finditer(rb"BT\b(.*?)\bET", stream_bytes, flags=re.DOTALL):
        body = block.group(1)
        # Parse literal strings inside Tj / TJ / ' / "
        for token in re.finditer(rb"\((?:\\.|[^\\()])*\)\s*(?:Tj|'|\"|\])?|\[(.*?)\]\s*TJ", body, flags=re.DOTALL):
            raw = token.group(0)
            if raw.rstrip().endswith(b"TJ") and token.group(1) is not None:
                arr = token.group(1)
                parts: list[str] = []
                for lit in re.finditer(rb"\((?:\\.|[^\\()])*\)|(-?\d+(?:\.\d+)?)", arr):
                    if lit.group(1) is not None:
                        try:
                            kern = float(lit.group(1))
                            if kern < -180:
                                parts.append(" ")
                        except ValueError:
                            pass
                    else:
                        parts.append(_unescape_pdf_literal(lit.group(0)[1:-1]))
                joined = "".join(parts).strip()
                if joined:
                    chunks.append(joined)
            else:
                lit_match = re.match(rb"\((.*)\)", raw, flags=re.DOTALL)
                if lit_match:
                    # Extract exact literal up to matching ')'
                    m = re.match(rb"\((?:\\.|[^\\()])*\)", raw)
                    if m:
                        s = _unescape_pdf_literal(m.group(0)[1:-1]).strip()
                        if s:
                            chunks.append(s)
        chunks.append("\n")
    return chunks


def _extract_pdf(data: bytes) -> tuple[str, list[str]]:
    """Best-effort pure-stdlib PDF text extractor.

    Returns (extracted_text, warnings).
    """
    if not data.startswith(b"%PDF"):
        raise ExtractionError("Invalid PDF file header.")

    warnings: list[str] = []
    collected: list[str] = []

    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, flags=re.DOTALL):
        raw_stream = match.group(1)
        decoded = raw_stream
        if b"BT" not in raw_stream:
            try:
                decoded = zlib.decompress(raw_stream)
            except zlib.error:
                continue
        if b"BT" in decoded and b"ET" in decoded:
            collected.extend(_extract_pdf_text_operators(decoded))

    text = "".join(line if line == "\n" else f"{line} " for line in collected)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    if len(text) < 40:
        warnings.append(
            "This PDF appears to use custom font encodings or scanned images. "
            "For best accuracy, paste the resume text directly or upload a .docx / .txt file."
        )
    else:
        warnings.append(
            "Extracted with the built-in zero-dependency PDF reader. "
            "Please skim the text to verify spacing before analyzing."
        )

    return text, warnings


def extract_text_from_bytes(filename: str, data: bytes) -> dict:
    """Extract plain text from uploaded file bytes.

    Returns dict with keys: text, filename, extension, char_count, word_count, warnings.
    """
    if not data:
        raise ExtractionError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ExtractionError(
            f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit."
        )

    safe_name = os.path.basename(filename or "upload.txt")
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ExtractionError(f"Unsupported file type '{ext or 'unknown'}'. Supported: {allowed}.")

    warnings: list[str] = []
    if ext in {".txt", ".md", ".csv"}:
        text = _decode_bytes(data)
    elif ext == ".docx":
        text = _extract_docx(data)
    else:
        text, warnings = _extract_pdf(data)

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ExtractionError(
            "No readable text was found in this file. Try pasting the text directly."
        )

    return {
        "filename": safe_name,
        "extension": ext,
        "text": normalized,
        "char_count": len(normalized),
        "word_count": len(normalized.split()),
        "warnings": warnings,
    }

