import xml.etree.ElementTree as ElementTree
from zipfile import ZipFile
from io import BytesIO

from buddy.advisory.document_builder import (
    BuddyDocumentBuilder,
    render_docx_bytes,
)


def test_nda_builder_blocks_missing_terms():
    result = BuddyDocumentBuilder().build("nda", {"disclosing_party": "A"})
    assert result["status"] == "blocked_missing_required_facts"
    assert "governing_law" in result["missing_fields"]
    assert result["markdown"] is None


def test_nda_builder_adds_legal_disclosure_and_human_review():
    facts = {
        "disclosing_party": "Company A",
        "receiving_party": "Company B",
        "effective_date": "2026-12-16",
        "purpose": "Evaluate a software partnership",
        "confidential_information": ["Source code", "Business plans"],
        "term": "Two years",
        "exclusions": ["Public information"],
        "permitted_disclosures": ["Disclosure required by law"],
        "return_or_destroy": "Return or destroy on written request",
        "governing_law": "Wisconsin",
    }
    result = BuddyDocumentBuilder().build("nda", facts, "Wisconsin, USA")
    assert result["status"] == "draft_ready_for_human_review"
    assert "not a lawyer or law firm" in result["markdown"]
    assert "No document has been signed" in result["markdown"]
    assert result["external_action_performed"] is False


def test_docx_renderer_creates_valid_minimal_office_package():
    payload = render_docx_bytes("# Title\n\nA paragraph.\n- A bullet")
    archive = ZipFile(BytesIO(payload))
    assert "[Content_Types].xml" in archive.namelist()
    assert "_rels/.rels" in archive.namelist()
    assert "word/document.xml" in archive.namelist()
    document = archive.read("word/document.xml")
    ElementTree.fromstring(document)
    document_text = document.decode("utf-8")
    assert "Title" in document_text
    assert "A paragraph." in document_text
    assert "A bullet" in document_text


def test_docx_renderer_removes_invalid_xml_control_characters():
    payload = render_docx_bytes("Safe text\x00 with invalid control")
    archive = ZipFile(BytesIO(payload))
    document = archive.read("word/document.xml")
    ElementTree.fromstring(document)
    assert b"invalid control" in document
    assert b"\x00" not in document



def test_mutual_nda_is_distinct_from_unilateral_nda():
    facts = {
        "party_a": "Company A",
        "party_b": "Company B",
        "effective_date": "2026-12-16",
        "purpose": "Evaluate a reciprocal software partnership",
        "confidential_information": ["Source code", "Business plans"],
        "term": "Two years",
        "exclusions": ["Public information"],
        "permitted_disclosures": ["Disclosure required by law"],
        "return_or_destroy": "Return or destroy on written request",
        "governing_law": "Wisconsin",
    }
    result = BuddyDocumentBuilder().build("mutual_nda", facts)
    assert result["status"] == "draft_ready_for_human_review"
    assert "Mutual Non-Disclosure Agreement" in result["markdown"]
    assert "Company A" in result["markdown"]
    assert "Company B" in result["markdown"]


def test_docx_renderer_removes_xml_10_forbidden_noncharacters():
    payload = render_docx_bytes("Valid text\ufffe and \uffff")
    archive = ZipFile(BytesIO(payload))
    document = archive.read("word/document.xml")
    ElementTree.fromstring(document)
    assert b"Valid text" in document
    assert b"\xef\xbf\xbe" not in document
    assert b"\xef\xbf\xbf" not in document


def test_every_document_type_builds_a_complete_unsigned_draft():
    builder = BuddyDocumentBuilder()
    for kind, fields in BuddyDocumentBuilder.DOCUMENT_FIELDS.items():
        facts = {field: f"value for {field}" for field in fields}
        result = builder.build(kind, facts)
        assert result["status"] == "draft_ready_for_human_review", kind
        assert all(value in result["markdown"] for value in facts.values()), kind
        assert "No document has been signed" in result["markdown"], kind
        assert result["external_action_performed"] is False, kind
        for field in fields:
            blocked = builder.build(kind, {**facts, field: " "})
            assert blocked["missing_fields"] == [field], kind
            assert blocked["markdown"] is None, kind
