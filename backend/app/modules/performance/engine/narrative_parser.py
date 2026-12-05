"""Safe, deterministic text extraction from WordprocessingML documents."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _text(element: ElementTree.Element) -> str:
    return "".join(node.text or "" for node in element.findall(".//w:t", NS)).strip()


def parse_narrative(path: Path, context: dict[str, object] | None = None) -> dict[str, object]:
    """Extract claims with paragraph or table-row evidence; never infer missing claims."""
    if path.suffix.lower() != ".docx":
        return {
            "claims": [],
            "evidence": [],
            "issues": [{"code": "NARRATIVE_FORMAT_UNSUPPORTED", "filename": path.name}],
        }
    try:
        with zipfile.ZipFile(path) as archive:
            if "word/document.xml" not in archive.namelist():
                raise ValueError("Word document body is missing")
            root = ElementTree.fromstring(archive.read("word/document.xml"))
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, ValueError):
        return {
            "claims": [],
            "evidence": [],
            "issues": [{"code": "NARRATIVE_READ_FAILED", "filename": path.name}],
        }

    body = root.find("w:body", NS) or root
    segments: list[tuple[str, int | None, str | None]] = []
    paragraph_number = 0
    table_number = 0
    for element in body:
        if element.tag.endswith("}p"):
            paragraph_number += 1
            segments.append((_text(element), paragraph_number, None))
        elif element.tag.endswith("}tbl"):
            table_number += 1
            for row_number, row in enumerate(element.findall(".//w:tr", NS), start=1):
                text = " | ".join(_text(cell) for cell in row.findall("w:tc", NS))
                if text.replace("|", "").strip():
                    segments.append((text, None, f"Table {table_number}, row {row_number}"))

    claims: list[dict[str, object]] = []
    evidence: list[dict[str, object]] = []
    expressions = (
        (
            "financial_year",
            re.compile(r"\bFY\s*(20\d{2})\s*[/\-]\s*(\d{2,4})\b", re.I),
            lambda match: f"{match.group(1)}/{match.group(2)}",
        ),
        (
            "reporting_period",
            re.compile(r"\b(Q[1-4])\b", re.I),
            lambda match: match.group(1).upper(),
        ),
        (
            "indicator_count",
            re.compile(r"\b(\d+)\s+indicators?\b", re.I),
            lambda match: int(match.group(1)),
        ),
        (
            "target_count",
            re.compile(r"\b(\d+)\s+targets?\b", re.I),
            lambda match: int(match.group(1)),
        ),
        (
            "achievement_count",
            re.compile(r"\b(\d+)\s+(?:achievements?|achieved)\b", re.I),
            lambda match: int(match.group(1)),
        ),
        (
            "ahead_count",
            re.compile(r"\b(\d+)\s+(?:indicators?\s+)?ahead(?:\s+of\s+schedule)?\b", re.I),
            lambda match: int(match.group(1)),
        ),
        ("reported_percentage", re.compile(r"\b(\d+(?:\.\d+)?)\s*%"), lambda match: match.group(1)),
    )
    for text, paragraph_reference, table_reference in segments:
        if not text:
            continue
        ref = {
            "filename": path.name,
            "paragraph_reference": paragraph_reference,
            "table_reference": table_reference,
            "original_text": text,
            "data_origin": "SYNTHETIC"
            if re.search(r"data origin\s*:\s*synthetic", text, re.I)
            else "UNCLASSIFIED",
        }
        evidence.append(ref)

        for field, pattern, convert in expressions:
            match = pattern.search(text)
            if match:
                claims.append(
                    {
                        "claim_type": field,
                        "value": convert(match),
                        "confidence": 0.99,
                        "review_status": "extracted",
                        "evidence": ref,
                    }
                )

        if re.search(r"data origin\s*:\s*synthetic", text, re.I):
            claims.append(
                {
                    "claim_type": "data_origin",
                    "value": "SYNTHETIC",
                    "confidence": 1.0,
                    "review_status": "extracted",
                    "evidence": ref,
                }
            )
        if re.search(r"status\s+(?:legend|definition|basis)", text, re.I):
            definition = text.split(":", 1)[-1].strip()
            claims.append(
                {
                    "claim_type": "status_definition",
                    "value": definition,
                    "confidence": 0.9,
                    "review_status": "review_required",
                    "evidence": ref,
                }
            )

        programme = re.search(r"\bProgramme\s+([1-4])\s*(?:[-–—:]\s*(.+))?", text, re.I)
        if programme:
            claims.append(
                {
                    "claim_type": "programme_number",
                    "value": int(programme.group(1)),
                    "confidence": 0.99,
                    "review_status": "extracted",
                    "evidence": ref,
                }
            )
            if programme.group(2):
                claims.append(
                    {
                        "claim_type": "programme_name",
                        "value": programme.group(2).strip(),
                        "confidence": 0.95,
                        "review_status": "review_required",
                        "evidence": ref,
                    }
                )

        indicator = re.search(r"\b(IND-\d{3,})\b", text, re.I)
        if indicator:
            identifier = indicator.group(1).upper()
            claims.append(
                {
                    "claim_type": "indicator_id",
                    "value": identifier,
                    "confidence": 0.99,
                    "review_status": "extracted",
                    "evidence": ref,
                }
            )
            status = re.search(r"\bstatus\s*[:=]\s*([^.;|]+)", text, re.I)
            if status:
                claims.append(
                    {
                        "claim_type": "indicator_status",
                        "value": status.group(1).strip(),
                        "indicator_id": identifier,
                        "confidence": 0.95,
                        "review_status": "review_required",
                        "evidence": ref,
                    }
                )
        baseline = re.search(r"\bbaseline(?:\s+value)?\s*[:=]\s*(-?\d+(?:\.\d+)?)\b", text, re.I)
        if baseline:
            claims.append(
                {
                    "claim_type": "baseline_value",
                    "value": baseline.group(1),
                    "confidence": 0.9,
                    "review_status": "review_required",
                    "evidence": ref,
                }
            )

    origins = {str(claim["value"]) for claim in claims if claim["claim_type"] == "data_origin"}
    return {
        "claims": claims,
        "evidence": evidence,
        "issues": [],
        "metadata": {
            "filename": path.name,
            "data_origin": "SYNTHETIC" if "SYNTHETIC" in origins else "UNCLASSIFIED",
        },
    }
