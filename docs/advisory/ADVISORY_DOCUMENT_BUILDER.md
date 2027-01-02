# Buddy Advisory Document Builder

## Purpose

buddy/advisory/document_builder.py creates first-draft Markdown documents and minimal DOCX files using the Python standard library only.

## Supported document types

- NDA
- MSA
- SOW
- SOP
- Deal information teaser
- Adaptive lesson plan

Each document type has a required-facts contract. Missing information blocks generation and returns the exact missing field list; the builder does not create placeholder terms or invent party, legal, commercial, deal, process or learning facts.

## Compliance

NDAs, MSAs and SOWs carry a non-lawyer drafting disclosure and require licensed counsel/authorized-party review. Deal teasers state that Buddy is not a licensed broker or investment intermediary and does not negotiate regulated transactions, accept transaction-based compensation or hold client funds. Lesson plans state that DreamCo learning material is not an accredited degree or professional license.

## DOCX

render_docx_bytes() creates a minimal Office Open XML document package without an optional third-party dependency. The DOCX renderer converts Markdown lines into readable paragraphs and headings; Markdown tables are rendered as text rather than native Word tables. The Markdown artifact remains the canonical editable draft.

No document is signed, filed, sent, accepted or externally published by this module.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/advisory/document_builder.py](../../buddy/advisory/document_builder.py); focused test: [tests/test_advisory_document_builder.py](../../tests/test_advisory_document_builder.py).
