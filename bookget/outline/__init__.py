"""Canonical book outline handling for the Python edition.

The rest of the application works with :class:`OutlineNode` only.  IIIF
structures and the editable TSV format are input/output adapters around it.
"""

from .model import OutlineDocument, OutlineNode, flatten_outline
from .iiif import (
    OutlineParseError,
    build_page_outline,
    outline_from_manifest,
)
from .store import load_or_build_document, load_structure, save_structure
from .tsv import OutlineTsvError, export_outline_tsv, parse_outline_tsv

__all__ = [
    "OutlineDocument",
    "OutlineNode",
    "OutlineParseError",
    "OutlineTsvError",
    "build_page_outline",
    "export_outline_tsv",
    "flatten_outline",
    "load_or_build_document",
    "load_structure",
    "outline_from_manifest",
    "parse_outline_tsv",
    "save_structure",
]
