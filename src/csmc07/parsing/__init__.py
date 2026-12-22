"""Parsing: heading normalisation, PyMuPDF fallback parser, GROBID client/TEI, router."""
from csmc07.parsing.headings import normalize_heading
from csmc07.parsing.pymupdf_parser import PyMuPdfParser

__all__ = ["PyMuPdfParser", "normalize_heading"]
