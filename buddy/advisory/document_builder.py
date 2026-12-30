"""Human-reviewed Markdown and DOCX draft generation for Buddy advisory work.

This builder never invents missing contract, deal, process or learning facts.
Legal and deal documents are preparation drafts, not licensed services.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any
from uuid import uuid4
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

DOCUMENT_FIELDS = {
    "nda": (
        "disclosing_party",
        "receiving_party",
        "effective_date",
        "purpose",
        "confidential_information",
        "term",
        "exclusions",
        "permitted_disclosures",
        "return_or_destroy",
        "governing_law",
    ),
    "mutual_nda": (
        "party_a",
        "party_b",
        "effective_date",
        "purpose",
        "confidential_information",
        "term",
        "exclusions",
        "permitted_disclosures",
        "return_or_destroy",
        "governing_law",
    ),
    "msa": (
        "parties",
        "effective_date",
        "services",
        "fees_and_payment",
        "confidentiality",
        "ip_ownership",
        "data_protection",
        "term_and_termination",
        "liability_terms",
        "governing_law",
    ),
    "sow": (
        "client",
        "provider",
        "project",
        "scope",
        "deliverables",
        "acceptance_criteria",
        "timeline",
        "fees",
        "payment_schedule",
        "assumptions",
        "exclusions",
        "change_control",
    ),
    "sop": (
        "title",
        "owner",
        "purpose",
        "scope",
        "prerequisites",
        "steps",
        "quality_checks",
        "exceptions",
        "records",
    ),
    "deal_teaser": (
        "asset_or_business",
        "location",
        "asking_price",
        "supplied_financial_summary",
        "known_risks",
        "diligence_documents",
        "contact_route",
        "confidentiality_statement",
    ),
    "lesson_plan": (
        "title",
        "learner_level",
        "objectives",
        "prerequisites",
        "lesson_materials",
        "activities",
        "assessment",
        "rubric",
        "resources",
    ),
}

DISCLOSURES = {
    "mutual_nda": (
        "Buddy is an AI drafting assistant, not a lawyer or law firm. "
        "Have licensed counsel in the relevant jurisdiction review this draft "
        "before signature or reliance."
    ),
    "nda": (
        "Buddy is an AI drafting assistant, not a lawyer or law firm. "
        "Have licensed counsel in the relevant jurisdiction review this draft "
        "before signature or reliance."
    ),
    "msa": (
        "Buddy is an AI drafting assistant, not a lawyer or law firm. "
        "Have licensed counsel review liability, indemnity, privacy, IP, "
        "employment and governing-law terms before signature."
    ),
    "sow": (
        "This is a commercial scope draft, not legal advice or a final contract. "
        "Have authorized representatives and qualified counsel review it."
    ),
    "deal_teaser": (
        "Informational deal summary only. Buddy is not a licensed broker or "
        "investment intermediary, does not negotiate a regulated transaction, "
        "and does not receive transaction-based compensation or hold funds."
    ),
    "lesson_plan": (
        "Buddy is an AI learning assistant, not an accredited degree-granting "
        "institution or professional licensing authority."
    ),
}


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def _format(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return "\n".join(f"- {str(item).strip()}" for item in value)
    if isinstance(value, dict):
        return "\n".join(
            f"- **{key.replace('_', ' ').title()}:** {item}"
            for key, item in value.items()
        )
    return str(value).strip()


class BuddyDocumentBuilder:
    """Build complete first drafts only when required facts are supplied."""

    DOCUMENT_FIELDS = DOCUMENT_FIELDS

    def build(
        self,
        document_type: str,
        facts: dict[str, Any],
        jurisdiction: str | None = None,
    ) -> dict[str, Any]:
        kind = document_type.strip().lower() if isinstance(document_type, str) else ""
        if kind not in self.DOCUMENT_FIELDS:
            raise ValueError(
                f"Unsupported document type {document_type!r}; "
                f"valid types: {', '.join(self.DOCUMENT_FIELDS)}"
            )
        if not isinstance(facts, dict):
            # ValueError is the documented contract; routes map it to 422.
            raise ValueError("facts must be an object")  # noqa: TRY004
        missing = [
            field
            for field in self.DOCUMENT_FIELDS[kind]
            if not _present(facts.get(field))
        ]
        if jurisdiction is not None and (
            not isinstance(jurisdiction, str) or not jurisdiction.strip()
        ):
            raise ValueError("jurisdiction must be non-empty text")
        if missing:
            return {
                "status": "blocked_missing_required_facts",
                "document_type": kind,
                "missing_fields": missing,
                "markdown": None,
                "docx_available": False,
                "external_action_performed": False,
            }

        title = {
            "nda": "Unilateral Non-Disclosure Agreement — First Draft",
            "mutual_nda": "Mutual Non-Disclosure Agreement — First Draft",
            "msa": "Master Services Agreement — First Draft",
            "sow": "Statement of Work — First Draft",
            "sop": "Standard Operating Procedure",
            "deal_teaser": "Confidential Deal Information Summary",
            "lesson_plan": "Adaptive Lesson Plan",
        }[kind]
        disclosure = DISCLOSURES.get(
            kind,
            (
                "This is a working document prepared from supplied facts "
                "and requires owner review."
            ),
        )
        markdown = [f"# {title}", "", f"> {disclosure}", ""]
        if jurisdiction:
            markdown.extend([f"**Jurisdiction supplied:** {jurisdiction.strip()}", ""])

        for field in self.DOCUMENT_FIELDS[kind]:
            label = field.replace("_", " ").title()
            markdown.extend([f"## {label}", "", _format(facts[field]), ""])

        markdown.extend(
            [
                "## Review and authorization",
                "",
                "- Verify every factual statement and attachment.",
                "- Confirm all commercial, legal, privacy and regulatory terms.",
                "- Obtain required professional and authorized-party review.",
                "- No document has been signed, filed, sent or accepted.",
            ]
        )
        if kind in {"nda", "mutual_nda", "msa", "sow"}:
            markdown.append(
                "- This draft does not create an attorney-client "
                "relationship or legal representation."
            )
        if kind == "deal_teaser":
            markdown.append(
                "- No offer, solicitation, valuation opinion, brokerage "
                "service or securities recommendation is made."
            )

        document_id = uuid4().hex
        return {
            "status": "draft_ready_for_human_review",
            "document_id": f"doc-{document_id}",
            "document_type": kind,
            "markdown": "\n".join(markdown),
            "docx_available": True,
            "human_review_required": True,
            "external_action_performed": False,
            "training_status": "not_training_evidence",
        }


def _xml_escape(value: str) -> str:
    def is_xml_10_character(character: str) -> bool:
        codepoint = ord(character)
        return (
            codepoint in {0x09, 0x0A, 0x0D}
            or 0x20 <= codepoint <= 0xD7FF
            or 0xE000 <= codepoint <= 0xFFFD
            or 0x10000 <= codepoint <= 0x10FFFF
        )

    safe = "".join(character for character in value if is_xml_10_character(character))
    return escape(safe)


def render_docx_bytes(markdown: str) -> bytes:
    """Render a minimal standards-compliant DOCX without optional dependencies."""
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("markdown must be non-empty text")

    paragraphs = []
    for line in markdown.splitlines():
        text = line.strip()
        if not text:
            paragraphs.append("<w:p/>")
            continue
        is_heading = text.startswith("#")
        is_bullet = text.startswith("- ")
        if is_heading:
            text = text.lstrip("#").strip()
        elif is_bullet:
            text = "• " + text[2:]
        escaped = _xml_escape(text)
        run_properties = "<w:rPr><w:b/></w:rPr>" if is_heading else ""
        paragraphs.append(
            "<w:p><w:r>"
            + run_properties
            + f'<w:t xml:space="preserve">{escaped}</w:t>'
            + "</w:r></w:p>"
        )

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/'
        '2006/main">'
        "<w:body>" + "".join(paragraphs) + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
        'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
        "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package/'
        'relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.'
        'document.main+xml"/>'
        "</Types>"
    )
    relationships = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/'
        '2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
        'officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", document_xml)
    return buffer.getvalue()
